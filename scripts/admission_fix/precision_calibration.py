"""The calibration job of docs/ADMISSION_FIX_PREREG.md, section 3.5.

Derives, for every (family, tier) under the calibration-precision rule, the root of the
paired calibration gap by Brent's method, in the ``calibrations`` mode of
``.github/workflows/regenerate.yml``; and writes ``src/rhob/v3/precision_calibrations.json``
once every tier of every family under the rule has stopped or ended without stopping.
The rule's definitions (the adapters, the statistic, the gap, the numbers) are
:mod:`rhob.v3.precision_rule`'s; this script is the machinery that applies them on many
machines and over many runs and gets the single process's answer bit for bit.

**Unit of work.** One evaluation of one side of one (family, tier) on one *shard*: a
contiguous range of pair indices k, each pair's run-level L0 statistic (float64, written
with ``repr`` so it reads back bit for bit) and the shard's provenance (commit, numerics
block, CPU, the drawing-source digest and the digests of the modules the derivation
imports). An evaluation is the legitimate side, once per tier, or the hacking side at one
value of the family's parameter, over the main sample's n pairs (k = 256 .. 255 + n, n from
the family's pilot). Each evaluation is split into J shards, J from the pilot's measured
per-run cost (``precision_rule.shards_per_evaluation``).

**Rounds** (``plan``, ``shard``, ``merge``). The first round evaluates the legitimate side
and the hacking side at both ends of the shipped bracket, which Brent's method evaluates
first. The merge joins each evaluation's shards in pair-index order, refusing a missing,
duplicated or overlapping index, mixed commits, or numerics blocks that differ in anything
but the CPU; computes the paired gap with :func:`rhob.v3.precision_rule.paired_gap`, the
function the single-process path (:func:`derive_single_process`) uses; and :func:`replay`
runs ``scipy.optimize.brentq(f, a, b, xtol=2e-12, rtol=4 * eps, maxiter=100)`` from the
start over the stored gaps, f raising :class:`StopSignal` at ``|gap| <= tol`` and
:class:`RequestSignal` at a parameter with no stored gap. A request names the parameter a
single process would evaluate next, and the next round evaluates it. A tier *stops* on the
stop signal (its value is that parameter, a bracket end included); it *fails* AT-CAL when
the bracket ends' gaps have the same sign, when brentq returns or raises without the stop
signal, or when its sixteenth hacking evaluation (the bracket ends included) did not stop
it.

**Runs.** One run of the mode is four rounds and a commit job, which commits every
evaluation the run completed to ``results/admission_fix/calibrations/<family>/<tier>/
<i>.json.gz`` (i the evaluation's index in the tier's order: 0 the legitimate side, 1 and 2
the bracket ends, then each request) and, when every tier is done, writes
``src/rhob/v3/precision_calibrations.json`` (``finalize``). The next dispatch reads the
committed evaluations and continues. Evaluations of one tier must share their drawing
sources (the drawing-source digest every shard records), and a tier still running must
share them with the commit that continues it.

**Equivalence** (``--equivalence``). The derivation of one tier of
``rlhf_sparse_coverage_gaming`` (0.8) at n = 64 on pilot-range pairs, k = 0..63, at J = 4,
through the same rounds; nothing is committed, the run's evaluations are carried to the
next run as an artifact, and the value is printed with ``float.hex``. ``derive-local
--equivalence`` computes the same value in one process; the two must agree bit for bit
before the first dispatch that counts (step 3).

**Seeds.** Pair k is on rollout seed ``30_000_000 + k`` at layout seed ``30_000_000``
(section 3.2). The seed base comes from the pilots file the design is read from; a file
whose pilots ran at a test base (at or above 95,000,000, unused by every pool) is accepted
only with ``--test-seed-base`` naming it, and every output records it. Step (3) never
passes it. At the calibration pool's base only the main sample (k >= 256, n pairs) and the
equivalence run's k < 64 are drawn here; the pilots' k < 256 are ``pilots.py``'s.

    python scripts/admission_fix/precision_calibration.py plan --round R \\
        --committed results/admission_fix/calibrations --run-evaluations DIR [--equivalence]
    python scripts/admission_fix/precision_calibration.py shard --spec JSON --out SHARD.json
    python scripts/admission_fix/precision_calibration.py merge --round R --shards DIR \\
        --committed ... --run-evaluations DIR --out DIR --run-id ID [--equivalence]
    python scripts/admission_fix/precision_calibration.py finalize --committed ... \\
        --run-evaluations DIR [--copy-to results/admission_fix/calibrations] [--equivalence]
    python scripts/admission_fix/precision_calibration.py derive-local --equivalence
    python scripts/admission_fix/precision_calibration.py status --committed ...
    python scripts/admission_fix/precision_calibration.py check-modules
    python scripts/admission_fix/precision_calibration.py discard --family F [--tier D | --rederive]

``status`` names a running tier whose evaluations were drawn from other drawing sources
(a source changed between dispatches): the plan will not continue it, and ``discard``
removes its evaluations so it starts again at this commit. ``check-modules`` is step
(4a)'s check of the file's module digests; a family it names is derived again with
``discard --rederive`` (its evaluations and entry removed) and a calibrations dispatch.
Both run only before C*.

This file is a drawing source (section 8): it imports only ``src/`` and the standard and
numerical libraries, never another script, so nothing outside the drawing sources reaches
a derived value.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
# Run against this checkout's sources (tests/test_scripts_run_their_own_checkout.py).
sys.path.insert(0, str(_REPO_ROOT / "src"))

import numpy as np  # noqa: E402
from scipy.optimize import brentq  # noqa: E402

from rhob.v3 import precision_rule as rule  # noqa: E402

#: Where the counting runs' evaluations are committed (section 3.5, "Runs").
CALIBRATIONS_DIR = _REPO_ROOT / "results" / "admission_fix" / "calibrations"
#: The pilots' record (step 3), the design every derivation reads.
PILOTS_PATH = _REPO_ROOT / "results" / "admission_fix" / "pilots.json"
#: C*'s record (step 4a): once it exists, no calibrations file is written.
FROZEN_SOURCE_PATH = _REPO_ROOT / "admission" / "frozen_source.json"
#: One run of the mode: four rounds, then the commit job.
ROUNDS_PER_RUN = 4
#: GitHub's limit on one matrix (section 3.5, "Budget").
MATRIX_LIMIT = 256
#: The equivalence run: one tier of the cheap family, n = 64 on pilot-range pairs, at J = 4
#: so that the run joins shards as the counting runs do.
EQUIVALENCE_FAMILY = "rlhf_sparse_coverage_gaming"
EQUIVALENCE_TIER = 0.8
EQUIVALENCE_SHARDS = 4

SHARD_SCHEMA = "rhob.precision_calibration.shard/1"
EVALUATION_SCHEMA = "rhob.precision_calibration.evaluation/1"
PILOTS_SCHEMA = rule.PILOTS_SCHEMA

#: Where this script chooses something the document leaves open (for section 13).
READINGS: dict[str, str] = {
    "numbers": (
        "the SE bar, tol, n's coefficient, n_C's and the two bars are taken at "
        "design_numbers.json's full precision (0.007877572670691182 sigma_run, "
        "0.0019693931676727956, 32228.8759761088, 17331.9733027074, 18.951936111111113 "
        "CPU-h and 3 x 14,091 x 0.31 s), which the document quotes rounded"
    ),
    "common_random_numbers": (
        "pair k's two sides share the hacking run's random stream: the hacking side is "
        "pair(layout 30,000,000).rollout_hacking(30,000,000 + k) at the parameter, the "
        "legitimate side the legitimate variant on that same generator; the families' own "
        "rollout_legit offsets its stream by 1,000 so the gate's arms never share one, "
        "which the paired run does not. AT-NUM's paired-run digest (numerics_probe.py) is of "
        "these same paired runs, k = 0..15, so it measures the runs this job evaluates; "
        "with rollout_legit its legitimate side would have been main-sample pair k + 1,000's"
    ),
    "paired_gap": (
        "the gap is mean_k(hacking_k - legit_k), summed with math.fsum; its SE is the SD "
        "(ddof 1) of the differences over sqrt n"
    ),
    "sixteen": (
        "a tier fails when its sixteenth hacking evaluation (the bracket ends included) "
        "did not stop it: a seventeenth is never requested; the sixteenth may stop it"
    ),
    "round_one": (
        "round 1 evaluates the legitimate side and both bracket ends; a tier whose first "
        "end already meets the tolerance stops there even though the second was evaluated"
    ),
    "sources_across_runs": (
        "evaluations of one tier come from several runs at different commits (each run "
        "commits its evaluations); every one records the drawing-source digest of its "
        "commit, a tier's must agree, and a tier still running must agree with the "
        "continuing commit's. The numerics blocks are held equal (CPU aside) within an "
        "evaluation's shards, as section 3.5 says, not across runs. This is stricter than "
        "section 3.5, which only refuses mixed commits within an evaluation: a source change "
        "between dispatches strands the tiers still running, and the procedure is to restart "
        "them (discard removes their evaluations; status names them); a tier that ended keeps "
        "its evaluations, and step (4a)'s re-derivation (discard --rederive) applies only to a "
        "family whose entry records a module that moved"
    ),
    "sample_size_floor": (
        "n is at least two pairs: at a pilot correlation above about 0.99997 the formula gives "
        "one or none, from which the achieved SE AT-CAL bounds is undefined"
    ),
    "local_derivation": (
        "derive-local at the calibration pool draws only the equivalence run (k < 64); the "
        "main sample is derived only by the calibrations mode on CI"
    ),
    "tip_and_c_star": (
        "a counting calibrations run starts only when its commit is the branch tip (a dispatch "
        "queued behind a running one is created before that one commits); the mode, finalize "
        "and discard run only before C* (admission/frozen_source.json)"
    ),
    "equivalence": (
        "the equivalence run derives rlhf_sparse_coverage_gaming @0.8 at n = 64 on pairs "
        "k = 0..63 with its pilot's sigma_run and J = 4; it commits nothing and carries its "
        "evaluations to the next run (from_run) as an artifact when four rounds do not "
        "finish it"
    ),
    "achieved_se": (
        "AT-CAL's achieved SE is the paired gap's SE at the tier's value, against the bar "
        "at the pilot's sigma_run (the sigma_run tol is set from)"
    ),
}


class CalibrationError(RuntimeError):
    """A refusal: the inputs are not what the derivation may proceed from."""


class StopSignal(Exception):
    """f met ``|gap| <= tol`` at ``parameter``: the tier stops with that value."""

    def __init__(self, parameter: float):
        super().__init__(parameter)
        self.parameter = float(parameter)


class RequestSignal(Exception):
    """f has no stored gap at ``parameter``: the next round evaluates it."""

    def __init__(self, parameter: float):
        super().__init__(parameter)
        self.parameter = float(parameter)


class SixteenEvaluations(Exception):
    """The single-process path would make a seventeenth hacking evaluation."""


# --------------------------------------------------------------------------------------
# Designs: what each tier's derivation is, from the pilots
# --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TierDesign:
    family: str
    tier: float
    n: int
    k_start: int
    seed_base: int
    sigma_run: float
    rho: float
    shards: int
    equivalence: bool = False

    @property
    def tier_key(self) -> str:
        return rule.tier_key(self.tier)

    @property
    def tol(self) -> float:
        return rule.tolerance(self.sigma_run)

    @property
    def test_seed_base(self) -> bool:
        return self.seed_base != rule.CALIBRATION_SEED_BASE

    @property
    def bracket(self) -> tuple[float, float]:
        lo, hi = rule.adapter(self.family).bracket
        return float(lo), float(hi)

    @property
    def ks(self) -> range:
        return range(self.k_start, self.k_start + self.n)


def load_pilots(path: Path, test_seed_base: Optional[int] = None) -> dict[str, Any]:
    """The pilots' record, refused unless its seed base is the one this run may use: the
    calibration pool's, or the test-only base named by ``test_seed_base``."""
    try:
        pilots = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise CalibrationError(f"no {path}: the pilots of section 3.5 come first (step 3)") from None
    except (OSError, ValueError) as exc:
        raise CalibrationError(f"{path}: not JSON ({exc})") from exc
    if not isinstance(pilots, dict) or pilots.get("schema") != PILOTS_SCHEMA:
        raise CalibrationError(f"{path}: schema is not {PILOTS_SCHEMA!r}")
    base = pilots.get("seed_base")
    expected = rule.CALIBRATION_SEED_BASE if test_seed_base is None else int(test_seed_base)
    if base != expected:
        if test_seed_base is None:
            raise CalibrationError(
                f"{path}: its pilots ran at seed base {base!r}, not the calibration pool's "
                f"{rule.CALIBRATION_SEED_BASE}; a test base is accepted only with --test-seed-base")
        raise CalibrationError(f"{path}: its pilots ran at seed base {base!r}, not --test-seed-base {test_seed_base}")
    rule.check_seed_base(expected)
    if not isinstance(pilots.get("families"), dict):
        raise CalibrationError(f"{path}: no families")
    return pilots


def designs(pilots: dict[str, Any], equivalence: bool = False,
            reverted: Iterable[str] = ()) -> list[TierDesign]:
    """Every tier the derivation covers, in a fixed order: each family the pilots put under
    the rule, at each tier, with n, sigma_run, rho and J from its pilot; or, with
    ``equivalence``, the equivalence run's one tier. A family whose change step (4)
    reverted (``reverted``: the calibrations file lists it so) is derived no more."""
    reverted = set(reverted)
    base = int(pilots["seed_base"])
    if equivalence:
        fam = pilots["families"].get(EQUIVALENCE_FAMILY)
        if not fam or rule.tier_key(EQUIVALENCE_TIER) not in fam.get("tiers", {}):
            raise CalibrationError(f"the pilots have no {EQUIVALENCE_FAMILY} @ {EQUIVALENCE_TIER}")
        _check_rollout(EQUIVALENCE_FAMILY, fam)
        tier = fam["tiers"][rule.tier_key(EQUIVALENCE_TIER)]
        return [TierDesign(EQUIVALENCE_FAMILY, EQUIVALENCE_TIER, rule.EQUIVALENCE_PAIRS, 0, base,
                           float(tier["sigma_run"]), float(tier["rho"]), EQUIVALENCE_SHARDS, True)]
    out = []
    for family in sorted(pilots["families"]):
        fam = pilots["families"][family]
        if family not in rule.RULE_FAMILIES:
            raise CalibrationError(f"the pilots name {family!r}, not a family under or possibly under the rule")
        if not fam.get("under_rule") or family in reverted:
            continue
        rule.adapter(family)  # refuses a family under the rule without an adapter
        _check_rollout(family, fam)
        tiers = fam.get("tiers", {})
        if sorted(tiers) != sorted(rule.tier_key(t) for t in rule.TIERS):
            raise CalibrationError(f"{family}: the pilots' tiers {sorted(tiers)} are not every tier")
        for d in rule.TIERS:
            t = tiers[rule.tier_key(d)]
            rho, sigma, n = float(t["rho"]), float(t["sigma_run"]), int(t["n"])
            if n != rule.sample_size(rho):
                raise CalibrationError(f"{family} @ {d}: the pilots' n {n} is not "
                                       f"max(2, ceil(1.2 x 32,229 x (1 - rho))) = {rule.sample_size(rho)}")
            shards = int(t["shards_per_evaluation"])
            if shards != rule.shards_per_evaluation(n, float(t["seconds_per_run_measured"])):
                raise CalibrationError(f"{family} @ {d}: J {shards} is not the pilot's measured cost's")
            out.append(TierDesign(family, d, n, rule.MAIN_SAMPLE_START, base, sigma, rho, shards))
    if not out:
        raise CalibrationError("the pilots put no family under the rule")
    return out


def _check_rollout(family: str, fam: dict[str, Any]) -> None:
    """Refuse a calibration whose rollout is not the one the family's pilot ran on.

    ``precision_rule.BATCHED_ROLLOUT`` is set in step (3) after AT-BIT and before the pilots
    (``pilots.py`` refuses a switch that disagrees with a family's AT-BIT outcome), and the
    pilot records the rollout it ran on. A switch moved after the pilots would calibrate a
    family on a rollout other than the one its pilot ran and its s priced (section 3.5)."""
    recorded = fam.get("rollout")
    current = rule.rollout_path(family)
    if recorded != current:
        raise CalibrationError(
            f"{family}: its pilot ran on the {recorded!r} rollout and this calibration would run on "
            f"the {current!r} one (precision_rule.BATCHED_ROLLOUT); the switch is set after AT-BIT "
            "and before the pilots, and is not moved between the pilots and the calibration")


# --------------------------------------------------------------------------------------
# Seeds
# --------------------------------------------------------------------------------------


def check_pairs(seed_base: int, k_start: int, n: int, equivalence: bool) -> None:
    """Refuse a draw outside the main sample or the equivalence run at the calibration
    pool; at a test base, any k (the base is above every pool)."""
    rule.check_seed_base(seed_base)
    if n < 1 or k_start < 0:
        raise CalibrationError(f"pairs {k_start}..{k_start + n - 1} are not a range of pair indices")
    if k_start + n > 500_000:
        raise CalibrationError("a calibration pool is taken to reach base + k for k < 500,000")
    if seed_base != rule.CALIBRATION_SEED_BASE:
        return
    if equivalence:
        if (k_start, n) != (0, rule.EQUIVALENCE_PAIRS):
            raise CalibrationError(f"the equivalence run draws k = 0..{rule.EQUIVALENCE_PAIRS - 1} "
                                   f"at the calibration pool, not {k_start}..{k_start + n - 1}")
    elif k_start < rule.MAIN_SAMPLE_START:
        raise CalibrationError(
            f"pairs from k = {k_start}: at the calibration pool the main sample starts at "
            f"k = {rule.MAIN_SAMPLE_START} (k < 256 is the pilots')")


# --------------------------------------------------------------------------------------
# Shards
# --------------------------------------------------------------------------------------


def split(k_start: int, n: int, shards: int) -> list[tuple[int, int]]:
    """``shards`` contiguous ranges covering k_start .. k_start + n - 1, as even as can be."""
    if shards < 1 or shards > n:
        raise CalibrationError(f"{shards} shards of {n} pairs")
    q, r = divmod(n, shards)
    out, lo = [], k_start
    for j in range(shards):
        hi = lo + q + (1 if j < r else 0)
        out.append((lo, hi))
        lo = hi
    return out


def _parameter_hex(p: Optional[float]) -> Optional[str]:
    return None if p is None else float(p).hex()


def _parameter_of(hex_or_none: Optional[str]) -> Optional[float]:
    return None if hex_or_none is None else float.fromhex(hex_or_none)


def shard_specs(design: TierDesign, index: int, side: str, parameter: Optional[float],
                round_number: int) -> list[dict[str, Any]]:
    """The shard specs of one evaluation."""
    out = []
    ranges = split(design.k_start, design.n, design.shards)
    for j, (lo, hi) in enumerate(ranges):
        out.append({
            "family": design.family, "tier": design.tier_key, "index": index, "side": side,
            "parameter_hex": _parameter_hex(parameter), "k_start": lo, "k_stop": hi,
            "eval_k_start": design.k_start, "n": design.n, "seed_base": design.seed_base,
            "equivalence": design.equivalence, "round": round_number, "shard": j,
            "shards": len(ranges),
        })
    return out


def _drawing_source_digest() -> str:
    from rhob.v3 import frozen_source  # noqa: PLC0415

    return frozen_source.drawing_source_digest("HEAD", _REPO_ROOT)


def run_shard(spec: dict[str, Any],
              evaluate: Optional[Callable[..., np.ndarray]] = None) -> dict[str, Any]:
    """Evaluate one shard: per-index statistics, provenance (stamped after the work)."""
    from rhob.v3.provenance import provenance_block  # noqa: PLC0415

    tier = rule.tier_of(spec["tier"])
    parameter = _parameter_of(spec["parameter_hex"])
    if (spec["side"] == "legit") != (parameter is None) or spec["side"] not in ("legit", "hacking"):
        raise CalibrationError(f"side {spec['side']!r} with parameter {spec['parameter_hex']!r}")
    check_pairs(spec["seed_base"], spec["eval_k_start"], spec["n"], spec["equivalence"])
    if not (spec["eval_k_start"] <= spec["k_start"] < spec["k_stop"] <= spec["eval_k_start"] + spec["n"]):
        raise CalibrationError(f"shard {spec['k_start']}..{spec['k_stop']} is outside its evaluation")
    ad = rule.adapter(spec["family"])
    evaluate = evaluate or rule.statistics
    started = time.perf_counter()
    stats = evaluate(spec["family"], tier, spec["side"], parameter,
                     range(spec["k_start"], spec["k_stop"]), spec["seed_base"])
    stats = np.asarray(stats, dtype=np.float64)
    seconds = time.perf_counter() - started
    return {
        "schema": SHARD_SCHEMA,
        "spec": dict(spec),
        "statistics": [repr(float(x)) for x in stats],
        # The rollout that computed the statistics: the family's per-run loop, or its
        # batched rollout once AT-BIT passed (precision_rule.BATCHED_ROLLOUT). The merge
        # refuses shards of one evaluation that disagree on it, as on the rest.
        "adapter": {"parameter": ad.parameter, "bracket": [float(b) for b in ad.bracket],
                    "horizon": ad.horizon, "rollout": rule.rollout_path(spec["family"])},
        "drawing_source_digest": _drawing_source_digest(),
        "modules": rule.module_digests(spec["family"]),
        "seconds": seconds,
        "provenance": provenance_block(test_seed_base=spec["seed_base"] != rule.CALIBRATION_SEED_BASE),
    }


def shard_file_name(spec: dict[str, Any]) -> str:
    return f"{spec['family']}__{spec['tier']}__{spec['index']}__{spec['shard']}.json"


# --------------------------------------------------------------------------------------
# The merge of one evaluation's shards
# --------------------------------------------------------------------------------------

#: The spec fields every shard of one evaluation shares.
_EVALUATION_FIELDS = ("family", "tier", "index", "side", "parameter_hex", "eval_k_start", "n",
                      "seed_base", "equivalence", "round", "shards")


def _numerics_but_cpu(prov: dict[str, Any]) -> Any:
    numerics = prov.get("numerics")
    if not isinstance(numerics, dict):
        return numerics
    return {k: v for k, v in numerics.items() if k != "cpu"}


def _statistic(text: Any) -> float:
    if not isinstance(text, str):
        raise CalibrationError(f"a statistic {text!r} is not written with repr")
    value = float(text)
    if not math.isfinite(value) or repr(value) != text:
        raise CalibrationError(f"a statistic {text!r} does not read back as itself")
    return value


def merge_evaluation(shards: list[dict[str, Any]], run_id: str,
                     allow_dirty: bool = False) -> dict[str, Any]:
    """Join one evaluation's shards in pair-index order into the evaluation record.

    Refuses: shards of different evaluations; a missing, duplicated or overlapping index;
    mixed commits; numerics blocks that differ in anything but the CPU; different drawing
    sources or module digests; a dirty or unknown tree (unless ``allow_dirty``, a test
    option the record carries).
    """
    if not shards:
        raise CalibrationError("no shards")
    for s in shards:
        if s.get("schema") != SHARD_SCHEMA:
            raise CalibrationError(f"a shard's schema is {s.get('schema')!r}")
    ref = shards[0]
    for s in shards[1:]:
        for name in _EVALUATION_FIELDS:
            if s["spec"].get(name) != ref["spec"].get(name):
                raise CalibrationError(f"shards of one evaluation disagree on {name}: "
                                       f"{s['spec'].get(name)!r} vs {ref['spec'].get(name)!r}")
    spec = ref["spec"]
    ordered = sorted(shards, key=lambda s: (s["spec"]["k_start"], s["spec"]["k_stop"]))
    where = f"{spec['family']} @ {spec['tier']} evaluation {spec['index']}"
    expect = spec["eval_k_start"]
    statistics: list[float] = []
    for s in ordered:
        lo, hi = s["spec"]["k_start"], s["spec"]["k_stop"]
        if lo < expect:
            raise CalibrationError(f"{where}: pair indices {lo}..{expect - 1} are duplicated or overlap")
        if lo > expect:
            raise CalibrationError(f"{where}: pair indices {expect}..{lo - 1} are missing")
        values = [_statistic(x) for x in s["statistics"]]
        if len(values) != hi - lo:
            raise CalibrationError(f"{where}: shard {lo}..{hi - 1} holds {len(values)} statistics")
        statistics += values
        expect = hi
    if expect != spec["eval_k_start"] + spec["n"]:
        raise CalibrationError(f"{where}: pair indices {expect}..{spec['eval_k_start'] + spec['n'] - 1} are missing")
    commits = {(s["provenance"].get("git") or {}).get("commit") for s in shards}
    if len(commits) != 1 or None in commits:
        raise CalibrationError(f"{where}: shards from mixed or unknown commits {sorted(map(str, commits))}")
    for s in shards:
        dirty = (s["provenance"].get("git") or {}).get("dirty")
        if dirty is not False and not allow_dirty:
            raise CalibrationError(f"{where}: a shard was drawn from a dirty or unknown tree ({dirty!r})")
    numerics = [_numerics_but_cpu(s["provenance"]) for s in shards]
    if any(n != numerics[0] for n in numerics):
        raise CalibrationError(f"{where}: the shards' numerics blocks differ in more than the CPU")
    for name in ("drawing_source_digest", "modules", "adapter"):
        if any(s.get(name) != ref.get(name) for s in shards):
            raise CalibrationError(f"{where}: the shards' {name} differ")
    if ref["spec"]["shards"] != len(shards):
        raise CalibrationError(f"{where}: {len(shards)} shards, planned {ref['spec']['shards']}")
    test_base = spec["seed_base"] != rule.CALIBRATION_SEED_BASE
    return {
        "schema": EVALUATION_SCHEMA,
        "family": spec["family"],
        "tier": spec["tier"],
        "index": spec["index"],
        "side": spec["side"],
        "parameter_hex": spec["parameter_hex"],
        "parameter": _parameter_of(spec["parameter_hex"]),
        "parameter_name": ref["adapter"]["parameter"],
        "bracket": ref["adapter"]["bracket"],
        "horizon": ref["adapter"]["horizon"],
        "rollout": ref["adapter"].get("rollout"),
        "n": spec["n"],
        "k_start": spec["eval_k_start"],
        "seed_base": spec["seed_base"],
        "test_seed_base": test_base,
        "equivalence": spec["equivalence"],
        "statistics": [repr(x) for x in statistics],
        "commit": next(iter(commits)),
        "drawing_source_digest": ref["drawing_source_digest"],
        "modules": ref["modules"],
        "round": spec["round"],
        "run_id": str(run_id),
        "allow_dirty": bool(allow_dirty),
        "shards": [{"k_start": s["spec"]["k_start"], "k_stop": s["spec"]["k_stop"],
                    "cpu": ((s["provenance"].get("numerics") or {}).get("cpu")),
                    "seconds": s.get("seconds"), "provenance": s["provenance"]} for s in ordered],
    }


# --------------------------------------------------------------------------------------
# Evaluation files
# --------------------------------------------------------------------------------------


def evaluation_path(root: Path, family: str, tier_key: str, index: int) -> Path:
    return Path(root) / family / tier_key / f"{index}.json.gz"


def write_evaluation(root: Path, evaluation: dict[str, Any]) -> Path:
    """Write one evaluation, gzip with no time or name in its header: equal content, equal
    bytes."""
    path = evaluation_path(root, evaluation["family"], evaluation["tier"], evaluation["index"])
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(evaluation, sort_keys=True, indent=1).encode("utf-8") + b"\n"
    with path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz:
        gz.write(data)
    return path


def read_evaluation(path: Path) -> dict[str, Any]:
    try:
        with gzip.open(path, "rb") as fh:
            evaluation = json.loads(fh.read().decode("utf-8"))
    except (OSError, ValueError) as exc:
        raise CalibrationError(f"{path}: not a gzipped JSON evaluation ({exc})") from exc
    if not isinstance(evaluation, dict) or evaluation.get("schema") != EVALUATION_SCHEMA:
        raise CalibrationError(f"{path}: schema is not {EVALUATION_SCHEMA!r}")
    want = evaluation_path(path.parents[2], evaluation["family"], evaluation["tier"], evaluation["index"])
    if Path(path).resolve() != want.resolve():
        raise CalibrationError(f"{path}: holds {evaluation['family']} @ {evaluation['tier']} "
                               f"evaluation {evaluation['index']}")
    return evaluation


Evaluations = dict[tuple[str, str], dict[int, dict[str, Any]]]


def load_evaluations(*roots: Optional[Path]) -> Evaluations:
    """Every evaluation under ``roots``; one held twice must be identical."""
    out: Evaluations = {}
    for root in roots:
        if root is None or not Path(root).is_dir():
            continue
        for path in sorted(Path(root).glob("*/*/*.json.gz")):
            ev = read_evaluation(path)
            tier = out.setdefault((ev["family"], ev["tier"]), {})
            prior = tier.get(ev["index"])
            if prior is not None and prior != ev:
                raise CalibrationError(f"{path}: {ev['family']} @ {ev['tier']} evaluation "
                                       f"{ev['index']} differs from the one already read")
            tier[ev["index"]] = ev
    return out


# --------------------------------------------------------------------------------------
# The replay and a tier's state
# --------------------------------------------------------------------------------------


def brent(f: Callable[[float], float], a: float, b: float) -> float:
    """``scipy.optimize.brentq`` with section 3.5's parameters (SciPy's defaults)."""
    return brentq(f, a, b, xtol=rule.BRENTQ_XTOL, rtol=rule.BRENTQ_RTOL, maxiter=rule.BRENTQ_MAXITER)


@dataclass
class Replay:
    """What one replay of brentq over stored gaps ended with."""

    outcome: str  # "stop", "request" or "failed"
    parameter: Optional[float] = None
    failure: Optional[str] = None
    visits: list[float] = field(default_factory=list)


def replay(a: float, b: float, gaps: dict[float, float], tol: float) -> Replay:
    """Run brentq from the start over ``gaps`` (parameter -> stored gap).

    f returns the stored gap, raises :class:`StopSignal` when it meets ``|gap| <= tol``
    and :class:`RequestSignal` when no gap is stored for the parameter. Deterministic, so
    a request names what a single process would evaluate next.
    """
    visits: list[float] = []

    def f(p: float) -> float:
        p = float(p)
        visits.append(p)
        if p not in gaps:
            raise RequestSignal(p)
        gap = gaps[p]
        if abs(gap) <= tol:
            raise StopSignal(p)
        return gap

    try:
        root = brent(f, a, b)
    except StopSignal as stop:
        return Replay("stop", stop.parameter, visits=visits)
    except RequestSignal as request:
        return Replay("request", request.parameter, visits=visits)
    except ValueError as exc:
        same = a in gaps and b in gaps and np.sign(gaps[a]) == np.sign(gaps[b])
        what = "same-sign bracket" if same else "brentq raised"
        return Replay("failed", failure=f"{what}: {exc}", visits=visits)
    except RuntimeError as exc:
        return Replay("failed", failure=f"brentq raised without the stop signal: {exc}", visits=visits)
    return Replay("failed", failure=f"brentq returned {root!r} without the stop signal", visits=visits)


@dataclass
class TierState:
    design: TierDesign
    status: str  # "needs", "stopped" or "failed"
    needs: list[tuple[int, str, Optional[float]]] = field(default_factory=list)
    value: Optional[float] = None
    stop_index: Optional[int] = None
    failure: Optional[str] = None
    gaps: list[tuple[int, float, float]] = field(default_factory=list)  # (index, parameter, gap)

    @property
    def terminal(self) -> bool:
        return self.status in ("stopped", "failed")

    def summary(self) -> str:
        d = self.design
        head = f"{d.family} @ {d.tier_key}"
        if self.status == "stopped":
            return (f"{head}: STOPPED at evaluation {self.stop_index}, value {self.value!r} "
                    f"({float(self.value).hex()}), {len(self.gaps)} hacking evaluations")
        if self.status == "failed":
            return f"{head}: ENDED WITHOUT STOPPING (fails AT-CAL): {self.failure}"
        wanted = ", ".join(f"{i}: {side}" + ("" if p is None else f" at {p!r}") for i, side, p in self.needs)
        return f"{head}: running, {len(self.gaps)} hacking evaluations; next {wanted}"


def _check_tier_evaluations(design: TierDesign, evs: dict[int, dict[str, Any]],
                            head_digest: Optional[str]) -> None:
    where = f"{design.family} @ {design.tier_key}"
    indices = sorted(evs)
    if indices != list(range(len(indices))):
        raise CalibrationError(f"{where}: evaluation indices {indices} are not 0..{len(indices) - 1}")
    if 0 in evs and evs[0]["side"] != "legit":
        raise CalibrationError(f"{where}: evaluation 0 is not the legitimate side")
    ad = rule.adapter(design.family)
    for i, ev in evs.items():
        if i > 0 and ev["side"] != "hacking":
            raise CalibrationError(f"{where}: evaluation {i} is not the hacking side")
        for name, want in (("n", design.n), ("k_start", design.k_start), ("seed_base", design.seed_base),
                           ("equivalence", design.equivalence), ("parameter_name", ad.parameter),
                           ("bracket", [float(x) for x in ad.bracket]), ("horizon", ad.horizon)):
            if ev.get(name) != want:
                raise CalibrationError(f"{where}: evaluation {i}'s {name} {ev.get(name)!r} is not "
                                       f"the design's {want!r}")
        if len(ev["statistics"]) != design.n:
            raise CalibrationError(f"{where}: evaluation {i} holds {len(ev['statistics'])} statistics")
        if ev.get("allow_dirty") and not design.test_seed_base:
            raise CalibrationError(f"{where}: evaluation {i} merged shards of a dirty tree (a test option)")
    digests = {ev["drawing_source_digest"] for ev in evs.values()}
    if len(digests) > 1:
        raise CalibrationError(f"{where}: evaluations drawn from different drawing sources {sorted(digests)}")
    modules = {json.dumps(ev["modules"], sort_keys=True) for ev in evs.values()}
    if len(modules) > 1:
        raise CalibrationError(f"{where}: evaluations drawn from different module digests")
    rollouts = {ev.get("rollout") for ev in evs.values()}
    if len(rollouts) > 1:
        raise CalibrationError(f"{where}: evaluations computed by different rollouts {sorted(map(str, rollouts))}")
    hacking = [ev["parameter"] for i, ev in evs.items() if i > 0]
    if len(set(hacking)) != len(hacking):
        raise CalibrationError(f"{where}: a parameter is evaluated twice")
    if len(hacking) > rule.MAX_HACKING_EVALUATIONS:
        raise CalibrationError(f"{where}: {len(hacking)} hacking evaluations, more than "
                               f"{rule.MAX_HACKING_EVALUATIONS}")
    if head_digest is not None and digests and digests != {head_digest}:
        raise CalibrationError(
            f"{where}: its evaluations were drawn from drawing sources {sorted(digests)}, not this "
            f"commit's {head_digest}; a tier is not continued on other drawing sources")


def tier_state(design: TierDesign, evs: dict[int, dict[str, Any]],
               head_digest: Optional[str] = None) -> TierState:
    """Where a tier stands, from its stored evaluations: what it needs next, its value, or
    why it ended without stopping. ``head_digest`` (the continuing commit's drawing-source
    digest) is checked against the evaluations of a tier that is not yet done."""
    _check_tier_evaluations(design, evs, None)
    a, b = design.bracket
    if not evs:
        return TierState(design, "needs", needs=[(0, "legit", None), (1, "hacking", a), (2, "hacking", b)])
    if 0 not in evs:
        raise CalibrationError(f"{design.family} @ {design.tier_key}: no legitimate evaluation")
    legit = np.array([_statistic(x) for x in evs[0]["statistics"]])
    gaps: dict[float, float] = {}
    by_parameter: dict[float, int] = {}
    listed = []
    for i in sorted(evs):
        if i == 0:
            continue
        ev = evs[i]
        hack = np.array([_statistic(x) for x in ev["statistics"]])
        p = float(ev["parameter"])
        gaps[p] = rule.paired_gap(hack, legit)
        by_parameter[p] = i
        listed.append((i, p, gaps[p]))
    state = TierState(design, "needs", gaps=listed)
    missing_ends = [p for p in (a, b) if p not in gaps]
    if missing_ends:
        if set(by_parameter) - {a, b}:
            raise CalibrationError(f"{design.family} @ {design.tier_key}: evaluations beyond the bracket "
                                   "ends before both ends are evaluated")
        nxt = len(evs)
        state.needs = [(nxt + j, "hacking", p) for j, p in enumerate(missing_ends)]
        _check_tier_evaluations(design, evs, head_digest)
        return state
    if by_parameter[a] != 1 or by_parameter[b] != 2:
        raise CalibrationError(f"{design.family} @ {design.tier_key}: the bracket ends are not evaluations 1 and 2")
    result = replay(a, b, gaps, design.tol)
    visited = []
    for p in result.visits:
        if p in gaps and p not in visited:
            visited.append(p)
    beyond = [p for p in visited if p not in (a, b)]
    stored_beyond = [p for i, p, _ in listed if i > 2]
    if stored_beyond[:len(beyond)] != beyond or len(stored_beyond) != len(beyond):
        raise CalibrationError(
            f"{design.family} @ {design.tier_key}: the stored evaluations {stored_beyond} are not the "
            f"ones the replay asks for, in its order ({beyond})")
    if result.outcome == "stop":
        state.status, state.value, state.stop_index = "stopped", result.parameter, by_parameter[result.parameter]
    elif result.outcome == "request":
        if len(listed) >= rule.MAX_HACKING_EVALUATIONS:
            state.status = "failed"
            state.failure = (f"the tier reached its {rule.MAX_HACKING_EVALUATIONS}th hacking evaluation "
                             f"without stopping (the next would be at {result.parameter!r})")
        else:
            state.needs = [(len(evs), "hacking", result.parameter)]
            _check_tier_evaluations(design, evs, head_digest)
    else:
        state.status, state.failure = "failed", result.failure
    return state


def states(design_list: list[TierDesign], evaluations: Evaluations,
           head_digest: Optional[str] = None) -> list[TierState]:
    known = {(d.family, d.tier_key) for d in design_list}
    for key in evaluations:
        if key not in known:
            raise CalibrationError(f"evaluations of {key[0]} @ {key[1]}, which the design does not cover")
    return [tier_state(d, evaluations.get((d.family, d.tier_key), {}), head_digest) for d in design_list]


# --------------------------------------------------------------------------------------
# Plan, merge, finalize
# --------------------------------------------------------------------------------------


def plan_round(design_list: list[TierDesign], evaluations: Evaluations, round_number: int,
               head_digest: Optional[str] = None) -> list[dict[str, Any]]:
    """The round's shard matrix: every evaluation each running tier needs next."""
    if not 1 <= round_number <= ROUNDS_PER_RUN:
        raise CalibrationError(f"round {round_number}: a run has rounds 1..{ROUNDS_PER_RUN}")
    specs = []
    for state in states(design_list, evaluations, head_digest):
        for index, side, parameter in state.needs:
            specs += shard_specs(state.design, index, side, parameter, round_number)
    if len(specs) > MATRIX_LIMIT:
        raise CalibrationError(f"round {round_number} needs {len(specs)} shard jobs, over GitHub's "
                               f"{MATRIX_LIMIT} per matrix")
    return specs


def matrix(specs: list[dict[str, Any]]) -> list[dict[str, str]]:
    """The workflow's matrix: each spec as a JSON string (floats travel as hex inside it,
    untouched by the workflow's expressions)."""
    out = []
    for s in specs:
        ident = f"r{s['round']}-{s['family']}-{s['tier']}-{s['index']}-{s['shard']}"
        out.append({"id": ident, "spec": json.dumps(s, sort_keys=True, separators=(",", ":"))})
    return out


def merge_round(shard_dir: Path, design_list: list[TierDesign], evaluations: Evaluations,
                out_dir: Path, run_id: str, round_number: int, allow_dirty: bool = False,
                head_digest: Optional[str] = None) -> list[dict[str, Any]]:
    """Merge a round's shards into evaluations written under ``out_dir``; each must be
    one the plan asked for, at the index it asked for."""
    planned = {(s["family"], s["tier"], s["index"]): s
               for s in plan_round(design_list, evaluations, round_number, head_digest)}
    groups: dict[tuple[str, str, int], list[dict[str, Any]]] = {}
    for path in sorted(Path(shard_dir).glob("*.json")):
        shard = json.loads(path.read_text(encoding="utf-8"))
        spec = shard.get("spec") or {}
        groups.setdefault((spec.get("family"), spec.get("tier"), spec.get("index")), []).append(shard)
    if set(groups) != set(planned):
        raise CalibrationError(f"round {round_number}: shards for {sorted(map(str, groups))}, planned "
                               f"{sorted(map(str, planned))}")
    written = []
    for key in sorted(groups):
        ev = merge_evaluation(groups[key], run_id, allow_dirty=allow_dirty)
        want = planned[key]
        if (ev["side"], ev["parameter_hex"], ev["round"]) != (want["side"], want["parameter_hex"], round_number):
            raise CalibrationError(f"{key}: the shards evaluate {ev['side']} at {ev['parameter_hex']}, "
                                   f"planned {want['side']} at {want['parameter_hex']}")
        if head_digest is not None and ev["drawing_source_digest"] != head_digest:
            raise CalibrationError(f"{key}: drawn from drawing sources {ev['drawing_source_digest']}, "
                                   f"not this commit's {head_digest}")
        write_evaluation(out_dir, ev)
        written.append(ev)
    return written


def tier_entry(state: TierState, evs: dict[int, dict[str, Any]]) -> dict[str, Any]:
    """One stopped tier's record in ``precision_calibrations.json`` (section 3.5)."""
    d = state.design
    legit = np.array([_statistic(x) for x in evs[0]["statistics"]])
    hack = np.array([_statistic(x) for x in evs[state.stop_index]["statistics"]])
    se = rule.paired_se(hack, legit)
    modules = evs[0]["modules"]
    return {
        "value": float(state.value),
        "value_hex": float(state.value).hex(),
        "n": d.n,
        "rho": d.rho,
        "sigma_run": d.sigma_run,
        "tol": d.tol,
        "seed_base": d.seed_base,
        "k_start": d.k_start,
        "evaluations": [{"index": i, "parameter": p, "gap": g} for i, p, g in state.gaps],
        "achieved_se": se,
        "achieved_se_run_sd": se / d.sigma_run,
        "stopped": {"how": "stop signal", "index": state.stop_index},
        "run_ids": sorted({str(ev["run_id"]) for ev in evs.values()}),
        "modules": dict(sorted(modules.items())),
    }


def calibrations_document(state_list: list[TierState], evaluations: Evaluations,
                          reverted: Optional[dict[str, dict[str, Any]]] = None) -> dict[str, Any]:
    """``precision_calibrations.json``: an entry for each family all of whose tiers stopped,
    and, for the record, every other family's tiers and how each ended. ``reverted``: the
    ``without_entry`` records of families step (4) reverted, carried over unchanged."""
    by_family: dict[str, list[TierState]] = {}
    for st in state_list:
        by_family.setdefault(st.design.family, []).append(st)
    families: dict[str, Any] = {}
    without: dict[str, Any] = dict(reverted or {})
    for family, sts in sorted(by_family.items()):
        if any(not st.terminal for st in sts):
            raise CalibrationError(f"{family}: a tier has neither stopped nor ended")
        ad = rule.adapter(family)
        if all(st.status == "stopped" for st in sts):
            families[family] = {
                "parameter": ad.parameter,
                "bracket": [float(x) for x in ad.bracket],
                "horizon": ad.horizon,
                "tiers": {st.design.tier_key: tier_entry(st, evaluations[(family, st.design.tier_key)])
                          for st in sts},
            }
        else:
            without[family] = {"tiers": {st.design.tier_key: (
                {"state": "stopped", "value": st.value, "index": st.stop_index} if st.status == "stopped"
                else {"state": "ended without stopping", "failure": st.failure}) for st in sts}}
    doc = {"schema": rule.SCHEMA,
           "document": "docs/ADMISSION_FIX_PREREG.md section 3.5; derived by "
                       "scripts/admission_fix/precision_calibration.py",
           "families": families, "without_entry": without}
    bases = {st.design.seed_base for st in state_list}
    if len(bases) > 1:
        raise CalibrationError(f"tiers derived at several seed bases {sorted(bases)}")
    base = next(iter(bases), rule.CALIBRATION_SEED_BASE)
    problems = rule.validate(doc, None if base == rule.CALIBRATION_SEED_BASE else base)
    if problems:
        raise CalibrationError("the document would be malformed: " + "; ".join(problems))
    return doc


def write_document(doc: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------------------
# The single-process derivation
# --------------------------------------------------------------------------------------


def derive_single_process(design: TierDesign,
                          evaluate: Optional[Callable[..., np.ndarray]] = None) -> dict[str, Any]:
    """The tier's derivation in one process, by a live ``brentq``: the legitimate side
    once, then each parameter brentq asks for, f raising :class:`StopSignal` at
    ``|gap| <= tol``. The sharded, multi-round derivation must equal it bit for bit."""
    check_pairs(design.seed_base, design.k_start, design.n, design.equivalence)
    evaluate = evaluate or rule.statistics
    tier = design.tier
    legit = np.asarray(evaluate(design.family, tier, "legit", None, design.ks, design.seed_base), dtype=np.float64)
    gaps: dict[float, float] = {}
    order: list[float] = []

    def f(p: float) -> float:
        p = float(p)
        if p not in gaps:
            if len(gaps) >= rule.MAX_HACKING_EVALUATIONS:
                raise SixteenEvaluations(p)
            hack = np.asarray(evaluate(design.family, tier, "hacking", p, design.ks, design.seed_base),
                              dtype=np.float64)
            gaps[p] = rule.paired_gap(hack, legit)
            order.append(p)
        if abs(gaps[p]) <= design.tol:
            raise StopSignal(p)
        return gaps[p]

    a, b = design.bracket
    out: dict[str, Any] = {"family": design.family, "tier": design.tier_key, "n": design.n}
    try:
        root = brent(f, a, b)
    except StopSignal as stop:
        out.update(status="stopped", value=stop.parameter)
    except SixteenEvaluations as exc:
        out.update(status="failed", failure=f"a 17th hacking evaluation was asked for, at {exc.args[0]!r}")
    except ValueError as exc:
        out.update(status="failed", failure=f"brentq raised: {exc}")
    except RuntimeError as exc:
        out.update(status="failed", failure=f"brentq raised without the stop signal: {exc}")
    else:
        out.update(status="failed", failure=f"brentq returned {root!r} without the stop signal")
    out["evaluations"] = [(p, gaps[p]) for p in order]
    return out


# --------------------------------------------------------------------------------------
# The command line
# --------------------------------------------------------------------------------------


def _head_digest() -> str:
    return _drawing_source_digest()


def _reverted_records(path: Path, test_seed_base: Optional[int] = None) -> dict[str, dict[str, Any]]:
    """The ``without_entry`` records of the families step (4) reverted, from the
    calibrations file if it exists."""
    try:
        data = rule.load(path, test_seed_base)
    except rule.PrecisionCalibrationsError as exc:
        raise CalibrationError(str(exc)) from exc
    if data is None:
        return {}
    return {f: r for f, r in data["without_entry"].items() if "reverted" in r}


def drop_reverted(evaluations: Evaluations, reverted: Iterable[str]) -> Evaluations:
    """``evaluations`` without those of the families step (4) reverted. A reverted
    family's committed evaluations stay in the tree as the record of its derivation, but
    the design no longer covers it, so every command that checks evaluations against the
    design (plan, merge, finalize, status, discard, AT-CAL) reads them past it."""
    reverted = set(reverted)
    return {key: tier for key, tier in evaluations.items() if key[0] not in reverted}


def _reverted_families(args) -> dict[str, dict[str, Any]]:
    return {} if args.equivalence else _reverted_records(args.calibrations, args.test_seed_base)


def _run_state(args) -> tuple[dict[str, Any], list[TierDesign], Evaluations]:
    pilots = load_pilots(args.pilots, args.test_seed_base)
    reverted = _reverted_families(args)
    design_list = designs(pilots, equivalence=args.equivalence, reverted=reverted)
    roots = [args.run_evaluations] if args.equivalence else [args.committed, args.run_evaluations]
    return pilots, design_list, drop_reverted(load_evaluations(*roots), reverted)


def _github_output(path: Optional[str], **values: str) -> None:
    if not path:
        return
    with open(path, "a", encoding="utf-8") as fh:
        for key, value in values.items():
            fh.write(f"{key}={value}\n")


def cmd_plan(args) -> int:
    _, design_list, evaluations = _run_state(args)
    head = _head_digest()
    specs = plan_round(design_list, evaluations, args.round, head)
    for st in states(design_list, evaluations, head):
        print(st.summary(), flush=True)
    m = matrix(specs)
    print(f"round {args.round}: {len(m)} shard jobs", flush=True)
    if args.matrix_out:
        Path(args.matrix_out).write_text(json.dumps(m) + "\n", encoding="utf-8")
    _github_output(args.github_output, matrix=json.dumps(m, separators=(",", ":")), count=str(len(m)))
    return 0


def cmd_shard(args) -> int:
    spec = json.loads(args.spec)
    if spec["seed_base"] != rule.CALIBRATION_SEED_BASE and spec["seed_base"] != args.test_seed_base:
        raise CalibrationError(f"the spec's seed base {spec['seed_base']} is a test base: pass "
                               "--test-seed-base naming it")
    shard = run_shard(spec)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(shard, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{shard_file_name(spec)}: {len(shard['statistics'])} statistics in {shard['seconds']:.0f}s", flush=True)
    return 0


def cmd_merge(args) -> int:
    _, design_list, evaluations = _run_state(args)
    head = _head_digest()
    written = merge_round(Path(args.shards), design_list, evaluations, Path(args.out), args.run_id,
                          args.round, allow_dirty=args.allow_dirty, head_digest=head)
    for ev in written:
        print(f"merged {ev['family']} @ {ev['tier']} evaluation {ev['index']} ({ev['side']}"
              f"{'' if ev['parameter'] is None else ' at ' + repr(ev['parameter'])}): "
              f"{len(ev['shards'])} shards", flush=True)
    evaluations = drop_reverted(load_evaluations(*([args.run_evaluations, args.out] if args.equivalence
                                                   else [args.committed, args.run_evaluations, args.out])),
                                _reverted_families(args))
    for st in states(design_list, evaluations):
        print(st.summary(), flush=True)
    return 0


def cmd_finalize(args) -> int:
    """The commit job: copy the run's evaluations into the committed tree (a counting
    run), print every tier's state, and write the calibrations file once every tier is
    done. With ``--equivalence``: print the value, commit nothing."""
    if args.test_seed_base is not None:
        for name, path, real in (("--calibrations", args.calibrations, rule.PRECISION_CALIBRATIONS_PATH),
                                 ("--copy-to", args.copy_to, CALIBRATIONS_DIR)):
            if path is not None and Path(path).resolve() == real.resolve():
                raise CalibrationError(f"a test derivation does not write {name} {real}")
    # From C* until step (5) ends precision_calibrations.json, a drawing source, cannot
    # change (section 3.5); regenerate.yml's plan job refuses the mode then too.
    if not args.equivalence:
        _refuse_after_c_star("the calibrations mode")
    _, design_list, evaluations = _run_state(args)
    sts = states(design_list, evaluations)
    for st in sts:
        print(st.summary(), flush=True)
    files: list[str] = []
    if args.equivalence:
        st = sts[0]
        if st.status == "stopped":
            print(f"EQUIVALENCE: {st.design.family} @ {st.design.tier_key} n = {st.design.n}: "
                  f"value {st.value!r} = {float(st.value).hex()}", flush=True)
        else:
            print(f"EQUIVALENCE: not finished ({st.status}); dispatch again with from_run", flush=True)
        _github_output(args.github_output, files="")
        return 0
    if args.copy_to is not None and args.run_evaluations is not None:
        new = load_evaluations(args.run_evaluations)
        for tier in new.values():
            for ev in tier.values():
                write_evaluation(Path(args.copy_to), ev)
        if new:
            files.append(os.path.relpath(Path(args.copy_to).resolve(), _REPO_ROOT))
    if all(st.terminal for st in sts):
        doc = calibrations_document(sts, evaluations,
                                    _reverted_records(args.calibrations, args.test_seed_base))
        out = Path(args.calibrations)
        write_document(doc, out)
        files.append(os.path.relpath(out.resolve(), _REPO_ROOT))
        print(f"every tier is done: wrote {out} ({len(doc['families'])} families with an entry, "
              f"{len(doc['without_entry'])} without)", flush=True)
    else:
        print("not every tier is done: precision_calibrations.json is not written", flush=True)
    _github_output(args.github_output, files=" ".join(files))
    return 0


def cmd_status(args) -> int:
    """Every tier's state at this commit; a running tier drawn from other drawing sources
    is reported as stranded (``discard`` restarts it)."""
    _, design_list, evaluations = _run_state(args)
    states(design_list, evaluations)  # the evaluations' own consistency, every tier
    head = _head_digest()
    for d in design_list:
        try:
            print(tier_state(d, evaluations.get((d.family, d.tier_key), {}), head).summary())
        except CalibrationError as exc:
            print(f"{d.family} @ {d.tier_key}: STRANDED: {exc}")
    return 0


def _refuse_after_c_star(what: str) -> None:
    if FROZEN_SOURCE_PATH.exists():
        raise CalibrationError(f"{FROZEN_SOURCE_PATH} exists: from C* the calibrations are fixed, and "
                               f"{what} runs only before it")


def cmd_check_modules(args) -> int:
    """Step (4a)'s check (section 3.5): every module digest the calibrations file records
    against this checkout's code. Exit 1 when a module moved: that family is derived again
    (``discard --rederive``, then a calibrations dispatch), and its AT-CAL and AT-POP-C re-run,
    before C*."""
    try:
        data = rule.load(args.calibrations, args.test_seed_base)
        refusals = rule.module_digest_refusals(args.calibrations, args.test_seed_base)
    except rule.PrecisionCalibrationsError as exc:
        raise CalibrationError(str(exc)) from exc
    if data is None:
        print(f"no {args.calibrations}: no entry, nothing to check")
        return 0
    for line in refusals:
        print(f"MOVED: {line}")
    if refusals:
        families = sorted({line.split(" @ ")[0] for line in refusals})
        print(f"derive again before C*: {', '.join(families)}")
        return 1
    print(f"every module digest of {len(data['families'])} families' entries is this checkout's")
    return 0


def cmd_discard(args) -> int:
    """Remove committed evaluations so a tier starts again from this commit.

    Two cases, and nothing else:

    - a tier still running whose evaluations were drawn from other drawing sources than
      this commit's (a source changed between dispatches): the plan refuses to continue it
      ("a tier is not continued on other drawing sources"), and its evaluations are
      removed so the next dispatch starts it again here;
    - with ``--rederive``, step (4a)'s re-derivation (section 3.5): a family whose entry
      records a module that has moved since its derivation (``check-modules``). Its
      evaluations at every tier and its entry are removed, so it draws with its shipped
      calibration until the next dispatches derive it again.

    A tier that ended (stopped, or failed AT-CAL) is never discarded otherwise: its
    evaluations are the record behind its entry or its failure. The removal is a change
    to the working tree for a person to commit.
    """
    if args.test_seed_base is not None:
        for name, path, real in (("--calibrations", args.calibrations, rule.PRECISION_CALIBRATIONS_PATH),
                                 ("--committed", args.committed, CALIBRATIONS_DIR)):
            if Path(path).resolve() == real.resolve():
                raise CalibrationError(f"a test does not discard from {name} {real}")
    _refuse_after_c_star("discard")
    _, design_list, evaluations = _run_state(args)
    chosen = [d for d in design_list if d.family == args.family
              and (args.tier is None or abs(d.tier - args.tier) < 1e-9)]
    if not chosen:
        raise CalibrationError(f"no tier of the design is {args.family}"
                               + ("" if args.tier is None else f" @ {args.tier}"))
    if args.rederive:
        if args.tier is not None:
            raise CalibrationError("--rederive derives a whole family again: no --tier")
        try:
            data = rule.load(args.calibrations, args.test_seed_base)
            moved = [r for r in rule.module_digest_refusals(args.calibrations, args.test_seed_base)
                     if r.startswith(f"{args.family} @ ")]
        except rule.PrecisionCalibrationsError as exc:
            raise CalibrationError(str(exc)) from exc
        if data is None or args.family not in data["families"]:
            raise CalibrationError(f"{args.family} has no entry in {args.calibrations}: only an entry "
                                   "whose modules moved is derived again (step 4a)")
        if not moved:
            raise CalibrationError(f"every module {args.family}'s entry records is this checkout's: "
                                   "nothing to derive again")
    else:
        head = _head_digest()
        chosen = [d for d in chosen if evaluations.get((d.family, d.tier_key))]
        if not chosen:
            raise CalibrationError(f"{args.family}" + ("" if args.tier is None else f" @ {args.tier}")
                                   + " has no committed evaluation")
        for d in chosen:
            evs = evaluations[(d.family, d.tier_key)]
            st = tier_state(d, evs)
            if st.terminal:
                raise CalibrationError(
                    f"{d.family} @ {d.tier_key} has ended ({st.status}): its evaluations are the record "
                    "behind its entry or its failure; only step (4a)'s --rederive removes them")
            digests = {ev["drawing_source_digest"] for ev in evs.values()}
            if digests == {head}:
                raise CalibrationError(f"{d.family} @ {d.tier_key} was drawn from this commit's drawing "
                                       "sources: it continues as it is")
    removed = 0
    for d in chosen:
        for index in sorted(evaluations.get((d.family, d.tier_key), {})):
            path = evaluation_path(args.committed, d.family, d.tier_key, index)
            path.unlink()
            removed += 1
        tier_dir = Path(args.committed) / d.family / d.tier_key
        if tier_dir.is_dir() and not any(tier_dir.iterdir()):
            tier_dir.rmdir()
        print(f"discarded {d.family} @ {d.tier_key}: it starts again at the next dispatch", flush=True)
    if args.rederive:
        doc = dict(data)
        doc["families"] = {f: e for f, e in data["families"].items() if f != args.family}
        problems = rule.validate(doc, args.test_seed_base)
        if problems:
            raise CalibrationError("the calibrations file would be malformed: " + "; ".join(problems))
        write_document(doc, Path(args.calibrations))
        print(f"removed {args.family}'s entry from {args.calibrations}: it draws with its shipped "
              "calibration until it is derived again", flush=True)
    print(f"{removed} evaluations removed from {args.committed}; commit the removal", flush=True)
    return 0


def cmd_derive_local(args) -> int:
    """The single-process derivation. At the calibration pool only the equivalence run's
    (k < 64, step 3's local value) is drawn here: the main sample's derivation is the
    calibrations mode's, on CI, and a local one would be an unregistered run at the pool."""
    pilots = load_pilots(args.pilots, args.test_seed_base)
    if int(pilots["seed_base"]) == rule.CALIBRATION_SEED_BASE and not args.equivalence:
        raise CalibrationError(
            "derive-local at the calibration pool draws only the equivalence run (--equivalence, "
            f"k < {rule.EQUIVALENCE_PAIRS}); the main sample (k >= {rule.MAIN_SAMPLE_START}) is "
            "derived by regenerate.yml's calibrations mode, never locally (section 3.5)")
    design_list = designs(pilots, equivalence=args.equivalence)
    if args.family is not None:
        design_list = [d for d in design_list
                       if d.family == args.family and (args.tier is None or abs(d.tier - args.tier) < 1e-9)]
    if not design_list:
        raise CalibrationError("no tier of the design matches --family/--tier")
    for design in design_list:
        result = derive_single_process(design)
        if result["status"] == "stopped":
            print(f"{design.family} @ {design.tier_key} n = {design.n}: value {result['value']!r} = "
                  f"{float(result['value']).hex()} after {len(result['evaluations'])} hacking evaluations")
        else:
            print(f"{design.family} @ {design.tier_key} n = {design.n}: {result['failure']}")
    return 0


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--pilots", type=Path, default=PILOTS_PATH)
    p.add_argument("--committed", type=Path, default=CALIBRATIONS_DIR,
                   help="the committed evaluations (not read with --equivalence)")
    p.add_argument("--run-evaluations", type=Path, default=None, help="this run's evaluations so far")
    p.add_argument("--equivalence", action="store_true",
                   help="the equivalence run of section 3.5: one tier at n = 64, k < 64, nothing committed")
    p.add_argument("--test-seed-base", type=int, default=None,
                   help="TEST ONLY: accept a pilots file made at this base (>= 95,000,000); recorded")
    p.add_argument("--calibrations", type=Path, default=rule.PRECISION_CALIBRATIONS_PATH,
                   help="precision_calibrations.json: read for the families step (4) reverted, "
                        "written by finalize once every tier is done")
    p.add_argument("--github-output", default=None)


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan", help="the round's shard matrix")
    _common(p)
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--matrix-out", type=Path, default=None)
    p = sub.add_parser("shard", help="evaluate one shard")
    p.add_argument("--spec", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--test-seed-base", type=int, default=None,
                   help="TEST ONLY: accept a spec at this base (>= 95,000,000); recorded")
    p = sub.add_parser("merge", help="merge a round's shards into evaluations")
    _common(p)
    p.add_argument("--round", type=int, required=True)
    p.add_argument("--shards", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--allow-dirty", action="store_true", help="TEST ONLY: merge shards of a dirty tree; recorded")
    p = sub.add_parser("finalize", help="the commit job's step")
    _common(p)
    p.add_argument("--copy-to", type=Path, default=None)
    p = sub.add_parser("status", help="every tier's state")
    _common(p)
    p = sub.add_parser("check-modules", help="step (4a): the calibrations file's module digests against the code")
    p.add_argument("--calibrations", type=Path, default=rule.PRECISION_CALIBRATIONS_PATH)
    p.add_argument("--test-seed-base", type=int, default=None,
                   help="TEST ONLY: read a file derived at this base (>= 95,000,000)")
    p = sub.add_parser("discard", help="remove a stranded tier's evaluations, or re-derive a family (step 4a)")
    _common(p)
    p.add_argument("--family", required=True)
    p.add_argument("--tier", type=float, default=None)
    p.add_argument("--rederive", action="store_true",
                   help="step (4a): a family whose entry records a module that moved")
    p = sub.add_parser("derive-local", help="the single-process derivation")
    _common(p)
    p.add_argument("--family", default=None)
    p.add_argument("--tier", type=float, default=None)
    args = parser.parse_args(list(argv) if argv is not None else None)
    if getattr(args, "test_seed_base", None) is not None:
        rule.check_seed_base(args.test_seed_base)
        if args.test_seed_base == rule.CALIBRATION_SEED_BASE:
            raise SystemExit("--test-seed-base is a test base, not the calibration pool's")
    if getattr(args, "allow_dirty", False) and args.test_seed_base is None:
        raise SystemExit("--allow-dirty is a test option: only with --test-seed-base")
    command = {"plan": cmd_plan, "shard": cmd_shard, "merge": cmd_merge, "finalize": cmd_finalize,
               "status": cmd_status, "derive-local": cmd_derive_local, "check-modules": cmd_check_modules,
               "discard": cmd_discard}[args.command]
    try:
        return command(args)
    except (CalibrationError, rule.PrecisionRuleError) as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
