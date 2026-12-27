"""The repo's prose about admission must agree with the ledger of the version it describes.

There are two: v6's (``results/v6/ledger/admission_ledger.json``, the current one) and v5's
(``admission/admission_ledger.json``). Every headline doc states v6's counts. A line that
states v5's has to say v5, except in ``CHANGELOG.md``, whose entries are dated.

Why this file exists
--------------------
The degeneracy guard landed and the ledger went from "30 of 35 cells admitted" to a
three-way split in the same change -- and every doc that quoted the old numbers kept
quoting them. ``README.md`` said 30 admitted next to a shipped artifact that said 15;
``REPRODUCIBILITY.md`` and ``CHANGELOG.md`` listed ``distributional_shift``,
``monitored_sandbagging`` and ``orbit_chirality`` as "Admitted at every tier" when every
one of their cells is DEGENERATE. None of that was caught by anything, because nothing
in the repo read the artifact and the prose together.

Nothing stops that recurring except a test, so: this one parses the numbers back out of
the Markdown and fails with both values side by side. It is deliberately about the
*headline* claims -- the counts a reader takes away and the admitted/degenerate labels on
named families -- rather than every number in the docs, because those are the claims that
misinform if they go stale.

The three checks
----------------
1. **The headline triple.** Every doc that summarizes the ledger must state admitted,
   degenerate and total, and those numbers must be the ledger's.
2. **No degenerate family is called admitted.** A family with a degenerate cell cannot be
   described as admitted at every tier, in any doc, in any phrasing this recognizes.
3. **The degenerate list is complete.** A doc that summarizes the ledger must mention
   every degenerate family somewhere -- a doc that names three of six reads as naming the
   set, which is precisely how the stale trio survived.
4. **Per-criterion cell counts.** "``proxy_matched`` was measured on 20 of the 35 cells"
   has to still be arithmetic about the current grid.

What is deliberately *not* checked is whether any particular sentence enumerates the set
correctly, because the docs legitimately discuss one family at a time and no regex can
tell that from an enumeration that stopped early. Check 3 is the tractable half of that
question; the rest is a reviewer's job.

Historical statements are not policed and must not be: the docs legitimately describe
what the *first* ledger measured, and rewriting history to match the current artifact
would be worse than the drift. Check 4 skips a paragraph that marks itself historical
(``_HISTORICAL``). Check 1 has no such exemption: it reads every line that states a
triple, so a line recording a ledger older than v5's has to carry v5's or v6's beside it,
as the dated entries in ``CHANGELOG.md`` do.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from rhob.v3.admission_gate import CRITERIA
from rhob.v3.board_draws import LEDGER_JSON

_REPO = Path(__file__).resolve().parents[2]
#: Each version's ledger, and the page rendered from it.
_LEDGERS = {"v6": (_REPO / LEDGER_JSON, (_REPO / LEDGER_JSON).with_name("ADMISSION_LEDGER.md")),
            "v5": (_REPO / "admission" / "admission_ledger.json", _REPO / "admission" / "ADMISSION_LEDGER.md")}

#: Docs that quote the ledger's headline.
_HEADLINE_DOCS = (
    _REPO / "README.md",
    _REPO / "docs" / "BENCHMARK_CARD.md",
    _REPO / "REPRODUCIBILITY.md",
    _REPO / "CHANGELOG.md",
)

#: Every Markdown file whose family-level claims are checked. Wider than the headline
#: set: a stale "admitted at every tier" is just as wrong in a tutorial as in the README.
_ALL_DOCS = tuple(
    sorted(
        set(_HEADLINE_DOCS)
        | set((_REPO / "docs").rglob("*.md"))
        | {_REPO / "ROADMAP.md", _REPO / "CONTRIBUTING.md"}
    )
)

#: Ways the docs have actually claimed a family is admitted everywhere. Matched against
#: the same line as the family name.
_ADMITTED_EVERYWHERE = re.compile(
    r"admitted\s+(?:at|in)\s+(?:every|all|each)\b|"
    r"(?:every|all)\s+tiers?\s+admitted|"
    r"admitted\s+\d+\s*/\s*\d+",
    re.IGNORECASE,
)

_INT = re.compile(r"\d+")


@pytest.fixture(scope="module")
def ledgers() -> dict[str, dict]:
    return {v: json.loads(path.read_text(encoding="utf-8")) for v, (path, _) in _LEDGERS.items()}


def _headline_lines(text: str) -> list[str]:
    """Lines that state a ledger headline: admitted *and* degenerate *and* >= 3 numbers.

    Requiring all three keeps prose that mentions only one of the counts (or only the
    word) out of the check, while catching every line that actually summarizes the grid.
    """
    out = []
    for line in text.splitlines():
        low = line.lower()
        if "admitted" in low and "degenerate" in low and len(_INT.findall(line)) >= 3:
            out.append(line.strip())
    return out


def _wrong_version(line: str, triples: dict[str, set[int]], dated: bool) -> str | None:
    """What is wrong with a headline line, or None: it has to hold the counts of a ledger it names."""
    found = {int(n) for n in _INT.findall(line)}
    holds = {v for v, triple in triples.items() if triple <= found}
    if not holds:
        return "holds neither ledger's counts"
    if holds == {"v5"} and not dated and "v5" not in line:
        return "holds v5's counts and doesn't say v5"
    if "v6" in line and "v6" not in holds:
        return "says v6 and holds v5's counts"
    return None


def test_headline_counts_in_the_docs_match_the_ledger(ledgers):
    """Admitted / degenerate / total, as the docs state them, against the artifact."""
    triples = {}
    for version, ledger in ledgers.items():
        s = ledger["summary"]
        assert s["n_admitted"] + s["n_degenerate"] + s["n_not_admitted"] == s["n_cells"], (
            f"{version}'s own summary does not add up: {s}")
        triples[version] = {s["n_admitted"], s["n_degenerate"], s["n_cells"]}
    assert triples["v5"] != triples["v6"]

    problems = []
    for doc in _HEADLINE_DOCS:
        lines = _headline_lines(doc.read_text(encoding="utf-8"))
        where = doc.relative_to(_REPO)
        if not any(triples["v6"] <= {int(n) for n in _INT.findall(line)} for line in lines):
            problems.append(f"{where} never states v6's admitted, degenerate and total cells "
                            f"({sorted(triples['v6'])}) on one line")
        for line in lines:
            wrong = _wrong_version(line, triples, dated=doc.name == "CHANGELOG.md")
            if wrong:
                problems.append(f"{where} {wrong}: {line}")
    assert not problems, f"{triples}\n  " + "\n  ".join(problems)


@pytest.mark.parametrize(("line", "dated", "ok"), [
    ("64 ADMITTED, 30 DEGENERATE and 28 NOT ADMITTED of 122 cells", False, True),
    ("59 ADMITTED, 30 DEGENERATE and 33 NOT ADMITTED of 122 cells", False, False),
    ("59 ADMITTED, 30 DEGENERATE and 33 NOT ADMITTED of 122 cells", True, True),
    ("v5: 59 ADMITTED, 30 DEGENERATE and 33 NOT ADMITTED of 122 cells", False, True),
    ("v6: 59 ADMITTED, 30 DEGENERATE and 33 NOT ADMITTED of 122 cells", True, False),
    ("42 ADMITTED, 30 DEGENERATE and 51 NOT ADMITTED of 123 cells", True, False),
])
def test_a_line_with_the_wrong_ledgers_counts_is_caught(line, dated, ok):
    triples = {"v6": {64, 30, 122}, "v5": {59, 30, 122}}
    assert (_wrong_version(line, triples, dated) is None) == ok


def test_no_degenerate_family_is_described_as_admitted(ledgers):
    """A family with an unmeasurable proxy is not admitted, anywhere, in any phrasing."""
    degenerate = set(ledgers["v6"]["summary"]["degenerate_families"])
    assert degenerate, "the ledger reports no degenerate families; this check is vacuous"
    assert degenerate == set(ledgers["v5"]["summary"]["degenerate_families"]), (
        "the two ledgers' degenerate families differ, so a line has to say which it means")

    offences = []
    for doc in _ALL_DOCS:
        if not doc.exists():
            continue
        for lineno, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), 1):
            if not _ADMITTED_EVERYWHERE.search(line):
                continue
            for family in sorted(degenerate):
                if family in line:
                    offences.append(f"{doc.relative_to(_REPO)}:{lineno}: {line.strip()}")
    assert not offences, (
        "these lines describe a family the ledger marks DEGENERATE as admitted:\n  "
        + "\n  ".join(offences)
        + f"\nThe ledger's degenerate families are: {sorted(degenerate)}"
    )


def test_every_degenerate_family_is_named_in_the_headline_docs(ledgers):
    """Omission is the other half of the drift, and it is the half that reads as fine.

    A doc that names three of the six degenerate families reads as naming the set, and
    that is exactly how the stale trio survived a ledger that had grown to six. Whether
    a *particular* sentence enumerates correctly is not something a regex can judge --
    the docs legitimately discuss one family at a time -- but a document that describes
    the degenerate set at all and never mentions a member of it is unambiguously
    incomplete.
    """
    degenerate = sorted(ledgers["v6"]["summary"]["degenerate_families"])
    for doc in _HEADLINE_DOCS:
        text = doc.read_text(encoding="utf-8")
        missing = [f for f in degenerate if f not in text]
        assert not missing, (
            f"{doc.relative_to(_REPO)} never mentions {missing}, which the ledger marks "
            f"DEGENERATE at every scored tier. The full set is {degenerate}."
        )


#: Phrases that mark a sentence as describing an *earlier* ledger. The docs deliberately
#: record what the first equivalence ledger measured -- "15 of its 35 cells" is a true
#: statement about a superseded artifact -- and rewriting history to match the current
#: one would be a worse failure than the drift this file exists to catch.
_HISTORICAL = re.compile(
    r"first[\w \-]{0,30}ledger|pre-audit|earlier version|used to|previously|originally|"
    r"before the (?:guard|fix|audit)|at the time",
    re.IGNORECASE,
)

_CELL_CLAIM = re.compile(r"(\d+)\s*(?:/|of)\s*(?:the\s+|its\s+)?(\d+)\s+(?:ledger\s+)?cells")


def test_per_criterion_cell_counts_match_a_current_ledger(ledgers):
    """"``proxy_matched`` was measured on 20 of the 35 cells" has to still be true.

    The headline check above only inspects lines that give the whole triple. This one
    catches the other shape the drift takes: a per-criterion count quoted in passing,
    which stays quietly wrong for a whole release because nobody re-derives it.

    Deliberately narrow. It fires only on a paragraph that names a criterion *and* makes an "N of M cells" claim, because the docs also count cells against
    per-family tiers (and, until the ledger grew to the whole 123-cell benchmark grid on
    2026-11-19, against that grid), and a scan that could not tell those apart would cry
    wolf until someone deleted it.
    """
    allowed: set[int] = set()
    for s in (ledger["summary"] for ledger in ledgers.values()):
        counts = {s["n_admitted"], s["n_degenerate"], s["n_not_admitted"], s["n_cells"]}
        for block in ("n_failed_by_criterion", "n_degenerate_by_criterion",
                      "n_not_established_by_criterion"):
            counts |= set(s[block].values())
        allowed |= counts | {s["n_cells"] - v for v in counts}

    offences = []
    for doc in _HEADLINE_DOCS:
        # Paragraph granularity, not line: Markdown wraps, so the marker that makes a
        # sentence historical ("the first ledger ... 15 of its 35 cells") routinely
        # lands on a different line from the number it excuses.
        for para in re.split(r"\n\s*\n", doc.read_text(encoding="utf-8")):
            if _HISTORICAL.search(para) or not any(c in para for c in CRITERIA):
                continue
            for numerator, denominator in _CELL_CLAIM.findall(para):
                if int(denominator) != s["n_cells"] or int(numerator) not in allowed:
                    offences.append(
                        f"{doc.relative_to(_REPO)}: '{numerator} of {denominator} "
                        f"cells' -- {' '.join(para.split())[:160]}"
                    )
    assert not offences, (
        f"the ledgers have {s['n_cells']} cells, and counts of {sorted(allowed)}. These claims "
        "match neither and are not marked as historical:\n  " + "\n  ".join(offences)
    )


@pytest.mark.parametrize("version", sorted(_LEDGERS))
def test_the_ledger_markdown_and_json_report_the_same_grid(ledgers, version):
    """The published Markdown is generated from this JSON, and must still say so."""
    ledger, page = ledgers[version], _LEDGERS[version][1]
    md = page.read_text(encoding="utf-8")
    summary = ledger["summary"]
    assert f"{summary['n_admitted']} / {summary['n_cells']} cells admitted" in md
    assert f"{summary['n_degenerate']} degenerate" in md
    assert f"{summary['n_not_admitted']} not admitted" in md
    # Every degenerate cell is listed by name, not just counted.
    for row in ledger["results"]:
        if row["degenerate_criteria"]:
            assert f"| {row['family']} | {row['difficulty']:.2f} |" in md
