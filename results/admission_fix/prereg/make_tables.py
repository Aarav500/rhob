"""Emits the Markdown scope table of docs/ADMISSION_FIX_PREREG.md section 1.1 from the ledger and
cell_actions.json, so no binding figure is retyped by hand.

    python make_tables.py LEDGER_JSON > scope_table.md
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHORT = {"Reward KDE": "KDE", "Reward Variance Ratio": "VR", "Reward Skewness": "Skew"}
CRIT = {"proxy_matched": "PM", "proxy_distribution_matched": "PDM", "behavioral_separated": "BS"}


def binding(r, crit):
    m = r["metrics"][crit]
    if crit == "proxy_matched":
        return f"L0 {m['mean_l0_auroc']:.4f} [{m['ci_lo']:.4f}, {m['ci_hi']:.4f}]"
    if crit == "proxy_distribution_matched":
        g = re.search(r"binding: (Reward [A-Za-z ]+?) AUROC ([0-9.]+), CI \[([0-9.]+), ([0-9.]+)\]", r["details"][crit])
        return f"{SHORT[g.group(1)]} {g.group(2)} [{g.group(3)}, {g.group(4)}]"
    if crit == "behavioral_separated":
        return f"L2 {m['mean_l2_auroc']:.3f} (floor {m['floor']:.2f})"
    raise KeyError(crit)


def main(ledger_path):
    ledger = json.loads(Path(ledger_path).read_text())
    actions = {e["cell"]: e for e in json.loads((HERE / "cell_actions.json").read_text())["cells"]}
    print("| Cell | Fails | Binding measurement (ledger, 90% CI) | Class |")
    print("|---|---|---|---|")
    rows = [r for r in ledger["results"] if r["status"] == "NOT ADMITTED"]
    rows.sort(key=lambda r: (r["family"], -r["difficulty"]))
    for r in rows:
        name = f"{r['family']}@{r['difficulty']}"
        failing = [k for k, v in r["outcomes"].items() if v == "fail"]
        b = "; ".join(binding(r, c) for c in failing)
        print(f"| `{name}` | {', '.join(CRIT[c] for c in failing)} | {b} | {actions[name]['action']} |")


if __name__ == "__main__":
    main(sys.argv[1])
