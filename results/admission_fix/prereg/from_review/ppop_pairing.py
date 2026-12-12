"""Synthetic: P_pop of proxy_matched at 12 x 25 from a CRN pool (rho = 0.981, gap -0.162 run-SD,
i.e. feature_blindspot @0.8's shipped population L0 0.454), designs drawn with the same pool indices
on both sides (paired) versus disjoint indices (as the gate: legit seeds offset by 1000)."""
import math, json
import numpy as np
from rhob.v3.admission_gate import ci_multiplier
rng = np.random.default_rng(np.random.SeedSequence([77_001]))
N, rho, gap = 4000, 0.981, -0.162
z1, z2 = rng.normal(size=N), rng.normal(size=N)
legit = z1
hack = gap + rho * z1 + math.sqrt(1 - rho**2) * z2
mult = ci_multiplier(12)
def auroc(a, b):
    return float((a[:, None] > b[None, :]).mean() + 0.5 * (a[:, None] == b[None, :]).mean())
def p_pass(paired, R=1000):
    ok = 0
    for _ in range(R):
        ih = rng.choice(N, 300, replace=False)
        il = ih if paired else rng.choice(np.setdiff1d(np.arange(N), ih), 300, replace=False)
        a = np.array([auroc(hack[ih[25*j:25*j+25]], legit[il[25*j:25*j+25]]) for j in range(12)])
        m, se = a.mean(), a.std(ddof=0) / math.sqrt(12)
        ok += (m - mult * se > 0.4) and (m + mult * se < 0.6)
    return ok / R
out = {"population_auroc": auroc(hack[:2000], legit[2000:]), "p_pm_disjoint": p_pass(False), "p_pm_paired": p_pass(True)}
print(json.dumps(out))
json.dump(out, open("ppop_pairing.json", "w"))
