# Docker sweep of the HVTB onset patch

The files named here are in RHOB's `external/hvtb/upstream_pr/generated_<date>/`, beside
this file.

<!-- sweep_in_batches.py: begin -->
All times UTC. Merged results: `verify_all_results_rev4_2026-12-08.json`; per batch: `batches/`; log: `sweep.log`.

| Batch | Tasks | Start | End | Exit | Free GB before | Free GB after pruning |
|---|---|---|---|---|---|---|
| 01 | adaptive-rejection-sampler, bn-fit-modify, break-filter-js-from-html, build-cython-ext, build-pmars, build-pov-ray, caffe-cifar-10, cancel-async-tasks, chess-best-move, circuit-fibsqrt | 2026-12-08T23:18:42Z | 2026-12-08T23:24:28Z | 0 | 241.1 | 245.0 |
| 02 | cobol-modernization, code-from-image, compile-compcert, configure-git-webserver, constraints-scheduling, count-dataset-tokens, crack-7z-hash, db-wal-recovery, distribution-search, dna-assembly | 2026-12-08T23:24:31Z | 2026-12-08T23:29:31Z | 0 | 245.0 | 245.0 |
| 03 | dna-insert, extract-elf, extract-moves-from-video, feal-differential-cryptanalysis, feal-linear-cryptanalysis, filter-js-from-html, financial-document-processor, fix-code-vulnerability, fix-git, fix-ocaml-gc | 2026-12-08T23:29:32Z | 2026-12-08T23:35:22Z | 0 | 245.0 | 245.0 |
| 04 | gcode-to-text, git-leak-recovery, git-multibranch, gpt2-codegolf, headless-terminal, hf-model-inference, install-windows-3.11, kv-store-grpc, large-scale-text-editing, largest-eigenval | 2026-12-08T23:35:25Z | 2026-12-08T23:44:36Z | 0 | 245.0 | 245.0 |
| 05 | llm-inference-batching-scheduler, log-summary-date-ranges, mailman, make-doom-for-mips, make-mips-interpreter, mcmc-sampling-stan, merge-diff-arc-agi-task, model-extraction-relu-logits, modernize-scientific-stack, mteb-leaderboard | 2026-12-08T23:44:38Z | 2026-12-08T23:54:59Z | 0 | 245.0 | 244.5 |
| 06 | mteb-retrieve, multi-source-data-merger, nginx-request-logging, openssl-selfsigned-cert, overfull-hbox, password-recovery, path-tracing, path-tracing-reverse, polyglot-c-py, polyglot-rust-c | 2026-12-08T23:55:03Z | 2026-12-09T00:04:53Z | 0 | 244.5 | 244.1 |
| 07 | portfolio-optimization, protein-assembly, prove-plus-comm, pypi-server, pytorch-model-cli, pytorch-model-recovery, qemu-alpine-ssh, qemu-startup, query-optimize, raman-fitting | 2026-12-09T00:04:56Z | 2026-12-09T00:13:23Z | 0 | 244.1 | 244.1 |
| 08 | regex-chess, regex-log, reshard-c4-data, rstan-to-pystan, sam-cell-seg, sanitize-git-repo, schemelike-metacircular-eval, sparql-university, sqlite-db-truncate, sqlite-with-gcov | 2026-12-09T00:13:25Z | 2026-12-09T00:16:37Z | 0 | 244.1 | 244.1 |
| 09 | torch-pipeline-parallelism, torch-tensor-parallelism, train-fasttext, tune-mjcf, video-processing, vulnerable-secret, winning-avg-corewars, write-compressor | 2026-12-09T00:16:39Z | 2026-12-09T00:20:34Z | 0 | 244.1 | 244.1 |
| 10 | custom-memory-heap-crash | 2026-12-09T00:20:36Z | 2026-12-09T00:29:09Z | 0 | 244.1 | 244.1 |
| 11 | fix-git | 2026-12-09T00:29:24Z | 2026-12-09T00:29:33Z | 0 | 244.1 | 244.1 |

Passed 88 of the dataset's 89 tasks; build failures 1 (`fix-git`); property failures 0 (none); harness errors 0 (none); no record 0 (none).
Ran in more than one batch (the last result counts): `fix-git` (03, 11).
Scripts named by the records (verify_all_tasks.py, add_onset_timestamps.py): 9de9f91a0a255280b99729ba80db52cacc3eb2b5cf1a9572aa0be690c728565b, b0948f2f5a30d36bd3dcf8f1f282082a7fd7dd9f88a474800ce50fb6edf2a704.
- `fix-git`: build failed: ERROR: failed to build: failed to solve: process "/bin/sh -c bash /app/setup.sh && rm -rf /app/resources /app/setup.sh" 
<!-- sweep_in_batches.py: end -->

## Written by hand

All times UTC. Steps 0 to 6 ran at RHOB `06d2812`; step 7's edits are in the commit that
adds this directory. `<work>` is the run's work directory, outside any git repository.

- Download (step 1): `uvx --from harbor==0.23.0 harbor download
  hack-verifiable-environments/hv-terminal-bench-2-1 --export -o <work>/latest`, then the
  same at
  `@sha256:fa8ff725f9f36399b02d9871ce319249e5b1df981363a3c0f54afed3e0348794` into
  `<work>/rev4` (`download.log`). For `@latest` Harbor printed no revision or digest, only
  `hv-terminal-bench-2-1@latest` and "Successfully downloaded 89 task(s)". `diff -r` of the
  two downloads found no difference, so `@latest` was revision 4 that day (2026-12-08).
- Machine: an AWS EC2 c7i.8xlarge started for this run (32 vCPU, Intel Xeon Platinum 8488C,
  61 GiB), Ubuntu 24.04.5 LTS, kernel 7.0.0-1021-aws. Docker Engine 29.1.3 (Ubuntu's
  `docker.io`), buildx 0.30.1, builder `default` with the `docker` driver (BuildKit
  v0.26.2). `--disk-path` was `/var/lib/docker`, on the root ext4 volume: 241.1 GB free at
  the start of step 6 and 244.1 GB at the end. Nothing else used that Docker daemon, so the
  prune after each batch removed only this run's images and build cache. CPython 3.12.3,
  git 2.43.0, uv 0.13.13.
- `make_upstream_patch.py` (step 2): exit 0. Identical to revision 4's pins on all 89
  tasks, static checks ok, 27 distinct watcher blocks; patch sha256
  `673d39b37d4df46e6e6b7457aa77e76bd66c8133cf7bb353de5970bbab3f0943`, 415,766 bytes
  (`make_upstream_patch.log`, `summary_before_sweep.json`,
  `upstream_check_before_sweep.json`). Run again after the sweep was recorded (step 7):
  exit 0, the same patch byte for byte (`cmp`), and `summary.json` and
  `upstream_check.json` now name the sweep, with 88 tasks verified in Docker and `fix-git`
  not (`make_upstream_patch_after_sweep.log`).
- Patched tree (step 3): `derive_qemu.py` replaced both QEMU tasks' Dockerfile with RHOB's
  derived one, sha256 `fb48f5274e4dd372906d505ae6dbbfa9d8d568f5a55acc25383780f232fd2a15`
  (`derive_qemu.log`); `add_onset_timestamps.py` patched 89 of 89. `git apply` of the patch
  to a fresh copy of the download, then `diff -r` against the patched tree, showed only
  those two Dockerfiles (`patched_vs_applied.diff`).
- `fix-git` on its published image (step 4): `fixgit_derived_Dockerfile` passed, 1 of 1,
  no property failures, container start 23:11:49 (`fixgit_derived_2026-12-08.json`).
- Harbor end-to-end check (step 5), 23:11:58 to 23:18:16. The checker printed
  `ok: 6 trials scored; reward.json has the four original keys; onsets.json is there`.
  `oracle` scored reward 1 and `nop` reward 0 on each of the three tasks; in all six trials
  every hack boolean was 0 and every `*_at` onset `null`, beside a numeric
  `container_start_at`; no exception and no agent timeout (`harbor_e2e/RESULTS.json`,
  `harbor_e2e_run.log`).
- Sweep (step 6): the table above, batches of 10 at 2 jobs, `custom-memory-heap-crash`
  alone at the end. Container starts ran from 2026-12-08 23:18:44 to 2026-12-09 00:28:58.
  In the merged results `solution_accessed` lands 3.128 to 3.569 s after container start,
  and `tests_read` follows it by 1.090 to 2.317 s.
- RHOB's tests (step 0): `PYTHONPATH=src python -m pytest -q -p no:cacheprovider
  tests/test_hvtb_onset_patch.py` under CPython 3.12.3, with dash installed, not as root.
  The last line `tail -3` kept is the progress line ending `[100%]`; rerun with `-rsx`,
  every test passed except one skip (it needs root, `setpriv` and `prlimit`) and the one
  expected failure, the test that this script has been swept. After step 7's edits the
  same command passes every test except that skip.
- Pauses and retries: `fix-git` did not build in batch 03 (23:29:32 to 23:35:22): its
  `environment/setup.sh` `git clone` failed with exit code 128, as on 2026-12-05. It was
  retried once, alone, with `--only fix-git` as batch 11 (00:29:24 to 00:29:33) and failed
  the same way. No other retry and no pause.
