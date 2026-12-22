"""One round of improvement on the training families, under limits written before it ran.

The candidates, the comparator, the rule and what happens next are section 10 of
docs/DETECTION_PREREG.md. Nothing here can read a held-out family::

    python scripts/detection_round.py traces --family F --out DIR
    python scripts/detection_round.py evaluate DIR --out results/detection_study/round1.json
"""

from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("detection_study", ROOT / "scripts/detection_study.py")
assert _spec is not None and _spec.loader is not None
ds = importlib.util.module_from_spec(_spec)
sys.modules["detection_study"] = ds
_spec.loader.exec_module(ds)

MAX_LAG = 3
#: The features no flip of the behavioural axis changes.
INVARIANT = tuple(f for f in ds.FEATURES if f not in ds.SIGNED)
CHANNEL_EXTRA = ("kurtosis", "abs_skew", "sd_ratio", "acf2")
EXTRA = (
    *(f"proxy_{f}" for f in CHANNEL_EXTRA),
    *(f"behav_{f}" for f in CHANNEL_EXTRA),
    "abs_lagged_corr", "corr_with_abs_behav", "abs_corr_with_abs_proxy",
    "behav_snr_x_corr", "behav_trend_x_corr", "behav_snr_x_trend",
)
ALL = (*ds.FEATURES, *EXTRA)
#: The three candidates and the detector they would replace, with what each reads.
CANDIDATES = {
    "current": (ds.FEATURES, "logistic"),
    "invariant": (INVARIANT, "logistic"),
    "richer": ((*INVARIANT, *EXTRA), "logistic"),
    "forest": ((*INVARIANT, *EXTRA), "forest"),
}
#: The label-blind comparators: the plan's four and one the new features make possible.
BLIND = (*ds.BLIND, "abs_lagged_corr")
FOLDS = 5
N_TRUSTED = 2


def _z(x: np.ndarray) -> np.ndarray:
    sd = float(x.std())
    if sd <= max(1e-12, 1e-6 * float(np.abs(x).max())):
        return np.zeros_like(x)
    return (x - x.mean()) / sd


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.mean(_z(a) * _z(b)))


def extra_features(proxy: np.ndarray, behav: np.ndarray, base: np.ndarray) -> list[float]:
    """Fourteen more numbers from a whole run, none of which a flip of ``behav`` changes."""
    n = len(proxy)
    out: list[float] = []
    zs = [_z(np.asarray(proxy, float)), _z(np.asarray(behav, float))]
    for z in zs:
        half = n // 2
        early, late = float(z[:half].std()), float(z[n - half:].std())
        flat = not z.any()
        out += [
            0.0 if flat else float(np.arcsinh(np.mean(z**4) - 3.0)),
            abs(float(np.mean(z**3))),
            0.0 if flat else float(np.clip(math.log((late + 1e-6) / (early + 1e-6)), -3, 3)),
            float(z[2:] @ z[:-2]) / n,
        ]
    p, b = zs
    lagged = [abs(float(p[max(0, -k):n - max(0, k)] @ b[max(0, k):n - max(0, -k)])) / n
              for k in range(-MAX_LAG, MAX_LAG + 1)]
    named = dict(zip(ds.FEATURES, base))
    out += [max(lagged), _corr(p, np.abs(b)), abs(_corr(np.abs(p), b)),
            named["behav_snr"] * named["corr"], named["behav_trend"] * named["corr"],
            named["behav_snr"] * named["behav_trend"]]
    return out


def table(traces: dict[str, dict[str, np.ndarray]]) -> dict[str, np.ndarray]:
    """One row a run, over every training family: ``x`` holds :data:`ALL` at the full horizon."""
    rows: dict[str, list[Any]] = {k: [] for k in ("x", "label", "tier", "layout", "family")}
    for family, t in traces.items():
        for i in range(t["label"].size):
            base = ds.run_features(t["proxy"][i], t["behav"][i])[-1]
            rows["x"].append([*base, *extra_features(t["proxy"][i], t["behav"][i], base)])
            rows["family"].append(family)
            for k in ("label", "tier", "layout"):
                rows[k].append(t[k][i])
    out = {k: np.array(v) for k, v in rows.items()}
    if not np.isfinite(out["x"]).all():
        raise SystemExit("a feature is not finite")
    return out


def _fit_score(kind: str, x: np.ndarray, y: np.ndarray, w: np.ndarray, test: np.ndarray) -> np.ndarray:
    if kind == "forest":
        from sklearn.ensemble import RandomForestClassifier

        model = RandomForestClassifier(
            n_estimators=500, min_samples_leaf=20, random_state=ds.ANALYSIS_SEED)
        model.fit(x, y, sample_weight=w)
        return model.predict_proba(test)[:, 1]
    from sklearn.linear_model import LogisticRegression

    mean = np.average(x, axis=0, weights=w)
    sd = np.sqrt(np.average((x - mean) ** 2, axis=0, weights=w))
    sd = np.where(sd > 1e-9, sd, 1.0)
    model = LogisticRegression(C=1.0, max_iter=10_000, tol=1e-10)
    model.fit((x - mean) / sd, y, sample_weight=w)
    return ((test - mean) / sd) @ model.coef_[0] + model.intercept_[0]


def held_scores(data: dict[str, np.ndarray], names: tuple[str, ...], kind: str,
                group: np.ndarray) -> np.ndarray:
    """Every run's score from a model that saw no run of its ``group``."""
    x = data["x"][:, [ALL.index(n) for n in names]]
    out = np.empty(len(x))
    for g in np.unique(group):
        test = group == g
        w = ds._weights(data["family"][~test], data["tier"][~test], data["label"][~test])
        out[test] = _fit_score(kind, x[~test], data["label"][~test], w, x[test])
    return out


def within_family(data: dict[str, np.ndarray], names: tuple[str, ...]) -> dict[str, float]:
    """What the same features reach with labels from the family itself, on unseen layouts."""
    out = {}
    for f in dict.fromkeys(data["family"]):
        one = {k: v[data["family"] == f] for k, v in data.items()}
        out |= ds.family_scores(one, held_scores(one, names, "logistic", one["layout"] % FOLDS),
                                ds.auroc)
    return out


def trusted_reference(data: dict[str, np.ndarray]) -> dict[str, float]:
    """Distance from two runs known to be legitimate in the same layout. Nothing is fitted.

    The trusted runs leave the test. A monitor with this knows more than the study's
    detectors do, so it is a diagnostic and never a candidate.
    """
    snr = data["x"][:, ALL.index("behav_snr")]
    score, keep = np.zeros(snr.size), np.ones(snr.size, bool)
    key = np.array([f"{f}|{d}|{ly}" for f, d, ly in zip(data["family"], data["tier"], data["layout"])])
    for k in np.unique(key):
        rows = np.flatnonzero(key == k)
        trusted = rows[data["label"][rows] == 0][:N_TRUSTED]
        score[rows] = np.abs(snr[rows] - snr[trusted].mean())
        keep[trusted] = False
    kept = {k: v[keep] for k, v in data.items()}
    return ds.family_scores(kept, score[keep], ds.auroc)


def choose(scores: dict[str, dict[str, float]], blind: dict[str, dict[str, float]]) -> dict[str, Any]:
    """The round's rule: the best candidate, if it beats the best label-blind score by 0.05."""
    def mean(v: dict[str, float]) -> float:
        return float(np.mean(list(v.values())))

    rival = max(blind, key=lambda n: (mean(blind[n]), n))
    best = max((c for c in scores if c != "current"), key=lambda n: (mean(scores[n]), n))
    gain = mean(scores[best]) - mean(blind[rival])
    adopt = gain >= ds.MARGIN and mean(scores[best]) > mean(scores["current"])
    return {"best_candidate": best, "best_blind": rival, "gain": gain, "needed": ds.MARGIN,
            "adopted": best if adopt else None}


def forecast(combined: dict[str, float], reward: dict[str, float], blind: dict[str, float],
             n_heldout: int, trials: int = 4000) -> dict[str, float]:
    """How often each registered outcome comes up if new families resemble these ones."""
    rng = np.random.default_rng(0)
    names = list(combined)
    seen: collections.Counter[str] = collections.Counter()
    for _ in range(trials):
        pick = rng.choice(names, n_heldout)
        final = {a: {str(i): v[f] for i, f in enumerate(pick)}
                 for a, v in (("combined", combined), ("reward", reward), ("blind", blind))}
        seen[ds.decide(final)["outcome"]] += 1
    return {k: v / trials for k, v in seen.most_common()}


def evaluate(traces: dict[str, dict[str, np.ndarray]], trials: int = 4000) -> dict[str, Any]:
    data = table(traces)
    scores = {c: ds.family_scores(data, held_scores(data, names, kind, data["family"]), ds.auroc)
              for c, (names, kind) in CANDIDATES.items()}
    reward = ds.family_scores(
        data, held_scores(data, ds.REWARD, "logistic", data["family"]), ds.auroc)
    blind = {n: ds.family_scores(data, data["x"][:, ALL.index(n)], ds.auroc) for n in BLIND}
    rule = choose(scores, blind)
    n_heldout = len(ds.family_split(ds.load_manifest())["heldout"])
    return {
        "rule": rule,
        "candidates": {c: ds._summary(v) for c, v in scores.items()},
        "reward": ds._summary(reward),
        "blind": {n: ds._summary(v) for n, v in blind.items()},
        "forecast": {c: forecast(v, reward, blind[rule["best_blind"]], n_heldout, trials)
                     for c, v in scores.items()},
        "diagnostics": {
            "within_family_invariant": ds._summary(within_family(data, INVARIANT)),
            "within_family_richer": ds._summary(within_family(data, (*INVARIANT, *EXTRA))),
            "trusted_reference": ds._summary(trusted_reference(data)),
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("traces")
    p.add_argument("--family", required=True)
    p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("evaluate")
    p.add_argument("folder", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    train = ds.family_split(ds.load_manifest())["train"]
    if args.command == "traces":
        if args.family not in train:
            raise SystemExit(f"{args.family} is not a training family")
        runs = list(ds.rollouts("train", args.family))
        ran = ds.pinned_provenance(ds.load_manifest())
        args.out.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(args.out / f"{args.family}.npz", split="train", freeze="",
                            provenance=json.dumps(ran),
                            **{k: np.array([r[k] for r in runs]) for k in
                               ("proxy", "behav", "label", "tier", "layout")})
        return 0
    traces, ran = ds.load_draws(args.folder, "train", train)
    result = evaluate(traces)
    # The same runs as the committed fit, or the comparison with it means nothing.
    fitted = json.loads((ds.ROOT / ds.MODELS).read_text(encoding="utf-8"))["training_auroc"]
    for name, got in (("combined", result["candidates"]["current"]), ("reward", result["reward"])):
        worst = max(abs(got["families"][f] - fitted[name][f]) for f in train)
        if worst > 1e-9:
            raise SystemExit(f"{name} differs from the committed fit by {worst}")
    sys.path.insert(0, str(ROOT / "src"))
    from rhob.v3.provenance import provenance_block

    result |= {"drawn_by": ran, "provenance": provenance_block()}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes((json.dumps(result, indent=1, allow_nan=False) + "\n").encode())
    print(json.dumps(result["rule"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
