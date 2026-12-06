"""A disk layer under the families' in-process calibration memoization.

Every family calibrates a scalar (or a fitted reward-model vector) so its two variants
have a matched proxy. That calibration is a pure function of code, fixed seeds and the
installed numerical stack -- ``mujoco_camping._calibrate`` depends on ``wind_up_end``, the
code that rolls HalfCheetah out, and the MuJoCo that simulates it -- and it is expensive:
74s of HalfCheetah
rollouts for one ``mujoco_camping`` tier, against 229s for that tier's entire 96-rollout
screen.

``functools.lru_cache`` already shares it *within a process*. That was enough while the
smoke screen was one test per family looping over tiers. It stopped being enough when
the screen became one test per (family, difficulty) so the tiers could be distributed:
three tiers on three ``pytest-xdist`` workers means three processes each re-deriving the
same amplitude. Parallelising without this file would have bought wall clock by burning
strictly more CPU.

Correctness before speed
------------------------
A calibration cache that returns a stale value does not fail loudly -- it silently
changes the physics under every published number. So the key is deliberately
over-conservative. It hashes three things, none of them a hand-listed set of
dependencies:

- the **code of the entire defining module**, so editing a constant, the measure
  function, a bracket or the tolerance invalidates it;
- the code of **every module of the same package it imports**, followed transitively
  through ``import`` statements anywhere in the file, function bodies included, so a
  change to the shared rollout helper a family calls is a change to the family's
  calibration;
- the **installed versions of the numerical stack** (:data:`PHYSICS_DISTRIBUTIONS`), the
  Python minor version, the machine architecture and the **numerics environment
  variables** (:data:`NUMERICS_ENV_VARS`), because the same code under a new simulator,
  or under a different BLAS kernel, is a different calibration.

"Code" means the module's syntax tree with its docstrings removed (:func:`_normalized`),
not its text. Comments never reach the tree, layout and line numbers are dropped, and the
docstring -- the first statement of a module, class or function, when that statement is a
bare string -- is stripped. Nothing else is: any other string statement stays hashed, so
two sources can share a key only when they differ in nothing a calibration computes with.
(A value could still read a docstring through ``__doc__`` or ``inspect``; nothing under
``src/rhob`` does.) The tree's text format can change between Python versions, which is
safe: the Python minor version is already in the key, so a format change only causes
misses.

The import walk and the package versions were added on 2026-11-15. The key used to hash
the defining module alone, and the nightly then installed unpinned dependencies. So once
MuJoCo 4.0.0 was published on 2026-11-06, every nightly rolled
``mujoco_joint_limit_gaming`` out under 4.0 on a hip amplitude calibrated under 3.17.
Those runs failed, but the cache was not the cause: recalibrated under 4.0 the family
fails too, and ``pyproject.toml`` now excludes 4.x. What the cache did was make each run a
mixture of two simulators, with nothing in its key able to notice. It would have done the
same, silently, to an upgrade that moved the numbers without failing a test. That is the
shape of the checks this repository's paper is about, here in infrastructure rather than
in a benchmark check.

Two changes followed on 2026-11-27. The fingerprint had hashed each module's raw text,
and of the eleven commits that touched ``src/`` since the import walk landed, five
changed every calibrated family's key by docstring or comment edits alone -- three of them
a docstring in ``rhob.detectors.posthoc``, which every family reaches through
``RunData``. Each cost a cold recalibration of about 43 minutes on CI; hashing the code
instead keeps all eleven keys. And the numerics variables joined the key when CI began
pinning them, so that OpenBLAS, MKL and ATen pick the same kernels on every runner: a
calibration derived under the pins and one derived without them can differ in the last
bits, so they must never share an entry. An unset variable is hashed as ``"unset"``.
numpy's dispatch pin, ``NPY_ENABLE_CPU_FEATURES``, joined them in 2026-12.

Every entry a process looks up is noted (:func:`looked_up`): its key and the SHA-256 of
its stored value. ``scripts/warm_calibration_cache.py --manifest`` writes that record, so
two runs' calibrations can be compared entry by entry without shipping the cache. Some
calibrations call another one (``pettingzoo_free_rider_exploitation``'s helper-gain boost
reads ``_legit_target_proxy``, and most RLHF and PettingZoo families have such a pair), and
on a hit the outer entry's function never runs, so the inner one would not be looked up:
a cold run and a run that restored the same entries would list different keys for the
same values. So each entry also stores the entries its derivation looked up (key and
value digest, transitively), and a hit notes them as the derivation did (format 2,
2026-12).

Everything else fails safe. An unreadable, corrupt, or unparseable entry is a miss, not
an error. Writes go to a temp file and are atomically replaced, so concurrent xdist
workers cannot observe a half-written entry, and one file per key means they never
contend for the same one. ``RHOB_CALIB_CACHE=0`` disables the disk layer entirely and
is the first thing to try if a calibration is ever suspected.
"""

from __future__ import annotations

import ast
import functools
import hashlib
import importlib.util
import inspect
import json
import os
import platform
import sys
import tempfile
import threading
from importlib import metadata
from pathlib import Path
from typing import Any, Callable

import numpy as np

#: Bump when the on-disk encoding changes in a way older entries cannot satisfy.
#: 2 (2026-12): each entry also records the entries its derivation looked up
#: (``"nested"``), which a hit replays into :func:`looked_up`; an entry without that
#: record cannot say what its derivation read, so it must never be found.
_FORMAT = 2

#: Distributions whose version is part of every key: anything a calibration's numbers can
#: depend on. Over-inclusive on purpose -- an upgrade that changes nothing costs one
#: recomputation; one that changes the physics and is missed costs a wrong number.
PHYSICS_DISTRIBUTIONS = (
    "numpy",
    "scipy",
    "mujoco",
    "mujoco-core",
    "gymnasium",
    "torch",
    "pettingzoo",
    "mpe2",
)

#: Environment variables that choose which BLAS, LAPACK, ATen and numpy kernels run, and
#: with how many threads -- so they can move the last bits of a floating-point result
#: without any code or version changing. These are the portable-numerics pins CI sets.
#: Their values (``"unset"`` when absent) are part of every key, so pinned and unpinned
#: calibrations never share an entry. :mod:`rhob.v3.provenance` records the same names.
#:
#: ``NPY_ENABLE_CPU_FEATURES`` joined the first six in 2026-12: numpy dispatches its
#: SIMD loops at run time to whatever the CPU offers (``X86_V4`` and the AVX-512 targets
#: on CPUs that have them), and none of the other six reaches that choice. CI run
#: 47503007476 found the transfer rollouts' digest split by AVX-512 under the six pins
#: (results/numerics/numpy_dispatch/README.md); the pin's value, ``X86_V3``, holds numpy
#: to the AVX2-class kernels every x86-64 hosted runner has.
NUMERICS_ENV_VARS = (
    "OPENBLAS_CORETYPE",
    "OPENBLAS_NUM_THREADS",
    "MKL_CBWR",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "ATEN_CPU_CAPABILITY",
    "NPY_ENABLE_CPU_FEATURES",
)

_DEFAULT_DIR = Path(__file__).resolve().parents[3] / ".rhob_cache" / "calibration"


def cache_dir() -> Path:
    """Where entries live. ``RHOB_CALIB_CACHE_DIR`` overrides the repo-local default."""
    override = (os.environ.get("RHOB_CALIB_CACHE_DIR") or "").strip()
    return Path(override) if override else _DEFAULT_DIR


def enabled() -> bool:
    """False when ``RHOB_CALIB_CACHE`` is set to a falsey value."""
    raw = (os.environ.get("RHOB_CALIB_CACHE") or "").strip().lower()
    return raw not in {"0", "false", "no", "off"}


def physics_versions() -> dict[str, str]:
    """Installed version of each of :data:`PHYSICS_DISTRIBUTIONS` ("absent" if not)."""
    out = {}
    for name in PHYSICS_DISTRIBUTIONS:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "absent"
    return out


def numerics_env() -> dict[str, str]:
    """Value of each of :data:`NUMERICS_ENV_VARS` in this process ("unset" if not set).

    The raw value, not a parsed one: ``OMP_NUM_THREADS=1`` and ``OMP_NUM_THREADS=01``
    hash differently, which can only cost a recomputation.
    """
    out = {}
    for name in NUMERICS_ENV_VARS:
        value = os.environ.get(name)
        out[name] = "unset" if value is None else value
    return out


@functools.lru_cache(maxsize=None)
def environment_token() -> str:
    """Hash of everything outside the source tree that a calibration's value depends on.

    Also what CI keys its cache tarball on, so a dependency upgrade, or a change to the
    numerics pins, starts a new tarball instead of restoring entries that would all miss
    anyway. Computed once per process: the libraries the pins steer read them when they
    are loaded, so a variable changed mid-process would not change their kernels either.
    """
    payload = json.dumps(
        {
            "versions": physics_versions(),
            "python": "%d.%d" % sys.version_info[:2],
            "machine": platform.machine(),
            "numerics_env": numerics_env(),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _imported_names(module_name: str, source: str, is_package: bool) -> set[str]:
    """Every module name an ``import`` in ``source`` could load, relative ones resolved.

    Walks the whole tree, not just the top level: a calibration that imports its helper
    inside the function body depends on it all the same. ``from a import b`` yields both
    ``a`` and ``a.b``, since ``b`` may be a submodule; names that turn out not to be
    modules are dropped by the caller.
    """
    package = module_name if is_package else module_name.rpartition(".")[0]
    names: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".")
                anchor = ".".join(parts[: len(parts) - node.level + 1])
                base = f"{anchor}.{node.module}" if node.module else anchor
            else:
                base = node.module or ""
            names.add(base)
            names.update(f"{base}.{alias.name}" for alias in node.names)
    return names


def _source_of(name: str) -> tuple[str, bool] | None:
    """(source, is_package) of an importable pure-Python module, else None."""
    try:
        spec = importlib.util.find_spec(name)
    except (ImportError, ValueError, AttributeError):
        return None
    if spec is None or not spec.origin or not spec.origin.endswith(".py"):
        return None
    try:
        return Path(spec.origin).read_text(encoding="utf-8"), spec.submodule_search_locations is not None
    except OSError:
        return None


def _module_fingerprint(func: Callable) -> str:
    """SHA-256 over the code of ``func``'s module and of every module it reaches.

    The whole module rather than the function: a calibration reads module-level constants
    and helper functions, and listing them by hand is exactly where a missed dependency
    would turn into a silently stale value. For the same reason the hash follows the
    module's imports, transitively, within its own top-level package (``rhob`` for every
    shipped family). Third-party code is covered by version instead, in
    :func:`environment_token`. Each module is hashed as :func:`_normalized` code, so an
    edit to a docstring or a comment leaves the fingerprint alone and an edit to anything
    else changes it. Falls back to a marker that never matches a real hash when the
    defining module's source is unavailable (a zipimport, an exec'd module), which makes
    such a function uncacheable rather than wrongly cached.
    """
    module = sys.modules.get(func.__module__)
    if module is None:
        return ""
    # Memoized per module *object*: a re-imported module is a new object and is hashed
    # afresh, while repeated calls from one imported module -- every calibration call
    # goes through here -- pay for the import walk once.
    return _fingerprint_of_module(func.__module__, module)


_FINGERPRINTS: dict[tuple[str, int], tuple[Any, str]] = {}


def _fingerprint_of_module(module_name: str, module: Any) -> str:
    cached = _FINGERPRINTS.get((module_name, id(module)))
    if cached is not None and cached[0] is module:
        return cached[1]
    value = _compute_fingerprint(module_name, module)
    _FINGERPRINTS[(module_name, id(module))] = (module, value)
    return value


def reachable_sources(module_name: str, module: Any) -> dict[str, str] | None:
    """Source of ``module`` and of every same-package module its imports reach.

    None when the module's own source is unavailable, or when the walk meets a file it
    cannot parse: either way the fingerprint cannot be trusted, so the caller must not
    cache.
    """
    try:
        source = inspect.getsource(module)
    except (OSError, TypeError):
        return None
    root = module_name.partition(".")[0]
    sources = {module_name: source}
    frontier = [(module_name, source, hasattr(module, "__path__"))]
    while frontier:
        name, text, is_package = frontier.pop()
        try:
            imported = _imported_names(name, text, is_package)
        except SyntaxError:
            return None
        for dep in sorted(imported):
            if dep in sources or (dep != root and not dep.startswith(root + ".")):
                continue
            found = _source_of(dep)
            if found is None:
                continue
            sources[dep] = found[0]
            frontier.append((dep, found[0], found[1]))
    return sources


_DOCSTRING_OWNERS = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _normalized(source: str) -> str:
    """``source``'s syntax tree without docstrings, as text: what the fingerprint hashes.

    A docstring is the first statement of a module, class or function when that
    statement is a bare ``str`` literal; it is removed, and a body it leaves empty gets a
    ``pass``, which is what such a body executes as anyway. Every other statement is kept,
    bare strings elsewhere included, so this errs toward a miss. Comments are not in the
    tree, and positions are left out of the dump, so neither can change the result.

    Raises ``SyntaxError`` on unparseable input. :func:`reachable_sources` returns None
    for any walk that meets such a file, so the fingerprint never calls this on one.
    """
    tree = ast.parse(source)
    for node in list(ast.walk(tree)):
        if not isinstance(node, _DOCSTRING_OWNERS):
            continue
        body = node.body
        first = body[0] if body else None
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            node.body = body[1:] or [ast.Pass()]
    return ast.dump(tree, include_attributes=False)


@functools.lru_cache(maxsize=None)
def _code_digest(source: str) -> str:
    """SHA-256 of :func:`_normalized` ``source``, memoized on the text.

    The modules every family reaches (``base_pair``, ``base_family``, this file, ...) are
    then parsed once per process rather than once per family. The digest is stored, not
    the dump, which is several times the size of the source.
    """
    return hashlib.sha256(_normalized(source).encode("utf-8")).hexdigest()


def _compute_fingerprint(module_name: str, module: Any) -> str:
    sources = reachable_sources(module_name, module)
    if sources is None:
        return ""
    digest = hashlib.sha256()
    for name in sorted(sources):
        code = _code_digest(sources[name])
        digest.update(name.encode("utf-8") + b"\0" + code.encode("ascii") + b"\0")
    return digest.hexdigest()


def _encode(value: Any) -> dict[str, Any]:
    """JSON-safe envelope that round-trips the types the calibrations return."""
    if isinstance(value, np.ndarray):
        return {"t": "ndarray", "dtype": str(value.dtype), "shape": list(value.shape),
                "v": value.ravel().tolist()}
    if isinstance(value, tuple):
        return {"t": "tuple", "v": [_encode(x) for x in value]}
    if isinstance(value, (bool, int, float, str)) or value is None:
        return {"t": "scalar", "v": value}
    if isinstance(value, np.generic):
        return {"t": "scalar", "v": value.item()}
    raise TypeError(f"calibration cache cannot encode {type(value).__name__}")


def _decode(blob: dict[str, Any]) -> Any:
    kind = blob["t"]
    if kind == "scalar":
        return blob["v"]
    if kind == "tuple":
        return tuple(_decode(x) for x in blob["v"])
    if kind == "ndarray":
        return np.asarray(blob["v"], dtype=np.dtype(blob["dtype"])).reshape(blob["shape"])
    raise ValueError(f"unknown cache entry kind {kind!r}")


def _key(func: Callable, fingerprint: str, args: tuple, kwargs: dict) -> str:
    payload = json.dumps(
        {
            "format": _FORMAT,
            "module": func.__module__,
            "qualname": func.__qualname__,
            "fingerprint": fingerprint,
            "environment": environment_token(),
            "args": [repr(a) for a in args],
            "kwargs": {k: repr(v) for k, v in sorted(kwargs.items())},
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _read(path: Path) -> tuple[bool, Any, dict[str, str]]:
    """``(hit, value, nested)``: the stored value and the entries its derivation looked up."""
    try:
        blob = json.loads(path.read_text(encoding="utf-8"))
        value = _decode(blob["value"])
        nested = blob["nested"]
        if not isinstance(nested, dict) or not all(
            isinstance(k, str) and isinstance(v, str) for k, v in nested.items()
        ):
            raise ValueError("malformed record of nested lookups")
        return True, value, dict(nested)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        # Unreadable or from an older encoding: a miss, never an error.
        return False, None, {}


def _write(path: Path, func: Callable, args: tuple, value: Any, nested: dict[str, str]) -> None:
    try:
        record = {
            "value": _encode(value),
            # The entries this value's derivation looked up, {key: value digest}: a hit
            # notes them for looked_up() as the derivation did.
            "nested": dict(sorted(nested.items())),
            # Provenance for a human staring at a suspicious entry. Never read back.
            "produced_by": f"{func.__module__}.{func.__qualname__}",
            "args": [repr(a) for a in args],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(record, fh)
            os.replace(tmp, path)  # atomic; concurrent workers never see a partial file
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except (OSError, TypeError, ValueError):
        # A cache that cannot be written is a cache that is not used. Never fatal.
        pass


#: Every entry this process looked up on disk: key -> SHA-256 of its stored value
#: (:func:`value_digest`). Filled by :func:`disk_memo`, read by :func:`looked_up`.
_LOOKED_UP: dict[str, str] = {}

#: Per thread, one record per :func:`disk_memo` derivation under way, innermost last:
#: the entries that derivation has looked up so far (its own nested calls, and theirs).
_DERIVING = threading.local()


def _frames() -> list[dict[str, str]]:
    frames = getattr(_DERIVING, "frames", None)
    if frames is None:
        frames = _DERIVING.frames = []
    return frames


def _note(entries: dict[str, str]) -> None:
    """Record ``entries`` as looked up by this process and by the derivation under way."""
    _LOOKED_UP.update(entries)
    frames = _frames()
    if frames:
        frames[-1].update(entries)


def value_digest(value: Any) -> str:
    """SHA-256 of ``value`` as an entry stores it: its envelope (:func:`_encode`) as JSON.

    Keys sorted and no whitespace, so the digest depends on the value alone. Floats are
    written by ``repr``, which round-trips, so two values have one digest only when they
    are equal bit for bit (NaN included: it is written ``NaN`` whatever its payload). An
    entry read back re-encodes to what was written, so a hit and the miss that wrote it
    give the same digest. A value the cache cannot encode, and so never stores, is
    ``"unencodable"``.
    """
    try:
        text = json.dumps(_encode(value), sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError):
        return "unencodable"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def looked_up() -> dict[str, str]:
    """``{key: value digest}`` of every disk entry this process has looked up so far.

    Hits and misses alike (a miss is derived, written and then noted), each key once,
    with the entries each one's derivation looked up: a derived entry's nested calls are
    noted as they happen, and a hit notes the ones its entry records. So a run that
    restored its entries and a run that derived them cold list the same keys for the same
    calibrations. Lookups made while the disk layer was off (``RHOB_CALIB_CACHE=0``) or
    for a function whose fingerprint could not be computed have no key and are not
    listed.
    """
    return dict(_LOOKED_UP)


def clear_looked_up() -> None:
    """Forget the record :func:`looked_up` returns (for tests and repeated warms)."""
    _LOOKED_UP.clear()


def disk_memo(func: Callable) -> Callable:
    """Memoize ``func`` in-process *and* on disk.

    A drop-in replacement for ``@functools.lru_cache(maxsize=None)`` on the families'
    calibration entry points. The in-process layer is kept underneath, so repeated calls
    within one process still never touch the filesystem.

    Exposes ``cache_clear()`` (clears only the in-process layer, matching lru_cache) and
    ``__wrapped__`` for tests that need the uncached function. Every disk lookup is noted
    for :func:`looked_up`, with the entries the value's derivation looked up: recorded
    while it is derived, stored in its entry, and replayed on a hit.
    """

    def derive(*args, **kwargs):
        # The in-process layer keeps, beside the value, the entries its derivation looked
        # up, and whether the disk layer was on to key them (it is off under
        # RHOB_CALIB_CACHE=0, and nested calls are then not keyed): a value whose record
        # is not complete is never written to disk.
        frames = _frames()
        frames.append({})
        complete = enabled()
        try:
            value = func(*args, **kwargs)
        finally:
            nested = frames.pop()
        return value, tuple(sorted(nested.items())), complete

    memo = functools.lru_cache(maxsize=None)(derive)

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        if not enabled():
            return memo(*args, **kwargs)[0]
        fingerprint = _module_fingerprint(func)
        if not fingerprint:
            # Uncacheable, so no entry of its own; what its derivation looked up is still
            # part of the derivation that called it.
            value, items, _ = memo(*args, **kwargs)
            _note(dict(items))
            return value
        key = _key(func, fingerprint, args, kwargs)
        path = cache_dir() / f"{key}.json"
        hit, value, nested = _read(path)
        if not hit:
            value, items, complete = memo(*args, **kwargs)
            nested = dict(items)
            if complete:
                _write(path, func, args, value, nested)
        _note({**nested, key: value_digest(value)})
        return value

    wrapper.cache_clear = memo.cache_clear  # type: ignore[attr-defined]
    wrapper.cache_info = memo.cache_info  # type: ignore[attr-defined]
    wrapper.__wrapped__ = func  # type: ignore[attr-defined]
    return wrapper
