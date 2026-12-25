"""The blind check of the survey's 77 claims: the draw, the sheet and the arithmetic.

``scripts/survey_blind_check.py`` follows ``docs/SURVEY_AXIS_A_PREREG.md`` section 9.1. Every claim
here is made up, and no real one belongs in this repository until the outreach windows close.
"""

import csv
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "survey_blind_check.py"
spec = importlib.util.spec_from_file_location("survey_blind_check", SCRIPT)
bc = importlib.util.module_from_spec(spec)
sys.modules["survey_blind_check"] = bc
spec.loader.exec_module(bc)


def table(first=15, total=77):
    """``total`` made-up claims, the first ``first`` of them labelled DIFFERENCE_TEST."""
    return [
        {
            "claim_id": f"C{i:02d}",
            "benchmark": f"Bench{i % 4 if i < first else 4 + i % 11}",
            "support": "DIFFERENCE_TEST" if i < first else ("DESCRIPTIVE" if i % 3 else "NO_SUPPORT"),
            "passage": f"passage {i}",
            "where": f"p.{i}",
            "link": f"https://example.org/{i}",
        }
        for i in range(total)
    ]


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as h:
        w = csv.DictWriter(h, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def coded(rows, answer):
    """The drawn sheet filled in by ``answer(claim) -> (support, claims_same)``."""
    sheet, key = bc.draw(rows)
    by_id = {r["claim_id"]: r for r in rows}
    ids = {k["item"]: k["claim_id"] for k in key}
    for r in sheet:
        r["support"], r["claims_same"] = answer(by_id[ids[r["item"]]])
    return sheet, key


def agree(claim):
    return claim["support"], "yes" if claim["support"] == "DIFFERENCE_TEST" else "no"


def test_draw_takes_every_first_label_and_sixteen_others():
    rows = table()
    sheet, key = bc.draw(rows)
    first = {r["claim_id"] for r in rows if r["support"] == "DIFFERENCE_TEST"}
    drawn = {k["claim_id"] for k in key}
    assert len(sheet) == len(key) == len(drawn) == 31
    assert first <= drawn and len(drawn - first) == 16


def test_draw_does_not_depend_on_the_order_of_the_table():
    rows = table()
    assert bc.draw(rows) == bc.draw(rows[::-1])


def test_sheet_carries_no_label_no_claim_id_and_no_grouping():
    rows = table()
    sheet, key = bc.draw(rows)
    assert set(sheet[0]) == set(bc.SHEET_COLUMNS)
    assert all(r["support"] == r["claims_same"] == r["notes"] == "" for r in sheet)
    assert not any(k["claim_id"] in " ".join(r.values()) for k in key for r in sheet)
    first = {r["claim_id"] for r in rows if r["support"] == "DIFFERENCE_TEST"}
    flags = [k["claim_id"] in first for k in key]
    assert flags != sorted(flags) and flags != sorted(flags, reverse=True)


@pytest.mark.parametrize("bad", [table(total=76), table(first=14)])
def test_draw_refuses_a_table_that_is_not_the_survey(bad):
    with pytest.raises(bc.Refused):
        bc.draw(bad)


def test_full_agreement_gives_back_the_published_count():
    rows = table()
    s = bc.score(rows, *coded(rows, agree))
    assert (s["confirmed"], s["missed"]) == (15, 0)
    assert s["rate"] == pytest.approx(15 / 77)
    assert s["disagreement"] == 0
    assert s["kappa"] == pytest.approx(1)
    assert s["reading"] == "stands"
    assert not s["code_all"]


def test_a_difference_test_that_claims_no_sameness_is_not_class_a():
    rows = table()
    s = bc.score(rows, *coded(rows, lambda c: (c["support"], "no")))
    assert (s["confirmed"], s["support_only"]) == (0, 15)
    assert s["reading"] == "withdrawn"


@pytest.mark.parametrize(
    "keep, reading", [(3, "withdrawn"), (4, "weakened"), (7, "weakened"), (8, "stands")]
)
def test_the_cut_offs_are_five_and_ten_per_cent(keep, reading):
    rows = table()
    kept = {f"C{i:02d}" for i in range(keep)}

    def answer(c):
        return ("DIFFERENCE_TEST", "yes") if c["claim_id"] in kept else ("DESCRIPTIVE", "no")

    assert bc.score(rows, *coded(rows, answer))["reading"] == reading


def test_one_benchmark_left_weakens_the_claim_however_many_rows_it_has():
    rows = table()
    for r in rows[:15]:
        r["benchmark"] = "Bench0"
    s = bc.score(rows, *coded(rows, agree))
    assert (s["confirmed"], s["benchmarks"], s["reading"]) == (15, 1, "weakened")


def test_a_miss_is_scaled_up_to_the_62_and_never_raises_the_paper_figure():
    rows = table()
    _, key = bc.draw(rows)
    first = {r["claim_id"] for r in rows[:15]}
    miss = next(k["claim_id"] for k in key if k["claim_id"] not in first)

    def answer(c):
        return ("DIFFERENCE_TEST", "yes") if c["claim_id"] == miss else agree(c)

    s = bc.score(rows, *coded(rows, answer))
    assert s["missed"] == 1
    assert s["rate"] == pytest.approx(15 / 77)
    assert s["estimate"] == pytest.approx((15 + 62 / 16) / 77)
    assert s["disagreement"] == pytest.approx((62 / 16) / 77)


def test_disagreement_over_a_fifth_asks_for_all_77():
    rows = table()
    s = bc.score(rows, *coded(rows, lambda c: ("NO_SUPPORT", "no")))
    assert s["disagreement"] > 0.20 and s["code_all"]


def test_interval_is_the_exact_one_for_a_draw_without_replacement():
    lo, hi = bc.missed_interval(0)
    assert lo == 0
    # hi is the largest number of misses among 62 that still gives a clean 16 with chance over 2.5%
    from math import comb

    assert comb(62 - hi, 16) / comb(62, 16) > 0.025 >= comb(62 - hi - 1, 16) / comb(62, 16)
    assert bc.missed_interval(16) == (62 - hi, 62)


def test_adjudication_may_only_touch_disagreements():
    rows = table()
    sheet, key = coded(rows, agree)
    changed = [dict(r) for r in sheet]
    changed[0]["support"] = "EQUIVALENCE_TEST"
    with pytest.raises(bc.Refused):
        bc.check_adjudicated(rows, sheet, key, changed)
    bc.check_adjudicated(rows, sheet, key, [dict(r) for r in sheet])


@pytest.mark.parametrize("field, value", [("support", "MAYBE"), ("claims_same", ""), ("passage", "x")])
def test_check_names_the_line_and_never_prints_the_row(field, value):
    rows = table()
    blank, _ = bc.draw(rows)
    sheet, _ = coded(rows, agree)
    sheet[4][field] = value
    problems = bc.problems(blank, sheet)
    assert len(problems) == 1 and "item 5" in problems[0] and "passage" not in problems[0].split(":")[1]


def test_a_spreadsheet_may_restyle_quotes_and_spaces():
    rows = table()
    rows[0]["passage"] = "the two are \u201cthe same\u201d \u2014 roughly"
    blank, _ = bc.draw(rows)
    sheet, _ = coded(rows, agree)
    for r in sheet:
        r["passage"] = r["passage"].replace("\u201c", '"').replace("\u201d", '"').replace("\u2014", "?")
    assert bc.problems(blank, sheet) == []


def test_digest_is_the_plan_formula(tmp_path):
    import hashlib

    record = tmp_path / "sealed.txt"
    record.write_text(f"axis-A sealed record\nsalt: {'ab' * 32}\n", encoding="utf-8")
    data = tmp_path / "file.csv"
    data.write_bytes(b"a,b\r\n1,2\r\n")
    r = run("digest", data, "--sealed-record", record)
    assert r.stdout.strip() == hashlib.sha256(b"ab" * 32 + b"\n" + data.read_bytes()).hexdigest()


def run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8"
    )


def test_command_line_from_draw_to_score(tmp_path):
    rows = table()
    src = write(tmp_path / "table.csv", rows)
    out = tmp_path / "kit"
    first = run("draw", src, out)
    assert first.returncode == 0, first.stderr
    assert "passage" not in first.stdout
    assert run("draw", src, out).returncode == 1  # never overwrites a drawn sheet
    sheet, _ = coded(rows, agree)
    filled = write(tmp_path / "filled.csv", sheet)
    done = run("check", out / "blind_sheet.csv", filled)
    assert done.returncode == 0 and "valid" in done.stdout
    scored = run("score", src, out / "blind_key.csv", filled)
    assert scored.returncode == 0, scored.stderr
    assert "15 of 15" in scored.stdout and "Bench" not in scored.stdout


def test_real_rows_are_refused_inside_the_checkout(tmp_path):
    inside = REPO / "docs" / "SURVEY_PROTOCOL.md"
    r = run("draw", inside, tmp_path / "kit")
    assert r.returncode == 1 and "outside the repository" in r.stderr
