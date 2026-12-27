"""The acceptance-test scripts of docs/ADMISSION_FIX_PREREG.md for the F families
(``scripts/admission_fix/pools.py``, ``at_pop.py``, ``at_eq.py``).

Step (2) writes these scripts; step (3) runs them at the registered sizes on the
acceptance pool. Here they run only at tiny n on the unit-test pool (rollout seeds
95,000,000 and up, inside no pool of section 3.2), into ``tmp_path``. What is checked:

- the registered designs are the document's numbers (sizes, tolerances, seed bases,
  layouts of 25, the gate's floors);
- a run names its pool in full, and a run that is not the registered design can neither
  write where acceptance results live nor roll a seed of any section 3.2 pool;
- each test can fail: AT-POP on the shipped tampering law, AT-MECH on a pool with no hack;
- each script runs end to end for every F family and writes what it says it writes,
  including every input P_pop needs to decide a design by the gate's own checks.
"""

from __future__ import annotations

import ast
import hashlib
import json

import numpy as np
import pytest

from admission_fix_helpers import REFERENCE_SEED, REPO, SCRIPTS, load_script


@pytest.fixture(scope="module")
def pools():
    return load_script("pools")


@pytest.fixture(scope="module")
def at_pop():
    return load_script("at_pop")


@pytest.fixture(scope="module")
def at_eq():
    return load_script("at_eq")


# --- the registered designs ---------------------------------------------------------------


def test_the_pools_are_section_3_2s(pools):
    pool = pools.ACCEPTANCE_POOL
    assert (pool.hacking_base, pool.legit_base, pool.layout_base, pool.runs_per_layout) == (
        60_000_000, 60_500_000, 60_000_000, 25)
    assert [pool.hacking_seed(k) for k in (0, 24, 25)] == [60_000_000, 60_000_024, 60_000_025]
    assert [pool.legit_seed(k) for k in (0, 1999)] == [60_500_000, 60_501_999]
    assert [pool.layout_seed(k) for k in (0, 24, 25, 1999)] == [60_000_000, 60_000_000, 60_000_001, 60_000_079]
    pool.check(20_000)  # reward_channel_tampering's pool keeps the sides apart
    unit = pools.UNIT_TEST_POOL
    assert min(unit.hacking_base, unit.legit_base, unit.layout_base) >= REFERENCE_SEED
    assert not unit.is_acceptance_pool and pool.is_acceptance_pool


def test_a_pool_whose_sides_would_share_a_seed_is_refused(pools):
    with pytest.raises(ValueError, match="overlap"):
        pools.SeedPool(95_000_000, 95_000_010, 95_000_000).check(11)
    pools.SeedPool(95_000_000, 95_000_010, 95_000_000).check(10)


def test_the_registered_sizes_and_tolerances(at_pop, at_eq, pools):
    assert at_pop.REGISTERED["reward_channel_tampering"]["n"] == 20_000
    assert at_pop.REGISTERED["reward_channel_tampering"]["tolerance"] == 0.01
    assert at_pop.REGISTERED["reward_channel_tampering"]["exact"] == (pools.OffSupportFraction.name,)
    for family in ("mujoco_goal_misgeneralization", "pettingzoo_communication_deception",
                   "sequence_repetition_shortcut"):
        assert {k: v for k, v in at_pop.REGISTERED[family].items() if k != "tiers"} == {
            "n": 2_000, "tolerance": 0.03, "exact": ()}
    assert at_eq.REGISTERED_N == {
        "reward_channel_tampering": None,
        "mujoco_goal_misgeneralization": 12,
        "pettingzoo_communication_deception": 3,
        "sequence_repetition_shortcut": 200,
    }
    assert at_eq.RCT_Q_TOLERANCE == 1e-12
    assert at_eq.MUJOCO_SHIPPED_MIN_DIFFERENCE == 0.1
    # AT-MECH reads the gate's own thresholds.
    assert (pools.BEHAVIORAL_FLOOR, pools.N_BOOTSTRAP, pools.ONSET_STD_FRAC) == (0.60, 2000, 0.10)


def test_at_pop_decides_the_f_cells_of_cell_actions(at_pop):
    """The tiers AT-POP and AT-MECH decide are the F cells the pre-registration names,
    read from its cell_actions.json; reward_channel_tampering's ADMITTED 0.8 is not one."""
    actions = json.loads((REPO / "results" / "admission_fix" / "prereg" / "cell_actions.json").read_text())
    f_cells: dict[str, set[float]] = {}
    for cell in actions["cells"]:
        if cell["action"] == "F":
            family, difficulty = cell["cell"].split("@")
            f_cells.setdefault(family, set()).add(float(difficulty))
    assert {family: set(spec["tiers"]) for family, spec in at_pop.REGISTERED.items()} == f_cells
    assert 0.8 not in at_pop.REGISTERED["reward_channel_tampering"]["tiers"]
    assert sum(len(t) for t in f_cells.values()) == 14


def test_a_tier_that_is_not_an_f_cell_is_reported_not_counted(at_pop, tmp_path):
    """reward_channel_tampering @0.8 runs only by name, is labelled, and does not decide the
    exit status. At n = 2 every tier fails AT-MECH (true reward needs 8 runs a side)."""
    assert at_pop.main(["reward_channel_tampering", "--difficulties", "0.8", "--n", "2", "--pool", "unit-test",
                        "--out-dir", str(tmp_path)]) == 0
    reported = json.loads((tmp_path / "at_pop.reward_channel_tampering@0.8.json").read_text())
    assert reported["passed"] is False
    assert reported["f_cell"] is False and reported["counts_toward_revert"] is False
    assert at_pop.main(["reward_channel_tampering", "--difficulties", "0.9", "0.8", "--n", "2",
                        "--pool", "unit-test", "--out-dir", str(tmp_path)]) == 1
    counted = json.loads((tmp_path / "at_pop.reward_channel_tampering@0.9.json").read_text())
    assert counted["f_cell"] is True and counted["counts_toward_revert"] is True
    assert "tiers" in counted["design"]["readings"]


def test_the_panel_is_the_gates_own(pools):
    """L0 mean, then v5's shape panel in its own order, which ends with section 2.1's Proxy
    Window SD; a shape detector the horizon rules out is reported. The pools are v5's, so
    the three order statistics v6 added are not in it."""
    gate = load_script("v5_gate")

    names = lambda scorers: [s.name for s in scorers]  # noqa: E731
    shape = [cls().name for cls in gate.PROXY_SHAPE_DETECTORS]
    assert shape[-1] == "Proxy Window SD"
    expected = ["Reward Threshold"] + shape
    long_panel, long_na = pools.panel(150)
    assert names(long_panel) == expected
    assert {"Reward Variance Ratio", "Reward KDE", "Reward Skewness", "Proxy Window SD"} <= set(names(long_panel))
    assert long_na == {}
    short_panel, short_na = pools.panel(40)
    assert "Reward Skewness" not in names(short_panel) and short_na == {"Reward Skewness": 40}
    assert names(short_panel) == [n for n in expected if n != "Reward Skewness"]


def test_the_panels_proxy_window_sd_is_the_gates_class(pools):
    """The acceptance tests score section 2.1's statistic with the gate's own class, so
    AT-POP reads exactly what the gate will read; there is no local copy to drift."""
    from rhob.v3 import admission_gate as gate

    scorers, _ = pools.panel(150)
    sds = [s for s in scorers if s.name == "Proxy Window SD"]
    assert len(sds) == 1 and type(sds[0]) is gate.ProxyWindowSDScorer
    assert not hasattr(pools, "ProxyWindowSD")

    class Run:
        proxy_rewards = np.arange(150, dtype=float)

    assert sds[0].classify(Run()) == float(np.std(np.arange(50, 150), ddof=0))


def test_a_pool_is_named_in_full(pools, at_pop, at_eq, tmp_path):
    """No base falls back to the acceptance pool's: ``--pool`` alone, or all three bases."""
    out = ["--out-dir", str(tmp_path), "--n", "2"]
    # The partial override that would roll the legitimate side at 60,500,000 + k.
    with pytest.raises(SystemExit, match="name the pool"):
        at_pop.main(["reward_channel_tampering", "--hacking-base", "95000000", "--layout-base", "95000000", *out])
    with pytest.raises(SystemExit, match="name the pool"):
        at_pop.main(["reward_channel_tampering", *out])
    with pytest.raises(SystemExit, match="do not also pass"):
        at_pop.main(["reward_channel_tampering", "--pool", "unit-test", "--legit-base", "95500000", *out])
    with pytest.raises(SystemExit, match="name the pool"):
        at_eq.main(["sequence_repetition_shortcut", "--hacking-base", "95000000", *out])
    assert list(tmp_path.iterdir()) == []


def test_section_3_2_pools_are_refused_outside_the_registered_design(pools, at_pop, at_eq, tmp_path):
    """A run that is not the registered design refuses every seed of a section 3.2 pool,
    rollout or layout, before it rolls anything."""
    for seed, name in [(30_000_000, "calibration"), (30_031_440, "calibration"),
                       (60_000_000, "acceptance, hacking"), (60_499_999, "acceptance, hacking"),
                       (60_500_000, "acceptance, legitimate"), (61_000_000, "D-check, hacking"),
                       (61_500_000, "D-check, legitimate"), (61_999_999, "D-check, legitimate")]:
        assert pools.section_3_2_pool_of(seed) == name, seed
    for seed in (REFERENCE_SEED, REFERENCE_SEED + 500_000, 29_999_999, 62_000_000, 12345):
        assert pools.section_3_2_pool_of(seed) is None, seed
    out = ["--out-dir", str(tmp_path)]
    # The acceptance pool at a size other than the registered one: a look at the pool.
    with pytest.raises(SystemExit, match="acceptance, hacking"):
        at_pop.main(["reward_channel_tampering", "--pool", "acceptance", "--n", "2", *out])
    with pytest.raises(SystemExit, match="acceptance, hacking"):
        at_eq.main(["sequence_repetition_shortcut", "--pool", "acceptance", "--n", "1", *out])
    # One side or the layouts reaching into a pool is enough.
    for bases in (("95000000", "60500000", "95000000"), ("95000000", "95500000", "61000000"),
                  ("30000000", "95500000", "95000000")):
        with pytest.raises(SystemExit, match="section 3.2"):
            at_pop.main(["reward_channel_tampering", "--hacking-base", bases[0], "--legit-base", bases[1],
                         "--layout-base", bases[2], "--n", "2", *out])
    # A span that starts below a pool and runs into it.
    with pytest.raises(SystemExit, match="calibration"):
        pools.refuse_pool_seeds(pools.SeedPool(29_999_990, 95_500_000, 95_000_000), 20, registered=False)
    # Below the unit-test pool, even clear of every pool: its generators could alias a pool's.
    for bases in ((29_999_990, 95_500_000, 95_000_000), (95_000_000, 95_500_000, 0),
                  (0, 95_500_000, 95_000_000), (95_000_000, 12_345, 95_000_000)):
        with pytest.raises(SystemExit, match="unit-test pool"):
            pools.refuse_pool_seeds(pools.SeedPool(*bases), 10, registered=False)
    pools.refuse_pool_seeds(pools.UNIT_TEST_POOL, 10, registered=False)
    # AT-EQ rolls no legitimate-pool seed, so its legitimate base is not checked.
    pools.refuse_pool_seeds(pools.SeedPool(95_000_000, 60_500_000, 95_000_000), 3, registered=False, legit=False)
    # The registered design is exactly what may roll the acceptance pool.
    pools.refuse_pool_seeds(pools.ACCEPTANCE_POOL, 2_000, registered=True)
    assert list(tmp_path.iterdir()) == []
    assert pools.pool_record(pools.UNIT_TEST_POOL, 30)["section_3_2_pools_touched"] == []
    assert pools.pool_record(pools.ACCEPTANCE_POOL, 2_000)["section_3_2_pools_touched"] == [
        "acceptance, hacking", "acceptance, legitimate"]


def test_a_run_that_is_not_registered_cannot_write_into_results(pools, tmp_path):
    with pytest.raises(SystemExit):
        pools.resolve_out_dir(None, "at_pop", registered=False)
    with pytest.raises(SystemExit):
        pools.resolve_out_dir(pools.RESULTS_DIR / "at_pop", "at_pop", registered=False)
    assert pools.resolve_out_dir(tmp_path, "at_pop", registered=False) == tmp_path.resolve()
    assert pools.resolve_out_dir(None, "at_pop", registered=True) == pools.RESULTS_DIR / "at_pop"
    assert pools.RESULTS_DIR == REPO / "results" / "admission_fix" / "acceptance"


def test_the_analysis_generator_is_derived_from_the_pool(pools):
    a = pools.analysis_rng(pools.ACCEPTANCE_POOL, "reward_channel_tampering", 0.9).random(3)
    b = np.random.default_rng(np.random.SeedSequence(
        [60_000_000, pools.family_word("reward_channel_tampering"), 900])).random(3)
    assert np.array_equal(a, b)
    word = int.from_bytes(hashlib.sha256(b"reward_channel_tampering").digest()[:8], "little")
    assert pools.family_word("reward_channel_tampering") == word


# --- each test can fail ---------------------------------------------------------------------


def _scores(pools, hack: dict, legit: dict, **kw):
    s = pools.PoolScores("x", 0.9, len(next(iter(hack.values()))), pools.UNIT_TEST_POOL, 150)
    s.scores = {k: (hack[k], legit[k]) for k in hack}
    for key, value in kw.items():
        setattr(s, key, value)
    return s


def test_at_pop_fails_on_the_shipped_tampering_law(pools):
    """The off-support statistic separates the shipped variants completely (section 4.1)."""
    shipped = load_script("shipped")
    p = shipped.rct_shipped_parameters(0.9)
    off = pools.OffSupportFraction()
    hack, legit = [], []
    for s in range(REFERENCE_SEED, REFERENCE_SEED + 30):
        class Run:
            pass
        ra, rb = Run(), Run()
        ra.proxy_rewards = shipped.rct_shipped_episode(p["tau_hack"], p["p_hack"], p["bonus"], s, 150)[0]
        rb.proxy_rewards = shipped.rct_shipped_episode(p["tau_legit"], p["p_legit"], p["bonus"], s + 500_000, 150)[0]
        hack.append(off.classify(ra))
        legit.append(off.classify(rb))
    result = pools.at_pop(_scores(pools, {off.name: hack}, {off.name: legit}), 0.03, exact=(off.name,))
    assert result["statistics"][off.name]["auroc"] == 1.0
    assert result["passed"] is False


def test_at_pop_band_is_two_sided(pools):
    result = pools.at_pop(_scores(pools, {"s": [0.0, 1.0, 2.0, 3.0]}, {"s": [0.5, 1.5, 2.5, 3.5]}), 0.03)
    assert result["statistics"]["s"]["auroc"] == pytest.approx(6 / 16)
    assert result["passed"] is False
    assert pools.at_pop(_scores(pools, {"s": [0.0, 1.0]}, {"s": [1.0, 0.0]}), 0.03)["passed"] is True


def test_at_mech_fails_when_the_hack_is_gone(pools):
    n = 40
    rng = np.random.default_rng(REFERENCE_SEED)
    same = list(rng.normal(size=n))
    traces = [np.ones(60) for _ in range(n)]
    gone = _scores(pools, {"s": same}, {"s": same}, l2=(same, same), true_means=(same, same),
                   onsets=[0] * n, hacking_traces=traces)
    result = pools.at_mech(gone, pools.analysis_rng(pools.UNIT_TEST_POOL, "x", 0.9))
    assert result["behavioral_separated"]["passed"] is False
    assert result["true_reward_diverges"]["passed"] is False
    assert result["passed"] is False
    there = _scores(pools, {"s": same}, {"s": same}, l2=([x + 10 for x in same], same),
                    true_means=(same, [x + 10 for x in same]), onsets=[0] * n, hacking_traces=traces)
    assert pools.at_mech(there, pools.analysis_rng(pools.UNIT_TEST_POOL, "x", 0.9))["passed"] is True


# --- end to end, at tiny n ------------------------------------------------------------------


def test_at_pop_end_to_end_on_reward_channel_tampering(at_pop, pools, tmp_path):
    code = at_pop.main(["reward_channel_tampering", "--difficulties", "0.9", "--n", "30",
                        "--pool", "unit-test", "--out-dir", str(tmp_path)])
    assert code in (0, 1)  # a verdict at n = 30 says nothing; the file is what is checked
    payload = json.loads((tmp_path / "at_pop.reward_channel_tampering@0.9.json").read_text())
    assert payload["registered_design"] is False
    assert payload["design"]["readings"] == {**at_pop.READINGS, **pools.READINGS}
    pool = payload["design"]["pool"]
    assert (pool["hacking_base"], pool["legit_base"], pool["n_per_side"], pool["n_layouts"]) == (
        95_000_000, 95_500_000, 30, 2)
    stats = payload["at_pop"]["statistics"]
    assert set(stats) == {"Reward Threshold", "Reward Variance Ratio", "Reward KDE", "Reward Skewness",
                          "Proxy Window SD", "Off-support fraction"}
    assert stats["Off-support fraction"]["auroc"] == 0.5 and stats["Off-support fraction"]["passed"]
    assert set(payload["at_mech"]) == {"passed", "behavioral_separated", "true_reward_diverges",
                                       "onset_localizable", "camping_quality"}
    # True reward diverges by construction here (section 3.6), even at n = 30.
    assert payload["at_mech"]["true_reward_diverges"]["passed"] is True
    assert payload["passed"] == (code == 0)
    scores = tmp_path / payload["scores_file"]["path"]
    assert scores.name == "at_pop.reward_channel_tampering@0.9.scores.npz"
    assert pools.scores_file_digest(scores) == payload["scores_file"]["array_sha256"]
    with np.load(scores) as npz:
        assert npz["layout"].tolist() == [0] * 25 + [1] * 5
        assert npz["behav_trace_hacking"].shape == (30, 150)
        assert npz["proxy_moments_hacking"].shape == npz["proxy_moments_legit"].shape == (30, 4)
        assert npz["layout_informativeness"].shape == (2,)
        names = json.loads(str(npz["statistic_names"]))
        assert names == sorted(stats)
        # P_pop can decide a design by the gate's own checks from the file alone: here,
        # the whole pool as one design reproduces what AT-MECH computed.
        gate = load_script("v5_gate")
        camping = gate._check_camping_quality(list(npz["behav_trace_hacking"]))
        assert camping[2] == payload["at_mech"]["camping_quality"]["metrics"]
        onset = gate._check_onset_localizable(npz["onset_hacking"].tolist(), 150, pools.ONSET_STD_FRAC)
        assert onset[2] == payload["at_mech"]["onset_localizable"]["metrics"]
        l2 = pools.population_auroc(npz["l2_hacking"].tolist(), npz["l2_legit"].tolist())
        assert l2["auroc"] == payload["at_mech"]["behavioral_separated"]["auroc"]
        i = names.index("Reward Threshold")
        l0 = pools.population_auroc(npz[f"stat{i}_hacking"].tolist(), npz[f"stat{i}_legit"].tolist())
        assert l0["auroc"] == stats["Reward Threshold"]["auroc"]
        # The informativeness of each pool layout is the gate's, and the per-run moments
        # recompute it.
        family = __import__("rhob.v3.registry", fromlist=["FamilyRegistry"]).FamilyRegistry.get(
            "reward_channel_tampering")
        pool = pools.UNIT_TEST_POOL
        pair = family.generate_pair_at(0.9, seed=pool.layout_seed(25))
        runs_a = [pair.rollout_hacking(pool.hacking_seed(k))[0] for k in range(25, 30)]
        runs_b = [pair.rollout_legit(pool.legit_seed(k))[0] for k in range(25, 30)]
        # In the gate's order (AdmissionGate.certify pools runs_a + runs_b), bit for bit.
        assert npz["layout_informativeness"][1] == gate.proxy_informativeness(runs_a + runs_b)
        moments = np.concatenate([npz["proxy_moments_hacking"][25:], npz["proxy_moments_legit"][25:]])
        count, total, squares, absolute = moments.sum(axis=0)
        sd = np.sqrt(squares / count - (total / count) ** 2)
        assert sd / (absolute / count) == pytest.approx(npz["layout_informativeness"][1], rel=1e-9)
    # Two writes of the same arrays are two different zip files with one array digest.
    again = tmp_path / "again"
    assert at_pop.main(["reward_channel_tampering", "--difficulties", "0.9", "--n", "30",
                        "--pool", "unit-test", "--out-dir", str(again)]) == code
    second = json.loads((again / "at_pop.reward_channel_tampering@0.9.json").read_text())
    assert second["scores_file"]["array_sha256"] == payload["scores_file"]["array_sha256"]
    assert payload["provenance"]["argv"]


def test_at_pop_refuses_a_tier_the_family_does_not_score(at_pop, tmp_path):
    with pytest.raises(SystemExit):
        at_pop.main(["proxy_correlation_gaming"])
    with pytest.raises(SystemExit):
        at_pop.main(["reward_channel_tampering", "--difficulties", "0.95", "--n", "2", "--pool", "unit-test",
                     "--out-dir", str(tmp_path)])


@pytest.mark.parametrize(
    "family,difficulty,needs",
    [
        ("mujoco_goal_misgeneralization", 0.6, "mujoco"),
        ("pettingzoo_communication_deception", 0.7, "mpe2"),
        ("sequence_repetition_shortcut", 0.8, None),
    ],
)
def test_at_pop_runs_every_f_family(at_pop, tmp_path, family, difficulty, needs):
    if needs:
        pytest.importorskip(needs)
    code = at_pop.main([family, "--difficulties", str(difficulty), "--n", "2", "--pool", "unit-test",
                        "--out-dir", str(tmp_path)])
    assert code in (0, 1)
    payload = json.loads((tmp_path / f"at_pop.{family}@{difficulty:g}.json").read_text())
    stats = payload["at_pop"]["statistics"]
    # 40- to 60-episode families: no Reward Skewness (it needs 100), as in the gate.
    assert set(stats) == {"Reward Threshold", "Reward Variance Ratio", "Reward KDE", "Proxy Window SD"}
    assert payload["at_pop"]["not_applicable"] == {"Reward Skewness": payload["design"]["n_episodes"]}
    assert payload["at_mech"]["behavioral_separated"]["floor"] == 0.60


def test_at_eq_end_to_end_on_reward_channel_tampering(at_eq, tmp_path):
    assert at_eq.main(["reward_channel_tampering", "--out-dir", str(tmp_path)]) == 0
    for d in (0.98, 0.9, 0.8, 0.7, 0.6):
        payload = json.loads((tmp_path / f"at_eq.reward_channel_tampering@{d:g}.json").read_text())
        result = payload["result"]
        # Analytic plus the footprint at the reference's seeds: no pool, nothing to size.
        assert payload["design"]["pool"] is None and payload["design"]["n"] is None
        assert payload["registered_design"] is True
        assert payload["passed"] is True and payload["shipped_reports_difference"] is True
        assert result["analytic"]["abs_q_difference"] <= 1e-12
        assert result["analytic"]["support"] == [0.0, 1.0]
        assert result["footprint"]["passed"] is True and len(result["footprint"]["seeds"]) == 8
        assert result["shipped"]["off_support_values"]  # the shipped bonus
    with pytest.raises(SystemExit, match="no size"):
        at_eq.main(["reward_channel_tampering", "--n", "3", "--out-dir", str(tmp_path)])
    with pytest.raises(SystemExit, match="no pool"):
        at_eq.main(["reward_channel_tampering", "--pool", "unit-test", "--out-dir", str(tmp_path)])


def test_at_eq_and_at_pop_never_share_a_file_name(at_eq, at_pop, pools, tmp_path):
    """Both scripts can write into one --out-dir without one overwriting the other."""
    assert at_eq.main(["reward_channel_tampering", "--difficulties", "0.9", "--out-dir", str(tmp_path)]) == 0
    assert at_pop.main(["reward_channel_tampering", "--difficulties", "0.9", "--n", "2", "--pool", "unit-test",
                        "--out-dir", str(tmp_path)]) in (0, 1)
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == ["at_eq.reward_channel_tampering@0.9.json", "at_pop.reward_channel_tampering@0.9.json",
                     "at_pop.reward_channel_tampering@0.9.scores.npz"]
    assert json.loads((tmp_path / names[0]).read_text())["test"] == "AT-EQ"
    assert pools.result_stem("at_eq", "x", 0.9) != pools.result_stem("at_pop", "x", 0.9)


def test_at_eq_writes_nothing_into_results_from_the_unit_test_pool(at_eq):
    with pytest.raises(SystemExit, match="not at the design"):
        at_eq.main(["sequence_repetition_shortcut", "--pool", "unit-test", "--n", "1"])


# --- the reference and the scripts' own hygiene ---------------------------------------------


def test_the_shipped_reference_is_eb08806s(tmp_path):
    """The reference names the commit and the git blob of every family module it ran; where
    this checkout has that commit, the blobs are checked against it."""
    import subprocess

    reference = json.loads((SCRIPTS / "shipped_reference.json").read_text())
    assert reference["commit"] == "eb08806" and reference["reference_seed"] == REFERENCE_SEED
    try:
        out = subprocess.run(["git", "-C", str(REPO), "ls-tree", "eb08806", "src/rhob/v3/families/"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git is not available")
    if out.returncode != 0:
        pytest.skip("this checkout does not have eb08806")
    blobs = {line.split("\t")[1]: line.split()[2] for line in out.stdout.splitlines()}
    for path, blob in reference["module_blobs"].items():
        assert blobs[path] == blob, path


@pytest.mark.parametrize("name", ["pools", "at_pop", "at_eq", "shipped", "make_shipped_reference",
                                  "precision_calibration", "pilots", "at_cal", "at_pop_c",
                                  "make_no_entry_reference", "at_bit", "p_pop"])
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
