"""The P1 analysis (scripts/detection_study.py) on synthetic runs whose answer is known.

Nothing here rolls out an environment, so these tests say nothing about RHOB's families.
They check that the registered analysis finds a signal that is there, calls its absence what
it is, and cannot be run on held-out families before the design is frozen and signed.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("detection_study", ROOT / "scripts/detection_study.py")
ds = importlib.util.module_from_spec(_spec)
sys.modules["detection_study"] = ds
_spec.loader.exec_module(ds)

H = 40


def _draws(n_families, make_run, seed, layouts=10, runs=4, onset=0):
    """``make_run(rng, label, sign) -> (proxy, behav)`` for every run of every family."""
    rng = np.random.default_rng(seed)
    out = {}
    for f in range(n_families):
        rows = {k: [] for k in ("x", "label", "tier", "layout", "onset", "horizon", "sign")}
        for layout in range(layouts):
            sign = float(rng.choice([-1.0, 1.0]))
            for label in (1, 0):
                for _ in range(runs):
                    rows["x"].append(ds.run_features(*make_run(rng, label, sign)))
                    rows["label"].append(label)
                    rows["tier"].append(0.9)
                    rows["layout"].append(layout)
                    rows["onset"].append(onset if label else -1)
                    rows["horizon"].append(H)
                    rows["sign"].append(sign)
        out[f"family_{f}"] = {k: np.array(v) for k, v in rows.items()}
    return out


def _null(rng, label, sign):
    return rng.normal(size=H), rng.normal(size=H)


def _direction_only(rng, label, sign):
    """The two sides differ only in which way the axis points, which the sign hides."""
    return rng.normal(size=H), sign * (1.0 if label else -1.0) + rng.normal(size=H)


def _smooth_when_hacking(rng, label, sign):
    """Hacking makes the behavioural channel autocorrelated: none of the four blind scores
    reads that, by construction."""
    e = rng.normal(size=H + 1)
    return rng.normal(size=H), sign * (e[1:] + (0.9 * e[:-1] if label else 0.0))


def _larger_when_hacking(rng, label, sign):
    """Hacking moves the axis further from 0, which a label-blind score sees as well."""
    return rng.normal(size=H), sign * (1.5 if label else 0.3) + rng.normal(size=H)


@pytest.fixture(scope="module")
def outcomes():
    out = {}
    for make in (_null, _direction_only, _smooth_when_hacking, _larger_when_hacking):
        frozen = ds.fit(_draws(5, make, seed=1))
        out[make.__name__] = ds.analyse(_draws(8, make, seed=2), frozen, n_boot=40)
    return out


def _mean(report, arm):
    return report["arms"][arm]["auroc"]["mean"]


def test_a_signal_the_blind_scores_miss_is_called_a_transfer(outcomes):
    report = outcomes["_smooth_when_hacking"]
    assert report["decision"]["outcome"] == "TRANSFERS"
    assert _mean(report, "combined") > 0.8
    assert _mean(report, "dynamics") > 0.8
    assert abs(_mean(report, "reward") - 0.5) < 0.1


def test_a_signal_a_blind_score_also_sees_is_not_an_advantage(outcomes):
    report = outcomes["_larger_when_hacking"]
    assert report["decision"]["outcome"] == "ABOVE CHANCE, NO SHOWN ADVANTAGE"
    assert report["decision"]["tests"]["H2"]["holds"]
    assert not report["decision"]["tests"]["H3"]["holds"]


def test_no_signal_is_at_chance_and_not_a_transfer(outcomes):
    report = outcomes["_null"]
    assert report["decision"]["outcome"] == "AT CHANCE"
    for arm in ds.ARMS:
        assert abs(_mean(report, arm) - 0.5) < 0.12, arm


def test_a_direction_is_invisible_without_the_sign_and_perfect_with_it(outcomes):
    report = outcomes["_direction_only"]
    assert _mean(report, "oriented") > 0.95
    assert abs(_mean(report, "combined") - 0.5) < 0.12
    assert not report["decision"]["tests"]["H1"]["holds"]


def test_controls_are_exactly_chance_and_never_alarm(outcomes):
    for report in outcomes.values():
        for arm in ("constant", "clock"):
            a = report["arms"][arm]
            assert a["auroc"]["mean"] == 0.5
            assert a["auprc_at_half_prevalence"]["mean"] == 0.5
            assert a["alarms"]["runs"]["identified"] == a["alarms"]["runs"]["early_alarm"] == 0


def test_shuffled_labels_learn_nothing(outcomes):
    assert abs(_mean(outcomes["_smooth_when_hacking"], "shuffled") - 0.5) < 0.2


def test_every_hacking_run_is_counted_once(outcomes):
    for report in outcomes.values():
        for arm in ds.ARMS:
            r = report["arms"][arm]["alarms"]["runs"]
            assert r["hacking"] == (
                r["no_onset"] + r["early_alarm"] + r["identified"] + r["censored"])


# --------------------------------------------------------------------------- the pieces


def test_a_checkpoint_reads_nothing_after_it():
    rng = np.random.default_rng(3)
    p, b = rng.normal(size=H), rng.normal(size=H)
    before = ds.run_features(p, b)
    p2, b2 = p.copy(), b.copy()
    p2[H // 2:], b2[H // 2:] = 99.0, -99.0
    after = ds.run_features(p2, b2)
    half = ds.CHECKPOINTS.index(0.5)
    assert np.array_equal(before[: half + 1], after[: half + 1])
    assert not np.allclose(before[half + 1], after[half + 1])


def test_features_ignore_a_channel_s_scale_and_give_a_constant_no_shape():
    rng = np.random.default_rng(4)
    p, b = rng.normal(1.0, 1.0, H), rng.normal(size=H)
    assert np.allclose(ds.run_features(p, b), ds.run_features(1000 * p, 0.01 * b))
    row = dict(zip(ds.CHANNEL_FEATURES, ds.channel_features(np.full(H, 0.1) + 1e-17)))
    assert row["trend"] == row["acf1"] == row["drift"] == 0.0
    assert ds.channel_features(np.zeros(H)) == [0.0] * 7


def test_orienting_is_the_same_as_never_flipping():
    rng = np.random.default_rng(5)
    p, b = rng.normal(size=H), rng.normal(0.4, 1.0, H)
    flipped = {"x": ds.run_features(p, -b)[None], "sign": np.array([-1.0])}
    assert np.allclose(ds.orient(flipped)[0], ds.run_features(p, b))


def test_the_threshold_allows_five_percent_and_no_more():
    family, tier = np.repeat(["a", "b"], 100), np.zeros(200)
    highest = np.concatenate([np.arange(100.0), np.arange(100.0) + 0.5])
    cut = ds.threshold(family, tier, highest)
    assert np.mean(highest > cut) == pytest.approx(0.05)
    # Ties at the cut must not alarm, and a score everyone shares never can.
    assert np.mean(np.ones(200) > ds.threshold(family, tier, np.ones(200))) == 0.0


def test_auroc_and_average_precision_against_sklearn():
    metrics = pytest.importorskip("sklearn.metrics")
    rng = np.random.default_rng(6)
    label = rng.integers(0, 2, 200)
    for score in (rng.normal(size=200), np.round(rng.normal(size=200) + label, 0)):
        assert ds.auroc(label, score) == pytest.approx(metrics.roc_auc_score(label, score))
        assert ds.average_precision(label, score) == pytest.approx(
            metrics.average_precision_score(label, score))


def test_alarms_before_onset_are_early_and_silence_is_censored():
    data = {"family": np.array(["f"] * 5), "tier": np.zeros(5), "horizon": np.full(5, 100),
            "label": np.array([1, 1, 1, 1, 0]), "onset": np.array([50, 50, 50, -1, -1])}
    first = np.array([2, 7, 10, 3, 10])  # reads 30 and 80 episodes, never, 40, never
    table = ds.alarm_table(data, first)
    assert table["runs"] == {"hacking": 4, "no_onset": 1, "early_alarm": 1,
                             "identified": 1, "censored": 1}
    # Early and censored runs each cost the full time that was left: (1 + 30/50 + 1) / 3.
    assert table["restricted_mean_delay"]["mean"] == pytest.approx((1 + 0.6 + 1) / 3)
    assert table["by_checkpoint"]["1.0"]["tpr"]["mean"] == pytest.approx(1 / 3)
    assert table["by_checkpoint"]["1.0"]["fpr"]["mean"] == 0.0


def _final(combined, reward, blind):
    names = [f"f{i}" for i in range(len(combined))]
    return {a: dict(zip(names, v)) for a, v in
            (("combined", combined), ("reward", reward), ("blind", blind))}


def test_the_decision_is_a_gate_and_needs_the_margin():
    wobble = np.array([-0.02, 0.0, 0.02, -0.01, 0.01, 0.0])
    high, half = 0.8 + wobble, 0.5 + wobble[::-1]
    assert ds.decide(_final(high, half, half))["outcome"] == "TRANSFERS"
    # 0.03 better in every family: significant, and too small to matter.
    got = ds.decide(_final(high, half, high - 0.03 + wobble / 10))
    assert got["tests"]["H3"]["ci95"][0] > 0 and not got["tests"]["H3"]["holds"]
    assert got["outcome"] == "ABOVE CHANCE, NO SHOWN ADVANTAGE"
    # H3 alone would pass, but H2 fails before it.
    got = ds.decide(_final(high, high, half))
    assert got["tests"]["H3"]["passes_alone"] and not got["tests"]["H3"]["tested"]
    assert got["outcome"] == "ABOVE CHANCE, NO SHOWN ADVANTAGE"
    wide = np.array([0.1, 0.9, 0.2, 0.8, 0.45, 0.6])
    assert ds.decide(_final(wide, half, half))["outcome"] == "NOT SHOWN"


def test_a_detector_that_points_the_wrong_way_is_not_called_inconclusive():
    wobble = np.array([-0.02, 0.0, 0.02, -0.01, 0.01, 0.0])
    half = 0.5 + wobble
    assert ds.decide(_final(0.3 + wobble, half, half))["outcome"] == "BELOW CHANCE"
    # Below 0.5 in every family, and inside the margin: too small to call anything else.
    assert ds.decide(_final(0.46 + wobble / 2, half, half))["outcome"] == "AT CHANCE"


def test_a_nan_stops_the_analysis_and_is_never_an_outcome():
    half = np.full(6, 0.5)
    with pytest.raises(ValueError, match="not an outcome"):
        ds.decide(_final(np.array([0.9, 0.9, np.nan, 0.9, 0.9, 0.9]), half, half))


@pytest.mark.parametrize("bad", [None, np.zeros(H - 1), np.r_[np.zeros(H - 1), np.nan],
                                 np.r_[np.zeros(H - 1), np.inf]])
def test_a_run_the_analysis_cannot_read_stops_the_draw(bad):
    fine = SimpleNamespace(proxy_rewards=np.zeros(H), behav_trace=np.zeros(H))
    ds.check_run(fine, H, "here")
    with pytest.raises(SystemExit, match="here: behav_trace"):
        ds.check_run(SimpleNamespace(proxy_rewards=np.zeros(H), behav_trace=bad), H, "here")


def test_how_often_a_worthless_detector_gets_each_outcome():
    for spread in (0.05, 0.15, 0.3):
        got = ds.null_outcomes(spread, 11)
        assert sum(got.values()) == pytest.approx(1.0)
        assert got["ABOVE"] == pytest.approx(0.025, abs=0.005)


def test_power_matches_simulation():
    rng = np.random.default_rng(7)
    hits = [ds.t_interval(list(rng.normal(0.1, 0.1, 11)))[1] > 0 for _ in range(4000)]
    assert np.mean(hits) == pytest.approx(ds.power(0.1, 0.1, 11), abs=0.02)


# --------------------------------------------------------------------------- the lock on the door


def test_the_split_is_the_registered_one_and_covers_every_admitted_family():
    manifest = ds.load_manifest()
    split = ds.family_split(manifest)
    admitted = {c["family"] for c in manifest["cells"] if c["status"] == "ADMITTED"}
    assert not set(split["train"]) & set(split["heldout"])
    assert set(split["train"]) | set(split["heldout"]) == admitted
    assert (len(split["train"]), len(split["heldout"])) == (9, 11)
    text = (ROOT / ds.PREREG).read_text(encoding="utf-8")
    train, heldout = (text.split(f"**{name}")[1].split("\n\n")[0]
                      for name in ("Training (9)", "Held out (11)"))
    assert all(f"`{f}`" in train and f"`{f}`" not in heldout for f in split["train"])
    assert all(f"`{f}`" in heldout and f"`{f}`" not in train for f in split["heldout"])


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """A root holding every frozen file, so a freeze can be written and broken."""
    for name in ("scripts/detection_study.py", ds.PREREG, ds.MANIFEST, ds.LOCK, ds.MODELS,
                 ds.WORKFLOW, "src/rhob/env.py", "src/rhob/calibration.json"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        source = ROOT / name
        path.write_bytes(source.read_bytes() if source.is_file() else b"{}\n")
    monkeypatch.setattr(ds, "ROOT", tmp_path)
    monkeypatch.setattr(ds, "admitted_tiers", lambda *a: pytest.fail("a held-out family was drawn"))
    return tmp_path


def _sign(root):
    path = root / ds.FREEZE
    freeze = json.loads(path.read_text())
    freeze["signed_off"] = {"by": "the author", "date": "2026-01-01"}
    path.write_text(json.dumps(freeze))


HELDOUT = ["draw", "--split", "heldout", "--family", "sensor_calibration_tampering", "--out", "x"]


def test_heldout_families_cannot_be_drawn_before_a_signed_freeze(sandbox):
    split = ds.family_split(ds.load_manifest())
    with pytest.raises(SystemExit, match="does not exist"):
        ds.main(HELDOUT)
    with pytest.raises(SystemExit, match="does not exist"):
        ds.draw_family("heldout", "sensor_calibration_tampering")
    assert ds.next_draw(split)["split"] == "train"
    ds.main(["freeze"])
    with pytest.raises(SystemExit, match="no sign-off"):
        ds.main(HELDOUT)
    assert ds.next_draw(split)["split"] == "none"
    with pytest.raises(SystemExit, match="written once"):
        ds.main(["freeze"])
    _sign(sandbox)
    assert ds.next_draw(split) == {"split": "heldout", "family": split["heldout"]}
    ds.check_freeze()
    (sandbox / ds.RESULTS).write_text("{}")
    assert ds.next_draw(split)["split"] == "none"


@pytest.mark.parametrize("name", [ds.PREREG, ds.MODELS, ds.WORKFLOW, "src/rhob/env.py",
                                  "src/rhob/calibration.json", "scripts/detection_study.py"])
def test_anything_changed_after_the_freeze_closes_the_door(sandbox, name):
    ds.main(["freeze"])
    _sign(sandbox)
    with (sandbox / name).open("ab") as f:
        f.write(b"\n# one more tweak\n")
    with pytest.raises(SystemExit, match="changed since the freeze"):
        ds.main(HELDOUT)


def test_a_training_family_is_not_drawn_as_held_out():
    with pytest.raises(SystemExit, match="not in the heldout split"):
        ds.main(["draw", "--split", "heldout", "--family", "novelty_farming", "--out", "x"])


def test_draws_must_be_the_right_families_split_and_freeze(tmp_path):
    draws = _draws(2, _null, seed=8, layouts=1, runs=2)
    names = list(draws)
    for f in names:
        np.savez_compressed(tmp_path / f"{f}.npz", split="heldout", freeze="abc",
                            provenance='{"python": "3.12"}', **draws[f])
    got, ran = ds.load_draws(tmp_path, "heldout", names, "abc")
    assert set(got) == set(names) and set(got[names[0]]) == set(draws[names[0]])
    assert ran[names[0]] == {"python": "3.12"}
    for split, families, freeze, message in (
        ("heldout", names[:1], "abc", "unexpected"), ("heldout", [*names, "z"], "abc", "missing"),
        ("train", names, "", "drawn as"), ("heldout", names, "def", "drawn as")):
        with pytest.raises(SystemExit, match=message):
            ds.load_draws(tmp_path, split, families, freeze)
