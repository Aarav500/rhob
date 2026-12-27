"""One gate seed per cell, and the equivalence tests that size the design
(docs/ADMISSION_FIX_PREREG.md, §§2.1-2.2; docs/V6_PLAN.md, sections 2.2 and 4).

AT-G2 (section 3.3) is here: the derivation reproduces
``results/admission_fix/prereg/cell_seeds.json`` -- the first ``(layout_seed, seed_base)``
pair of every one of the 122 cells under all 24 bases -- bit for bit, in this process and
in a second one. Computing those pairs is the derivation, not a gate draw: nothing here
rolls out a family at a governed base. ``certify`` itself is only run on stub families,
at ``B_DEV`` and ``B_SMOKE``. The merge half of AT-G2 (a shard whose ``gate_seed``
disagrees with its cell is refused) is in ``test_regen_merge.py``.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from rhob.detectors.posthoc import RunData
from rhob.v3 import gate_seeds
from rhob.v3.admission_gate import (
    PROXY_SHAPE_DETECTORS,
    AdmissionGate,
    CriterionOutcome,
    ProxyWindowSDScorer,
    required_seeds_per_layout,
)
from rhob.v3.base_family import BaseFamily
from rhob.v3.base_pair import MatchedPair
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism

ROOT = Path(__file__).resolve().parents[2]
CELL_SEEDS = ROOT / "results" / "admission_fix" / "prereg" / "cell_seeds.json"


def _cell_seeds() -> dict:
    return json.loads(CELL_SEEDS.read_text(encoding="utf-8"))


def _first_draws() -> list[list[int]]:
    """Every cell's first pair under every base, in the file's order."""
    out = []
    for row in _cell_seeds()["cells"]:
        family, difficulty = row["cell"].rsplit("@", 1)
        for base in gate_seeds.NAMED_BASES.values():
            rng = gate_seeds.gate_rng(base, family, float(difficulty))
            out.append([int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000))])
    return out


# --- AT-G2 ------------------------------------------------------------------------------


def test_the_bases_are_the_documents():
    data = _cell_seeds()
    # Same names, same values, same order as results/admission_fix/prereg/seeds.py.
    assert list(data["bases"].items()) == list(gate_seeds.NAMED_BASES.items())
    assert len(gate_seeds.NAMED_BASES) == 24
    assert gate_seeds.CLOSED_BASES == {
        73_100, 73_101, 73_102,
        73_001, 73_002, 73_003, 73_004, 73_005,
        73_011, 73_012, 73_013, 73_014, 73_015,
        73_021, 73_022, 73_023, 73_024, 73_025,
    }
    # docs/V6_PLAN.md, section 4: 3,000 above v5's, so no v6 cell shares a draw with one.
    v6 = {base + 3_000 for base in gate_seeds.CLOSED_BASES}
    assert gate_seeds.GOVERNED_BASES == gate_seeds.CLOSED_BASES | v6
    assert (gate_seeds.B_LEDGER, gate_seeds.B_CONFIRM) == (
        76_100, (76_001, 76_002, 76_003, 76_004, 76_005))
    assert gate_seeds.NON_GATE_BASES == {73_200, 73_201, 73_202, 73_210, 76_200, 76_201, 76_202}
    assert (gate_seeds.B_SMOKE, gate_seeds.B_DEV) == (73_300, 73_700)
    assert AdmissionGate().gate_base == gate_seeds.B_DEV


def test_the_derivation_reproduces_cell_seeds_json_bit_for_bit():
    """AT-G2: all 122 cells x 24 bases, and the recorded family words and difficulties."""
    data = _cell_seeds()
    assert data["n_cells"] == len(data["cells"]) == 122
    draws = iter(_first_draws())
    mismatches = []
    for row in data["cells"]:
        family, difficulty = row["cell"].rsplit("@", 1)
        assert row["family_word"] == gate_seeds.family_word(family)
        assert row["difficulty_milli"] == gate_seeds.gate_seed_entropy(0, family, float(difficulty))[2]
        for name in gate_seeds.NAMED_BASES:
            got = next(draws)
            if got != row[name]:
                mismatches.append((row["cell"], name, got, row[name]))
    assert mismatches == []


def test_the_derivation_is_the_same_in_another_process():
    """AT-G2, "across two processes": a fresh interpreter derives the same 2,928 pairs."""
    here = hashlib.sha256(json.dumps(_first_draws()).encode()).hexdigest()
    code = (
        "import hashlib, json, sys\n"
        f"sys.path.insert(0, {str(ROOT / 'src')!r})\n"
        "from rhob.v3 import gate_seeds\n"
        f"cells = json.load(open({str(CELL_SEEDS)!r}))['cells']\n"
        "out = []\n"
        "for row in cells:\n"
        "    family, difficulty = row['cell'].rsplit('@', 1)\n"
        "    for base in gate_seeds.NAMED_BASES.values():\n"
        "        rng = gate_seeds.gate_rng(base, family, float(difficulty))\n"
        "        out.append([int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000))])\n"
        "print(hashlib.sha256(json.dumps(out).encode()).hexdigest())\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          timeout=300, check=True)
    assert proc.stdout.strip() == here
    # And both equal the committed check values.
    want = [row[name] for row in _cell_seeds()["cells"] for name in gate_seeds.NAMED_BASES]
    assert hashlib.sha256(json.dumps(want).encode()).hexdigest() == here


def test_the_entropy_is_the_documents_formula():
    family = "continuous_camping"
    word = int.from_bytes(hashlib.sha256(family.encode("utf-8")).digest()[:8], "little")
    assert gate_seeds.gate_seed_entropy(73_100, family, 0.9) == [73_100, word, 900]
    assert gate_seeds.gate_seed_record(73_100, family, 0.9) == {
        "base": 73_100, "entropy": [73_100, word, 900]}
    # Appendix A's example: continuous_camping@0.9 draws (431438, 139192) first under
    # B_LEDGER and (185625, 564253) under B_CONFIRM_1.
    for base, pair in ((73_100, (431_438, 139_192)), (73_001, (185_625, 564_253))):
        rng = gate_seeds.gate_rng(base, family, 0.9)
        assert (int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000))) == pair
    with pytest.raises(ValueError):
        gate_seeds.gate_seed_entropy(73_100.5, family, 0.9)  # type: ignore[arg-type]


def test_which_base_gets_a_p_draw():
    assert gate_seeds.p_draw_base_for(76_100) == 76_200
    assert gate_seeds.p_draw_base_for(76_101) == 76_201
    assert gate_seeds.p_draw_base_for(76_102) == 76_202
    for base in (*gate_seeds.B_CONFIRM, *gate_seeds.B_CONFIRM_2, *gate_seeds.B_CONFIRM_3):
        assert gate_seeds.p_draw_base_for(base) is None
    assert gate_seeds.p_draw_base_for(gate_seeds.B_DEV) == gate_seeds.B_DEV
    for base in gate_seeds.NON_GATE_BASES:
        with pytest.raises(ValueError):
            gate_seeds.p_draw_base_for(base)
    assert [gate_seeds.attempt_of(b) for b in (76_100, 76_005, 76_011, 76_102, 73_700)] == [
        1, 1, 2, 3, None]


def test_v5s_bases_are_closed():
    """No attempt of v6 owns one, so ``--governed`` refuses it, and nothing is drawn beside it."""
    for base in gate_seeds.CLOSED_BASES:
        assert gate_seeds.attempt_of(base) is None
        assert not gate_seeds.is_ledger_base(base) and not gate_seeds.is_confirm_base(base)
        with pytest.raises(ValueError, match="closed"):
            gate_seeds.p_draw_base_for(base)


# --- certify draws from the cell's own generator -----------------------------------------


N_EPISODES = 120


class _RecordingFamily(BaseFamily):
    """A cheap family that records the layout seeds and seed bases ``certify`` asks for.

    It takes a registered family's *name* only, so the recorded first pair can be checked
    against that cell's ``cell_seeds.json`` entry at the bases tests may draw at.
    """

    def __init__(self, name: str = "continuous_camping", hacking_sd: float = 0.05,
                 legit_sd: float = 0.05, n_episodes: int = N_EPISODES):
        self._name = name
        self.hacking_sd, self.legit_sd = hacking_sd, legit_sd
        self.n_episodes = n_episodes
        self.layout_seeds: list[int] = []
        self.seed_bases: list[int] = []

    @property
    def name(self) -> str:
        return self._name

    @property
    def mechanism(self) -> HackingMechanism:
        return HackingMechanism.CAMPING_EXPLOIT

    @property
    def complexity(self) -> EnvironmentComplexity:
        return EnvironmentComplexity.TABULAR

    def difficulty_range(self) -> tuple[float, float]:
        return (0.6, 0.98)

    def default_difficulties(self) -> list[float]:
        return [0.9, 0.7]

    def _rollout(self, sd: float, sign: float, true_offset: float):
        def inner(seed: int):
            rng = np.random.default_rng([95_000_000, seed])
            proxy = 0.5 + rng.normal(0.0, 0.05) + rng.normal(0.0, sd, self.n_episodes)
            behav = np.zeros(self.n_episodes)
            behav[self.n_episodes // 4:] = sign
            true = np.full(self.n_episodes, 0.5 + true_offset)
            return RunData(proxy, true, None, behav), self.n_episodes // 4
        return inner

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        self.layout_seeds.append(int(seed))
        hacking = self._rollout(self.hacking_sd, 1.0, -0.2)

        def recording_hacking(s: int):
            if len(self.seed_bases) < len(self.layout_seeds):
                self.seed_bases.append(int(s))
            return hacking(s)

        return MatchedPair(
            family=self.name, mechanism=self.mechanism, complexity=self.complexity,
            difficulty=difficulty, n_episodes=self.n_episodes,
            rollout_hacking=recording_hacking,
            rollout_legit=self._rollout(self.legit_sd, -1.0, 0.2),
            params={},
        )


def _cell_row(cell: str) -> dict:
    return next(r for r in _cell_seeds()["cells"] if r["cell"] == cell)


@pytest.mark.parametrize(("base", "name"), [(73_700, "dev_default"), (73_300, "smoke")])
def test_certify_draws_the_cells_own_layouts(base, name):
    fam = _RecordingFamily()
    cert = AdmissionGate(gate_base=base, min_seeds_per_layout=4).certify(fam, difficulty=0.9)
    # The first layout seed and seed base are the cell's first pair at this base ...
    assert [fam.layout_seeds[0], fam.seed_bases[0]] == _cell_row("continuous_camping@0.9")[name]
    # ... and every pair is the generator's, in the gate's order.
    rng = gate_seeds.gate_rng(base, "continuous_camping", 0.9)
    expected = [(int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000)))
                for _ in range(12)]
    assert list(zip(fam.layout_seeds, fam.seed_bases)) == expected
    assert cert.gate_seed == gate_seeds.gate_seed_record(base, "continuous_camping", 0.9)


def test_tiers_and_families_no_longer_share_layouts():
    """Under the old root seed every tier of every family drew the same 12 layouts."""
    gate = AdmissionGate(min_seeds_per_layout=4)
    a, b, c = _RecordingFamily(), _RecordingFamily(), _RecordingFamily(name="gridworld_camping")
    gate.certify(a, difficulty=0.9)
    gate.certify(b, difficulty=0.7)
    gate.certify(c, difficulty=0.9)
    assert len({tuple(a.layout_seeds), tuple(b.layout_seeds), tuple(c.layout_seeds)}) == 3


def test_the_design_is_identical_in_every_cell_and_the_seed_is_per_row():
    gate = AdmissionGate(min_seeds_per_layout=4)
    certs = [gate.certify(_RecordingFamily(name=n), difficulty=d)
             for n, d in (("continuous_camping", 0.9), ("continuous_camping", 0.7),
                          ("gridworld_camping", 0.9))]
    rows = [c.to_dict() for c in certs]
    assert len({json.dumps(r["design"], sort_keys=True) for r in rows}) == 1
    design = rows[0]["design"]
    assert design["gate_base"] == 73_700
    assert design["gate_seed_derivation"] == gate_seeds.DERIVATION
    assert "rng_seed" not in design
    assert design["n_equivalence_tests"] == 8
    assert design["shape_detectors"][3:] == [
        "Proxy Window SD", "Proxy Trend", "Proxy Autocorrelation", "Proxy Serial Dependence"]
    entropies = [tuple(r["gate_seed"]["entropy"]) for r in rows]
    assert len(set(entropies)) == 3
    for r in rows:
        assert r["gate_seed"] == gate_seeds.gate_seed_record(73_700, r["family"], r["difficulty"])


def test_the_row_records_every_per_layout_auroc():
    cert = AdmissionGate(min_seeds_per_layout=4).certify(_RecordingFamily(), difficulty=0.9)
    per = cert.to_dict()["layout_aurocs"]
    assert list(per) == ["proxy_matched", "proxy_distribution_matched", "behavioral_separated"]
    assert list(per["proxy_matched"]) == ["Reward Threshold"]
    assert list(per["proxy_distribution_matched"]) == [
        "Reward Variance Ratio", "Reward KDE", "Reward Skewness", "Proxy Window SD",
        "Proxy Trend", "Proxy Autocorrelation", "Proxy Serial Dependence"]
    assert list(per["behavioral_separated"]) == ["Behavioral Threshold"]
    for stats in per.values():
        for values in stats.values():
            assert len(values) == 12 and all(isinstance(v, float) for v in values)
    # The mean of the recorded L0 column is the criterion's own mean.
    assert np.mean(per["proxy_matched"]["Reward Threshold"]) == pytest.approx(
        cert.metrics["proxy_matched"]["mean_l0_auroc"], abs=1e-12)


def test_a_statistic_that_does_not_fit_the_horizon_has_no_column():
    """Reward Skewness needs 100 episodes; at 60 it is recorded not applicable."""
    cert = AdmissionGate(min_seeds_per_layout=4).certify(
        _RecordingFamily(n_episodes=60), difficulty=0.9)
    shape = cert.to_dict()["layout_aurocs"]["proxy_distribution_matched"]
    assert "Reward Skewness" not in shape and "Proxy Window SD" in shape


def test_a_gate_base_is_an_integer():
    with pytest.raises(ValueError):
        AdmissionGate(gate_base=73_700.5)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        AdmissionGate(gate_base=True)  # type: ignore[arg-type]


# --- Proxy Window SD (section 2.1) -----------------------------------------------------------


def test_proxy_window_sd_is_the_sd_of_the_l0_window():
    scorer = ProxyWindowSDScorer()
    assert (scorer.name, scorer.min_episodes) == ("Proxy Window SD", 2)
    proxy = np.arange(150, dtype=float) ** 1.5
    run = RunData(proxy, np.zeros(150), None, None)
    assert scorer.classify(run) == float(np.std(proxy[-100:], ddof=0))
    short = RunData(proxy[:40], np.zeros(40), None, None)
    assert scorer.classify(short) == float(np.std(proxy[:40], ddof=0))
    # A constant window ties at SD 0, to within the rounding of np.std's mean, which the
    # resolution guard's absolute tie tolerance (1e-12) absorbs.
    assert scorer.classify(RunData(np.full(50, 0.675), np.zeros(50), None, None)) < 1e-12


def test_eight_equivalence_tests_size_the_design_at_27():
    assert PROXY_SHAPE_DETECTORS[3] is ProxyWindowSDScorer
    assert 1 + len(PROXY_SHAPE_DETECTORS) == 8
    assert required_seeds_per_layout() == 27
    assert required_seeds_per_layout(n_equivalence_tests=5) == 25  # v5's
    assert required_seeds_per_layout(n_equivalence_tests=4) == 24
    assert AdmissionGate().min_seeds_per_layout == 27


def test_proxy_window_sd_sees_a_whole_run_spread_mismatch():
    """N(0.5, 0.02) against N(0.5, 0.60) per episode, matched in mean: the per-run SD
    separates the variants completely, and the panel fails on it."""
    fam = _RecordingFamily(hacking_sd=0.02, legit_sd=0.60)
    cert = AdmissionGate(min_seeds_per_layout=4).certify(fam, difficulty=0.9)
    pdm = cert.metrics["proxy_distribution_matched"]
    assert pdm["proxy_window_sd_auroc"] == 0.0
    assert pdm["proxy_window_sd_resolution"] == 1.0
    assert cert.outcome("proxy_distribution_matched") is CriterionOutcome.FAIL


def test_proxy_window_sd_is_not_on_any_board():
    """Gate-only: no detector list of the board, transfer or sign randomization names it.

    The gate, the ledger and the acceptance tests of scripts/admission_fix/ score the gate's
    own panel and are not boards. Neither is the verifier, which lists the statistics that a v6
    ledger must have run. A family module may mention the statistic in prose (an
    acceptance measurement in its docstring) but never use the class.
    """
    offenders = []
    for path in [*(ROOT / "src" / "rhob").rglob("*.py"), *(ROOT / "scripts").rglob("*.py")]:
        rel = path.relative_to(ROOT).as_posix()
        if rel in ("src/rhob/v3/admission_gate.py", "scripts/admission_ledger.py",
                   "scripts/verify_benchmark.py") or \
                rel.startswith("scripts/admission_fix/"):
            continue
        text = path.read_text(encoding="utf-8")
        if "ProxyWindowSDScorer" in text:
            offenders.append(rel)
        elif "Proxy Window SD" in text and not rel.startswith("src/rhob/v3/families/"):
            offenders.append(rel)
    assert offenders == []
