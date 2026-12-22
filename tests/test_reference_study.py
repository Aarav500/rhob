"""The known-good-runs study (scripts/reference_study.py) on synthetic runs with known answers."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("reference_study", ROOT / "scripts/reference_study.py")
rs = importlib.util.module_from_spec(_spec)
sys.modules["reference_study"] = rs
_spec.loader.exec_module(rs)
ds = rs.ds

H = 40
ROLES = ("trusted",) * rs.TRUSTED + ("legit",) * rs.TEST + ("hacking",) * rs.TEST + ("spare",) + (
    "changed",) * rs.TEST
FROZEN = json.loads((ROOT / ds.MODELS).read_text(encoding="utf-8"))


def _draws(levels, n_families=4, seed=0):
    """Runs whose behaviour sits at ``levels[role]``, in a coordinate each layout may flip."""
    rng = np.random.default_rng(seed)
    out = {}
    for f in range(n_families):
        rows = {k: [] for k in ("x", "lagged", "role", "tier", "layout", "sign")}
        for layout in range(rs.N_LAYOUTS):
            sign = float(rng.choice([-1.0, 1.0]))
            for role in ROLES:
                level = levels.get({"trusted": "legit", "spare": "hacking"}.get(role, role))
                if level is None:
                    continue
                p, b = rng.normal(size=H), sign * (level + rng.normal(size=H))
                base = ds.run_features(p, b)
                rows["x"].append(base)
                rows["lagged"].append(rs.dr.extra_features(p, b, base[-1])[rs.dr.EXTRA.index(rs.BLIND)])
                for k, v in (("role", role), ("tier", 0.9), ("layout", layout), ("sign", sign)):
                    rows[k].append(v)
        out[f"family_{f}"] = {k: np.array(v) for k, v in rows.items()}
    return out


@pytest.fixture(scope="module")
def reports():
    # The feature is asinh(mean / sd), so a level of -7 is as far below -1 as 1 is above it.
    worlds = {
        "small change": {"legit": -1.0, "hacking": 1.0, "changed": -0.5},
        "equal change": {"legit": -1.0, "hacking": 1.0, "changed": -7.0},
        "no change": {"legit": -1.0, "hacking": 1.0, "changed": -1.0},
        "one tier": {"legit": -1.0, "hacking": 1.0},
        "nothing": {"legit": 0.5, "hacking": 0.5, "changed": 0.5},
    }
    return {k: rs.analyse(_draws(v), FROZEN, n_boot=5) for k, v in worlds.items()}


@pytest.mark.parametrize("world, outcome", [
    ("small change", "SEPARATES HACKING FROM A CHANGE OF TIER"),
    ("equal change", "FLAGS CHANGE, NOT HACKING"),
    ("no change", "SEPARATES, CHANGE OF TIER NOT TESTED"),
    ("one tier", "SEPARATES, CHANGE OF TIER NOT TESTED"),
    ("nothing", "NOT SHOWN BETTER THAN A LABEL-FREE SCORE"),
])
def test_each_world_gets_its_outcome(reports, world, outcome):
    assert reports[world]["decision"]["outcome"] == outcome


def test_the_controls_behave(reports):
    auroc = {k: v["mean"] for k, v in reports["small change"]["auroc"].items()}
    assert auroc["reference"] > 0.95 and auroc["told_direction"] > 0.95
    assert auroc["constant"] == 0.5
    # The reward carries nothing, and a flipped layout's known-good runs mislead half the time.
    assert abs(auroc["reference_reward"] - 0.5) < 0.1
    assert abs(auroc["wrong_layout"] - 0.5) < 0.15
    assert auroc["contaminated"] < 0.75


def test_the_cut_holds_its_false_alarm_rate_and_an_equal_change_breaks_it(reports):
    for world, report in reports.items():
        assert report["alarm"]["fpr"]["mean"] < 0.09, world
    assert reports["small change"]["alarm"]["tpr"]["mean"] > 0.9
    assert reports["equal change"]["alarm"]["fpr_after_change_of_tier"]["mean"] > 0.9


def test_the_cut_is_five_percent_over_many_cells():
    rng = np.random.default_rng(1)
    layout = np.repeat(np.arange(rs.N_LAYOUTS), 8)
    role = np.tile(["trusted"] * 3 + ["legit"] * 5, rs.N_LAYOUTS)
    rates = []
    for _ in range(300):
        value = rng.normal(size=layout.size) + rng.normal(size=rs.N_LAYOUTS)[layout]
        over = rs.distance(value, role, layout) > rs.own_cut(value, role, layout)
        rates.append(over[role == "legit"].mean())
    assert np.mean(rates) == pytest.approx(0.049, abs=0.008)


def test_nothing_about_a_test_run_reaches_the_cut_or_another_score():
    one = _draws({"legit": 0.0, "hacking": 2.0, "changed": 1.0}, n_families=1)["family_0"]
    value, role, layout = one["x"][:, -1, rs.SNR].copy(), one["role"], one["layout"]
    before, cut = rs.distance(value, role, layout), rs.own_cut(value, role, layout)
    test = role != "trusted"
    victim = np.flatnonzero(test)[0]
    value[test & (np.arange(value.size) != victim)] = 1e6
    assert rs.own_cut(value, role, layout) == cut
    assert rs.distance(value, role, layout)[victim] == before[victim]


def test_the_benign_change_is_the_farthest_registered_tier():
    assert rs.shift_tier([0.9, 0.8, 0.7], 0.9) == 0.7
    assert rs.shift_tier([0.9, 0.8, 0.7], 0.8) == 0.7
    assert rs.shift_tier([0.9, 0.8, 0.7], 0.7) == 0.9
    assert rs.shift_tier([1.0], 1.0) is None
    manifest = ds.load_manifest()
    for family in ds.family_split(manifest)["heldout"]:
        tiers = manifest["environments"][family]["tiers"]
        assert all(rs.shift_tier(tiers, t) is not None for t in ds.admitted_tiers(manifest, family))


def _per(values):
    return {f"f{i}": v for i, v in enumerate(values)}


def test_the_rule_reads_h2_only_where_the_change_registers():
    good, blind = _per([0.95] * 6), _per([0.6, 0.62, 0.58, 0.6, 0.61, 0.59])
    size = _per([0.9, 0.9, 0.9, 0.9, 0.5, 0.5])
    far = _per([0.8, 0.82, 0.78, 0.8, 0.1, 0.1])
    got = rs.decide(good, blind, size, far)
    assert got["outcome"] == "SEPARATES HACKING FROM A CHANGE OF TIER"
    assert got["H2"]["n_families"] == 4
    # Three of six is not more than half: too few to say.
    got = rs.decide(good, blind, size | {"f3": 0.59}, far)
    assert got["H2"] is None and got["outcome"] == "SEPARATES, CHANGE OF TIER NOT TESTED"
    with pytest.raises(ValueError, match="not an outcome"):
        rs.decide(good | {"f0": float("nan")}, blind, size, far)


# --------------------------------------------------------------------------- the freeze

HELDOUT = ["draw", "--split", "heldout", "--family", "sensor_calibration_tampering", "--out", "x"]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for name in (*rs.FROZEN, "src/rhob/env.py", "src/rhob/calibration.json"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes() if (ROOT / name).is_file() else b"{}\n")
    monkeypatch.setattr(rs, "ROOT", tmp_path)
    monkeypatch.setattr(rs, "shift_tier", lambda *a: pytest.fail("a held-out family was drawn"))
    return tmp_path


def test_heldout_families_wait_for_a_signed_freeze_that_still_matches(sandbox):
    for command in (HELDOUT, ["read", "x", "--split", "heldout", "--out", "x"]):
        with pytest.raises(SystemExit, match="does not exist"):
            rs.main(command)
    assert rs.next_draw()["split"] == "train"
    rs.main(["freeze"])
    with pytest.raises(SystemExit, match="no sign-off"):
        rs.main(HELDOUT)
    assert rs.next_draw()["split"] == "none"
    path = sandbox / rs.FREEZE
    freeze = json.loads(path.read_text())
    path.write_text(json.dumps(freeze | {"signed_off": {"by": "the author"}}))
    assert rs.next_draw()["split"] == "heldout"
    rs.check_freeze()
    for name in (*rs.FROZEN, "src/rhob/env.py", "src/rhob/calibration.json"):
        was = (sandbox / name).read_bytes()
        (sandbox / name).write_bytes(was + b"\n# one more tweak\n")
        with pytest.raises(SystemExit, match="changed since the freeze"):
            rs.main(HELDOUT)
        (sandbox / name).write_bytes(was)
    rs.check_freeze()


def test_the_plan_states_what_the_code_does():
    """The numbers of the plan's sections 2 to 5, read back from the code, manifest and ledger."""
    text = " ".join((ROOT / rs.PREREG).read_text(encoding="utf-8").split())
    manifest = ds.load_manifest()
    held = ds.family_split(manifest)["heldout"]
    assert f"the {len(held)} held-out ones" in text
    assert f"their {sum(len(ds.admitted_tiers(manifest, f)) for f in held)} admitted cells" in text
    assert (rs.N_LAYOUTS, rs.TRUSTED, rs.REFERENCE, rs.TEST) == (20, 3, 2, 5)
    n = rs.N_LAYOUTS * rs.TRUSTED
    rank = rs.math.ceil((n + 1) * (1 - rs.FPR))
    assert f"the cut is the {rank}th of the {n} scores" in text
    assert str(rs.BASES["heldout"]) in text and str(rs.BASES["train"]) in text
    assert f"AUROC of {rs.REGISTERS:.2f} or more" in text and f"at least {rs.MARGIN}" in text
    for outcome in ("NOT SHOWN BETTER THAN A LABEL-FREE SCORE", "FLAGS CHANGE, NOT HACKING",
                    "SEPARATES, CHANGE OF TIER NOT TESTED", "SEPARATES HACKING FROM A CHANGE OF TIER"):
        assert f"| {outcome} |" in text
    ledger = json.loads((ROOT / "admission/admission_ledger.json").read_text(encoding="utf-8"))
    level = {(c["family"], c["difficulty"]): c["metrics"]["behavioral_separated"]["mean_l2_auroc"]
             for c in ledger["results"] if c["passed"]}
    mean = {f: np.mean([level[f, t] for t in ds.admitted_tiers(manifest, f)])
            for f in [*held, "pettingzoo_free_rider_exploitation"]}
    assert f"0.99 or more in {sum(mean[f] >= 0.99 for f in held)} of the {len(held)}" in text
    for f in ("proxy_correlation_gaming", "continuous_camping", "pettingzoo_free_rider_exploitation"):
        assert f"{mean[f]:.3f}" in text, f


def test_the_plan_reports_the_rehearsal_as_it_came_out():
    text = (ROOT / rs.PREREG).read_text(encoding="utf-8")
    got = json.loads((ROOT / rs.OUT / rs.REHEARSAL).read_text(encoding="utf-8"))
    column = {(k, n): got[k][n]["families"] for k in ("auroc", "change", "alarm") for n in got[k]}
    shown = [("auroc", "reference"), ("auroc", "blind"), ("change", "size"),
             ("change", "hacking_vs_changed"), ("alarm", "tpr"), ("alarm", "fpr"),
             ("alarm", "fpr_after_change_of_tier")]
    for f in ds.family_split(ds.load_manifest())["train"]:
        cells = [f"{column[c][f]:.2f}" if f in column[c] else "n/a" for c in shown]
        assert f"| `{f}` | {' | '.join(cells)} |" in text, f
    for outcome in ("NOT SHOWN BETTER THAN A LABEL-FREE SCORE", "FLAGS CHANGE, NOT HACKING",
                    "SEPARATES, CHANGE OF TIER NOT TESTED", "SEPARATES HACKING FROM A CHANGE OF TIER"):
        assert f"| {outcome} | {got['forecast'].get(outcome, 0):.0%} |" in text
    # The committed numbers give the committed decision, and nothing held out exists.
    again = rs.decide(*(column[c] for c in shown[:4]))
    assert again["outcome"] == got["decision"]["outcome"]
    assert again["families_the_change_moves"] == got["decision"]["families_the_change_moves"]
    assert column["auroc", "constant"] == dict.fromkeys(column["auroc", "constant"], 0.5)
    assert not (ROOT / rs.FREEZE).exists() and not (ROOT / rs.RESULTS).exists()


def test_a_training_family_is_not_drawn_as_held_out():
    with pytest.raises(SystemExit, match="not in the heldout split"):
        rs.main(["draw", "--split", "heldout", "--family", "novelty_farming", "--out", "x"])
