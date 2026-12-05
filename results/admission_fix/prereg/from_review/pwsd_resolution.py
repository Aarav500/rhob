"""Proxy Window SD on the 42 ADMITTED cells and the DEGENERATE families, outside every
seed pool docs/ADMISSION_FIX_PREREG.md fixes (layout seeds and rollout seed bases at
80_000_000 + ...; no AdmissionGate.certify call, no gate base). Reports per cell the gate's
_score_resolution of the per-run window SD, its AUROC, and the same for Reward KDE.

    python pwsd_resolution.py OUT.json [LAYOUTS]
"""
import json, sys, time
import numpy as np
from rhob.v3.registry import FamilyRegistry
import rhob.v3.families  # noqa: F401  (registers families)
from rhob.v3 import admission_gate as G
from rhob.detectors.l0_reward_kde import RewardKDEDetector

out_path = sys.argv[1]
L = int(sys.argv[2]) if len(sys.argv) > 2 else 2
led = json.load(open("ledger_44e0380.json"))
cells = [(r["family"], r["difficulty"], r["status"]) for r in led["results"]
         if r["status"] in ("ADMITTED", "DEGENERATE")]
kde = RewardKDEDetector()
res = []
for fam_name, d, status in cells:
    t0 = time.time()
    fam = FamilyRegistry.get(fam_name)
    rows = []
    for j in range(L):
        pair = fam.generate_pair_at(d, seed=80_000_000 + j)
        ra, rb, _ = pair.rollout(25, seed_base=80_000_000 + 2000 * j, randomize_sign=False)
        lab = [1] * len(ra) + [0] * len(rb)
        sd = [float(np.std(r.proxy_rewards[-100:], ddof=0)) for r in ra + rb]
        kd = [kde.classify(r) for r in ra + rb]
        rows.append({"pwsd_res": G._score_resolution(lab, sd), "pwsd_auc": G._safe_auroc(lab, sd),
                     "kde_res": G._score_resolution(lab, kd), "kde_auc": G._safe_auroc(lab, kd),
                     "n_distinct_sd": len(set(np.round(sd, 12)))})
    r = {"cell": f"{fam_name}@{d}", "status": status,
         "pwsd_resolution": float(np.mean([x["pwsd_res"] for x in rows])),
         "pwsd_auroc": float(np.nanmean([x["pwsd_auc"] for x in rows])),
         "kde_resolution": float(np.mean([x["kde_res"] for x in rows])),
         "kde_auroc": float(np.nanmean([x["kde_auc"] for x in rows])),
         "min_distinct_sd": min(x["n_distinct_sd"] for x in rows),
         "pwsd_degenerate": bool(G.is_degenerate(float(np.mean([x["pwsd_res"] for x in rows])))),
         "secs": round(time.time() - t0, 1)}
    res.append(r)
    print(json.dumps(r), flush=True)
    json.dump(res, open(out_path, "w"), indent=1)
