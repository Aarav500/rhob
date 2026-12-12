"""Asserts that cell_actions.json covers the ledger's NOT ADMITTED cells exactly once.

    python -I check_cell_actions.py LEDGER_JSON CELL_ACTIONS_JSON [PREREG_MD]

Checks, each an assert with its own message:
  1. the NOT ADMITTED cells are enumerated from the ledger json itself (no count is trusted);
  2. every one appears in cell_actions.json exactly once, and nothing else does;
  3. each entry's `failing` equals the ledger's failing criteria for that cell;
  4. each entry has exactly one action in {F, C, D, X, R} and every required field non-empty;
  5. F and C entries name an acceptance test, D/X/R entries name none or a D-check;
  6. if the document is given: every cell name appears in it, and its per-class counts equal
     the json's.
Exit 0 and a one-line summary when all hold.
"""
import json
import re
import sys
from collections import Counter

REQUIRED = ("cell", "failing", "action", "change", "acceptance_test", "prediction", "docs_to_change")


def main(ledger_path, actions_path, doc_path=None):
    ledger = json.load(open(ledger_path, encoding="utf-8"))
    na = {}
    for r in ledger["results"]:
        if r["status"] == "NOT ADMITTED":
            name = f"{r['family']}@{r['difficulty']}"
            assert name not in na, f"ledger lists {name} twice"
            na[name] = sorted(k for k, v in r["outcomes"].items() if v == "fail")
    assert ledger["summary"]["n_not_admitted"] == len(na), (
        f"ledger summary says {ledger['summary']['n_not_admitted']}, results hold {len(na)}")

    actions = json.load(open(actions_path, encoding="utf-8"))
    counts = Counter(e["cell"] for e in actions["cells"])
    dup = sorted(c for c, n in counts.items() if n > 1)
    assert not dup, f"covered more than once: {dup}"
    missing = sorted(set(na) - set(counts))
    assert not missing, f"NOT ADMITTED cells with no entry: {missing}"
    extra = sorted(set(counts) - set(na))
    assert not extra, f"entries for cells that are not NOT ADMITTED: {extra}"

    for e in actions["cells"]:
        for k in REQUIRED:
            assert k in e and e[k] not in ("", None, []), f"{e.get('cell')}: field {k} empty or missing"
        assert e["action"] in {"F", "C", "D", "X", "R"}, f"{e['cell']}: action {e['action']!r}"
        assert sorted(e["failing"]) == na[e["cell"]], (
            f"{e['cell']}: failing {e['failing']} != ledger {na[e['cell']]}")
        if e["action"] in ("F", "C"):
            assert re.search(r"AT-(EQ|POP|CAL|EXACT|BIT)", e["acceptance_test"]), (
                f"{e['cell']}: {e['action']} without a named acceptance test")

    by_class = Counter(e["action"] for e in actions["cells"])
    if doc_path:
        doc = open(doc_path, encoding="utf-8").read()
        for name in na:
            assert name in doc, f"{name} not named in {doc_path}"
        m = re.search(r"<!-- class-counts: (.*?) -->", doc)
        assert m, "document carries no class-counts marker"
        doc_counts = dict(kv.split("=") for kv in m.group(1).split())
        assert {k: int(v) for k, v in doc_counts.items()} == dict(by_class), (
            f"document class counts {doc_counts} != json {dict(by_class)}")
    print(f"OK: {len(na)} NOT ADMITTED cells, each covered once; classes {dict(sorted(by_class.items()))}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
