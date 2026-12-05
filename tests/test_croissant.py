"""Tests for ``scripts/make_croissant.py``, the Croissant 1.1 metadata of RHOB's data.

What is held here:

* regenerating the bundle is byte-identical, in both modes;
* every FileObject's sha256, size and URL match the file the bundle carries, and in
  camera-ready mode that file is the repository's own, byte for byte;
* the anonymous bundle contains no identifying text: generic checks always (code-host,
  data-host and archive URLs other than the cited third-party source and the declared
  release URLs, archive DOIs, e-mail-like strings, commit-like hex strings, any mention of
  a review status), plus the terms in an untracked patterns file named by the environment
  variable ``RHOB_IDENTIFYING_PATTERNS`` (that test is skipped when it is unset);
* the fields the Croissant 1.1 core and the minimal Responsible-AI set require are present
  and are not placeholders;
* every RecordSet's JSONPaths yield aligned columns, checked by a small evaluator here so
  that it runs without mlcroissant;
* with mlcroissant importable (it is not in the CI lock and must not be added to it), every
  file validates and every RecordSet yields records, which also re-checks each sha256.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "make_croissant.py"

ANON_ARGS = [
    "--anonymous",
    "--base-url",
    "https://anonymous.example/r/data/",
    "--landing-url",
    "https://anonymous.example/r/data",
    "--code-url",
    "https://anonymous.example/r/code",
]
CAMERA_ARGS = [
    "--base-url",
    "https://example.org/rhob/data/",
    "--landing-url",
    "https://example.org/rhob",
    "--code-url",
    "https://example.org/rhob/code",
    "--creator-name",
    "Example Creator",
    "--creator-url",
    "https://example.org/creator",
]
PATTERNS_ENV = "RHOB_IDENTIFYING_PATTERNS"


def _load_module():
    spec = importlib.util.spec_from_file_location("_make_croissant", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses resolve annotations through sys.modules
    spec.loader.exec_module(module)
    return module


mc = _load_module()


def _patterns_path() -> Path | None:
    value = os.environ.get(PATTERNS_ENV)
    return Path(value) if value else None


def _anon_args() -> list[str]:
    p = _patterns_path()
    return ANON_ARGS + (["--redact-patterns", str(p)] if p else [])


def _run(out: Path, args: list[str]) -> Path:
    assert mc.main(["--out", str(out), *args]) == 0
    return out


@pytest.fixture(scope="module")
def anon_bundle(tmp_path_factory) -> Path:
    return _run(tmp_path_factory.mktemp("anon"), _anon_args())


@pytest.fixture(scope="module")
def camera_bundle(tmp_path_factory) -> Path:
    return _run(tmp_path_factory.mktemp("camera"), CAMERA_ARGS)


def _files(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def _croissants(bundle: Path) -> dict[str, dict]:
    return {
        p.name: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((bundle / "croissant").glob("*.json"))
    }


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------------ determinism


@pytest.mark.parametrize("mode", ["anonymous", "camera-ready"])
def test_regeneration_is_byte_identical(mode, tmp_path, anon_bundle, camera_bundle):
    first = anon_bundle if mode == "anonymous" else camera_bundle
    args = _anon_args() if mode == "anonymous" else CAMERA_ARGS
    second = _run(tmp_path / "again", args)
    a, b = _files(first), _files(second)
    assert sorted(a) == sorted(b)
    differing = [rel for rel in a if a[rel] != b[rel]]
    assert differing == []


def test_bundle_layout(anon_bundle):
    names = sorted(_croissants(anon_bundle))
    assert names == [
        "rhob-admission-ledger.json",
        "rhob-detector-scores.json",
        "rhob-hvta-scores.json",
    ]
    import zipfile

    with zipfile.ZipFile(anon_bundle / "croissant.zip") as zf:
        assert sorted(zf.namelist()) == names
        for n in names:
            assert zf.read(n) == (anon_bundle / "croissant" / n).read_bytes()
    assert (anon_bundle / "README.md").is_file()


# --------------------------------------------------------------------------- checksums


@pytest.mark.parametrize("mode", ["anonymous", "camera-ready"])
def test_every_file_object_matches_its_file(mode, anon_bundle, camera_bundle):
    bundle = anon_bundle if mode == "anonymous" else camera_bundle
    base = ANON_ARGS[2] if mode == "anonymous" else CAMERA_ARGS[1]
    seen = 0
    for meta in _croissants(bundle).values():
        for fo in meta["distribution"]:
            assert fo["@type"] == "cr:FileObject"
            data = (bundle / fo["@id"]).read_bytes()
            assert fo["sha256"] == _sha(data), fo["@id"]
            assert fo["contentSize"] == f"{len(data)} B"
            assert fo["contentUrl"] == base + fo["@id"]
            repo_bytes = (REPO_ROOT / fo["@id"]).read_bytes()
            if mode == "camera-ready" or fo["@id"].endswith(".npz"):
                assert data == repo_bytes, f"{fo['@id']} differs from the repository's file"
            else:
                assert json.loads(data) is not None  # a redacted copy is still JSON
            seen += 1
    assert seen == 35


def test_anonymous_redaction_changes_only_what_it_must(anon_bundle):
    """A redacted copy differs from the repository's file only where a string was replaced."""
    for meta in _croissants(anon_bundle).values():
        for fo in meta["distribution"]:
            if fo["@id"].endswith(".npz"):
                continue
            mine = (anon_bundle / fo["@id"]).read_text(encoding="utf-8")
            theirs = (REPO_ROOT / fo["@id"]).read_text(encoding="utf-8")
            if mine == theirs:
                assert "REDACTED" not in fo["description"]
                continue
            chunks = mine.split("REDACTED")
            assert len(chunks) > 1, fo["@id"]
            # Every unredacted stretch of the copy appears in the original, in order, with
            # only the replaced strings between them.
            assert theirs.startswith(chunks[0]) and theirs.endswith(chunks[-1]), fo["@id"]
            pos = len(chunks[0])
            for chunk in chunks[1:-1]:
                found = theirs.find(chunk, pos + 1)
                assert found > pos, fo["@id"]
                pos = found + len(chunk)
            assert len(theirs) - len(chunks[-1]) > pos, fo["@id"]


# ------------------------------------------------------------------------- anonymity

_GENERIC_ID = [
    ("code-host account", re.compile(r"git" + r"hub\.com/[A-Za-z0-9_.-]+", re.I)),
    ("code-host pages", re.compile(r"[A-Za-z0-9-]+\.git" + r"hub\.io", re.I)),
    (
        "data-host account",
        re.compile(r"huggingface\.co/(?:spaces/|datasets/)?[A-Za-z0-9_.-]+", re.I),
    ),
    ("archive record", re.compile(r"zenodo|10\.5281/", re.I)),
    (
        "e-mail-like string",
        re.compile(
            r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
            r"\.[A-Za-z]{2,}"
        ),
    ),
]
_ALLOWED = (mc.HVTA_UPSTREAM.split("//", 1)[1],)


def _generic_hits(text: str) -> list[str]:
    hits = []
    for label, rx in _GENERIC_ID:
        for m in rx.finditer(text):
            context = text[max(0, m.start() - 8) : m.end() + 40]
            if any(a in context for a in _ALLOWED):
                continue
            hits.append(label)
            break
    return hits


def test_anonymous_bundle_has_no_generic_identifiers(anon_bundle):
    for rel, data in _files(anon_bundle).items():
        if rel.endswith((".npz", ".zip")):
            continue
        text = data.decode("utf-8")
        assert _generic_hits(text) == [], rel
        if rel.startswith("croissant/") or rel == "README.md":
            assert not mc.COMMIT_LIKE_RE.search(text), f"{rel}: commit-like string"
            assert not mc.REVIEW_STATUS_RE.search(text), rel
    for meta in _croissants(anon_bundle).values():
        assert meta["creator"] == {"@type": "sc:Person", "name": "Anonymous"}


def test_anonymous_bundle_has_none_of_the_untracked_patterns(anon_bundle):
    path = _patterns_path()
    if path is None:
        pytest.skip(f"{PATTERNS_ENV} is not set")
    resolved = path.resolve()
    assert REPO_ROOT not in resolved.parents, (
        f"{PATTERNS_ENV} must name a file outside the repository: a list of identifying "
        "terms inside it would itself identify the author"
    )
    patterns = mc.load_patterns(resolved)
    assert patterns, "the patterns file lists no pattern"
    for rel, data in _files(anon_bundle).items():
        if rel.endswith(".zip"):
            continue
        if rel.endswith(".npz"):
            text = "\n".join(f"{n} {d} {s}" for n, d, s in mc.npz_members(data))
        else:
            text = data.decode("utf-8")
        found = [label for label, rx in patterns if rx.search(text)]
        assert found == [], f"{rel}: {found}"  # labels name line numbers, never the term


def test_no_output_states_a_review_status(camera_bundle):
    for rel, data in _files(camera_bundle).items():
        if rel.startswith("croissant/") or rel == "README.md":
            assert not mc.REVIEW_STATUS_RE.search(data.decode("utf-8")), rel


def test_anonymous_mode_refuses_identifying_release_urls(tmp_path):
    host = "https://git" + "hub.com/someone/rhob"
    with pytest.raises(SystemExit):
        mc.main(
            [
                "--out",
                str(tmp_path / "x"),
                "--anonymous",
                "--base-url",
                host + "/",
                "--landing-url",
                host,
                "--code-url",
                host,
            ]
        )
    with pytest.raises(SystemExit):
        mc.main(
            [
                "--out",
                str(tmp_path / "y"),
                *ANON_ARGS,
                "--creator-name",
                "Someone",
                "--creator-url",
                "https://example.org",
            ]
        )


def test_a_pattern_in_a_release_url_is_refused(tmp_path):
    patterns = tmp_path / "patterns.txt"
    patterns.write_text("distinctive-handle\n", encoding="utf-8")
    opts = mc.Options(
        anonymous=True,
        base_url="https://anonymous.example/distinctive-handle/",
        landing_url="https://anonymous.example/r/data",
        code_url="https://anonymous.example/r/code",
        creator_name=None,
        creator_url=None,
        cite_as="@misc{x}",
        same_as=(),
        date_published=None,
        dataset_version="0.0.0",
        redact_patterns=mc.load_patterns(patterns),
    )
    with pytest.raises(mc.MakeCroissantError, match="pattern on line 1"):
        mc.build(REPO_ROOT, opts)


def test_out_inside_the_repository_is_refused():
    with pytest.raises(SystemExit):
        mc.main(["--out", str(REPO_ROOT / "croissant-out"), *ANON_ARGS])
    assert not (REPO_ROOT / "croissant-out").exists()


def test_camera_ready_carries_identity_and_provenance(camera_bundle, anon_bundle):
    readme_bib = mc.readme_citation(REPO_ROOT)
    for name, meta in _croissants(camera_bundle).items():
        assert meta["creator"]["name"] == "Example Creator"
        assert meta["citeAs"] == readme_bib
        used = [u["@id"] for a in meta["prov:wasGeneratedBy"] for u in a["prov:used"]]
        assert any(re.search(r"/tree/[0-9a-f]{40}$", u) for u in used), name
    for name, meta in _croissants(anon_bundle).items():
        used = [u["@id"] for a in meta["prov:wasGeneratedBy"] for u in a["prov:used"]]
        assert not any("/tree/" in u for u in used), name


# ------------------------------------------------------------- required fields and RAI

RAI_TEXT = (
    "rai:dataLimitations",
    "rai:dataBiases",
    "rai:personalSensitiveInformation",
    "rai:dataUseCases",
    "rai:dataSocialImpact",
    "rai:dataCollection",
    "rai:dataCollectionRawData",
    "rai:dataCollectionMissingData",
    "rai:dataPreprocessingProtocol",
    "rai:dataAnnotationProtocol",
    "rai:dataReleaseMaintenancePlan",
)
_PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|lorem|placeholder|fill (?:me|in)|N/?A)\b", re.I)


@pytest.mark.parametrize("mode", ["anonymous", "camera-ready"])
def test_core_and_rai_fields_are_present_and_substantive(mode, anon_bundle, camera_bundle):
    bundle = anon_bundle if mode == "anonymous" else camera_bundle
    for name, meta in _croissants(bundle).items():
        assert meta["@type"] == "sc:Dataset"
        assert mc.CROISSANT_1_1 in meta["conformsTo"] and mc.RAI_1_0 in meta["conformsTo"]
        for key in (
            "@context",
            "name",
            "url",
            "license",
            "description",
            "creator",
            "datePublished",
            "citeAs",
            "distribution",
            "recordSet",
        ):
            assert meta.get(key), f"{name}: {key}"
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", meta["datePublished"])
        assert meta["license"] == ["https://spdx.org/licenses/MIT.html"]
        for key in RAI_TEXT:
            text = meta[key]
            assert isinstance(text, str) and len(text) >= 150, f"{name}: {key}"
            assert not _PLACEHOLDER.search(text), f"{name}: {key}"
        assert meta["rai:hasSyntheticData"] is True
        assert all(
            re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) for d in meta["rai:dataCollectionTimeFrame"]
        )
        derived = meta["prov:wasDerivedFrom"]
        assert derived and all(d["@type"] == "prov:Entity" and d["@id"] for d in derived)
        acts = meta["prov:wasGeneratedBy"]
        assert acts
        for act in acts:
            assert act["@type"] == "prov:Activity"
            assert act["prov:wasAssociatedWith"]["@type"] == "prov:SoftwareAgent"
            assert act["prov:generated"]["@id"] in {fo["@id"] for fo in meta["distribution"]}
        generated = {a["prov:generated"]["@id"] for a in acts}
        assert generated == {fo["@id"] for fo in meta["distribution"]}, name
        for fo in meta["distribution"]:
            for key in ("@id", "contentUrl", "encodingFormat", "sha256"):
                assert fo.get(key), f"{name}: {fo.get('@id')}: {key}"
        ids = set()
        for rs in meta["recordSet"]:
            assert rs["@id"] and rs["field"], name
            for f in rs["field"]:
                assert f["@id"] and f["dataType"]
                assert ("source" in f) != ("value" in f)
                assert f["@id"] not in ids
                ids.add(f["@id"])


def test_hvta_dataset_cites_its_third_party_source(anon_bundle):
    meta = _croissants(anon_bundle)["rhob-hvta-scores.json"]
    assert mc.HVTA_UPSTREAM in [d["@id"] for d in meta["prov:wasDerivedFrom"]]


def test_ledger_counts_in_rai_text_match_the_ledger(anon_bundle):
    led = json.loads((REPO_ROOT / "admission/admission_ledger.json").read_text())
    s = led["summary"]
    text = _croissants(anon_bundle)["rhob-admission-ledger.json"]["rai:dataLimitations"]
    assert f"{s['n_admitted']} are ADMITTED, {s['n_degenerate']} DEGENERATE" in text
    assert f"{s['n_not_admitted']} NOT ADMITTED" in text


# ------------------------------------------------------------ JSONPath, without mlcroissant


def _eval_jsonpath(path: str, doc):
    """The subset the generator writes: $.a.'b c'.d, [*] on lists and .* on objects."""
    assert path.startswith("$.")
    tokens = re.findall(r"'[^']*'|\[\*\]|\*|[^.\[\]]+", path[2:])
    nodes = [doc]
    for tok in tokens:
        if tok == "[*]":
            nodes = [x for n in nodes for x in n]
        elif tok == "*":
            nodes = [x for n in nodes for x in n.values()]
        else:
            key = tok.strip("'")
            nodes = [n[key] for n in nodes if isinstance(n, dict) and key in n]
    return nodes


def test_every_record_set_has_aligned_columns(anon_bundle):
    n_sets = 0
    for meta in _croissants(anon_bundle).values():
        for rs in meta["recordSet"]:
            fids = {f["source"]["fileObject"]["@id"] for f in rs["field"]}
            assert len(fids) == 1, rs["@id"]
            doc = json.loads((anon_bundle / fids.pop()).read_text(encoding="utf-8"))
            lengths = {
                f["name"]: len(_eval_jsonpath(f["source"]["extract"]["jsonPath"], doc))
                for f in rs["field"]
            }
            assert len(set(lengths.values())) == 1, (rs["@id"], lengths)
            n_sets += 1
    assert n_sets == 30


def test_record_sets_sharing_a_file_share_a_row_count(anon_bundle):
    """mlcroissant parses a file once with the fields of every RecordSet that reads it."""
    for meta in _croissants(anon_bundle).values():
        per_file: dict[str, set[int]] = {}
        for rs in meta["recordSet"]:
            fid = rs["field"][0]["source"]["fileObject"]["@id"]
            doc = json.loads((anon_bundle / fid).read_text(encoding="utf-8"))
            n = len(_eval_jsonpath(rs["field"][0]["source"]["extract"]["jsonPath"], doc))
            per_file.setdefault(fid, set()).add(n)
        assert all(len(v) == 1 for v in per_file.values()), per_file


def test_keyed_record_sets_refuse_misaligned_names():
    spec = mc.RecordSpec("x", "d", ("results",), names_path=("names",), name_field="detector")
    doc = {"names": ["b", "a"], "results": {"a": {"v": 1}, "b": {"v": 2}}}
    with pytest.raises(mc.MakeCroissantError, match="would not align"):
        mc.build_record_set(spec, "f.json", doc)


def test_uniform_columns_keeps_only_scalars_present_in_every_row():
    rows = [
        {"a": 1, "b": "x", "c": {"d": 0.5, "e": [1]}, "f": None, "g": 1},
        {"a": 2, "b": None, "c": {"d": 1, "e": [2]}, "f": None},
    ]
    assert mc.uniform_columns(rows) == [
        (("a",), "sc:Integer"),
        (("b",), "sc:Text"),
        (("c", "d"), "sc:Float"),
    ]


def test_repository_license_refuses_a_nested_licence(tmp_path):
    (tmp_path / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "LICENSE-APACHE-2.0").write_text("Apache\n", encoding="utf-8")
    (tmp_path / "sub" / "data.json").write_text("{}", encoding="utf-8")
    assert mc.repository_license(tmp_path, ["data.json"]) == "MIT"
    with pytest.raises(mc.MakeCroissantError, match="own licence"):
        mc.repository_license(tmp_path, ["sub/data.json"])


# --------------------------------------------------------------------------- mlcroissant


@pytest.mark.parametrize("mode", ["anonymous", "camera-ready"])
def test_mlcroissant_validates_and_reads_every_record_set(mode, anon_bundle, camera_bundle):
    mlc = pytest.importorskip("mlcroissant")
    bundle = anon_bundle if mode == "anonymous" else camera_bundle
    for path in sorted((bundle / "croissant").glob("*.json")):
        meta = json.loads(path.read_text(encoding="utf-8"))
        # Placeholder URLs need not resolve: each FileObject is mapped to the bundle's copy,
        # whose sha256 mlcroissant checks when it reads it.
        mapping = {fo["@id"]: str(bundle / fo["@id"]) for fo in meta["distribution"]}
        ds = mlc.Dataset(jsonld=path, mapping=mapping)
        assert ds.metadata.ctx.issues.errors == set(), path.name
        for rs in meta["recordSet"]:
            first = next(iter(ds.records(rs["@id"])))
            assert set(first) == {f["@id"] for f in rs["field"]}, rs["@id"]
