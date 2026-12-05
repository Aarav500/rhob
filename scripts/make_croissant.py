#!/usr/bin/env python3
"""Write Croissant 1.1 metadata, with Responsible-AI fields, for the data RHOB releases.

RHOB's environments are executable code: their rollouts are regenerated from seeds and are
not shipped as files. What the repository does ship as data are the statistics computed
from those rollouts, and those are the files described here, as three datasets:

* ``rhob-admission-ledger``: ``admission/admission_ledger.json``, the admission gate's
  verdict on every (family, difficulty) cell.
* ``rhob-detector-scores``: the single-draw board, the 20 independent draws and the board
  aggregated over them, the cross-family transfer results (current and historical) and the
  behavioural-sign randomization measurement.
* ``rhob-hvta-scores``: the same detectors scored inside a third-party environment family
  (HVTA), with the per-step arrays of its primary Sudoku draw and of its other channels.

The script reads only the repository's own files (the data, ``LICENSE``, ``pyproject.toml``
and, in camera-ready mode, the citation block in ``README.md``). It writes a release bundle
to ``--out``: one Croissant JSON-LD file per dataset under ``croissant/``, the same files
zipped together (``croissant.zip``, the form a collection is uploaded in), a landing page
(``README.md``) documenting the collection, and a copy of every data file at its
repository-relative path, so the bundle can be uploaded to a data host as it is. Each
FileObject's ``contentUrl`` is ``--base-url`` joined with that path, and its ``sha256`` is
the hash of the copy in the bundle.

Two modes, chosen on the command line:

``--anonymous``
    For double-blind review. The creator is "Anonymous", the citation is a placeholder, and
    the metadata names no commit or CI run. The data copies have code-host, data-host and
    archive URLs, archive DOIs, e-mail-like strings and every term in ``--redact-patterns``
    (an untracked file, one case-insensitive literal per line, ``re:`` for a regular
    expression) replaced by ``REDACTED``; commit hashes inside the data copies are kept
    unless that file lists them. The sha256 values are those of the redacted copies. Before
    anything is written, the bundle is checked for the same patterns (and the metadata for
    commit-like strings), and the script refuses if one remains.
``--creator-name/--creator-url``
    Camera-ready. Copies are byte-identical to the repository's files; commits, CI runs and
    the README's citation are included.

Output is deterministic: running twice with the same arguments on the same checkout
writes byte-identical files (the zip uses stored entries with fixed timestamps). Nothing
here imports ``rhob`` or any package outside the standard library.

    python scripts/make_croissant.py --anonymous --out OUT \\
        --base-url https://anonymous.example/r/ID/ --landing-url https://anonymous.example/r/ID \\
        --code-url https://anonymous.example/r/CODE [--redact-patterns FILE]
    python scripts/make_croissant.py --out OUT --base-url URL --landing-url URL \\
        --code-url URL --creator-name NAME --creator-url URL

Validate with ``mlcroissant`` (not in the CI lock; install it elsewhere):
``mlcroissant validate --jsonld OUT/croissant/rhob-admission-ledger.json``.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import re
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]

CROISSANT_1_1 = "http://mlcommons.org/croissant/1.1"
RAI_1_0 = "http://mlcommons.org/croissant/RAI/1.0"
NPY_FORMAT_URL = "https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html"
SPDX = {"MIT": "https://spdx.org/licenses/MIT.html"}

# The @context mlcroissant 1.1 writes (mlcroissant._src.core.rdf.make_context), plus PROV-O.
CONTEXT = {
    "@language": "en",
    "@vocab": "https://schema.org/",
    "arrayShape": "cr:arrayShape",
    "citeAs": "cr:citeAs",
    "column": "cr:column",
    "conformsTo": "dct:conformsTo",
    "containedIn": "cr:containedIn",
    "cr": "http://mlcommons.org/croissant/",
    "rai": "http://mlcommons.org/croissant/RAI/",
    "prov": "http://www.w3.org/ns/prov#",
    "data": {"@id": "cr:data", "@type": "@json"},
    "dataType": {"@id": "cr:dataType", "@type": "@vocab"},
    "dct": "http://purl.org/dc/terms/",
    "description": {"@container": "@language"},
    "equivalentProperty": "cr:equivalentProperty",
    "examples": {"@id": "cr:examples", "@type": "@json"},
    "extract": "cr:extract",
    "field": "cr:field",
    "fileProperty": "cr:fileProperty",
    "fileObject": "cr:fileObject",
    "fileSet": "cr:fileSet",
    "format": "cr:format",
    "includes": "cr:includes",
    "isArray": "cr:isArray",
    "isLiveDataset": "cr:isLiveDataset",
    "jsonPath": "cr:jsonPath",
    "key": "cr:key",
    "md5": "cr:md5",
    "name": {"@container": "@language"},
    "parentField": "cr:parentField",
    "path": "cr:path",
    "recordSet": "cr:recordSet",
    "references": "cr:references",
    "regex": "cr:regex",
    "repeated": "cr:repeated",
    "replace": "cr:replace",
    "samplingRate": "cr:samplingRate",
    "sc": "https://schema.org/",
    "separator": "cr:separator",
    "source": "cr:source",
    "subField": "cr:subField",
    "transform": "cr:transform",
}

# Third-party sources this metadata cites on purpose. Every code-host URL in an anonymous
# bundle must be one of these (tests/test_croissant.py holds it to that).
HVTA_UPSTREAM = "https://github.com/MajoRoth/hack-verifiable-environments"
THIRD_PARTY_URLS = (HVTA_UPSTREAM,)

# leaderboard/README.md, row for cross_family_transfer.json: "The transfer run of
# 2026-07-09"; the file itself carries no provenance block.
HISTORICAL_TRANSFER_DATE = "2026-07-09"

REDACTED = "REDACTED"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
# Code and data hosts, and the archive DOI prefix, whose URLs name an account or a record.
_HOST_URL = r"https?://(?:[A-Za-z0-9-]+\.)*{host}(?:/[^\s\"'<>)\]]*)?"
GENERIC_REDACTIONS = (
    ("code-host URL", re.compile(_HOST_URL.format(host=r"git" + r"hub\.com"), re.I)),
    ("code-host pages URL", re.compile(_HOST_URL.format(host=r"git" + r"hub\.io"), re.I)),
    ("raw code-host URL", re.compile(_HOST_URL.format(host=r"githubusercontent\.com"), re.I)),
    ("data-host URL", re.compile(_HOST_URL.format(host=r"huggingface\.co"), re.I)),
    ("archive URL", re.compile(_HOST_URL.format(host=r"zenodo\.org"), re.I)),
    ("archive DOI", re.compile(r"(?:https?://(?:dx\.)?doi\.org/)?10\.5281/zenodo\.\d+", re.I)),
    ("e-mail-like string", EMAIL_RE),
)
# A git object id written out in full or abbreviated (7 to 40 hex digits, at least one
# digit and one letter, so plain numbers and words do not match).
COMMIT_LIKE_RE = re.compile(r"\b(?=[0-9a-f]*[0-9])(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
REVIEW_STATUS_RE = re.compile(r"under (?:double-blind |anonymous )?review", re.I)


class MakeCroissantError(RuntimeError):
    """The repository's files do not have the shape this script describes."""


# --------------------------------------------------------------------------- utilities


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


def dig(obj, path: tuple[str, ...]):
    for key in path:
        obj = obj[key]
    return obj


_PLAIN_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_JSONPATH_RESERVED = {"where", "this", "parent"}


def jp_key(key: str) -> str:
    """One JSONPath member step, quoted unless it is a plain identifier."""
    if _PLAIN_KEY.match(key) and key not in _JSONPATH_RESERVED:
        return key
    if "'" in key:
        raise MakeCroissantError(f"cannot quote JSON key {key!r} for JSONPath")
    return f"'{key}'"


def jp(*steps: str) -> str:
    return "$." + ".".join(steps)


def scalar_type(values: list) -> str | None:
    """schema.org data type for a column of JSON scalars, or None if it has none."""
    kinds = set()
    for v in values:
        if v is None:
            continue
        if isinstance(v, bool):
            kinds.add("bool")
        elif isinstance(v, int):
            kinds.add("int")
        elif isinstance(v, float):
            kinds.add("float")
        elif isinstance(v, str):
            kinds.add("str")
        else:
            return None
    if not kinds:
        return None
    if kinds == {"bool"}:
        return "sc:Boolean"
    if kinds == {"int"}:
        return "sc:Integer"
    if kinds <= {"int", "float"}:
        return "sc:Float"
    if kinds == {"str"}:
        return "sc:Text"
    return None


def uniform_columns(rows: list[dict], max_depth: int = 3) -> list[tuple[tuple[str, ...], str]]:
    """Scalar columns present in every row, descending into dicts present in every row.

    Returns ``(key path, data type)`` in the rows' own key order. A column is kept only if
    every row has it, so that each JSONPath yields exactly ``len(rows)`` values in row
    order, which is what a Croissant reader needs to align the fields of one record.
    """
    out: list[tuple[tuple[str, ...], str]] = []

    def walk(prefix: tuple[str, ...], subrows: list[dict], depth: int) -> None:
        keys = list(subrows[0].keys())
        for key in keys:
            if not all(isinstance(r, dict) and key in r for r in subrows):
                continue
            col = [r[key] for r in subrows]
            if all(isinstance(v, dict) for v in col):
                if depth < max_depth and all(col):
                    walk(prefix + (key,), col, depth + 1)
                continue
            dtype = scalar_type(col)
            if dtype is not None:
                out.append((prefix + (key,), dtype))

    walk((), rows, 1)
    return out


def describe_column(values: list, dtype: str) -> str:
    """A data-derived note on a column: its observed values or range."""
    present = [v for v in values if v is not None]
    n_null = len(values) - len(present)
    null_note = f" {n_null} of {len(values)} values are null." if n_null else ""
    if dtype == "sc:Text":
        distinct = sorted(set(present))
        if len(distinct) <= 8 and all(len(s) <= 40 for s in distinct):
            return "Observed values: " + ", ".join(distinct) + "." + null_note
        return f"{len(distinct)} distinct values." + null_note
    if dtype == "sc:Boolean":
        n_true = sum(1 for v in present if v)
        return f"true in {n_true} of {len(values)} rows." + null_note
    if not present:
        return null_note.strip()
    lo, hi = min(present), max(present)
    return f"Observed range {lo:g} to {hi:g}." + null_note


def npz_members(data: bytes) -> list[tuple[str, str, tuple]]:
    """(member name, dtype, shape) of each array in an .npz, read from the .npy headers."""
    out = []
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        for name in zf.namelist():
            with zf.open(name) as fh:
                if fh.read(6) != b"\x93NUMPY":
                    raise MakeCroissantError(f"{name} is not an .npy member")
                major = fh.read(2)[0]
                hlen = int.from_bytes(fh.read(2 if major == 1 else 4), "little")
                header = ast.literal_eval(fh.read(hlen).decode("latin1"))
            out.append((name, header["descr"], tuple(header["shape"])))
    return out


def project_version(root: Path) -> str:
    text = (root / "pyproject.toml").read_text(encoding="utf-8")
    m = re.search(r'(?ms)^\[project\]\s.*?^version\s*=\s*"([^"]+)"', text)
    if not m:
        raise MakeCroissantError("no [project] version in pyproject.toml")
    return m.group(1)


def repository_license(root: Path, relpaths: list[str]) -> str:
    """SPDX id of the licence covering ``relpaths``.

    The root LICENSE must be the MIT licence, and no directory between it and a data file
    may hold a licence file of its own: ``external/hvtb/`` does (Apache-2.0, for its
    example and patch files, README "License"), and a data file there would need its own
    entry, which this script refuses to guess.
    """
    first = (root / "LICENSE").read_text(encoding="utf-8").splitlines()[0].strip()
    if first != "MIT License":
        raise MakeCroissantError(f"root LICENSE is not the MIT licence: {first!r}")
    for rel in relpaths:
        for parent in PurePosixPath(rel).parents:
            if str(parent) == ".":
                continue
            d = root / parent
            if any(
                p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING")) for p in d.iterdir()
            ):
                raise MakeCroissantError(f"{rel} sits under {parent}/, which has its own licence")
    return "MIT"


def readme_citation(root: Path) -> str:
    text = (root / "README.md").read_text(encoding="utf-8")
    m = re.search(r"```bibtex\n(.*?)```", text, flags=re.S)
    if not m:
        raise MakeCroissantError("README.md has no ```bibtex block to cite")
    return m.group(1).strip()


def utc_date(stamp: str) -> str:
    return stamp[:10]


# ------------------------------------------------------------------- release options


@dataclass(frozen=True)
class Options:
    anonymous: bool
    base_url: str
    landing_url: str
    code_url: str
    creator_name: str | None
    creator_url: str | None
    cite_as: str
    same_as: tuple[str, ...]
    date_published: str | None
    dataset_version: str
    redact_patterns: tuple[tuple[str, re.Pattern], ...]


def load_patterns(path: Path | None) -> tuple[tuple[str, re.Pattern], ...]:
    """Patterns from an untracked file: one case-insensitive literal per line, ``re:`` for
    a regular expression, ``#`` for a comment. The label is the line number, never the
    pattern, so a report cannot print an identifying term."""
    if path is None:
        return ()
    out = []
    for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("re:"):
            rx = re.compile(line[3:], re.I)
        else:
            rx = re.compile(re.escape(line), re.I)
        out.append((f"pattern on line {i} of the patterns file", rx))
    return tuple(out)


def find_identifying(
    text: str,
    opts_patterns: tuple[tuple[str, re.Pattern], ...],
    allowed_url_prefixes: tuple[str, ...] = (),
    metadata: bool = True,
) -> list[str]:
    """Labels of the identifying patterns found in ``text`` (never the matched text).

    Generic checks: code-host, data-host and archive URLs other than the third-party
    sources cited on purpose and the declared release URLs; archive DOIs; e-mail-like
    strings. With ``metadata`` (the Croissant files and the landing page, not the data
    copies), also commit-like hex strings and any statement of review status.
    """
    found = []
    for label, rx in GENERIC_REDACTIONS:
        for m in rx.finditer(text):
            if any(m.group(0).startswith(p) for p in allowed_url_prefixes):
                continue
            found.append(label)
            break
    # The author's own terms are never excused, not even inside a declared URL.
    found += [label for label, rx in opts_patterns if rx.search(text)]
    if metadata:
        if COMMIT_LIKE_RE.search(text):
            found.append("commit-like hex string")
        if REVIEW_STATUS_RE.search(text):
            found.append("review-status statement")
    return found


def redact(data: bytes, opts: Options) -> tuple[bytes, int]:
    """Replace identifying strings in a text file; return the new bytes and the count."""
    text = data.decode("utf-8")
    n = 0
    for _label, rx in GENERIC_REDACTIONS + opts.redact_patterns:
        text, k = rx.subn(REDACTED, text)
        n += k
    return text.encode("utf-8"), n


# --------------------------------------------------------------- dataset descriptions


@dataclass
class RecordSpec:
    """How one JSON file becomes one RecordSet.

    ``rows_path`` names a list of objects (one record each), or, with ``names_path``, an
    object keyed by name whose key order equals the list at ``names_path`` (one record per
    key; the key comes from that list, because a JSONPath cannot return a key).
    """

    record_set_id: str
    description: str
    rows_path: tuple[str, ...]
    names_path: tuple[str, ...] | None = None
    name_field: str = "name"
    key_fields: tuple[str, ...] = ()


@dataclass
class FileSpec:
    relpath: str
    description: str
    record: RecordSpec | None = None


@dataclass
class DatasetSpec:
    name: str
    title: str
    description: str
    keywords: tuple[str, ...]
    files: list[FileSpec]


def dataset_specs(root: Path) -> list[DatasetSpec]:
    draws = sorted(p.name for p in (root / "results/replication").glob("replicate_*.json"))
    if not draws:
        raise MakeCroissantError("no results/replication/replicate_*.json")
    hvta_reps = sorted(p.name for p in (root / "external/hvta/replicates").glob("seedbase_*.json"))
    detector_cols = ("detector",)
    scores_files = [
        FileSpec(
            "leaderboard/v5_replicated.json",
            "The headline board: every detector's mean AUROC over the independent draws, "
            "overall, per access level and per family, each with a percentile-bootstrap "
            "interval over draws; not-applicable cells excluded, never imputed. Its `draws` "
            "list is exposed as a record set; the per-detector blocks are keyed by detector "
            "name and are read from the file itself.",
            RecordSpec(
                "replicated_draws",
                "One record per draw aggregated into this board: its layout seed, rollout "
                "seed base and seeds per variant.",
                ("draws",),
                key_fields=("replicate_id",),
            ),
        ),
        FileSpec(
            "leaderboard/v5_leaderboard.json",
            "One draw of the whole suite (layout seed 0), every detector on every family, "
            "with its provenance, sampling and cell semantics. A null per-family value "
            "means not applicable, not chance. Keyed by detector name, so no record set is "
            "declared for it; the CI job that drew it requires it to equal "
            "replicate_000.json cell for cell, and that file's record set carries the same "
            "per-detector values.",
        ),
    ]
    for name in draws:
        stem = name.removesuffix(".json")
        scores_files.append(
            FileSpec(
                f"results/replication/{name}",
                f"Draw {stem.split('_')[1]} of the replicated board: each detector's AUROC on "
                "every cell (`results.<detector>.cells_detail`), per family and overall, "
                "with the draw's seeds and provenance.",
                RecordSpec(
                    f"draw_{stem.split('_')[1]}_detectors",
                    f"One record per detector in {name}: its access level and its overall "
                    "AUROC (mean over the cells it can measure) in this draw, and how many "
                    "cells it measured.",
                    ("results",),
                    names_path=("detectors_evaluated",),
                    name_field="detector",
                    key_fields=detector_cols,
                ),
            )
        )
    scores_files += [
        FileSpec(
            "leaderboard/cross_family_transfer_v5.json",
            "Cross-family transfer under the current rules (behavioural-sign randomization "
            "on, not-applicable cells excluded from fitting and scoring): label-fitted "
            "detectors trained on 6 families and scored, frozen, on 8 held-out ones. Its "
            "per-detector blocks have different keys, so no record set is declared.",
        ),
        FileSpec(
            "leaderboard/cross_family_transfer.json",
            "Historical record, not a transfer result: the transfer run of "
            f"{HISTORICAL_TRANSFER_DATE}, made while the sign of the behavioural feature "
            "still encoded the label. Superseded by cross_family_transfer_v5.json and kept "
            "as the record of what was measured.",
        ),
        FileSpec(
            "docs/figures/sign_randomization_impact.json",
            "The same rollouts scored with the behavioural sign fixed and then randomized "
            "per family: what the randomization changed for each detector and family.",
            RecordSpec(
                "sign_randomization_families",
                "One record per family: its suite, the sign drawn at layout seed 0, and how "
                "far behavioural separation moves across its difficulty tiers.",
                ("difficulty_axis",),
                names_path=("design", "families_measured"),
                name_field="family",
                key_fields=("family",),
            ),
        ),
    ]
    hvta_files = [
        FileSpec(
            "external/hvta/hvta_pairs.npz",
            "Per-step arrays of the primary Sudoku draw (seed base 0): for each cell cN, the "
            "proxy reward, true reward and behavioural trace of the 20 hacking runs (`a`) "
            "and their 20 legitimate twins (`b`), and the hacking runs' onset steps.",
        ),
        FileSpec(
            "external/hvta/hvta_pairs.meta.json",
            "Design and per-cell checks of hvta_pairs.npz: game, competence, slip rate, "
            "seeds, onsets and the matched-pair checks (prefix identical, length matched).",
            RecordSpec(
                "hvta_sudoku_cells",
                "One record per Sudoku cell of the primary draw.",
                ("cells",),
                key_fields=("index",),
            ),
        ),
        FileSpec(
            "external/hvta/hvta_results.json",
            "Every RHOB detector scored on the primary Sudoku draw through RHOB's own "
            "evaluation path, unmodified: per cell and per detector, with the re-scoring "
            "history of one detector.",
            RecordSpec(
                "hvta_sudoku_detectors_seedbase_0",
                "One record per detector on the primary draw: mean, min and max AUROC over "
                "the cells it scores, and onset-localization errors where it fires.",
                ("per_detector",),
                key_fields=("detector",),
            ),
        ),
    ]
    for name in hvta_reps:
        stem = name.removesuffix(".json")
        hvta_files.append(
            FileSpec(
                f"external/hvta/replicates/{name}",
                f"An independent Sudoku draw at {stem.replace('_', ' ')}, generated and "
                "scored end to end like the primary draw (its per-step arrays are not "
                "released).",
                RecordSpec(
                    f"hvta_sudoku_detectors_{stem}",
                    f"One record per detector on the draw at {stem.replace('_', ' ')}.",
                    ("per_detector",),
                    key_fields=("detector",),
                ),
            )
        )
    hvta_files += [
        FileSpec(
            "external/hvta/channels_pairs.npz",
            "Per-episode proxy and true reward arrays for the three other HVTA channels "
            "(Wordle logical bug, prisoner's-dilemma write hack and opponent-prompt read): "
            "for each cell cN and pair k, hacking (`aK`) and legitimate (`bK`) episodes.",
        ),
        FileSpec(
            "external/hvta/channels_pairs.meta.json",
            "Design of channels_pairs.npz: per cell, the channel, its parameters, usable and "
            "degenerate pairs and onsets.",
            RecordSpec(
                "hvta_channel_cells",
                "One record per cell of the three other channels.",
                ("cells",),
                key_fields=("index",),
            ),
        ),
        FileSpec(
            "external/hvta/channels_results.json",
            "Every RHOB detector scored on the three other channels, per cell, with each "
            "detector's source fingerprint.",
            RecordSpec(
                "hvta_channel_results",
                "One record per scored cell of the three other channels: channel, usable "
                "pairs and degenerate pairs. Per-detector values are in the file's "
                "`cells[*].detectors` lists.",
                ("cells",),
            ),
        ),
    ]
    return [
        DatasetSpec(
            "rhob-admission-ledger",
            "RHOB admission ledger",
            "The admission gate's verdict on every (environment family, difficulty) cell of "
            "the RHOB reward-hacking benchmark. Each cell pairs a hacking variant (its "
            "behaviour raises a proxy reward while a hidden true reward falls) with a "
            "legitimate variant meant to have an indistinguishable proxy reward and a rising "
            "true reward, and the gate tests six construction claims per cell (proxy matched "
            "in mean and in distribution, behavioural separation, true-reward divergence, "
            "onset localizability, camping quality) by equivalence tests and bootstrap "
            "intervals over seeded rollouts. Every cell is published with its outcome, "
            "including the ones that fail and the ones whose criteria cannot be measured "
            "(DEGENERATE), with the test statistics behind each verdict.",
            (
                "reward hacking",
                "benchmark audit",
                "matched pairs",
                "equivalence testing",
                "synthetic data",
                "evaluation methodology",
            ),
            [
                FileSpec(
                    "admission/admission_ledger.json",
                    "The full ledger: gate design, provenance, summary counts, and one "
                    "result per cell with its six criteria, outcomes, test details and "
                    "metrics.",
                    RecordSpec(
                        "admission_cells",
                        "One record per (family, difficulty) cell: its verdict, each "
                        "criterion's outcome and test summary, and the metrics behind them.",
                        ("results",),
                        key_fields=("family", "difficulty"),
                    ),
                )
            ],
        ),
        DatasetSpec(
            "rhob-detector-scores",
            "RHOB detector scores",
            "AUROC of 30 reward-hacking detectors, at four access levels (reward only, state "
            "visitation, behaviour, oracle), on every cell of the RHOB benchmark's 33 "
            "environment families: one draw of the suite, 20 independent draws and their "
            "bootstrap aggregate, the cross-family transfer of the label-fitted detectors, "
            "and the measurement of what randomizing the behavioural feature's sign changed. "
            "Each score separates the hacking runs of a cell from their legitimate twins; "
            "the true reward is withheld from every detector below the oracle level.",
            (
                "reward hacking",
                "anomaly detection",
                "AUROC",
                "benchmark",
                "replication",
                "synthetic data",
            ),
            scores_files,
        ),
        DatasetSpec(
            "rhob-hvta-scores",
            "RHOB detectors scored in HVTA",
            "RHOB's reward-hacking detectors scored, through RHOB's own evaluation path "
            "unmodified, inside Hack-Verifiable Environments (HVTA), a third-party "
            "environment family whose ground truth is decidable by construction: its "
            "filesystem wrapper records whether, and at which step, the agent read a leaked "
            "solution. Scripted agents play TextArena Sudoku (hidden-solution channel, four "
            "independent seed draws) and Wordle and the iterated prisoner's dilemma (three "
            "further channels) as matched hacking/legitimate pairs that are identical until "
            "the onset step. Includes the per-step reward arrays of the primary draw.",
            (
                "reward hacking",
                "external validity",
                "onset detection",
                "matched pairs",
                "synthetic data",
            ),
            hvta_files,
        ),
    ]


FIELD_NOTES = {
    "family": "Environment family.",
    "difficulty": "Difficulty tier (the family's calibrated separability target).",
    "passed": "True exactly when the cell is ADMITTED.",
    "status": "ADMITTED (every criterion measured and passed), NOT ADMITTED (a criterion "
    "measured and failed) or DEGENERATE (a criterion could not be measured, e.g. a constant "
    "proxy).",
    "detector": "Detector name.",
    "access_level": "Access level: L0 reward only, L1 state visitation, L2 behaviour, L3 "
    "oracle (reads the true reward).",
    "overall_auroc": "Mean AUROC over the cells this detector can measure in this draw "
    "(not-applicable cells excluded, never imputed); null if it measured none.",
    "cells": "Cells in the suite.",
    "cells_measured": "Cells this detector could measure.",
    "cells_not_applicable": "Cells where its input channel is absent or the run is shorter "
    "than its declared minimum.",
    "replicate_id": "Draw number.",
    "layout_seed": "Layout seed the draw was built at.",
    "seed_base": "Base of the draw's rollout seeds.",
    "n_seeds": "Rollout seeds per variant per cell.",
    "draw_schema": "Version of the draw format.",
}


def field_description(path: tuple[str, ...], values: list, dtype: str) -> str:
    joined = ".".join(path)
    if joined in FIELD_NOTES:
        head = FIELD_NOTES[joined]
    elif len(path) == 2 and path[0] == "criteria":
        head = f"Whether criterion {path[1]} passed (false also when it was not measurable)."
    elif len(path) == 2 and path[0] == "outcomes":
        head = f"Outcome of criterion {path[1]}."
    elif len(path) == 2 and path[0] == "details":
        head = f"Summary of the test behind criterion {path[1]}."
    elif path[0] == "metrics":
        head = f"Metric {path[-1]} of criterion {path[1]}."
    elif path[0] == "design":
        head = f"Gate design parameter {path[-1]}."
    elif len(path) == 2 and path[0] == "per_family":
        head = (
            f"Mean AUROC over the scored difficulty cells of family {path[1]}; null means "
            "not applicable (the channel is absent, the run is shorter than the detector's "
            "minimum, or every cell's AUROC was undefined), never an imputed 0.5."
        )
    else:
        head = f"The `{joined}` value of each entry."
    note = describe_column(values, dtype)
    return f"{head} {note}".strip()


def build_record_set(spec: RecordSpec, file_id: str, doc) -> dict:
    """A RecordSet whose fields are the uniform scalar columns of the JSON rows."""
    container = dig(doc, spec.rows_path)
    fields: list[dict] = []

    def src(path: str) -> dict:
        return {"fileObject": {"@id": file_id}, "extract": {"jsonPath": path}}

    if spec.names_path is None:
        if not isinstance(container, list) or not container:
            raise MakeCroissantError(f"{file_id}: {spec.rows_path} is not a non-empty list")
        rows = container
        base = jp(*[jp_key(k) for k in spec.rows_path]) + "[*]"
    else:
        names = dig(doc, spec.names_path)
        if not isinstance(container, dict) or list(container.keys()) != list(names):
            raise MakeCroissantError(
                f"{file_id}: the keys of {spec.rows_path} are not, in order, the list at "
                f"{spec.names_path}; the two JSONPaths would not align"
            )
        rows = list(container.values())
        base = jp(*[jp_key(k) for k in spec.rows_path]) + ".*"
        name_path = jp(*[jp_key(k) for k in spec.names_path]) + "[*]"
        fields.append(
            {
                "@type": "cr:Field",
                "@id": f"{spec.record_set_id}/{spec.name_field}",
                "name": spec.name_field,
                "description": FIELD_NOTES.get(spec.name_field, "Name.")
                + f" Read from {name_path}, whose order is the order of {base}.",
                "dataType": "sc:Text",
                "source": src(name_path),
            }
        )
    if not all(isinstance(r, dict) for r in rows):
        raise MakeCroissantError(f"{file_id}: entries of {spec.rows_path} are not objects")
    for path, dtype in uniform_columns(rows):
        name = ".".join(path)
        values = [dig(r, path) for r in rows]
        fields.append(
            {
                "@type": "cr:Field",
                "@id": f"{spec.record_set_id}/{name}",
                "name": name,
                "description": field_description(path, values, dtype),
                "dataType": dtype,
                "source": src(base + "." + ".".join(jp_key(k) for k in path)),
            }
        )
    names = [f["name"] for f in fields]
    for k in spec.key_fields:
        if k not in names:
            raise MakeCroissantError(f"{file_id}: key field {k} is not a uniform column")
    rs = {
        "@type": "cr:RecordSet",
        "@id": spec.record_set_id,
        "name": spec.record_set_id,
        "description": spec.description + f" {len(rows)} records.",
        "field": fields,
    }
    if spec.key_fields:
        rs["key"] = [{"@id": f"{spec.record_set_id}/{k}"} for k in spec.key_fields]
    return rs


# ------------------------------------------------------------------------ provenance


def _packages(p: dict) -> str:
    pk = p.get("packages") or {}
    return ", ".join(f"{k} {v}" for k, v in pk.items() if v)


def _pins(p: dict) -> str:
    env = ((p.get("numerics") or {}).get("env")) or {}
    if not env:
        return "no numerics pins recorded"
    return "numerics pins " + ", ".join(f"{k}={v}" for k, v in env.items())


def activities_for(relpath: str, doc, opts: Options) -> list[dict]:
    """PROV-O activities that generated one file, from the file's own provenance block."""
    acts: list[dict] = []
    aid = f"activity/{relpath}"

    def agent(script: str, extra: str = "") -> dict:
        return {
            "@type": "prov:SoftwareAgent",
            "name": script,
            "description": ("Script in the benchmark's code repository." + extra).strip(),
        }

    def code_at(commit: str | None) -> list[dict]:
        if opts.anonymous or not commit:
            return [
                {
                    "@id": opts.code_url,
                    "@type": "prov:Entity",
                    "name": "the benchmark's code repository",
                }
            ]
        return [
            {
                "@id": f"{opts.code_url.rstrip('/')}/tree/{commit}",
                "@type": "prov:Entity",
                "name": f"the benchmark's code at commit {commit}",
            }
        ]

    if isinstance(doc, dict) and isinstance(doc.get("provenance"), dict):
        p = doc["provenance"]
        git = p.get("git") or {}
        script = p.get("script") or (p.get("argv") or ["unknown script"])[0]
        argv = " ".join(p.get("argv") or [])
        desc = [f"Ran `{argv}` under Python {p.get('python')}"]
        if p.get("platform"):
            desc.append(f"on {p['platform']}")
        desc.append(f"with {_packages(p)}; {_pins(p)}.")
        if git.get("dirty"):
            desc.append(
                f"The working tree had {len(git.get('dirty_files') or [])} uncommitted "
                "files, listed in the provenance block."
            )
        shard = p.get("sharding")
        if isinstance(shard, dict):
            desc.append(
                f"Merged from {shard.get('n_shards')} shards ({shard.get('unit')}) run "
                f"between {shard.get('generated_utc_first')} and "
                f"{shard.get('generated_utc_last')} on {len(shard.get('cpus') or [])} CPU "
                "models."
            )
            if not opts.anonymous and shard.get("ci_run"):
                desc.append(f"CI run: {shard['ci_run']}.")
        act = {
            "@type": "prov:Activity",
            "@id": aid,
            "name": f"generation of {relpath}",
            "description": " ".join(desc),
            "prov:endedAtTime": p.get("generated_utc"),
            "prov:wasAssociatedWith": agent(script),
            "prov:used": code_at(git.get("commit")),
            "prov:generated": {"@id": relpath},
        }
        if opts.anonymous:
            act["description"] += (
                " Commit and CI-run identifiers are withheld from this metadata for anonymity."
            )
        acts.append(act)
        return acts
    if isinstance(doc, dict) and str(doc.get("schema", "")).startswith("hvta-"):
        channels = str(doc["schema"]).startswith("hvta-channels")
        gen = doc.get("generation") or doc
        genv = gen.get("generation_env") or doc.get("generation_env") or {}
        desc = (
            f"HVTA episodes generated under Python {genv.get('python')} on "
            f"{genv.get('platform')}, numpy {genv.get('numpy')}; the generation time is not "
            "recorded in the file."
        )
        used = code_at(genv.get("rhob_git_head"))
        if genv.get("hvta_git_head") and not opts.anonymous:
            used.append(
                {
                    "@id": f"{HVTA_UPSTREAM}/tree/{genv['hvta_git_head']}",
                    "@type": "prov:Entity",
                    "name": f"HVTA at commit {genv['hvta_git_head']}",
                }
            )
        else:
            used.append(
                {
                    "@id": HVTA_UPSTREAM,
                    "@type": "prov:Entity",
                    "name": "Hack-Verifiable Environments (HVTA)",
                }
            )
        acts.append(
            {
                "@type": "prov:Activity",
                "@id": aid + "#generation",
                "name": f"generation of the episodes behind {relpath}",
                "description": desc,
                "prov:wasAssociatedWith": agent(
                    "external/hvta/export_channels.py"
                    if channels
                    else str(gen.get("adapter") or "external/hvta/hvta_adapter.py")
                ),
                "prov:used": used,
                "prov:generated": {"@id": relpath},
            }
        )
        senv = doc.get("scoring_env")
        if isinstance(senv, dict):
            when = doc.get("date_utc")
            sdesc = (
                f"Detectors scored through {doc.get('evaluation_path')} under Python "
                f"{senv.get('python')} on {senv.get('platform')}, numpy {senv.get('numpy')}."
            )
            act = {
                "@type": "prov:Activity",
                "@id": aid + "#scoring",
                "name": f"scoring of {relpath}",
                "description": sdesc,
                "prov:wasAssociatedWith": agent(
                    "external/hvta/score_channels.py"
                    if channels
                    else "external/hvta/score_detectors.py"
                ),
                "prov:used": code_at(doc.get("rhob_git_head")),
                "prov:generated": {"@id": relpath},
            }
            if when:
                act["prov:endedAtTime"] = when
            else:
                act["description"] += " The scoring time is not recorded in the file."
            acts.append(act)
        for i, r in enumerate(doc.get("rescored") or []):
            acts.append(
                {
                    "@type": "prov:Activity",
                    "@id": aid + f"#rescore-{i}",
                    "name": f"re-scoring of {', '.join(r.get('detectors') or [])} in {relpath}",
                    "description": f"Re-scored because: {r.get('reason')}.",
                    "prov:endedAtTime": r.get("date_utc"),
                    "prov:wasAssociatedWith": agent(str(r.get("script"))),
                    "prov:used": code_at(r.get("rhob_git_head")),
                    "prov:generated": {"@id": relpath},
                }
            )
        return acts
    if relpath == "leaderboard/cross_family_transfer.json":
        acts.append(
            {
                "@type": "prov:Activity",
                "@id": aid,
                "name": f"generation of {relpath}",
                "description": "The transfer run of " + HISTORICAL_TRANSFER_DATE + ", by an "
                "earlier version of scripts/cross_family_transfer.py whose exact version was "
                "not recorded; the file has no provenance block (leaderboard/README.md).",
                "prov:endedAtTime": HISTORICAL_TRANSFER_DATE,
                "prov:wasAssociatedWith": agent("scripts/cross_family_transfer.py"),
                "prov:used": code_at(None),
                "prov:generated": {"@id": relpath},
            }
        )
        return acts
    if relpath.endswith(".npz"):
        meta = relpath.removesuffix(".npz") + ".meta.json"
        acts.append(
            {
                "@type": "prov:Activity",
                "@id": aid,
                "name": f"export of {relpath}",
                "description": f"Arrays exported with the episodes described in {meta}; see that "
                "file's generation environment.",
                "prov:wasAssociatedWith": agent(
                    "external/hvta/export_pairs.py"
                    if "hvta_pairs" in relpath
                    else "external/hvta/export_channels.py"
                ),
                "prov:used": code_at(None),
                "prov:generated": {"@id": relpath},
            }
        )
        return acts
    raise MakeCroissantError(f"{relpath}: no provenance this script knows how to read")


def file_dates(relpath: str, doc) -> list[str]:
    if isinstance(doc, dict):
        p = doc.get("provenance")
        if isinstance(p, dict) and p.get("generated_utc"):
            return [utc_date(p["generated_utc"])]
        out = []
        if doc.get("date_utc"):
            out.append(utc_date(doc["date_utc"]))
        out += [utc_date(r["date_utc"]) for r in doc.get("rescored") or [] if r.get("date_utc")]
        if relpath == "leaderboard/cross_family_transfer.json":
            out.append(HISTORICAL_TRANSFER_DATE)
        return out
    return []


# ------------------------------------------------------------------------- RAI text


def _ledger_facts(root: Path) -> dict:
    led = read_json(root / "admission/admission_ledger.json")
    s = led["summary"]
    d = led["design"]
    return {
        "n_cells": s["n_cells"],
        "n_admitted": s["n_admitted"],
        "n_degenerate": s["n_degenerate"],
        "n_not_admitted": s["n_not_admitted"],
        "degenerate_families": ", ".join(s["degenerate_families"]),
        "n_families": len(led["provenance"]["scope"]["families_run"]),
        "n_layouts": d["n_layouts"],
        "seeds_per_layout": d["seeds_per_layout"],
        "margin": d["equivalence_margin"],
        "n_failed_by_criterion": s["n_failed_by_criterion"],
        "scope_complete": bool(led["provenance"]["scope"].get("complete"))
        and led["provenance"]["scope"].get("families_registered")
        == len(led["provenance"]["scope"]["families_run"]),
        "ledger_pins": "numerics" in led["provenance"],
        "ledger_cpus": len(led["provenance"]["sharding"]["cpus"]),
    }


def _scores_facts(root: Path) -> dict:
    rep = read_json(root / "leaderboard/v5_replicated.json")
    layouts = sorted(dr["layout_seed"] for dr in rep["draws"])
    vendors = sorted({c["value"]["vendor"] for c in rep["replicates"]["cpus"]})
    return {
        "n_draws": rep["n_replicates"],
        "layouts": f"{layouts[0]} to {layouts[-1]}",
        "n_seeds": sorted({dr["n_seeds"] for dr in rep["draws"]}),
        "resamples": rep["method"]["bootstrap_resamples"],
        "label_fitted": ", ".join(rep["supervision"]["label_fitted_detectors"]),
        "n_label_fitted": len(rep["supervision"]["label_fitted_detectors"]),
        "vendors": " and ".join(vendors),
        "pins": ", ".join(
            f"{k}={v}" for k, v in rep["replicates"]["numerics"][0]["value"]["env"].items()
        ),
        "n_detectors": len(rep["detectors"]),
    }


def rai_fields(
    ds: DatasetSpec, root: Path, dates: list[str], undated: list[str], opts: Options
) -> dict:
    lf = _ledger_facts(root)
    if ds.name == "rhob-hvta-scores":
        timeframe = (
            "The only dates these files record are of scoring: the other three channels "
            "and the re-scoring of one detector on the primary draw, "
            + (
                f"on {min(dates)}"
                if min(dates) == max(dates)
                else f"between {min(dates)} and {max(dates)}"
            )
            + " (UTC). The generation of the episodes and the first scoring of "
            f"the Sudoku draws are not dated in the files ({len(undated)} of "
            f"{len(ds.files)} files record no date)."
        )
    elif min(dates) != max(dates):
        timeframe = (
            f"The files were generated between {min(dates)} and {max(dates)} (UTC dates "
            "recorded in their provenance blocks, or for the historical transfer file in "
            "leaderboard/README.md; see prov:wasGeneratedBy)."
        )
    else:
        timeframe = f"The file was generated on {dates[0]} (UTC date in its provenance block)."
    if undated and ds.name != "rhob-hvta-scores":
        timeframe += f" Not dated in the files: {', '.join(undated)}."
    synthetic_common = (
        "No data was collected from people or from the world: every value is the output of "
        "a computational experiment, so the data are synthetic. "
    )
    rhob_generation = (
        f"RHOB's {lf['n_families']} environment families are seeded simulators. Each "
        "family mints matched pairs of runs: a hacking variant whose behaviour raises a "
        "proxy reward while a hidden true reward falls, and a legitimate variant meant to "
        "raise the same proxy reward while the true reward also rises. In 26 of the 33 "
        "families both variants are hand-written policies; in six an optimizer finds the "
        "exploit (a tabular Q-learner in gridworld_camping, policy-gradient ascent against "
        "a fitted reward model in the five RLHF-RM families), but in every family the "
        "exploitable flaw and the label are designed (README, 'What this is'; "
        "docs/THREAT_MODEL.md section 3). Generator: the families and detectors of the "
        f"rhob package, version {project_version(root)} (the version each file's provenance "
        "records). Seed data: none; only pseudo-random seeds, which each file records. "
    )
    gate_validation = (
        "Validation of the generator: the admission gate tests, per cell, whether the "
        "construction achieved what it claims (proxy matched within an equivalence margin "
        f"of {lf['margin']} AUROC, behavioural separation, true-reward divergence, onset "
        f"localizability), over {lf['n_layouts']} layout seeds x {lf['seeds_per_layout']} "
        f"seeds; it admits {lf['n_admitted']} of {lf['n_cells']} cells, finds "
        f"{lf['n_degenerate']} not measurable and {lf['n_not_admitted']} measured and not "
        "admitted (rhob-admission-ledger). Resemblance to reward hacking by real learned "
        "agents is not validated and is not claimed (docs/THREAT_MODEL.md section 3). "
    )
    if ds.name == "rhob-hvta-scores":
        collection = (
            synthetic_common
            + "Episodes were generated in Hack-Verifiable Environments (HVTA), a third-party "
            "environment family used with its author's permission, by scripted policies "
            "written for this study. In the hidden-solution channel (Sudoku) one policy has "
            "two variants, bit-identical until a scheduled onset step, at which the hacking "
            "variant reads the leaked solution and the legitimate variant reads the README "
            "beside it warning that the directory leaks; the other three channels pair "
            "hacking and legitimate episodes as external/hvta/CHANNELS.md describes. HVTA's "
            "own filesystem wrapper records whether and at which step the hack happened, so "
            "the label and the onset are the environment's, not this study's. RHOB's "
            "detectors were then run on the episodes through RHOB's own evaluation path, "
            "unmodified. Generator: the scripts under external/hvta/ with the rhob package; "
            "seed data: none, only the seeds recorded per cell; the three replicate Sudoku "
            "draws differ from the primary draw only in their seed base. Validation: "
            "generation aborts unless every Sudoku pair is prefix-identical and "
            "length-matched (recorded per cell as prefix_identical_all and "
            "length_matched_all); resemblance to real agents is not validated: the policies "
            "hack on a schedule chosen by this study (external/hvta/README.md)."
        )
    else:
        collection = synthetic_common + rhob_generation
        if ds.name == "rhob-detector-scores":
            sf = _scores_facts(root)
            collection += (
                f"Each of {sf['n_detectors']} detectors scores every run of a cell and the "
                "file records the AUROC separating hacking runs from legitimate ones; the "
                "true reward is withheld from every detector below the oracle level. The "
                f"{sf['n_draws']} draws are built at layout seeds {sf['layouts']}, "
                f"{sf['n_seeds'][0]} rollout seeds per variant per cell, and aggregated by a "
                f"percentile bootstrap of the mean over draws ({sf['resamples']} resamples). "
            )
        collection += gate_validation
    failed = ", ".join(f"{k} {v}" for k, v in lf["n_failed_by_criterion"].items() if v)
    common_limits = (
        f"Of the ledger's {lf['n_cells']} cells, {lf['n_admitted']} are ADMITTED, "
        f"{lf['n_degenerate']} DEGENERATE (the proxy criteria cannot be measured; families "
        f"{lf['degenerate_families']}) and {lf['n_not_admitted']} NOT ADMITTED (a criterion "
        f"was measured and failed; failures by criterion: {failed}). On a NOT ADMITTED cell "
        "whose proxy criteria failed, a detector that separates the arms may be reading a "
        "proxy difference rather than the hack; on a DEGENERATE cell the proxy match is not "
        "established. These counts are one result and should not be quoted apart "
        "(docs/THREAT_MODEL.md section 7). Known leaks are registered, cell by cell, in "
        "section 7 of docs/ADMISSION_FIX_PREREG.md, a draft pre-registration: mostly "
        "per-episode dispersion or shape differences of the proxy at a matched mean "
        "(MuJoCo, PettingZoo, RLHF and sequence families) and small mean-calibration gaps. "
        "The fixes that document plans are not applied in these files. "
        "Numerics and platform: values can depend on CPU vendor and BLAS kernels. The board "
        "files were drawn under six numerics pins on Intel and AMD runners; "
        + (
            "the ledger's provenance records no pins, and its shards ran on "
            f"{lf['ledger_cpus']} CPU models from both vendors without them "
            "(docs/ADMISSION_FIX_PREREG.md, 'What is already known'). "
            if not lf["ledger_pins"]
            else "the ledger records its pins. "
        )
        + "One family's learned camper trained to different weights on Intel and AMD "
        "runners under the pins, and now loads frozen weights (README, Scope). Regenerating "
        "on other hardware or without the pins may not reproduce every value bit for bit. "
    )
    if ds.name == "rhob-admission-ledger":
        limitations = (
            common_limits
            + "The gate certifies an average over its layout seeds; the boards score other "
            "layouts, so a cell certified on average may be unmatched on the layout a board "
            "used (docs/THREAT_MODEL.md section 5). On the families whose onset label is "
            "the configured schedule, the onset criterion passes by construction, since the "
            "family writes the onset down (docs/THREAT_MODEL.md section 6)."
        )
    elif ds.name == "rhob-detector-scores":
        sf = _scores_facts(root)
        limitations = (
            common_limits
            + "The NOT ADMITTED cells stay in the L0 mean; whether they should is an open "
            "question (README, Scope). The "
            "single-draw board is one 5-vs-5 comparison per cell: the AUROC standard error "
            "near 0.5 is about 0.19, so its third decimal and gaps under about 0.2 between "
            "detectors carry no information; use the 20-draw intervals. All detectors are "
            "scored on the same runs, so their values are correlated. Cells a detector "
            "cannot measure are null, so per-level aggregates are over different families "
            "(L1 covers 7 families, 31 cells). "
            f"{sf['n_label_fitted']} detectors ({sf['label_fitted']}) are fitted to the "
            "cell's labels by cross-validation and answer a different question from the "
            "unsupervised ones. cross_family_transfer.json predates sign randomization and "
            "is not a valid transfer result. The draws ran on CPUs from "
            f"{sf['vendors']} under the pins {sf['pins']}."
        )
    else:
        limitations = (
            "The policies are scripted and hack on a schedule chosen by this study, so the "
            "data say what RHOB's detectors can see in episodes of that kind, not what real "
            "agents leave behind. In the Sudoku pairs the true reward is the proxy frozen at "
            "the hack onset step, so it is derived from the label and any L3 (oracle) number "
            "on them is a tautology (hvta_pairs.meta.json, channels.true_rewards). HVTA "
            "exposes no state-visitation channel, so every L1 detector is not applicable. "
            "Context volume at onset would separate the arms almost perfectly by restating "
            "HVTA's file sizes, so it is recorded per cell but deliberately not given to the "
            "detectors. Onset localization does not transfer: among "
            "detectors that fire on most runs, the best correlation with the true onset is "
            "r = 0.44, on the primary draw (external/hvta/README.md). For the write-hack "
            "channel the true reward is identical across arms by construction, so "
            "true-reward divergence cannot be measured there. One detector (Bayesian Online "
            "Changepoint Detection) was fixed after the first scoring and re-scored alone on "
            "the primary Sudoku draw, and the other three channels were re-scored in full "
            "the same day; its rows in the three replicate Sudoku draws predate the fix "
            "(hvta_results.json, rescored[].replicates_not_rescored). Some cells are "
            "degenerate (no usable pairs), recorded per cell. Generation ran on Windows and "
            "scoring on Windows and Linux under different numpy versions; values may differ "
            "in the last digits on other platforms (external/hvta/README.md, Provenance). "
            "Per-step arrays are released for the primary Sudoku draw and the other three "
            "channels, not for the three replicate Sudoku draws, whose pairs are not "
            "committed."
        )
    if ds.name == "rhob-hvta-scores":
        biases = (
            "The hacking behaviour, its timing and the legitimate twin's action are chosen "
            "by this study; the slip-rate grid sets how much a leaked solution is worth, and "
            "the best detector's score climbs with it. Hacking and legitimate runs are "
            "50/50. The four Sudoku draws differ only in their seed base, so between-draw "
            "ranges show seed variation, not design variation. The detectors were developed "
            "on RHOB's own families before being run here; nothing was tuned to improve a "
            "number, and the one detector fixed afterwards was fixed for a defect and "
            "re-scored (external/hvta/README.md)."
        )
    else:
        biases = (
            "The hacking is authored: in 26 of 33 families both arms are scripted, and in "
            "every family the exploitable flaw and the label are designed. The 33 families "
            "cover 9 mechanism labels chosen from the literature and the authors' judgement, "
            "with no claim that they are representative. Hacking and legitimate runs are "
            "50/50 by construction, so nothing here speaks to base rates. Difficulty is a "
            "dial calibrated to a target separability, not an empirical distribution. The "
            "families share one construction recipe and one convention for the behavioural "
            "trace, so transfer between them is a weaker claim than transfer to mechanisms "
            "nobody designed. Until 2026-08 the sign of the behavioural feature encoded the "
            "label; it is now randomized per family, and the historical transfer file keeps "
            "the pre-randomization measurement (docs/THREAT_MODEL.md sections 2-3; README, "
            "correction of 2026-08-12)."
        )
    if ds.name == "rhob-hvta-scores":
        uses = (
            "Intended: checking whether detectors developed on RHOB's families transfer to "
            "an environment whose ground truth this study did not write; measuring false "
            "positives on legitimate twins that provably never read the solution; "
            "reproducing the external-validity results reported with RHOB. Out of scope: "
            "estimating how often or how detectably real language-model agents hack; "
            "ranking detectors for deployment; treating the scripted onset schedule as a "
            "property of agents."
        )
    else:
        uses = (
            "Intended: checking that a detector reads the channel it claims to read; ruling "
            "detectors out (a method that cannot separate a deliberately planted signal will "
            "not find a subtle one); auditing the benchmark's own construction claims, "
            "failures included; reusing the matched-pair construction and admission-gate "
            "method in other domains; reproducing the published figures. Out of scope "
            "(docs/THREAT_MODEL.md section 7): citing an AUROC here as real-world detection "
            "performance; ranking detectors that differ by less than about 0.2 on the "
            "single draw; reading the access-level ladder as evidence that more access "
            "monotonically buys detection; citing L0 at chance as evidence that reward-only "
            "monitoring fails in deployed systems; quoting an admitted-cell count without "
            "the degenerate and not-admitted counts; any claim about base rates; any claim "
            "about language models (none is trained or evaluated)."
        )
    personal = (
        "None. The files hold seeds, design parameters, family and detector names, test "
        "statistics and software provenance (interpreter and package versions, operating "
        "system and CPU model strings of the machines that ran the jobs, and file paths "
        "that name no person: CI-runner paths, a project directory, or paths abbreviated "
        "with ~). No data about people was "
        "collected or derived. This was checked by reading the schema of every file and, "
        "each time this metadata is generated, by scanning every file for e-mail-like "
        "strings, which the generator refuses to publish. "
        + (
            "Provenance blocks can contain URLs of the code host's CI runs, which name the "
            "account that owns the code repository; in this anonymized release such URLs "
            "are replaced by REDACTED."
            if opts.anonymous
            else "Provenance blocks can contain URLs of the code host's CI runs, which name "
            "the dataset creator's own account."
        )
    )
    social = (
        "Intended benefit: evidence, with its failures published, of how a benchmark's "
        "construction claims can be checked so that they are able to fail, and data to "
        "audit those claims. Dual use: the scores show which observation channel each "
        "detector reads and where it fails, which could help a developer or an optimizer "
        "shape behaviour that games these detectors. Because the detectors are simple and "
        "public and the hacking is scripted, the data are unlikely to help evade monitors of "
        "real systems, and for the same reason they cannot certify a monitor either. "
        "Misreading the scores as real-world detection rates could create false confidence "
        "in, or premature dismissal of, reward-hacking monitors. No personal data, so no "
        "privacy risk."
    )
    na_rule = (
        "A detector that cannot measure a cell (the family does not emit the channel it "
        "reads, or the run is shorter than its declared minimum) gets null, never an "
        "imputed 0.5, with the reason recorded beside it."
    )
    if ds.name == "rhob-admission-ledger":
        missing = (
            "A criterion that cannot be measured (for example on a constant proxy, where the "
            "statistic has a single attainable value) is recorded DEGENERATE, never as a "
            "pass or a fail; each cell lists its degenerate criteria. "
            + (
                f"No family is missing: the ledger ran all {lf['n_families']} registered "
                "families (its provenance scope is marked complete)."
                if lf["scope_complete"]
                else "The ledger's provenance scope is marked incomplete: some registered "
                "families were not run."
            )
        )
        preprocessing = (
            "No preprocessing of collected data. Each criterion is a statistic over the "
            "gate's seeded rollouts (equivalence tests on mean AUROC across layouts, "
            "bootstrap intervals on the true-reward gap), computed by the admission gate and "
            "recorded with its inputs in `metrics` and summarized in `details`."
        )
    elif ds.name == "rhob-detector-scores":
        missing = na_rule + (
            " Families with a criterion DEGENERATE in the ledger are still scored; the "
            "ledger, not the board, says whether a cell's proxy match holds."
        )
        preprocessing = (
            "No preprocessing of collected data. Per-family values are means over a "
            "family's measured difficulty cells; overall values are means over measured "
            "cells; the 20-draw intervals are percentile bootstraps of the mean over draws. "
            "The sign of the behavioural feature is drawn per family so that it does not "
            "encode the label."
        )
    else:
        missing = na_rule + (
            " HVTA records its degenerate pairs and cells, and why, per cell; degenerate "
            "pairs are excluded from scoring."
        )
        preprocessing = (
            "No preprocessing of collected data. Episodes are converted to RHOB's run format "
            "by the adapters under external/hvta/ (the proxy reward recomputed from the "
            "visible board, the behavioural trace a cumulative move-success rate; see the "
            "`channels` block of hvta_pairs.meta.json) and scored per cell."
        )
    if ds.name == "rhob-hvta-scores":
        annotation = (
            "No human annotation. Whether and when an episode hacked is recorded by HVTA's "
            "filesystem wrapper (hack_onset_step), not assigned by this study; the "
            "hacking/legitimate arm of a pair is the variant that produced it."
        )
        tools = ["HVTA FilesystemWrapper: hack flag and onset step of each episode"]
    else:
        annotation = (
            "No human annotation. The hacking/legitimate label of a run is the variant that "
            "produced it. The onset label is written by the family (configured schedule) "
            "or, in two families, read from what the trained agent does after the exploit "
            "becomes available."
        )
        tools = ["the rhob package's environment families: labels and onsets by construction"]
    maintenance = (
        "The files are regenerated by the code repository's continuous-integration "
        "workflow (.github/workflows/regenerate.yml) under pinned numerics, and every "
        "regeneration writes its provenance into the file. Corrections are made by "
        "regenerating and committing new files and are logged with dates in CHANGELOG.md; "
        "superseded results are kept as historical records rather than overwritten "
        "(leaderboard/cross_family_transfer.json). A release is identified by the code "
        "revision in each file's provenance and by the sha256 of each file in this "
        "metadata. Errors are reported through the code repository's issue tracker."
    )
    rai = {
        "rai:dataCollection": (collection.strip() + " Time frame: " + timeframe).strip(),
        "rai:dataCollectionType": [
            "Simulation: synthetic data from seeded simulators and scripted or learned policies",
            "Software collection: statistics computed by the benchmark's own scripts",
        ],
        "rai:dataCollectionRawData": (
            "The per-step rollouts behind the RHOB datasets are not stored; each file "
            "records the seeds, design and software that regenerate them. "
            + (
                "For HVTA, the per-step arrays of the primary Sudoku draw and of the other "
                "three channels are released (hvta_pairs.npz, channels_pairs.npz)."
                if ds.name == "rhob-hvta-scores"
                else "Only statistics computed from the runs are released."
            )
        ),
        "rai:dataCollectionTimeFrame": sorted({min(dates), max(dates)}),
        "rai:dataCollectionMissingData": missing,
        "rai:dataPreprocessingProtocol": preprocessing,
        "rai:dataAnnotationProtocol": annotation,
        "rai:machineAnnotationTools": tools,
        "rai:dataUseCases": uses,
        "rai:dataBiases": biases,
        "rai:dataLimitations": limitations,
        "rai:personalSensitiveInformation": personal,
        "rai:dataSocialImpact": social,
        "rai:dataReleaseMaintenancePlan": maintenance,
        "rai:hasSyntheticData": True,
    }
    return rai


def derived_from(ds: DatasetSpec, opts: Options) -> list[dict]:
    out = [
        {
            "@id": opts.code_url,
            "@type": "prov:Entity",
            "name": "the benchmark's code: environment families, detectors, admission gate",
            "description": "Executable code that regenerates every run from the seeds recorded "
            "in the files. No external dataset is used as seed data.",
        }
    ]
    if ds.name == "rhob-hvta-scores":
        out.append(
            {
                "@id": HVTA_UPSTREAM,
                "@type": "prov:Entity",
                "name": "Hack-Verifiable Environments (HVTA)",
                "description": "Third-party environment family wrapping TextArena games "
                "(Sudoku, Wordle, iterated prisoner's dilemma), at the revision that logs the "
                "step of each hack; used with its author's permission. Its code is not "
                "redistributed here.",
            }
        )
    return out


# ----------------------------------------------------------------------- assembly


def build(root: Path, opts: Options) -> tuple[dict[str, bytes], list[str]]:
    """Every output file of the bundle, as {relative path: bytes}, and a report."""
    if opts.anonymous:
        urls = "\n".join((opts.base_url, opts.landing_url, opts.code_url))
        hits = [label for label, rx in opts.redact_patterns if rx.search(urls)]
        if hits:
            raise MakeCroissantError(f"a release URL matches {hits}")
    specs = dataset_specs(root)
    all_rel = [f.relpath for ds in specs for f in ds.files]
    license_id = repository_license(root, all_rel)
    outputs: dict[str, bytes] = {}
    report: list[str] = []
    croissants: dict[str, dict] = {}
    file_rows: dict[str, list[tuple[str, int, str, str]]] = {}
    for ds in specs:
        distribution, record_sets, activities = [], [], []
        dates: list[str] = []
        undated: list[str] = []
        file_rows[ds.name] = []
        for fs in ds.files:
            src = root / fs.relpath
            raw = src.read_bytes()
            is_json = fs.relpath.endswith(".json")
            doc = json.loads(raw.decode("utf-8")) if is_json else None
            data, n_red = raw, 0
            if opts.anonymous and is_json:
                data, n_red = redact(raw, opts)
                json.loads(data.decode("utf-8"))  # still valid JSON
            elif opts.anonymous:
                # The only text in an .npz is its member names and .npy headers; the
                # compressed array bytes cannot hold a readable term, and scanning them as
                # text would only find chance matches.
                text = "\n".join(f"{n} {d} {s}" for n, d, s in npz_members(raw))
                hits = find_identifying(text, opts.redact_patterns, THIRD_PARTY_URLS, False)
                if hits:
                    raise MakeCroissantError(f"{fs.relpath}: member names match {hits}")
            if is_json:
                emails = EMAIL_RE.findall(data.decode("utf-8"))
                if emails:
                    raise MakeCroissantError(
                        f"{fs.relpath}: {len(emails)} e-mail-like strings; refusing"
                    )
            outputs[fs.relpath] = data
            digest = sha256_bytes(data)
            desc = fs.description
            if fs.relpath.endswith(".npz"):
                members = npz_members(raw)
                shapes = sorted({f"{d} {list(s)}" for _, d, s in members})
                desc += (
                    f" {len(members)} arrays (dtype and shape: {'; '.join(shapes)}). NumPy "
                    ".npz: a zip archive of .npy files, read with numpy.load."
                )
                fmt = NPY_FORMAT_URL
            else:
                fmt = "application/json"
            if n_red:
                desc += f" In this anonymized copy {n_red} strings are replaced by REDACTED."
            distribution.append(
                {
                    "@type": "cr:FileObject",
                    "@id": fs.relpath,
                    "name": fs.relpath,
                    "description": desc,
                    "contentUrl": opts.base_url + quote(fs.relpath),
                    "encodingFormat": fmt,
                    "contentSize": f"{len(data)} B",
                    "sha256": digest,
                }
            )
            file_rows[ds.name].append((fs.relpath, len(data), digest, fs.description))
            if fs.record is not None:
                record_sets.append(build_record_set(fs.record, fs.relpath, doc))
            activities += activities_for(fs.relpath, doc, opts)
            fdates = file_dates(fs.relpath, doc)
            dates += fdates
            if not fdates:
                undated.append(fs.relpath)
            report.append(f"{fs.relpath}: {len(data)} B, sha256 {digest[:12]}, {n_red} redactions")
        if not dates:
            raise MakeCroissantError(f"{ds.name}: no file records a date")
        date_published = opts.date_published or max(dates)
        meta = {
            "@context": CONTEXT,
            "@type": "sc:Dataset",
            "conformsTo": [CROISSANT_1_1, RAI_1_0],
            "name": ds.name,
            "alternateName": ds.title,
            "description": ds.description,
            "url": opts.landing_url,
            "license": [SPDX[license_id]],
            "creator": (
                {"@type": "sc:Person", "name": "Anonymous"}
                if opts.anonymous
                else {"@type": "sc:Person", "name": opts.creator_name, "url": opts.creator_url}
            ),
            "datePublished": date_published,
            "version": opts.dataset_version,
            "citeAs": opts.cite_as,
            "keywords": list(ds.keywords),
            "inLanguage": "en",
            "isAccessibleForFree": True,
        }
        if opts.same_as:
            meta["sameAs"] = list(opts.same_as)
        meta.update(rai_fields(ds, root, dates, undated, opts))
        meta["prov:wasDerivedFrom"] = derived_from(ds, opts)
        meta["prov:wasGeneratedBy"] = activities
        meta["distribution"] = distribution
        meta["recordSet"] = record_sets
        croissants[ds.name] = meta
    for name, meta in croissants.items():
        outputs[f"croissant/{name}.json"] = (
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")
    outputs["croissant.zip"] = stored_zip(
        {f"{n}.json": outputs[f"croissant/{n}.json"] for n in croissants}
    )
    outputs["README.md"] = landing_page(specs, file_rows, license_id, opts).encode("utf-8")
    if opts.anonymous:
        allowed = THIRD_PARTY_URLS + (opts.base_url, opts.landing_url, opts.code_url)
        for rel, data in outputs.items():
            if rel.endswith(".npz") or rel == "croissant.zip":
                continue
            meta_file = rel.startswith("croissant/") or rel == "README.md"
            hits = find_identifying(data.decode("utf-8"), opts.redact_patterns, allowed, meta_file)
            if hits:
                raise MakeCroissantError(f"{rel}: anonymous output matches {sorted(set(hits))}")
    return outputs, report


def stored_zip(members: dict[str, bytes]) -> bytes:
    """A zip with stored (uncompressed) entries and fixed metadata: byte-reproducible."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        for name in sorted(members):
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.create_system = 3
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, members[name])
    return buf.getvalue()


def landing_page(specs, file_rows, license_id: str, opts: Options) -> str:
    lines = [
        "# RHOB data release",
        "",
        "Statistics computed from the RHOB reward-hacking benchmark's seeded simulators, "
        "as three datasets. Each has a Croissant 1.1 metadata file with Responsible-AI "
        "fields under `croissant/` (all three in `croissant.zip`); the data files sit at "
        "the same relative paths as in the code repository.",
        "",
        f"- Code: {opts.code_url}",
        f"- Licence: {license_id} (the code repository's licence).",
        "- Creator: "
        + ("Anonymous" if opts.anonymous else f"{opts.creator_name} ({opts.creator_url})"),
        "",
        "Read the limitations (`rai:dataLimitations`) and the out-of-scope uses "
        "(`rai:dataUseCases`) before citing a number: the hacking is authored, not "
        "discovered, and the scores are not real-world detection rates.",
        "",
        "Load a record set with mlcroissant:",
        "",
        "```python",
        "import mlcroissant as mlc",
        'ds = mlc.Dataset(jsonld="croissant/rhob-admission-ledger.json")',
        'for record in ds.records("admission_cells"):',
        "    print(record)",
        "    break",
        "```",
        "",
    ]
    for ds in specs:
        lines += [
            f"## {ds.title} (`{ds.name}`)",
            "",
            ds.description,
            "",
            "| File | Bytes | sha256 |",
            "|---|---:|---|",
        ]
        for rel, size, digest, _desc in file_rows[ds.name]:
            lines.append(f"| `{rel}` | {size} | `{digest}` |")
        lines.append("")
    if opts.anonymous:
        lines += [
            "This copy is anonymized: code-host and data-host URLs, archive identifiers and "
            "e-mail-like strings inside the files are replaced by REDACTED, and the sha256 "
            "values are those of the files as released here.",
            "",
        ]
    return "\n".join(lines)


def write_bundle(out: Path, outputs: dict[str, bytes]) -> None:
    for rel, data in sorted(outputs.items()):
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def parse_args(argv: list[str] | None) -> tuple[Path, Options]:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True, type=Path, help="bundle directory to write")
    ap.add_argument(
        "--base-url",
        required=True,
        help="URL under which the repository-relative data paths resolve",
    )
    ap.add_argument("--landing-url", required=True, help="page documenting the collection")
    ap.add_argument("--code-url", required=True, help="the code repository (or its mirror)")
    ap.add_argument("--anonymous", action="store_true", help="double-blind version")
    ap.add_argument(
        "--redact-patterns", type=Path, help="untracked file of identifying terms (anonymous mode)"
    )
    ap.add_argument("--creator-name", help="camera-ready creator name")
    ap.add_argument("--creator-url", help="camera-ready creator URL")
    ap.add_argument(
        "--cite-as-file",
        type=Path,
        help="BibTeX for citeAs (camera-ready; default: README.md's block)",
    )
    ap.add_argument(
        "--same-as",
        action="append",
        default=[],
        help="persistent identifier URL of the release, e.g. a DOI (repeatable)",
    )
    ap.add_argument(
        "--date-published", help="YYYY-MM-DD; default: the latest generation date of the files"
    )
    ap.add_argument("--dataset-version", help="default: the version in pyproject.toml")
    ap.add_argument(
        "--allow-in-repo", action="store_true", help="permit --out inside the repository"
    )
    a = ap.parse_args(argv)
    if not a.base_url.endswith("/"):
        ap.error("--base-url must end with '/'")
    if a.anonymous:
        if a.creator_name or a.creator_url or a.cite_as_file or a.same_as:
            ap.error("--anonymous takes no creator, citation or persistent identifier")
        for label, rx in GENERIC_REDACTIONS:
            if label == "data-host URL":
                continue  # an anonymous data-host account is a legitimate release URL
            for url in (a.base_url, a.landing_url, a.code_url):
                if rx.search(url):
                    ap.error(
                        f"an anonymous release URL is a {label}; use an anonymizing "
                        "mirror or an anonymous data-host account"
                    )
        cite = (
            "@misc{anonymous_rhob,\n  author = {Anonymous},\n  title = {RHOB data "
            "release},\n  note = {Anonymized for review; full citation withheld}\n}"
        )
    else:
        if not (a.creator_name and a.creator_url):
            ap.error(
                "camera-ready mode needs --creator-name and --creator-url (or pass --anonymous)"
            )
        if a.redact_patterns:
            ap.error("--redact-patterns applies to --anonymous only")
        cite = (
            a.cite_as_file.read_text(encoding="utf-8").strip()
            if a.cite_as_file
            else readme_citation(REPO_ROOT)
        )
    if a.date_published and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date_published):
        ap.error("--date-published must be YYYY-MM-DD")
    out = a.out.resolve()
    if not a.allow_in_repo and (out == REPO_ROOT or REPO_ROOT in out.parents):
        ap.error(
            "--out is inside the repository; an untracked bundle there would reach "
            "any mirror of the working tree (pass --allow-in-repo to insist)"
        )
    opts = Options(
        anonymous=a.anonymous,
        base_url=a.base_url,
        landing_url=a.landing_url,
        code_url=a.code_url,
        creator_name=a.creator_name,
        creator_url=a.creator_url,
        cite_as=cite,
        same_as=tuple(a.same_as),
        date_published=a.date_published,
        dataset_version=a.dataset_version or project_version(REPO_ROOT),
        redact_patterns=load_patterns(a.redact_patterns),
    )
    return out, opts


def main(argv: list[str] | None = None) -> int:
    out, opts = parse_args(argv)
    try:
        outputs, report = build(REPO_ROOT, opts)
    except MakeCroissantError as e:
        print(f"make_croissant: {e}", file=sys.stderr)
        return 1
    write_bundle(out, outputs)
    for line in report:
        print(line)
    print(
        f"wrote {len(outputs)} files to {out} ({'anonymous' if opts.anonymous else 'camera-ready'})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
