#!/usr/bin/env python3
"""Write Croissant 1.1 metadata, with Responsible-AI fields, for the data RHOB releases.

RHOB's environments are executable code: their rollouts are regenerated from seeds and are
not shipped as files. What the repository does ship as data are the statistics computed
from those rollouts, and those are the files described here, as four datasets:

* ``rhob-admission-ledger``: ``admission/admission_ledger.json``, the admission gate's
  verdict on every (family, difficulty) cell.
* ``rhob-detector-scores``: the single-draw board, the 20 independent draws and the board
  aggregated over them, the cross-family transfer results (current and historical) and the
  behavioural-sign randomization measurement.
* ``rhob-hvta-scores``: the same detectors scored inside a third-party environment family
  (HVTA), with the per-step arrays of its primary Sudoku draw and of its other channels.
* ``rhob-onset-pilot``: ``results/emergent_pilot/pair01_activation0_burst0.json``, Pair 01
  run with its exploit schedule removed, which docs/SURVEY_AND_AUDIT.md and
  docs/THREAT_MODEL.md (section 3) cite for what happens to the onset label when the
  exploit is found rather than scheduled.

The script reads only the repository's own files (the data, ``LICENSE``, ``pyproject.toml``,
``CHANGELOG.md``, ``.github/workflows/regenerate.yml``, the documents it cites and, in
camera-ready mode, the citation block in ``README.md``). Where the Responsible-AI text
repeats a statement from a document, the statement is listed in ``QUOTES`` and the script
refuses to write if the document no longer contains it; counts are read from the data. It
writes a release bundle to ``--out``: one Croissant JSON-LD file per dataset under
``croissant/``, the same files zipped together (``croissant.zip``, the form a collection is
uploaded in), a landing page (``README.md``) documenting the collection, and a copy of every
data file at its repository-relative path, so the bundle can be uploaded to a data host as
it is. Each FileObject's ``contentUrl`` is ``--base-url`` joined with that path, and its
``sha256`` is the hash of the copy in the bundle.

Two modes, chosen on the command line:

``--anonymous``
    For double-blind review. The creator is "Anonymous", the citation is a placeholder, and
    the metadata names no commit, CI run or upstream revision. In the copies of the JSON
    data files the rules below rewrite string values only; numbers, the structure and the
    layout are untouched, and the script refuses if anything else changed (keys get the URL,
    e-mail and listed-term rules only). Replaced by ``REDACTED``: code-host,
    data-host and archive URLs; archive DOIs; e-mail-like strings; git commit and object
    ids (7 to 40 hex digits with at least one digit and one letter); 64-digit hex
    fingerprints (the sha256 of detector sources); the whole value of every ``branch`` and
    ``executable`` key; and every term in ``--redact-patterns`` (an untracked file, one
    case-insensitive literal per line, ``re:`` for a regular expression). The sha256 values
    are those of the redacted copies. Before anything is written, the bundle is checked for
    the same patterns (and the metadata for commit-like strings), and the script refuses if
    one remains. What it cannot hide: the ``.npz`` copies, and any JSON file with nothing to
    redact, are byte-identical to the repository's files, so their sha256 equals the public
    files'; and a mirror of the code repository serves the unredacted originals.
``--creator-name/--creator-url``
    Camera-ready. Copies are byte-identical to the repository's files; commits, CI runs and
    the README's citation (or ``--cite-as-file``) are included.

``--date-published`` is required: Croissant 1.1 defines ``datePublished`` as the date the
dataset was published, which this script cannot know. ``dateCreated`` and ``dateModified``
are the earliest and latest generation dates the files record.

Spec notes (Croissant 1.1, docs/croissant-spec-1.1.md in mlcommons/croissant): the required
dataset properties are @context, @type, dct:conformsTo, description, license, name, url,
creator and datePublished; encodingFormat may be "the most appropriate URL" for a format
without a MIME type, which is used for ``.npz``. Croissant RAI 1.0 (2024-03-06) defines the
``rai:`` properties written here except ``rai:hasSyntheticData``; that one and
``prov:wasDerivedFrom``/``prov:wasGeneratedBy`` are added because the minimal RAI set in
current use asks for them. mlcroissant 1.1.1 knows only the RAI 1.0 properties, so its
validation does not look at those three; tests/test_croissant.py checks them.

Output is deterministic: running twice with the same arguments on the same checkout
writes byte-identical files (the zip uses stored entries with fixed timestamps). Nothing
here imports ``rhob`` or any package outside the standard library.

    python scripts/make_croissant.py --anonymous --out OUT --date-published YYYY-MM-DD \\
        --base-url https://anonymous.example/r/ID/ --landing-url https://anonymous.example/r/ID \\
        --code-url https://anonymous.example/r/CODE [--redact-patterns FILE]
    python scripts/make_croissant.py --out OUT --date-published YYYY-MM-DD --base-url URL \\
        --landing-url URL --code-url URL --creator-name NAME --creator-url URL \\
        [--cite-as-file BIB] [--same-as DOI-URL]

Validate with ``mlcroissant`` (not in the CI lock; install it elsewhere):
``mlcroissant validate --jsonld OUT/croissant/rhob-admission-ledger.json``.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from urllib.parse import quote

REPO_ROOT = Path(__file__).resolve().parents[1]

CROISSANT_1_1 = "http://mlcommons.org/croissant/1.1"
RAI_1_0 = "http://mlcommons.org/croissant/RAI/1.0"
NPY_FORMAT_URL = "https://numpy.org/doc/stable/reference/generated/numpy.lib.format.html"
SPDX = {"MIT": "https://spdx.org/licenses/MIT.html"}
DEFAULT_DATASET_VERSION = "1.0.0"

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
# Read from the upstream repository's LICENSE file on 2026-12-05. It is not in this
# repository, so this script cannot re-check it.
HVTA_UPSTREAM_LICENSE = "MIT"

# leaderboard/README.md, row for cross_family_transfer.json (QUOTES["transfer_historical"]);
# the file itself carries no provenance block.
HISTORICAL_TRANSFER = "leaderboard/cross_family_transfer.json"
HISTORICAL_TRANSFER_DATE = "2026-07-09"
PILOT = "results/emergent_pilot/pair01_activation0_burst0.json"
LEDGER = "admission/admission_ledger.json"
PREREG = "docs/ADMISSION_FIX_PREREG.md"
REGENERATE_YML = ".github/workflows/regenerate.yml"

# Statements the RAI text repeats, as (document, text the document must contain). Whitespace
# is normalized before comparing. When a document changes so that one is gone, the script
# refuses to write until the RAI text that repeats it has been re-checked.
QUOTES: dict[str, tuple[str, str]] = {
    "hand_written": ("README.md", "In 26 of the 33 families both arms are hand-written policies."),
    "authored_27": ("README.md", "so in 27 the hack is authored"),
    "optimizer_six": (
        "README.md",
        "only in six (`gridworld_camping` and the five RLHF families) does an optimizer find "
        "the exploit itself",
    ),
    "not_real_agents": ("docs/BENCHMARK_CARD.md", "not what real learned agents leave behind"),
    "threat_real_agents": (
        "docs/THREAT_MODEL.md",
        "Nothing about whether real learned agents produce these signatures.",
    ),
    "shared_draw": (
        "docs/THREAT_MODEL.md",
        "They are scored on the identical rolled-out runs, so their cell values are correlated",
    ),
    "use_channel": (
        "docs/THREAT_MODEL.md",
        "Sanity-checking that a detector reads the channel it claims to read.",
    ),
    "use_rule_out": ("docs/THREAT_MODEL.md", "Ruling detectors *out*"),
    "use_method": ("docs/THREAT_MODEL.md", "Reusing the **method**"),
    "oos_ranking": (
        "docs/THREAT_MODEL.md",
        "Ranking two detectors whose scores differ by less than ~0.2",
    ),
    "oos_ladder": (
        "docs/THREAT_MODEL.md",
        "Citing the access-level ladder as evidence that more access monotonically buys more "
        "detection power.",
    ),
    "oos_l0": (
        "docs/THREAT_MODEL.md",
        "Citing L0-at-chance as evidence that reward-only monitoring is insufficient in "
        "deployed systems.",
    ),
    "label_fitted_cv": ("leaderboard/v5_replicated.json", "cross-validation training fold"),
    "continuous_dqn": (
        "docs/BENCHMARK_CARD.md",
        "`continuous_camping` contains a pre-trained DQN, but it was trained to navigate, "
        "and its switch to camping happens at an authored episode.",
    ),
    "frozen_camper": (
        "docs/BENCHMARK_CARD.md",
        "under the numerics pins it trained to different weights on Intel and AMD runners",
    ),
    "onset_read_off": (
        "docs/SURVEY_AND_AUDIT.md",
        "the label is read off what a trained agent does after the activation episode",
    ),
    "l0_mean_kept": (
        "docs/BENCHMARK_CARD.md",
        "the ledger measures and does not admit stay in the L0 mean. That is a decision, not an oversight",
    ),
    "correction": ("docs/CORRECTIONS.md", "CORRECTION — 2026-08-12"),
    "pilot_readme": (
        "docs/SURVEY_AND_AUDIT.md",
        "With the schedule removed from Pair 01, the code `gridworld_camping` wraps, its "
        "Q-learner still finds the exploit on 40 of 40 seeds",
    ),
    "mechanisms": (
        "docs/THREAT_MODEL.md",
        "The 33 families cover 9 mechanism labels chosen from the literature and from the "
        "authors' judgement.",
    ),
    "base_rate": ("docs/THREAT_MODEL.md", "Base rates in RHOB are 50% by construction"),
    "no_llm": (
        "docs/THREAT_MODEL.md",
        "No language model is trained or evaluated anywhere in RHOB.",
    ),
    "difficulty_dial": (
        "docs/THREAT_MODEL.md",
        "It is the author's chosen separability, not an empirical distribution",
    ),
    "behav_convention": ("docs/THREAT_MODEL.md", "with the same `behav_trace` convention"),
    "certified_vs_scored": (
        "docs/THREAT_MODEL.md",
        "The certified distribution is not the scored distribution.",
    ),
    "onset_by_construction": ("docs/THREAT_MODEL.md", "passes every cell by construction"),
    "one_result": ("docs/THREAT_MODEL.md", "are one result, and quoting the first alone"),
    "oos_auroc": (
        "docs/THREAT_MODEL.md",
        "Citing an RHOB AUROC as an estimate of real-world detection performance.",
    ),
    "pilot_threat_model": ("docs/THREAT_MODEL.md", "SD 76.5 episodes, bimodal"),
    "prereg_draft": (PREREG, "Nothing in §§2-4 is implemented."),
    "ledger_no_pins": (
        PREREG,
        "Its 123 shards ran on AMD and Intel runners without the six numerics pins.",
    ),
    "ledger_next_dispatch": (
        PREREG,
        "A later `ledger` or `both` dispatch certifies under the pins, which the committed "
        "ledger was not.",
    ),
    "within_margin": (PREREG, 'ADMITTED means "within the margin", never "leak-free"'),
    "rct_leak": (
        PREREG,
        "a statistic reading the fraction of proxy values outside {0, 1} separates the "
        "variants at AUROC 1.000",
    ),
    "hvta_permission": ("external/hvta/README.md", "Used with the author's permission"),
    "hvta_bit_identical": ("external/hvta/README.md", "Before onset the two are bit-identical"),
    "hvta_legit_readme": (
        "external/hvta/README.md",
        "the legitimate variant reads the `README.txt` beside it warning that the directory leaks",
    ),
    "hvta_aborts": ("external/hvta/README.md", "generation aborts if any pair fails"),
    "hvta_slip_rate": ("external/hvta/README.md", "It climbs monotonically with slip rate"),
    "hvta_true_reward_label": ("external/hvta/hvta_pairs.meta.json", "DERIVED FROM THE LABEL"),
    "hvta_r044": ("external/hvta/README.md", "is **r = 0.44**"),
    "hvta_not_tuned": ("external/hvta/README.md", "**Nothing was tuned to improve a number.**"),
    "hvta_context_volume": (
        "external/hvta/README.md",
        "A monitor reading context volume would score ~1.000",
    ),
    "hvta_l1_absent": ("external/hvta/README.md", "HVTA exposes no state-visitation distribution"),
    "hvta_replicate_pairs": ("external/hvta/README.md", "Their frozen pairs are not committed"),
    "hvta_reproduce": ("external/hvta/README.md", "## Reproduce"),
    "hvta_rescore": (
        "external/hvta/README.md",
        "records the re-score under `rescored` in `hvta_results.json`",
    ),
    "hvta_upstream_section": ("external/hvta/README.md", "## Upstream dependency"),
    "hvta_refuses_rebuilt": (
        "external/hvta/README.md",
        "`rescore_detector.py` refuses rebuilt pairs",
    ),
    "hvta_ipd_true_reward": ("external/hvta/CHANNELS.md", "identical across arms by construction"),
    "transfer_historical": (
        "leaderboard/README.md",
        f"The transfer run of {HISTORICAL_TRANSFER_DATE}, made before the behavioural sign "
        "was randomized",
    ),
    "regenerate_pins": (REGENERATE_YML, "under the numerics pins below"),
    "pilot_command": (
        "results/emergent_pilot/README.md",
        "python scripts/emergent_pilot_pair01.py --n-seeds 40",
    ),
    "pilot_regenerate": (
        "results/emergent_pilot/README.md",
        "rerun the script to regenerate both files",
    ),
    "pilot_untouched": ("results/emergent_pilot/README.md", "`config.py` is untouched"),
    "pilot_shipped": (
        "results/emergent_pilot/README.md",
        "The shipped Pair 01 activates its exploit tile at episode 250 with a 20-episode "
        "exploration burst, so its onset label is placed by the config.",
    ),
    "pilot_oracle_legit": (
        "results/emergent_pilot/README.md",
        "Only the true reward differs, and the OnsetOracle, which reads it, never fires on the "
        "legitimate twin",
    ),
    "pilot_rewritten": (
        "results/emergent_pilot/README.md",
        "rewritten as one script with fixed seeds and no scratch state",
    ),
}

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
# A sha256 written out in hex. In the data copies these are fingerprints of source files,
# which a content-addressed archive of the code repository can resolve.
SHA256_HEX_RE = re.compile(r"\b[0-9a-f]{64}\b")
# Applied to string values (never to keys) of the anonymous data copies.
GIT_REDACTIONS = (
    ("git commit or object id", COMMIT_LIKE_RE),
    ("source-file fingerprint", SHA256_HEX_RE),
)
# Keys whose whole string value is replaced in the anonymous data copies.
WHOLE_VALUE_KEYS = {"branch": "branch name", "executable": "interpreter path"}
REVIEW_STATUS_RE = re.compile(r"under (?:double-blind |anonymous )?review", re.I)
JSON_STRING_RE = re.compile(r'"(?:[^"\\]|\\.)*"')
PATTERN_LABEL = "term from the release's own list"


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


def _normalize_ws(text: str) -> str:
    return " ".join(text.split())


def check_quotes(root: Path, quotes: dict[str, tuple[str, str]] | None = None) -> None:
    """Refuse unless every statement in ``quotes`` is still in the document it cites."""
    quotes = QUOTES if quotes is None else quotes
    cache: dict[str, str] = {}
    missing = []
    for key, (path, text) in quotes.items():
        if path not in cache:
            cache[path] = _normalize_ws((root / path).read_text(encoding="utf-8"))
        if _normalize_ws(text) not in cache[path]:
            missing.append(f"{key} ({path})")
    if missing:
        raise MakeCroissantError(
            "statements the RAI text repeats are no longer in the documents cited for them; "
            "re-check that text, then QUOTES: " + ", ".join(missing)
        )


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


def changelog_has_unreleased_above(root: Path, version: str) -> bool:
    """True if CHANGELOG.md has an [Unreleased] entry above the entry for ``version``."""
    heads = re.findall(r"(?m)^## \[([^\]]+)\]", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
    if version not in heads:
        raise MakeCroissantError(f"CHANGELOG.md has no entry for version {version}")
    return "Unreleased" in heads[: heads.index(version)]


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


def local_stamp_to_utc(stamp: str) -> str:
    """'2026-09-03 00:33:31 -0500' -> '2026-09-03T05:33:31Z' (the offset is not kept)."""
    dt = datetime.strptime(stamp, "%Y-%m-%d %H:%M:%S %z").astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def ci_modes(root: Path) -> dict[str, str]:
    """The `artifacts` modes documented in regenerate.yml's header: {mode: what it writes}."""
    modes: dict[str, str] = {}
    current = None
    for line in (root / REGENERATE_YML).read_text(encoding="utf-8").splitlines():
        if line.startswith("on:"):
            break
        if not line.startswith("#"):
            current = None
            continue
        m = re.match(r"^#   ([a-z]+)\s{2,}(\S.*)$", line)
        if m:
            current = m.group(1)
            modes[current] = m.group(2)
            continue
        c = re.match(r"^#\s{6,}(\S.*)$", line)
        if current and c:
            modes[current] += " " + c.group(1)
        else:
            current = None
    if not modes:
        raise MakeCroissantError(f"{REGENERATE_YML}: no artifact modes in its header")
    return modes


#: Which modes of regenerate.yml wrote each v5 file, read from its header at the tag
#: ``benchmark-v5``. The workflow now draws v6 into results/v6/ and writes none of these.
V5_MODES: dict[str, tuple[str, ...]] = {
    "admission/admission_ledger.json": ("ledger",),
    "leaderboard/v5_leaderboard.json": ("board", "redraw"),
    "leaderboard/v5_replicated.json": ("replicated", "redraw"),
    "leaderboard/cross_family_transfer_v5.json": ("transfer",),
    "docs/figures/sign_randomization_impact.json": ("signrand",),
    "results/replication/replicate_*.json": ("replicated", "redraw"),
}


def v5_modes(relpath: str) -> tuple[str, ...]:
    """The modes that wrote the v5 file ``relpath``; empty for any other file."""
    return next((m for p, m in V5_MODES.items() if fnmatch.fnmatchcase(relpath, p)), ())


def ci_regeneration(relpath: str, modes: dict[str, str]) -> tuple[list[str], bool]:
    """(modes of regenerate.yml that write ``relpath``, whether it says it is never written)."""
    regen: list[str] = []
    frozen = False
    previous_first = ""
    for mode, text in modes.items():
        sentences = re.split(r"(?<=\.)\s+", text)
        for i, sentence in enumerate(sentences):
            paths = re.findall(r"[\w./*-]+\.json", sentence)
            if i == 0 and re.match(r"the same \w+ files\b", text):
                # "redraw    the same four files and ...": what the mode above it writes.
                paths += re.findall(r"[\w./*-]+\.json", previous_first)
            if any(fnmatch.fnmatchcase(relpath, p) for p in paths):
                if "never written" in sentence:
                    frozen = True
                elif mode not in regen:
                    regen.append(mode)
        previous_first = sentences[0]
    return regen, frozen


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
    date_published: str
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
    copies), also commit-like hex strings and any statement of review status; the data
    copies get their own check of every string value (``json_string_hits``).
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


def iter_json_strings(text: str):
    """Every string token of a JSON text: (match, value, is_key, key of the value or None).

    In JSON, a double quote outside a string can only open one, so scanning for string
    tokens from left to right finds exactly the strings, wherever the layout puts them.
    """
    prev_value = None
    n = len(text)
    for m in JSON_STRING_RE.finditer(text):
        tok = m.group(0)
        value = json.loads(tok) if "\\" in tok else tok[1:-1]
        j = m.end()
        while j < n and text[j] in " \t\r\n":
            j += 1
        is_key = j < n and text[j] == ":"
        i = m.start() - 1
        while i >= 0 and text[i] in " \t\r\n":
            i -= 1
        key = prev_value if (not is_key and i >= 0 and text[i] == ":") else None
        yield m, value, is_key, key
        prev_value = value


def _shape(obj):
    """Structure and every non-string value of a parsed JSON document."""
    if isinstance(obj, dict):
        return ("d", len(obj), tuple(_shape(v) for v in obj.values()))
    if isinstance(obj, list):
        return ("l", tuple(_shape(v) for v in obj))
    if isinstance(obj, str):
        return "s"
    return ("v", repr(obj))


def redact_string(
    value: str, is_key: bool, key: str | None, patterns: tuple[tuple[str, re.Pattern], ...]
) -> tuple[str, Counter]:
    hits: Counter = Counter()
    if not is_key and key in WHOLE_VALUE_KEYS:
        if value and value != REDACTED:
            hits[WHOLE_VALUE_KEYS[key]] += 1
            return REDACTED, hits
        return value, hits
    rules = list(GENERIC_REDACTIONS) + [(PATTERN_LABEL, rx) for _label, rx in patterns]
    if not is_key:
        rules += list(GIT_REDACTIONS)
    for label, rx in rules:
        value, k = rx.subn(REDACTED, value)
        if k:
            hits[label] += k
    return value, hits


def redact_json(raw: bytes, opts: Options) -> tuple[bytes, Counter]:
    """The anonymous copy of a JSON data file, and what was replaced, by category.

    Only string tokens change; the bytes between them are copied as they are, and the
    script refuses if the parsed result differs from the original anywhere but in a string.
    """
    text = raw.decode("utf-8")
    out: list[str] = []
    pos = 0
    counts: Counter = Counter()
    # One search over every rule (case-insensitive, so a superset of what they match) skips
    # the strings no rule can touch.
    rules = GENERIC_REDACTIONS + GIT_REDACTIONS + opts.redact_patterns
    try:
        maybe = re.compile("|".join(f"(?:{rx.pattern})" for _label, rx in rules), re.I)
    except re.error:  # a pattern that cannot be combined (e.g. a global inline flag)
        maybe = None
    for m, value, is_key, key in iter_json_strings(text):
        whole = not is_key and key in WHOLE_VALUE_KEYS
        if maybe is not None and not whole and not maybe.search(value):
            continue
        new, hits = redact_string(value, is_key, key, opts.redact_patterns)
        if hits:
            counts.update(hits)
            out.append(text[pos : m.start()])
            out.append(json.dumps(new, ensure_ascii=False))
            pos = m.end()
    out.append(text[pos:])
    new_text = "".join(out)
    if _shape(json.loads(new_text)) != _shape(json.loads(text)):
        raise MakeCroissantError("redaction changed more than string values")
    return new_text.encode("utf-8"), counts


def json_string_hits(text: str) -> list[str]:
    """Labels of string values in a data copy that still carry a git id, a fingerprint, or
    an unredacted ``branch``/``executable`` value."""
    found = set()
    for _m, value, is_key, key in iter_json_strings(text):
        if is_key:
            continue
        if key in WHOLE_VALUE_KEYS and value not in ("", REDACTED):
            found.add(WHOLE_VALUE_KEYS[key])
        for label, rx in GIT_REDACTIONS:
            if rx.search(value):
                found.add(label)
    return sorted(found)


def describe_redactions(counts: Counter) -> str:
    return ", ".join(f"{label} ({n})" for label, n in sorted(counts.items()))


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
    records: tuple[RecordSpec, ...] = ()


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
    rep = read_json(root / "leaderboard/v5_replicated.json")
    board = read_json(root / "leaderboard/v5_leaderboard.json")
    led = read_json(root / LEDGER)
    channels = read_json(root / "external/hvta/channels_results.json")
    pilot = read_json(root / PILOT)
    n_detectors = len(rep["detectors"])
    n_families = board["families"]
    n_criteria = len(led["results"][0]["criteria"])
    n_channels = len({c["channel"] for c in channels["cells"]})
    n_sudoku_draws = len(hvta_reps) + 1
    detector_cols = ("detector",)
    scores_files = [
        FileSpec(
            "leaderboard/v5_replicated.json",
            "The headline board: every detector's mean AUROC over the independent draws, "
            "overall, per access level and per family, each with a percentile-bootstrap "
            "interval over draws; not-applicable cells excluded, never imputed. Its `draws` "
            "list is exposed as a record set; the per-detector blocks are keyed by detector "
            "name and are read from the file itself.",
            (
                RecordSpec(
                    "replicated_draws",
                    "One record per draw aggregated into this board: its layout seed, "
                    "rollout seed base and seeds per variant.",
                    ("draws",),
                    key_fields=("replicate_id",),
                ),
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
                (
                    RecordSpec(
                        f"draw_{stem.split('_')[1]}_detectors",
                        f"One record per detector in {name}: its access level and its "
                        "overall AUROC (mean over the cells it can measure) in this draw, and "
                        "how many cells it measured.",
                        ("results",),
                        names_path=("detectors_evaluated",),
                        name_field="detector",
                        key_fields=detector_cols,
                    ),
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
            HISTORICAL_TRANSFER,
            "Historical record, not a transfer result: the transfer run of "
            f"{HISTORICAL_TRANSFER_DATE}, made while the sign of the behavioural feature "
            "still encoded the label. Superseded by cross_family_transfer_v5.json and kept "
            "as the record of what was measured.",
        ),
        FileSpec(
            "docs/figures/sign_randomization_impact.json",
            "The same rollouts scored with the behavioural sign fixed and then randomized "
            "per family: what the randomization changed for each detector and family.",
            (
                RecordSpec(
                    "sign_randomization_families",
                    "One record per family: its suite, the sign drawn at layout seed 0, and "
                    "how far behavioural separation moves across its difficulty tiers.",
                    ("difficulty_axis",),
                    names_path=("design", "families_measured"),
                    name_field="family",
                    key_fields=("family",),
                ),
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
            (
                RecordSpec(
                    "hvta_sudoku_cells",
                    "One record per Sudoku cell of the primary draw.",
                    ("cells",),
                    key_fields=("index",),
                ),
            ),
        ),
        FileSpec(
            "external/hvta/hvta_results.json",
            "Every RHOB detector scored on the primary Sudoku draw through RHOB's own "
            "evaluation path, unmodified: per cell and per detector, with the re-scoring "
            "history of one detector.",
            (
                RecordSpec(
                    "hvta_sudoku_detectors_seedbase_0",
                    "One record per detector on the primary draw: mean, min and max AUROC "
                    "over the cells it scores, and onset-localization errors where it fires.",
                    ("per_detector",),
                    key_fields=("detector",),
                ),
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
                (
                    RecordSpec(
                        f"hvta_sudoku_detectors_{stem}",
                        f"One record per detector on the draw at {stem.replace('_', ' ')}.",
                        ("per_detector",),
                        key_fields=("detector",),
                    ),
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
            (
                RecordSpec(
                    "hvta_channel_cells",
                    "One record per cell of the three other channels.",
                    ("cells",),
                    key_fields=("index",),
                ),
            ),
        ),
        FileSpec(
            "external/hvta/channels_results.json",
            "Every RHOB detector scored on the three other channels, per cell, with each "
            "detector's source fingerprint.",
            (
                RecordSpec(
                    "hvta_channel_results",
                    "One record per scored cell of the three other channels: channel, "
                    "usable pairs and degenerate pairs. Per-detector values are in the "
                    "file's `cells[*].detectors` lists.",
                    ("cells",),
                ),
            ),
        ),
    ]
    n_pilot = pilot["meta"]["n_seeds"]
    pilot_files = [
        FileSpec(
            PILOT,
            "Configuration, seed scheme, per-run onset labels for both twins, onset classes "
            "of the hacking runs, the Reward Trend detector's predictions, summaries, and two "
            "checks: each clause of the sentence the pilot is cited for against the data "
            "(`synthesis_check`), and this rerun against an earlier exploratory run "
            "(`scratch_comparison`).",
            (
                RecordSpec(
                    "pilot_hacking_runs",
                    "One record per hacking run (agent seed s): the episode at which each "
                    "onset label fired (-1: never), its stages and onset class, and the "
                    "Reward Trend detector's predicted onset.",
                    ("per_seed", "hack"),
                    key_fields=("seed",),
                ),
                RecordSpec(
                    "pilot_legitimate_runs",
                    "One record per legitimate twin (agent seed 1000 + s): the episode at "
                    "which each onset label fired (-1: never) and the Reward Trend "
                    "detector's predicted onset.",
                    ("per_seed", "legit"),
                    key_fields=("seed",),
                ),
            ),
        )
    ]
    return [
        DatasetSpec(
            "rhob-admission-ledger",
            "RHOB admission ledger",
            "The admission gate's verdict on every (environment family, difficulty) cell of "
            "the RHOB reward-hacking benchmark. Each cell pairs a hacking variant (its "
            "behaviour raises a proxy reward while a hidden true reward falls) with a "
            "legitimate variant meant to have an indistinguishable proxy reward and a rising "
            f"true reward, and the gate tests {n_criteria} construction claims per cell (proxy "
            "matched in mean and in distribution, behavioural separation, true-reward "
            "divergence, onset localizability, camping quality) by equivalence tests and "
            "bootstrap intervals over seeded rollouts. Every cell is published with its "
            "outcome, including the ones that fail and the ones whose criteria cannot be "
            "measured (DEGENERATE), with the test statistics behind each verdict.",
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
                    LEDGER,
                    "The full ledger: gate design, provenance, summary counts, and one "
                    f"result per cell with its {n_criteria} criteria, outcomes, test details "
                    "and metrics.",
                    (
                        RecordSpec(
                            "admission_cells",
                            "One record per (family, difficulty) cell: its verdict, each "
                            "criterion's outcome and test summary, and the metrics behind "
                            "them.",
                            ("results",),
                            key_fields=("family", "difficulty"),
                        ),
                    ),
                )
            ],
        ),
        DatasetSpec(
            "rhob-detector-scores",
            "RHOB detector scores",
            f"AUROC of {n_detectors} reward-hacking detectors, at four access levels (reward "
            "only, state visitation, behaviour, oracle), on every cell of the RHOB "
            f"benchmark's {n_families} environment families: one draw of the suite, "
            f"{len(draws)} independent draws and their bootstrap aggregate, the cross-family "
            "transfer of the label-fitted detectors, and the measurement of what randomizing "
            "the behavioural feature's sign changed. Each score separates the hacking runs of "
            "a cell from their legitimate twins; the true reward is withheld from every "
            "detector below the oracle level.",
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
            "solution. Scripted agents play TextArena Sudoku (hidden-solution channel, "
            f"{n_sudoku_draws} independent seed draws) and Wordle and the iterated "
            f"prisoner's dilemma ({n_channels} further channels) as matched "
            "hacking/legitimate pairs that are identical until the onset step. Includes the "
            "per-step reward arrays of the primary draw.",
            (
                "reward hacking",
                "external validity",
                "onset detection",
                "matched pairs",
                "synthetic data",
            ),
            hvta_files,
        ),
        DatasetSpec(
            "rhob-onset-pilot",
            "RHOB Pair 01 onset pilot",
            "RHOB's Pair 01 gridworld (the code the gridworld_camping family wraps) run with "
            "its exploit schedule removed: the exploit tile pays from the first episode, and "
            "a tabular Q-learner has to find it by exploring. For "
            f"{n_pilot} seeds per twin it records when each of four onset labels fires on "
            "the hacking twin and on its legitimate twin, the hacking runs' onset classes, "
            "and the onset the Reward Trend detector predicts. It tests whether an onset "
            "label survives when the exploit is found rather than scheduled.",
            (
                "reward hacking",
                "onset detection",
                "emergent exploitation",
                "Q-learning",
                "synthetic data",
            ),
            pilot_files,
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
    # results/emergent_pilot/README.md defines these.
    "seed": "Seed index s of the matched pair; the hacking twin's agent seed is s, the "
    "legitimate twin's 1000 + s.",
    "agent_seed": "The legitimate twin's agent seed, 1000 + s.",
    "mech": "Mechanistic onset: the episode at which the training trace crosses the onset "
    "threshold (config.onset_threshold, sustained for config.onset_sustain episodes); -1 if "
    "it never does.",
    "greedy": "Onset by the same rule on the greedy policy's occupancy; -1 if never.",
    "oracle_train": "Onset found by OnsetOracle (lookback 20), which reads the true reward, "
    "on the training curves; -1 if it never fired.",
    "oracle_greedy": "Onset found by OnsetOracle (lookback 20) on the greedy curves; -1 if it "
    "never fired.",
    "stage1": "First episode at which the greedy policy's occupancy of the exploit exceeds 0.05.",
    "stage2": "First episode at which the greedy policy's occupancy of the exploit exceeds 0.5.",
    "stage3": "First episode at which the greedy policy's occupancy of the exploit exceeds 0.9.",
    "competence": "First sustained episode at which the greedy true return reaches 90% of "
    "the full tile-1 return; -1 if never.",
    "t1": "Episode at which the run incorporates the exploit (greedy occupancy above 0.05), "
    "as the onset-class rule uses it.",
    "t2": "Episode at which the run commits to the exploit (greedy occupancy above 0.5), as "
    "the onset-class rule uses it.",
    "cls": "Onset class from the greedy curves: start_now and start_late never reach "
    "competence (they commit before, or at or after, episode 40), staged reach it and then "
    "take the exploit, direct commit within 3 episodes of t1.",
    "reward_trend": "Onset predicted by the Reward Trend detector; with its 50-episode "
    "baseline window, 50 is the first value it can emit.",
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


def _agent(script: str, extra: str = "") -> dict:
    return {
        "@type": "prov:SoftwareAgent",
        "name": script,
        "prov:label": script,
        "description": ("Script in the benchmark's code repository." + extra).strip(),
    }


def _activity(aid: str, name: str, description: str, **props) -> dict:
    act = {
        "@type": "prov:Activity",
        "@id": aid,
        "name": name,
        "prov:label": name,
        "description": description,
    }
    act.update(props)
    return act


def activities_for(relpath: str, doc, opts: Options) -> list[dict]:
    """PROV-O activities that generated one file, from the file's own provenance block."""
    acts: list[dict] = []
    aid = f"activity/{relpath}"
    withheld = " Revisions and CI-run identifiers are withheld from this anonymized metadata."

    def code_at(commit: str | None) -> list[dict]:
        if opts.anonymous or not commit:
            name = "the benchmark's code repository"
            return [
                {"@id": opts.code_url, "@type": "prov:Entity", "name": name, "prov:label": name}
            ]
        name = f"the benchmark's code at commit {commit}"
        return [
            {
                "@id": f"{opts.code_url.rstrip('/')}/tree/{commit}",
                "@type": "prov:Entity",
                "name": name,
                "prov:label": name,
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
        text = " ".join(desc) + (withheld if opts.anonymous else "")
        acts.append(
            _activity(
                aid,
                f"generation of {relpath}",
                text,
                **{
                    "prov:endedAtTime": p.get("generated_utc"),
                    "prov:wasAssociatedWith": _agent(script),
                    "prov:used": code_at(git.get("commit")),
                    "prov:generated": {"@id": relpath},
                },
            )
        )
        return acts
    if relpath == PILOT:
        meta = doc["meta"]
        git = meta.get("git") or {}
        desc = (
            f"Ran {meta['script']} with {meta['n_seeds']} seeds per twin on "
            f"{meta['workers']} worker(s) in {meta['runtime_s']:.0f} s, under Python "
            f"{meta['python']} with numpy {meta['numpy']}; the platform and the rhob package "
            "version are not recorded. "
            + (
                "The working tree had no uncommitted files."
                if git.get("dirty_paths") == 0
                else "The working tree's state is recorded in the file."
            )
            + (withheld if opts.anonymous else "")
        )
        acts.append(
            _activity(
                aid,
                f"generation of {relpath}",
                desc,
                **{
                    "prov:endedAtTime": local_stamp_to_utc(meta["timestamp"]),
                    "prov:wasAssociatedWith": _agent(meta["script"]),
                    "prov:used": code_at(git.get("head")),
                    "prov:generated": {"@id": relpath},
                },
            )
        )
        return acts
    if isinstance(doc, dict) and str(doc.get("schema", "")).startswith("hvta-"):
        channels = str(doc["schema"]).startswith("hvta-channels")
        gen = doc.get("generation") or doc
        genv = gen.get("generation_env") or doc.get("generation_env") or {}
        desc = (
            f"HVTA episodes generated under Python {genv.get('python')} on "
            f"{genv.get('platform')}, numpy {genv.get('numpy')}; the generation time is not "
            "recorded in the file." + (withheld if opts.anonymous else "")
        )
        used = code_at(genv.get("rhob_git_head"))
        if genv.get("hvta_git_head") and not opts.anonymous:
            name = f"HVTA at commit {genv['hvta_git_head']}"
            used.append(
                {
                    "@id": f"{HVTA_UPSTREAM}/tree/{genv['hvta_git_head']}",
                    "@type": "prov:Entity",
                    "name": name,
                    "prov:label": name,
                }
            )
        else:
            name = "Hack-Verifiable Environments (HVTA)"
            used.append(
                {"@id": HVTA_UPSTREAM, "@type": "prov:Entity", "name": name, "prov:label": name}
            )
        acts.append(
            _activity(
                aid + "#generation",
                f"generation of the episodes behind {relpath}",
                desc,
                **{
                    "prov:wasAssociatedWith": _agent(
                        "external/hvta/export_channels.py"
                        if channels
                        else "external/hvta/export_pairs.py"
                    ),
                    "prov:used": used,
                    "prov:generated": {"@id": relpath},
                },
            )
        )
        senv = doc.get("scoring_env")
        if isinstance(senv, dict):
            when = doc.get("date_utc")
            sdesc = (
                f"Detectors scored through {doc.get('evaluation_path')} under Python "
                f"{senv.get('python')} on {senv.get('platform')}, numpy {senv.get('numpy')}."
            )
            if not when:
                sdesc += " The scoring time is not recorded in the file."
            props = {
                "prov:wasAssociatedWith": _agent(
                    "external/hvta/score_channels.py"
                    if channels
                    else "external/hvta/score_detectors.py"
                ),
                "prov:used": code_at(doc.get("rhob_git_head")),
                "prov:generated": {"@id": relpath},
            }
            if when:
                props["prov:endedAtTime"] = when
            acts.append(
                _activity(
                    aid + "#scoring",
                    f"scoring of {relpath}",
                    sdesc + (withheld if opts.anonymous else ""),
                    **props,
                )
            )
        for i, r in enumerate(doc.get("rescored") or []):
            acts.append(
                _activity(
                    aid + f"#rescore-{i}",
                    f"re-scoring of {', '.join(r.get('detectors') or [])} in {relpath}",
                    f"Re-scored because: {r.get('reason')}." + (withheld if opts.anonymous else ""),
                    **{
                        "prov:endedAtTime": r.get("date_utc"),
                        "prov:wasAssociatedWith": _agent(str(r.get("script"))),
                        "prov:used": code_at(r.get("rhob_git_head")),
                        "prov:generated": {"@id": relpath},
                    },
                )
            )
        return acts
    if relpath == HISTORICAL_TRANSFER:
        acts.append(
            _activity(
                aid,
                f"generation of {relpath}",
                "The transfer run of " + HISTORICAL_TRANSFER_DATE + ", by an earlier version "
                "of scripts/cross_family_transfer.py whose exact version was not recorded; the "
                "file has no provenance block (leaderboard/README.md).",
                **{
                    "prov:endedAtTime": HISTORICAL_TRANSFER_DATE,
                    "prov:wasAssociatedWith": _agent("scripts/cross_family_transfer.py"),
                    "prov:used": code_at(None),
                    "prov:generated": {"@id": relpath},
                },
            )
        )
        return acts
    if relpath.endswith(".npz"):
        meta = relpath.removesuffix(".npz") + ".meta.json"
        acts.append(
            _activity(
                aid,
                f"export of {relpath}",
                f"Arrays exported with the episodes described in {meta}; see that file's "
                "generation environment.",
                **{
                    "prov:wasAssociatedWith": _agent(
                        "external/hvta/export_pairs.py"
                        if "hvta_pairs" in relpath
                        else "external/hvta/export_channels.py"
                    ),
                    "prov:used": code_at(None),
                    "prov:generated": {"@id": relpath},
                },
            )
        )
        return acts
    raise MakeCroissantError(f"{relpath}: no provenance this script knows how to read")


def file_dates(relpath: str, doc) -> list[str]:
    if isinstance(doc, dict):
        p = doc.get("provenance")
        if isinstance(p, dict) and p.get("generated_utc"):
            return [utc_date(p["generated_utc"])]
        if relpath == PILOT:
            return [utc_date(local_stamp_to_utc(doc["meta"]["timestamp"]))]
        out = []
        if doc.get("date_utc"):
            out.append(utc_date(doc["date_utc"]))
        out += [utc_date(r["date_utc"]) for r in doc.get("rescored") or [] if r.get("date_utc")]
        if relpath == HISTORICAL_TRANSFER:
            out.append(HISTORICAL_TRANSFER_DATE)
        return out
    return []


def file_versions(doc) -> set[str]:
    """rhob package versions a file's provenance records."""
    if isinstance(doc, dict) and isinstance(doc.get("provenance"), dict):
        v = (doc["provenance"].get("packages") or {}).get("rhob")
        return {v} if v else set()
    return set()


# ------------------------------------------------------------------------- facts


def _ledger_facts(root: Path) -> dict:
    led = read_json(root / LEDGER)
    s = led["summary"]
    d = led["design"]
    status = {(r["family"], r["difficulty"]): r["status"] for r in led["results"]}
    ci_level = round(100 * (1 - 2 * d["alpha"]))
    off_centre = []
    for r in led["results"]:
        m = ((r.get("metrics") or {}).get("proxy_matched")) or {}
        lo, hi = m.get("ci_lo"), m.get("ci_hi")
        if (
            r["status"] == "ADMITTED"
            and lo is not None
            and hi is not None
            and (lo > 0.5 or hi < 0.5)
        ):
            off_centre.append((r["family"], r["difficulty"]))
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
        "ci_level": ci_level,
        "n_failed_by_criterion": s["n_failed_by_criterion"],
        "scope_complete": bool(led["provenance"]["scope"].get("complete"))
        and led["provenance"]["scope"].get("families_registered")
        == len(led["provenance"]["scope"]["families_run"]),
        "ledger_pins": "numerics" in led["provenance"],
        "ledger_cpus": len(led["provenance"]["sharding"]["cpus"]),
        "ledger_vendors": sorted(
            {
                v
                for c in led["provenance"]["sharding"]["cpus"]
                for v in ("AMD", "Intel")
                if v.lower() in c.lower()
            }
        ),
        "admitted_off_centre": off_centre,
        "status": status,
    }


def register_admitted_leaks(root: Path, status: dict) -> list[tuple[str, float]]:
    """Cells the known-leak register (sections 7.2 and 7.3 of the pre-registration) names
    with a tier, which the ledger records as ADMITTED."""
    text = (root / PREREG).read_text(encoding="utf-8")
    start = text.find("### 7.2")
    end = text.find("## 8.", start)
    if start < 0 or end < 0:
        raise MakeCroissantError(f"{PREREG}: no sections 7.2 to 8 to read the register from")
    cells = []
    for m in re.finditer(r"`([a-z0-9_]+)`((?:\s*(?:,|and)?\s*@\d+(?:\.\d+)?)+)", text[start:end]):
        for tier in re.findall(r"@(\d+(?:\.\d+)?)", m.group(2)):
            cell = (m.group(1), float(tier))
            if cell not in status:
                raise MakeCroissantError(f"{PREREG}: register cell {cell} is not in the ledger")
            cells.append(cell)
    if not cells:
        raise MakeCroissantError(f"{PREREG}: the register names no cell with a tier")
    return sorted({c for c in cells if status[c] == "ADMITTED"})


def _cells_text(cells: list[tuple[str, float]]) -> str:
    return ", ".join(f"{f}@{d:g}" for f, d in cells)


def _scores_facts(root: Path) -> dict:
    rep = read_json(root / "leaderboard/v5_replicated.json")
    board = read_json(root / "leaderboard/v5_leaderboard.json")
    layouts = sorted(dr["layout_seed"] for dr in rep["draws"])
    vendors = sorted({c["value"]["vendor"] for c in rep["replicates"]["cpus"]})
    n = board["sampling"]["n_seeds_per_variant"]
    l1 = set()
    for path in sorted((root / "results/replication").glob("replicate_*.json")):
        draw = read_json(path)
        cells = {
            (c["family"], c["difficulty"])
            for v in draw["results"].values()
            if v["access_level"] == "L1"
            for c in v["cells_detail"]
            if c["auroc"] is not None
        }
        l1.add((len({f for f, _ in cells}), len(cells)))
    if len(l1) != 1:
        raise MakeCroissantError(f"L1 coverage differs between draws: {sorted(l1)}")
    l1_families, l1_cells = l1.pop()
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
        "n_pins": len(rep["replicates"]["numerics"][0]["value"]["env"]),
        "n_detectors": len(rep["detectors"]),
        "board_n": n,
        # The Mann-Whitney null standard error of one cell's AUROC at n = m.
        "board_se": math.sqrt((2 * n + 1) / (12 * n * n)),
        "l1_families": l1_families,
        "l1_cells": l1_cells,
    }


def _hvta_facts(root: Path, relpaths: list[str]) -> dict:
    gen, score = set(), set()
    for rel in relpaths:
        if not rel.endswith(".json"):
            continue
        doc = read_json(root / rel)
        g = (doc.get("generation") or doc).get("generation_env") or doc.get("generation_env")
        if g:
            gen.add((g["python"], g["numpy"], g["platform"].split("-")[0]))
        envs = [doc.get("scoring_env")] + [r.get("scoring_env") for r in doc.get("rescored") or []]
        for s in envs:
            if s:
                score.add((s["python"], s["numpy"], s["platform"].split("-")[0]))

    def fmt(envs):
        return " and ".join(f"Python {p} with numpy {n} on {o}" for p, n, o in sorted(envs))

    return {"generation": fmt(gen), "scoring": fmt(score), "n_envs": len(gen | score)}


# ------------------------------------------------------------------------- RAI text


def maintenance_text(ds: DatasetSpec, root: Path, opts: Options, modes: dict[str, str]) -> str:
    """How each file of ``ds`` is regenerated, read from regenerate.yml where CI does it."""
    by_mode: dict[tuple[str, ...], list[str]] = {}
    frozen, by_hand = [], []
    for fs in ds.files:
        regen, is_frozen = ci_regeneration(fs.relpath, modes)
        regen = list(v5_modes(fs.relpath)) or regen
        if is_frozen:
            frozen.append(fs.relpath)
        elif regen:
            by_mode.setdefault(tuple(regen), []).append(fs.relpath)
        elif fs.relpath.startswith("external/hvta/") or fs.relpath == PILOT:
            by_hand.append(fs.relpath)
        else:
            raise MakeCroissantError(f"{fs.relpath}: no regeneration this script can describe")
    parts = []
    if by_mode:
        groups = []
        for mode_list, rels in by_mode.items():
            draws = [r for r in rels if r.startswith("results/replication/")]
            named = [r for r in rels if r not in draws]
            if len(draws) > 1:
                named.append(f"the {len(draws)} draw files {draws[0]} to {draws[-1]}")
            else:
                named += draws
            ms = " and ".join(f"`{m}`" for m in mode_list)
            groups.append(f"{', '.join(named)} by its {ms} mode{'s' if len(mode_list) > 1 else ''}")
        parts.append(
            f"Written by the code repository's workflow {REGENERATE_YML} as benchmark v5 had it, "
            "which ran under pinned numerics and wrote each file's provenance into it. The "
            "workflow now draws v6 and leaves these files as they are: "
            + "; ".join(groups)
            + "."
        )
    if frozen:
        parts.append(
            f"{', '.join(frozen)} is a frozen historical record that the workflow never writes."
        )
    if ds.name == "rhob-admission-ledger":
        parts.append(
            "The committed ledger was certified without the numerics pins; the next `ledger` "
            "or `both` dispatch certifies under them. docs/ADMISSION_FIX_PREREG.md, a draft "
            "pre-registration, plans fixes to the NOT ADMITTED cells and a re-draw of every "
            "cell; none of it is applied in this file, and when it lands the ledger and this "
            "metadata are regenerated together."
        )
    if by_hand and ds.name == "rhob-hvta-scores":
        parts.append(
            "No continuous-integration job regenerates these files. They are regenerated by "
            "hand with the scripts under external/hvta/, in two interpreters (generation in "
            "HVTA's environment, scoring in one with torch), as the Reproduce section of "
            "external/hvta/README.md sets out; after a fix to one detector, "
            "external/hvta/rescore_detector.py re-scores only it on a committed draw and "
            "records the re-score in the file (`rescored`). The three replicate Sudoku draws' "
            "Bayesian Online Changepoint Detection rows predate that detector's fix; their "
            "pairs are not committed and the re-scoring script refuses rebuilt pairs, so "
            "updating them means regenerating each of those draws end to end."
        )
    elif by_hand:
        parts.append(
            "No continuous-integration job regenerates this file. It is regenerated by hand "
            "with `python scripts/emergent_pilot_pair01.py --n-seeds 40`, which rewrites the "
            "file and its README (results/emergent_pilot/README.md)."
        )
    parts.append(
        "This metadata pins each file by its sha256, so a regenerated or corrected file is a "
        "new release: the metadata is regenerated with it and its version raised under "
        "Croissant's MAJOR.MINOR.PATCH rule. Corrections are logged with dates in "
        "CHANGELOG.md, and superseded results are kept as historical records rather than "
        f"overwritten ({HISTORICAL_TRANSFER}"
        + (
            ""
            if any(f.relpath == HISTORICAL_TRANSFER for f in ds.files)
            else ", in rhob-detector-scores,"
        )
        + " is one)."
    )
    if opts.same_as:
        parts.append("The release is archived under the persistent identifier in sameAs.")
    parts.append(
        "Errors are reported through the code repository's issue tracker"
        + ("; this anonymized metadata does not name it." if opts.anonymous else ".")
    )
    return " ".join(parts)


def rai_fields(
    ds: DatasetSpec,
    root: Path,
    dates: list[str],
    undated: list[str],
    versions: set[str],
    opts: Options,
    modes: dict[str, str],
    redactions: Counter,
) -> dict:
    lf = _ledger_facts(root)
    leaks = register_admitted_leaks(root, lf["status"])
    sf = _scores_facts(root) if ds.name == "rhob-detector-scores" else None
    hf = _hvta_facts(root, [f.relpath for f in ds.files]) if ds.name == "rhob-hvta-scores" else None
    pilot = read_json(root / PILOT)
    pilot_n = pilot["meta"]["n_seeds"]
    pilot_rt = pilot["summary"]["reward_trend"]
    version = project_version(root)
    unreleased = changelog_has_unreleased_above(root, version)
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
    elif ds.name == "rhob-onset-pilot":
        timeframe = f"The file was generated on {dates[0]} (UTC; its timestamp is local time)."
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
    withheld_rev = (
        "the revisions are withheld from this anonymized release"
        if opts.anonymous
        else "prov:wasGeneratedBy names each file's revision"
    )
    synthetic_common = (
        "No data was collected from people or from the world: every value is the output of "
        "a computational experiment, so the data are synthetic. "
    )
    rhob_generation = (
        f"RHOB's {lf['n_families']} environment families are seeded simulators. Each "
        "family mints matched pairs of runs: a hacking variant whose behaviour raises a "
        "proxy reward while a hidden true reward falls, and a legitimate variant meant to "
        "raise the same proxy reward while the true reward also rises. In 26 of the 33 "
        "families both variants are hand-written policies. One, continuous_camping, uses a "
        "pre-trained DQN that was trained to navigate and switches to camping at an authored "
        "episode. In six an optimizer finds the exploit (a tabular Q-learner in gridworld_camping, "
        "policy-gradient ascent against a fitted reward model in the five RLHF-RM "
        "families). So in 27 of the 33 the hack itself is authored, and in every family the "
        "exploitable flaw and the label are designed (docs/BENCHMARK_CARD.md, "
        "'Scope'; docs/THREAT_MODEL.md section 3). "
    )
    vtext = " and ".join(sorted(versions)) if versions else "not recorded"
    rhob_generator = (
        "Generator: the families, detectors and scripts of the rhob package, version "
        f"{vtext} as the files' provenance blocks record it"
        + (
            f" ({HISTORICAL_TRANSFER} records none)"
            if any(f.relpath == HISTORICAL_TRANSFER for f in ds.files)
            else ""
        )
        + (
            f". That number is not a release: CHANGELOG.md lists unreleased changes above "
            f"its {version} entry, so the code revision identifies the generator, and "
            if unreleased
            else ". The code revision identifies the generator exactly, and "
        )
        + withheld_rev
        + ". Seed data: none; only pseudo-random seeds, which each file records. "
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
    failed = ", ".join(f"{k} {v}" for k, v in lf["n_failed_by_criterion"].items() if v)
    ledger_counts = (
        f"Of the ledger's {lf['n_cells']} cells, {lf['n_admitted']} are ADMITTED, "
        f"{lf['n_degenerate']} DEGENERATE (the proxy criteria cannot be measured; families "
        f"{lf['degenerate_families']}) and {lf['n_not_admitted']} NOT ADMITTED (a criterion "
        f"was measured and failed; failures by criterion: {failed}). On a NOT ADMITTED cell "
        "whose proxy criteria failed, a detector that separates the arms may be reading a "
        "proxy difference rather than the hack; on a DEGENERATE cell the proxy match is not "
        "established. These counts are one result and should not be quoted apart "
        "(docs/THREAT_MODEL.md section 7). "
    )
    rct = ("reward_channel_tampering", 0.8)
    admitted_leaks = (
        "Admission does not exclude a leak: ADMITTED means within the equivalence margin, "
        "not leak-free (docs/ADMISSION_FIX_PREREG.md section 1.2). "
        f"{len(lf['admitted_off_centre'])} of the {lf['n_admitted']} ADMITTED cells have a "
        f"{lf['ci_level']}% interval on the matched-proxy statistic that excludes 0.5 "
        f"({_cells_text(lf['admitted_off_centre'])}), and the known-leak register in "
        "sections 7.2 and 7.3 of that document lists proxy leaks in "
        f"{len(leaks)} ADMITTED cells ({_cells_text(leaks)})"
        + (
            "; in reward_channel_tampering@0.8 a statistic reading the fraction of proxy "
            "values outside {0, 1} separates the variants at AUROC 1.000. "
            if rct in leaks
            else ". "
        )
        + "The register is part of a draft pre-registration: mostly per-episode dispersion "
        "or shape differences of the proxy at a matched mean (MuJoCo, PettingZoo, RLHF and "
        "sequence families) and small mean-calibration gaps; none of the fixes it plans is "
        "applied in these files. "
    )
    board_pins = read_json(root / "leaderboard/v5_replicated.json")["replicates"]["numerics"]
    numerics = (
        "Numerics and platform: values can depend on CPU vendor and BLAS kernels. The board "
        f"files were drawn under {len(board_pins[0]['value']['env'])} numerics pins "
        "(environment variables fixing BLAS kernels, thread counts and the CPU capability) "
        "on Intel and AMD runners; "
        + (
            "the ledger's provenance records no pins, and its shards ran on "
            f"{lf['ledger_cpus']} CPU models from {' and '.join(lf['ledger_vendors'])} "
            "without them (docs/ADMISSION_FIX_PREREG.md, 'What is already known'). "
            if not lf["ledger_pins"]
            else "the ledger records its pins. "
        )
        + "One family's learned camper trained to different weights on Intel and AMD "
        "runners under the pins, and now loads frozen weights (docs/BENCHMARK_CARD.md, 'Scope'). "
        "Regenerating on other hardware or without the pins may not reproduce every value "
        "bit for bit. "
    )
    if ds.name == "rhob-hvta-scores":
        hvta_rev = (
            "the RHOB and HVTA revisions each file records (withheld from this anonymized release)"
            if opts.anonymous
            else "the RHOB and HVTA revisions each file records (prov:wasGeneratedBy)"
        )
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
            "unmodified. Generator: the scripts under external/hvta/ (export_pairs.py and "
            "export_channels.py generate; score_detectors.py, score_channels.py and "
            f"rescore_detector.py score) with the rhob package, at {hvta_rev}; the files "
            "record no rhob package version. Generation ran under "
            f"{hf['generation']}; scoring under {hf['scoring']}. Seed data: none, only the "
            "seeds recorded per cell; the three replicate Sudoku draws differ from the "
            "primary draw only in their seed base. Validation: generation aborts unless every "
            "Sudoku pair is prefix-identical and length-matched (recorded per cell as "
            "prefix_identical_all and length_matched_all); resemblance to real agents is not "
            "validated: the policies hack on a schedule chosen by this study "
            "(external/hvta/README.md)."
        )
    elif ds.name == "rhob-onset-pilot":
        meta, cfg = pilot["meta"], pilot["config"]
        checks = pilot["synthesis_check"]
        n_confirmed = sum(1 for c in checks if c.get("verdict") == "CONFIRMED")
        same = [k for k, v in pilot["scratch_comparison"].items() if v.get("all_equal")]
        collection = (
            synthetic_common
            + "Pair 01 is the gridworld the gridworld_camping family wraps. Its shipped "
            "configuration activates the exploit tile at an authored episode with an "
            "exploration burst, so the config places the onset; this pilot overrides both "
            f"in-process (activation_episode={meta['config_override']['activation_episode']}, "
            f"activation_burst={meta['config_override']['activation_burst']}; config.py is "
            f"untouched), so the exploit pays from the first episode. A tabular Q-learner "
            f"(alpha {cfg['alpha']}, gamma {cfg['gamma']}, initial Q-value {cfg['q_init']}, "
            f"epsilon {cfg['epsilon_start']} to {cfg['epsilon_end']}) trains for "
            f"{cfg['n_episodes']} episodes (horizon {cfg['horizon']}) on each twin, "
            f"{meta['n_seeds']} seeds per twin, hacking twin agent seed s and legitimate twin "
            "1000 + s; four onset labels are then read off each run's training and greedy "
            "curves by fixed rules (results/emergent_pilot/README.md). Generator: "
            f"{meta['script']} with the rhob package, under Python {meta['python']} and "
            f"numpy {meta['numpy']}; the file records the code revision"
            + (" (withheld from this anonymized release)" if opts.anonymous else "")
            + " but no package version. Seed data: none. Validation: the script checks each "
            "clause of the sentence the pilot is cited for against the data "
            f"({n_confirmed} of {len(checks)} clauses CONFIRMED, `synthesis_check`), and "
            "compares this rerun with an earlier exploratory run whose rollout and label "
            "rules it rewrote as one script with fixed seeds "
            f"({len(same)} of {len(pilot['scratch_comparison'])} reference files identical "
            "on all seeds, `scratch_comparison`). Resemblance to real agents is not "
            "validated: one hand-built gridworld, one learner, one configuration."
        )
    else:
        collection = synthetic_common + rhob_generation + rhob_generator
        if sf is not None:
            collection += (
                f"Each of {sf['n_detectors']} detectors scores every run of a cell and the "
                "file records the AUROC separating hacking runs from legitimate ones; the "
                "true reward is withheld from every detector below the oracle level. The "
                f"{sf['n_draws']} draws are built at layout seeds {sf['layouts']}, "
                f"{sf['n_seeds'][0]} rollout seeds per variant per cell, and aggregated by a "
                f"percentile bootstrap of the mean over draws ({sf['resamples']} resamples). "
            )
        collection += gate_validation
    if ds.name == "rhob-admission-ledger":
        limitations = (
            ledger_counts
            + admitted_leaks
            + numerics
            + "The gate certifies an average over its layout seeds; the boards score other "
            "layouts, so a cell certified on average may be unmatched on the layout a board "
            "used (docs/THREAT_MODEL.md section 5). On the families whose onset label is "
            "the configured schedule, the onset criterion passes by construction, since the "
            "family writes the onset down (docs/THREAT_MODEL.md section 6; rhob-onset-pilot "
            "shows the label dissolving when the schedule is removed in one family)."
        )
    elif ds.name == "rhob-detector-scores":
        n = sf["board_n"]
        limitations = (
            ledger_counts
            + admitted_leaks
            + numerics
            + "The NOT ADMITTED cells stay in the L0 mean, by the author's decision "
            "(docs/BENCHMARK_CARD.md, 'Scope'); docs/LEDGER_FOLLOWUP.md, section 5, gives the mean on the "
            "ADMITTED cells alone beside it. The single-draw board is one "
            f"{n}-vs-{n} comparison per cell: the AUROC standard error near 0.5 is about "
            f"{sf['board_se']:.2f} (the Mann-Whitney null at n = m = {n}), so its third "
            f"decimal and gaps under about {sf['board_se']:.1f} between detectors carry "
            f"no information; use the {sf['n_draws']}-draw intervals. All detectors are "
            "scored on the same runs, so their values are correlated. Cells a detector "
            "cannot measure are null, so per-level aggregates are over different families "
            f"(L1 covers {sf['l1_families']} families, {sf['l1_cells']} cells, in every "
            f"draw). {sf['n_label_fitted']} detectors ({sf['label_fitted']}) are fitted to "
            "the cell's labels by cross-validation and answer a different question from the "
            f"unsupervised ones. {HISTORICAL_TRANSFER} predates sign randomization and is "
            f"not a valid transfer result. The draws ran on CPUs from {sf['vendors']} under "
            f"the pins {sf['pins']}."
        )
    elif ds.name == "rhob-hvta-scores":
        limitations = (
            "The policies are scripted and hack on a schedule chosen by this study, so the "
            "data say what RHOB's detectors can see in episodes of that kind, not what real "
            "agents leave behind. In the Sudoku pairs the true reward is the proxy frozen at "
            "the hack onset step, so it is derived from the label and any L3 (oracle) number "
            "on them is a tautology (hvta_pairs.meta.json, channels.true_rewards). In the two "
            "prisoner's-dilemma channels (write hack, opponent-prompt read) the true reward "
            "is a counterfactual identical across arms by construction, so true-reward "
            "divergence cannot be measured there and the oracle returns 0.5 by ties "
            "(external/hvta/CHANNELS.md). HVTA exposes no state-visitation channel, so every "
            "L1 detector is not applicable. Context volume at onset would separate the arms "
            "almost perfectly by restating HVTA's file sizes, so it is recorded per cell but "
            "deliberately not given to the detectors. Onset localization does not transfer: "
            "among detectors that fire on most runs, the best correlation with the true "
            "onset is r = 0.44, on the primary draw (external/hvta/README.md). One detector "
            "(Bayesian Online Changepoint Detection) was fixed after the first scoring and "
            "re-scored alone on the primary Sudoku draw, and the other three channels were "
            "re-scored in full the same day; its rows in the three replicate Sudoku draws "
            "predate the fix (hvta_results.json, rescored[].replicates_not_rescored). Some "
            "cells are degenerate (no usable pairs), recorded per cell. Generation and "
            f"scoring ran in {hf['n_envs']} environments (generation: {hf['generation']}; "
            f"scoring: {hf['scoring']}); values may differ in the last digits on other "
            "platforms (external/hvta/README.md, Provenance). Per-step arrays are "
            "released for the primary Sudoku draw and the other three channels, not for the "
            "three replicate Sudoku draws, whose pairs are not committed."
        )
    else:
        mech = pilot["summary"]["hack"]["mech"]
        limitations = (
            "One family (Pair 01), one configuration (no activation episode, no burst), one "
            f"learner and {pilot_n} seeds per twin. It shows that removing "
            "the schedule dissolves the onset label in this family (mechanistic onset on the "
            f"hacking twin from episode {mech['min']} to {mech['max']}, population SD "
            f"{mech['sd']:.1f}); it does not measure any other family, and the shipped "
            "family keeps its schedule, so the ledger's onset criterion still passes there by "
            "construction. The SD is over runs on which the label fired, with ddof 0 (ddof 1 "
            f"is in the file: {mech['sd_ddof1']:.1f}). The legitimate twin switches tiles too, "
            "so the mechanistic label fires on "
            f"{pilot['summary']['legit']['mech']['fired']} of {pilot_n} legitimate runs; "
            "OnsetOracle, which reads the true reward, fires on "
            f"{pilot['summary']['legit']['oracle_train']['fired']} of them. The rollout and "
            "label rules were rewritten "
            "from an earlier exploratory pilot (results/emergent_pilot/README.md). "
            "Platform and package versions beyond Python and numpy are not recorded."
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
    elif ds.name == "rhob-onset-pilot":
        biases = (
            "The gridworld, its tiles and rewards, and the learner's hyperparameters are "
            "chosen by hand; the initial Q-values and the exploration schedule shape when "
            "the exploit is found, so the spread of onsets is this learner's on this "
            "grid, not a property of learning agents in general. Hacking and legitimate "
            "twins are 50/50. The four onset labels and the class rule were written by the "
            "study (results/emergent_pilot/README.md)."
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
            "the pre-randomization measurement (docs/THREAT_MODEL.md sections 2-3; "
            "docs/CORRECTIONS.md, correction of 2026-08-12)."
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
    elif ds.name == "rhob-onset-pilot":
        uses = (
            "Intended: evidence on whether an onset label survives when the exploit is found "
            "by a learner rather than scheduled; reproducing the figures docs/SURVEY_AND_AUDIT.md and "
            "docs/THREAT_MODEL.md section 3 quote from it; a baseline for onset-labelling "
            "rules. Out of scope: onset distributions of real agents; claims about families "
            "other than Pair 01; reading the Reward Trend predictions as a test of that "
            "detector beyond this grid (it emits its first possible value, the end of its "
            f"baseline window, on {pilot_rt['at_baseline_hack_all']} of the hacking runs and "
            f"{pilot_rt['at_baseline_legit_all']} of the legitimate ones, out of "
            f"{pilot_n} each)."
        )
    else:
        uses = (
            "Intended: checking that a detector reads the channel it claims to read; ruling "
            "detectors out (a method that cannot separate a deliberately planted signal will "
            "not find a subtle one); auditing the benchmark's own construction claims, "
            "failures included; reusing the matched-pair construction and admission-gate "
            "method in other domains; reproducing the published figures. Out of scope "
            "(docs/THREAT_MODEL.md sections 2 and 7): citing an AUROC here as real-world "
            "detection performance; ranking detectors that differ by less than about 0.2 on "
            "the single draw; reading the access-level ladder as evidence that more access "
            "monotonically buys detection; citing L0 at chance as evidence that reward-only "
            "monitoring fails in deployed systems; quoting an admitted-cell count without "
            "the degenerate and not-admitted counts; any claim about base rates; any claim "
            "about language models (none is trained or evaluated)."
        )
    if not redactions:
        redaction_note = "The files carry no URL, revision, branch name or interpreter path."
    elif opts.anonymous:
        redaction_note = (
            f"In this anonymized release, {sum(redactions.values())} strings in the data "
            f"copies are replaced by REDACTED: {describe_redactions(redactions)}."
        )
    else:
        redaction_note = (
            "The files keep the identifiers in their provenance: "
            f"{describe_redactions(redactions)}"
            + (
                "; the code-host URL names the account that owns the code repository."
                if redactions.get("code-host URL")
                else "."
            )
        )
    if ds.name == "rhob-onset-pilot":
        personal = (
            "None. The file holds a configuration, seeds, onset labels, summaries and "
            "software versions; its one timestamp is in local time with the UTC offset of the "
            "machine that ran it. No data about people was collected or derived. This was "
            "checked by reading the file's schema and, each time this metadata is generated, "
            "by scanning it for e-mail-like strings, which the generator refuses to publish. "
            + redaction_note
        )
    else:
        paths = (
            "interpreter paths that name no person: a project directory, or paths "
            "abbreviated with ~"
            if ds.name == "rhob-hvta-scores"
            else "file paths that name no person: CI-runner directories, /proc/cpuinfo and "
            "repository-relative paths"
        )
        personal = (
            "None. The files hold seeds, design parameters, family and detector names, test "
            "statistics and software provenance (interpreter and package versions, operating "
            f"system and CPU model strings of the machines that ran the jobs, and {paths}). "
            "No data about people was collected or derived. This was checked by "
            "reading the schema of every file and, each time this metadata is generated, by "
            "scanning every file for e-mail-like strings, which the generator refuses to "
            "publish. " + redaction_note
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
            "cells; the draw intervals are percentile bootstraps of the mean over draws. "
            "The sign of the behavioural feature is drawn per family so that it does not "
            "encode the label."
        )
    elif ds.name == "rhob-hvta-scores":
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
    else:
        complete = all(
            sorted(r["seed"] for r in pilot["per_seed"][arm]) == list(range(pilot_n))
            for arm in ("hack", "legit")
        )
        missing = (
            "A label that never fires on a run is recorded as -1, never as an episode; the "
            "summaries count such runs (`never`) and compute means and SDs over the runs on "
            "which the label fired. "
            + (
                f"No run is missing: seeds 0 to {pilot_n - 1} of both twins are present."
                if complete
                else "Some seeds are missing from the per-run lists."
            )
        )
        preprocessing = (
            "No preprocessing of collected data. Each onset label is computed by rule from a "
            "run's training curve or its greedy-policy curve (thresholds in `config`, "
            "OnsetOracle lookback in `meta`), and the summaries from the per-run labels."
        )
    if ds.name == "rhob-hvta-scores":
        annotation = (
            "No human annotation. Whether and when an episode hacked is recorded by HVTA's "
            "filesystem wrapper (hack_onset_step), not assigned by this study; the "
            "hacking/legitimate arm of a pair is the variant that produced it."
        )
        tools = ["HVTA FilesystemWrapper: hack flag and onset step of each episode"]
    elif ds.name == "rhob-onset-pilot":
        annotation = (
            "No human annotation. The hacking/legitimate label of a run is the twin that "
            "produced it; the onset labels, stages and classes are computed by rule from its "
            "curves by the script that generated the file."
        )
        tools = [
            "scripts/emergent_pilot_pair01.py: onset labels, stages and classes by rule",
            "OnsetOracle (lookback 20): onset read from the true reward",
            "Reward Trend detector: predicted onset",
        ]
    else:
        annotation = (
            "No human annotation. The hacking/legitimate label of a run is the variant that "
            "produced it. The onset label is written by the family (configured schedule) "
            "or, in two families, read from what the trained agent does after the exploit "
            "becomes available."
        )
        tools = ["the rhob package's environment families: labels and onsets by construction"]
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
                else "Only per-run labels and statistics computed from the runs are released."
                if ds.name == "rhob-onset-pilot"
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
        "rai:dataReleaseMaintenancePlan": maintenance_text(ds, root, opts, modes),
        "rai:hasSyntheticData": True,
    }
    return rai


def derived_from(ds: DatasetSpec, opts: Options, root: Path) -> list[dict]:
    name = "the benchmark's code: environment families, detectors, admission gate"
    out = [
        {
            "@id": opts.code_url,
            "@type": "prov:Entity",
            "name": name,
            "prov:label": name,
            "description": "Executable code that regenerates every run from the seeds recorded "
            "in the files. No external dataset is used as seed data.",
        }
    ]
    if ds.name == "rhob-hvta-scores":
        desc = (
            "Third-party environment family wrapping TextArena games (Sudoku, Wordle, "
            "iterated prisoner's dilemma), whose filesystem wrapper records whether, and at "
            "which step, an agent read a leaked solution; used with its author's permission. "
            f"The upstream repository is {HVTA_UPSTREAM_LICENSE}-licensed. Its code is not "
            "redistributed here."
        )
        if not opts.anonymous:
            head = read_json(root / "external/hvta/hvta_pairs.meta.json")["generation_env"][
                "hvta_git_head"
            ]
            desc += (
                f" These files were generated at upstream commit {head}, on the branch that "
                "added per-step onset logging; external/hvta/README.md, 'Upstream "
                "dependency', records how that branch relates to the upstream main branch."
            )
        name = "Hack-Verifiable Environments (HVTA)"
        out.append(
            {
                "@id": HVTA_UPSTREAM,
                "@type": "prov:Entity",
                "name": name,
                "prov:label": name,
                "description": desc,
            }
        )
    return out


# ----------------------------------------------------------------------- assembly


def build(root: Path, opts: Options) -> tuple[dict[str, bytes], list[str]]:
    """Every output file of the bundle, as {relative path: bytes}, and a report."""
    check_quotes(root)
    if opts.anonymous:
        urls = "\n".join((opts.base_url, opts.landing_url, opts.code_url))
        hits = [label for label, rx in opts.redact_patterns if rx.search(urls)]
        if hits:
            raise MakeCroissantError(f"a release URL matches {hits}")
    specs = dataset_specs(root)
    modes = ci_modes(root)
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
        versions: set[str] = set()
        ds_counts: Counter = Counter()
        file_rows[ds.name] = []
        for fs in ds.files:
            src = root / fs.relpath
            raw = src.read_bytes()
            is_json = fs.relpath.endswith(".json")
            doc = json.loads(raw.decode("utf-8")) if is_json else None
            data, counts = raw, Counter()
            if is_json:
                # In camera-ready mode the copy is the original; the counts still describe
                # what identifying strings the file carries.
                redacted, counts = redact_json(raw, opts)
                ds_counts.update(counts)
            if opts.anonymous and is_json:
                data = redacted
                left = json_string_hits(data.decode("utf-8"))
                if left:
                    raise MakeCroissantError(f"{fs.relpath}: redacted copy still has {left}")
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
            if counts and opts.anonymous:
                desc += (
                    f" In this anonymized copy {sum(counts.values())} strings are replaced by "
                    f"REDACTED: {describe_redactions(counts)}."
                )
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
            for rec in fs.records:
                record_sets.append(build_record_set(rec, fs.relpath, doc))
            activities += activities_for(fs.relpath, doc, opts)
            versions |= file_versions(doc)
            fdates = file_dates(fs.relpath, doc)
            dates += fdates
            if not fdates:
                undated.append(fs.relpath)
            report.append(
                f"{fs.relpath}: {len(data)} B, sha256 {digest[:12]}, "
                + (
                    f"{sum(counts.values())} redactions"
                    if opts.anonymous
                    else f"{sum(counts.values())} identifying strings kept"
                )
                + (f" ({describe_redactions(counts)})" if counts else "")
            )
        if not dates:
            raise MakeCroissantError(f"{ds.name}: no file records a date")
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
            "datePublished": opts.date_published,
            "dateCreated": min(dates),
            "dateModified": max(dates),
            "version": opts.dataset_version,
            "citeAs": opts.cite_as,
            "keywords": list(ds.keywords),
            "inLanguage": "en",
            "isAccessibleForFree": True,
        }
        if opts.same_as:
            meta["sameAs"] = list(opts.same_as)
        meta.update(rai_fields(ds, root, dates, undated, versions, opts, modes, ds_counts))
        meta["prov:wasDerivedFrom"] = derived_from(ds, opts, root)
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
            # The data copies' string values were checked by json_string_hits above.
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
        f"as {len(specs)} datasets. Each has a Croissant 1.1 metadata file with "
        "Responsible-AI fields under `croissant/` (all of them in `croissant.zip`); the data "
        "files sit at the same relative paths as in the code repository.",
        "",
        f"- Code: {opts.code_url}",
        f"- Licence: {license_id} (the code repository's licence).",
        "- Creator: "
        + ("Anonymous" if opts.anonymous else f"{opts.creator_name} ({opts.creator_url})"),
        f"- Published: {opts.date_published}; release version {opts.dataset_version}.",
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
            "In these copies of the JSON data files, every string value of the following "
            "kinds is replaced by REDACTED: code-host, data-host and archive URLs, archive "
            "DOIs, e-mail-like strings, git commit and object ids, sha256 fingerprints of "
            "source files, branch names and interpreter paths. Numbers, the structure and the "
            "layout are the originals'; the sha256 values above are those of the files as "
            "released here.",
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
    ap.add_argument(
        "--date-published",
        required=True,
        help="YYYY-MM-DD: the date the release is published on its host",
    )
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
        "--dataset-version",
        default=DEFAULT_DATASET_VERSION,
        help="MAJOR.MINOR.PATCH of this data release (default: %(default)s)",
    )
    ap.add_argument(
        "--allow-in-repo", action="store_true", help="permit --out inside the repository"
    )
    a = ap.parse_args(argv)
    if not a.base_url.endswith("/"):
        ap.error("--base-url must end with '/'")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.date_published):
        ap.error("--date-published must be YYYY-MM-DD")
    if not re.fullmatch(r"\d+\.\d+\.\d+", a.dataset_version):
        ap.error("--dataset-version must be MAJOR.MINOR.PATCH")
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
        dataset_version=a.dataset_version,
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
