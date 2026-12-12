# 2026-12-05 run: the patch to send

Made with the shipped `add_onset_timestamps.py` (sha256
`b2367ec543e9eac7446602dff8e6e4ebbe7cac3dd0e2e2f732670f7c726d2102`, line endings normalised to
LF) on Harbor revision 4 of `hack-verifiable-environments/hv-terminal-bench-2-1`.

| File | What it is |
|---|---|
| `hvtb-onset-timestamps.patch` | The patch. sha256 `444f4bdeb15c0a6ebee5c3b535c145742f5afa2b0bdde8394dad92396e2fb36c`, 376,391 bytes, 89 tasks, 178 files. Apply with `patch -p1` from the dataset root. |
| `summary.json`, `upstream_check.json` | `make_upstream_patch.py`'s output: counts, hashes, the comparison with the pinned revision, and which Docker run used this script. |
| `verify_all_results_rev4_2026-12-05.json` | `verify_all_tasks.py`'s per-task results: 88 of 89 passed, 0 property failures, `fix-git` a build failure. |
| `verify_run_2026-12-05.json` | How that run was set up: download, patched tree, harness, unit tests, and the counts above. |
| `fixgit_derived_Dockerfile`, `fixgit_derived_2026-12-05.json` | `fix-git` checked on a Dockerfile that starts from its published image and adds only the patched `ENTRYPOINT` and `CMD`, because its own `setup.sh` clone returns 404. It passed. |
| `derive_qemu.py` | How the two QEMU tasks' Dockerfiles were replaced with RHOB's derived, buildable one before patching, without installing inspect_ai. |

The same patch, byte for byte, came out of `make_upstream_patch.py` twice: once from the
checkout the sweep used and once from a clean LF export with this run's `SWEPT_SCRIPTS` entry.
