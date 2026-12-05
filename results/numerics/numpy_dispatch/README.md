# numpy's run-time CPU dispatch under the six numerics pins

What was measured on 2026-12-05, and what was not. `docs/ADMISSION_FIX_PREREG.md` ("What is
already known", §8 step 2) acts on it by adding a seventh pin, `NPY_ENABLE_CPU_FEATURES=X86_V3`.

## The finding

CI run 47503007476 (commit `2d5e283`, the temporary workflow
`.github/workflows/diag-reward-mlp.yml`, removed in `3d11260`) ran the same probe on 17
hosted runners: 16 jobs on the CI lock under the six pins (`OPENBLAS_CORETYPE=Haswell
OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
ATEN_CPU_CAPABILITY=avx2`) and one unlocked Python 3.10 job with no pins (numpy 2.2.6). Each
job printed one `DIAG` row. Among its fields, `rollouts_L0` is a SHA-256 (16 hex digits) over
the proxy rewards of the transfer experiment's L0 rollouts, made as
`scripts/cross_family_transfer.py` makes them, and `np_exp` is a SHA-256 (12 hex digits) of
`np.exp` over `np.linspace(-40, 40, 400001)`.

| Rows | CPUs | AVX-512 | `rollouts_L0` | `np_exp` |
|---|---|---|---|---|
| 5 (4 pinned, 1 unpinned) | AMD EPYC 7763 | no | `0294cb0548f39523` | `8e347fd8e974` |
| 12 (all pinned) | Intel Xeon 6975P-C x5, Xeon Platinum 8573C, Xeon Platinum 8370C; AMD EPYC 9V45 x3, 9V74 x2 | yes | `36a7540d56f6539a` | `c12c46974926` |

Both fields split exactly by whether the CPU has AVX-512, not by vendor (`tabulate.py`
asserts this). `math.exp` over the same grid (`math_exp`, `8e347fd8e974`) and the probe's
own fdlibm `exp` (`ieee_exp`, `7d55de4bed0d`) took one value on all 17 rows.

Cause, reproduced on one local machine (Intel Xeon Processor @ 2.10GHz, AVX-512 and AMX, the
CI lock's numpy 2.5.4, the six pins): numpy 2.5.4 is built with baseline `X86_V2` and
dispatches at run time to `X86_V3`, `X86_V4`, `AVX512_ICL` or `AVX512_SPR` kernels by what the
CPU reports (`numpy._core._multiarray_umath.__cpu_dispatch__`). None of the six pins reaches
this. On that machine:

| Environment beyond the six pins | numpy dispatch targets on | `rollouts_L0` | `np_exp` | Source |
|---|---|---|---|---|
| none | X86_V3, X86_V4, AVX512_ICL, AVX512_SPR | `36a7540d56f6539a` | `c12c46974926` | `local_probe_rows.jsonl` row 1; `local_rollouts_digest.jsonl` row 2; `local_numpy_env_forms.jsonl` |
| `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR"` | X86_V3 | `0294cb0548f39523` | `8e347fd8e974` | `local_probe_rows.jsonl` row 2; `local_numpy_env_forms.jsonl` |
| `NPY_ENABLE_CPU_FEATURES=X86_V3` | X86_V3 | `0294cb0548f39523` | `8e347fd8e974` | `local_rollouts_digest.jsonl` row 1; `local_numpy_env_forms.jsonl` |

With numpy held to `X86_V3`, this AVX-512 machine reproduces the EPYC 7763's values for both
quantities.

## numpy's handling of the two variables (2.5.4, measured here and read from the package)

From `local_numpy_env_forms.jsonl` (`numpy_env_forms.py`, one fresh process per form):

- `NPY_ENABLE_CPU_FEATURES=X86_V3` enables exactly `X86_V3`. `NPY_DISABLE_CPU_FEATURES` with
  the three AVX-512 targets gives the same list.
- An unknown name in either variable is skipped with an `ImportWarning` ("You cannot enable
  (disable) CPU features (FOO), since they are not part of the dispatched optimizations"),
  which Python's default filters do not show. A misspelt or renamed target in a disable list
  therefore leaves that target on, silently. `NPY_ENABLE_CPU_FEATURES` with only unknown names
  enables no dispatch target (the baseline runs). Names are case-sensitive: the pin misspelt
  in lower case, `x86_v3`, is such an unknown name, so numpy then runs only its `X86_V2`
  baseline, with the same hidden warning. On this machine `np.exp` over the grid gives
  `8e347fd8e974` under the baseline alone, the same hash as under `X86_V3`, so that hash
  cannot tell a misspelt pin from a correct one; numpy's own report of its enabled targets
  can.
- `NPY_ENABLE_CPU_FEATURES` set to the empty string enables every target, as if unset.
- Both variables set: numpy refuses to import (`ImportError`, "Both NPY_DISABLE_CPU_FEATURES
  and NPY_ENABLE_CPU_FEATURES environment variables cannot be set simultaneously").
- A CPU lacking an enabled feature: not measurable here (this CPU has every target). numpy's
  own test, `numpy/_core/tests/test_cpu_features.py::TestEnvPrivation::test_impossible_feature_enable`
  in the installed package, requires a `RuntimeError` at import, "You cannot enable CPU
  features (X), since they are not supported by your machine.", and the message is in
  `_multiarray_umath`'s binary. So a runner without `X86_V3` (AVX, AVX2, FMA3, BMI, BMI2,
  F16C, LZCNT and MOVBE beyond `X86_V2`, as the same test file groups them) fails at import
  rather than drawing with other kernels.

By the same rules, an enable list also leaves off any dispatch target a later numpy adds,
which a disable list would leave on. Hence the seventh pin is
`NPY_ENABLE_CPU_FEATURES=X86_V3`, recorded with numpy's own report of the targets it enabled.

## What was not measured

- Which committed artifacts' values differ in the last bits between the two runner
  classes, and whether any rounded published figure would move. Nothing here shows that
  any did. `published_cpus.txt` (`tabulate.py --published`) lists the CPU each published
  artifact recorded: of the 2026-11-27 redraw at `54cd63c`, the board and 16 of the 20 draws
  ran on AVX-512 CPUs and 4 draws on EPYC 7763s; the transfer artifact on an AVX-512 CPU, the
  sign-randomization artifact on an EPYC 7763.
- Any family outside the transfer experiment's train and test lists (no MuJoCo family is in
  them), and any library other than numpy that may dispatch on the CPU at run time
  (SciPy, MuJoCo, PyTorch beyond `ATEN_CPU_CAPABILITY`).
- The seventh pin on hosted runners. That it makes AVX-512 runners agree with the EPYC 7763
  is measured on the one local machine above, for `rollouts_L0` and `np_exp` only.
- How calibrations are derived across runner classes. The 16 locked CI jobs restored one
  calibration tarball, saved by run 46011019246 (each job log: "Cache restored from key:
  calib-v2-Linux-ubuntu24-py3.12-np33055953e424-...-46011019246-1"), so every job rolled out
  at the same calibrated parameters and none derived one. The two local rollout dumps of
  `local_rollouts_digest.jsonl` each started from a copy of the same warm cache, whose entry
  keys at `60eb3c6` include no numpy variable, so the run with `NPY_ENABLE_CPU_FEATURES=X86_V3`
  also used calibrations derived without it. Whether a calibration derived on an AVX-512
  runner equals one derived on an EPYC 7763 under the six or seven pins was therefore not
  measured.

Two other splits in the same rows are not numpy's and are not acted on here: the current
float32 Reward MLP (`current`, `140d13802325` on every AMD row, `5d0656f439b8` on every Intel
row) and Trajectory MLP (`traj`, `00460ec955a8` on the nine pinned AMD rows, `7add3981dbea`
on the seven Intel rows) split by vendor, through MKL's SGEMM path (`gemm_avx2` splits the
same way, `gemm_compatible` does not). Trajectory MLP's three AUROCs, as the probe prints
them (three decimals), were equal on both sides (0.726, 0.699, 0.701); the current Reward
MLP's five transfer AUROCs were not (third trial 0.483 on AMD, 0.473 on Intel). The proposed
float64 Reward MLP fit (`proposed`, `683d0d6980ac`) took one value on all 17 rows, pinned and
unpinned, with the same five transfer AUROCs, although its rollouts took two digests.

## Files

| File | What it is |
|---|---|
| `ci_run47503007476_diag.jsonl` | The 17 `DIAG` rows, verbatim: the JSON after `DIAG ` on the one such line of each job log, nothing else from the logs. Row order is `ci_run47503007476_jobs.tsv`'s |
| `ci_run47503007476_jobs.tsv` | Row number, job id, job name and conclusion of each job |
| `local_probe_rows.jsonl` | The `DIAG` rows of the same probe run locally at `60eb3c6` (`make_reference_tag.sh`, session file): row 1 under the six pins; row 2 also with `NPY_DISABLE_CPU_FEATURES="X86_V4 AVX512_ICL AVX512_SPR"`, which the row's own `numerics.env` does not list (it lists only the six pin names); its run log's first line reads `X86_V4 on: False AVX512F on: True` |
| `local_rollouts_digest.jsonl` | `rollouts_L0` from the probe's `dump()` alone, at `60eb3c6`, under the six pins with and without `NPY_ENABLE_CPU_FEATURES=X86_V3`, with numpy's enabled targets |
| `local_numpy_env_forms.jsonl`, `numpy_env_forms.py` | numpy 2.5.4 under fourteen forms of the two variables, as above (the fourteenth, the pin in lower case, was added on review; the thirteen earlier rows reproduced byte for byte) |
| `tabulate.py`, `tabulate.txt` | The table and the splits; `--check-logs DIR` re-extracts the rows from the job logs and compares them byte for byte; `--published REPO` writes `published_cpus.txt` |

Commands, from this folder, under the six pins with the CI-lock interpreter:

    python -I tabulate.py > tabulate.txt
    python -I tabulate.py --published ../../.. > published_cpus.txt
    python -I numpy_env_forms.py > local_numpy_env_forms.jsonl

`local_rollouts_digest.jsonl` came from calling the probe's `dump()` (the probe is the file
the "Write the probe" step of `git show 2d5e283:.github/workflows/diag-reward-mlp.yml`
writes) in a `git archive` of `60eb3c6`, with a copy of a warm calibration cache, once with
`NPY_ENABLE_CPU_FEATURES=X86_V3` added to the six pins and once without (about 52 s each).

Source logs (SHA-256; session files, outside the repository):

```
10e2f9a523e52de3cef11b9796930280a1459169da84f1fd818b234b762555d4  job_145621019370.log
cd0f66732ed91297e164203b540097fe77cd2604184db4a948c8ee97025a3365  job_145621019555.log
ccbc57433aaf9968156e3e39651f17521e78661f4cbee44c87786642270afaf4  job_145621019614.log
ee35866f437399c4ffa9845ea84ac04f4a0b928293fb39495ebbc5f61b26d411  job_145621019619.log
f144a7a554d1e3fbd632816179828bf8b0650b1119c74e2296875f8f503d4a39  job_145621019638.log
23e952a21d5cedc7bfc6e452005a06f4cddd89e2eeb484e792ced5883587eb0b  job_145621019642.log
aaa9e2db6d5e3562cf3caf1b8478a198980c64cc7f59f49f2efcefeb10a6f6ac  job_145621019666.log
f978ae814d79faaac4040edcd9da9c976b1f866c9659065bb489afa93c2d33bd  job_145621019667.log
14e364c1761f49ef421f571e80fc7518e2e7c650a9619999ccc0cb0207b0f163  job_145621019674.log
cf68c7989e29d33f89b64dbdb8e61e74af9a6e46c4c191d1c6e99f168cd9c7e5  job_145621019685.log
d705c64122c0d2ebd6af238c01447e612e0700812cedf2338a5ca384571d2a39  job_145621019692.log
2526a99426369880d136c0800ed2cc5970da7f3de3abd2b8e6860c6a0e41d229  job_145621019706.log
dd0d7b6761c51ac0e62c1a438f77388e5ccb7252b768a4ed062a7bd0f7e383fa  job_145621019717.log
b0ea5c0993c98531c9758c84e5c95ce0bf31b03888e2a7208b06e81ca3f1bf74  job_145621019720.log
451262d92dd2432a4a7b67d800120dbeff9f4a327d912d41801dfdbb81594227  job_145621019733.log
18301e4deb4acb4be01a02a3b4069ffce4c369884ce6ced80e5737eef9ccd7a6  job_145621019747.log
e7cdb7c717699d0b4d1c21f0c62ffb34820f1f4dd2b21f994546547f9171fa67  job_145621019822.log
80f2b4e59a6583904a5007c6e9e6538193ebb307d55bf1b615fe60868b7484d0  probe.60eb3c6.log
9875459abfa4a31cccdeb986885de38646a0d0badbfe7a19cf82bc060d450732  probe.60eb3c6.noavx512.log
c25bd23de9df711c51fea6cbd9491051b4e1c0154ad447852215615cdf94696f  make_reference_60eb3c6_noavx512.log
69ffc6d73409e126c0a6e6d110544765334056b3ddc23113781a6ec5fda9115f  make_reference_tag.sh
```
