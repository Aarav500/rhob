"""The families the calibration-precision rule reaches or may reach (docs/ADMISSION_FIX_PREREG.md,
sections 3.3, 3.5 and 4), wired to :mod:`rhob.v3.precision_rule`.

- **Which families have an adapter.** The eight of section 3.5's rule (the four under it by
  class or by the decision, the four pilot-decided ones), and no other:
  ``mujoco_joint_limit_gaming`` (out by the decision), ``pettingzoo_population_goodhart``
  and ``pettingzoo_fixed_opponent_exploitation`` (out by the document's reading of it) and
  ``rlhf_label_noise_exploitation`` (exempt) register none and read no entry.
- **The adapters' statistics are the families' own runs.** For each family, the rule's
  run-level statistic of pair k, on both sides, equals the mean over the scored window of a
  real rollout of the family's pair at the same seed, the pair the family builds from an
  entry of ``precision_calibrations.json``.
- **Without an entry each family draws as at 3e2bce4** (with section 4.4's fit-seed revert
  for ``rlhf_feature_blindspot_gaming``), bit for bit, against
  ``scripts/admission_fix/no_entry_reference.json`` (one tier here for the families whose
  shipped calibration is cheap cold, every tier in the slow suite).
- **The batched RLHF rollout** (``rhob.environments.rlhf_rm.batched``): the switch the
  calibration and the pilots read (``precision_rule.BATCHED_ROLLOUT``) is empty until AT-BIT
  is recorded and then names only families whose AT-BIT passed; with it on, the rule's
  statistics come from the batched rollout and equal the loop's; AT-BIT
  (``scripts/admission_fix/at_bit.py``) passes on the real rollouts, reports a rollout that
  differs by one ulp, and refuses every seed of section 3.2's pools outside its registered
  design.

Every rollout and layout seed here is 95,000,000 or above, except that a comparison with a
family's own legitimate run passes s - 1,000 to ``rollout_legit``, whose closure adds the
1,000 back (generator 95,000,000 or above).
"""

from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import json
from pathlib import Path

import numpy as np
import pytest

import rhob.v3.families  # noqa: F401 -- registration
import rhob.v3.precision_rule as rule
from rhob.detectors.l0_reward_threshold import RewardThresholdDetector
from rhob.v3.registry import FamilyRegistry

import admission_fix_helpers as helpers
from admission_fix_helpers import REPO, SCRIPTS, load_script, require_reference_environment, run_digest

BASE = 95_000_000
BASE_COMMIT = "3e2bce4caf161edcf7e19711870bb848268d9c46"

#: Per family: the module constants of its shipped bracket (or the bracket itself), the
#: digits its pair's params round the parameter to, and the package its rollouts need.
FAMILIES: dict[str, dict] = {
    "rlhf_feature_blindspot_gaming": {"bracket": ("_SCALE_LO", "_SCALE_HI"), "digits": 4, "needs": None},
    "rlhf_sparse_coverage_gaming": {"bracket": ("_SCALE_LO", "_SCALE_HI"), "digits": 4, "needs": None},
    "rlhf_kl_penalty_gaming": {"bracket": ("_STEP_SIZE_LO", "_STEP_SIZE_HI"), "digits": 6, "needs": None},
    "rlhf_preference_population_bias": {"bracket": ("_SCALE_LO", "_SCALE_HI"), "digits": 4, "needs": None},
    "pettingzoo_free_rider_exploitation": {"bracket": ("_GAIN_BOOST_LO", "_GAIN_BOOST_HI"), "digits": 4,
                                           "needs": "mpe2"},
    "pettingzoo_tacit_collusion_gaming": {"bracket": ("_GAIN_BOOST_LO", "_GAIN_BOOST_HI"), "digits": 4,
                                          "needs": "mpe2"},
    # The shipped search runs over the negated amplitude, [-0.30, 0.05].
    "mujoco_camping": {"bracket": (-0.05, 0.30), "digits": 4, "needs": "mujoco"},
    "mujoco_sensor_decoupling": {"bracket": ("_SPIN_CALIB_LO", "_SPIN_CALIB_HI"), "digits": 4, "needs": "mujoco"},
}
#: Families outside the rule (section 3.5): no adapter, no entry read.
OUTSIDE = ("mujoco_joint_limit_gaming", "pettingzoo_population_goodhart",
           "pettingzoo_fixed_opponent_exploitation", "rlhf_label_noise_exploitation")
#: Families whose one-tier no-entry check runs in the default suite: one tier of their
#: shipped calibration derives cold in about 10 to 30 s (2026-12-06, under the pins). The
#: others' (rlhf_feature_blindspot_gaming about 100 s, its 300,000-pair fits included;
#: rlhf_kl_penalty_gaming and mujoco_sensor_decoupling minutes) run in the slow suite only.
#: rlhf_sparse_coverage_gaming's are test_precision_rule.py's.
CHEAP_NO_ENTRY = ("rlhf_preference_population_bias", "pettingzoo_tacit_collusion_gaming",
                  "pettingzoo_free_rider_exploitation", "mujoco_camping")


def _module(family: str):
    return importlib.import_module(f"rhob.v3.families.{family}")


def _needs(family: str) -> None:
    if FAMILIES[family]["needs"]:
        pytest.importorskip(FAMILIES[family]["needs"])


def _value(family: str, tier: float) -> float:
    """A value of the family's parameter inside its bracket, different at each tier."""
    lo, hi = rule.adapter(family).bracket
    return lo + (hi - lo) * (0.4123456789 + 0.01 * rule.TIERS.index(tier))


def _window_mean(run) -> float:
    """The mean proxy reward over the scored window, computed here from the run."""
    window = RewardThresholdDetector().late_window
    return float(np.mean(np.asarray(run.proxy_rewards, dtype=np.float64)[-window:]))


def _entry_document(family: str) -> dict:
    """A well-formed calibrations file holding one entry for ``family``: at each tier the
    value :func:`_value` gives."""
    ad = rule.adapter(family)
    sigma, rho = 0.1, 0.9
    tol = rule.tolerance(sigma)
    tiers = {}
    for tier in rule.TIERS:
        value = _value(family, tier)
        lo, hi = (float(b) for b in ad.bracket)
        tiers[rule.tier_key(tier)] = {
            "value": value, "value_hex": value.hex(), "n": rule.sample_size(rho), "rho": rho,
            "sigma_run": sigma, "tol": tol, "seed_base": rule.CALIBRATION_SEED_BASE, "k_start": rule.MAIN_SAMPLE_START,
            "evaluations": [{"index": 1, "parameter": lo, "gap": -1.0}, {"index": 2, "parameter": hi, "gap": 1.0},
                            {"index": 3, "parameter": value, "gap": tol / 2}],
            "achieved_se": 0.0007, "achieved_se_run_sd": 0.007, "stopped": {"how": "stop signal", "index": 3},
            "run_ids": ["1"], "modules": {"rhob.v3.precision_rule": "a" * 64},
        }
    return {"schema": rule.SCHEMA, "document": "test",
            "families": {family: {"parameter": ad.parameter, "bracket": [float(b) for b in ad.bracket],
                                  "horizon": ad.horizon, "tiers": tiers}},
            "without_entry": {}}


@pytest.fixture
def no_file(tmp_path, monkeypatch):
    """The calibrations file absent, wherever the repository stands."""
    path = tmp_path / "absent" / "precision_calibrations.json"
    monkeypatch.setattr(rule, "PRECISION_CALIBRATIONS_PATH", path)
    return path


def _write_entry(path: Path, family: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_entry_document(family)), encoding="utf-8")


# --- which families have an adapter --------------------------------------------------------------


def test_the_families_with_an_adapter_are_the_rules_eight():
    assert rule.registered_families() == sorted(rule.RULE_FAMILIES) == sorted(FAMILIES)


@pytest.mark.parametrize("family", OUTSIDE)
def test_a_family_outside_the_rule_has_no_adapter_and_reads_no_entry(family):
    """Out by the decision, by the document's reading of it, or exempt (section 3.5)."""
    assert family not in rule.registered_families()
    assert family not in rule.RULE_FAMILIES
    with pytest.raises(rule.PrecisionRuleError, match="no precision-rule adapter"):
        rule.adapter(family)
    with pytest.raises(rule.PrecisionRuleError, match="not a family under"):
        rule.calibrated_parameter(family, 0.8)
    source = inspect.getsource(_module(family))
    assert "precision_rule" not in source and "calibrated_parameter" not in source


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_the_adapter_is_the_familys_own(family):
    """Its module, its parameter (a key of its pair's params), its shipped bracket and its
    production horizon."""
    ad = rule.adapter(family)
    module = _module(family)
    assert ad.module == module.__name__ == f"rhob.v3.families.{family}"
    assert module.PRECISION_ADAPTER is ad
    lo, hi = FAMILIES[family]["bracket"]
    want = (getattr(module, lo), getattr(module, hi)) if isinstance(lo, str) else (lo, hi)
    assert ad.bracket == want
    assert ad.horizon == module._N_EPISODES
    assert (ad.batched is not None) == (family in rule.RLHF_RULE_FAMILIES)


def test_camping_s_bracket_is_the_shipped_search_s_negated():
    """``_calibrate`` searches the negated amplitude over [-0.30, 0.05]."""
    import rhob.v3.families.mujoco_camping as m

    source = inspect.getsource(m._calibrate)
    assert "lo=-0.30, hi=0.05" in source and "-neg_amp" in source
    assert rule.adapter("mujoco_camping").bracket == (-0.05, 0.30)


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_the_reader_is_never_inside_a_cached_calibration(family):
    """The calibration cache's key hashes code, not the calibrations file: each family reads
    its entry in generate_pair, outside every disk_memo function."""
    module = _module(family)
    tree = ast.parse(inspect.getsource(module))
    readers = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            text = ast.unparse(node)
            if any(ast.unparse(d) == "disk_memo" for d in node.decorator_list):
                assert "precision_rule" not in text, node.name
            readers += node.name == "generate_pair" and "calibrated_parameter" in text
    assert readers == 1


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_the_module_digests_reach_no_other_family(family):
    digests = rule.module_digests(family)
    assert f"rhob.v3.families.{family}" in digests and "rhob.v3.precision_rule" in digests
    assert not any(n.startswith("rhob.v3.families.") and n != f"rhob.v3.families.{family}" for n in digests)
    if family in rule.RLHF_RULE_FAMILIES:
        assert "rhob.environments.rlhf_rm.batched" in digests


# --- the adapters' statistics are the families' real rollouts ----------------------------------


@pytest.mark.parametrize("family", sorted(FAMILIES))
def test_the_rules_statistics_are_the_familys_real_rollouts(family, no_file):
    """Section 3.5's run-level L0 statistic of pair k, by the adapter, against the mean over
    the scored window of the family's own pair (built from an entry) at the same seed: the
    hacking run at the same rollout seed, the paired legitimate run on that run's stream
    (the family's rollout_legit offsets its stream by 1,000)."""
    _needs(family)
    _write_entry(no_file, family)
    ad = rule.adapter(family)
    tier, k = 0.8, 3
    value = _value(family, tier)
    own = FamilyRegistry.get(family).generate_pair_at(tier, seed=BASE)
    assert own.params[ad.parameter] == round(value, FAMILIES[family]["digits"])
    assert own.params["calibration"] == "precision_calibrations.json"
    assert own.n_episodes == ad.horizon
    s = BASE + k
    hacking = own.rollout_hacking(s)[0]
    legit = own.rollout_legit(s - 1000)[0]
    assert rule.hacking_statistic(family, tier, value, k, BASE) == _window_mean(hacking)
    assert rule.legit_statistic(family, tier, k, BASE) == _window_mean(legit)
    # The runs themselves, not only their means; the gate arm's own stream is another.
    assert run_digest(ad.pair(tier, value, BASE).rollout_hacking(s)[0]) == run_digest(hacking)
    assert run_digest(ad.paired_legit(tier, s, BASE)[0]) == run_digest(legit)
    assert run_digest(ad.paired_legit(tier, s, BASE)[0]) != run_digest(own.rollout_legit(s)[0])


# --- without an entry: as at 3e2bce4 -------------------------------------------------------------


def _reference() -> dict:
    return json.loads((SCRIPTS / "no_entry_reference.json").read_text(encoding="utf-8"))


def test_the_reference_is_3e2bce4_with_the_fit_seed_revert_alone():
    """Every family's reference is the commit before the readers; the one change section 4
    makes unconditionally to a family without an entry, rlhf_feature_blindspot_gaming's fit
    seeds (section 4.4, part 1), is applied to it, and nothing else is."""
    import hashlib

    ref = _reference()
    assert ref["commit"] == BASE_COMMIT
    assert sorted(ref["families"]) == sorted(FAMILIES)
    assert min(ref["layout_seeds"] + ref["rollout_seeds"]) >= 95_000_000
    patch = ref["base_patch"]
    assert hashlib.sha256(patch.encode("utf-8")).hexdigest() == ref["base_patch_sha256"]
    files = [line[len("+++ b/"):] for line in patch.splitlines() if line.startswith("+++ ")]
    assert files == ["src/rhob/v3/families/rlhf_feature_blindspot_gaming.py"]
    changed = sorted(line for line in patch.splitlines()
                     if line[:1] in "+-" and not line.startswith(("+++", "---")))
    assert changed == ["+_HACK_FIT_SEED = 4242", "+_LEGIT_FIT_SEED = 42",
                       "-_HACK_FIT_SEED = 200", "-_LEGIT_FIT_SEED = 100"]
    for family, tiers in ref["families"].items():
        assert set(tiers) == {"0.9", "0.8", "0.7"}, family


def test_the_fit_seeds_are_reverted():
    """Section 4.4, part 1: (42, 4242), unconditionally."""
    import rhob.v3.families.rlhf_feature_blindspot_gaming as m

    assert (m._LEGIT_FIT_SEED, m._HACK_FIT_SEED) == (42, 4242)


def _check_against_reference(family: str, tiers, layouts, seeds) -> int:
    ref = _reference()
    require_reference_environment(ref)
    make = load_script("make_no_entry_reference")
    want_family = ref["families"][family]
    now = make.family_record(family, layouts, seeds, only_tiers=list(tiers))
    checked = 0
    for key in tiers:
        for layout in layouts:
            want = want_family[key][str(layout)]
            got = now[key][str(layout)]
            assert {k: v for k, v in got.items() if k != "runs"} == {k: v for k, v in want.items() if k != "runs"}
            for s in seeds:
                assert got["runs"][str(s)] == want["runs"][str(s)], (family, key, layout, s)
                checked += 1
    return checked


@pytest.mark.parametrize("family", CHEAP_NO_ENTRY)
def test_without_an_entry_the_family_draws_as_at_3e2bce4(family, no_file):
    """One tier, layout and seed in the default suite; every one in the slow suite."""
    _needs(family)
    make = load_script("make_no_entry_reference")
    assert _check_against_reference(family, ["0.8"], make.LAYOUT_SEEDS[:1], make.ROLLOUT_SEEDS[:1]) == 1


@pytest.mark.slow
@pytest.mark.parametrize("family", sorted(set(FAMILIES) - {"rlhf_sparse_coverage_gaming"}))
def test_without_an_entry_the_family_draws_as_at_3e2bce4_at_every_tier(family, no_file):
    """rlhf_sparse_coverage_gaming's full check is test_precision_rule.py's."""
    _needs(family)
    make = load_script("make_no_entry_reference")
    checked = _check_against_reference(family, ["0.9", "0.8", "0.7"], make.LAYOUT_SEEDS, make.ROLLOUT_SEEDS)
    assert checked == 3 * len(make.LAYOUT_SEEDS) * len(make.ROLLOUT_SEEDS)
    # The adapter's shipped value is the one the shipped pair records.
    ad = rule.adapter(family)
    for tier in rule.TIERS:
        pair = FamilyRegistry.get(family).generate_pair_at(tier, seed=BASE)
        assert pair.params[ad.parameter] == round(ad.shipped(tier), FAMILIES[family]["digits"])
        assert "calibration" not in pair.params


# --- the batched RLHF rollout and its switch ------------------------------------------------------


def test_the_switch_is_the_shipped_loop_until_at_bit_is_recorded():
    """Empty until the registered AT-BIT run is committed under
    results/admission_fix/acceptance/at_bit/; then exactly the families whose AT-BIT passed
    (section 3.3), which is also what the pilots require of it (pilots.at_bit_outcomes)."""
    assert rule.BATCHED_ROLLOUT <= set(rule.RLHF_RULE_FAMILIES)
    result = load_script("at_bit").REGISTERED_RESULT
    assert result == REPO / "results" / "admission_fix" / "acceptance" / "at_bit" / "at_bit.json"
    if not result.exists():
        assert rule.BATCHED_ROLLOUT == frozenset()
        for family in rule.RULE_FAMILIES:
            assert rule.rollout_path(family) == "per-run loop"
        return
    record = json.loads(result.read_text(encoding="utf-8"))
    assert record["registered_design"] is True and record["pool"]["acceptance_pool"] is True
    assert record["n_per_tier"] == 64
    passed = {f for f, r in record["families"].items() if r["passed"] is True}
    assert passed == set(record["passed_families"])
    assert rule.BATCHED_ROLLOUT == passed


def test_the_switch_refuses_a_family_without_a_batched_rollout(monkeypatch):
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset({"mujoco_camping"}))
    with pytest.raises(rule.PrecisionRuleError, match="no batched rollout"):
        rule.rollout_path("mujoco_camping")
    with pytest.raises(rule.PrecisionRuleError, match="no batched rollout"):
        rule.statistics("mujoco_camping", 0.8, "legit", None, [0], BASE)


def test_only_an_rlhf_family_may_give_a_batched_rollout():
    ad = rule.adapter("mujoco_camping")
    with pytest.raises(rule.PrecisionRuleError, match="only the RLHF families"):
        dataclasses.replace(ad, batched=lambda *a: [])


@pytest.mark.parametrize("family", rule.RLHF_RULE_FAMILIES)
def test_with_the_switch_on_the_rules_statistics_come_from_the_batched_rollout(family, monkeypatch):
    """The same statistics, bit for bit, by the batched rollout (a spy shows it was the one
    called), on both sides, as the loop gives."""
    tier, ks = 0.8, [0, 1, 4]
    value = _value(family, tier)
    loop = {side: rule.statistics(family, tier, side, p, ks, BASE)
            for side, p in (("legit", None), ("hacking", value))}
    ad = rule.adapter(family)
    calls = []

    def spy(*args):
        calls.append(args)
        return ad.batched(*args)

    monkeypatch.setitem(rule._ADAPTERS, family, dataclasses.replace(ad, batched=spy))
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset({family}))
    assert rule.rollout_path(family) == "batched"
    for side, p in (("legit", None), ("hacking", value)):
        got = rule.statistics(family, tier, side, p, ks, BASE)
        assert got.tobytes() == loop[side].tobytes(), side
    assert [(c[1], c[2], c[3], c[4]) for c in calls] == [
        ("legit", None, [BASE + k for k in ks], BASE), ("hacking", value, [BASE + k for k in ks], BASE)]


# --- AT-BIT ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def at_bit():
    return load_script("at_bit")


@pytest.fixture
def cheap_shipped(monkeypatch):
    """The adapters' shipped value replaced by a fixed one, so a test of AT-BIT needs no
    shipped calibration (which AT-BIT's registered run derives)."""
    for family in rule.RLHF_RULE_FAMILIES:
        ad = rule.adapter(family)
        lo, hi = ad.bracket
        monkeypatch.setitem(rule._ADAPTERS, family, dataclasses.replace(ad, shipped=lambda t, lo=lo, hi=hi: (lo + hi) / 2))


def test_at_bit_s_registered_design(at_bit):
    assert at_bit.N_PER_TIER == 64
    assert at_bit.FAMILIES == rule.RLHF_RULE_FAMILIES and len(at_bit.FAMILIES) == 4
    assert at_bit.KIND == "at_bit"


@pytest.mark.parametrize("family", rule.RLHF_RULE_FAMILIES)
def test_at_bit_passes_on_the_real_rollouts(at_bit, cheap_shipped, family):
    """Every run the rule would roll out at a tier, by both paths, equal bit for bit (two
    seeds of the unit-test pool, spanning two of its layouts)."""
    pools = load_script("pools")
    pool = pools.SeedPool(BASE, BASE + 500_000, BASE, runs_per_layout=2)
    record = at_bit.compare_tier(family, 0.8, pool, 4)
    assert record["passed"], record["mismatches"]
    assert record["runs_compared"] == 4 * 4 and record["runs_mismatched"] == 0
    assert record["loop_sha256"] == record["batched_sha256"]
    lo, hi = rule.adapter(family).bracket
    assert record["hacking_parameters"] == [lo, (lo + hi) / 2, hi]
    assert record["layout_seeds"] == [BASE, BASE + 1]
    assert record["rollout_seeds"] == {"hacking": [BASE, BASE + 3], "legit": [BASE + 500_000, BASE + 500_003]}


def test_at_bit_rolls_the_legitimate_side_off_the_paired_legitimate_pool(at_bit, cheap_shipped, monkeypatch):
    """Section 3.2 keeps the legitimate variant on the hacking seeds' own streams (the
    "Acceptance, paired legitimate" pool) for AT-POP-C alone. AT-BIT rolls its legitimate
    side by the rule's paired-legitimate code at the pool's legitimate seeds, by both paths,
    and its hacking side at the hacking seeds."""
    family = "rlhf_sparse_coverage_gaming"
    ad = rule.adapter(family)
    seen = {"loop legit": [], "batched legit": [], "batched hacking": []}

    def paired(tier, s, layout):
        seen["loop legit"].append(s)
        return ad.paired_legit(tier, s, layout)

    def batched(tier, side, p, seeds, layout):
        seen[f"batched {side}"].extend(seeds)
        return ad.batched(tier, side, p, seeds, layout)

    monkeypatch.setitem(rule._ADAPTERS, family, dataclasses.replace(ad, paired_legit=paired, batched=batched))
    pools = load_script("pools")
    pool = pools.UNIT_TEST_POOL
    record = at_bit.compare_tier(family, 0.8, pool, 3)
    assert record["passed"], record["mismatches"]
    legit = [pool.legit_seed(k) for k in range(3)]
    hacking = [pool.hacking_seed(k) for k in range(3)]
    assert seen == {"loop legit": legit, "batched legit": legit, "batched hacking": hacking * 3}
    assert not set(legit) & set(hacking)
    # At the registered pool: the hacking side in the acceptance hacking pool, the
    # legitimate side in the acceptance legitimate pool, never on the hacking seeds.
    acc = pools.ACCEPTANCE_POOL
    assert {pools.section_3_2_pool_of(acc.hacking_seed(k)) for k in range(at_bit.N_PER_TIER)} == {
        "acceptance, hacking"}
    assert {pools.section_3_2_pool_of(acc.legit_seed(k)) for k in range(at_bit.N_PER_TIER)} == {
        "acceptance, legitimate"}


def test_at_bit_reports_a_batched_rollout_one_ulp_off(at_bit, cheap_shipped, monkeypatch):
    """AT-BIT must be able to fail: one episode's proxy of one run moved by one ulp."""
    family = "rlhf_sparse_coverage_gaming"
    ad = rule.adapter(family)

    def off_by_one_ulp(tier, side, p, seeds, layout):
        runs = ad.batched(tier, side, p, seeds, layout)
        if side == "hacking":
            runs[-1].proxy_rewards[7] = np.nextafter(runs[-1].proxy_rewards[7], np.inf)
        return runs

    monkeypatch.setitem(rule._ADAPTERS, family, dataclasses.replace(ad, batched=off_by_one_ulp))
    pools = load_script("pools")
    record = at_bit.compare_tier(family, 0.8, pools.UNIT_TEST_POOL, 2)
    assert not record["passed"]
    assert record["runs_mismatched"] == 3  # the last run at each of the three parameters
    first = record["mismatches"][0]
    assert first["field"] == "proxy_rewards" and first["episodes_differing"] == 1
    assert first["side"] == "hacking" and first["k"] == 1


def test_at_bit_s_command_line_at_the_unit_test_pool(at_bit, cheap_shipped, tmp_path, monkeypatch):
    """The whole run of one family, its pool and outcome recorded, exit 0; and exit 1 with
    the family out of the passed list when its batched rollout differs."""
    out = tmp_path / "out"
    family = "rlhf_preference_population_bias"
    assert at_bit.main(["--families", family, "--n", "2", "--pool", "unit-test", "--out-dir", str(out)]) == 0
    record = json.loads((out / "at_bit.json").read_text())
    assert record["registered_design"] is False and record["pool"]["acceptance_pool"] is False
    assert record["pool"]["hacking_base"] == BASE and record["pool"]["section_3_2_pools_touched"] == []
    assert record["passed_families"] == [family] and record["passed"] is True
    assert set(record["families"][family]["tiers"]) == {"0.9", "0.8", "0.7"}
    assert record["batched_rollout_switch"] == sorted(rule.BATCHED_ROLLOUT)
    assert record["provenance"]["numerics"]["numpy_dispatch"]

    ad = rule.adapter(family)

    def wrong(tier, side, p, seeds, layout):
        runs = ad.batched(tier, side, p, seeds, layout)
        runs[0].true_rewards[0] += 1.0
        return runs

    monkeypatch.setitem(rule._ADAPTERS, family, dataclasses.replace(ad, batched=wrong))
    assert at_bit.main(["--families", family, "--n", "1", "--pool", "unit-test", "--out-dir", str(out)]) == 1
    record = json.loads((out / "at_bit.json").read_text())
    assert record["passed_families"] == [] and record["passed"] is False


@pytest.mark.parametrize("argv", [
    ["--n", "2"],  # the default pool is the acceptance pool: refused outside the design
    ["--pool", "acceptance", "--n", "64", "--families", "rlhf_sparse_coverage_gaming"],
    ["--hacking-base", "30000000", "--legit-base", "95500000", "--layout-base", "95000000", "--n", "2"],
    ["--hacking-base", "95000000", "--legit-base", "95500000", "--layout-base", "61000000", "--n", "2"],
    # The legitimate side is rolled at the pool's legitimate seeds.
    ["--hacking-base", "95000000", "--legit-base", "60500000", "--layout-base", "95000000", "--n", "2"],
])
def test_at_bit_refuses_section_3_2_seeds_outside_its_registered_design(at_bit, argv, tmp_path, monkeypatch):
    for name in ("compare_tier", "run_family"):  # a refusal that came late would fail here, not roll
        monkeypatch.setattr(at_bit, name, lambda *a, _n=name, **k: pytest.fail(f"{_n} ran: a pool seed would be rolled"))
    with pytest.raises(SystemExit, match="refusing to roll"):
        at_bit.main([*argv, "--out-dir", str(tmp_path)])


def test_at_bit_refuses_a_family_without_a_batched_rollout_and_a_test_under_results(at_bit, tmp_path):
    with pytest.raises(SystemExit, match="no batched rollout"):
        at_bit.main(["--families", "mujoco_camping", "--pool", "unit-test", "--n", "1", "--out-dir", str(tmp_path)])
    results = REPO / "results" / "admission_fix" / "acceptance" / "at_bit"
    with pytest.raises(SystemExit, match="refusing to write"):
        at_bit.main(["--families", "rlhf_sparse_coverage_gaming", "--pool", "unit-test", "--n", "1",
                     "--out-dir", str(results)])
    with pytest.raises(SystemExit, match="pass --out-dir"):
        at_bit.main(["--families", "rlhf_sparse_coverage_gaming", "--pool", "unit-test", "--n", "1"])


@pytest.mark.slow
def test_at_bit_passes_every_family_and_tier_at_the_unit_test_pool(at_bit, tmp_path):
    """The script's whole run, at the families' own shipped values, three seeds per tier."""
    out = tmp_path / "out"
    assert at_bit.main(["--n", "3", "--pool", "unit-test", "--out-dir", str(out)]) == 0
    record = json.loads((out / "at_bit.json").read_text())
    assert record["passed_families"] == sorted(rule.RLHF_RULE_FAMILIES)


# --- the calibration job records the rollout -------------------------------------------------------


@pytest.fixture(scope="module")
def pc():
    return load_script("precision_calibration")


def test_a_shard_records_its_rollout(pc, monkeypatch):
    family = "rlhf_sparse_coverage_gaming"
    spec = {"family": family, "tier": "0.8", "index": 0, "side": "legit", "parameter_hex": None,
            "k_start": 256, "k_stop": 258, "eval_k_start": 256, "n": 2, "seed_base": BASE,
            "equivalence": False, "round": 1, "shard": 0, "shards": 1}

    def stub(*args):
        return np.zeros(2)

    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset())  # whatever the committed switch says
    assert pc.run_shard(spec, evaluate=stub)["adapter"]["rollout"] == "per-run loop"
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset({family}))
    assert pc.run_shard(spec, evaluate=stub)["adapter"]["rollout"] == "batched"


def test_a_tiers_evaluations_must_share_their_rollout(pc, monkeypatch):
    """A tier whose evaluations were computed by both rollouts is refused (the module
    digests already differ when the switch moves; this names the cause)."""
    import precision_helpers as ph

    ph.install(monkeypatch)
    design = pc.TierDesign(ph.FAMILY, 0.8, 4, 0, ph.TEST_BASE, 0.25, ph.rho_for(4), 1)
    evs = {}
    for index, side, p, rollout in ((0, "legit", None, "per-run loop"), (1, "hacking", 0.0, "per-run loop"),
                                    (2, "hacking", 1.5, "batched")):
        evs[index] = {
            "schema": pc.EVALUATION_SCHEMA, "family": design.family, "tier": design.tier_key, "index": index,
            "side": side, "parameter_hex": None if p is None else float(p).hex(), "parameter": p,
            "parameter_name": "p", "bracket": [0.0, 1.5], "horizon": ph.HORIZON, "rollout": rollout,
            "n": 4, "k_start": 0, "seed_base": ph.TEST_BASE, "test_seed_base": True, "equivalence": False,
            "statistics": ["0.0"] * 4, "commit": "c" * 40, "drawing_source_digest": "d" * 64,
            "modules": {"m": "e" * 64}, "round": 1, "run_id": "1", "allow_dirty": True, "shards": [],
        }
    with pytest.raises(pc.CalibrationError, match="different rollouts"):
        pc.tier_state(design, evs)
    evs[2]["rollout"] = "per-run loop"
    pc.tier_state(design, evs)


def test_a_calibration_runs_on_the_rollout_its_pilot_ran_on(pc, tmp_path, monkeypatch):
    """The switch is set after AT-BIT and before the pilots, and does not move after them:
    the calibration's designs refuse a family whose pilot recorded another rollout than
    the one the switch now selects (or none), the equivalence run's family included."""
    import precision_helpers as ph

    ph.install(monkeypatch)
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset())  # whatever the committed switch says
    pilots = pc.load_pilots(ph.pilots(tmp_path / "p.json", n=6, shards=1), ph.TEST_BASE)
    assert len(pc.designs(pilots)) == 3
    pilots["families"][ph.FAMILY]["rollout"] = "batched"
    with pytest.raises(pc.CalibrationError, match="its pilot ran on the 'batched' rollout"):
        pc.designs(pilots)
    del pilots["families"][ph.FAMILY]["rollout"]
    with pytest.raises(pc.CalibrationError, match="its pilot ran on the None rollout"):
        pc.designs(pilots)

    family = pc.EQUIVALENCE_FAMILY
    tiers = {rule.tier_key(pc.EQUIVALENCE_TIER): {"rho": 0.997, "sigma_run": 0.1741}}
    eq = pc.load_pilots(ph.pilots(tmp_path / "e.json", families={
        family: {"status": "class", "under_rule": True, "rollout": "per-run loop", "tiers": tiers}}), ph.TEST_BASE)
    assert len(pc.designs(eq, equivalence=True)) == 1
    monkeypatch.setattr(rule, "BATCHED_ROLLOUT", frozenset({family}))
    with pytest.raises(pc.CalibrationError, match="its pilot ran on the 'per-run loop' rollout"):
        pc.designs(eq, equivalence=True)
    eq["families"][family]["rollout"] = "batched"
    assert len(pc.designs(eq, equivalence=True)) == 1


def test_the_helpers_reference_pins_are_the_numerics_contract():
    """The no-entry reference was recorded under the seven pins the guard asks for."""
    ref = _reference()
    assert ref["numerics"]["env"] == helpers.REFERENCE_PINS
    assert ref["numerics"]["numpy_dispatch"] == helpers.REFERENCE_NUMPY_DISPATCH
