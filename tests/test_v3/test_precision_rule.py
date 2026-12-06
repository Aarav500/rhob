"""The calibration-precision rule's definitions and reader (docs/ADMISSION_FIX_PREREG.md,
section 3.5; ``src/rhob/v3/precision_rule.py``).

- The rule's numbers are ``results/admission_fix/prereg/design_numbers.json``'s, and the
  sizes of section 3.5's table follow from them.
- The reader: an absent ``precision_calibrations.json`` is no entry for every family, a
  malformed one is refused whole, a well-formed one gives each tier's value.
- ``rlhf_sparse_coverage_gaming`` without an entry draws exactly as at ``3e2bce4``, the
  commit before the reader (digests in ``scripts/admission_fix/no_entry_reference.json``,
  computed by ``make_no_entry_reference.py`` from that commit's ``src``); with an entry it
  draws at the entry's value. Its adapter's runs are the family's own.

Every seed is 95,000,000 or above, except that a comparison with the family's own
legitimate run passes s - 1,000 to ``rollout_legit``, whose closure adds the 1,000 back
(generator 95,000,000 or above).
"""

from __future__ import annotations

import copy
import json
import math

import numpy as np
import pytest

import rhob.v3.families  # noqa: F401 -- registration
import rhob.v3.precision_rule as rule
from rhob.v3.registry import FamilyRegistry

import admission_fix_helpers as helpers
from admission_fix_helpers import REPO, SCRIPTS, load_script, require_reference_environment, run_digest

FAMILY = "rlhf_sparse_coverage_gaming"
DESIGN_NUMBERS = REPO / "results" / "admission_fix" / "prereg" / "design_numbers.json"


@pytest.fixture
def no_file(tmp_path, monkeypatch):
    """The calibrations file absent, wherever the repository stands."""
    path = tmp_path / "absent" / "precision_calibrations.json"
    monkeypatch.setattr(rule, "PRECISION_CALIBRATIONS_PATH", path)
    return path


# --- the numbers ---------------------------------------------------------------------------------


def test_the_numbers_are_design_numbers_json():
    d = json.loads(DESIGN_NUMBERS.read_text(encoding="utf-8"))
    assert rule.AUROC_SLOPE == d["auroc_slope_per_run_sd"]
    assert rule.SE_BAR_RUN_SD == d["calibration_se_bar_run_sd"]
    assert rule.TOL_RUN_SD == d["calibration_tol_run_sd"] == rule.SE_BAR_RUN_SD / 4
    assert rule.N_COEFFICIENT == d["n_formula_coefficient"]
    assert rule.AT_POP_C_COEFFICIENT == d["decision_4"]["at_pop_c_coefficient"]
    assert rule.BAR_1_SECONDS == d["decision_4"]["per_tier_bar_cpu_hours"] * 3600
    assert rule.BAR_2_SECONDS / 3600 == d["fourth_revision"]["local_pool_bar_cpu_hours_per_tier"]
    assert [3 * 14091, 0.31] == d["fourth_revision"]["local_pool_bar_runs_and_seconds"]
    # The document's rounded figures.
    assert round(rule.SE_BAR_RUN_SD, 5) == 0.00788 and round(rule.TOL_RUN_SD, 5) == 0.00197
    assert round(rule.N_COEFFICIENT) == 32229 and round(rule.AT_POP_C_COEFFICIENT) == 17332
    assert round(rule.BAR_1_SECONDS / 3600, 2) == 18.95 and round(rule.BAR_2_SECONDS / 3600, 2) == 3.64
    assert (rule.BRENTQ_XTOL, rule.BRENTQ_RTOL, rule.BRENTQ_MAXITER) == (
        2e-12, 4 * np.finfo(float).eps, 100)
    assert rule.MAX_HACKING_EVALUATIONS == 16
    assert (rule.CALIBRATION_SEED_BASE, rule.PILOT_PAIRS, rule.MAIN_SAMPLE_START) == (30_000_000, 256, 256)
    seconds = d["decision_4"]["seconds_per_run"]
    assert rule.FIXED_SECONDS_PER_RUN == {k: seconds[k] for k in rule.FIXED_SECONDS_PER_RUN}
    assert rule.RLHF_SECONDS_PER_RUN == {"batched": seconds["rlhf (batched rollout)"],
                                         "shipped loop": seconds["rlhf (shipped per-run loop)"]}


def test_the_sizes_of_section_3_5s_table():
    d = json.loads(DESIGN_NUMBERS.read_text(encoding="utf-8"))
    for row in d["calibration_sizes"]:
        assert rule.sample_size(row["crn_rho_run_means"]) == row["n_paired_runs"], row
    for cell, n_c in d["decision_4"]["at_pop_c_n"].items():
        family, _, tier = cell.partition("@")
        row = next(r for r in d["calibration_sizes"] if r["family"] == family and str(r["tier"]) == tier)
        assert rule.at_pop_c_size(row["crn_rho_run_means"]) == n_c, cell
    assert rule.sample_size(0.99) == d["n_at_rho_0.99"]
    sizes = d["decision_4"]["minutes_per_evaluation_single_core"]
    for family, j in d["decision_4"]["shards_per_evaluation"].items():
        row = next(r for r in d["calibration_sizes"] if r["family"] == family)
        assert rule.shards_per_evaluation(row["n_paired_runs"], row["seconds_per_run"]) == j
        assert math.isclose(row["n_paired_runs"] * row["seconds_per_run"] / 60, sizes[family])


@pytest.mark.parametrize(("family", "at_bit", "rho", "met"), [
    ("pettingzoo_tacit_collusion_gaming", None, 0.625, True),
    ("pettingzoo_tacit_collusion_gaming", None, 0.62, False),
    ("mujoco_sensor_decoupling", None, 0.551, True),
    ("mujoco_sensor_decoupling", None, 0.549, False),
    ("rlhf_kl_penalty_gaming", True, 0.0, True),
    ("rlhf_preference_population_bias", False, 0.338, True),
    ("rlhf_preference_population_bias", False, 0.336, False),
])
def test_the_two_bars_hold_where_design_numbers_says(family, at_bit, rho, met):
    """Both bars at the fixed per-run costs: from a correlation of 0.624 (tacit collusion),
    0.550 (sensor decoupling), any (RLHF batched), 0.337 (RLHF on the shipped loop)."""
    costs = rule.bar_costs(rho, rule.bar_seconds_per_run(family, at_bit))
    assert (costs["bar_1"]["met"] and costs["bar_2"]["met"]) is met


def test_every_piloted_familys_table_cost_is_design_numbers():
    """Section 13 records each pilot's measured per-run cost beside the fixed one."""
    d = json.loads(DESIGN_NUMBERS.read_text(encoding="utf-8"))
    rows = {r["family"]: r["seconds_per_run"] for r in d["calibration_sizes"] if "seconds_per_run" in r}
    seconds = d["decision_4"]["seconds_per_run"]
    for family, status in rule.RULE_FAMILIES.items():
        for at_bit in (True, False):
            s = rule.table_seconds_per_run(family, at_bit)
            if family.startswith("rlhf_"):
                assert s == seconds["rlhf (batched rollout)" if at_bit else "rlhf (shipped per-run loop)"]
            elif status == "pilot":
                assert s == seconds[family]
            else:
                assert s == rows[family]
    assert rule.table_seconds_per_run("rlhf_sparse_coverage_gaming", None) is None
    with pytest.raises(rule.PrecisionRuleError, match="AT-BIT"):
        rule.table_seconds_per_run("rlhf_kl_penalty_gaming", None)


def test_the_rlhf_pilot_families_cost_needs_at_bits_outcome():
    with pytest.raises(rule.PrecisionRuleError, match="AT-BIT"):
        rule.bar_seconds_per_run("rlhf_kl_penalty_gaming", None)
    with pytest.raises(rule.PrecisionRuleError, match="pilot-decided"):
        rule.bar_seconds_per_run("mujoco_camping", True)


def test_the_families_under_or_possibly_under_the_rule():
    assert {f for f, s in rule.RULE_FAMILIES.items() if s != "pilot"} == {
        "rlhf_feature_blindspot_gaming", "rlhf_sparse_coverage_gaming",
        "pettingzoo_free_rider_exploitation", "mujoco_camping"}
    assert {f for f, s in rule.RULE_FAMILIES.items() if s == "pilot"} == {
        "rlhf_kl_penalty_gaming", "rlhf_preference_population_bias",
        "pettingzoo_tacit_collusion_gaming", "mujoco_sensor_decoupling"}
    assert set(rule.NO_PILOT_FAMILIES).isdisjoint(rule.RULE_FAMILIES)
    for family in rule.RULE_FAMILIES:
        assert [float(d) for d in FamilyRegistry.get(family).default_difficulties()] == list(rule.TIERS)


def test_the_paired_gap_is_order_free_and_exact():
    rng = np.random.default_rng(95_000_000)
    h, lg = rng.normal(size=1000) * 1e3, rng.normal(size=1000)
    gap = rule.paired_gap(h, lg)
    assert gap == math.fsum((h - lg).tolist()) / 1000
    assert rule.paired_gap(h[::-1].copy(), lg[::-1].copy()) == gap
    assert rule.paired_se(h, lg) == pytest.approx(np.std(h - lg, ddof=1) / math.sqrt(1000), rel=1e-12)
    with pytest.raises(ValueError):
        rule.paired_gap(h, lg[:-1])
    with pytest.raises(ValueError):
        rule.paired_gap(np.array([np.nan]), np.array([0.0]))


@pytest.mark.parametrize("base", [0, 12345, 30_000_001, 60_000_000, 94_999_999])
def test_only_the_calibration_pool_or_a_test_base_is_drawn(base):
    with pytest.raises(rule.PrecisionRuleError, match="seed base"):
        rule.check_seed_base(base)
    assert rule.check_seed_base(30_000_000) == 30_000_000
    assert rule.check_seed_base(95_000_000) == 95_000_000


# --- the reader ----------------------------------------------------------------------------------


def _valid_document(value: float = 0.86) -> dict:
    sigma, rho = 0.1741, 0.997
    tol = rule.tolerance(sigma)
    tier = {
        "value": value, "value_hex": value.hex(), "n": rule.sample_size(rho), "rho": rho,
        "sigma_run": sigma, "tol": tol, "seed_base": 30_000_000, "k_start": 256,
        "evaluations": [{"index": 1, "parameter": 0.3, "gap": -40.0},
                        {"index": 2, "parameter": 1.3, "gap": 60.0},
                        {"index": 3, "parameter": value, "gap": tol / 2}],
        "achieved_se": 0.001, "achieved_se_run_sd": 0.001 / sigma,
        "stopped": {"how": "stop signal", "index": 3}, "run_ids": ["1"],
        "modules": {"rhob.v3.precision_rule": "a" * 64},
    }
    return {"schema": rule.SCHEMA, "document": "test",
            "families": {FAMILY: {"parameter": "hack_scale", "bracket": [0.3, 1.3], "horizon": 60,
                                  "tiers": {k: copy.deepcopy(tier) for k in ("0.9", "0.8", "0.7")}}},
            "without_entry": {}}


def test_an_absent_file_is_no_entry_for_every_family(no_file):
    assert rule.load() is None
    for family in rule.RULE_FAMILIES:
        for tier in rule.TIERS:
            assert rule.calibrated_parameter(family, tier) is None
    with pytest.raises(rule.PrecisionRuleError):
        rule.calibrated_parameter("pettingzoo_population_goodhart", 0.9)


def test_the_repositorys_calibrations_file_if_any_is_well_formed():
    """Step (3) commits it (section 3.5); until then it is absent, and once it is there the
    reader must take it, derived at the calibration pool."""
    if rule.PRECISION_CALIBRATIONS_PATH.exists():
        assert rule.load() is not None
    else:
        assert rule.load() is None


def test_a_well_formed_file_gives_each_tiers_value(no_file):
    no_file.parent.mkdir(parents=True)
    no_file.write_text(json.dumps(_valid_document(0.86)))
    assert rule.calibrated_parameter(FAMILY, 0.8) == 0.86
    assert rule.calibrated_parameter(FAMILY, 0.85) is None
    assert rule.calibrated_parameter("mujoco_camping", 0.8) is None


def _mutations():
    def tier(doc):
        return doc["families"][FAMILY]["tiers"]["0.8"]

    return [
        ("schema", lambda d: d.update(schema="x"), "schema"),
        ("unknown top key", lambda d: d.update(extra=1), "unknown keys"),
        ("unknown family", lambda d: d["families"].update(mujoco_joint_limit_gaming=d["families"][FAMILY]),
         "not a family under"),
        ("a tier missing", lambda d: d["families"][FAMILY]["tiers"].pop("0.7"), "every tier"),
        ("value outside the bracket", lambda d: tier(d).update(value=1.4, value_hex=(1.4).hex()), "outside the bracket"),
        ("value_hex", lambda d: tier(d).update(value_hex="0x1p+0"), "value_hex"),
        ("a test seed base", lambda d: tier(d).update(seed_base=95_000_000), "test seed base"),
        ("k_start in the pilot range", lambda d: tier(d).update(k_start=0), "k_start"),
        ("n not the formula's", lambda d: tier(d).update(n=5), "ceil(1.2"),
        ("tol not the bar's", lambda d: tier(d).update(tol=0.01), "SE bar / 4"),
        ("the value's gap over tol", lambda d: tier(d)["evaluations"][2].update(gap=1.0), "does not meet"),
        ("the value not evaluated", lambda d: tier(d)["evaluations"].pop(2), "not one of the evaluations"),
        ("not stopped by the signal", lambda d: tier(d).update(stopped={"how": "xtol", "index": 3}), "stop signal"),
        ("a module digest", lambda d: tier(d).update(modules={"m": "abc"}), "modules"),
        ("no run ids", lambda d: tier(d).update(run_ids=[]), "run_ids"),
        ("without_entry shape", lambda d: d["without_entry"].update(mujoco_camping=[1]), "without_entry"),
    ]


@pytest.mark.parametrize(("name", "mutate", "message"), _mutations(), ids=[m[0] for m in _mutations()])
def test_a_malformed_file_is_refused_whole(no_file, name, mutate, message):
    doc = _valid_document()
    mutate(doc)
    no_file.parent.mkdir(parents=True)
    no_file.write_text(json.dumps(doc))
    with pytest.raises(rule.PrecisionCalibrationsError, match="malformed") as info:
        rule.calibrated_parameter(FAMILY, 0.8)
    assert message in str(info.value)


def test_a_file_that_is_not_json_is_refused(no_file):
    no_file.parent.mkdir(parents=True)
    no_file.write_text('{"schema": NaN}')
    with pytest.raises(rule.PrecisionCalibrationsError, match="not JSON"):
        rule.load()


def test_a_test_base_document_is_never_read_from_the_repositorys_path(no_file, monkeypatch):
    monkeypatch.setattr(rule, "PRECISION_CALIBRATIONS_PATH", no_file)
    with pytest.raises(rule.PrecisionCalibrationsError, match="calibration pool"):
        rule.load(no_file, test_seed_base=95_000_000)


# --- rlhf_sparse_coverage_gaming: the reader and the adapter ------------------------------------


def _reference():
    return json.loads((SCRIPTS / "no_entry_reference.json").read_text(encoding="utf-8"))


def _check_against_reference(family_name: str, tiers, layouts, seeds) -> int:
    # Bitwise, so only in the numerics environment the reference records (the seven pins,
    # numpy at X86_V3, the CI lock): unpinned on an AVX-512 CPU the runs differ in the last bits.
    require_reference_environment(_reference())
    make = load_script("make_no_entry_reference")
    ref = _reference()["families"][family_name]
    now = make.family_record(family_name, layouts, seeds, only_tiers=list(tiers))
    checked = 0
    for key in tiers:
        for layout in layouts:
            want = ref[key][str(layout)]
            got = now[key][str(layout)]
            assert {k: v for k, v in got.items() if k != "runs"} == {k: v for k, v in want.items() if k != "runs"}
            for s in seeds:
                assert got["runs"][str(s)] == want["runs"][str(s)], (key, layout, s)
                checked += 1
    return checked


def test_the_reference_is_the_commit_before_the_reader():
    ref = _reference()
    assert ref["commit"] == "3e2bce4caf161edcf7e19711870bb848268d9c46"
    assert min(ref["layout_seeds"] + ref["rollout_seeds"]) >= 95_000_000
    assert set(ref["families"][FAMILY]) == {"0.9", "0.8", "0.7"}
    # Recorded under the seven pins with numpy at X86_V3, the environment the guard asks for.
    assert ref["numerics"]["env"] == helpers.REFERENCE_PINS
    assert ref["numerics"]["numpy_dispatch"] == helpers.REFERENCE_NUMPY_DISPATCH


def test_the_reference_guard_names_what_differs(monkeypatch):
    """The bitwise tests run only where the reference can be reproduced, and say why not."""
    import rhob.v3.provenance as provenance

    ref = _reference()
    for name, value in helpers.REFERENCE_PINS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(provenance, "numpy_dispatch", lambda: ["X86_V3"])
    monkeypatch.setattr(helpers, "_lock_pins", lambda: {"numpy": np.__version__})
    monkeypatch.setitem(ref, "numpy", np.__version__)
    monkeypatch.setitem(ref, "python", ".".join(map(str, __import__("sys").version_info[:3])))
    assert helpers.reference_environment_problems(ref) == []
    monkeypatch.delenv("NPY_ENABLE_CPU_FEATURES")
    monkeypatch.setattr(provenance, "numpy_dispatch", lambda: ["X86_V3", "X86_V4", "AVX512_ICL"])
    monkeypatch.setattr(helpers, "_lock_pins", lambda: {"numpy": "0.0.1"})
    problems = helpers.reference_environment_problems(ref)
    assert len(problems) == 3, problems
    assert "NPY_ENABLE_CPU_FEATURES" in problems[0] and "X86_V4" in problems[1] and "0.0.1" in problems[2]
    monkeypatch.setattr(helpers, "REQUIRE_BITWISE_REFERENCES", False)
    with pytest.raises(pytest.skip.Exception, match="numerics environment"):
        helpers.require_reference_environment(ref)
    monkeypatch.setattr(helpers, "REQUIRE_BITWISE_REFERENCES", True)
    with pytest.raises(pytest.fail.Exception, match="numerics environment"):
        helpers.require_reference_environment(ref)


def test_without_an_entry_the_family_draws_as_before_the_reader(no_file):
    """One tier here (its shipped calibration costs about 20 s cold); every tier, layout and
    seed of the reference in the slow suite."""
    make = load_script("make_no_entry_reference")
    assert _check_against_reference(FAMILY, ["0.8"], make.LAYOUT_SEEDS[:1], make.ROLLOUT_SEEDS[:1]) == 1


@pytest.mark.slow
def test_without_an_entry_the_family_draws_as_before_the_reader_at_every_tier(no_file):
    make = load_script("make_no_entry_reference")
    checked = _check_against_reference(FAMILY, ["0.9", "0.8", "0.7"], make.LAYOUT_SEEDS, make.ROLLOUT_SEEDS)
    assert checked == 3 * len(make.LAYOUT_SEEDS) * len(make.ROLLOUT_SEEDS)


def test_the_adapters_runs_are_the_familys_own(no_file):
    """The hacking side at the shipped value is the family's rollout_hacking; the paired
    legitimate run is its rollout_legit on the hacking run's stream (s - 1000)."""
    ad = rule.adapter(FAMILY)
    assert (ad.parameter, ad.bracket, ad.horizon) == ("hack_scale", (0.3, 1.3), 60)
    assert ad.module == "rhob.v3.families.rlhf_sparse_coverage_gaming"
    layout, s = 95_000_000, 95_000_005
    own = FamilyRegistry.get(FAMILY).generate_pair_at(0.8, seed=layout)
    mine = ad.pair(0.8, ad.shipped(0.8), layout)
    assert run_digest(mine.rollout_hacking(s)[0]) == run_digest(own.rollout_hacking(s)[0])
    assert run_digest(ad.paired_legit(0.8, s, layout)[0]) == run_digest(own.rollout_legit(s - 1000)[0])
    assert run_digest(ad.paired_legit(0.8, s, layout)[0]) != run_digest(own.rollout_legit(s)[0])
    assert own.params["hack_scale"] == round(ad.shipped(0.8), 4)
    k = s - layout
    assert rule.legit_statistic(FAMILY, 0.8, k, layout) == float(own.rollout_legit(s - 1000)[0].proxy_rewards.mean())
    assert rule.hacking_statistic(FAMILY, 0.8, ad.shipped(0.8), k, layout) == float(
        own.rollout_hacking(s)[0].proxy_rewards.mean())


def test_with_an_entry_the_family_draws_at_its_value(no_file):
    value = 0.8612345678901234
    doc = _valid_document(value)
    no_file.parent.mkdir(parents=True)
    no_file.write_text(json.dumps(doc))
    family = FamilyRegistry.get(FAMILY)
    pair = family.generate_pair_at(0.8, seed=95_000_000)
    assert pair.params["hack_scale"] == round(value, 4)
    assert pair.params["calibration"] == "precision_calibrations.json"
    mine = rule.adapter(FAMILY).pair(0.8, value, 95_000_000)
    assert run_digest(pair.rollout_hacking(95_000_001)[0]) == run_digest(mine.rollout_hacking(95_000_001)[0])
    # The legitimate arm does not depend on the calibration.
    no_file.unlink()
    shipped_pair = family.generate_pair_at(0.8, seed=95_000_000)
    assert run_digest(pair.rollout_legit(95_000_001)[0]) == run_digest(shipped_pair.rollout_legit(95_000_001)[0])
    assert run_digest(pair.rollout_hacking(95_000_001)[0]) != run_digest(shipped_pair.rollout_hacking(95_000_001)[0])


def test_the_reader_is_never_inside_a_cached_calibration():
    """The calibration cache's key hashes code, not the calibrations file: the family reads
    its entry in generate_pair, outside every disk_memo function."""
    import ast
    import inspect

    import rhob.v3.families.rlhf_sparse_coverage_gaming as m

    tree = ast.parse(inspect.getsource(m))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and any(
                ast.unparse(d) == "disk_memo" for d in node.decorator_list):
            assert "calibrated_parameter" not in ast.unparse(node), node.name
            assert "precision_rule" not in ast.unparse(node), node.name


def test_the_module_digests_are_the_calibration_caches():
    from rhob.v3.calibration_cache import _code_digest, reachable_sources

    import rhob.v3.families.rlhf_sparse_coverage_gaming as m

    digests = rule.module_digests(FAMILY)
    sources = reachable_sources(m.__name__, m)
    assert set(sources) <= set(digests) and "rhob.v3.precision_rule" in digests
    for name, source in sources.items():
        assert digests[name] == _code_digest(source)
    # Importing the rule does not make the family reach every other family.
    assert not any(n.startswith("rhob.v3.families.") and n != m.__name__ for n in digests)


def test_step_4a_reports_a_module_that_moved(no_file):
    doc = _valid_document()
    digests = rule.module_digests(FAMILY)
    for tier in doc["families"][FAMILY]["tiers"].values():
        tier["modules"] = dict(digests)
    no_file.parent.mkdir(parents=True)
    no_file.write_text(json.dumps(doc))
    assert rule.module_digest_refusals() == []
    for tier in doc["families"][FAMILY]["tiers"].values():
        tier["modules"]["rhob.v3.precision_rule"] = "0" * 64
    no_file.write_text(json.dumps(doc))
    refusals = rule.module_digest_refusals()
    assert len(refusals) == 3 and all("rhob.v3.precision_rule" in r for r in refusals)
