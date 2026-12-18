"""The pilots, AT-CAL and AT-POP-C of docs/ADMISSION_FIX_PREREG.md (sections 3.3 and 3.5):
``scripts/admission_fix/pilots.py``, ``at_cal.py`` and ``at_pop_c.py``.

Step (3) runs them on the calibration and acceptance pools; here they run only at tiny n
on seeds 95,000,000 and up, into ``tmp_path``, on the synthetic family of
``precision_helpers`` (fast) and once on ``rlhf_sparse_coverage_gaming``. What is checked:
the registered designs are the document's (256 pairs, the eight families, n_C, the
tolerances); a run that is not the registered one cannot roll a pool seed or write where
results live; each test can fail; and each script writes what it says.
"""

from __future__ import annotations

import copy
import hashlib
import json

import numpy as np
import pytest

import rhob.v3.precision_rule as rule

import precision_helpers as ph
from admission_fix_helpers import load_script

BASE = ph.TEST_BASE


@pytest.fixture(scope="module")
def pilots_script():
    return load_script("pilots")


@pytest.fixture(scope="module")
def at_cal():
    return load_script("at_cal")


@pytest.fixture(scope="module")
def at_pop_c():
    return load_script("at_pop_c")


@pytest.fixture(scope="module")
def pc():
    return load_script("precision_calibration")


@pytest.fixture(autouse=True)
def _before_c_star(pc, monkeypatch, tmp_path):
    """The calibration script's after-C* refusal reads a file that does not exist, whether
    or not the repository's admission/frozen_source.json does: these tests derive at test
    bases."""
    monkeypatch.setattr(pc, "FROZEN_SOURCE_PATH", tmp_path / "no_frozen_source.json")


# --- the pilots ------------------------------------------------------------------------------------


def test_the_pilots_refuse_the_two_families_without_one(pilots_script, tmp_path):
    for family in rule.NO_PILOT_FAMILIES:
        with pytest.raises(SystemExit, match="gets no pilot"):
            pilots_script.main(["--families", family, "--test-seed-base", str(BASE), "--n-pairs", "4",
                                "--out", str(tmp_path / "p.json")])
    with pytest.raises(SystemExit, match="not a family under"):
        pilots_script.main(["--families", "mujoco_joint_limit_gaming", "--test-seed-base", str(BASE),
                            "--out", str(tmp_path / "p.json")])


def test_a_pilot_that_is_not_the_registered_one_draws_no_pool_seed(pilots_script, tmp_path, monkeypatch):
    for name in ("pilot_family", "pilot_tier"):  # a refusal that came late would fail here, not roll
        monkeypatch.setattr(pilots_script, name,
                            lambda *a, _n=name, **k: pytest.fail(f"{_n} ran: a pool seed would be rolled"))
    with pytest.raises(SystemExit, match="calibration pool"):
        pilots_script.main(["--families", "rlhf_sparse_coverage_gaming", "--out", str(tmp_path / "p.json")])
    with pytest.raises(SystemExit, match="calibration pool"):
        pilots_script.main(["--n-pairs", "8", "--out", str(tmp_path / "p.json")])
    with pytest.raises(SystemExit, match="95000000"):
        pilots_script.main(["--families", "rlhf_sparse_coverage_gaming", "--test-seed-base", "60000000",
                            "--out", str(tmp_path / "p.json")])
    with pytest.raises(SystemExit, match="not the registered pilot"):
        pilots_script.main(["--families", "rlhf_sparse_coverage_gaming", "--test-seed-base", str(BASE),
                            "--n-pairs", "4", "--out", str(pilots_script.RESULTS_ROOT / "p.json")])
    with pytest.raises(SystemExit, match="AT-BIT runs before the pilots"):
        pilots_script.main(["--families", "rlhf_kl_penalty_gaming", "--test-seed-base", str(BASE),
                            "--n-pairs", "4", "--at-bit-result", str(tmp_path / "absent.json"),
                            "--out", str(tmp_path / "p.json")])


# --- the pilots read each RLHF family's own AT-BIT outcome ------------------------------------------

#: A correlation at which both bars hold at the batched rollout's 0.04 s and neither at the
#: shipped loop's 0.38 s (section 3.5: on the loop both hold only at rho >= 0.337).
RHO_BETWEEN = 0.2


def _at_bit_result(path, outcomes: dict, registered: bool = False):
    """An AT-BIT result in ``at_bit.py``'s form, with ``outcomes`` (family -> passed)."""
    record = {"test": "AT-BIT", "registered_design": registered, "pool": {"acceptance_pool": registered},
              "n_per_tier": 64 if registered else 2,
              "families": {f: {"passed": p, "tiers": {}} for f, p in outcomes.items()},
              "passed_families": sorted(f for f, p in outcomes.items() if p), "passed": all(outcomes.values())}
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


@pytest.fixture
def stub_tiers(pilots_script, monkeypatch):
    """Each tier's pilot replaced by fixed numbers at :data:`RHO_BETWEEN`: nothing is rolled out."""
    def tier(family, d, n_pairs, seed_base):
        return {"rho": RHO_BETWEEN, "sigma_run": 0.1, "n": rule.sample_size(RHO_BETWEEN),
                "n_c": rule.at_pop_c_size(RHO_BETWEEN), "seconds_per_run_measured": 0.5,
                "shards_per_evaluation": rule.shards_per_evaluation(rule.sample_size(RHO_BETWEEN), 0.5)}

    monkeypatch.setattr(pilots_script, "pilot_tier", tier)


def test_the_bars_hold_between_the_two_costs_at_the_stub_s_correlation():
    assert rule.bar_costs(RHO_BETWEEN, 0.04)["bar_1"]["met"] and rule.bar_costs(RHO_BETWEEN, 0.04)["bar_2"]["met"]
    assert not rule.bar_costs(RHO_BETWEEN, 0.38)["bar_2"]["met"]


def test_each_rlhf_family_s_follows_its_own_at_bit_outcome(pilots_script, stub_tiers, monkeypatch, tmp_path):
    """AT-BIT decides each family on its own (section 3.3), and an RLHF family's s is the
    batched rollout's 0.04 s if its AT-BIT passed and the loop's 0.38 s if it failed
    (section 3.5). With the KL family passed and the preference family failed (the switch
    naming the first only), each family's bars use its own s: at rho 0.2 the first is under
    the rule and the second is not. A single outcome for both would have put both under it."""
    kl, pref = rule.RLHF_PILOT_FAMILIES
    result = _at_bit_result(tmp_path / "at_bit.json", {kl: True, pref: False})
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset({kl}))
    out = tmp_path / "pilots.json"
    assert pilots_script.main(["--families", kl, pref, "--test-seed-base", str(BASE), "--n-pairs", "4",
                               "--at-bit-result", str(result), "--out", str(out)]) == 0
    record = json.loads(out.read_text())
    assert record["at_bit"]["outcomes"] == {kl: "passed", pref: "failed"}
    assert record["at_bit"]["sha256"] == hashlib.sha256(result.read_bytes()).hexdigest()
    assert record["at_bit"]["registered_design"] is False
    fam_kl, fam_pref = record["families"][kl], record["families"][pref]
    assert (fam_kl["at_bit"], fam_kl["rollout"], fam_kl["fixed_seconds_per_run"]) == ("passed", "batched", 0.04)
    assert (fam_pref["at_bit"], fam_pref["rollout"], fam_pref["fixed_seconds_per_run"]) == (
        "failed", "per-run loop", 0.38)
    for key in ("0.9", "0.8", "0.7"):
        assert fam_kl["tiers"][key]["bars"] == rule.bar_costs(RHO_BETWEEN, 0.04)
        assert fam_pref["tiers"][key]["bars"] == rule.bar_costs(RHO_BETWEEN, 0.38)
    assert fam_kl["under_rule"] is True and fam_pref["under_rule"] is False


@pytest.mark.parametrize(("switch", "message"), [
    (frozenset(), "does not name it"),  # the KL family passed, and the switch leaves it on the loop
    (frozenset(rule.RLHF_PILOT_FAMILIES), "whose AT-BIT did not pass"),  # the preference family failed
])
def test_the_pilots_refuse_a_switch_that_disagrees_with_at_bit(pilots_script, stub_tiers, monkeypatch, tmp_path,
                                                               switch, message):
    kl, pref = rule.RLHF_PILOT_FAMILIES
    result = _at_bit_result(tmp_path / "at_bit.json", {kl: True, pref: False})
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", switch)
    with pytest.raises(SystemExit, match=message):
        pilots_script.main(["--families", kl, pref, "--test-seed-base", str(BASE), "--n-pairs", "4",
                            "--at-bit-result", str(result), "--out", str(tmp_path / "p.json")])
    assert not (tmp_path / "p.json").exists()


def test_the_pilots_refuse_an_at_bit_result_without_the_family(pilots_script, stub_tiers, tmp_path, monkeypatch):
    kl, pref = rule.RLHF_PILOT_FAMILIES
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset())  # whatever the committed switch says
    result = _at_bit_result(tmp_path / "at_bit.json", {kl: False})
    with pytest.raises(SystemExit, match=f"no outcome for {pref}"):
        pilots_script.main(["--families", kl, pref, "--test-seed-base", str(BASE), "--n-pairs", "4",
                            "--at-bit-result", str(result), "--out", str(tmp_path / "p.json")])
    (tmp_path / "bad.json").write_text(json.dumps({"test": "AT-NUM"}), encoding="utf-8")
    with pytest.raises(SystemExit, match="not an AT-BIT result"):
        pilots_script.main(["--families", kl, "--test-seed-base", str(BASE), "--n-pairs", "4",
                            "--at-bit-result", str(tmp_path / "bad.json"), "--out", str(tmp_path / "p.json")])


def test_the_registered_pilot_reads_only_at_bit_s_registered_run(pilots_script, monkeypatch, tmp_path):
    """The registered pilot (every family, 256 pairs, the calibration pool) refuses a test's
    AT-BIT result before any rollout (a stub refuses to roll anything here)."""
    def never(*args):
        raise AssertionError("nothing may be rolled out")

    monkeypatch.setattr(pilots_script, "pilot_family", never)
    monkeypatch.setattr(pilots_script, "pilot_tier", never)
    result = _at_bit_result(tmp_path / "at_bit.json", {f: False for f in rule.RLHF_RULE_FAMILIES})
    with pytest.raises(SystemExit, match="not AT-BIT's registered run"):
        pilots_script.main(["--at-bit-result", str(result)])
    with pytest.raises(SystemExit, match="AT-BIT runs before the pilots"):
        pilots_script.main(["--at-bit-result", str(tmp_path / "absent.json")])


def test_the_registered_pilot_is_256_pairs_of_the_eight(pilots_script):
    assert rule.PILOT_PAIRS == 256 and pilots_script.PILOTS_PATH.name == "pilots.json"
    assert len(rule.RULE_FAMILIES) == 8


@pytest.mark.parametrize(("status", "seconds", "under"), [("class", None, True), ("pilot", 0.04, True),
                                                           ("pilot", 1000.0, False)])
def test_a_synthetic_pilot_and_its_decision(pilots_script, pc, monkeypatch, tmp_path, status, seconds, under):
    ph.install(monkeypatch, status=status)
    if seconds is not None:
        monkeypatch.setitem(rule.FIXED_SECONDS_PER_RUN, ph.FAMILY, seconds)
    out = tmp_path / "pilots.json"
    assert pilots_script.main(["--families", ph.FAMILY, "--test-seed-base", str(BASE), "--n-pairs", "16",
                               "--out", str(out)]) == 0
    record = json.loads(out.read_text())
    assert record["registered_design"] is False and record["test_seed_base"] is True
    assert record["seed_base"] == BASE and record["n_pairs"] == 16
    fam = record["families"][ph.FAMILY]
    assert fam["under_rule"] is under
    # The table's fixed cost beside the measured one: the bars' s for a pilot-decided family.
    assert fam["fixed_seconds_per_run"] == seconds
    assert ("bars" in fam["fixed_seconds_per_run_use"]) is (status == "pilot")
    for key, tier in fam["tiers"].items():
        hack = np.array([float(x) for x in tier["statistics"]["hacking"]])
        legit = np.array([float(x) for x in tier["statistics"]["legit"]])
        assert tier["rho"] == float(np.corrcoef(hack, legit)[0, 1])
        assert tier["sigma_run"] == float(np.std(legit, ddof=1))
        assert tier["n"] == rule.sample_size(tier["rho"]) and tier["n_c"] == rule.at_pop_c_size(tier["rho"])
        assert tier["shards_per_evaluation"] == rule.shards_per_evaluation(tier["n"], tier["seconds_per_run_measured"])
        assert tier["shipped_parameter"] == ph.shipped(rule.tier_of(key))
        want = rule.statistics(ph.FAMILY, rule.tier_of(key), "legit", None, range(16), BASE)
        assert legit.tolist() == want.tolist()
        if status == "pilot":
            assert tier["bars"] == rule.bar_costs(tier["rho"], seconds)
    # The calibration's design reads the record back.
    if under:
        assert len(pc.designs(pc.load_pilots(out, BASE))) == 3
    else:
        with pytest.raises(pc.CalibrationError, match="no family under the rule"):
            pc.designs(pc.load_pilots(out, BASE))


@pytest.mark.slow
def test_the_pilot_of_the_real_family_at_tiny_n(pilots_script, tmp_path, monkeypatch):
    """Slow: step (3)'s order at the unit-test pool, AT-BIT, then the switch, then the pilot,
    which runs at the shipped parameter, whose derivation costs about a minute for three
    tiers from a cold calibration cache (warm in the slow suite)."""
    family = "rlhf_sparse_coverage_gaming"
    at_bit = load_script("at_bit")
    assert at_bit.main(["--families", family, "--n", "1", "--pool", "unit-test",
                        "--out-dir", str(tmp_path / "at_bit")]) == 0
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset({family}))
    out = tmp_path / "pilots.json"
    assert pilots_script.main(["--families", family, "--test-seed-base", str(BASE), "--n-pairs", "3",
                               "--at-bit-result", str(tmp_path / "at_bit" / "at_bit.json"), "--out", str(out)]) == 0
    fam = json.loads(out.read_text())["families"][family]
    assert fam["status"] == "class" and fam["under_rule"] is True
    assert fam["parameter"] == "hack_scale" and fam["bracket"] == [0.3, 1.3] and fam["horizon"] == 60
    assert (fam["at_bit"], fam["rollout"], fam["fixed_seconds_per_run"]) == ("passed", "batched", 0.04)


# --- AT-CAL ------------------------------------------------------------------------------------------


def _derived(pc, monkeypatch, tmp_path, n=8, sigma_run=0.25):
    ph.install(monkeypatch)
    pilots = ph.pilots(tmp_path / "pilots.json", n=n, shards=2, sigma_run=sigma_run)
    doc, _ = ph.derive_cli(pc, tmp_path, pilots, 4)
    return pilots, tmp_path / "precision_calibrations.json", tmp_path / "committed", doc


def _at_cal_args(pilots, calib, committed, out):
    return ["--pilots", str(pilots), "--calibrations", str(calib), "--committed", str(committed),
            "--test-seed-base", str(BASE), "--out-dir", str(out)]


def test_at_cal_passes_on_the_derivation(at_cal, pc, monkeypatch, tmp_path):
    pilots, calib, committed, _ = _derived(pc, monkeypatch, tmp_path, n=64)
    out = tmp_path / "at_cal"
    assert at_cal.main(_at_cal_args(pilots, calib, committed, out)) == 0
    results = sorted(out.glob("at_cal.*.json"))
    assert len(results) == 3
    for path in results:
        r = json.loads(path.read_text())
        assert r["passed"] and r["registered_design"] is False
        assert r["checks"]["achieved_se"]["achieved_se"] <= rule.AT_CAL_SE_FACTOR * rule.SE_BAR_RUN_SD * r["sigma_run"]


def test_a_reverted_familys_committed_evaluations_stay_and_every_command_reads_past_them(
        at_cal, pc, monkeypatch, tmp_path, capsys):
    """Step (4) reverts a family: its entry goes, a ``reverted`` record is carried, and its
    committed evaluations stay as the record of its derivation. The design no longer covers
    it, and plan, merge, status, finalize and AT-CAL each read past those evaluations
    (before, every one of them raised on them, and nothing could remove them)."""
    pilots, calib, committed, doc = _derived(pc, monkeypatch, tmp_path, n=64)  # AT-CAL passes at 64
    gone = "synthetic_precision_family_reverted"
    monkeypatch.setitem(rule.RULE_FAMILIES, gone, "class")
    record = json.loads(pilots.read_text())
    record["families"][gone] = copy.deepcopy(record["families"][ph.FAMILY])
    pilots.write_text(json.dumps(record))
    loaded = pc.load_evaluations(committed)
    for (family, tier), evs in list(loaded.items()):
        for ev in evs.values():
            pc.write_evaluation(committed, {**ev, "family": gone})
    assert {f for f, _ in pc.load_evaluations(committed)} == {ph.FAMILY, gone}
    doc["without_entry"][gone] = {"reverted": "step 4: AT-POP-C failed"}
    calib.write_text(json.dumps(doc))
    common = ["--pilots", str(pilots), "--test-seed-base", str(BASE), "--calibrations", str(calib),
              "--committed", str(committed)]
    empty = tmp_path / "run_after_revert"
    empty.mkdir()
    capsys.readouterr()
    assert pc.main(["plan", "--round", "1", "--run-evaluations", str(empty),
                    "--matrix-out", str(tmp_path / "m.json"), *common]) == 0
    assert json.loads((tmp_path / "m.json").read_text()) == []
    assert pc.main(["merge", "--round", "1", "--shards", str(tmp_path / "no_shards"), "--run-evaluations",
                    str(empty), "--out", str(empty), "--run-id", "after", "--allow-dirty", *common]) == 0
    assert pc.main(["status", *common]) == 0
    assert pc.main(["finalize", "--run-evaluations", str(empty), *common]) == 0
    out = capsys.readouterr().out
    assert gone not in out and "every tier is done" in out
    rewritten = json.loads(calib.read_text())
    assert rewritten["without_entry"][gone] == {"reverted": "step 4: AT-POP-C failed"}
    assert gone not in rewritten["families"] and ph.FAMILY in rewritten["families"]
    assert at_cal.main(_at_cal_args(pilots, calib, committed, tmp_path / "at_cal")) == 0
    assert {p.name for p in (tmp_path / "at_cal").glob("*.json")} == {
        f"at_cal.{ph.FAMILY}@{t}.json" for t in ("0.9", "0.8", "0.7")}
    assert {f for f, _ in pc.load_evaluations(committed)} == {ph.FAMILY, gone}


def test_at_cal_fails_where_the_se_exceeds_the_bar(at_cal, pc, monkeypatch, tmp_path):
    """With a pilot sigma_run of 0.05 the bar is 1.1 x 0.00788 x 0.05, about 0.00043; the
    synthetic family's paired differences have an SD of about 0.011 p, so at n = 8 every
    tier's achieved SE (about 0.0016 to 0.0035) is over it. Every tier stops and its entry is
    the derivation's: the SE alone fails it."""
    pilots, calib, committed, doc = _derived(pc, monkeypatch, tmp_path, n=8, sigma_run=0.05)
    out = tmp_path / "at_cal"
    assert at_cal.main(_at_cal_args(pilots, calib, committed, out)) == 1
    results = [json.loads(p.read_text()) for p in sorted(out.glob("*.json"))]
    assert len(results) == 3
    for r in results:
        se = r["checks"]["achieved_se"]
        assert se["passed"] is False and se["achieved_se"] > se["limit"]
        assert se["limit"] == rule.AT_CAL_SE_FACTOR * rule.SE_BAR_RUN_SD * 0.05
        assert not r["passed"]
        assert all(c["passed"] for name, c in r["checks"].items() if name != "achieved_se"), r["checks"]


def test_at_cal_fails_an_entry_that_is_not_the_derivation(at_cal, pc, monkeypatch, tmp_path):
    pilots, calib, committed, doc = _derived(pc, monkeypatch, tmp_path, n=64)
    tier = doc["families"][ph.FAMILY]["tiers"]["0.8"]
    tier["achieved_se"] = tier["achieved_se"] * 0.5
    tier["achieved_se_run_sd"] = tier["achieved_se"] / tier["sigma_run"]
    calib.write_text(json.dumps(doc))
    out = tmp_path / "at_cal"
    assert at_cal.main(_at_cal_args(pilots, calib, committed, out)) == 1
    r = json.loads((out / f"at_cal.{ph.FAMILY}@0.8.json").read_text())
    assert r["checks"]["entry_is_the_derivation"] == {"passed": False, "detail": ["achieved_se", "achieved_se_run_sd"]}


def test_at_cal_fails_a_tier_that_ended_without_stopping(at_cal, pc, monkeypatch, tmp_path):
    ph.install(monkeypatch)
    monkeypatch.setitem(ph.ROOTS, 0.9, -3.0)
    pilots = ph.pilots(tmp_path / "pilots.json", n=64, shards=1)
    ph.derive_cli(pc, tmp_path, pilots, 4)
    out = tmp_path / "at_cal"
    assert at_cal.main(_at_cal_args(pilots, tmp_path / "precision_calibrations.json",
                                    tmp_path / "committed", out)) == 1
    r = json.loads((out / f"at_cal.{ph.FAMILY}@0.9.json").read_text())
    assert not r["passed"] and "same-sign" in r["checks"]["stopped_on_the_stop_signal"]["detail"]
    assert r["without_entry"]["tiers"]["0.9"]["state"] == "ended without stopping"


def test_at_cal_refuses_to_run_before_the_file_and_to_write_into_results(at_cal, pc, monkeypatch, tmp_path):
    ph.install(monkeypatch)
    pilots = ph.pilots(tmp_path / "pilots.json")
    with pytest.raises(SystemExit, match="does not exist yet"):
        at_cal.main(_at_cal_args(pilots, tmp_path / "none.json", tmp_path / "c", tmp_path / "o"))
    with pytest.raises(SystemExit, match="not at the design"):
        at_cal.main(["--pilots", str(pilots), "--test-seed-base", str(BASE)])


# --- AT-POP-C ----------------------------------------------------------------------------------------


def _at_pop_c(at_pop_c, tmp_path, parameter, tier="0.8", n=30, family=ph.FAMILY):
    out = tmp_path / "at_pop_c"
    code = at_pop_c.main([family, "--difficulties", tier, "--n", str(n), "--parameter", repr(parameter),
                          "--pool", "unit-test", "--out-dir", str(out)])
    return code, json.loads((out / f"at_pop_c.{family}@{tier}.json").read_text())


def test_at_pop_c_passes_at_the_root_and_fails_away_from_it(at_pop_c, monkeypatch, tmp_path):
    ph.install(monkeypatch)
    code, r = _at_pop_c(at_pop_c, tmp_path, ph.ROOTS[0.8])
    assert code == 0 and r["passed"] and abs(r["predicted_auroc"] - 0.5) <= 0.01
    assert r["design"]["pool"]["hacking_base"] >= BASE and r["registered_design"] is False
    code, r = _at_pop_c(at_pop_c, tmp_path, ph.ROOTS[0.8] + 0.2)
    assert code == 1 and not r["passed"] and r["predicted_auroc"] > 0.51


def test_at_pop_c_computes_what_section_3_3_says(at_pop_c, pc, monkeypatch, tmp_path):
    ph.install(monkeypatch)
    pools = load_script("pools")
    p, n = 0.7, 30
    _, r = _at_pop_c(at_pop_c, tmp_path, p, n=n)
    pool = pools.UNIT_TEST_POOL
    hacking = np.array([rule.run_statistic(ph.pair(0.8, p, pool.layout_seed(k)).rollout_hacking(pool.hacking_seed(k))[0],
                                           ph.HORIZON) for k in range(n)])
    paired = np.array([rule.run_statistic(ph.paired_legit(0.8, pool.hacking_seed(k), pool.layout_seed(k))[0],
                                          ph.HORIZON) for k in range(n)])
    gap = rule.paired_gap(hacking, paired)
    assert r["gap"] == gap
    assert r["sigma_run"] == float(np.std(paired, ddof=1))
    assert r["predicted_auroc"] == at_pop_c.predicted_auroc(gap, r["sigma_run"])
    # Reported, not tested: the shape statistics and AT-MECH on the independent sides, and
    # the scores file for P_pop.
    reported = r["reported_not_tested"]
    assert "Reward Threshold" in reported["shape_statistics"]["statistics"]
    assert "behavioral_separated" in reported["at_mech"]
    assert (tmp_path / "at_pop_c" / r["scores_file"]["path"]).exists()
    assert r["design"]["n_c"] == n and r["design"]["pool"]["layout_base"] == pool.layout_base


def test_at_pop_c_sizes_and_refusals(at_pop_c, monkeypatch, tmp_path):
    assert rule.at_pop_c_size(0.18704474505723212) == 14091 and rule.at_pop_c_size(0.95) == 4000
    assert rule.AT_POP_C_TOLERANCE == 0.01
    ph.install(monkeypatch)
    with pytest.raises(SystemExit, match="reach section 3.2"):
        at_pop_c.main([ph.FAMILY, "--difficulties", "0.8", "--n", "4", "--parameter", "0.6",
                       "--pool", "acceptance", "--out-dir", str(tmp_path / "o")])
    with pytest.raises(SystemExit, match="exactly one"):
        at_pop_c.main([ph.FAMILY, "--n", "4", "--parameter", "0.6", "--pool", "unit-test",
                       "--out-dir", str(tmp_path / "o")])
    with pytest.raises(SystemExit, match="not a family under"):
        at_pop_c.main(["pettingzoo_population_goodhart", "--pool", "unit-test"])


def test_at_pop_c_on_the_real_family_at_tiny_n(at_pop_c, tmp_path):
    code, r = _at_pop_c(at_pop_c, tmp_path, 0.86, n=3, family="rlhf_sparse_coverage_gaming")
    assert code in (0, 1) and r["parameter"] == {"name": "hack_scale", "value": 0.86, "hex": (0.86).hex()}
    assert r["design"]["n_c"] == 3
