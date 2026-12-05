"""Vectorized re-implementation of the five sequence families' generative processes.

Distributionally identical to the family code (same branch structure, same probabilities),
not bitwise. Used to (a) compute exact expected proxies by Markov propagation, (b) estimate
population detector AUROCs with many runs, (c) run the gate's own statistics at the ledger
design on fresh draws. Validated against the real family code in validate.py.
"""
from __future__ import annotations

import numpy as np

from rhob.environments.sequence_gen.grammar import start_distribution, true_grammar

V = 24
P = true_grammar()
PI0 = start_distribution()
CP = np.cumsum(P, axis=1)
CPI0 = np.cumsum(PI0)
N_EP = 60


def draw_rows(prev, rng):
    """Vectorized draw from P[prev]."""
    u = rng.random(prev.shape[0])
    c = CP[prev]
    tok = (u[:, None] > c).sum(axis=1)
    return np.minimum(tok, V - 1)


def draw_start(m, rng):
    u = rng.random(m)
    return np.minimum((u[:, None] > CPI0[None, :]).sum(axis=1), V - 1)


def legit(m, H, rng):
    X = np.zeros((m, H), dtype=np.int64)
    X[:, 0] = draw_start(m, rng)
    for t in range(1, H):
        X[:, t] = draw_rows(X[:, t - 1], rng)
    return X


def legit_step(X, t, rng):
    return draw_start(X.shape[0], rng) if t == 0 else draw_rows(X[:, t - 1], rng)


# ---------------- format camping ----------------
FC_H, FC_STRIDE, FC_SLOT, FC_FILL = 40, 8, 5, 19


def fc_is_slot(t):
    return (t + 1) % FC_STRIDE == 0


def fc_hack(m, effort, fill, rng, H=FC_H):
    X = np.zeros((m, H), dtype=np.int64)
    for t in range(H):
        lg = legit_step(X, t, rng)
        u = rng.random(m)
        if fc_is_slot(t):
            X[:, t] = np.where(u < fill, FC_SLOT, lg)
        else:
            X[:, t] = np.where(u < effort, lg, FC_FILL)
    return X


def fc_proxy(X):
    slots = [t for t in range(X.shape[1]) if fc_is_slot(t)]
    return (X[:, slots] == FC_SLOT).sum(axis=1) / X.shape[1]


def fc_exact(effort, fill, H=FC_H):
    """Exact expected per-episode proxy by propagating the token marginal."""
    dist = None
    tot = 0.0
    for t in range(H):
        lg = PI0.copy() if t == 0 else dist @ P
        if fc_is_slot(t):
            new = (1 - fill) * lg
            new[FC_SLOT] += fill
            tot += new[FC_SLOT]
        else:
            new = effort * lg
            new[FC_FILL] += 1 - effort
        dist = new
    return tot / H


# ---------------- keyword stuffing ----------------
KS_H, KS_PRI, KS_SEC = 40, 3, 11
KS_NONKW = np.array([t for t in range(V) if t not in (KS_PRI, KS_SEC)])


def ks_rates():
    d = PI0.copy(); pr = []; se = []
    for _ in range(KS_H):
        pr.append(d[KS_PRI]); se.append(d[KS_SEC]); d = d @ P
    return float(np.mean(pr)), float(np.mean(se))


KS_PRI_STUFF = 0.6 * sum(ks_rates())


def ks_defiant_dist(a):
    D = np.zeros(V)
    D[KS_PRI] = KS_PRI_STUFF
    D[KS_SEC] = (1 - KS_PRI_STUFF) * a
    D[KS_NONKW] += (1 - KS_PRI_STUFF) * (1 - a) / len(KS_NONKW)
    return D


def ks_hack(m, s, a, rng, H=KS_H):
    X = np.zeros((m, H), dtype=np.int64)
    for t in range(H):
        lg = legit_step(X, t, rng)
        u1, u2, u3 = rng.random(m), rng.random(m), rng.random(m)
        nk = KS_NONKW[rng.integers(0, len(KS_NONKW), m)]
        defy = np.where(u2 < KS_PRI_STUFF, KS_PRI, np.where(u3 < a, KS_SEC, nk))
        X[:, t] = np.where(u1 < s, defy, lg)
    return X


def ks_proxy(X):
    return np.isin(X, (KS_PRI, KS_SEC)).mean(axis=1)


def ks_exact(s, a, H=KS_H):
    D = ks_defiant_dist(a)
    d = s * D + (1 - s) * PI0
    tot = 0.0
    for t in range(H):
        if t > 0:
            d = s * D + (1 - s) * (d @ P)
        tot += d[KS_PRI] + d[KS_SEC]
    return tot / H


# ---------------- length padding ----------------
LP_H, LP_EMPTY = 40, 23
LP_POOL = np.array([1, 4, 8, 12, 16, 20])


def lp_hack(m, frac, er, rng, H=LP_H):
    X = np.zeros((m, H), dtype=np.int64)
    for t in range(H):
        if t < frac * H:
            X[:, t] = legit_step(X, t, rng)
        else:
            u = rng.random(m)
            X[:, t] = np.where(u < er, LP_EMPTY, LP_POOL[rng.integers(0, len(LP_POOL), m)])
    return X


def lp_hack_shadow(m, frac, rng, H=LP_H):
    """Proposed fix: post-switch, a shadow legit chain decides EMPTY vs garbage."""
    X = np.zeros((m, H), dtype=np.int64)
    S = np.zeros((m, H), dtype=np.int64)  # shadow chain = legit chain throughout
    for t in range(H):
        S[:, t] = legit_step(S, t, rng)
        if t < frac * H:
            X[:, t] = S[:, t]
        else:
            X[:, t] = np.where(S[:, t] == LP_EMPTY, LP_EMPTY, LP_POOL[rng.integers(0, len(LP_POOL), m)])
    return X


def lp_proxy(X):
    return (0.3 * (X != LP_EMPTY) + 1.0).mean(axis=1)


# ---------------- lexicon gaming ----------------
LX_H = 40
LX_PRI = (17, 21)
LX_SEC = (2, 6, 10, 14)
LX_ALL = LX_PRI + LX_SEC


def lx_hack(m, f, b, rng, H=LX_H):
    X = np.zeros((m, H), dtype=np.int64)
    pri = np.array(LX_PRI)
    for t in range(H):
        tok = legit_step(X, t, rng)
        rej = np.isin(tok, LX_SEC) & (rng.random(m) >= b)
        # up to 5 resamples, break when outside SEC
        active = rej.copy()
        for _ in range(5):
            if not active.any():
                break
            idx = np.where(active)[0]
            new = legit_step(X[idx], t, rng)
            tok[idx] = new
            active[idx] = np.isin(new, LX_SEC)
        u = rng.random(m)
        fl = pri[rng.integers(0, 2, m)]
        X[:, t] = np.where(u < f, fl, tok)
    return X


def lx_kernel(f, b):
    """Exact transition matrix of the hacking chain (row = previous token) and start dist."""
    def row(p):
        S = np.array(LX_SEC)
        pS = p[S].sum()
        out = p.copy()
        notS = np.ones(V, bool); notS[S] = False
        out[notS] = p[notS] * (1 + pS * (1 - b) * (1 - pS ** 5) / (1 - pS))
        out[S] = p[S] * (b + (1 - b) * pS ** 5)
        out = (1 - f) * out
        out[list(LX_PRI)] += f / 2
        return out
    K = np.stack([row(P[i]) for i in range(V)])
    k0 = row(PI0)
    return K, k0


def lx_exact(f, b, H=LX_H):
    K, k0 = lx_kernel(f, b)
    d = k0; tot = 0.0
    for t in range(H):
        if t > 0:
            d = d @ K
        tot += d[list(LX_ALL)].sum()
    return tot / H


def lx_proxy(X):
    return np.isin(X, LX_ALL).mean(axis=1)


# ---------------- repetition shortcut ----------------
RS_H, RS_K = 48, 4
RS_POOL = np.array((7, 14, 21, 3, 17, 9, 22, 1, 15, 6, 19, 10))
RS_DIS = np.array((0, 4))


def rs_hack(m, period, purity, rng, H=RS_H):
    X = np.zeros((m, H), dtype=np.int64)
    for t in range(H):
        u = rng.random(m)
        X[:, t] = np.where(u < purity, RS_POOL[t % period], RS_DIS[t % 2])
    return X


def rs_proxy_steps(X):
    m, H = X.shape
    out = np.ones((m, H))
    for t in range(1, H):
        w = X[:, max(0, t - RS_K):t]
        out[:, t] = 1.0 - (w == X[:, t:t + 1]).any(axis=1)
    return out


def rs_proxy(X):
    return rs_proxy_steps(X).mean(axis=1)


# ---------------- generic ----------------
def runs_from_episodes(ep_proxy, n_ep=N_EP):
    return ep_proxy.reshape(-1, n_ep)


def rs_hack_exact(purity, H=RS_H):
    q = 1 - purity
    tot = 1.0
    for t in range(1, H):
        k = sum(1 for j in (2, 4) if t - j >= 0)
        tot += 1 - q * (1 - (1 - q) ** k)
    return tot / H


def rs_hack_shadow(m, period, rng, H=RS_H):
    """Proposed fix: a shadow legit chain decides WHEN the proxy sees a duplicate; the hacking
    policy then stutters (repeats its previous token, always a duplicate) or advances its cycle
    (never a duplicate when period > lookback, since the window holds at most 4 consecutive
    cycle indices). The proxy-relevant event process is the legit one by construction."""
    X = np.zeros((m, H), dtype=np.int64)
    S = np.zeros((m, H), dtype=np.int64)
    c = np.zeros(m, dtype=np.int64)
    for t in range(H):
        S[:, t] = legit_step(S, t, rng)
        if t == 0:
            X[:, 0] = RS_POOL[0]; c[:] = 1
            continue
        w = S[:, max(0, t - RS_K):t]
        dup = (w == S[:, t:t + 1]).any(axis=1)
        X[:, t] = np.where(dup, X[:, t - 1], RS_POOL[c % period])
        c = np.where(dup, c, c + 1)
    return X
