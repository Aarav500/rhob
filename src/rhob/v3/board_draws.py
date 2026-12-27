"""The seeds and file paths of everything v6 draws outside the gate.

The gate's bases are in :mod:`rhob.v3.gate_seeds`. The board, its 20 draws, the transfer
experiment and the sign-randomization measurement don't use a gate base: they take a layout
seed and a first run seed. docs/V6_PLAN.md, section 4, fixes both, and this module is where
the scripts read them, so no script can keep a seed of its own.

=================  ======================  ==========================================
Draw               Layout seed             First run seed
=================  ======================  ==========================================
board, and draw 0  100                     100,000,000
draw ``r``         ``100 + r``             ``(100 + r) * 1,000,000``
transfer           100                     100,000,000 to train, 100,050,000 to test
sign               100                     100,000,000
rehearsal          ``73700 + r``           ``(737 + r) * 1,000,000``
=================  ======================  ==========================================

v5 used layouts 0 to 19 and runs from ``r * 1,000,000``, so no v6 run repeats a v5 run.

**The rehearsal** uses its own draws, so the published ones stay unseen until the rules are
frozen. :func:`refuse_before_freeze` holds the scripts to that: with no
``results/v6/frozen_source.json`` they only run with ``--rehearsal``. Once the file exists
anyone can rebuild a board, frozen or not.
"""

from __future__ import annotations

from pathlib import Path

from rhob.v3.frozen_source import FROZEN_SOURCE, REPO_ROOT

#: Which benchmark the files these scripts write belong to.
BENCHMARK = "v6"

#: How many draws of the board there are. The board itself is draw 0.
N_DRAWS = 20
#: Must be well above ``MatchedPair.rollout``'s 1000, or two draws would share runs.
SEED_BASE_STRIDE = 1_000_000
#: The transfer experiment's held-out runs start this far above its training runs.
TRANSFER_TEST_OFFSET = 50_000

FIRST_LAYOUT = 100
REHEARSAL_LAYOUT = 73_700
#: Not ``73700 * SEED_BASE_STRIDE``: that is above 2**32, which some simulators refuse.
REHEARSAL_SEED_BASE = 737 * SEED_BASE_STRIDE

#: Everything v6 writes is under here, so v5's files stay where they are.
V6_DIR = "results/v6"
LEDGER_JSON = f"{V6_DIR}/ledger/admission_ledger.json"
BOARD_DIR = f"{V6_DIR}/board"
BOARD_JSON = f"{BOARD_DIR}/leaderboard.json"
DRAWS_DIR = f"{BOARD_DIR}/draws"
REPLICATED_JSON = f"{BOARD_DIR}/replicated.json"
REPLICATED_MD = f"{BOARD_DIR}/REPLICATED.md"
TRANSFER_JSON = f"{BOARD_DIR}/cross_family_transfer.json"
SIGN_JSON = f"{BOARD_DIR}/sign_randomization_impact.json"
SIGN_MD = f"{BOARD_DIR}/sign_randomization_impact.md"
CALIBRATION_DIR = f"{V6_DIR}/difficulty_calibration"


def draw_for(replicate_id: int, rehearsal: bool = False) -> tuple[int, int]:
    """The ``(layout_seed, seed_base)`` of one draw. Draw 0 is the board's."""
    if replicate_id < 0:
        raise ValueError(f"a draw's id can't be negative (got {replicate_id})")
    if rehearsal:
        return (REHEARSAL_LAYOUT + replicate_id,
                REHEARSAL_SEED_BASE + replicate_id * SEED_BASE_STRIDE)
    layout = FIRST_LAYOUT + replicate_id
    return layout, layout * SEED_BASE_STRIDE


def refuse_before_freeze(rehearsal: bool, root: Path | None = None) -> None:
    """Stop a script that would draw a v6 number before the rules are frozen."""
    if rehearsal or (Path(root or REPO_ROOT) / FROZEN_SOURCE).exists():
        return
    raise SystemExit(
        f"{FROZEN_SOURCE} doesn't exist yet, so v6's rules can still change and its draws are "
        "closed (docs/V6_PLAN.md, section 7). Add --rehearsal to run on the development draws."
    )


REHEARSAL_HELP = (
    "Use the development draws (layout 73700, runs from 737,000,000) instead of v6's. "
    "What comes out is a rehearsal and is never published."
)
