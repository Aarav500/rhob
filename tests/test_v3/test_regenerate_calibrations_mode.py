"""``regenerate.yml``'s calibrations mode (docs/ADMISSION_FIX_PREREG.md, section 3.5).

Read from the workflow as text (PyYAML is not in the locked environment): one run is a
fixed chain of four rounds, each a plan step, the round's shard matrix and its merge job,
the four identical but for the round; a round runs only after the previous one merged, so
a round with nothing to evaluate skips itself and every round after it; then the commit
job, which commits through ``regenerate-commit.sh`` what ``precision_calibration.py
finalize`` names, and commits nothing for the equivalence input. And
``regenerate-commit.sh``'s source check sets aside the artifacts it commits (the mode's
``src/rhob/v3/precision_calibrations.json``), and nothing else, run against a scratch
remote.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
REGENERATE = ROOT / ".github" / "workflows" / "regenerate.yml"
COMMIT_SCRIPT = ROOT / ".github" / "workflows" / "regenerate-commit.sh"


def _jobs(text: str) -> dict[str, list[str]]:
    lines = text.splitlines()
    jobs: dict[str, list[str]] = {}
    current = None
    for line in lines[lines.index("jobs:") + 1:]:
        if line and not line.startswith(" "):
            break
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            current = jobs.setdefault(m.group(1), [])
        elif current is not None:
            current.append(line)
    return jobs


@pytest.fixture(scope="module")
def jobs() -> dict[str, str]:
    return {k: "\n".join(v) for k, v in _jobs(REGENERATE.read_text(encoding="utf-8")).items()}


def _flat(body: str) -> str:
    return re.sub(r"\\\n\s*", "", body)


def test_four_identical_rounds(jobs):
    for kind in ("plan", "shards", "merge"):
        assert f"calibrations-{kind}-5" not in jobs
        bodies = [jobs[f"calibrations-{kind}-{r}"] for r in (1, 2, 3, 4)]
        # Rounds 2..4 are round 2 with its number changed; round 1's plan also starts the run.
        normalized = [re.sub(r"(?<=[-\s])[1234](?=\b)", "R", b) for b in bodies[1:]]
        assert normalized[0] == normalized[1] == normalized[2], kind


def test_a_round_runs_only_after_the_previous_one_merged(jobs):
    assert "needs.plan.outputs.mode == 'calibrations'" in jobs["calibrations-plan-1"]
    for r in (2, 3, 4):
        assert (f"if: ${{{{ !cancelled() && needs.calibrations-merge-{r - 1}.result == 'success' }}}}"
                in jobs[f"calibrations-plan-{r}"])
    for r in (1, 2, 3, 4):
        shards = jobs[f"calibrations-shards-{r}"]
        assert f"needs.calibrations-plan-{r}.outputs.count != '0'" in shards
        assert f"shard: ${{{{ fromJSON(needs.calibrations-plan-{r}.outputs.matrix) }}}}" in shards
        assert f"needs.calibrations-shards-{r}.result == 'success'" in jobs[f"calibrations-merge-{r}"]


def test_each_step_runs_the_script_as_the_tests_do(jobs):
    plan = _flat(jobs["calibrations-plan-2"])
    assert ("python scripts/admission_fix/precision_calibration.py plan --round 2 $eq "
            "--committed results/admission_fix/calibrations --run-evaluations \"$RUNNER_TEMP/rounds\" "
            "--github-output \"$GITHUB_OUTPUT\"") in plan
    shard = _flat(jobs["calibrations-shards-3"])
    assert ('python -u scripts/admission_fix/precision_calibration.py shard --spec "$SPEC" '
            '--out "$RUNNER_TEMP/shard/$ID.json"') in shard
    assert "SPEC: ${{ matrix.shard.spec }}" in shard
    merge = _flat(jobs["calibrations-merge-4"])
    assert ('precision_calibration.py merge --round 4 $eq --shards "$RUNNER_TEMP/shards" '
            '--committed results/admission_fix/calibrations --run-evaluations "$RUNNER_TEMP/rounds" '
            '--out "$RUNNER_TEMP/round-4" --run-id "$GITHUB_RUN_ID"') in merge
    assert "name: calibration-round-4" in merge
    # No test option ever reaches a dispatch.
    for job, body in jobs.items():
        if job.startswith("calibrations-"):
            assert "--test-seed-base" not in body and "--allow-dirty" not in body, job


def test_the_shard_jobs_timeouts_are_the_headers(jobs):
    for r in (1, 2, 3, 4):
        body = jobs[f"calibrations-shards-{r}"]
        assert re.search(r"^    timeout-minutes: 350$", body, flags=re.M)
        assert "timeout-minutes: 330 # inside the job's 350" in body


def test_the_commit_job_commits_what_finalize_names_and_nothing_for_the_equivalence_run(jobs):
    body = jobs["calibrations-commit"]
    flat = _flat(body)
    for r in (1, 2, 3, 4):
        assert f"calibrations-merge-{r}" in body
    assert "if: ${{ !cancelled() && needs.calibrations-plan-1.result == 'success' }}" in body
    assert ("precision_calibration.py finalize --committed results/admission_fix/calibrations "
            "--run-evaluations \"$RUNNER_TEMP/rounds\" --copy-to results/admission_fix/calibrations") in flat
    assert "precision_calibration.py finalize --equivalence" in flat
    assert "set -o pipefail" in body
    assert "FILES: ${{ steps.finalize.outputs.files }}" in body
    assert ("if: ${{ needs.plan.outputs.equivalence != 'true' && steps.finalize.outputs.files != '' }}"
            in body)
    assert body.index("name: calibration-evaluations") < body.index("regenerate-commit.sh")
    assert "git diff --exit-code --stat \"$GITHUB_SHA\" HEAD -- src scripts requirements pyproject.toml" in body


def test_an_equivalence_run_continues_only_from_its_from_run(jobs):
    plan = jobs["calibrations-plan-1"]
    assert "if: ${{ needs.plan.outputs.equivalence == 'true' && inputs.from_run != '' }}" in plan
    assert "name: calibration-evaluations" in plan and "run-id: ${{ inputs.from_run }}" in plan
    assert "name: calibration-round-0" in plan


def test_the_header_describes_the_mode():
    header = REGENERATE.read_text(encoding="utf-8")
    header = header[:header.index("on:\n")]
    assert "#   calibrations" in header
    for phrase in ("four rounds", "256", "results/admission_fix/calibrations/",
                   "src/rhob/v3/precision_calibrations.json", "equivalence", "still the branch tip",
                   "only before C*"):
        assert phrase in header, phrase
    # The from_run paragraph names the calibrations mode's use of it; the commit paragraph says
    # the committed files are set aside from the source check.
    from_run = header[header.index("# `from_run` (replicated"):]
    assert "artifacts=calibrations and `equivalence`" in from_run[:from_run.index("\n#\n")]
    commit = header[header.index("# Each commit job commits only if"):]
    assert "the files the job commits set aside" in commit[:commit.index("\n\n")]


def test_every_calibration_upload_survives_a_re_run(jobs):
    """A re-run attempt uploads under the same name; each calibration upload overwrites."""
    seen = 0
    for job, body in jobs.items():
        if not job.startswith("calibrations-"):
            continue
        for step in body.split("      - ")[1:]:
            if step.startswith("uses: actions/upload-artifact@"):
                assert "overwrite: true" in step, (job, step)
                seen += 1
    assert seen == 1 + 4 + 4 + 1  # round 0, four shard and four merge uploads, the evaluations


def test_an_equivalence_runs_carried_round_markers_are_dropped(jobs):
    plan = jobs["calibrations-plan-1"]
    assert 'rm -f "$RUNNER_TEMP/rounds/ROUND" "$RUNNER_TEMP"/rounds/ROUND-*' in plan
    assert plan.index("rm -f") < plan.index('> "$RUNNER_TEMP/rounds/ROUND"')


# --- regenerate-commit.sh ---------------------------------------------------------------------------


def _git(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                          "-c", "commit.gpgsign=false", *args], cwd=cwd, capture_output=True,
                         text=True, timeout=120, check=True)
    return out.stdout.strip()


def _scratch(tmp_path: Path) -> tuple[Path, Path, str]:
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "work", str(remote))
    clone = tmp_path / "clone"
    _git(tmp_path, "clone", "-q", str(remote), str(clone))
    _git(clone, "checkout", "-q", "-b", "work")
    (clone / "src" / "rhob" / "v3").mkdir(parents=True)
    (clone / "src" / "rhob" / "v3" / "family.py").write_text("x = 1\n")
    (clone / "scripts").mkdir()
    (clone / "scripts" / "s.py").write_text("y = 1\n")
    _git(clone, "add", "-A")
    _git(clone, "commit", "-q", "-m", "the run's commit")
    _git(clone, "push", "-q", "origin", "work")
    return remote, clone, _git(clone, "rev-parse", "HEAD")


def _commit_script(clone: Path, sha: str, files: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "BRANCH": "work", "RUN_URL": "https://example.invalid/run/1", "FILES": files,
           "WHAT": "the precision-rule calibrations", "GITHUB_SHA": sha,
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_COMMITTER_NAME": "t",
           "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_EMAIL": "t@example.com"}
    return subprocess.run(["bash", str(COMMIT_SCRIPT)], cwd=clone, env=env, capture_output=True,
                          text=True, timeout=300)


def _artifacts(clone: Path) -> str:
    (clone / "results" / "admission_fix" / "calibrations" / "f" / "0.8").mkdir(parents=True)
    (clone / "results" / "admission_fix" / "calibrations" / "f" / "0.8" / "0.json.gz").write_bytes(b"x")
    (clone / "src" / "rhob" / "v3" / "precision_calibrations.json").write_text("{}\n")
    return "results/admission_fix/calibrations src/rhob/v3/precision_calibrations.json"


def test_the_commit_script_sets_aside_the_calibrations_file_it_commits(tmp_path):
    remote, clone, sha = _scratch(tmp_path)
    proc = _commit_script(clone, sha, _artifacts(clone))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    shown = _git(tmp_path, "--git-dir", str(remote), "show", "--stat", "--format=%s", "work")
    assert "src/rhob/v3/precision_calibrations.json" in shown and "0.json.gz" in shown


def test_the_commit_script_still_refuses_any_other_source_change(tmp_path):
    remote, clone, sha = _scratch(tmp_path)
    # Someone else changes a source file on the branch during the run.
    other = tmp_path / "other"
    _git(tmp_path, "clone", "-q", "-b", "work", str(remote), str(other))
    (other / "src" / "rhob" / "v3" / "family.py").write_text("x = 2\n")
    _git(other, "commit", "-q", "-am", "a source change")
    _git(other, "push", "-q", "origin", "work")
    proc = _commit_script(clone, sha, _artifacts(clone))
    assert proc.returncode != 0
    assert "sources on work changed" in proc.stdout + proc.stderr


@pytest.mark.parametrize("frozen", ["admission/frozen_source.json", "results/v6/frozen_source.json"])
def test_the_commit_script_never_commits_a_src_artifact_once_c_star_is_frozen(tmp_path, frozen):
    """From C* (a frozen file, v5's or v6's) until step (5) ends no commit touches a drawing
    source: the calibrations file is refused, even when the frozen file landed during the run;
    evaluations under results/ alone are still committed."""
    remote, clone, sha = _scratch(tmp_path)
    other = tmp_path / "other"
    _git(tmp_path, "clone", "-q", "-b", "work", str(remote), str(other))
    (other / frozen).parent.mkdir(parents=True, exist_ok=True)
    (other / frozen).write_text("{}\n")
    _git(other, "add", "-A")
    _git(other, "commit", "-q", "-m", "C* frozen")
    _git(other, "push", "-q", "origin", "work")
    proc = _commit_script(clone, sha, _artifacts(clone))
    assert proc.returncode != 0
    assert f"{frozen} is on work" in proc.stdout + proc.stderr
    # The same run's evaluations alone are not a drawing source.
    _git(clone, "reset", "-q", "--hard", sha)
    _artifacts(clone)
    (clone / "src" / "rhob" / "v3" / "precision_calibrations.json").unlink()
    proc = _commit_script(clone, sha, "results/admission_fix/calibrations")
    assert proc.returncode == 0, proc.stdout + proc.stderr
