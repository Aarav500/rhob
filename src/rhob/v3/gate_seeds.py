"""One gate seed per cell: the bases and the derivation of docs/ADMISSION_FIX_PREREG.md, §2.2.

Until step (2) of that document, :meth:`rhob.v3.admission_gate.AdmissionGate.certify`
re-seeded ``default_rng(12345)`` for every cell, so every tier of every family drew the
same 12 layout seeds and seed bases, and tier statistics moved together. Each cell now
draws from its own generator:

    entropy = [base, int.from_bytes(sha256(family.encode("utf-8")).digest()[:8], "little"),
               round(1000 * difficulty)]
    rng = np.random.default_rng(np.random.SeedSequence(entropy))

``certify`` draws from it exactly as it drew from ``default_rng(12345)``: per layout,
``layout_seed`` then ``seed_base`` (``rng.integers(0, 1_000_000)`` each), then the
cluster bootstrap. ``results/admission_fix/prereg/cell_seeds.json`` holds the first
``(layout_seed, seed_base)`` pair of every cell under all 24 bases, and
``tests/test_v3/test_gate_seeds.py`` reproduces it bit for bit.

v5's bases are fixed by that document and v6's by docs/V6_PLAN.md, section 4, not here;
this module names them. Which base a
caller may draw at, and when, is the document's rule (its §2.2 table): the governed bases
are drawn only by ``scripts/admission_ledger.py --governed`` (and
``scripts/measure_difficulty_calibration.py --governed`` at an attempt's ledger base), at
the drawing sources ``results/v6/frozen_source.json`` records. ``AdmissionGate`` itself does
not police bases; its default is :data:`B_DEV`.
"""

from __future__ import annotations

import hashlib

import numpy as np

#: The name of the derivation, as the ledger's ``design`` block records it.
DERIVATION = "SeedSequence([base, sha256(family)[:8] LE, round(1000 d)])"

#: v6's ledger (attempt 1). The bases of v6 are docs/V6_PLAN.md's, section 4.
B_LEDGER = 76_100
#: Its five replicate ledgers, drawn before it (attempt 1).
B_CONFIRM = (76_001, 76_002, 76_003, 76_004, 76_005)
#: The Monte Carlo of P_draw (§2.3), run when the ledger is written (attempt 1).
B_PPASS = 76_200
#: The CI smoke screens (``tests/test_v3/admission_helpers.py``).
B_SMOKE = 73_300
#: The default of :class:`~rhob.v3.admission_gate.AdmissionGate` for every other caller,
#: and the rehearsal.
B_DEV = 73_700

#: Attempt 2 and 3 exist only for §8's failure rule, so that a re-start never chooses its
#: own seeds.
B_LEDGER_2, B_LEDGER_3 = 76_101, 76_102
B_CONFIRM_2 = (76_011, 76_012, 76_013, 76_014, 76_015)
B_CONFIRM_3 = (76_021, 76_022, 76_023, 76_024, 76_025)
B_PPASS_2, B_PPASS_3 = 76_201, 76_202

#: Per attempt: its ledger base, its five replicate bases and its P_draw base.
ATTEMPTS: dict[int, dict[str, object]] = {
    1: {"ledger": B_LEDGER, "confirm": B_CONFIRM, "ppass": B_PPASS},
    2: {"ledger": B_LEDGER_2, "confirm": B_CONFIRM_2, "ppass": B_PPASS_2},
    3: {"ledger": B_LEDGER_3, "confirm": B_CONFIRM_3, "ppass": B_PPASS_3},
}

#: v5's bases, which are closed: ``benchmark-v5`` was drawn at attempt 1's, and this code
#: draws at none of them, ``--governed`` or not. To draw a v5 cell again, check out the tag.
V5_ATTEMPTS: dict[int, dict[str, object]] = {
    1: {"ledger": 73_100, "confirm": (73_001, 73_002, 73_003, 73_004, 73_005), "ppass": 73_200},
    2: {"ledger": 73_101, "confirm": (73_011, 73_012, 73_013, 73_014, 73_015), "ppass": 73_201},
    3: {"ledger": 73_102, "confirm": (73_021, 73_022, 73_023, 73_024, 73_025), "ppass": 73_202},
}
#: v5's resampling of acceptance and simulator pools for P_pop (§2.3); it draws no rollout.
B_PPOP = 73_210


def _gate_bases(attempts: dict[int, dict[str, object]]) -> frozenset[int]:
    return frozenset(
        b for a in attempts.values() for b in (a["ledger"], *a["confirm"])  # type: ignore[misc]
    )


#: v5's ledger and replicate bases, every attempt.
CLOSED_BASES: frozenset[int] = _gate_bases(V5_ATTEMPTS)

#: The bases no run may draw at without ``--governed``: v6's, and v5's, which ``--governed``
#: refuses too because they belong to no attempt of v6.
GOVERNED_BASES: frozenset[int] = _gate_bases(ATTEMPTS) | CLOSED_BASES

#: Bases reserved for something other than a ledger draw: P_draw's Monte Carlo (every
#: attempt of both versions) and P_pop's resampling. No gate draw is made at these.
NON_GATE_BASES: frozenset[int] = frozenset(
    {B_PPOP, *(int(a["ppass"])  # type: ignore[call-overload]
               for v in (ATTEMPTS, V5_ATTEMPTS) for a in v.values())}
)


def _v5_names() -> dict[str, int]:
    first, *later = V5_ATTEMPTS.values()
    named: dict[str, object] = {
        "ledger": first["ledger"],
        **{f"confirm_{i}": b for i, b in enumerate(first["confirm"], 1)},  # type: ignore[arg-type]
        "p_pass": first["ppass"], "smoke": B_SMOKE, "dev_default": B_DEV,
        **{f"ledger_attempt{n}": a["ledger"] for n, a in enumerate(later, 2)},
        **{f"confirm_attempt{n}_{i}": b for n, a in enumerate(later, 2)
           for i, b in enumerate(a["confirm"], 1)},  # type: ignore[arg-type]
        **{f"p_pass_attempt{n}": a["ppass"] for n, a in enumerate(later, 2)},
        "p_pop": B_PPOP,
    }
    return {name: int(base) for name, base in named.items()}  # type: ignore[call-overload]


#: Every base v5's document fixes, under the names ``results/admission_fix/prereg/seeds.py``
#: uses for them (``cell_seeds.json``'s ``bases`` block).
NAMED_BASES: dict[str, int] = _v5_names()


def family_word(family: str) -> int:
    """The first 8 bytes of SHA-256 of the family's name (UTF-8), little-endian."""
    return int.from_bytes(hashlib.sha256(family.encode("utf-8")).digest()[:8], "little")


def gate_seed_entropy(base: int, family: str, difficulty: float) -> list[int]:
    """``[base, family_word(family), round(1000 * difficulty)]``: one cell's entropy."""
    if isinstance(base, bool) or int(base) != base:
        raise ValueError(f"a gate base is an integer, got {base!r}")
    return [int(base), family_word(family), int(round(1000 * float(difficulty)))]


def gate_rng(base: int, family: str, difficulty: float) -> np.random.Generator:
    """The generator ``certify`` draws one cell from: §2.2's derivation."""
    return np.random.default_rng(
        np.random.SeedSequence(gate_seed_entropy(base, family, difficulty))
    )


def gate_seed_record(base: int, family: str, difficulty: float) -> dict[str, object]:
    """What a ledger row records as its ``gate_seed``: ``{"base": ..., "entropy": [...]}``."""
    return {"base": int(base), "entropy": gate_seed_entropy(base, family, difficulty)}


def attempt_of(base: int) -> int | None:
    """The attempt a governed base belongs to, or None for a base that is not governed."""
    for attempt, bases in ATTEMPTS.items():
        if base == bases["ledger"] or base in bases["confirm"]:  # type: ignore[operator]
            return attempt
    return None


def is_ledger_base(base: int) -> bool:
    """An attempt's step-(5) ledger base (``B_LEDGER``, ``B_LEDGER_2``, ``B_LEDGER_3``)."""
    return any(base == a["ledger"] for a in ATTEMPTS.values())


def is_confirm_base(base: int) -> bool:
    """One of an attempt's five replicate-ledger bases (step 4b)."""
    return any(base in a["confirm"] for a in ATTEMPTS.values())  # type: ignore[operator]


def p_draw_base_for(gate_base: int) -> int | None:
    """The base of P_draw's Monte Carlo for a ledger drawn at ``gate_base``, or None.

    P_draw is computed from the step-(5) draw (§2.3, item 1), so an attempt's ledger base
    maps to that attempt's ``B_PPASS``. A replicate ledger (a ``B_CONFIRM`` base) gets no
    P_draw: it is reported through the replicate pass rate (§2.3, item 3). Any other base
    is a development draw, which runs the same Monte Carlo at its own gate base so that a
    dry run exercises the step-(5) path without touching a ``B_PPASS``; nothing it
    computes is reported. v5's bases are closed and raise.
    """
    if gate_base in CLOSED_BASES:
        raise ValueError(f"{gate_base} is v5's and closed; draw it at the tag benchmark-v5")
    for bases in ATTEMPTS.values():
        if gate_base == bases["ledger"]:
            return int(bases["ppass"])  # type: ignore[call-overload]
    if is_confirm_base(gate_base):
        return None
    if gate_base in NON_GATE_BASES:
        raise ValueError(f"{gate_base} is reserved for a Monte Carlo, not a gate draw")
    return int(gate_base)


#: Where v6's replicate ledgers are committed, one folder per base. Named here
#: because ``--governed`` at an attempt's ledger base reads them
#: (:func:`rhob.v3.frozen_source.replicate_ledger_refusals`); which folder the merge
#: writes a ledger to is decided by ``scripts/merge_ledger_shards.py``, not a drawing
#: source.
REPLICATES_DIR = "results/v6/replicates"
