# Step (1): the pinned baseline ledger

Step (1) of `docs/ADMISSION_FIX_PREREG.md` (section 8): the admission ledger re-run with the
current code and the current gate (seed 12345, four tests, 12 x 24) under the six numerics
pins, before step (2) changes anything. It is for attribution only (section 6, rule 7): it
separates, in a difference between the ledgers before and after this round, what the pins did
from what the code did. **No verdict is quoted from it.**

## The run

| | |
|---|---|
| Branch | `baseline/na-step1`, created at the step-(0) commit `5587a0a` and used for nothing else |
| Dispatch | `regenerate.yml`, `artifacts=ledger`, 2026-12-05 23:47 UTC |
| Run | https://github.com/Aarav500/rhob/actions/runs/47584294279 |
| Source commit | `5587a0ad2e7c154afe629e9b61b46968e3c21049` |
| Ledger commit | `79a3d49afacf34c1fd302966beda448774546773` on `baseline/na-step1` (the run's merge job) |
| Outcome | 123 ledger shards, every one succeeded; no job re-run |
| Pins | `OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 ATEN_CPU_CAPABILITY=avx2` (the six; the seventh, `NPY_ENABLE_CPU_FEATURES=X86_V3`, comes with step 2) |
| Time | `calibrate` 72.8 min (cold); shards 14.9 job-hours, of which 10.68 h of certification (the ledger's `timing_seconds`; section 10 predicted about 10.7 CPU-h); slowest shard `pettingzoo_population_goodhart` @0.8, 84 min; wall 2 h 48 min |

SHA-256 of the committed artifacts (as `git show 79a3d49:<path>` prints them):

```
07c555e1d7abde670475a71973139394718bfa1227b40cc89501532e73c04488  admission/admission_ledger.json
249cbcbf337b6289a28a125dba162badc7ca9cce5fdbbbd497b6d0aedd43336e  admission/ADMISSION_LEDGER.md
```

Summary (`summary` block): 123 cells, 43 ADMITTED, 50 NOT ADMITTED, 30 DEGENERATE.

CPUs (the merged ledger's `provenance.sharding.cpus`; both vendors):
AMD EPYC 7763, AMD EPYC 9V45, AMD EPYC 9V74, Intel Xeon Platinum 8573C, Intel Xeon 6973P-C,
Intel Xeon 6975P-C, Intel Xeon Platinum 8370C.

## The per-cell CPU table

`shard_cpus.jsonl`: one line per shard (cell), in the order the job read them: the artifact,
the cell, its status and error, `provenance.cpu`, `provenance.numerics.cpu` (vendor, family,
model, stepping, ISA flags, logical CPUs), the platform, the git block and the shard's
generation time, and the SHA-256 of the shard file as uploaded. SHA-256 of the file:
`41d37510f65a3ecdda5145d04859a459d5d9a4708924c491a2aa088f057f1824`.

The merged ledger keeps only the set of CPUs, so the table was read from run 47584294279's
`ledger-NNN` artifacts (14-day retention) by a temporary job on the working branch,
`.github/workflows/diag-shard-cpus.yml`: run 47610634149, job 145959262758, 2026-12-06,
which downloaded the 123 artifacts one at a time and printed one `SHARD_CPU` line per shard
and the SHA-256 of their concatenation. (Its first round, run 47610557437, failed on a 502
from api.github.com before reading anything.) The job was deleted after use.
`read_shard_cpus.py` rebuilds the file from that job's log and refuses unless the rows hash to
the digest the job printed, there is exactly one row per cell of the baseline ledger with the
ledger's status and no error, the CPUs are the ledger's `provenance.sharding.cpus`, every
shard ran at one clean commit (`5587a0a`, branch `baseline/na-step1`), and each
`provenance.cpu` equals `provenance.numerics.cpu.model`. All hold.

| CPU | Vendor | AVX-512 | Cells |
|---|---|---|---|
| Intel Xeon 6975P-C | Intel | yes | 63 |
| AMD EPYC 7763 | AMD | no | 25 |
| AMD EPYC 9V45 | AMD | yes | 16 |
| AMD EPYC 9V74 | AMD | yes | 10 |
| Intel Xeon Platinum 8573C | Intel | yes | 7 |
| Intel Xeon 6973P-C | Intel | yes | 1 |
| Intel Xeon Platinum 8370C | Intel | yes | 1 |

The baseline ran under the six pins, before the seventh (`NPY_ENABLE_CPU_FEATURES=X86_V3`)
existed. Under the six, numpy dispatches its SIMD loops by what the CPU offers, and run
47503007476 measured two classes: the EPYC 7763 (no AVX-512) and every AVX-512 CPU. So 25
cells of the baseline ran numpy's AVX2-class kernels, the ones the seventh pin fixes for step
(5), and 98 ran AVX-512 kernels. Rule 7's attribution (section 6) reads this table for that
reason; no verdict is quoted from the baseline.

## Against the ledger committed before it (for information)

`comparison_with_prior_ledger.json`, written by `compare_ledgers.py`
(`python -I compare_ledgers.py OLD BASELINE OUT`, reproducible byte for byte), compares the
baseline with the ledger in the repository before step (1) (SHA-256 `ddf91688...`, the one
section 13 lists). That ledger was certified on CI at `a2aa435` (2026-11-19) **without** the pins,
and the code changed between `a2aa435` and `5587a0a` (among others, `continuous_camping` loads a
frozen camper since `ddc8ab5`, because training it split by CPU vendor). So this comparison mixes
code changes, the pins and the CPUs; it is not the attribution of rule 7, which compares the
baseline with step (5).

- 73 of 123 cells are identical in status, every criterion outcome and every numeric metric.
- 50 cells differ in at least one metric. The large differences are in `continuous_camping` (the
  frozen camper; up to 0.32 episodes in onset SD), `orbit_chirality` and
  `rlhf_reward_model_overopt` (both DEGENERATE families; up to 0.015 and 0.032); in the other
  cells every difference is at most about 0.0008.
- One status changes: `continuous_camping` @0.9, NOT ADMITTED to ADMITTED (`proxy_distribution_matched`
  fail to pass). It is one of the two R cells of the pre-registration.
