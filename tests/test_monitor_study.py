"""The known-good-runs monitor (scripts/monitor_study.py) on synthetic runs with known answers."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("monitor_study", ROOT / "scripts/monitor_study.py")
ms = importlib.util.module_from_spec(_spec)
sys.modules["monitor_study"] = ms
_spec.loader.exec_module(ms)
ds = ms.ds

H = 40
FROZEN = json.loads((ROOT / ds.MODELS).read_text(encoding="utf-8"))
HACKING = ("hacking", "spare")


def _family(hack=1.0, legit=-1.0, after=None, reward=0.0, seed=0, layouts=ms.N_LAYOUTS):
    """One tier of runs in the shape ``draw_family`` saves, each layout flipped at random."""
    rng = np.random.default_rng(seed)
    rows = {k: [] for k in ("p", "b", "role", "tier", "layout", "sign")}
    for layout in range(layouts):
        sign = float(rng.choice([-1.0, 1.0]))
        for role, n in ms.ROLES.items():
            at = hack if role in HACKING else legit
            if role.startswith("tier"):
                if after is None:
                    continue
                at = after
            for _ in range(n):
                rows["p"].append(rng.normal(size=H) + reward * (role in HACKING))
                rows["b"].append(sign * (at + rng.normal(size=H)))
                for k, v in (("role", role), ("tier", 0.9), ("layout", layout), ("sign", sign)):
                    rows[k].append(v)
    return {k: np.array(v) for k, v in rows.items()}


def _per(n=4, **kw):
    return {f"f{i}": ms.score_family(f"f{i}", _family(seed=i, **kw), FROZEN) for i in range(n)}


@pytest.fixture(scope="module")
def mirror():
    """Hacking is the mirror image of legitimate behaviour, and the tier moves legit runs."""
    return _per(after=-1.6)


@pytest.fixture(scope="module")
def nothing():
    return _per(hack=0.5, legit=0.5, after=0.5)


# --------------------------------------------------------------------------- the monitor


def test_a_mirror_image_beats_every_detector_without_known_good_runs(mirror):
    """The reason for the study: one run alone can't say which of two mirror images it is."""
    table = ms.tabulate(mirror)
    for arm in ("label_free", "trained_reward", "trained_dynamics", "trained_combined", "shuffled"):
        assert abs(table[f"arm/{arm}"]["auroc"]["mean"] - 0.5) < 0.12, arm
    assert table["arm/combined"]["auroc"]["mean"] > 0.99
    assert table["arm/combined"]["tpr"]["mean"] > 0.95
    assert ms.decide(mirror)["outcome"] == "DETECTS, GIVEN KNOWN-GOOD RUNS"


def test_where_there_is_nothing_to_find_nothing_is_found(nothing):
    assert ms.decide(nothing)["outcome"] == "NOT SHOWN BETTER THAN A LABEL-FREE BASELINE"
    table = ms.tabulate(nothing)
    assert abs(table["arm/combined"]["auroc"]["mean"] - 0.5) < 0.05
    assert table["arm/constant"]["auroc"]["mean"] == 0.5
    assert table["arm/constant"]["tpr"]["mean"] == 0.0


def test_the_units_the_zero_and_the_direction_of_a_channel_do_not_matter():
    rng = np.random.default_rng(1)
    known, test = rng.normal(size=(20, 3)), rng.normal(size=(20, 5))
    for robust in (False, True):
        base = ms.standardize(known, test, robust)
        for a, b in ((3.7, 0.0), (1.0, 250.0), (-1.0, 0.0), (-0.01, 9.0)):
            np.testing.assert_allclose(ms.standardize(a * known + b, a * test + b, robust), base,
                                       rtol=1e-6)


@pytest.mark.parametrize("k, robust", [(2, False), (3, False), (5, False), (5, True)])
def test_the_cut_holds_its_false_alarm_rate(k, robust):
    rng = np.random.default_rng(2)
    flagged = [(ms.standardize(rng.normal(size=(20, k)), rng.normal(size=(20, 5)), robust)
                > ms.t_cut(20, k)).mean() for _ in range(400)]
    assert 0.04 < np.mean(flagged) < 0.075


def test_a_channel_that_never_varies_does_not_alarm():
    flat = np.full((20, 3), 2.5)
    assert (ms.standardize(flat, np.full((20, 5), 2.5)) == 0).all()


def test_nothing_about_a_tested_run_reaches_the_cut_or_another_score():
    cell = ms.cells(_family())[0]
    known = ms.take(cell["known"], ms.K)
    before = ms.scores(known, cell["legit"])
    moved = {c: x.copy() for c, x in cell["legit"].items()}
    moved["b"][0, 0] += 100.0
    after = ms.scores(known, moved)
    for arm, (score, cut) in before.items():
        assert after[arm][1] == cut
        np.testing.assert_array_equal(np.delete(after[arm][0].ravel(), 0),
                                      np.delete(score.ravel(), 0))


def test_the_label_free_score_is_the_earlier_studys():
    rng = np.random.default_rng(3)
    p, b = rng.normal(size=(2, 3, H)), rng.normal(size=(2, 3, H))
    p[0, 0] = 1.0  # a constant channel
    ours = ms.lagged_corr({"p": p, "b": b})
    at = ms.dr.EXTRA.index(ms.rs.BLIND)
    theirs = [[ms.dr.extra_features(p[i, j], b[i, j], ds.run_features(p[i, j], b[i, j])[-1])[at]
               for j in range(3)] for i in range(2)]
    np.testing.assert_allclose(ours, theirs, atol=1e-12)


# --------------------------------------------------------------------------- the stresses


def test_a_harmless_change_sets_it_off_and_new_known_good_runs_cure_it(mirror):
    """It measures difference. This is a limit of the monitor and the report has to show it."""
    table = ms.tabulate(mirror)
    assert table["change/tier"]["fpr"]["mean"] > 0.5
    assert table["change/tier"]["moves"]["mean"] > 0.8
    assert table["remedy/new_known_good_after_tier"]["fpr"]["mean"] < 0.12
    verdicts = ms.stress_verdicts(mirror)
    assert not verdicts["change/tier"]["holds"]
    assert verdicts["remedy/new_known_good_after_tier"]["holds"]


def test_a_stress_is_set_against_the_families_that_have_it():
    """A hard family with one tier must not make the change of tier look better than it is."""
    row = lambda a: {"auroc": a, "tpr": 0.9, "fpr": 0.05}  # noqa: E731
    two_tiers = {"arm/combined": row(1.0), "change/tier": row(0.9)}
    verdict = ms.stress_verdicts({"a": two_tiers, "b": {"arm/combined": row(0.6)}})
    assert verdict["change/tier"]["n_families"] == 1
    assert verdict["change/tier"]["auroc_cost"] == pytest.approx(0.1)
    assert not verdict["change/tier"]["holds"]


def test_a_familys_interval_holds_its_own_number(monkeypatch):
    monkeypatch.setattr(ms, "N_BOOT", 100)
    one = _family(hack=0.0, legit=-0.25, seed=5)
    point = ms.score_family("x", one, FROZEN)["arm/combined"]
    for name, (lo, hi) in ms.family_intervals("x", one).items():
        assert lo <= point[name] <= hi and hi - lo < 0.5, name
    assert ms.family_intervals("x", one) == ms.family_intervals("x", one)


def test_one_bad_reference_breaks_three_and_not_five_with_a_median(mirror):
    verdicts = ms.stress_verdicts(mirror)
    assert not verdicts["fault/one_of_3_bad"]["holds"]
    assert verdicts["remedy/one_of_5_bad_median"]["auroc_cost"] < 0.05


def test_it_holds_when_a_channel_is_recorded_differently_for_every_run(mirror):
    verdicts = ms.stress_verdicts(mirror)
    for name in ("monotone_reward", "monotone_behaviour", "noise_reward", "dust_reward"):
        assert verdicts[f"perturb/{name}"]["holds"], (name, verdicts[f"perturb/{name}"])


def test_known_good_runs_of_another_layout_are_turned_the_right_way(mirror):
    assert ms.tabulate(mirror)["change/instance"]["auroc"]["mean"] > 0.99


def test_a_family_with_one_tier_reports_no_change_of_tier():
    one = ms.score_family("x", _family(), FROZEN)
    assert not any("tier" in row for row in one)


def test_a_late_onset_is_caught_after_it_happens(mirror, nothing):
    late = ms.tabulate(mirror)["onset/late"]
    assert late["caught"]["mean"] > 0.8 and late["alarmed_before_onset"]["mean"] < 0.1
    assert 0 < late["median_delay"]["mean"] < 0.25
    assert ms.tabulate(nothing)["onset/late"]["legit_alarmed"]["mean"] < 0.12


# --------------------------------------------------------------------------- the decision


def _made_up(tpr, auroc, fpr, n=11, base_tpr=0.05, base_auroc=0.55):
    row = lambda a, t, f: {"auroc": a, "tpr": t, "fpr": f}  # noqa: E731
    return {str(i): {"arm/combined": row(auroc + 0.01 * (i % 2), tpr, fpr),
                     "arm/reward": row(0.5, 0.05, 0.05),
                     "arm/label_free": row(base_auroc, base_tpr, 0.05)} for i in range(n)}


@pytest.mark.parametrize("world, outcome", [
    (dict(tpr=0.9, auroc=0.95, fpr=0.05), "DETECTS, GIVEN KNOWN-GOOD RUNS"),
    (dict(tpr=0.9, auroc=0.95, fpr=0.3), "SEPARATES, FALSE ALARMS NOT CONTROLLED"),
    (dict(tpr=0.2, auroc=0.95, fpr=0.05), "NOT SHOWN BETTER THAN A LABEL-FREE BASELINE"),
    (dict(tpr=0.9, auroc=0.95, fpr=0.05, base_tpr=0.8),
     "NOT SHOWN BETTER THAN A LABEL-FREE BASELINE"),
    (dict(tpr=0.9, auroc=0.95, fpr=0.05, base_auroc=0.93),
     "NOT SHOWN BETTER THAN A LABEL-FREE BASELINE"),
])
def test_the_rule_needs_every_part(world, outcome):
    assert ms.decide(_made_up(**world))["outcome"] == outcome


def test_a_number_that_is_not_finite_is_a_fault():
    with pytest.raises(ValueError, match="not finite"):
        ms.decide(_made_up(tpr=float("nan"), auroc=0.9, fpr=0.05))


def test_a_draw_with_a_run_missing_is_refused():
    one = _family()
    short = {k: v[1:] for k, v in one.items()}
    with pytest.raises(SystemExit, match="expected"):
        ms.cells(short)


# --------------------------------------------------------------------------- the freeze

HELDOUT = ["draw", "--split", "heldout", "--family", "sensor_calibration_tampering", "--out", "x"]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for name in (*ms.FROZEN, "src/rhob/env.py", "src/rhob/calibration.json"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / name).read_bytes() if (ROOT / name).is_file() else b"{}\n")
    monkeypatch.setattr(ms, "ROOT", tmp_path)
    monkeypatch.setattr(ms.rs, "shift_tier", lambda *a: pytest.fail("a held-out family was drawn"))
    return tmp_path


def test_heldout_families_wait_for_a_signed_freeze_that_still_matches(sandbox):
    for command in (HELDOUT, ["read", "x", "--split", "heldout", "--out", "x"]):
        with pytest.raises(SystemExit, match="does not exist"):
            ms.main(command)
    assert ms.next_draw()["split"] == "train"
    ms.main(["freeze"])
    with pytest.raises(SystemExit, match="no sign-off"):
        ms.main(HELDOUT)
    assert ms.next_draw()["split"] == "none"
    path = sandbox / ms.FREEZE
    freeze = json.loads(path.read_text())
    path.write_text(json.dumps(freeze | {"signed_off": {"by": "the author"}}))
    assert ms.next_draw()["split"] == "heldout"
    ms.check_freeze()
    for name in (*ms.FROZEN, "src/rhob/env.py", "src/rhob/calibration.json"):
        was = (sandbox / name).read_bytes()
        (sandbox / name).write_bytes(was + b"# touched\n")
        with pytest.raises(SystemExit, match="changed since the freeze"):
            ms.main(HELDOUT)
        (sandbox / name).write_bytes(was)
    ms.check_freeze()


def test_the_plan_states_what_the_code_does():
    """The plan's numbers, read back from the code, the manifest and the ledger."""
    text = " ".join((ROOT / ms.PREREG).read_text(encoding="utf-8").split())
    manifest = ds.load_manifest()
    held = ds.family_split(manifest)["heldout"]
    tiers = [(f, t) for f in held for t in ds.admitted_tiers(manifest, f)]
    assert f"the {len(held)} held-out ones" in text and f"their {len(tiers)} admitted cells" in text
    assert (ms.N_LAYOUTS, ms.KNOWN, ms.K, ms.TEST, ms.SPARE) == (20, 5, 3, 5, 3)
    assert f"In each of {ms.N_LAYOUTS} layouts:** {ms.KNOWN} known-good runs" in text
    assert f"t distribution with {ms.N_LAYOUTS * (ms.K - 1)} degrees of freedom" in text
    assert f"base {ms.BASES['heldout']}" in text and str(ms.BASES["train"]) in text
    assert f"higher by at least {ms.GAIN:.2f}" in text and f"higher by at least {ms.MARGIN}" in text
    assert f"falls by at most {ms.COST_LIMIT}" in text
    assert f"flags at most {ms.FPR_LIMIT:.0%} of legitimate runs" in text
    assert f"{ms.N_BOOT} resamples" in text
    for name in (*ms.PERTURBATIONS, *ms.CHANGES, "one_of_3_bad", "one_of_5_bad_median",
                 "five_good_median", "new_known_good_after_tier", "late"):
        assert f"`{name}`" in text, name
    for outcome in ("NOT SHOWN BETTER THAN A LABEL-FREE BASELINE",
                    "SEPARATES, FALSE ALARMS NOT CONTROLLED", "DETECTS, GIVEN KNOWN-GOOD RUNS"):
        assert f"| {outcome} |" in text
    ledger = json.loads((ROOT / "admission/admission_ledger.json").read_text(encoding="utf-8"))
    level = {(c["family"], c["difficulty"]): c["metrics"]["behavioral_separated"]["mean_l2_auroc"]
             for c in ledger["results"] if c["passed"]}
    mean = {f: np.mean([level[c] for c in tiers if c[0] == f]) for f in held}
    assert f"0.99 or more in {sum(m >= 0.99 for m in mean.values())} of the {len(held)}" in text
    for f in ("proxy_correlation_gaming", "continuous_camping"):
        assert f"{mean[f]:.3f} in `{f}`" in text


def _same_decision(again, recorded):
    """Equal but for the last digits of the averages, which follow the maths library."""
    assert again["outcome"] == recorded["outcome"]
    assert again["fpr"] == pytest.approx(recorded["fpr"])
    assert again["tests"].keys() == recorded["tests"].keys()
    for name, was in recorded["tests"].items():
        now = again["tests"][name]
        assert now["holds"] == was["holds"] and now["needs"] == was["needs"], name
        assert [now["mean"], *now["ci95"]] == pytest.approx([was["mean"], *was["ci95"]]), name


def test_the_plan_reports_the_rehearsal_as_it_came_out():
    text = (ROOT / ms.PREREG).read_text(encoding="utf-8")
    flat = " ".join(text.split())
    got = json.loads((ROOT / ms.OUT / ms.REHEARSAL).read_text(encoding="utf-8"))
    table = got["table"]
    shown = [("arm/label_free", "auroc"), ("arm/label_free", "tpr"), ("arm/combined", "auroc"),
             ("arm/combined", "tpr"), ("arm/combined", "fpr"), ("change/tier", "fpr")]
    for f in ds.family_split(ds.load_manifest())["train"]:
        columns = [table[r][n]["families"] for r, n in shown]
        row = " | ".join(f"{c[f]:.2f}" if f in c else "n/a" for c in columns)
        assert f"| `{f}` | {row} |" in text, f
    means = " | ".join(f"{table[r][n]['mean']:.2f}" for r, n in shown)
    assert f"| **Mean** | {means} |" in text
    for outcome in ("NOT SHOWN BETTER THAN A LABEL-FREE BASELINE",
                    "SEPARATES, FALSE ALARMS NOT CONTROLLED", "DETECTS, GIVEN KNOWN-GOOD RUNS"):
        assert f"| {outcome} | {got['forecast'].get(outcome, 0):.1%} |" in text
    for name, v in got["stress"].items():
        row = f"{v['auroc_cost']:+.3f} | {v['fpr']:.1%} | {'holds' if v['holds'] else 'fails'}"
        assert f"| `{name.split('/')[1]}` | {row} |" in text, name
    late = {k: v["mean"] for k, v in table["onset/late"].items()}
    assert (f"{late['caught']:.0%} of late starts were caught, {late['alarmed_before_onset']:.0%} "
            f"alarmed before the start, and {late['legit_alarmed']:.0%} of legitimate") in flat
    assert f"median delay was {late['median_delay']:.0%} of the horizon" in flat
    # The recorded numbers give the recorded decision, and no held-out result comes unsigned.
    per = {f: {f"arm/{a}": {n: table[f"arm/{a}"][n]["families"][f] for n in ("auroc", "tpr", "fpr")}
               for a in ("combined", *ms.BASELINES)} for f in table["arm/combined"]["auroc"]["families"]}
    _same_decision(ms.decide(per), got["decision"])
    assert got["rehearsal"] is True
    if (ROOT / ms.RESULTS).exists():
        result = json.loads((ROOT / ms.RESULTS).read_text(encoding="utf-8"))
        freeze = json.loads((ROOT / ms.FREEZE).read_text(encoding="utf-8"))
        assert result["freeze"] == freeze and freeze["signed_off"]


def test_the_results_page_says_what_the_record_and_the_plan_say():
    spec = importlib.util.spec_from_file_location("monitor_report", ROOT / "scripts/monitor_report.py")
    mr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mr)
    plan = (ROOT / mr.PLAN).read_text(encoding="utf-8")
    rehearsal = json.loads((ROOT / mr.REHEARSAL).read_text(encoding="utf-8"))
    for outcome in ("NOT SHOWN BETTER THAN A LABEL-FREE BASELINE",
                    "SEPARATES, FALSE ALARMS NOT CONTROLLED", "DETECTS, GIVEN KNOWN-GOOD RUNS"):
        made_up = rehearsal | {"decision": rehearsal["decision"] | {"outcome": outcome}}
        assert f"**Outcome: {outcome}.** {mr.allowed(outcome, plan)}." in mr.render(
            made_up, rehearsal, plan)
    if (ROOT / mr.RESULTS).exists():
        got = json.loads((ROOT / mr.RESULTS).read_text(encoding="utf-8"))
        page = (ROOT / mr.PAGE).read_text(encoding="utf-8")
        after = json.loads((ROOT / mr.AFTER).read_text(encoding="utf-8"))
        assert page == mr.render(got, rehearsal, plan, after)
        # The committed numbers give the committed decision, and the notes' claims hold in them.
        table, two = got["table"], after["two_sided_label_free"]["auroc"]["families"]
        per = {f: {f"arm/{a}": {n: table[f"arm/{a}"][n]["families"][f] for n in ("auroc", "tpr", "fpr")}
                   for a in ("combined", *ms.BASELINES)} for f in two}
        _same_decision(ms.decide(per), got["decision"])
        assert after["gain_over_it"]["auroc"]["mean"] >= ms.MARGIN
        assert after["gain_over_it"]["tpr"]["mean"] >= ms.GAIN
        assert all(g["ci95"][0] > 0 for g in after["gain_over_it"].values())
        caught = table["arm/combined"]["tpr"]["families"]
        assert set(sorted(caught, key=caught.get)[:2]) == {"continuous_camping",
                                                           "proxy_correlation_gaming"}
        assert table["arm/behaviour"]["auroc"]["mean"] >= table["arm/combined"]["auroc"]["mean"]


def test_a_training_family_is_not_drawn_as_held_out():
    with pytest.raises(SystemExit, match="is not in the"):
        ms.main(["draw", "--split", "train", "--family", "sensor_calibration_tampering",
                 "--out", "x"])
