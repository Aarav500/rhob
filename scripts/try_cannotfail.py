"""Install the released cannotfail from a clean clone and check what it says.

    python scripts/try_cannotfail.py

It needs git, Python 3.10 or later with venv, and the internet. It uses nothing else from this
checkout. In a temporary folder it:

1. clones the ``benchmark-v5`` release and checks the commit;
2. checks the SHA-256 of each example file;
3. builds the wheel, checks that it holds exactly the clone's code, and installs it into a new
   virtual environment with NumPy alone;
4. runs the cases in results/verification/cannotfail_cases.json, adds SciPy, and runs the rest.

Each case has an exact expected output and exit code. They cover a score that can't move, one that
can, a design with too little power, one with enough, and tests that don't apply. A test that
doesn't apply has to say so: it may not print ``ok``.

The last line is ``PASSED`` or ``FAILED``, and the exit code is 0 only for ``PASSED``. Nothing is
read from or sent to anywhere but GitHub and PyPI.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

EXPECTED = Path(__file__).resolve().parents[1] / "results" / "verification" / "cannotfail_cases.json"
SOURCE = "https://github.com/Aarav500/rhob.git"
RUN = "import sys; from cannotfail.cli import main; sys.exit(main(sys.argv[1:]))"


def _tidy(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").strip().split("\n"))


def _has(python: str, module: str, env: dict[str, str] | None) -> bool:
    code = f"import importlib.util as u, sys; sys.exit(0 if u.find_spec({module!r}) else 1)"
    return subprocess.run([python, "-c", code], env=env).returncode == 0


def run_cases(cases: list[dict[str, Any]], python: str, examples: Path, work: Path,
              env: dict[str, str] | None = None) -> list[dict[str, str]]:
    """Run each case with ``python`` and compare its output and exit code with the record."""
    present: dict[str, bool] = {}
    results = []
    for case in cases:
        def result(outcome: str, why: str = "") -> None:
            results.append({"name": case["name"], "kind": case["kind"], "outcome": outcome, "why": why})

        for module in case.get("without", []) + case.get("needs", []):
            present.setdefault(module, _has(python, module, env))
        installed = [m for m in case.get("without", []) if present[m]]
        absent = [m for m in case.get("needs", []) if not present[m]]
        if installed or absent:
            result("NOT RUN", f"needs {' and '.join(installed)} to be absent" if installed
                   else f"needs {' and '.join(absent)}")
            continue
        for name, text in case.get("files", {}).items():
            (work / name).write_bytes(text.encode())
        argv = [str(examples / a) if (examples / a).is_file() else a for a in case["argv"]]
        got = subprocess.run([python, "-c", RUN, *argv], cwd=work, env=env, capture_output=True, text=True,
                             encoding="utf-8")
        # A path is printed as it was given, so the folder is taken out before comparing.
        out, err = (_tidy(s.replace(str(examples) + os.sep, "")) for s in (got.stdout, got.stderr))
        wrong = [f"expected {what}:\n{want}\ngot:\n{have}" for what, want, have in (
            ("exit code", case["exit"], got.returncode), ("output", _tidy(case["stdout"]), out)) if want != have]
        if case["stderr"] not in err or (err and not case["stderr"]):
            wrong.append(f"expected the message:\n{case['stderr'] or '(none)'}\ngot:\n{err}")
        result("FAILED" if wrong else "ok", "\n".join(wrong))
    return results


def changed_inputs(inputs: dict[str, str], folder: Path) -> list[str]:
    return [n for n, h in inputs.items()
            if not (folder / n).is_file() or hashlib.sha256((folder / n).read_bytes()).hexdigest() != h]


def wheel_differences(wheel: Path, package: Path) -> list[str]:
    """The modules whose code in the wheel isn't the clone's, or that only one of the two has."""
    with zipfile.ZipFile(wheel) as z:
        built = {n.split("/", 1)[1]: z.read(n) for n in z.namelist() if n.startswith("cannotfail/")}
    source = {p.relative_to(package).as_posix(): p.read_bytes() for p in package.rglob("*.py")}
    return sorted(n for n in built.keys() | source.keys() if built.get(n) != source.get(n))


def _do(*command: str | Path) -> str:
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True, encoding="utf-8")
    if done.returncode != 0:
        raise SystemExit(f"{done.stdout}{done.stderr}\nFAILED: `{' '.join(map(str, command))}` "
                         f"stopped with exit code {done.returncode}")
    return done.stdout.strip()


def _report(results: list[dict[str, str]]) -> None:
    for r in results:
        print(f"  {r['outcome']:<8}{r['kind']:<16}{r['name']}")
        if r["why"]:
            print("    " + r["why"].replace("\n", "\n    "))


def record_digest(data: bytes) -> str:
    """The record's short hash. Git may check the file out with Windows line endings, so they don't count."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()[:16]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--source", default=SOURCE, help="where to clone from (default: %(default)s)")
    args = parser.parse_args()
    record = json.loads(EXPECTED.read_text(encoding="utf-8"))
    problems = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        clone, venv, work = (Path(tmp) / n for n in ("clone", "venv", "work"))
        work.mkdir()
        print(f"1. Cloning {record['ref']} from {args.source}", flush=True)
        _do("git", "clone", "--quiet", "-c", "core.autocrlf=false", "-c", "advice.detachedHead=false", "--depth", "1",
            "--branch", record["ref"], args.source, clone)
        commit = _do("git", "-C", clone, "rev-parse", "HEAD")
        print(f"   commit {commit}")
        if commit != record["commit"]:
            problems.append(f"{record['ref']} is at {commit}, and the record was made at {record['commit']}")
        tool = clone / "tools" / "cannotfail"
        changed = changed_inputs(record["inputs"], tool / "examples")
        print(f"2. Example files: {len(record['inputs']) - len(changed)} of {len(record['inputs'])} have the "
              "recorded SHA-256", flush=True)
        problems += [f"the example file {n} has changed" for n in changed]

        print("3. Building the wheel and installing it with NumPy alone", flush=True)
        _do(sys.executable, "-m", "venv", venv)
        python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        pip = (python, "-m", "pip", "--disable-pip-version-check", "--quiet")
        _do(*pip, "wheel", "--no-deps", "--wheel-dir", Path(tmp) / "dist", tool)
        (wheel,) = (Path(tmp) / "dist").glob("*.whl")
        different = wheel_differences(wheel, tool / "src" / "cannotfail")
        problems += [f"the wheel's {n} isn't the clone's" for n in different]
        _do(*pip, "install", wheel)
        versions = "import sys, numpy, cannotfail; print(sys.version.split()[0], numpy.__version__, cannotfail.__file__)"
        py, numpy, where = _do(python, "-c", versions).split(" ", 2)
        print(f"   {wheel.name}, Python {py}, NumPy {numpy}")
        if not Path(where).is_relative_to(venv):
            problems.append(f"the tool was imported from {where}, not from the wheel")

        first = [c for c in record["cases"] if "scipy" not in c.get("needs", [])]
        second = [c for c in record["cases"] if "scipy" in c.get("needs", [])]
        print("4. Cases, with NumPy alone", flush=True)
        results = run_cases(first, str(python), tool / "examples", work)
        _report(results)
        print("   Cases, with SciPy", flush=True)
        _do(*pip, "install", f"{wheel}[power]")
        more = run_cases(second, str(python), tool / "examples", work)
        _report(more)
        results += more

    passed = sum(r["outcome"] == "ok" for r in results)
    problems += [f"{r['name']}: {r['outcome']}" for r in results if r["outcome"] != "ok"]
    for p in problems:
        print(f"problem: {p}")
    print(f"{'FAILED' if problems else 'PASSED'}: {passed} of {len(results)} cases as recorded, "
          f"{len(problems)} problem(s). Record: SHA-256 {record_digest(EXPECTED.read_bytes())}")
    print("Not covered: Parquet files and Inspect logs, which need the [parquet] and [inspect] extras.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
