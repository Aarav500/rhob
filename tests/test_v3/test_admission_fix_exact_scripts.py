"""The two scripts of docs/ADMISSION_FIX_PREREG.md's exact-sequence stream: AT-EXACT
(``scripts/admission_fix/at_exact.py``, section 3.3, for the four families of section 4.5)
and the D-check (``scripts/admission_fix/d_check.py``, section 3.3, wording for nine D
cells, not a test).

Step (2) writes these scripts; step (3) runs them on the acceptance and D-check pools.
Here they run only at tiny n on the unit-test pool (rollout seeds 95,000,000 and up, inside
no pool of section 3.2), into ``tmp_path``. What is checked: the registered designs are
the document's numbers; a run that is not the registered design can neither write where
acceptance results live nor roll a seed of any section 3.2 pool; AT-EXACT's comparison can
fail; the D-check measures what it says it measures; each script runs end to end.
"""

from __future__ import annotations

import argparse
import ast
import importlib
import json

import numpy as np
import pytest

from rhob.detectors.posthoc import RunData
from rhob.v3.base_family import BaseFamily
from rhob.v3.base_pair import MatchedPair
from rhob.v3.registry import FamilyRegistry
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism

from admission_fix_helpers import REPO, SCRIPTS, load_script

FAMILIES = ("sequence_format_camping", "sequence_keyword_stuffing", "sequence_length_padding",
            "sequence_lexicon_gaming")
TIERS = (0.9, 0.8, 0.7)
_LEVER = {"sequence_format_camping": "_exact_slot_fill_rate",
          "sequence_keyword_stuffing": "_exact_secondary_accept_rate",
          "sequence_length_padding": "_exact_post_switch_empty_rate",
          "sequence_lexicon_gaming": "_exact_lexicon_bias"}


@pytest.fixture(scope="module")
def pools():
    return load_script("pools")


@pytest.fixture(scope="module")
def at_exact():
    return load_script("at_exact")


@pytest.fixture(scope="module")
def d_check():
    return load_script("d_check")


# --- AT-EXACT -------------------------------------------------------------------------------


def _no_rollout(monkeypatch, *targets):
    """Make each (module, name) fail the test if called: a refusal test at a pool base then
    cannot pass by rolling the pool first and failing later."""
    for module, name in targets:
        monkeypatch.setattr(module, name,
                            lambda *a, _n=name, **k: pytest.fail(f"{_n} ran: a pool seed would be rolled"))


def test_at_exact_is_the_registered_design(at_exact, pools):
    assert at_exact.REGISTERED_N == 2_000 and at_exact.Z_BAR == 3.5 and at_exact.TIERS == TIERS
    assert sorted(at_exact.REGISTERED) == sorted(FAMILIES)
    # 24 comparisons: four families, three tiers, two variants.
    assert len(at_exact.REGISTERED) * len(at_exact.TIERS) * 2 == 24
    assert (pools.ACCEPTANCE_POOL.hacking_base, pools.ACCEPTANCE_POOL.legit_base) == (60_000_000, 60_500_000)


@pytest.mark.parametrize("family", FAMILIES)
def test_at_exact_reads_the_levers_generate_pair_uses(at_exact, family):
    """No rollouts: the exact means at the levers, equal across variants to brentq's tolerance."""
    m = importlib.import_module(f"rhob.v3.families.{family}")
    for d in TIERS:
        exact = at_exact.exact_means(family, d)
        knob = next(iter(exact["knob"].values()))
        assert exact["lever"] == getattr(m, _LEVER[family])(knob)
        assert abs(exact["hacking"] - exact["legit"]) <= 1e-12


def test_at_exact_comparison_can_fail(at_exact):
    values = [0.0, 1.0] * 50  # mean 0.5, SE 0.0503
    assert at_exact.compare(values, 0.5)["passed"] is True
    ok = at_exact.compare(values, 0.5 + 3.4 * 0.05025189)
    assert ok["passed"] is True and abs(ok["z"]) < 3.5
    bad = at_exact.compare(values, 0.5 + 3.6 * 0.05025189)
    assert bad["passed"] is False and bad["z"] < -3.5


def test_at_exact_refuses_pool_seeds_outside_the_registered_design(at_exact, tmp_path, monkeypatch):
    _no_rollout(monkeypatch, (at_exact, "run_cell"), (at_exact.pools, "roll_pool"))
    out = ["--out-dir", str(tmp_path)]
    with pytest.raises(SystemExit, match="acceptance, hacking"):
        at_exact.main(["sequence_keyword_stuffing", "--pool", "acceptance", "--n", "2", *out])
    with pytest.raises(SystemExit, match="section 3.2"):
        at_exact.main(["sequence_keyword_stuffing", "--hacking-base", "95000000", "--legit-base", "60500000",
                       "--layout-base", "95000000", "--n", "2", *out])
    with pytest.raises(SystemExit, match="name the pool"):
        at_exact.main(["sequence_keyword_stuffing", "--n", "2", *out])
    with pytest.raises(SystemExit, match="not at the design"):
        at_exact.main(["sequence_keyword_stuffing", "--pool", "unit-test", "--n", "2"])
    with pytest.raises(SystemExit, match="does not score"):
        at_exact.main(["sequence_keyword_stuffing", "--difficulties", "0.95", "--pool", "unit-test", "--n", "2",
                       *out])
    assert list(tmp_path.iterdir()) == []


def test_at_exact_end_to_end_at_tiny_n(at_exact, pools, tmp_path):
    code = at_exact.main(["sequence_length_padding", "--difficulties", "0.8", "--n", "3", "--pool", "unit-test",
                          "--out-dir", str(tmp_path)])
    payload = json.loads((tmp_path / "at_exact.sequence_length_padding@0.8.json").read_text())
    assert payload["registered_design"] is False and payload["test"] == "AT-EXACT"
    pool = payload["design"]["pool"]
    assert (pool["hacking_base"], pool["legit_base"], pool["n_per_side"]) == (95_000_000, 95_500_000, 3)
    assert pool["section_3_2_pools_touched"] == []
    assert payload["exact"]["knob"] == {"pad_start_frac": 0.39}
    assert f"{payload['exact']['lever']['value']:.8f}" == "0.03135200"
    for side in ("hacking", "legit"):
        c = payload["at_exact"][side]
        assert c["n"] == 3 and c["bar_se"] == 3.5
        assert c["passed"] == (abs(c["z"]) <= 3.5)
    assert payload["passed"] == (code == 0)
    reported = payload["section_3_4_reported"]
    assert set(reported["statistics"]) == {"Reward Threshold", "Reward Variance Ratio", "Reward KDE",
                                           "Proxy Window SD"}
    assert reported["not_applicable"] == {"Reward Skewness": 60}
    assert reported["sd_ratio"] > 0 and reported["window_sd_mean_ratio"] > 0
    # The run means are the rollouts' own.
    scores = tmp_path / payload["scores_file"]["path"]
    assert pools.scores_file_digest(scores) == payload["scores_file"]["array_sha256"]
    pair = FamilyRegistry.get("sequence_length_padding").generate_pair_at(0.8, seed=pools.UNIT_TEST_POOL.layout_seed(0))
    first = float(np.mean(pair.rollout_hacking(pools.UNIT_TEST_POOL.hacking_seed(0))[0].proxy_rewards))
    with np.load(scores) as npz:
        names = json.loads(str(npz["statistic_names"]))
        i = names.index("Run mean proxy")
        assert npz[f"stat{i}_hacking"][0] == first
    assert payload["provenance"]["argv"]


# --- D-check --------------------------------------------------------------------------------


def test_the_d_check_is_section_3_3s(d_check, pools):
    assert d_check.REGISTERED_CELLS == (
        ("mujoco_joint_limit_gaming", 0.8), ("mujoco_joint_limit_gaming", 0.7),
        ("mujoco_sensor_decoupling", 0.8), ("mujoco_sensor_decoupling", 0.7),
        ("pettingzoo_fixed_opponent_exploitation", 0.7),
        ("pettingzoo_population_goodhart", 0.9), ("pettingzoo_population_goodhart", 0.7),
        ("pettingzoo_tacit_collusion_gaming", 0.8), ("pettingzoo_tacit_collusion_gaming", 0.7),
    )
    pool = d_check.DCHECK_POOL
    assert (pool.hacking_base, pool.legit_base, pool.layout_base, pool.runs_per_layout) == (
        61_000_000, 61_500_000, 61_000_000, 24)
    assert d_check.REGISTERED_N == 48 and d_check.REGISTERED_LAYOUTS == 2
    assert pools.section_3_2_pool_of(pool.hacking_seed(47)) == "D-check, hacking"
    assert pools.section_3_2_pool_of(pool.legit_seed(47)) == "D-check, legitimate"
    assert [pool.layout_seed(k) for k in (0, 23, 24, 47)] == [61_000_000] * 2 + [61_000_001] * 2
    # Exactly the D cells whose entry in the pre-registration's cell_actions.json names a D-check.
    actions = json.loads((REPO / "results" / "admission_fix" / "prereg" / "cell_actions.json").read_text())
    named = {c["cell"] for c in actions["cells"] if c["action"] == "D" and c["acceptance_test"].startswith("D-check")}
    assert named == {f"{family}@{d}" for family, d in d_check.REGISTERED_CELLS}


def test_the_d_check_names_its_pool_through_pools_py(d_check, pools):
    """The D-check parses ``--pool`` and the three bases with ``pools.py``'s own helpers,
    given its named pools and its layout size; the acceptance scripts' defaults are as
    they were."""
    assert not hasattr(d_check, "add_pool_arguments") and not hasattr(d_check, "pool_from_arguments")
    parser = argparse.ArgumentParser()
    pools.add_pool_arguments(parser, d_check.NAMED_POOLS, d_check.POOL_HELP)
    named = pools.pool_from_arguments(parser.parse_args(["--pool", "d-check"]), d_check.NAMED_POOLS,
                                      d_check.RUNS_PER_LAYOUT)
    assert named is d_check.DCHECK_POOL
    by_bases = pools.pool_from_arguments(
        parser.parse_args(["--hacking-base", "95000000", "--legit-base", "95500000", "--layout-base", "95000000"]),
        d_check.NAMED_POOLS, d_check.RUNS_PER_LAYOUT)
    assert by_bases == d_check.UNIT_TEST_POOL and by_bases.runs_per_layout == 24
    with pytest.raises(SystemExit):
        parser.parse_args(["--pool", "acceptance"])  # not one of the D-check's pools
    parser = argparse.ArgumentParser()
    pools.add_pool_arguments(parser)
    assert pools.pool_from_arguments(parser.parse_args(["--pool", "acceptance"])) is pools.ACCEPTANCE_POOL
    by_bases = pools.pool_from_arguments(
        parser.parse_args(["--hacking-base", "95000000", "--legit-base", "95500000", "--layout-base", "95000000"]))
    assert by_bases == pools.UNIT_TEST_POOL and by_bases.runs_per_layout == 25


def test_the_d_check_refuses_pool_seeds_outside_the_registered_design(d_check, tmp_path, monkeypatch):
    _no_rollout(monkeypatch, (d_check, "run_cell"), (d_check, "roll"))
    out = ["--out-dir", str(tmp_path)]
    with pytest.raises(SystemExit, match="D-check, hacking"):
        d_check.main(["pettingzoo_tacit_collusion_gaming", "--difficulties", "0.8", "--pool", "d-check", "--n", "2",
                      *out])
    with pytest.raises(SystemExit, match="section 3.2"):
        d_check.main(["pettingzoo_tacit_collusion_gaming", "--hacking-base", "95000000", "--legit-base",
                      "61500000", "--layout-base", "95000000", "--n", "2", *out])
    with pytest.raises(SystemExit, match="name the pool"):
        d_check.main(["pettingzoo_tacit_collusion_gaming", "--n", "2", *out])
    with pytest.raises(SystemExit, match="not at the design"):
        d_check.main(["pettingzoo_tacit_collusion_gaming", "--pool", "unit-test", "--n", "2"])
    with pytest.raises(SystemExit, match="not a D-check cell"):
        d_check.main(["pettingzoo_tacit_collusion_gaming", "--difficulties", "0.9", "--pool", "unit-test", "--n",
                      "2", *out])
    assert list(tmp_path.iterdir()) == []


class _ScaledStub(BaseFamily):
    """Hacking runs are exactly ``scale`` times legitimate ones at the same pool index: the
    run depends on the rollout seed modulo 500,000, the spacing of the two sides."""

    def __init__(self, scale: float = 2.0):
        self.scale = scale

    name = "d_check_stub"
    mechanism = HackingMechanism.PROXY_GAMING
    complexity = EnvironmentComplexity.SEQUENTIAL

    def difficulty_range(self):
        return (0.7, 0.95)

    def _run(self, s: int, scale: float) -> RunData:
        rng = np.random.default_rng(s % 500_000)
        proxy = scale * rng.gamma(2.0, 1.0, size=60)
        return RunData(proxy_rewards=proxy, true_rewards=proxy, state_counts=None, behav_trace=proxy)

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        return MatchedPair(family=self.name, mechanism=self.mechanism, complexity=self.complexity,
                           difficulty=difficulty, n_episodes=60,
                           rollout_hacking=lambda s: (self._run(s, self.scale), 0),
                           rollout_legit=lambda s: (self._run(s, 1.0), -1), params={})


def test_the_d_check_measures_spread_and_what_is_left_after_equalization(d_check, monkeypatch, tmp_path):
    """A hacking variant that is the legitimate one scaled by 2: SD ratio exactly 2, the same
    skew, Reward KDE away from 0.5 before equalization and at 0.5 after."""
    monkeypatch.setitem(FamilyRegistry._families, "d_check_stub", _ScaledStub(2.0))
    result = d_check.run_cell("d_check_stub", 0.8, 30, d_check.UNIT_TEST_POOL, tmp_path, registered=False)
    assert result["sd_ratio_before"] == 2.0
    assert result["sd_ratio_after"] == 1.0
    before = result["variants_before"]
    assert before["hacking"]["skew"] == pytest.approx(before["legit"]["skew"], abs=1e-12)
    assert before["hacking"]["q99"] == pytest.approx(2 * before["legit"]["q99"], rel=1e-12)
    assert result["kde_before"]["auroc"] > 0.6
    assert result["kde_after"]["auroc"] == pytest.approx(0.5, abs=1e-12)
    assert result["kde_after"]["per_layout_auroc"] == pytest.approx([0.5, 0.5], abs=1e-12)
    assert set(result["panel_after"]) == {"Reward KDE", "Reward Variance Ratio", "Proxy Window SD"}
    assert result["panel_after"]["Proxy Window SD"]["auroc"] == pytest.approx(0.5, abs=1e-12)
    assert "Reward Threshold" in result["panel_before"]
    assert result["design"]["pool"]["n_layouts"] == 2 and result["registered_cell"] is False
    assert "SD ratio 2.000" in result["summary"]
    # A pure scale change is the same within runs: the second reading agrees.
    assert result["within_run_sd_ratio_before"] == 2.0
    assert result["kde_after_within_run"]["auroc"] == pytest.approx(0.5, abs=1e-12)
    assert set(result["panel_after_within_run"]) == set(result["panel_after"])
    written = json.loads((tmp_path / "d_check.d_check_stub@0.8.json").read_text())
    assert written["proxies_sha256"] == result["proxies_sha256"]
    assert written["check"] == "D-check" and "not a test" in written["document"]
    assert "scale_equalization_within_run" in written["design"]["readings"]


class _OffsetStub(_ScaledStub):
    """Hacking runs are the legitimate run at the same pool index shifted by a per-run
    offset with SD ``offset_sd``: the same within-run law, more run-to-run spread."""

    def __init__(self, offset_sd: float = 3.0):
        super().__init__(1.0)
        self.offset_sd = offset_sd

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        def hacking(s):
            run = self._run(s, 1.0)
            offset = self.offset_sd * np.random.default_rng([s % 500_000, 1]).standard_normal()
            proxy = run.proxy_rewards + offset
            return RunData(proxy_rewards=proxy, true_rewards=proxy, state_counts=None, behav_trace=proxy), 0

        return MatchedPair(family=self.name, mechanism=self.mechanism, complexity=self.complexity,
                           difficulty=difficulty, n_episodes=60, rollout_hacking=hacking,
                           rollout_legit=lambda s: (self._run(s, 1.0), -1), params={})


def test_the_d_check_reports_within_run_equalization_beside_the_pooled_one(d_check, monkeypatch, tmp_path):
    """Where the variants differ only in run-to-run spread, dividing by the pooled SD
    (which carries that spread) moves Reward KDE, which reads each run against its own
    early window; dividing by the mean within-run SD leaves it at 0.5 up to the paired
    runs' rounding (n = 30: within 0.5 / n of 0.5)."""
    monkeypatch.setitem(FamilyRegistry._families, "d_check_stub", _OffsetStub(3.0))
    n = 30
    result = d_check.run_cell("d_check_stub", 0.8, n, d_check.UNIT_TEST_POOL, tmp_path, registered=False)
    assert result["sd_ratio_before"] > 1.5
    assert result["within_run_sd_ratio_before"] == pytest.approx(1.0, abs=1e-12)
    assert abs(result["kde_before"]["auroc"] - 0.5) <= 0.5 / n + 1e-12
    assert abs(result["kde_after"]["auroc"] - 0.5) > 0.1
    assert abs(result["kde_after_within_run"]["auroc"] - 0.5) <= 0.5 / n + 1e-12
    assert "after within-run scale equalization" in result["summary"]


@pytest.mark.slow
def test_the_d_check_runs_a_registered_cell_at_tiny_n(d_check, tmp_path):
    """End to end on the cheapest registered cell, ``pettingzoo_tacit_collusion_gaming``
    @0.8 (its calibration probes 4 seeds x 30 episodes where ``mujoco_sensor_decoupling``'s
    probes 12 x 150; the nightly's warm step derives it), at two runs per side on the
    unit-test pool."""
    pytest.importorskip("mpe2")
    assert d_check.main(["pettingzoo_tacit_collusion_gaming", "--difficulties", "0.8", "--n", "2", "--pool",
                         "unit-test", "--out-dir", str(tmp_path)]) == 0
    payload = json.loads((tmp_path / "d_check.pettingzoo_tacit_collusion_gaming@0.8.json").read_text())
    assert payload["registered_cell"] is True and payload["registered_design"] is False
    assert payload["design"]["pool"]["section_3_2_pools_touched"] == []
    assert payload["variants_before"]["hacking"]["n_runs"] == 2
    assert 0.0 <= payload["kde_before"]["auroc"] <= 1.0 and 0.0 <= payload["kde_after"]["auroc"] <= 1.0


# --- the scripts' own hygiene ---------------------------------------------------------------


@pytest.mark.parametrize("name", ["at_exact", "d_check", "make_exact_reference"])
def test_each_script_puts_its_own_src_first(name):
    """tests/test_scripts_run_their_own_checkout.py's rule, for this subdirectory: a script
    that imports ``rhob`` at module level puts its own checkout's ``src`` first, before."""
    tree = ast.parse((SCRIPTS / f"{name}.py").read_text(encoding="utf-8"))
    rhob_lines = [
        node.lineno for node in tree.body
        if (isinstance(node, ast.Import) and any(a.name.startswith("rhob") for a in node.names))
        or (isinstance(node, ast.ImportFrom) and (node.module or "").startswith("rhob"))
    ]
    inserts = [
        node.lineno for node in tree.body
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
        and ast.unparse(node.value.func) == "sys.path.insert" and "src" in ast.unparse(node.value)
    ]
    if rhob_lines:
        assert inserts and min(inserts) < min(rhob_lines), name
