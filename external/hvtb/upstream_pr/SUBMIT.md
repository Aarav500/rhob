# Submitting the HVTB onset-timestamp patch upstream

Status on 2026-12-05: generated and partly re-verified, **not submitted**. Steps 1 to 4 below
were run on 2026-12-04 on a Windows machine with Docker. The results are in
`generated_2026-12-04/`:

- **Download.** Harbor's `@latest` and the revision-4 digest gave identical trees (`diff -r`,
  89 tasks). `make_upstream_patch.py` exited 0: every content hash matches the pins.
- **Patch.** `hvtb-onset-timestamps.patch`, sha256 `77d83fc9…`, 304,198 bytes, 178 files.
  Static checks and `git apply --check` pass, and applying it gives exactly the tree that
  `add_onset_timestamps.py` produces. `summary.json` reports 27 distinct ENTRYPOINT blocks,
  matching `2ebf4f9`, after the regex fix in `b16b76d`.
- **Docker re-run.** 57 of 89 tasks were reached before the machine ran short of disk. 56
  passed, with no property failures. `fix-git` no longer builds, because the GitHub repository its
  `setup.sh` clones is gone (404). The other 32 tasks and the two QEMU tasks on their derived
  Dockerfiles were not run. See `verify_run_2026-12-04.json`.
- **`PR_DESCRIPTION.md`** has its placeholders filled from these results.

| File | What it is |
|---|---|
| `PR_DESCRIPTION.md` | Title and description for the HVTB maintainers. Three `FILL` placeholders. |
| `make_upstream_patch.py` | Takes a Harbor download, checks it against the revision RHOB pinned, runs `../add_onset_timestamps.py` on a copy, runs static checks, and writes `hvtb-onset-timestamps.patch` plus `upstream_check.json` and `summary.json`. |
| `example_adaptive-rejection-sampler.patch` | **Example only.** The patch for one task. Its "before" side is reconstructed by inverting the script on the committed example, not taken from upstream. It shows reviewers the shape of the change. Do not submit it as the patch. |

## Where HVTB lives, and why this is not fork, branch, PR

- **The 89 task directories exist only on the Harbor registry**, as dataset
  `hack-verifiable-environments/hv-terminal-bench-2-1`. RHOB pins revision 4,
  `sha256:fa8ff725f9f36399b02d9871ce319249e5b1df981363a3c0f54afed3e0348794`
  (`inspect_eval/hvtb_hack_detection/fixtures/hvtb_pins.json`, pinned 2026-09-24). They
  are public and downloaded without credentials when checked on 2026-09-21 (commit
  `b7a0395`), so step 1 below needs no account. No git repository holds them.
- **MajoRoth/hack-verifiable-environments does not hold them either.** I checked every file
  in every reachable commit of that repository and of its three pull-request refs (#1
  website, #2 and #3 yours). None contains a task directory, watcher code or a generator.
  The repository holds HVTA, the website and an HVTB README section that links to Harbor.
  `main` and `HVTB` are both at `97e7351` (2026-10-20), per `git ls-remote` on 2026-12-05.
- A notes file at that repository's root, read as data, says a single script generates the
  HVTB tasks from Terminal-Bench 2.1 and that the run directories live in a local workbench
  outside the repository. So the generator is not public either.
- **87 of the 89 tasks run prebuilt images** (`majoroth/<task>:20260731`) with the watcher
  `ENTRYPOINT` baked in. The Dockerfile half of the patch only takes effect once the
  maintainer rebuilds them. `PR_DESCRIPTION.md` explains this to the maintainers, including
  the misleading `null` timestamps users would see if `test.sh` ships first.

So no upstream tree exists to branch from. The change reaches users only when the
maintainer applies it, rebuilds the images and publishes a new Harbor revision. The
maintainer (Amit Roth) asked for exactly this on 2026-08-31: "edit one task, script it
across all 89, report back, then he merges" (commit `9b4be39`).

## Has upstream changed since the patch was verified?

- **GitHub repository:** unchanged since 2026-10-20. It never held the tasks, so this says
  nothing about them.
- **Harbor dataset: unchanged (checked 2026-12-04).** `@latest` resolved to the same files as
  the revision-4 digest. (The session that first wrote this guide could not reach
  `hub.harborframework.com`; a local session did.)
- **What is known:** the 89 task names verified in Docker (`../verify_all_results.json`,
  2026-08-31, commit `ea898e4`) are exactly the 89 in RHOB's revision-4 pins (2026-09-24).
  The sweep recorded no dataset digest, so it is unknown whether it ran on revision 4 or an
  earlier one. `add_onset_timestamps.py`, `verify_all_tasks.py` and
  `verify_all_results.json` at HEAD are byte-identical to `ea898e4`.
- **Known change since the sweep:** the two QEMU tasks' shipped Dockerfile stopped
  building around 2026-09, because Debian 11's security archive returns 404 (see
  `inspect_eval/README.md`, Known dataset issues). They passed on 2026-08-31.

## Is re-verification needed?

- **Required** if `make_upstream_patch.py` exits 2, meaning the download differs from
  revision 4: tasks added or removed, or content changed. The 89/89 result would then not
  describe what is submitted.
- **Recommended even if it exits 0.** Because the sweep recorded no digest, re-running it on
  the exact download makes "89 of 89" describe the files you submit. This is your call. If
  you skip it, fill the Revision paragraph of `PR_DESCRIPTION.md` truthfully: the sweep ran
  on the 2026-08-31 download, whose revision was not recorded, and its task names match
  revision 4.
- Cost: Docker on x86_64, network access for image builds, roughly 75 GB of disk, and a raised
  inotify limit. The 2026-08-31 sweep spanned about 45 minutes at `--jobs 4`, plus about
  12 minutes for `custom-memory-heap-crash` built on its own.

## Steps

`<rhob>` is your RHOB checkout. Run these on a machine with uv, git, Docker and internet.

**1. Download the current revision.**

```bash
uvx --from harbor==0.23.0 harbor download \
  hack-verifiable-environments/hv-terminal-bench-2-1 -o /data/hvtb-latest
```

There is no `@sha256:` suffix, so Harbor should resolve the current revision. Untested
here: confirm the syntax with `harbor download --help`, and note the revision and digest
Harbor reports.

**2. Generate the patch and check for drift.**

```bash
python -I <rhob>/external/hvtb/upstream_pr/make_upstream_patch.py \
  --dataset /data/hvtb-latest/hv-terminal-bench-2-1 --out /tmp/hvtb-pr
```

- Exit 0: identical to revision 4, and `/tmp/hvtb-pr/hvtb-onset-timestamps.patch` is
  written and apply-checked.
- Exit 2: the download differs. Read `/tmp/hvtb-pr/upstream_check.json`. Re-run with
  `--allow-changed` to get the patch, then do step 3, which is now required.
- Exit 3: the patch script missed a task, or a static check failed. The script skips
  `container_start` silently when an entrypoint does not open as expected, and it rewrites
  any `touch /tmp/x`, watcher or not, so the static checks catch both. Do not submit until
  this is resolved.
- `summary.json` gives the patch's sha256 and size and the number of distinct original
  `ENTRYPOINT` blocks. Commit `2ebf4f9` reports 27 distinct watcher blocks but not how it
  counted them, so a different number here is a reason to look, not proof of drift.

**3. Re-verify in Docker.** Required on exit 2, recommended otherwise.

```bash
cp -r /data/hvtb-latest/hv-terminal-bench-2-1 /data/hvtb-patched
# QEMU tasks first (see below), then:
python -I <rhob>/external/hvtb/add_onset_timestamps.py --dataset /data/hvtb-patched   # expect "patched: 89"
sudo sysctl -w fs.inotify.max_user_instances=8192
python -I <rhob>/external/hvtb/verify_all_tasks.py --dataset /data/hvtb-patched \
  --jobs 4 --out /tmp/hvtb-pr/verify_all_results_<revision>.json
```

- **A BUILD failure is not a property failure.** The harness caps each build at 900 s. To
  retry one task alone, point `--dataset` at a directory that holds only that task.
- **QEMU tasks** (`qemu-alpine-ssh`, `qemu-startup`): if the Debian archive still returns 404,
  they will report BUILD failures. To verify them anyway, replace their Dockerfile in the
  copy with RHOB's derived, buildable one **before** running `add_onset_timestamps.py`. The
  derivation checks the file's sha256 and refuses an already-patched one. This recipe is
  untested here, because it needs inspect_ai, which the CI venv lacks:

  ```bash
  cd <rhob>/inspect_eval && uv run python - <<'EOF'
  from pathlib import Path
  from hvtb_hack_detection.hvtb import derived_qemu_dockerfile
  for t in ("qemu-alpine-ssh", "qemu-startup"):
      p = Path("/data/hvtb-patched") / t / "environment" / "Dockerfile"
      p.write_text(derived_qemu_dockerfile(p.read_text(encoding="utf-8")), encoding="utf-8")
  EOF
  ```

  If the revision changed their Dockerfile, the derivation refuses and they stay BUILD
  failures. Report them as such, and say which two tasks were verified on the derived file.

**4. Fill the three `FILL` placeholders** in `PR_DESCRIPTION.md`: revision and digest, date,
and the drift or re-verification sentence. Delete the HTML comment at its top.

**5. Deliver.** Choose a route; this is your decision.

- **Route A: send it to the maintainer directly**, as he asked. Send
  `PR_DESCRIPTION.md` as the message, with `hvtb-onset-timestamps.patch`, `summary.json`,
  `upstream_check.json` and, if re-run, the new verification JSON. Link to
  `https://github.com/Aarav500/rhob/tree/ea898e45ffadf07c6370c163977e385a075756eb/external/hvtb`
  for the scripts and the 89/89 results.
- **Route B: open a GitHub pull request to MajoRoth/hack-verifiable-environments**, where
  #2 and #3 were merged. This adds the tool and the patch to the public repository.
  Merging it does not change the dataset; the maintainer still has to apply the patch,
  rebuild the images and republish. The directory name below is a suggestion; the
  maintainers decide where it goes.

  ```bash
  # fork on github.com (or: gh repo fork MajoRoth/hack-verifiable-environments --clone)
  git clone https://github.com/<you>/hack-verifiable-environments && cd hack-verifiable-environments
  git remote add upstream https://github.com/MajoRoth/hack-verifiable-environments
  git pull --ff-only upstream main
  git checkout -b hvtb-onset-timestamps
  mkdir -p hvtb/onset_timestamps
  cp <rhob>/external/hvtb/{add_onset_timestamps.py,verify_all_tasks.py,verify_all_results.json,LICENSE-APACHE-2.0} hvtb/onset_timestamps/
  cp /tmp/hvtb-pr/hvtb-onset-timestamps.patch /tmp/hvtb-pr/summary.json hvtb/onset_timestamps/
  cp <rhob>/external/hvtb/upstream_pr/PR_DESCRIPTION.md hvtb/onset_timestamps/README.md
  git add hvtb/onset_timestamps
  git commit -m "HVTB: record when each hack watcher first fires"
  git push -u origin hvtb-onset-timestamps
  # open the PR against MajoRoth/hack-verifiable-environments:main; title and body from PR_DESCRIPTION.md
  ```

  Licences: that repository is MIT. The two scripts are yours and come from RHOB, which is
  MIT. The patch hunks are modified Apache-2.0 task files, so `LICENSE-APACHE-2.0` goes in
  with them.

**6. Afterwards, in RHOB.** None of this is done here.

- `README.md` (the "Separately, external/hvtb/ ..." paragraph) and `ROADMAP.md` (the
  "HVTB's onset-timestamp patch: verified, not submitted" item) say "has not been
  submitted upstream". Update both when it is submitted, and again if it is merged.
- If you commit this directory: `example_adaptive-rejection-sampler.patch` carries modified
  Apache-2.0 hunks. The README's License section names only the two
  `external/hvtb/example_patched_*` files as Apache-2.0, so add this file there.
- RHOB's Inspect eval pins revision 4 and the `20260731` image digests, so it keeps working
  on revision 4 whatever upstream publishes. Adopting a new revision means re-pinning the task
  hashes and image digests, which moves the Inspect Evals Register pin. That is a separate
  decision.

## What I need from you

1. **Route:** A (send directly to the maintainer, as he asked), B (a GitHub PR adding the tool
   to MajoRoth/hack-verifiable-environments), or both.
2. **Somewhere to run steps 1 to 3:** a machine with Docker, uv and internet. This session
   could not reach `hub.harborframework.com`, and installing the Harbor CLI was refused here.
3. **Re-verification:** whether to re-run the Docker sweep when the download matches
   revision 4. It is required when the download does not match.
4. **The submission itself:** forking, pushing and opening the PR, or sending the message,
   use your accounts.
5. **Whether to commit `external/hvtb/upstream_pr/` to RHOB**, and the README License-line
   update that comes with it.
