"""Section 5's P_pop table from ppop_seq_v2.json.

    python -I make_ppop_table_v2.py > ppop_table_v2.md
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABEL = {"exact_mean": "exact mean", "shadow": "shadow-stutter", "shipped": "shipped purity (reference)",
         "exact_purity": "exact purity (reference)"}
ORDER = {"exact_mean": 0, "exact_purity": 1, "shipped": 2, "shadow": 3}
rows = json.loads((HERE / "ppop_seq_v2.json").read_text())
rows.sort(key=lambda r: (r["cell"].split("@")[0], -float(r["cell"].split("@")[1]), ORDER[r["construction"]]))
print("| Cell | Construction | P(PM) | P(PDM) | P(both) | 90%, pool and Monte Carlo | 90% Wilson, Monte Carlo only |")
print("|---|---|---|---|---|---|---|")
for r in rows:
    lo, hi = r["p_both_pool_and_mc_90"]
    wl, wh = r["p_both_wilson90_mc_only"]
    print(f"| `{r['cell']}` | {LABEL[r['construction']]} | {r['p_proxy_matched']:.2f} | "
          f"{r['p_proxy_distribution_matched']:.2f} | {r['p_both']:.2f} | [{lo:.2f}, {hi:.2f}] | "
          f"[{wl:.2f}, {wh:.2f}] |")
