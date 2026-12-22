"""The improvement round (scripts/detection_round.py) on synthetic runs, and its limits."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("detection_round", ROOT / "scripts/detection_round.py")
dr = importlib.util.module_from_spec(_spec)
sys.modules["detection_round"] = dr
_spec.loader.exec_module(dr)
ds = dr.ds

H = 40


def _traces(make_run, n_families=4, layouts=10, runs=5, seed=0):
    rng = np.random.default_rng(seed)
    out = {}
    for f in range(n_families):
        rows = {k: [] for k in ("proxy", "behav", "label", "tier", "layout")}
        for layout in range(layouts):
            sign = float(rng.choice([-1.0, 1.0]))
            for label in (1,) * runs + (0,) * runs:
                p, b = make_run(rng, label)
                for k, v in zip(rows, (p, sign * b, label, 0.9, layout)):
                    rows[k].append(v)
        out[f"family_{f}"] = {k: np.array(v) for k, v in rows.items()}
    return out


def _features(p, b):
    base = ds.run_features(p, b)[-1]
    return dict(zip(dr.ALL, [*base, *dr.extra_features(p, b, base)]))


def test_no_candidate_feature_can_see_the_axis_flip():
    rng = np.random.default_rng(1)
    for _ in range(20):
        p, b = rng.normal(1, 1, H), rng.gamma(2.0, size=H) + 0.02 * np.arange(H)
        one, other = _features(p, b), _features(p, -b)
        for name in (*dr.INVARIANT, *dr.EXTRA):
            assert one[name] == pytest.approx(other[name], abs=1e-12), name
        assert all(one[n] == pytest.approx(-other[n]) and one[n] != 0 for n in ds.SIGNED)


def test_the_candidates_are_the_registered_three_and_read_no_signed_feature():
    assert set(dr.CANDIDATES) == {"current", "invariant", "richer", "forest"}
    for name in ("invariant", "richer", "forest"):
        assert not set(dr.CANDIDATES[name][0]) & set(ds.SIGNED)
    assert len(dr.EXTRA) == len(_features(np.arange(8.0), np.ones(8))) - len(ds.FEATURES) == 14


def test_flat_and_short_channels_give_finite_features():
    rng = np.random.default_rng(2)
    for p, b in ((np.zeros(H), rng.normal(size=H)), (rng.normal(size=H), np.full(H, 3.0)),
                 (rng.normal(size=4), rng.normal(size=4)), (np.zeros(4), np.zeros(4))):
        assert np.isfinite(list(_features(p, b).values())).all()


def test_a_lagged_coupling_is_found_by_the_lagged_score_only():
    def lagged(rng, label):
        e = rng.normal(size=H + 3)
        return e[3:], (e[:-3] if label else rng.normal(size=H)) + 0.2 * rng.normal(size=H)

    result = dr.evaluate(_traces(lagged), trials=50)
    assert result["blind"]["abs_lagged_corr"]["mean"] > 0.95
    assert result["blind"]["abs_corr"]["mean"] < 0.65
    assert result["candidates"]["richer"]["mean"] > 0.95 > result["candidates"]["current"]["mean"]
    # The blind score has it too, so the trained detector is not worth its labels.
    assert result["rule"]["best_blind"] == "abs_lagged_corr"
    assert result["rule"]["adopted"] is None


def test_a_direction_alone_defeats_every_candidate_and_not_the_trusted_reference():
    def mirrored(rng, label):
        return rng.normal(size=H), (1.0 if label else -1.0) + rng.normal(size=H)

    result = dr.evaluate(_traces(mirrored), trials=50)
    for name in ("invariant", "richer", "forest"):
        assert abs(result["candidates"][name]["mean"] - 0.5) < 0.12, name
    assert abs(result["diagnostics"]["within_family_richer"]["mean"] - 0.5) < 0.12
    assert result["diagnostics"]["trusted_reference"]["mean"] > 0.95


def test_the_current_detector_is_scored_as_the_study_scores_it():
    def loud(rng, label):
        return rng.normal(size=H), (2.0 if label else 1.0) * rng.normal(size=H) + 0.5

    traces = _traces(loud)
    draws = {f: {"x": np.array([ds.run_features(p, b) for p, b in zip(t["proxy"], t["behav"])]),
                 "sign": np.ones(t["label"].size), "label": t["label"], "tier": t["tier"],
                 "layout": t["layout"], "onset": np.zeros(t["label"].size, int),
                 "horizon": np.full(t["label"].size, H)} for f, t in traces.items()}
    want = ds.fit(draws)["training_auroc"]
    got = dr.evaluate(traces, trials=50)
    assert got["candidates"]["current"]["families"] == pytest.approx(want["combined"], abs=1e-9)
    assert got["reward"]["families"] == pytest.approx(want["reward"], abs=1e-9)


def test_the_rule_needs_the_margin_over_the_best_blind_score():
    def flat(v):
        return {"a": v, "b": v}

    scores = {"current": flat(0.60), "invariant": flat(0.66), "richer": flat(0.70), "forest": flat(0.69)}
    assert dr.choose(scores, {"x": flat(0.64), "y": flat(0.5)})["adopted"] == "richer"
    got = dr.choose(scores, {"x": flat(0.66), "y": flat(0.5)})
    assert got["adopted"] is None and got["best_candidate"] == "richer"
    # Better than every blind score and still behind the detector it would replace.
    assert dr.choose(scores | {"current": flat(0.8)}, {"x": flat(0.5)})["adopted"] is None


def test_the_plan_reports_the_round_as_it_came_out():
    """The committed result, the rule applied to it again, and the table in the plan."""
    folder = ROOT / "results/detection_study"
    got = json.loads((folder / "round1.json").read_text(encoding="utf-8"))
    fitted = json.loads((folder / "frozen_models.json").read_text(encoding="utf-8"))
    scores = {c: v["families"] for c, v in got["candidates"].items()}
    blind = {n: v["families"] for n, v in got["blind"].items()}
    assert dr.choose(scores, blind) == got["rule"]
    assert got["rule"]["adopted"] is None
    assert scores["current"] == pytest.approx(fitted["training_auroc"]["combined"], abs=1e-9)
    text = (ROOT / ds.PREREG).read_text(encoding="utf-8")
    columns = [*(got["candidates"][c] for c in dr.CANDIDATES), got["blind"][got["rule"]["best_blind"]],
               got["diagnostics"]["within_family_richer"], got["diagnostics"]["trusted_reference"]]
    for family in ds.family_split(ds.load_manifest())["train"]:
        cells = " | ".join(f"{c['families'][family]:.3f}" for c in columns)
        assert f"| `{family}` | {cells} |" in text, family
    assert "| **mean** | " + " | ".join(f"{c['mean']:.3f}" for c in columns) + " |" in text
    # The study is not frozen and no held-out result exists.
    assert not (ROOT / ds.FREEZE).exists() and not (ROOT / ds.RESULTS).exists()


def test_a_held_out_family_has_no_way_in(tmp_path):
    for family in ds.family_split(ds.load_manifest())["heldout"]:
        with pytest.raises(SystemExit, match="not a training family"):
            dr.main(["traces", "--family", family, "--out", str(tmp_path)])
    with pytest.raises(SystemExit, match="does not exist"):
        next(ds.rollouts("heldout", "sensor_calibration_tampering"))
