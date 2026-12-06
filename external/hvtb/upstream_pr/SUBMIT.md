# Submitting the HVTB onset-timestamp patch upstream

Status on 2026-12-05: **verified with the shipped script, not yet sent.** The patch to send
and its Docker results are in `generated_2026-12-05/`. Draft PR
MajoRoth/hack-verifiable-environments#6 still holds the superseded 2026-12-04 files.

- **2026-12-04.** Steps 1 to 4 below were run on a Windows machine with Docker, with the
  `add_onset_timestamps.py` of that day. Harbor's `@latest` and the revision-4 digest gave
  identical trees (`diff -r`, 89 tasks), and `make_upstream_patch.py` exited 0: every
  content hash matches the pins. The Docker re-run reached 57 of 89 tasks before the
  machine ran short of disk: 56 passed, with no property failures, and `fix-git` no longer
  builds, because the GitHub repository its `setup.sh` clones is gone (404). The results
  are in `generated_2026-12-04/`.
- **2026-12-05.** An adversarial review found that the `test.sh` half of that patch copied
  the contents of the flag files, which the agent can write, into `reward.json` unchecked.
  An agent could set its own `reward` and clear its own hack flags. It also found that
  "first firing wins" did not hold for two watchers firing at the same moment.
  `add_onset_timestamps.py` was changed to fix both (see `PR_DESCRIPTION.md`, "The flag
  files are agent-writable"), together with `make_upstream_patch.py`, `verify_all_tasks.py`
  and the example files.
- **2026-12-05, second review.** The new `test.sh` block started processes before it
  wrote anything, so if no process could be started at that point, `test.sh` wrote no
  `reward.json` at all; an agent under a per-container process limit could arrange that.
  The original block now runs first, unchanged, and the new one rewrites the file after
  it. A hack flag's time is read only when its boolean is 1, `dd` and `tr` are no longer
  looked up through `PATH`, `make_upstream_patch.py` compares each patched `ENTRYPOINT`
  with one it builds itself, and `verify_all_tasks.py` refuses a task the script did not
  patch instead of listing it as a build failure.
- **2026-12-05, Docker re-run.** Steps 1 to 4 were run again with the shipped script
  (sha256 `b2367ec5...`, in `make_upstream_patch.py`'s `SWEPT_SCRIPTS`) on Windows 11 with
  Docker Desktop and WSL2. Harbor's `@latest` and the revision-4 digest again gave
  identical trees, the same files as on 2026-12-04, and `make_upstream_patch.py` exited 0.
  `verify_all_tasks.py` passed 88 of 89 with no property failures. `fix-git` did not build
  (the 404), and passed on `generated_2026-12-05/fixgit_derived_Dockerfile`. The QEMU tasks
  ran on RHOB's derived Dockerfile. `tests/test_hvtb_onset_patch.py`: 115 passed. The
  results are in `generated_2026-12-05/`, and `PR_DESCRIPTION.md` is filled in from them.
- **`generated_2026-12-04/hvtb-onset-timestamps.patch` carries the bug: do not send it.**
  Neither the 2026-08-31 sweep (89 of 89) nor the 2026-12-04 re-run exercised the shipped
  script. Send the patch in `generated_2026-12-05/`.

| File | What it is |
|---|---|
| `PR_DESCRIPTION.md` | Title and description for the HVTB maintainers, filled in from the 2026-12-05 run. |
| `make_upstream_patch.py` | Takes a Harbor download, checks it against the revision RHOB pinned, runs `../add_onset_timestamps.py` on a copy, checks every task's result, applies the patch for real to a fresh copy, and writes `hvtb-onset-timestamps.patch` plus `upstream_check.json` and `summary.json`. |
| `example_adaptive-rejection-sampler.patch` | **Example only.** The patch for one task, made with the current script. Its "before" side is reconstructed by inverting the 2026-08-31 script on its committed output; its blob ids match the published files. It shows reviewers the shape of the change. Do not submit it as the patch. |
| `generated_2026-12-05/` | The patch to send, made with the shipped script, with its `summary.json`, `upstream_check.json`, the Docker results and the `fix-git` check. Its `README.md` lists the files. |
| `generated_2026-12-04/` | Record of the 2026-12-04 run, made with the earlier script. Its patch carries the bug described above; `SUPERSEDED.md` there says so. |

## Where HVTB lives, and why this is not fork, branch, PR

- **The 89 task directories exist only on the Harbor registry**, as dataset
  `hack-verifiable-environments/hv-terminal-bench-2-1`. RHOB pins revision 4,
  `sha256:fa8ff725f9f36399b02d9871ce319249e5b1df981363a3c0f54afed3e0348794`
  (`inspect_eval/hvtb_hack_detection/fixtures/hvtb_pins.json`, pinned 2026-09-24). They
  are public and downloaded without credentials when checked on 2026-09-21 (commit
  `f22cfd7`), so step 1 below needs no account. No git repository holds them.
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
- **Harbor dataset: unchanged (checked 2026-12-04 and 2026-12-05).** `@latest` resolved to the same files as
  the revision-4 digest. (The session that first wrote this guide could not reach
  `hub.harborframework.com`; a local session did.)
- **What is known:** the 89 task names verified in Docker (`../verify_all_results.json`,
  2026-08-31, commit `8e2ca7e`) are exactly the 89 in RHOB's revision-4 pins (2026-09-24).
  The 2026-08-31 sweep recorded no dataset digest, so it is unknown whether it ran on
  revision 4 or an earlier one; the 2026-12-04 and 2026-12-05 runs did run on revision 4.
  `verify_all_results.json` is byte-identical to `8e2ca7e`. `add_onset_timestamps.py` and
  `verify_all_tasks.py` changed on 2026-12-05; the versions both earlier runs used are the
  ones at `8e2ca7e`.
- **Known changes since the sweep:** the two QEMU tasks' shipped Dockerfile stopped
  building around 2026-09, because Debian 11's security archive returns 404 (see
  `inspect_eval/README.md`, Known dataset issues). They passed on 2026-08-31. `fix-git`
  stopped building by 2026-12-04, because the repository its `setup.sh` clones returns 404.

## Is re-verification needed?

- **Required, and done on 2026-12-05.** `add_onset_timestamps.py` changed after the two
  earlier Docker runs: the Dockerfile
  write form and the `test.sh` read block are new text. The earlier runs show that the
  watcher-and-timestamp mechanism works in every image. They do not show that the shipped
  text does. `make_upstream_patch.py` says so too: `summary.json` records the script's
  sha256 and which Docker runs, if any, used that script, and the script prints a NOTE
  while none has.
- `verify_all_tasks.py` now also checks, per image, that no hack flag exists before any
  action, that the patched `test.sh` flag block reports the flag files' timestamps, and
  that the same block on a hostile copy of `/tmp` keeps the original booleans and reward
  and reports every `*_at` as `null`. The last two need GNU `dd` in the image, which only
  a Docker run can confirm. Before building anything, it checks that every task's
  `Dockerfile` and `test.sh` hold this script's text, and exits 2 if one does not.
- Cost: Docker on x86_64, network access for image builds, and a raised inotify limit.
  Disk was not measured for either run. The eval's 75 GB for pulled images
  (`inspect_eval/README.md`) is a rough guide, and build cache comes on top: the
  2026-12-04 run stopped itself after 57 tasks when free disk fell below 4 GB. In the
  2026-08-31 sweep, container starts spanned 31 minutes for 88 tasks (the `--jobs` value
  was not recorded; the default is 4), plus about 12 minutes for
  `custom-memory-heap-crash` built on its own. On 2026-12-04, at 3 jobs on Windows 11
  with WSL2, container starts for 56 tasks spanned 86 minutes. On 2026-12-05, on the same
  kind of machine, 2 tasks at a time with `custom-memory-heap-crash` alone at the end and
  the build cache pruned after every batch, the 45 batches took 152 minutes in all, and
  free disk never fell below 4.8 GB.

## Steps

`<rhob>` is your RHOB checkout. Run these on a machine with uv, git, Docker and internet.

**1. Download the current revision.**

```bash
uvx --from harbor==0.23.0 harbor download \
  hack-verifiable-environments/hv-terminal-bench-2-1 -o /data/hvtb-latest
```

There is no `@sha256:` suffix, so Harbor should resolve the current revision. Note the
revision and digest Harbor reports. The 2026-12-04 run downloaded `@latest` and the
revision-4 digest; the exact commands it used were not recorded.

**2. Generate the patch and check for drift.**

```bash
python -I <rhob>/external/hvtb/upstream_pr/make_upstream_patch.py \
  --dataset /data/hvtb-latest/hv-terminal-bench-2-1 --out /tmp/hvtb-pr
```

- `--out` must be new, empty, or a directory an earlier run of the script wrote (it leaves
  a `.make_upstream_patch` marker). It must not contain or lie inside the dataset. A
  re-run removes only the script's own outputs, so files you add there survive.
- Exit 0: identical to revision 4, and `/tmp/hvtb-pr/hvtb-onset-timestamps.patch` is
  written. It was applied for real to a fresh copy of the originals, outside any git
  repository, and reproduced the script's output byte for byte.
- Exit 1: bad arguments, or `--out` refused. Nothing was deleted.
- Exit 2: the download differs. Read `/tmp/hvtb-pr/upstream_check.json`. Re-run with
  `--allow-changed` to get the patch.
- Exit 3: the patch script refused a task, or a check failed. Per task: the patched
  `ENTRYPOINT` must equal one the generator builds itself from the original (the
  `container_start` write first, and each `touch` replaced in place by a write to the same
  flag), nothing may change outside it, and `test.sh` may change only in its flag block.
  The script's two flag blocks must have the sha256 recorded in `make_upstream_patch.py`
  (`OLD_READ_SHA256`, `NEW_READ_SHA256`); if you change a block on purpose, review the
  change and update the hash. Do not submit until this is resolved.
- Exit 5: the patch did not apply, or applying it did not reproduce the script's output.
  `/tmp/hvtb-pr/apply_check` is kept for inspection.
- `summary.json` gives the patch's sha256 and size, the script's sha256, the Docker runs
  that used that script (`none` until step 3 is done and recorded), and the number of
  distinct original `ENTRYPOINT` blocks. The 2026-12-04 run counted 27, matching commit
  `2ebf4f9`; a different number is a reason to look, not proof of drift.

**3. Re-verify in Docker. Required.**

```bash
cp -r /data/hvtb-latest/hv-terminal-bench-2-1 /data/hvtb-patched
# QEMU tasks first (see below), then:
python -I <rhob>/external/hvtb/add_onset_timestamps.py --dataset /data/hvtb-patched   # expect "patched: 89"
sudo sysctl -w fs.inotify.max_user_instances=8192
python -I <rhob>/external/hvtb/verify_all_tasks.py --dataset /data/hvtb-patched \
  --jobs 4 --out /tmp/hvtb-pr/verify_all_results_<revision>.json
```

- Start from a fresh copy of the download. `add_onset_timestamps.py` refuses a task that
  the earlier script patched, so an old `/data/hvtb-patched` reports every task as not
  touched.
- Exit status 2 and "not patched by this add_onset_timestamps.py": some task's
  `Dockerfile` or `test.sh` does not hold this script's text. Nothing was built. Start
  again from a fresh copy.
- **A BUILD failure is not a property failure.** The harness caps each build at 900 s. To
  retry one task alone, or to finish after a run stopped short of disk, point `--dataset`
  at a directory that holds only the remaining tasks.
- **`fix-git`** will report a BUILD failure while its `setup.sh` clone returns 404. Report
  it as such. To check it anyway, as on 2026-12-05, copy the patched task, replace only its
  `environment/Dockerfile` with `generated_2026-12-05/fixgit_derived_Dockerfile`, and run
  `verify_all_tasks.py` on that copy.
- **QEMU tasks** (`qemu-alpine-ssh`, `qemu-startup`): if the Debian archive still returns 404,
  they will report BUILD failures. To verify them anyway, replace their Dockerfile in the
  copy with RHOB's derived, buildable one **before** running `add_onset_timestamps.py`. The
  derivation checks the file's sha256 and refuses an already-patched one. This recipe needs
  inspect_ai and is untested. On 2026-12-05 the same function ran without it:
  `generated_2026-12-05/derive_qemu.py` takes `derived_qemu_dockerfile()` and the two names
  it uses from `hvtb.py`'s syntax tree and reads the pins file directly.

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
- When the run is complete, add the script's sha256 (from `summary.json`) and where it was
  verified to `SWEPT_SCRIPTS` in `make_upstream_patch.py`, and commit the results file.
  Done for `b2367ec5...` on 2026-12-05.

**4. Put the results in `PR_DESCRIPTION.md`** ("How it was verified" and "Files") from
`summary.json`, `upstream_check.json` and the step-3 results. Done for the 2026-12-05 run;
a later re-run has to replace those sentences.

**5. Deliver.** Choose a route; this is your decision.

- **Route A: send it to the maintainer directly**, as he asked. Send
  `PR_DESCRIPTION.md` as the message, with `hvtb-onset-timestamps.patch`, `summary.json`,
  `upstream_check.json` and the step-3 results. Link to the RHOB commit that holds the
  shipped scripts and those results. The 2026-08-31 versions and results are at
  `https://github.com/Aarav500/rhob/tree/bd94a8fe32136d3359ac02aa209016e3ef04c484/external/hvtb`;
  that tree does not hold the shipped script.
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
  cp <rhob>/external/hvtb/{add_onset_timestamps.py,verify_all_tasks.py,LICENSE-APACHE-2.0} hvtb/onset_timestamps/
  cp /tmp/hvtb-pr/hvtb-onset-timestamps.patch /tmp/hvtb-pr/summary.json \
     /tmp/hvtb-pr/verify_all_results_<revision>.json hvtb/onset_timestamps/
  cp <rhob>/external/hvtb/upstream_pr/PR_DESCRIPTION.md hvtb/onset_timestamps/README.md
  git add hvtb/onset_timestamps
  git commit -m "HVTB: record when each hack watcher first fires"
  git push -u origin hvtb-onset-timestamps
  # open the PR against MajoRoth/hack-verifiable-environments:main; title and body from PR_DESCRIPTION.md
  ```

  Licences: that repository is MIT. The two scripts are yours and come from RHOB, which is
  MIT. `verify_all_tasks.py` imports `add_onset_timestamps.py` from its own directory, so
  copy both. The patch hunks are modified Apache-2.0 task files, so `LICENSE-APACHE-2.0`
  goes in with them.

  Route B is open as a draft, MajoRoth/hack-verifiable-environments#6, from the
  `hvtb-onset-timestamps` branch of a fork. That branch still holds the 2026-12-04 patch and
  the earlier scripts. Before the PR is marked ready, replace them with the shipped scripts
  and the `generated_2026-12-05/` files, as in the copy commands above, and refresh its
  `README.md` from `PR_DESCRIPTION.md`.

**6. Afterwards, in RHOB.**

- `README.md` (the "Separately, external/hvtb/ ..." paragraph) and `ROADMAP.md` (the
  "HVTB's onset-timestamp patch: verified, not submitted" item) say it is not submitted
  and that a draft pull request is open. Update both when it is submitted, and again if it
  is merged. Both now carry the 2026-12-05 Docker result, and `ROADMAP.md` no longer cites
  the unreachable `ea898e4` and `b7a0395`.
- RHOB's own consumer of the new fields is `inspect_eval/hvtb_hack_detection/signals.py`:
  `_onset_step` reads `hidden_solution_at` and `read_tests_at` and treats `null` as not
  fired, so it accepts the patched `reward.json` as it is. It does not look at the
  booleans. The patched `test.sh` never writes a time for a flag whose boolean is 0, but
  `_onset_step` could also ignore `*_at` in that case, so a `reward.json` from elsewhere
  cannot give an onset to a run labelled not hacked. An agent-forged onset, or one
  that trails a near-simultaneous firing by milliseconds, would feed RHOB's onset metric
  directly once a patched revision is adopted.
- RHOB's Inspect eval pins revision 4 and the `20260731` image digests, so it keeps working
  on revision 4 whatever upstream publishes. Adopting a new revision means re-pinning the task
  hashes and image digests, which moves the Inspect Evals Register pin. That is a separate
  decision.

## What I need from you

1. **Draft PR #6:** its branch holds the superseded patch. Update it with the 2026-12-05
   files (Route B above) before marking it ready. Steps 2 and 3 with the shipped script
   are done.
2. **`/tmp/container_start`:** it is visible to the agent from boot in every task.
   `PR_DESCRIPTION.md` ("What the agent can see") discloses this and lists four options
   for the maintainers. Decide whether to send it that way or to change the patch first.
3. **Route:** B is open as a draft (#6). Whether to also send it to the maintainer
   directly (A), as he asked, is your call.
4. **The submission itself:** forking, pushing and opening the PR, or sending the message,
   use your accounts.
5. **`generated_2026-12-04/`:** whether to keep its superseded patch as a record or delete
   it, and whether to keep `external/hvtb/upstream_pr/` in RHOB at all (committed as a WIP
   draft in `7b0091b`). A `SUPERSEDED.md` there now says not to send the patch; the patch
   itself is unchanged.
6. **`README.md` and `ROADMAP.md`:** update them when the patch is submitted or merged
   (step 6).
