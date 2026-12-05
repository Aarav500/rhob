<!-- Copied from phase2/na-prereg-review/README.md (the review of the first draft); its absolute session paths are replaced by <scratch> and <main checkout>. -->

# na-prereg-review: adversarial review of docs/ADMISSION_FIX_PREREG.md (commit eea83b4)

Read-only with respect to <main checkout>. Everything here was produced from
`git -C <main checkout> show/archive` and from the na-prereg track's scratch dir.
No `AdmissionGate.certify` call, no gate base the document reserves (73001-73005, 73100,
73200, 73300, 73700), and no seed pool it fixes (30M+, 60M+, 61M+) was used.
Rollout and layout seeds used here: 80_000_000+ and 81_000_000+.

## Environment

    export OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE \
           MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 ATEN_CPU_CAPABILITY=avx2
    R=<scratch>/phase2/na-prereg-review
    PY=/root/.venv-rhob-ci/bin/python
    T=<scratch>/phase2/na-prereg
    cd $R
    git -C <main checkout> show eea83b4:docs/ADMISSION_FIX_PREREG.md > prereg.md
    git -C <main checkout> show 44e0380:admission/admission_ledger.json > ledger_44e0380.json
    mkdir -p repo44 && git -C <main checkout> archive 44e0380 | tar -x -C repo44
    cp -r <main checkout>/.rhob_cache/calibration calib_cache/   # a copy; the source is untouched
    export PYTHONPATH=$R/repo44/src RHOB_CALIB_CACHE_DIR=$R/calib_cache/calibration

## Commands

| Command | Output | What it checks |
|---|---|---|
| `$PY -I $T/check_cell_actions.py ledger_44e0380.json $T/cell_actions.json prereg.md` | stdout | the track's own coverage check (OK, 51 cells) |
| inline recount (see transcript) | stdout | 51 NOT ADMITTED cells from the json; doc table rows = 51; failing criteria and classes agree row by row |
| `$PY design_check.py` | stdout | 23/24/25 seeds for 3/4/5 tests; per-test 0.9748/0.9799; joint 0.8803/0.9036; max L0 shift 0.00594; bar 0.0078776; 2/bar^2 = 32,229 |
| `$PY -I seeds_check.py` | stdout | gate_rng derivation reproduces all 126 Appendix A values; 1,098 first pairs distinct; 3 B_LEDGER layouts overlap the 12345 rollout ranges |
| `sha256sum` of phase-1 files vs section 13 | `evidence_sha.txt` | all 15 digests match |
| `$PY pwsd_resolution.py pwsd_resolution.json 2` | `pwsd_resolution.json/.log` | Proxy Window SD resolution and AUROC on every ADMITTED and DEGENERATE cell, 2 layouts x 25 per side, seeds 80M+ |
| `$PY gm_pool.py 4000` | `gm_pool.json` | goal_misgeneralization PWSD population AUROC 0.50 at 4,000 per side |
| `$PY padding_rate.py` | stdout | exact post-switch legit EMPTY rate per tier: 0.031352382 / 0.031351998 / 0.031352015 |
| `$PY ppop_pairing.py` | `ppop_pairing.json` | synthetic CRN pool (rho 0.981, population L0 0.453): P_pop of proxy_matched 0.677 with disjoint sides, 1.000 with paired indices |

## Results of the probe (pwsd_resolution.json)

- 42 ADMITTED cells: Proxy Window SD resolution 0.862 to 1.000; none degenerate.
- 30 DEGENERATE cells: resolution at most 0.020 (physics_exploitation 0.020); all stay DEGENERATE.
- Two layouts x 25 runs per side is a screen, not a population estimate: the AUROCs printed
  have SE of about 0.06 and are not evidence of leaks (goal_misgeneralization read 0.41-0.42
  here and 0.50 on 4,000 runs per side in gm_pool.json).
