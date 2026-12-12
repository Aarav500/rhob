"""Emits Appendix A of docs/ADMISSION_FIX_PREREG.md: check values of the per-cell gate seeds for
every F and C cell (the first (layout_seed, seed_base) pair certify draws) at the ledger base and
the five confirmation bases. Reads cell_seeds.json and cell_actions.json.

    python make_seed_table.py > seed_table.md
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
seeds = json.loads((HERE / "cell_seeds.json").read_text())
acts = {e["cell"]: e["action"] for e in json.loads((HERE / "cell_actions.json").read_text())["cells"]}
rows = [r for r in seeds["cells"] if acts.get(r["cell"]) in ("F", "C")]
print("| Cell | `B_LEDGER` | `B_CONFIRM_1` | `_2` | `_3` | `_4` | `_5` |")
print("|---|---|---|---|---|---|---|")
for r in rows:
    cols = [f"{r[k][0]}, {r[k][1]}" for k in ("ledger", "confirm_1", "confirm_2", "confirm_3", "confirm_4", "confirm_5")]
    print(f"| `{r['cell']}` | " + " | ".join(cols) + " |")
