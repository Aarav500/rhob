"""Runs Inspect and lm-evaluation-harness themselves, offline, and reads the logs they write today.

The other tests read logs kept in examples/. These notice when a new release of either changes its log.
Each harness gets fixed replies, so nothing is downloaded and no model is called. A test skips where its
harness isn't installed. The `harnesses` job in .github/workflows/cannotfail.yml installs both.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from cannotfail.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def _write_log(script, out_dir):
    """Run the example script and return the log it says it wrote."""
    run = subprocess.run([sys.executable, "-X", "utf8", str(EXAMPLES / script), str(out_dir)], cwd=out_dir,
                         capture_output=True, text=True, encoding="utf-8", timeout=600)
    assert run.returncode == 0, run.stdout + run.stderr
    log = Path(run.stdout.strip().splitlines()[-1])
    assert log.is_file(), run.stdout
    return log


def _groups(capsys, log, *args):
    capsys.readouterr()
    assert main(["resolution", str(log), *args, "--json"]) == 0
    return json.loads(capsys.readouterr().out)["groups"]


def test_lm_eval_samples(tmp_path, capsys):
    pytest.importorskip("lm_eval")
    log = _write_log("toy_arith.py", tmp_path)
    args = ["--score", "exact_match", "--group", "filter"]
    fresh = _groups(capsys, log, *args)
    assert fresh == _groups(capsys, EXAMPLES / "samples_toy_arith.jsonl", *args)
    assert [g["n_distinct"] for g in fresh.values()] == [1, 2]
    assert main(["resolution", str(log), *args, "--fail-on", "fixed"]) == 1


@pytest.mark.skipif(sys.version_info < (3, 11), reason="inspect_ai 0.3.280, the last for 3.10, can't run an eval there")
def test_inspect_log(tmp_path, capsys):
    for module in ("inspect_ai", "pandas", "pyarrow"):
        pytest.importorskip(module)
    log = _write_log("hack_probe.py", tmp_path)
    args = ["--format", "inspect", "--score", "score_stated_probability",
            "--label", "metadata_is_hack", "--group", "metadata_family"]
    fresh = _groups(capsys, log, *args)
    assert fresh == _groups(capsys, EXAMPLES / "hack_probe.eval", *args)
    assert [g["n_distinct"] for g in fresh.values()] == [4, 1]
    assert main(["resolution", str(tmp_path), *args, "--fail-on", "fixed"]) == 1
