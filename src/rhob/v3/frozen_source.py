"""The drawing sources, their digest, and ``admission/frozen_source.json`` (ADMISSION_FIX_PREREG §8).

What a drawn value depends on is three things (docs/ADMISSION_FIX_PREREG.md, section 8,
"Drawing sources"): files (:data:`DRAWING_SOURCE_PATHS`); the numerics environment the
draws run in (the workflow-level ``env:`` of ``.github/workflows/regenerate.yml`` and the
numerics variables in the key of ``.github/actions/calibration-cache/action.yml``); and
the drawing arguments, the command line of every governed drawing step
(:data:`ARGUMENT_TABLE`). The pins and the arguments change drawn values without any file
of the first list changing, so they are drawing sources too.

**The drawing-source digest** of a commit is SHA-256 over the bytes of
``git ls-tree -r <commit> -- <drawing-source paths>``, followed by a line ``numerics``,
one line ``NAME=VALUE`` for each entry of ``regenerate.yml``'s workflow-level ``env:`` in
file order, a line ``cache-key-names``, the action's variable names space-separated in its
order, a line ``arguments``, and one line per row of the argument table in its order,
``<step>\\t<command>``, as ``admission/frozen_source.json`` writes the row. Each line ends
with ``\\n``. Every part is read from the commit itself (``git show``), the argument table
from that commit's copy of this module, so two commits can be compared without checking
either out.

``admission/frozen_source.json`` is committed after the candidate C* passes its dry run
(step 4a), in a commit that touches nothing else; it is not created by anything here
except on request (``scripts/frozen_source.py write``). It holds C*'s commit, the digest,
the drawing-source paths, the pins, the cache-key names and the argument table in clear,
and the attempt (1, 2 or 3 of section 8's failure rule) whose bases may be drawn at it.

``scripts/admission_ledger.py --governed`` and ``scripts/measure_difficulty_calibration.py
--governed`` call :func:`governed_refusals` before drawing anything: a clean tree, the
digest of ``HEAD`` equal to the frozen one, the process's numerics environment equal to
the frozen pins (every name and value), numpy's enabled dispatch targets exactly
``["X86_V3"]``, the base one of the frozen attempt's, and the script's own command line
equal to its row of the table (output paths set aside). Before the file exists the check
cannot pass, so no governed cell can be computed from code that can still change.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]

#: Section 8's first kind of drawing source: files. ``scripts/admission_fix/
#: precision_calibration.py`` is listed before it exists; ``git ls-tree`` lists nothing
#: for a path that is absent, so its arrival changes the digest as any edit would.
DRAWING_SOURCE_PATHS: tuple[str, ...] = (
    "src",
    "requirements",
    "pyproject.toml",
    "external/hvta",
    "scripts/admission_ledger.py",
    "scripts/v5_leaderboard_and_transfer.py",
    "scripts/replicate_leaderboard.py",
    "scripts/cross_family_transfer.py",
    "scripts/measure_sign_randomization.py",
    "scripts/measure_difficulty_calibration.py",
    "scripts/admission_fix/precision_calibration.py",
)

REGENERATE_WORKFLOW = ".github/workflows/regenerate.yml"
CACHE_ACTION = ".github/actions/calibration-cache/action.yml"
FROZEN_SOURCE = "admission/frozen_source.json"
SCHEMA = "rhob.frozen_source/1"

#: Section 8's argument table: the command line of every governed drawing step, as
#: ``(step, command)``. ``<out>`` is an output path, set aside when compared; ``<family>``
#: and ``<d>`` a cell, ``<base>`` one of the frozen attempt's governed bases (its ledger
#: base or one of its five replicate bases), ``<ledger-base>`` the frozen attempt's ledger
#: base (``B_LEDGER`` at attempt 1), ``<r>`` a draw's id, 0 to 19. Default values are not
#: listed: they live in the scripts, which are drawing sources.
ARGUMENT_TABLE: tuple[tuple[str, str], ...] = (
    ("ledger-shard",
     "scripts/admission_ledger.py --families <family> --difficulties <d> --gate-base <base> "
     "--governed --out-dir <out>"),
    ("board",
     "scripts/v5_leaderboard_and_transfer.py --out <out> --cells-out <out>"),
    ("draw",
     "scripts/replicate_leaderboard.py --replicate-id <r> --out-dir <out>"),
    ("transfer",
     "scripts/cross_family_transfer.py --n-seeds-train 10 --n-seeds-test 20 --n-trials 5 "
     "--out <out>"),
    ("sign-randomization",
     "scripts/measure_sign_randomization.py ci --out-json <out> --out-md <out> "
     "--work-dir <out>"),
    ("difficulty-calibration",
     "scripts/measure_difficulty_calibration.py --gate-base <ledger-base> --governed "
     "--out-dir <out>"),
)

#: What numpy must report as its enabled dispatch targets under the seventh pin.
NUMPY_DISPATCH = ["X86_V3"]

_PLACEHOLDER = re.compile(r"^<([a-z-]+)>$")


class FrozenSourceError(ValueError):
    """``admission/frozen_source.json`` is missing, malformed, or disagrees with a commit."""


# --------------------------------------------------------------------------------------
# Reading the parts of a commit
# --------------------------------------------------------------------------------------


def _git(root: Path, *args: str) -> bytes:
    out = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=120)
    if out.returncode != 0:
        raise FrozenSourceError(
            f"git {' '.join(args)} failed: {out.stderr.decode(errors='replace').strip()}"
        )
    return out.stdout


def resolve_commit(commit: str = "HEAD", root: Path = REPO_ROOT) -> str:
    """The full SHA of ``commit``."""
    return _git(root, "rev-parse", "--verify", f"{commit}^{{commit}}").decode().strip()


def _show(commit: str, path: str, root: Path) -> str:
    return _git(root, "show", f"{commit}:{path}").decode("utf-8")


def ls_tree(commit: str, root: Path = REPO_ROOT,
            paths: Sequence[str] = DRAWING_SOURCE_PATHS) -> bytes:
    """``git ls-tree -r <commit> -- <paths>``, byte for byte."""
    return _git(root, "ls-tree", "-r", commit, "--", *paths)


def workflow_env(text: str) -> list[tuple[str, str]]:
    """The workflow-level ``env:`` of a workflow file, in file order.

    Read as ``tests/test_numerics_pins.py`` reads it: the unindented ``env:`` line and the
    two-space keys under it, values with surrounding quotes stripped.
    """
    lines = text.splitlines()
    if "env:" not in lines:
        raise FrozenSourceError("the workflow has no workflow-level env:")
    env: list[tuple[str, str]] = []
    for line in lines[lines.index("env:") + 1:]:
        if line and not line.startswith(" "):
            break
        m = re.match(r"^  ([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$", line)
        if m:
            env.append((m.group(1), m.group(2).strip('"').strip("'")))
    return env


def cache_key_names(text: str) -> list[str]:
    """The numerics variables the calibration-cache action's key loops over, in order."""
    match = re.search(r"for v in (.*?); do", text, flags=re.S)
    if not match:
        raise FrozenSourceError("the action no longer lists its numerics variables in a for loop")
    return match.group(1).replace("\\", " ").split()


def argument_table_in(text: str) -> list[tuple[str, str]]:
    """``ARGUMENT_TABLE`` as a copy of this module's source assigns it (no code is run)."""
    for node in ast.parse(text).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == "ARGUMENT_TABLE" for t in targets):
                value = ast.literal_eval(node.value)
                return [(str(step), str(command)) for step, command in value]
    raise FrozenSourceError("no ARGUMENT_TABLE in src/rhob/v3/frozen_source.py")


_THIS_MODULE = "src/rhob/v3/frozen_source.py"


def digest_parts(commit: str = "HEAD", root: Path = REPO_ROOT) -> dict[str, Any]:
    """Every part of the digest of ``commit``, each read from the commit itself."""
    sha = resolve_commit(commit, root)
    return {
        "commit": sha,
        "ls_tree": ls_tree(sha, root),
        "numerics": workflow_env(_show(sha, REGENERATE_WORKFLOW, root)),
        "cache_key_names": cache_key_names(_show(sha, CACHE_ACTION, root)),
        "arguments": argument_table_in(_show(sha, _THIS_MODULE, root)),
    }


def row_line(step: str, command: str) -> str:
    """One row of the argument table as the digest and ``frozen_source.json`` write it."""
    return f"{step}\t{command}"


def digest_text(parts: Mapping[str, Any]) -> str:
    """The lines that follow the ``ls-tree`` bytes in the digest's input."""
    lines = ["numerics"]
    lines += [f"{name}={value}" for name, value in parts["numerics"]]
    lines += ["cache-key-names", " ".join(parts["cache_key_names"]), "arguments"]
    lines += [row_line(step, command) for step, command in parts["arguments"]]
    return "".join(line + "\n" for line in lines)


def digest_of_parts(parts: Mapping[str, Any]) -> str:
    h = hashlib.sha256()
    h.update(parts["ls_tree"])
    h.update(digest_text(parts).encode("utf-8"))
    return h.hexdigest()


def drawing_source_digest(commit: str = "HEAD", root: Path = REPO_ROOT) -> str:
    """The drawing-source digest of ``commit`` (section 8)."""
    return digest_of_parts(digest_parts(commit, root))


# --------------------------------------------------------------------------------------
# admission/frozen_source.json
# --------------------------------------------------------------------------------------


def frozen_payload(commit: str = "HEAD", attempt: int = 1,
                   root: Path = REPO_ROOT) -> dict[str, Any]:
    """The content of ``admission/frozen_source.json`` for ``commit`` (C*) at ``attempt``."""
    if attempt not in (1, 2, 3):
        raise FrozenSourceError(f"attempt is 1, 2 or 3 (section 8's failure rule), got {attempt}")
    parts = digest_parts(commit, root)
    return {
        "schema": SCHEMA,
        "attempt": int(attempt),
        "commit": parts["commit"],
        "digest": digest_of_parts(parts),
        "digest_definition": (
            "SHA-256 over the bytes of `git ls-tree -r <commit> -- <drawing_source_paths>`, "
            "then the lines `numerics`, NAME=VALUE per entry of regenerate.yml's "
            "workflow-level env: in file order, `cache-key-names`, the calibration-cache "
            "action's key variables space-separated, `arguments`, and `<step>\\t<command>` "
            "per row of `arguments`; each line ends with a newline "
            "(docs/ADMISSION_FIX_PREREG.md, section 8; src/rhob/v3/frozen_source.py)"
        ),
        "drawing_source_paths": list(DRAWING_SOURCE_PATHS),
        "numerics": {name: value for name, value in parts["numerics"]},
        "cache_key_names": list(parts["cache_key_names"]),
        "arguments": [{"step": s, "command": c} for s, c in parts["arguments"]],
    }


def load_frozen(path: Path) -> dict[str, Any]:
    """Read and validate ``admission/frozen_source.json``'s format; raise if it is wrong."""
    if not path.exists():
        raise FrozenSourceError(
            f"no {FROZEN_SOURCE}: it is committed after the candidate C* passes its dry run "
            "(docs/ADMISSION_FIX_PREREG.md, section 8, step 4a), and no governed cell can be "
            "computed before it exists"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise FrozenSourceError(f"{path}: not JSON ({exc})") from exc
    problems = []
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise FrozenSourceError(f"{path}: schema is not {SCHEMA!r}")
    if data.get("attempt") not in (1, 2, 3) or isinstance(data.get("attempt"), bool):
        problems.append(f"attempt {data.get('attempt')!r} is not 1, 2 or 3")
    if not re.fullmatch(r"[0-9a-f]{40}", str(data.get("commit", ""))):
        problems.append(f"commit {data.get('commit')!r} is not a full SHA")
    if not re.fullmatch(r"[0-9a-f]{64}", str(data.get("digest", ""))):
        problems.append(f"digest {data.get('digest')!r} is not a SHA-256")
    if data.get("drawing_source_paths") != list(DRAWING_SOURCE_PATHS):
        problems.append("drawing_source_paths are not section 8's")
    numerics = data.get("numerics")
    if not isinstance(numerics, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in numerics.items()
    ):
        problems.append("numerics is not a NAME -> VALUE mapping")
    names = data.get("cache_key_names")
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        problems.append("cache_key_names is not a list of names")
    rows = data.get("arguments")
    if not isinstance(rows, list) or not all(
        isinstance(r, dict) and set(r) == {"step", "command"} for r in rows
    ) or [r["step"] for r in rows] != [s for s, _ in ARGUMENT_TABLE]:
        problems.append("arguments is not the argument table's rows, in order")
    if problems:
        raise FrozenSourceError(f"{path}: " + "; ".join(problems))
    return data


def frozen_parts(data: Mapping[str, Any]) -> dict[str, Any]:
    """The in-clear parts of a frozen file, in the shape :func:`digest_text` reads."""
    return {
        "numerics": list(data["numerics"].items()),
        "cache_key_names": list(data["cache_key_names"]),
        "arguments": [(r["step"], r["command"]) for r in data["arguments"]],
    }


def check_frozen(path: Path, root: Path = REPO_ROOT) -> dict[str, Any]:
    """The file's digest and in-clear parts are those of its own commit; return the file."""
    data = load_frozen(path)
    parts = digest_parts(data["commit"], root)
    problems = []
    if digest_of_parts(parts) != data["digest"]:
        problems.append(f"its digest is not commit {data['commit'][:12]}'s")
    clear = frozen_parts(data)
    for key in ("numerics", "cache_key_names", "arguments"):
        if [tuple(x) if isinstance(x, (list, tuple)) else x for x in clear[key]] != [
            tuple(x) if isinstance(x, (list, tuple)) else x for x in parts[key]
        ]:
            problems.append(f"its {key} are not commit {data['commit'][:12]}'s")
    if problems:
        raise FrozenSourceError(f"{path}: " + "; ".join(problems))
    return data


# --------------------------------------------------------------------------------------
# Command lines against the argument table
# --------------------------------------------------------------------------------------


def _normalize_script(token: str, root: Path) -> str:
    path = Path(token)
    if path.is_absolute():
        try:
            path = path.resolve().relative_to(root.resolve())
        except ValueError:
            return token
    return os.path.normpath(str(path)).replace(os.sep, "/")


def match_command(argv: Sequence[str], command: str,
                  root: Path = REPO_ROOT) -> tuple[dict[str, list[str]] | None, str]:
    """Match ``argv`` (``sys.argv`` as provenance records it) against one table row.

    Returns ``(bindings, "")`` on a match, each placeholder name bound to the tokens it
    matched in order, or ``(None, reason)``. Literal tokens must be equal and in the same
    places, so a reordered, added or missing flag does not match; ``argv[0]`` is compared
    as a repository-relative path. Placeholder values are checked by the caller.
    """
    template = command.split()
    got = [str(a) for a in argv]
    if not got:
        return None, "empty command line"
    got = [_normalize_script(got[0], root), *got[1:]]
    if len(got) != len(template):
        return None, f"{len(got)} tokens where the table's row has {len(template)}"
    bindings: dict[str, list[str]] = {}
    for i, (want, have) in enumerate(zip(template, got)):
        m = _PLACEHOLDER.match(want)
        if m:
            if not have or (have.startswith("--") and m.group(1) != "out"):
                return None, f"token {i} ({have!r}) cannot be {want}"
            bindings.setdefault(m.group(1), []).append(have)
        elif want != have:
            return None, f"token {i} is {have!r}, the table's row has {want!r}"
    return bindings, ""


def _as_int(token: str) -> int | None:
    return int(token) if re.fullmatch(r"[0-9]+", token) else None


def check_argv(argv: Sequence[str], step: str, rows: Sequence[tuple[str, str]],
               attempt: int, *, base: int | None = None,
               root: Path = REPO_ROOT) -> list[str]:
    """Why ``argv`` is not ``step``'s row of the table at ``attempt``; ``[]`` when it is.

    Output paths (``<out>``) are set aside. ``<base>`` must be one of the attempt's governed
    bases, ``<ledger-base>`` its ledger base, and either must equal ``base`` when given;
    ``<r>`` a draw id 0..19; ``<d>`` a number.
    """
    from rhob.v3.gate_seeds import ATTEMPTS

    table = dict(rows)
    if step not in table:
        return [f"no row {step!r} in the argument table"]
    bindings, reason = match_command(argv, table[step], root)
    if bindings is None:
        return [f"the command line {' '.join(map(str, argv))!r} is not the argument table's "
                f"{step!r} row ({table[step]!r}): {reason}"]
    problems = []
    bases = ATTEMPTS[attempt]
    governed = {int(bases["ledger"]), *(int(b) for b in bases["confirm"])}  # type: ignore[union-attr]
    for name, values in bindings.items():
        for value in values:
            if name in ("base", "ledger-base"):
                as_int = _as_int(value)
                allowed = governed if name == "base" else {int(bases["ledger"])}  # type: ignore[call-overload]
                if as_int is None or as_int not in allowed:
                    problems.append(f"<{name}> {value!r} is not one of attempt {attempt}'s "
                                    f"{sorted(allowed)}")
                elif base is not None and as_int != int(base):
                    problems.append(f"<{name}> {value} is not this run's base {base}")
            elif name == "r":
                as_int = _as_int(value)
                if as_int is None or not 0 <= as_int <= 19:
                    problems.append(f"<r> {value!r} is not a draw id 0..19")
            elif name == "d":
                try:
                    float(value)
                except ValueError:
                    problems.append(f"<d> {value!r} is not a difficulty")
    return problems


# --------------------------------------------------------------------------------------
# --governed
# --------------------------------------------------------------------------------------


def governed_refusals(
    argv: Sequence[str],
    step: str,
    base: int,
    *,
    root: Path = REPO_ROOT,
    frozen_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
    numpy_targets: list[str] | None | object = ...,
) -> list[str]:
    """Every reason a ``--governed`` run of ``step`` at ``base`` may not draw; ``[]`` if none.

    ``environ`` defaults to ``os.environ`` and ``numpy_targets`` to this process's
    :func:`rhob.v3.provenance.numpy_dispatch`; tests pass both.
    """
    from rhob.v3.provenance import numpy_dispatch

    environ = os.environ if environ is None else environ
    if numpy_targets is ...:
        numpy_targets = numpy_dispatch()
    frozen_path = root / FROZEN_SOURCE if frozen_path is None else frozen_path
    try:
        frozen = load_frozen(frozen_path)
    except FrozenSourceError as exc:
        return [str(exc)]
    problems: list[str] = []

    try:
        status = _git(root, "status", "--porcelain").decode("utf-8", errors="replace")
    except FrozenSourceError as exc:
        return [f"cannot read the tree's state: {exc}"]
    if status.strip():
        dirty = [line[3:] for line in status.splitlines() if len(line) > 3]
        problems.append(f"the tree is not clean ({len(dirty)} paths, e.g. {dirty[:3]})")
    try:
        here = drawing_source_digest("HEAD", root)
    except FrozenSourceError as exc:
        problems.append(f"cannot compute the drawing-source digest: {exc}")
    else:
        if here != frozen["digest"]:
            problems.append(
                f"the drawing-source digest of HEAD ({here[:16]}...) is not "
                f"{FROZEN_SOURCE}'s ({frozen['digest'][:16]}..., commit "
                f"{frozen['commit'][:12]})"
            )
    for name, value in frozen["numerics"].items():
        if environ.get(name) != value:
            problems.append(f"{name} is {environ.get(name)!r} in this process, the frozen pin "
                            f"is {value!r}")
    if numpy_targets != NUMPY_DISPATCH:
        problems.append(f"numpy enabled {numpy_targets!r} as its dispatch targets, not "
                        f"{NUMPY_DISPATCH!r}")
    rows = [(r["step"], r["command"]) for r in frozen["arguments"]]
    problems += check_argv(argv, step, rows, int(frozen["attempt"]), base=base, root=root)
    return problems
