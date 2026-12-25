"""Blind check of the survey's coding (docs/SURVEY_AXIS_A_PREREG.md, section 9.1).

An AI agent labelled the survey's 77 claims and the author checked the labels with the labels in
view. This draws a sheet for a person who hasn't seen them, and scores what they send back.

    python scripts/survey_blind_check.py draw TABLE.csv KIT_DIR
    python scripts/survey_blind_check.py check KIT_DIR/blind_sheet.csv RETURNED.csv
    python scripts/survey_blind_check.py score TABLE.csv KIT_DIR/blind_key.csv RETURNED.csv \
        [--adjudicated FINAL.csv]
    python scripts/survey_blind_check.py digest FILE --sealed-record audit/private/axis_a_sealed.txt

The claims stay private until every outreach window has closed (section 10), so this refuses files
inside the checkout except under audit/private/, and prints counts, never a row.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from math import comb
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CLASS_A = "DIFFERENCE_TEST"
SUPPORT = ("EQUIVALENCE_TEST", CLASS_A, "DESCRIPTIVE", "NO_SUPPORT")
N_ALL, N_FIRST, N_DRAWN = 77, 15, 16
N_REST = N_ALL - N_FIRST
N_BENCHMARKS = 15  # audited for this axis, the paper's by-benchmark denominator
WITHDRAW, WEAKEN = 0.05, 0.10  # the survey's own cut-offs
RECODE_ALL = 0.20  # the survey's own limit on coder disagreement
DRAW, ORDER = "axis_a.blind_check.draw", "axis_a.blind_check.order"
TABLE_COLUMNS = ("claim_id", "benchmark", "support", "passage", "where", "link")
SHOWN = ("benchmark", "passage", "where", "link")
SHEET_COLUMNS = ("item", *SHOWN, "support", "claims_same", "notes")


class Refused(ValueError):
    """An input this script won't use. The message never quotes a row."""


def _rank(purpose: str, claim_id: str) -> str:
    return hashlib.sha256(f"{purpose}:{claim_id}".encode()).hexdigest()


def _survey(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    if len(rows) != N_ALL or len({r["claim_id"] for r in rows}) != N_ALL:
        raise Refused(f"the table needs {N_ALL} claims with different ids")
    if any(r["support"] not in SUPPORT for r in rows):
        raise Refused(f"every first label must be one of {', '.join(SUPPORT)}")
    first = [r for r in rows if r["support"] == CLASS_A]
    if len(first) != N_FIRST:
        raise Refused(f"the table needs {N_FIRST} claims first labelled {CLASS_A}")
    return first, [r for r in rows if r["support"] != CLASS_A]


def draw(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """The blank sheet and its private key: all 15, plus 16 of the other 62, shuffled."""
    first, rest = _survey(rows)
    picked = first + sorted(rest, key=lambda r: _rank(DRAW, r["claim_id"]))[:N_DRAWN]
    picked.sort(key=lambda r: _rank(ORDER, r["claim_id"]))
    sheet, key = [], []
    for n, r in enumerate(picked, 1):
        sheet.append({c: "" for c in SHEET_COLUMNS} | {"item": str(n)} | {c: r[c] for c in SHOWN})
        key.append({"item": str(n), "claim_id": r["claim_id"]})
    return sheet, key


def _letters(text: str) -> str:
    """What a spreadsheet can't disturb: it may restyle quotes, dashes and spaces on saving."""
    return "".join(c for c in text if c.isascii() and c.isalnum())


def problems(blank: list[dict], sheet: list[dict]) -> list[str]:
    if [r["item"] for r in sheet] != [r["item"] for r in blank]:
        return ["the items are not the ones sent, in the order sent"]
    found = []
    for sent, r in zip(blank, sheet):
        if any(_letters(r[c]) != _letters(sent[c]) for c in SHOWN):
            found.append(f"item {r['item']}: one of the given columns was changed")
        if r["support"] not in SUPPORT:
            found.append(f"item {r['item']}: support must be one of {', '.join(SUPPORT)}")
        if r["claims_same"] not in ("yes", "no"):
            found.append(f"item {r['item']}: claims_same must be yes or no")
    return found


def missed_interval(found: int, tail: float = 0.025) -> tuple[int, int]:
    """Exact 95% interval for how many of the 62 are class A, given ``found`` in the 16 drawn."""

    def chance(m: int, counts) -> float:
        return sum(comb(m, k) * comb(N_REST - m, N_DRAWN - k) for k in counts) / comb(N_REST, N_DRAWN)

    fits = [
        m
        for m in range(N_REST + 1)
        if chance(m, range(found + 1)) > tail and chance(m, range(found, N_DRAWN + 1)) > tail
    ]
    return fits[0], fits[-1]


def _joined(rows: list[dict], sheet: list[dict], key: list[dict]) -> list[tuple[dict, dict]]:
    by_id, ids = {r["claim_id"]: r for r in rows}, {k["item"]: k["claim_id"] for k in key}
    if {k["claim_id"] for k in draw(rows)[1]} != set(ids.values()) or set(ids) != {
        r["item"] for r in sheet
    }:
        raise Refused("the key, the sheet and the table do not belong together")
    return [(by_id[ids[r["item"]]], r) for r in sheet]


def _class_a(r: dict) -> bool:
    return r["support"] == CLASS_A and r["claims_same"] == "yes"


def score(rows: list[dict], sheet: list[dict], key: list[dict]) -> dict:
    pairs = _joined(rows, sheet, key)
    first = [(f, b) for f, b in pairs if f["support"] == CLASS_A]
    rest = [(f, b) for f, b in pairs if f["support"] != CLASS_A]
    scale = N_REST / N_DRAWN
    kept = [f for f, b in first if _class_a(b)]
    missed = sum(_class_a(b) for _, b in rest)
    benchmarks = len({f["benchmark"] for f in kept})

    def differ(group) -> int:
        return sum(f["support"] != b["support"] for f, b in group)

    # Kappa on difference test or not, each drawn claim standing for the 62/16 it was drawn from.
    both = sum(b["support"] == CLASS_A for _, b in first) / N_ALL
    blind = both + scale * sum(b["support"] == CLASS_A for _, b in rest) / N_ALL
    was = N_FIRST / N_ALL
    agreed = both + (1 - was - (blind - both))
    chance = was * blind + (1 - was) * (1 - blind)
    rate, by_benchmark = len(kept) / N_ALL, benchmarks / N_BENCHMARKS
    disagreement = (differ(first) + scale * differ(rest)) / N_ALL
    low = min(rate, by_benchmark)
    return {
        "confirmed": len(kept),
        "support_only": sum(b["support"] == CLASS_A for _, b in first),
        "missed": missed,
        "benchmarks": benchmarks,
        "rate": rate,
        "by_benchmark": by_benchmark,
        "estimate": (len(kept) + scale * missed) / N_ALL,
        "differ_first": differ(first),
        "differ_rest": differ(rest),
        "disagreement": disagreement,
        "kappa": (agreed - chance) / (1 - chance),
        "code_all": disagreement > RECODE_ALL,
        "reading": "withdrawn" if low < WITHDRAW else "weakened" if low < WEAKEN else "stands",
    }


def check_adjudicated(rows, sheet, key, final) -> None:
    """An adjudicated sheet may change a row only where the two readings differ."""
    if found := problems(sheet, final):
        raise Refused("; ".join(found))
    for (f, blind), after in zip(_joined(rows, sheet, key), final):
        same = f["support"] == blind["support"] and (f["support"] != CLASS_A or _class_a(blind))
        if same and any(after[c] != blind[c] for c in ("support", "claims_same")):
            raise Refused(f"item {after['item']}: changed, but the two readings agreed on it")


def report(s: dict, title: str) -> str:
    lo, hi = missed_interval(s["missed"])
    return "\n".join(
        [
            title,
            f"  class A confirmed: {s['confirmed']} of {N_FIRST}, in {s['benchmarks']} benchmark(s)",
            f"    difference test, whatever it is said to show: {s['support_only']} of {N_FIRST}",
            f"  class A found in the random {N_DRAWN} of the other {N_REST}: {s['missed']}"
            f" (95% interval for all {N_REST}: {lo} to {hi})",
            f"  rate for the paper: {s['confirmed']}/{N_ALL} = {s['rate']:.1%} by claim, "
            f"{s['benchmarks']}/{N_BENCHMARKS} = {s['by_benchmark']:.1%} by benchmark",
            f"  estimate with misses scaled up: {s['estimate']:.1%} (never replaces the rate above)",
            f"  support label differs: {s['differ_first']} of {N_FIRST} and {s['differ_rest']} of "
            f"{N_DRAWN}, weighted {s['disagreement']:.1%}; kappa {s['kappa']:.2f}",
            f"  over the {RECODE_ALL:.0%} limit, so all {N_ALL} get a second coding: "
            f"{'yes' if s['code_all'] else 'no'}",
            f"  the class-A generalization: {s['reading']}",
        ]
    )


def _path(text: str) -> Path:
    p = Path(text).resolve()
    if p.is_relative_to(REPO) and not p.is_relative_to(REPO / "audit" / "private"):
        raise Refused("keep the claims outside the repository, or under audit/private/")
    return p


def read(text: str, columns: tuple[str, ...]) -> list[dict]:
    with open(_path(text), newline="", encoding="utf-8-sig") as h:
        reader = csv.DictReader(h)
        rows = list(reader)
    if not set(columns) <= set(reader.fieldnames or ()):
        raise Refused(f"the file needs the columns {', '.join(columns)}")
    return [{c: (r[c] or "").strip() for c in columns} for r in rows]


def _write(path: Path, rows: list[dict]) -> None:
    with open(path, "x", newline="", encoding="utf-8-sig") as h:  # the mark tells Excel it's UTF-8
        w = csv.DictWriter(h, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def salted(path: Path, record: Path) -> str:
    lines = record.read_text(encoding="utf-8").splitlines()
    salt = next((x.removeprefix("salt: ") for x in lines if x.startswith("salt: ")), None)
    if not salt:
        raise Refused("the sealed record has no salt line")
    return hashlib.sha256(salt.encode() + b"\n" + path.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="do", required=True)
    for name, args in {
        "draw": ("table", "kit"),
        "check": ("blank", "returned"),
        "score": ("table", "key", "returned"),
        "digest": ("file",),
    }.items():
        p = sub.add_parser(name)
        for a in args:
            p.add_argument(a)
        if name == "score":
            p.add_argument("--adjudicated")
        if name == "digest":
            p.add_argument("--sealed-record", required=True)
    a = parser.parse_args(argv)
    try:
        if a.do == "draw":
            sheet, key = draw(read(a.table, TABLE_COLUMNS))
            kit = _path(a.kit)
            kit.mkdir(parents=True, exist_ok=True)
            if any((kit / n).exists() for n in ("blind_sheet.csv", "blind_key.csv")):
                raise Refused("a sheet has already been drawn there, and it is drawn once")
            _write(kit / "blind_sheet.csv", sheet)
            _write(kit / "blind_key.csv", key)
            print(f"drew {len(sheet)} claims. Send blind_sheet.csv, never blind_key.csv")
        elif a.do == "check":
            found = problems(read(a.blank, SHEET_COLUMNS), read(a.returned, SHEET_COLUMNS))
            print("\n".join(found) or "valid")
            return int(bool(found))
        elif a.do == "score":
            rows, key = read(a.table, TABLE_COLUMNS), read(a.key, ("item", "claim_id"))
            sheet = read(a.returned, SHEET_COLUMNS)
            if found := problems(draw(rows)[0], sheet):
                raise Refused("; ".join(found))
            print(report(score(rows, sheet, key), "As the blind coder left it"))
            if a.adjudicated:
                final = read(a.adjudicated, SHEET_COLUMNS)
                check_adjudicated(rows, sheet, key, final)
                print(report(score(rows, final, key), "After adjudication"))
        else:
            print(salted(_path(a.file), _path(a.sealed_record)))
    except (Refused, OSError, UnicodeError, csv.Error) as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
