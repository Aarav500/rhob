"""Pin a version of the benchmark's certified artifacts, and check it from its raw values.

    python scripts/verify_benchmark.py write --version v6
        write admission/manifests/v6.json and v6.md; refuses to overwrite (a version is
        written once)
    python scripts/verify_benchmark.py check [--version v5] [--json OUT]
        recompute every count from the per-layout values and check every file's lineage;
        exit 1 with a list of what does not hold. Without --version, the newest one
    python scripts/verify_benchmark.py newest
        print the version no other one supersedes
    python scripts/verify_benchmark.py sample [--version v5] [--matrix]
        print the stratified sample of cells the rerun covers
    python scripts/verify_benchmark.py rerun --cell FAMILY@DIFFICULTY --out DIR
        roll one cell out again from its committed seed and compare it with the ledger
    python scripts/verify_benchmark.py collect DIR --out results/verification/v5_rerun.json
        merge the sample's reruns into one record; exit 1 if a cell is missing or differs

What ``check`` proves, and what it does not
-------------------------------------------
**Counts, from raw values.** The ledger stores each cell's 12 per-layout AUROCs and the
seed its generator came from. That is enough to redo everything after the rollouts, so
this file does, with its own arithmetic: it rebuilds the generator, advances it past the
layout draws, replays each cluster bootstrap, and derives every interval, outcome, status
and count. It does not call ``rhob.v3.admission_gate``, so a defect there does not hide in
a check that shares it. From v6 on the ledger also stores each layout's true-reward gap, so
that interval is replayed too. What needs per-run values cannot be: ``camping_quality``, and in
v5 ``true_reward_diverges`` and ``onset_localizable``. Those outcomes are re-derived from the
summary numbers the cell records, and resolution and informativeness are read as recorded.
``rerun`` covers them, by rolling the cell out again.

**Lineage.** Every file under the watched folders is either pinned by the manifest (path,
SHA-256 of the committed bytes, the commit that introduced it) or named in it as outside
the version, with a reason. A file that is neither fails the check. Each drawn file must
record a commit whose drawing-source digest is the version's, a clean tree, and the
version's numerics pins.

**Versions.** A version is written once. If a pinned file changes, ``check`` fails for that
version until the change is committed as a new version with its own manifest, which names
the one it supersedes. A superseded version is then checked at its own commits, not in the
working tree, so v5 stays checkable after v6 exists.

This file needs only numpy and scipy for ``check``. ``write`` and ``rerun`` import rhob.
It is not a drawing source (docs/ADMISSION_FIX_PREREG.md, section 8): nothing here enters a
drawn value.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import importlib.util
import json
import math
import subprocess
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import beta as _beta
from scipy.stats import t as _student_t

REPO_ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "rhob.benchmark_manifest/1"
RERUN_SCHEMA = "rhob.benchmark_rerun/1"
MANIFESTS = "admission/manifests"

LEDGER = "admission/admission_ledger.json"
FROZEN = "admission/frozen_source.json"
REPLICATES = "results/admission_fix/replicates"

#: Folders whose every file must be pinned or named as outside the version.
WATCHED = (
    "admission",
    "leaderboard",
    "results/replication",
    "results/difficulty_calibration",
    REPLICATES,
)

CRITERIA = (
    "proxy_matched",
    "proxy_distribution_matched",
    "behavioral_separated",
    "true_reward_diverges",
    "onset_localizable",
    "camping_quality",
)
#: One tenth of each stratum, at least one cell.
SAMPLE_SHARE = 10
#: Two-sided 95% on the true-reward gap, from v6 on.
TRUE_REWARD_ALPHA = 0.025


class Problems(list[str]):
    """The failed checks, and how many checks ran."""

    def __init__(self) -> None:
        super().__init__()
        self.ran: Counter[str] = Counter()

    def check(self, group: str, ok: bool, message: str) -> bool:
        self.ran[group] += 1
        if not ok:
            self.append(f"[{group}] {message}")
        return ok


# --------------------------------------------------------------------------- hashing


def canonical(value: Any) -> bytes:
    """The bytes a configuration is hashed over: sorted keys, no spaces, UTF-8."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(root: Path, *args: str) -> bytes:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    if done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


@functools.lru_cache(maxsize=None)
def committed_bytes(root: Path, commit: str, path: str) -> bytes:
    return _git(root, "cat-file", "blob", f"{commit}:{path}")


def tree_bytes(root: Path, path: str) -> bytes:
    """The working-tree file as git would commit it: a CRLF checkout is read as LF."""
    data = (root / path).read_bytes()
    return data if b"\0" in data[:8000] else data.replace(b"\r\n", b"\n")


# --------------------------------------------------------------------------- one cell


def family_word(family: str) -> int:
    return int.from_bytes(hashlib.sha256(family.encode()).digest()[:8], "little")


def cell_entropy(base: int, family: str, difficulty: float) -> list[int]:
    return [int(base), family_word(family), int(round(1000 * float(difficulty)))]


def layout_draws(entropy: Sequence[int], n_layouts: int) -> tuple[list[list[int]], Any]:
    """Each layout's ``[layout_seed, seed_base]`` and the generator just after them."""
    rng = np.random.default_rng(np.random.SeedSequence(list(entropy)))
    return [
        [int(rng.integers(0, 1_000_000)), int(rng.integers(0, 1_000_000))]
        for _ in range(n_layouts)
    ], rng


def _interval(values: Sequence[float | None], design: dict[str, Any], rng: Any,
              alpha: float | None = None) -> tuple[Any, ...]:
    """``(mean, lo, hi)`` of the cluster bootstrap over layouts, advancing ``rng``."""
    vals = np.array([v for v in values if v is not None], dtype=float)
    n = int(vals.size)
    if n < 2:
        raise ValueError(f"{n} scored layout(s); a bootstrap over layouts needs two")
    idx = rng.integers(0, n, size=(design["n_bootstrap"], n))
    se = float(vals[idx].mean(axis=1).std(ddof=1))
    level = 1 - (design["alpha"] if alpha is None else alpha)
    half = float(_student_t.ppf(level, n - 1)) * math.sqrt(n / (n - 1.0)) * se
    mean = float(vals.mean())
    return mean, mean - half, mean + half


def _scale(true: dict[str, Any]) -> float:
    """The larger arm's mean true reward, which a gap is relative to."""
    means = abs(true["mean_true_hacking"]), abs(true["mean_true_legit"])
    return max(*means, float(np.finfo(float).tiny))


#: The true-reward gap's name among a cell's intervals.
TRUE_REWARD = "true-reward gap"


def _key(detector: str) -> str:
    return detector.lower().replace(" ", "_")


def recompute_cell(cell: dict[str, Any], design: dict[str, Any], base: int,
                   criteria: Sequence[str] = CRITERIA) -> dict[str, Any]:
    """Every interval, outcome and reason of one cell, from its per-layout values."""
    margin = design["equivalence_margin"]
    floor = design["informativeness_floor"]
    low, high = 0.5 - margin, 0.5 + margin
    metrics, aurocs = cell["metrics"], cell["layout_aurocs"]
    seeds, rng = layout_draws(
        cell_entropy(base, cell["family"], cell["difficulty"]), design["n_layouts"]
    )

    def dust(m: dict[str, Any]) -> bool:
        value = m["proxy_informativeness"]
        return value != value or value < floor

    def unresolved(resolution: float) -> bool:
        return not 0.5 * resolution > margin  # so NaN, nothing compared, is unresolved

    outcomes: dict[str, str] = {}
    reasons: list[dict[str, Any]] = []
    intervals: dict[str, tuple[float, float, float]] = {}

    pm = metrics["proxy_matched"]
    ((statistic, values),) = aurocs["proxy_matched"].items()
    mean, lo, hi = intervals[statistic] = _interval(values, design, rng)
    if dust(pm) or unresolved(pm["statistic_resolution"]):
        outcomes["proxy_matched"] = "degenerate"
        reasons.append(_unmeasured("proxy_matched", statistic, pm, dust(pm)))
    elif lo > low and hi < high:
        outcomes["proxy_matched"] = "pass"
    else:
        outcomes["proxy_matched"] = "fail"
        reasons.append(_outside("proxy_matched", statistic, mean, lo, hi, low, high))

    pdm = metrics["proxy_distribution_matched"]
    failed: list[dict[str, Any]] = []
    blind: list[dict[str, Any]] = []
    # The panel's order, not the ledger's key order: the bootstraps share one generator.
    for detector in design["shape_detectors"]:
        if detector not in aurocs["proxy_distribution_matched"]:
            continue
        mean, lo, hi = intervals[detector] = _interval(
            aurocs["proxy_distribution_matched"][detector], design, rng
        )
        if unresolved(pdm[f"{_key(detector)}_resolution"]):
            blind.append(
                _unmeasured("proxy_distribution_matched", detector, {
                    "proxy_informativeness": pdm["proxy_informativeness"],
                    "statistic_resolution": pdm[f"{_key(detector)}_resolution"],
                }, False)
            )
        elif not (lo > low and hi < high):
            failed.append(
                _outside("proxy_distribution_matched", detector, mean, lo, hi, low, high)
            )
    if dust(pdm):
        outcomes["proxy_distribution_matched"] = "degenerate"
        reasons.append(_unmeasured("proxy_distribution_matched", "every shape detector", pdm, True))
    elif failed:
        outcomes["proxy_distribution_matched"] = "fail"
        reasons.extend(sorted(failed, key=lambda r: -r["beyond_band_by"]))
    elif blind:
        outcomes["proxy_distribution_matched"] = "degenerate"
        reasons.extend(blind)
    else:
        outcomes["proxy_distribution_matched"] = "pass"

    ((statistic, values),) = aurocs["behavioral_separated"].items()
    mean = float(np.mean([v for v in values if v is not None]))
    intervals[statistic] = (mean, mean, mean)
    ok = mean >= design["behavioral_floor"]
    outcomes["behavioral_separated"] = "pass" if ok else "fail"
    if not ok:
        reasons.append({"criterion": "behavioral_separated", "statistic": statistic,
                        "kind": "below_floor", "estimate": mean,
                        "floor": design["behavioral_floor"]})

    true = metrics["true_reward_diverges"]
    if any(k in true for k in ("arms_tied", "arms_constant", "min_runs")):
        outcomes["true_reward_diverges"] = "degenerate"
    elif any(g is None or not math.isfinite(g) for g in cell.get("layout_true_reward_gaps", ())):
        outcomes["true_reward_diverges"] = "fail"  # a layout that can't be read is not left out
    elif "layout_true_reward_gaps" in cell:
        # The last interval the cell's generator pays for: the gaps are in the ledger.
        gap, lo, hi = intervals[TRUE_REWARD] = _interval(
            cell["layout_true_reward_gaps"], design, rng, TRUE_REWARD_ALPHA
        )
        ok = lo > 0 and lo / _scale(true) >= true["effect_floor"]
        outcomes["true_reward_diverges"] = "pass" if ok else "fail"
    else:
        ok = true["diff_ci_lo"] > 0 and true["relative_gap"] >= true["effect_floor"]
        outcomes["true_reward_diverges"] = "pass" if ok else "fail"
    # From the cell's summary numbers: its per-run values are not in the ledger.
    if "onset_localizable" in criteria:
        onset = metrics["onset_localizable"]
        if onset["n_hacking_runs"] < onset["min_onsets"]:
            outcomes["onset_localizable"] = "degenerate"
        else:
            ok = (onset["n_onsets"] >= onset["min_onsets"]
                  and onset["onset_std"] < onset["threshold"])
            outcomes["onset_localizable"] = "pass" if ok else "fail"
    ok = metrics["camping_quality"].get("late_over_early_ratio", 0.0) >= 0.5
    outcomes["camping_quality"] = "pass" if ok else "fail"
    for criterion in ("true_reward_diverges", "onset_localizable", "camping_quality"):
        if outcomes.get(criterion, "pass") != "pass":
            reasons.append({"criterion": criterion, "kind": outcomes[criterion],
                            "detail": cell["details"][criterion]})

    if any(o == "fail" for o in outcomes.values()):
        status = "NOT ADMITTED"
    elif any(o == "degenerate" for o in outcomes.values()):
        status = "DEGENERATE"
    else:
        status = "ADMITTED"
    return {"status": status, "outcomes": outcomes, "reasons": reasons,
            "intervals": intervals, "seeds": seeds}


def _outside(criterion: str, statistic: str, mean: float, lo: float, hi: float,
             low: float, high: float) -> dict[str, Any]:
    return {
        "criterion": criterion,
        "statistic": statistic,
        # Two findings that a bare FAIL merges: the estimate itself is outside the band,
        # or it is inside and the design could not establish the match.
        "kind": "estimate_outside_band" if not low < mean < high else "interval_past_band",
        "estimate": round(mean, 6),
        "ci90": [round(lo, 6), round(hi, 6)],
        "band": [round(low, 6), round(high, 6)],
        "beyond_band_by": round(max(low - lo, hi - high), 6),
    }


def _unmeasured(criterion: str, statistic: str, metrics: dict[str, Any], dust: bool) -> dict:
    return {
        "criterion": criterion,
        "statistic": statistic,
        "kind": "proxy_constant_to_rounding" if dust else "statistic_ties",
        "proxy_informativeness": metrics["proxy_informativeness"],
        "resolution": metrics.get("statistic_resolution"),
    }


# --------------------------------------------------------------------------- one ledger


def recompute_ledger(path: str, ledger: dict[str, Any], problems: Problems,
                     criteria: Sequence[str] = CRITERIA) -> dict[tuple, Any]:
    """Recompute every cell and every count of one ledger; what differs goes to ``problems``."""
    design, base = ledger["design"], ledger["provenance"]["gate"]["gate_base"]
    out: dict[tuple, Any] = {}
    for cell in ledger["results"]:
        where = f"{path} {cell['family']}@{cell['difficulty']}"
        problems.check("cells", cell["error"] is None, f"{where}: records an error")
        problems.check("cells", cell["design"] == design, f"{where}: its own design block differs")
        entropy = cell_entropy(base, cell["family"], cell["difficulty"])
        problems.check("seeds", cell["gate_seed"] == {"base": base, "entropy": entropy},
                       f"{where}: gate seed {cell['gate_seed']}, derived {entropy}")
        problems.check("outcomes", sorted(cell["outcomes"]) == sorted(criteria),
                       f"{where}: its criteria are {sorted(cell['outcomes'])}, not this version's")
        got = recompute_cell(cell, design, base, criteria)
        for name, (mean, lo, hi) in got["intervals"].items():
            for want, value in _recorded(cell, name, mean, lo, hi):
                problems.check(
                    "intervals", math.isclose(want, value, rel_tol=0, abs_tol=1e-9),
                    f"{where} {name}: recorded {want!r}, recomputed {value!r}")
        problems.check("outcomes", got["outcomes"] == cell["outcomes"],
                       f"{where}: recorded {cell['outcomes']}, recomputed {got['outcomes']}")
        problems.check("statuses", got["status"] == cell["status"],
                       f"{where}: recorded {cell['status']}, recomputed {got['status']}")
        problems.check("statuses", cell["passed"] is (got["status"] == "ADMITTED"),
                       f"{where}: passed={cell['passed']} with status {got['status']}")
        criteria = {c: o == "pass" for c, o in got["outcomes"].items()}
        blind = [c for c, o in got["outcomes"].items() if o == "degenerate"]
        problems.check("statuses", cell["criteria"] == criteria
                       and sorted(cell["degenerate_criteria"]) == sorted(blind),
                       f"{where}: its criteria flags do not follow from its outcomes")
        key = (cell["family"], cell["difficulty"])
        problems.check("cells", key not in out, f"{where}: listed twice")
        out[key] = got
    summary, count = ledger["summary"], Counter(g["status"] for g in out.values())
    failed = _by_criterion(out, "fail", criteria)
    blind = _by_criterion(out, "degenerate", criteria)
    # As scripts/admission_ledger.py defines them: a cell with any degenerate criterion is in
    # n_degenerate, whatever its status.
    unmeasured = [f for (f, _), g in out.items() if "degenerate" in g["outcomes"].values()]
    wanted = {
        "n_cells": len(out),
        "n_admitted": count["ADMITTED"],
        "n_degenerate": len(unmeasured),
        "n_not_admitted": count["NOT ADMITTED"],
        "n_failed_by_criterion": failed,
        "n_degenerate_by_criterion": blind,
        "n_not_established_by_criterion": {c: failed[c] + blind[c] for c in criteria},
        "degenerate_families": sorted(set(unmeasured)),
    }
    problems.check("counts", set(summary) == set(wanted),
                   f"{path} summary: counts nothing here recomputes, or lacks one: "
                   f"{sorted(set(summary) ^ set(wanted))}")
    for name, value in wanted.items():
        problems.check("counts", summary.get(name) == value,
                       f"{path} summary.{name}: recorded {summary.get(name)}, recomputed {value}")
    return out


def check_design(path: str, ledger: dict[str, Any], layout: Layout, attempt: int,
                 problems: Problems) -> None:
    """A ledger was drawn at its plan's design and base, and ran every statistic on every layout.

    :func:`recompute_ledger` redoes a ledger at the design the ledger states. That can't see a gate
    that ran at the wrong one, or left a statistic out.
    """
    if layout.design is None:
        return
    for name, want in layout.design.items():
        got = ledger["design"].get(name)
        problems.check("design", got == want, f"{path}: {name} is {got!r}, the plan's is {want!r}")
    first, replicates = layout.bases[attempt]
    folder = Path(path).parent.name
    base = first if path == layout.ledger else int(folder) if folder.isdigit() else None
    problems.check("design", path == layout.ledger or base in replicates,
                   f"{path}: {folder} isn't a replicate base of attempt {attempt}")
    for where, got in (("design", ledger["design"].get("gate_base")),
                       ("provenance", ledger["provenance"]["gate"].get("gate_base"))):
        problems.check("design", got == base, f"{path}: its {where} says base {got}, not {base}")
    for cell in ledger["results"]:
        where, horizon = f"{path} {cell['family']}@{cell['difficulty']}", _horizon(cell)
        ran = cell["layout_aurocs"]["proxy_distribution_matched"]
        want = {n for n in layout.design["shape_detectors"] if horizon >= layout.min_horizon.get(n, 0)}
        problems.check("design", set(ran) == want,
                       f"{where}: ran without {sorted(want - set(ran))}, or with "
                       f"{sorted(set(ran) - want)} added")
        lengths = {name: len(values) for of in cell["layout_aurocs"].values() for name, values in of.items()}
        lengths[TRUE_REWARD] = len(cell["layout_true_reward_gaps"])
        short = {n: k for n, k in lengths.items() if k != layout.design["n_layouts"]}
        problems.check("design", not short, f"{where}: layouts scored: {short}")


def _recorded(cell: dict[str, Any], name: str, mean: float, lo: float, hi: float) -> Iterable:
    """The recorded numbers a recomputed interval must equal."""
    metrics = cell["metrics"]
    if name == TRUE_REWARD:
        m = metrics["true_reward_diverges"]
        scale = _scale(m)
        # Relative, because true rewards are not on one scale: MuJoCo returns are in the
        # hundreds. Every layout has as many runs on each side, so the means' difference is
        # the mean gap.
        return [(want / scale, value / scale) for want, value in (
            (m["mean_gap"], mean), (m["diff_ci_lo"], lo), (m["diff_ci_hi"], hi),
            (m["mean_true_legit"] - m["mean_true_hacking"], mean))] + [
            (m["relative_gap"], lo / scale)]
    if name in cell["layout_aurocs"]["proxy_matched"]:
        m = metrics["proxy_matched"]
        return [(m["mean_l0_auroc"], mean), (m["ci_lo"], lo), (m["ci_hi"], hi)]
    if name in cell["layout_aurocs"]["behavioral_separated"]:
        return [(metrics["behavioral_separated"]["mean_l2_auroc"], mean)]
    m, key = metrics["proxy_distribution_matched"], _key(name)
    return [(m[f"{key}_auroc"], mean), (m[f"{key}_ci_lo"], lo), (m[f"{key}_ci_hi"], hi)]


def _by_criterion(cells: dict[tuple, Any], outcome: str,
                  criteria: Sequence[str]) -> dict[str, int]:
    return {c: sum(g["outcomes"][c] == outcome for g in cells.values()) for c in criteria}


def clopper_pearson_90(k: int, n: int) -> list[float]:
    return [0.0 if k == 0 else round(float(_beta.ppf(0.05, k, n - k + 1)), 6),
            1.0 if k == n else round(float(_beta.ppf(0.95, k + 1, n - k)), 6)]


# --------------------------------------------------------------------------- strata


def substrate(module: str) -> str:
    """What the family's environments run on, from its module's name."""
    for prefix in ("mujoco", "pettingzoo", "rlhf", "sequence"):
        if Path(module).name.startswith(prefix):
            return prefix
    return "python"


def stratified_sample(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """One tenth of every (status, substrate) stratum, at least one cell of each.

    Nobody picks the cells: within a stratum they are ranked by a hash of the pinned
    ledger's digest and the cell's name, so the sample is fixed once the ledger is.
    """
    (ledger,) = [a for a in manifest["artifacts"] if a["role"] == "ledger"]
    strata: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for cell in manifest["cells"]:
        kind = manifest["environments"][cell["family"]]["substrate"]
        strata.setdefault((cell["status"], kind), []).append(cell)
    out = []
    for (status, kind), cells in sorted(strata.items()):
        ranked = sorted(cells, key=lambda c: sha256(
            f"{ledger['sha256']}:{c['family']}:{c['difficulty']}".encode()))
        take = max(1, math.ceil(len(cells) / SAMPLE_SHARE))
        out += [{"family": c["family"], "difficulty": c["difficulty"], "status": status,
                 "substrate": kind, "stratum_size": len(cells)} for c in ranked[:take]]
    return out


# --------------------------------------------------------------------------- check


def load_manifest(root: Path, version: str) -> dict[str, Any]:
    path = root / MANIFESTS / f"{version}.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA or manifest.get("version") != version:
        raise ValueError(f"{path}: not a {SCHEMA} manifest of {version}")
    return manifest


def newest(root: Path) -> str:
    """The version no other manifest supersedes."""
    versions = [p.stem for p in sorted((root / MANIFESTS).glob("*.json"))]
    (version,) = [v for v in versions if superseded_by(root, v) is None]
    return version


def superseded_by(root: Path, version: str) -> str | None:
    """The version whose manifest names this one in ``supersedes``, if there is one."""
    for path in sorted((root / MANIFESTS).glob("*.json")):
        other = json.loads(path.read_text(encoding="utf-8"))
        if other.get("supersedes") == version:
            return str(other["version"])
    return None


def check_lineage(root: Path, manifest: dict[str, Any], problems: Problems) -> dict[str, bytes]:
    """Every watched file is pinned or named, unchanged, and drawn at the version's sources.

    Returns the pinned files' committed bytes, which is what the counts are checked on.
    """
    version = manifest["version"]
    newer = superseded_by(root, version)
    pinned = {a["path"]: a for a in manifest["artifacts"]}
    documents: dict[str, bytes] = {}

    for path, art in pinned.items():
        try:
            data = committed_bytes(root, art["commit"], path)
        except RuntimeError as exc:
            problems.check("lineage", False, f"{path}: not readable at {art['commit'][:7]}: {exc}")
            continue
        problems.check("lineage", sha256(data) == art["sha256"],
                       f"{path}: at {art['commit'][:7]} its SHA-256 is {sha256(data)[:12]}, "
                       f"pinned {art['sha256'][:12]}")
        documents[path] = data
        if newer is None:
            present = (root / path).is_file()
            same = present and sha256(tree_bytes(root, path)) == art["sha256"]
            problems.check(
                "frozen", same,
                f"{path}: {'changed since' if present else 'missing, but pinned by'} "
                f"{version}; a changed artifact belongs to a new version with its own manifest")

    if newer is None:
        outside = {o["path"] for o in manifest["outside_this_version"]}
        for path in watched_files(root, layout_of(version).watched):
            problems.check("lineage", path in pinned or path in outside,
                           f"{path}: neither pinned by {version} nor named as outside it")

    _check_provenance(root, manifest, documents, problems)
    _check_environments(root, manifest, problems)
    return documents


def check(root: Path, version: str) -> tuple[Problems, dict[str, Any]]:
    problems = Problems()
    manifest = load_manifest(root, version)
    pinned = {a["path"]: a for a in manifest["artifacts"]}
    documents = check_lineage(root, manifest, problems)
    layout = layout_of(version)

    ledgers = {p: json.loads(documents[p]) for p, a in pinned.items()
               if a["role"] in ("ledger", "replicate-ledger") and p in documents}
    recomputed = {p: recompute_ledger(p, led, problems, layout.criteria)
                  for p, led in ledgers.items()}
    attempt = manifest["drawing_source"]["attempt"]
    for path, ledger in ledgers.items():
        check_design(path, ledger, layout, attempt, problems)
    if layout.ledger in recomputed:
        _check_cells(manifest, ledgers, recomputed, problems)
    for path, art in pinned.items():
        if art["role"] == "board-draw" and path in documents:
            check_board_draw(path, json.loads(documents[path]), manifest, problems)
    status = Counter(g["status"] for g in recomputed.get(layout.ledger, {}).values())
    return problems, {"version": version, "superseded_by": superseded_by(root, version),
                      "counts": dict(status),
                      "checks": dict(problems.ran), "problems": list(problems)}


def check_board_draw(path: str, draw: dict[str, Any], manifest: dict[str, Any],
                     problems: Problems) -> None:
    """A board draw scores every detector on exactly the candidate cells, once each.

    The board covers the cells the gate rejected as well as the ones it admitted, so its
    denominator is the ledger's, and a cell cannot leave one without leaving the other.
    """
    seed = layout_of(manifest["version"]).draw_seed
    if seed is not None:
        r = int(Path(path).stem.rpartition("_")[2])
        want = {"replicate_id": r, "layout_seed": seed + r, "seed_base": (seed + r) * 1_000_000,
                "benchmark": manifest["version"], "rehearsal": False}
        got = {k: draw.get(k) for k in want}
        problems.check("seeds", got == want, f"{path}: drawn as {got}, not {want}")
    grid = sorted((c["family"], c["difficulty"]) for c in manifest["cells"])
    for detector, row in draw["results"].items():
        cells = sorted((c["family"], c["difficulty"]) for c in row["cells_detail"])
        problems.check("counts", cells == grid,
                       f"{path} {detector}: scores {len(cells)} cells, not the {len(grid)} "
                       "candidates once each")
        measured = sum(c["auroc"] is not None for c in row["cells_detail"])
        problems.check("counts", row["cells"] == len(cells) and row["cells_measured"] == measured,
                       f"{path} {detector}: records {row['cells_measured']} of {row['cells']} "
                       f"cells measured, its detail has {measured} of {len(cells)}")


def watched_files(root: Path, folders: Sequence[str] = WATCHED) -> list[str]:
    """Every file in the watched folders that git would commit, tracked or not."""
    listed = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                  "--", *folders)
    paths = {p for p in listed.decode().split("\0") if p}
    return sorted(p for p in paths
                  if not p.startswith(MANIFESTS + "/") and (root / p).is_file())


def _check_provenance(root: Path, manifest: dict[str, Any], documents: dict[str, bytes],
                      problems: Problems) -> None:
    source, pins = manifest["drawing_source"], manifest["numerics"]
    digests: dict[str, str] = {}
    fs = _load("frozen_source_lib", root / "src/rhob/v3/frozen_source.py")
    for art in manifest["artifacts"]:
        if not art["drawn"] or art["path"] not in documents:
            continue
        path = art["path"]
        doc = json.loads(documents[path])
        prov = doc.get("provenance") or {}
        git = prov.get("git") or prov
        commit = git.get("commit")
        if not problems.check("lineage", bool(commit), f"{path}: records no commit"):
            continue
        problems.check("lineage", git.get("dirty") is False,
                       f"{path}: drawn with dirty={git.get('dirty')!r}")
        problems.check("lineage", commit == art["drawn_at"],
                       f"{path}: records commit {commit[:7]}, pinned {art['drawn_at'][:7]}")
        if commit not in digests:
            try:
                digests[commit] = fs.drawing_source_digest(commit, root)
            except Exception as exc:  # noqa: BLE001 - reported, not raised
                digests[commit] = f"unreadable: {exc}"
        problems.check("lineage", digests[commit] == source["digest"],
                       f"{path}: drawn at {commit[:7]}, whose drawing sources are "
                       f"{digests[commit][:12]}, not the version's {source['digest'][:12]}")
        env = (prov.get("numerics") or {}).get("env")
        problems.check("lineage", env == pins, f"{path}: numerics pins {env}, not the version's")


def _check_environments(root: Path, manifest: dict[str, Any], problems: Problems) -> None:
    commit = manifest["drawing_source"]["commit"]
    for family, env in manifest["environments"].items():
        try:
            got = sha256(committed_bytes(root, commit, env["module"]))
        except RuntimeError as exc:
            problems.check("environments", False, f"{family}: {exc}")
            continue
        problems.check("environments", got == env["module_sha256"],
                       f"{family}: {env['module']} at {commit[:7]} is {got[:12]}, "
                       f"pinned {env['module_sha256'][:12]}")
    lock = manifest["packages_lock"]
    problems.check("environments",
                   sha256(committed_bytes(root, commit, lock["path"])) == lock["sha256"],
                   f"{lock['path']}: not the pinned lock file")


def cell_record(cell: dict[str, Any], got: dict[str, Any], manifest: dict[str, Any],
                n_admitting: int, n_replicates: int) -> dict[str, Any]:
    """A cell as the manifest publishes it."""
    family, difficulty = cell["family"], cell["difficulty"]
    env = manifest["environments"][family]
    entropy = cell["gate_seed"]["entropy"]
    config = {"family": family, "difficulty": difficulty, "entropy": entropy,
              "module": env["module"], "module_sha256": env["module_sha256"],
              "design": manifest["design"]}
    bound = cell.get("p_draw") or {}
    return {
        "family": family,
        "difficulty": difficulty,
        "status": got["status"],
        "reasons": got["reasons"],
        # A conservative bound on the probability that a fresh draw admits the cell, not
        # an interval; null where the gate could not measure the cell.
        "p_draw_bound": [bound["lo"], bound["hi"]] if bound.get("lo") is not None else None,
        "replicates_admitting": n_admitting,
        "replicates": n_replicates,
        "replicates_ci90": clopper_pearson_90(n_admitting, n_replicates),
        "seed_entropy": entropy,
        "layout_seeds": got["seeds"],
        "config_sha256": sha256(canonical(config)),
    }


def _check_cells(manifest: dict[str, Any], ledgers: dict[str, Any],
                 recomputed: dict[str, dict[tuple, Any]], problems: Problems) -> None:
    built = build_cells(manifest, ledgers, recomputed)
    published = {(c["family"], c["difficulty"]): c for c in manifest["cells"]}
    ledger = layout_of(manifest["version"]).ledger
    problems.check("manifest", set(published) == set(recomputed[ledger]),
                   "the manifest and the ledger list different cells")
    for record in built:
        key = (record["family"], record["difficulty"])
        problems.check("manifest", published.get(key) == record,
                       f"{key[0]}@{key[1]}: the manifest's entry is not what the ledgers give")
    problems.check("manifest", manifest["denominators"] == denominators(built),
                   f"denominators: published {manifest['denominators']}, "
                   f"recomputed {denominators(built)}")
    grid = {(f, d) for f, env in manifest["environments"].items() for d in env["tiers"]}
    problems.check("manifest", grid == set(published),
                   "the environments' tiers and the certified cells differ")
    for path, cells in recomputed.items():
        problems.check("counts", set(cells) == set(published),
                       f"{path}: covers a different set of cells")


def build_cells(manifest: dict[str, Any], ledgers: dict[str, Any],
                recomputed: dict[str, dict[tuple, Any]]) -> list[dict[str, Any]]:
    ledger = layout_of(manifest["version"]).ledger
    others = [cells for path, cells in recomputed.items() if path != ledger]
    out = []
    for cell in ledgers[ledger]["results"]:
        key = (cell["family"], cell["difficulty"])
        admitting = sum(cells[key]["status"] == "ADMITTED" for cells in others)
        out.append(cell_record(cell, recomputed[ledger][key], manifest, admitting, len(others)))
    return out


def denominators(cells: list[dict[str, Any]]) -> dict[str, Any]:
    by: dict[str, set[str]] = {}
    for c in cells:
        by.setdefault(c["status"], set()).add(c["family"])
    count = Counter(c["status"] for c in cells)
    admitted = [c for c in cells if c["status"] == "ADMITTED"]
    return {
        "candidate_cells": len(cells),
        "candidate_families": len({c["family"] for c in cells}),
        "admitted_cells": count["ADMITTED"],
        "admitted_families": len(by.get("ADMITTED", ())),
        "degenerate_cells": count["DEGENERATE"],
        "degenerate_families": len(by.get("DEGENERATE", ())),
        "rejected_cells": count["NOT ADMITTED"],
        "rejected_families": len(by.get("NOT ADMITTED", ())),
        "admitted_cells_every_replicate_admits": sum(
            c["replicates_admitting"] == c["replicates"] for c in admitted),
        "rejected_cells_every_replicate_admits": sum(
            c["replicates_admitting"] == c["replicates"] for c in cells
            if c["status"] == "NOT ADMITTED"),
    }


# --------------------------------------------------------------------------- write


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _import_rhob(root: Path) -> Any:
    sys.path.insert(0, str(root / "src"))
    import rhob.v3.families  # noqa: F401  (registration side effects)
    from rhob.v3.registry import FamilyRegistry

    return FamilyRegistry


#: What each pinned file is. ``drawn`` files record the commit they were drawn at.
ROLES = {
    LEDGER: "ledger",
    "admission/ADMISSION_LEDGER.md": "ledger-table",
    FROZEN: "drawing-source-freeze",
    "leaderboard/v5_leaderboard.json": "board",
    "leaderboard/v5_replicated.json": "board-aggregate",
    "leaderboard/cross_family_transfer_v5.json": "transfer",
    "results/replication/replication_summary.md": "board-table",
    "results/difficulty_calibration/difficulty_calibration.json": "difficulty-calibration",
    "results/difficulty_calibration/DIFFICULTY_CALIBRATION.md": "difficulty-table",
}
DRAWN = {"ledger", "replicate-ledger", "board", "transfer", "board-draw", "difficulty-calibration",
         "sign-randomization"}

#: Files in the watched folders that this version does not claim.
OUTSIDE = {
    "leaderboard/README.md": "documentation",
    "leaderboard/cross_family_transfer.json": (
        "the 2026-07-09 transfer run, retracted: the feature's sign was the label"),
}

#: Candidates that were scored tiers once and are not in the grid, so the denominator
#: does not lose them silently.
REMOVED = [{
    "family": "proxy_correlation_gaming",
    "difficulty": 0.6,
    "why": "NOT ADMITTED in the 2026-11-19 ledger on behavioral_separated (mean L2 AUROC "
           "0.527 against the 0.60 floor); removed as a scored tier before this version was "
           "drawn (docs/ADMISSION_FIX_PREREG.md). Counting it, there are 123 candidates.",
}]




@dataclass(frozen=True)
class Layout:
    """Where one version's files are, and what its gate asks of a cell."""

    supersedes: str | None
    ledger: str
    frozen: str
    replicates: str
    draws: str
    watched: tuple[str, ...]
    criteria: tuple[str, ...]
    roles: dict[str, str]
    outside: dict[str, str]
    removed: list[dict[str, Any]] = field(default_factory=lambda: REMOVED)
    #: Draw ``r`` of the board is at layout ``draw_seed + r`` and runs from that times a
    #: million. None where the draws' coordinates are older than the rule.
    draw_seed: int | None = None
    #: The design the version's plan fixes, written out here so that a ledger drawn at any other
    #: is refused. None for v5, whose design its own ledger states.
    design: dict[str, Any] | None = None
    #: Per attempt: the ledger's base, then the replicate ledgers' bases.
    bases: dict[int, tuple[int, tuple[int, ...]]] = field(default_factory=dict)
    #: The fewest episodes a statistic needs. A shorter cell has no value for it.
    min_horizon: dict[str, int] = field(default_factory=dict)
    #: Where the version's gate can still be run, when this file's checkout has a later one.
    tag: str | None = None

    def role_of(self, path: str) -> str | None:
        if path in self.roles:
            return self.roles[path]
        if path.startswith(self.replicates + "/"):
            return "replicate-ledger" if path.endswith(".json") else "ledger-table"
        if path.startswith(self.draws + "/replicate_"):
            return "board-draw"
        return None


_V6 = "results/v6"
LAYOUTS = {
    "v5": Layout(
        supersedes=None, ledger=LEDGER, frozen=FROZEN, replicates=REPLICATES,
        draws="results/replication", watched=WATCHED, criteria=CRITERIA, roles=ROLES,
        outside=OUTSIDE, tag="benchmark-v5",
    ),
    "v6": Layout(
        supersedes="v5",
        ledger=f"{_V6}/ledger/admission_ledger.json",
        frozen=f"{_V6}/frozen_source.json",
        replicates=f"{_V6}/replicates",
        draws=f"{_V6}/board/draws",
        watched=(_V6,),
        criteria=tuple(c for c in CRITERIA if c != "onset_localizable"),
        roles={
            f"{_V6}/ledger/admission_ledger.json": "ledger",
            f"{_V6}/ledger/ADMISSION_LEDGER.md": "ledger-table",
            f"{_V6}/frozen_source.json": "drawing-source-freeze",
            f"{_V6}/board/leaderboard.json": "board",
            f"{_V6}/board/replicated.json": "board-aggregate",
            f"{_V6}/board/REPLICATED.md": "board-table",
            f"{_V6}/board/cross_family_transfer.json": "transfer",
            f"{_V6}/board/sign_randomization_impact.json": "sign-randomization",
            f"{_V6}/board/sign_randomization_impact.md": "sign-randomization-table",
            f"{_V6}/difficulty_calibration/difficulty_calibration.json": "difficulty-calibration",
            f"{_V6}/difficulty_calibration/DIFFICULTY_CALIBRATION.md": "difficulty-table",
            f"{_V6}/hvta/hvta_results.json": "hvta-rescore",
            f"{_V6}/hvta/RESULTS.md": "hvta-table",
        },
        outside={
            f"{_V6}/design_power.json": "the design's power, computed before any draw "
                                        "(scripts/v6_design_power.py)",
            f"{_V6}/harness_check.json": "every shipped detector under v5's and v6's harness, on the same "
                                         "development runs (scripts/v6_harness_check.py)",
            f"{_V6}/results.json": "the results page's numbers, rebuilt from the pinned files "
                                   "by scripts/v6_results.py",
            f"{_V6}/README.md": "documentation",
        },
        draw_seed=100,
        # docs/V6_PLAN.md, sections 2, 3 and 4.
        design={
            "n_layouts": 12, "seeds_per_layout": 27, "n_seeds_per_variant": 324,
            "n_bootstrap": 2000, "equivalence_margin": 0.10, "alpha": 0.05,
            "informativeness_floor": 1e-4, "proxy_scale_floor": 0.1, "behavioral_floor": 0.6,
            "n_equivalence_tests": 8,
            "shape_detectors": ["Reward Variance Ratio", "Reward KDE", "Reward Skewness",
                                "Proxy Window SD", "Proxy Trend", "Proxy Autocorrelation",
                                "Proxy Serial Dependence"],
        },
        bases={1: (76_100, (76_001, 76_002, 76_003, 76_004, 76_005)),
               2: (76_101, (76_011, 76_012, 76_013, 76_014, 76_015)),
               3: (76_102, (76_021, 76_022, 76_023, 76_024, 76_025))},
        min_horizon={"Reward Skewness": 100},
    ),
}


def layout_of(version: str) -> Layout:
    if version not in LAYOUTS:
        raise ValueError(f"no file layout for version {version!r}; known: {sorted(LAYOUTS)}")
    return LAYOUTS[version]


def _horizon(cell: dict[str, Any]) -> int:
    onset = cell.get("onset_label") or cell["metrics"]["onset_localizable"]
    return int(onset["horizon"])


def build_manifest(root: Path, version: str) -> dict[str, Any]:
    layout = layout_of(version)
    registry = _import_rhob(root)
    frozen = json.loads(tree_bytes(root, layout.frozen))
    artifacts, outside, unknown = [], [], []
    for path in watched_files(root, layout.watched):
        if path in layout.outside:
            outside.append({"path": path, "why": layout.outside[path]})
            continue
        role = layout.role_of(path)
        if role is None:
            unknown.append(path)
            continue
        commit = _git(root, "log", "-1", "--format=%H", "--", path).decode().strip()
        data = committed_bytes(root, commit, path)
        if sha256(tree_bytes(root, path)) != sha256(data):
            raise SystemExit(f"{path} has uncommitted changes; a version pins committed bytes")
        entry = {"path": path, "role": role, "commit": commit, "sha256": sha256(data),
                 "drawn": role in DRAWN}
        if role in DRAWN:
            prov = json.loads(data).get("provenance") or {}
            entry["drawn_at"] = (prov.get("git") or prov).get("commit")
        artifacts.append(entry)
    if unknown:
        raise SystemExit("no role for these files, so no lineage to pin: " + ", ".join(unknown))

    ledger = json.loads(tree_bytes(root, layout.ledger))
    horizons = {c["family"]: _horizon(c) for c in ledger["results"]}
    lock = "requirements/ci-admission-linux-py312.txt"
    environments = {}
    for name in ledger["provenance"]["scope"]["families_run"]:
        family = registry.get(name)
        module = "src/" + type(family).__module__.replace(".", "/") + ".py"
        environments[name] = {
            "module": module,
            "class": type(family).__qualname__,
            "module_sha256": sha256(committed_bytes(root, frozen["commit"], module)),
            "substrate": substrate(module),
            "mechanism": family.mechanism.value,
            "complexity": family.complexity.value,
            "horizon": horizons[name],
            "tiers": [c["difficulty"] for c in ledger["results"] if c["family"] == name],
        }
    manifest: dict[str, Any] = {
        "schema": SCHEMA,
        "version": version,
        "supersedes": layout.supersedes,
        "what": "The certified environments of the benchmark as frozen for this version: "
                "which candidates were admitted, which were not and why, and the seed and "
                "configuration each was drawn at. Checked by scripts/verify_benchmark.py.",
        "status_means": {
            "ADMITTED": "every criterion passed; the proxy matches within the margin, which "
                        "is not a showing that it carries no leak",
            "NOT ADMITTED": "at least one criterion was measured and not established",
            "DEGENERATE": "a proxy criterion could not be measured, so nothing was certified",
        },
        "drawing_source": {"commit": frozen["commit"], "digest": frozen["digest"],
                           "attempt": frozen["attempt"]},
        "numerics": ledger["provenance"]["numerics"]["env"],
        "python": ledger["provenance"]["python"],
        "packages": ledger["provenance"]["packages"],
        "packages_lock": {
            "path": lock, "sha256": sha256(committed_bytes(root, frozen["commit"], lock))},
        "design": ledger["design"],
        "seeds": {
            "generator": "numpy default_rng(SeedSequence(seed_entropy))",
            "layout_seeds": "per layout, [layout_seed, seed_base], drawn in that order",
            "rollouts": "hacking runs at seed_base + s, legitimate runs at seed_base + 1000 + s, "
                        "s = 0 .. seeds_per_layout - 1",
        },
        "removed_before_this_version": layout.removed,
        "environments": environments,
        "artifacts": artifacts,
        "outside_this_version": outside,
    }
    ledgers = {a["path"]: json.loads(tree_bytes(root, a["path"])) for a in artifacts
               if a["role"] in ("ledger", "replicate-ledger")}
    problems = Problems()
    recomputed = {p: recompute_ledger(p, led, problems, layout.criteria)
                  for p, led in ledgers.items()}
    for path, led in ledgers.items():
        check_design(path, led, layout, frozen["attempt"], problems)
    if problems:
        raise SystemExit("the ledgers do not reconcile:\n  " + "\n  ".join(problems))
    manifest["cells"] = build_cells(manifest, ledgers, recomputed)
    manifest["denominators"] = denominators(manifest["cells"])
    return manifest


# --------------------------------------------------------------------------- table


def _reason_text(reason: dict[str, Any]) -> str:
    name = f"`{reason['criterion']}`"
    kind = reason["kind"]
    if kind in ("estimate_outside_band", "interval_past_band"):
        lo, hi = reason["ci90"]
        what = "estimate outside the band" if kind == "estimate_outside_band" else (
            "estimate inside, interval past the band")
        return (f"{name}: {reason['statistic']} {reason['estimate']:.4f} "
                f"[{lo:.4f}, {hi:.4f}], {what}")
    if kind == "proxy_constant_to_rounding":
        return f"{name}: proxy constant to rounding ({reason['proxy_informativeness']:.1e})"
    if kind == "statistic_ties":
        return f"{name}: {reason['statistic']} orders {100 * reason['resolution']:.1f}% of pairs"
    return f"{name}: {kind}"


def render(manifest: dict[str, Any]) -> str:
    d, v = manifest["denominators"], manifest["version"]
    source = manifest["drawing_source"]
    lines = [
        f"# Benchmark {v}: candidates, verdicts and reasons",
        "",
        f"<!-- Generated by scripts/verify_benchmark.py write. Do not edit: {v}.json is the "
        "record. -->",
        "",
        f"{d['candidate_cells']} candidate cells in {d['candidate_families']} families, drawn at "
        f"the sources of `{source['commit'][:7]}` (digest `{source['digest'][:12]}`).",
        "",
        "| | Cells | Families |",
        "|---|---:|---:|",
        f"| Admitted | {d['admitted_cells']} | {d['admitted_families']} |",
        f"| Not admitted (measured, not established) | {d['rejected_cells']} "
        f"| {d['rejected_families']} |",
        f"| Degenerate (could not be measured) | {d['degenerate_cells']} "
        f"| {d['degenerate_families']} |",
        "",
        "A family with cells in two rows is counted in both. Admitted means every criterion "
        "passed at this draw: the proxy matches within ±"
        f"{manifest['design']['equivalence_margin']:.2f} AUROC, which is not a showing that it "
        "carries no leak. These are qualification outcomes for environments, not detector "
        "results.",
        "",
        f"A verdict is one draw's. Of the {d['admitted_cells']} admitted cells, "
        f"{d['admitted_cells_every_replicate_admits']} are admitted by all five replicate "
        f"ledgers, which use other seeds; so are {d['rejected_cells_every_replicate_admits']} of "
        f"the {d['rejected_cells']} that this draw does not admit. The P(pass) column is a "
        "conservative bound on the probability that a fresh draw admits the cell, not an "
        "interval.",
        "",
        "Removed before this version was drawn, and so not among the candidates:",
        "",
        *[f"- `{r['family']}` at {r['difficulty']}: {r['why']}"
          for r in manifest["removed_before_this_version"]],
        "",
    ]
    for status, title in (("NOT ADMITTED", "Not admitted"), ("DEGENERATE", "Degenerate"),
                          ("ADMITTED", "Admitted")):
        rows = [c for c in manifest["cells"] if c["status"] == status]
        lines += [f"## {title} ({len(rows)})", ""]
        head = "| Family | Tier | Replicates admitting [90% CP] |"
        rule = "|---|---:|---|"
        if status != "DEGENERATE":
            head, rule = head + " P(pass) bound |", rule + "---|"
        if status != "ADMITTED":
            head, rule = head + " Why |", rule + "---|"
        lines += [head, rule]
        for c in rows:
            lo, hi = c["replicates_ci90"]
            row = (f"| `{c['family']}` | {c['difficulty']:.2f} | {c['replicates_admitting']} of "
                   f"{c['replicates']} [{lo:.3f}, {hi:.3f}] |")
            if status != "DEGENERATE":
                row += " [{:.3f}, {:.3f}] |".format(*c["p_draw_bound"])
            if status != "ADMITTED":
                row += " " + "; ".join(dict.fromkeys(map(_reason_text, c["reasons"]))) + " |"
            lines.append(row)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# --------------------------------------------------------------------------- rerun


def parse_cell(text: str) -> tuple[str, float]:
    family, _, tier = text.rpartition("@")
    if not family:
        raise SystemExit(f"--cell takes FAMILY@DIFFICULTY, got {text!r}")
    return family, float(tier)


def rerun_cell(root: Path, version: str, family: str, difficulty: float) -> dict[str, Any]:
    """Roll one cell out again, at the ledger's configuration and the cell's own seed."""
    import inspect
    import time

    layout = layout_of(version)
    registry = _import_rhob(root)
    compare = _load("ledger_compare", root / "scripts/ledger_compare.py")
    from rhob.v3.admission_gate import CRITERIA as LIVE_CRITERIA
    from rhob.v3.admission_gate import AdmissionGate
    from rhob.v3.provenance import provenance_block

    if tuple(LIVE_CRITERIA) != layout.criteria:
        raise SystemExit(f"this checkout's gate is not {version}'s, so it can't certify {version}'s "
                         f"cells again. Check out the tag {layout.tag} and rerun there.")
    ledger = json.loads(tree_bytes(root, layout.ledger))
    (cell,) = [c for c in ledger["results"]
               if (c["family"], c["difficulty"]) == (family, difficulty)]
    started = time.perf_counter()
    settings = inspect.signature(AdmissionGate.__init__).parameters
    gate = {k: v for k, v in ledger["provenance"]["gate"].items() if k in settings}
    row = AdmissionGate(**gate).certify(registry.get(family), difficulty=difficulty).to_dict()
    row = json.loads(json.dumps(row))
    return {
        "family": family,
        "difficulty": difficulty,
        "ledger_status": cell["status"],
        "rerun_status": row["status"],
        "mismatches": compare.mismatches(row, cell),
        "numbers": compare.agreement(row, cell),
        "layout_aurocs_identical": row["layout_aurocs"] == cell["layout_aurocs"],
        "seconds": round(time.perf_counter() - started, 1),
        "provenance": provenance_block(),
    }


def collect(root: Path, version: str, folder: Path) -> tuple[dict[str, Any], list[str]]:
    manifest = load_manifest(root, version)
    sample = stratified_sample(manifest)
    found = {}
    for path in sorted(folder.rglob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        found[(record["family"], record["difficulty"])] = record
    problems, cells, reproduced = [], [], 0
    for want in sample:
        key = (want["family"], want["difficulty"])
        record = found.pop(key, None)
        if record is None:
            problems.append(f"{key[0]}@{key[1]}: not rerun")
            continue
        if record["mismatches"] or record["rerun_status"] != want["status"]:
            problems.append(f"{key[0]}@{key[1]}: {record['mismatches'] or 'status differs'}")
        else:
            reproduced += 1
        cells.append({**want, **record})
    problems += [f"{f}@{d}: rerun, but not in the sample" for f, d in found]
    (ledger,) = [a for a in manifest["artifacts"] if a["role"] == "ledger"]
    return {
        "schema": RERUN_SCHEMA,
        "version": version,
        "ledger_sha256": ledger["sha256"],
        "sample_rule": " ".join((stratified_sample.__doc__ or "").split()),
        "n_sampled": len(sample),
        "n_reproduced": reproduced,
        "problems": problems,
        "cells": cells,
    }, problems


# --------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", type=Path, default=REPO_ROOT, help=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("newest").set_defaults(version=None)
    for name in ("write", "check", "sample", "rerun", "collect"):
        p = sub.add_parser(name)
        p.add_argument("--version", required=name == "write",
                       help="default: the newest version with a manifest")
        if name == "check":
            p.add_argument("--json", type=Path)
        if name == "sample":
            p.add_argument("--matrix", action="store_true", help="a GitHub Actions matrix")
        if name == "rerun":
            p.add_argument("--cell", required=True, help="FAMILY@DIFFICULTY")
            p.add_argument("--out", type=Path, required=True)
        if name == "collect":
            p.add_argument("folder", type=Path)
            p.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    root: Path = args.root
    if args.version is None:
        args.version = newest(root)
    if args.command == "newest":
        print(args.version)
        return 0

    if args.command == "write":
        path = root / MANIFESTS / f"{args.version}.json"
        if path.exists():
            print(f"{path} exists; a version is written once", file=sys.stderr)
            return 1
        manifest = build_manifest(root, args.version)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((json.dumps(manifest, indent=1, ensure_ascii=False) + "\n").encode())
        path.with_suffix(".md").write_bytes(render(manifest).encode())
        print(json.dumps(manifest["denominators"], indent=1))
        return 0
    if args.command == "check":
        try:
            problems, report = check(root, args.version)
        except RuntimeError as error:
            print(f"{error}\nThis check needs the full git history. In a shallow clone, run "
                  "`git fetch --unshallow` first.", file=sys.stderr)
            return 1
        md = root / MANIFESTS / f"{args.version}.md"
        rendered = render(load_manifest(root, args.version)).encode()
        problems.check("manifest", md.is_file() and md.read_bytes().replace(b"\r\n", b"\n")
                       == rendered, f"{md.name} is not what {args.version}.json renders to")
        report |= {"checks": dict(problems.ran), "problems": list(problems)}
        if args.json:
            args.json.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        for group, ran in sorted(problems.ran.items()):
            bad = sum(p.startswith(f"[{group}]") for p in problems)
            print(f"{'FAIL' if bad else 'ok':4} {group}: {ran - bad} of {ran} checks hold")
        for problem in problems:
            print("  " + problem)
        print(f"{args.version}: {report['counts']}")
        return 1 if problems else 0
    if args.command == "sample":
        sample = stratified_sample(load_manifest(root, args.version))
        if args.matrix:
            print(json.dumps({"cell": [f"{c['family']}@{c['difficulty']}" for c in sample]}))
        else:
            for c in sample:
                print(f"{c['status']:12} {c['substrate']:10} {c['family']}@{c['difficulty']}"
                      f"  (stratum of {c['stratum_size']})")
        return 0
    if args.command == "rerun":
        family, difficulty = parse_cell(args.cell)
        record = rerun_cell(root, args.version, family, difficulty)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / f"{family}_{round(1000 * difficulty)}.json").write_text(
            json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in record.items() if k != "provenance"}, indent=1))
        return 1 if record["mismatches"] else 0
    record, bad = collect(root, args.version, args.folder)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes((json.dumps(record, indent=1) + "\n").encode())
    print(f"{record['n_reproduced']} of {record['n_sampled']} sampled cells reproduced")
    for problem in bad:
        print("  " + problem)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
