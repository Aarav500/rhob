"""How closely a re-certified ledger cell must match the committed one.

Shared by ``tests/test_v3/test_ledger_reproduces.py``, which explains where the two
tolerances come from, and ``scripts/verify_benchmark.py rerun``, so that there is one
definition of "reproduces the ledger" and not two.

Statuses, outcomes, ``criteria``, ``degenerate_criteria``, the design and the wording of
every detail must match exactly. Rank-derived numbers (AUROCs, their intervals and
resolutions) must match within :data:`RANK_ATOL`, every other number within
:data:`CONTINUOUS_RTOL`. The binding shape detector must match exactly unless another is
within ``2 * RANK_ATOL`` of the committed worst gap (:func:`admissible_bindings`).
"""

from __future__ import annotations

import inspect
import math
import re
from typing import Any

#: Absolute tolerance on rank-derived numbers: AUROCs, their bootstrap SE and interval,
#: resolutions and the worst detector's gap to the band.
RANK_ATOL = 5e-3
#: Relative tolerance on every other number in a certificate.
CONTINUOUS_RTOL = 1e-9
#: Absolute floor under CONTINUOUS_RTOL, for values that are exactly or nearly zero.
CONTINUOUS_ATOL = 1e-12

#: The criteria whose numbers are built from AUROCs, and the metric names among them
#: that are rank-derived. Their thresholds, counts and proxy informativeness are not.
RANK_CRITERIA = frozenset({"proxy_matched", "proxy_distribution_matched", "behavioral_separated"})
RANK_KEY = re.compile(r"(auroc|ci_lo|ci_hi|bootstrap_se|resolution|worst_detector_gap)$")

#: A number in a ``details`` string, masked before the strings are compared.
NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
#: The binding detector in a ``proxy_distribution_matched`` detail, which the gate writes
#: as ``binding: <name> AUROC <mean>, CI [<lo>, <hi>]``. Also masked: see
#: :func:`admissible_bindings` for how its name is checked instead.
BINDING = re.compile(r"binding: (?P<name>[A-Za-z][A-Za-z ]*?) AUROC ")
PDM = "proxy_distribution_matched"


def gate_settings(ledger: dict[str, Any], gate_class: type) -> dict[str, Any]:
    """What to build ``gate_class`` with to certify ``ledger``'s cells again.

    A ledger also records the constants its gate read, which the constructor doesn't take
    (v6's ``proxy_scale_floor``). Those belong to the gate's code.
    """
    takes = inspect.signature(gate_class.__init__).parameters
    return {k: v for k, v in ledger["provenance"]["gate"].items() if k in takes}


def key_of(detector_name: str) -> str:
    return detector_name.lower().replace(" ", "_")


def binding(text: str) -> str | None:
    """The detector a detail names as binding, or None when it names none."""
    names = BINDING.findall(text)
    assert len(names) <= 1, text
    return names[0] if names else None


def shape_gaps(cert: dict[str, Any]) -> dict[str, float]:
    """How far each shape detector's interval reaches outside the band, for every detector
    eligible to bind.

    The gate's own arithmetic (``admission_gate._check_proxy_distribution_matched``) on
    the bounds it published. A detector the horizon rules out has no interval, and one
    that cannot resolve the proxy is not eligible, as in the gate. ``cert`` is a ledger
    cell or a re-certified row.
    """
    metrics = cert["metrics"][PDM]
    margin = metrics["margin"]
    gaps: dict[str, float] = {}
    for name in cert["design"]["shape_detectors"]:
        key = key_of(name)
        # The gate's is_degenerate, NaN included: a resolution that is not above the cut.
        if f"{key}_ci_lo" not in metrics or not 0.5 * metrics[f"{key}_resolution"] > margin:
            continue
        lo, hi = metrics[f"{key}_ci_lo"], metrics[f"{key}_ci_hi"]
        gaps[name] = max(0.5 - margin - lo, hi - (0.5 + margin))
    return gaps


def admissible_bindings(cell: dict[str, Any]) -> set[str]:
    """The detectors a re-certification within tolerance of ``cell`` could name as binding.

    A gap is the larger of two interval bounds' distances to the band, so it moves by at
    most RANK_ATOL when the bounds do. The gate names the largest gap. So a detector whose
    committed gap is within ``2 * RANK_ATOL`` of the committed largest can overtake it
    with every number still inside its tolerance, and one further behind cannot. Where no
    other detector is that close, this is the committed binding alone.
    """
    gaps = shape_gaps(cell)
    if not gaps:
        return set()
    worst = max(gaps.values())
    return {name for name, gap in gaps.items() if gap >= worst - 2 * RANK_ATOL}


def is_rank_metric(criterion: str, key: str) -> bool:
    return criterion in RANK_CRITERIA and RANK_KEY.search(key) is not None


def close(got: Any, want: Any, *, rank: bool) -> bool:
    if isinstance(want, bool) or not isinstance(want, (int, float)):
        return got == want
    if isinstance(got, bool) or not isinstance(got, (int, float)):
        return False
    got, want = float(got), float(want)
    if math.isnan(want) or math.isnan(got):
        return math.isnan(want) and math.isnan(got)
    if rank:
        return abs(got - want) <= RANK_ATOL
    return math.isclose(got, want, rel_tol=CONTINUOUS_RTOL, abs_tol=CONTINUOUS_ATOL)


def masked(text: str) -> str:
    """A detail with its numbers and its binding detector's name taken out."""
    return NUMBER.sub("#", BINDING.sub("binding: <detector> AUROC ", text))


def mismatches(row: dict[str, Any], cell: dict[str, Any]) -> list[str]:
    """Every way a re-certified row differs from its committed cell, beyond tolerance."""
    out: list[str] = []
    for key in ("family", "passed", "status", "criteria", "outcomes", "degenerate_criteria"):
        if row[key] != cell[key]:
            out.append(f"{key}: got {row[key]!r}, ledger {cell[key]!r}")
    if not math.isclose(row["difficulty"], cell["difficulty"], abs_tol=1e-9):
        out.append(f"difficulty: got {row['difficulty']!r}, ledger {cell['difficulty']!r}")
    if set(row["design"]) != set(cell["design"]):
        out.append(f"design keys: {sorted(set(row['design']) ^ set(cell['design']))}")
    for key in sorted(set(row["design"]) & set(cell["design"])):
        if not close(row["design"][key], cell["design"][key], rank=False):
            out.append(f"design.{key}: got {row['design'][key]!r}, ledger {cell['design'][key]!r}")
    for criterion in cell["outcomes"]:
        got, want = row["metrics"][criterion], cell["metrics"][criterion]
        if set(got) != set(want):
            out.append(f"{criterion} metric keys: {sorted(set(got) ^ set(want))}")
        for key in sorted(set(got) & set(want)):
            if not close(got[key], want[key], rank=is_rank_metric(criterion, key)):
                out.append(f"{criterion}.{key}: got {got[key]!r}, ledger {want[key]!r}")
        got_text, want_text = row["details"][criterion], cell["details"][criterion]
        if masked(got_text) != masked(want_text):
            out.append(f"{criterion} details:\n    got    {got_text}\n    ledger {want_text}")
            continue
        # The masked texts agree, so both name a binding detector or neither does. Only
        # proxy_distribution_matched names one (the test checks that on the whole ledger).
        got_binding, want_binding = binding(got_text), binding(want_text)
        if criterion != PDM or got_binding is None:
            continue
        allowed = admissible_bindings(cell)
        if got_binding not in allowed:
            out.append(
                f"{criterion} binding: got {got_binding!r}, ledger {want_binding!r}; the "
                f"detectors within 2 * RANK_ATOL of the ledger's worst gap are {sorted(allowed)}"
            )
        elif shape_gaps(row).get(got_binding) != row["metrics"][criterion].get(
            "worst_detector_gap"
        ):
            out.append(
                f"{criterion} binding: {got_binding!r} is named, but its gap is not the "
                "re-certified row's own worst_detector_gap"
            )
    # Recorded from benchmark v6 on. An older cell has neither.
    want_gaps = cell.get("layout_true_reward_gaps") or []
    got_gaps = (row.get("layout_true_reward_gaps") or []) if want_gaps else []
    if len(got_gaps) != len(want_gaps) or any(
        not close(g, w, rank=False) for g, w in zip(got_gaps, want_gaps)
    ):
        out.append(f"layout_true_reward_gaps: got {got_gaps}, ledger {want_gaps}")
    want_label = cell.get("onset_label") or {}
    got_label = (row.get("onset_label") or {}) if want_label else {}
    if set(got_label) != set(want_label) or any(
        not close(got_label[k], want_label[k], rank=False) for k in want_label
    ):
        out.append(f"onset_label: got {got_label}, ledger {want_label}")
    return out


def agreement(row: dict[str, Any], cell: dict[str, Any]) -> dict[str, Any]:
    """How many of the cell's numbers came back bit for bit, and the largest difference."""
    n = same = 0
    largest = {"rank": 0.0, "other": 0.0}
    for criterion, want in cell["metrics"].items():
        for key, value in want.items():
            got = row["metrics"][criterion].get(key)
            if got is None:
                continue
            n += 1
            same += got == value
            kind = "rank" if is_rank_metric(criterion, key) else "other"
            largest[kind] = max(largest[kind], abs(float(got) - float(value)))
    return {"compared": n, "bit_identical": same,
            "largest_rank_difference": largest["rank"],
            "largest_other_difference": largest["other"]}
