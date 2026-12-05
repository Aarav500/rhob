"""Emits the P_pop table of docs/ADMISSION_FIX_PREREG.md section 5 from ppop_seq.json.

    python make_ppop_table.py > ppop_table.md
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows = json.loads((HERE / "ppop_seq.json").read_text())
label = {"exact_mean": "exact mean", "shipped": "shipped", "shadow": "shadow-stutter"}
print("| Cell | Construction | P(PM) | P(PDM) | P(both), 90% Wilson |")
print("|---|---|---|---|---|")
for r in rows:
    lo, hi = r["p_both_wilson90"]
    print(f"| `{r['cell']}` | {label[r['construction']]} | {r['p_proxy_matched']:.2f} | "
          f"{r['p_proxy_distribution_matched']:.2f} | {r['p_both']:.2f} [{lo:.2f}, {hi:.2f}] |")
