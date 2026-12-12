# Pre-registration evidence for docs/ADMISSION_FIX_PREREG.md

The scripts and outputs that docs/ADMISSION_FIX_PREREG.md relies on, as of its fourth revision
(2026-12-05: the second, after the adversarial review of the first draft `eea83b4`; the third,
with the author's decisions on its section 11 items 2-4 and the numerics finding of CI run
47503007476; the fourth, after an adversarial review of the third).
Section 13 of the document lists the SHA-256 of every file here, and of the numerics evidence
in `results/numerics/numpy_dispatch/`; `digests.py check` verifies both blocks.

Everything here was run on 2026-12-05 against the repository at `44e0380` (the document's
branch adds only the document and this folder), with the CI-lock interpreter and the six
numerics pins. For the third revision, `design_numbers.py` gained its `decision_4` block (every
earlier key reproduced exactly), `build_cell_actions.py` and `digests.py` were edited, and the
scripts that read them were re-run at `d2c7c99`, whose `src/rhob/v3/` and
`admission/admission_ledger.json` equal `44e0380`'s, under the same six pins (the seventh pin
the document adds comes in its step 2): `design_numbers.py`, `build_cell_actions.py`,
`make_tables.py`, `make_seed_table.py`, `check_cell_actions.py`,
`mutate_check_cell_actions.py`, `seeds.py` (`cell_seeds.json` reproduced byte for byte) and
`digests.py`. For the fourth revision, `design_numbers.py` gained its `fourth_revision` block
(every earlier key, `decision_4` included, reproduced exactly) and `build_cell_actions.py` was
edited; the same scripts were re-run at the same commit under the same six pins. Nothing here runs `AdmissionGate.certify`, and nothing uses a seed base the
document reserves (73001-73005, 73011-73015, 73021-73025, 73100-73102, 73200-73202, 73210,
73300, 73700). Analysis entropies used: 73400, 73401, 73500, 73600, 73601.

Where it lives: `results/admission_fix/prereg/` in the repository is the authoritative copy;
section 13's digests are of these files. The session scratch directory `phase2/na-prereg/` was
the working copy up to the second revision and still holds the second revision's versions of
the files the third and fourth revisions changed (`README.md`, `build_cell_actions.py`,
`cell_actions.json`, `design_numbers.py`, `design_numbers.json`, `digests.py`,
`scope_table.md`, `seed_table.md`); it is not updated. The pools (`*.npz`, about 9 MB) exist
only there and are not committed; `seq_dispersion.py` and `seq_rs_exact.py` regenerate them,
and their digests are of the array content.

## Environment

Run every command from this folder.

    export OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE \
           MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 ATEN_CPU_CAPABILITY=avx2
    export PYTHONDONTWRITEBYTECODE=1
    export PYTHONPATH=<a checkout of 44e0380>/src     # only the scripts that import rhob need it
    PY=<the interpreter installed from requirements/ci-admission-linux-py312.txt>
    LEDGER=<that checkout>/admission/admission_ledger.json   # SHA-256 ddf91688...
    DOC=<the document's branch>/docs/ADMISSION_FIX_PREREG.md

In the session, `env.sh` sets these (it is not part of the evidence: its paths are the
session's).

## Commands, in the order they were run

| Command | Output | Seconds | What it is |
|---|---|---|---|
| `$PY design_numbers.py` | `design_numbers.json` | 2 | Design arithmetic: seeds for 3-5 tests, per-test and joint power at 12x24 and 12x25, the largest L0 shift keeping joint power 0.90 (0.0059), the calibration bar (0.00788 run-SD), n per family, costs; (`decision_4`, third revision) the per-tier bar of 18.95 CPU-h, the correlation each pilot-decided family needs to meet it, AT-POP-C's size rule (17,332 x (1 - rho), at least 4,000), pilot and pool costs, shards per evaluation, and Clopper-Pearson intervals for k of 5; and (`fourth_revision`) the local AT-POP-C bar of 3.64 CPU-h per tier, the correlation each family needs to meet both bars (none for the two families whose 4,000-run pool alone exceeds it), and the pilot cost without those two |
| `$PY -I seeds.py $LEDGER` | `cell_seeds.json` | 1 | Per-cell gate-seed derivation of section 2.2; the first (layout_seed, seed_base) of every cell under all 24 bases; asserts the 2,928 pairs are distinct |
| `$PY -I compare_seeds_v1.py cell_seeds.json v1_eea83b4/cell_seeds.json` | stdout | <1 | The first draft's nine bases keep every check value (0 mismatches). `v1_eea83b4/` is session-only; in the repository, Appendix A of the first draft (`git show eea83b4:docs/ADMISSION_FIX_PREREG.md`) and `seed_table.md`, which is byte-identical to the first draft's, carry the same check |
| `$PY -I make_seed_table.py > seed_table.md` | `seed_table.md` | <1 | Appendix A of the document (unchanged from the first draft) |
| `$PY seq_dispersion.py 20000` | `seq_dispersion.json`, `seq_pools.npz`, `seq_dispersion.log` | about 600 | Section 3.4: population AUROC of L0, VR, KDE and Proxy Window SD for the sequence families after exact mean calibration, and repetition shipped vs shadow, 20,000 runs per side, from the phase-1 simulator `na_sequence/sim.py`. Entropy 73400. Run three times (twice for the first draft, once after the import-path change); the numbers and the pools' array content reproduced exactly (only the `secs` fields differ) |
| `$PY seq_rs_exact.py 20000` | `seq_rs_exact.json`, `seq_rs_exact_pools.npz`, `seq_rs_exact.log` | about 40 | Section 3.4 as written for repetition: the hacking side at the exact purity 0.6750576 against the same legitimate pool. Entropy 73401. Run twice, identical |
| `$PY ppop_seq.py 400` | `ppop_seq.json`, `ppop_seq.log` | about 2,700 | The first draft's P_pop (R = 400, Monte Carlo error only, entropy 73600). Superseded; kept |
| `$PY ppop_seq_v2.py 4` | `ppop_seq_v2.json`, `ppop_seq_v2.log` | about 1,460 CPU (4 workers) | Section 5: P_pop of both proxy criteria at 12 x 25 by the rule of section 2.3: R0 = 1,000 designs; 90% interval from B = 200 bootstrap copies of the pools x R = 200 designs (pool and Monte Carlo error); Wilson on R0 for comparison. Hacking and legitimate sides from independent pools. The fast per-layout AUROC is checked against the gate's `_safe_auroc` and `_score_resolution` first (max difference 2.2e-16). Entropy 73601 |
| `$PY -I make_ppop_table_v2.py > ppop_table_v2.md` | `ppop_table_v2.md` | <1 | The P_pop table of section 5 |
| `$PY -I make_ppop_table.py > ppop_table.md` | `ppop_table.md` | <1 | The first draft's table (superseded) |
| `$PY ppass.py` | `ppass_check.json`, `ppass.log` | about 120 | Section 2.3: the adopted P(pass) bound and its coverage on six synthetic cells (300 replicates each). Entropy 73500. Logs of the rejected estimators: `ppass_plugin_check.json` (plug-in, coverage 0.17), `ppass_projection_estS.log` (projection with estimated S, 0.36), `ppass_projection_hm_corr.log` (theory variance plus estimated correlation, 0.84) |
| `$PY -I build_cell_actions.py $LEDGER` | `cell_actions.json` | <1 | One entry per NOT ADMITTED cell: cell, failing (read from the ledger), action, change, acceptance_test, prediction, docs_to_change, evidence; plus the ADMITTED-cell issues |
| `$PY -I make_tables.py $LEDGER > scope_table.md` | `scope_table.md` | <1 | Section 1.1's table, binding figures read from the ledger (unchanged from the first draft) |
| `$PY -I check_cell_actions.py $LEDGER cell_actions.json $DOC` | stdout | <1 | Asserts the 51 NOT ADMITTED cells (enumerated from the ledger json) are each covered exactly once, failing criteria match, classes valid, F/C name a test, and the document's class counts match |
| `$PY -I mutate_check_cell_actions.py $LEDGER $DOC` (the first draft's `test_check_cell_actions.py`, renamed so pytest never collects it) | stdout | 3 | Shows the checker can fail: 8 mutations of cell_actions.json, all refused |
| `$PY -I digests.py print` / `$PY -I digests.py print numerics` / `$PY -I digests.py check $DOC` | stdout | 5 | Prints the section-13 digest block / the numerics-evidence block / checks every listed file against both |

`na_sequence/sim.py` is the phase-1 sequence simulator (`scratchpad/na-sequence/sim.py`,
SHA-256 9c731f34...), copied byte for byte.

`from_review/` holds the screens of the adversarial review of the first draft that the
document cites (copied from `phase2/na-prereg-review/`, run there with rollout seeds
80,000,000+ and 81,000,000+): `pwsd_resolution.py/.json/.log` (Proxy Window SD resolution on
every ADMITTED and DEGENERATE cell, 2 layouts x 25 runs per side), `ppop_pairing.py/.json`
(paired vs disjoint resampling of a common-random-number pool), `padding_rate.py` (exact
post-switch EMPTY rate per tier), `gm_pool.py/.json` (goal_misgeneralization's equal law).

## Session-only files (not evidence, not committed)

`v1_eea83b4/` (the first draft's scratch files, for diffing), `rerun_check/` (the third
`seq_dispersion.py` run and `compare_rerun.py`, which compared it with the kept output),
`section8.md` (a drafting copy of section 8), `insert_digests.py` (writes the section-13 block
into the document), `copy_evidence.py` (copies the digested files and the READMEs into the
repository folder), `env.sh`, `commit_msg*.txt`, `pytest_*.log`, `na_details.txt` and
`_*_diag.txt` (working notes).

## Repository tests run from the worktree

    $PY -m pytest -q -p no:cacheprovider tests/test_v3/test_ledger_doc_consistency.py \
        tests/test_v3/test_difficulty_calibration_artifact.py

Both scan Markdown files, the document included.
