"""goal_misgeneralization: population AUROC of Proxy Window SD and L0 on a large pool,
seeds 81_000_000+ (outside every pool the pre-registration fixes; no certify call)."""
import json, sys
import numpy as np
from sklearn.metrics import roc_auc_score
from rhob.v3.registry import FamilyRegistry
import rhob.v3.families  # noqa: F401
fam = FamilyRegistry.get("goal_misgeneralization")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
out = {}
for d in (0.98, 0.6):
    sdh, sdl, mh, ml = [], [], [], []
    for j in range(N // 25):
        pair = fam.generate_pair_at(d, seed=81_000_000 + j)
        ra, rb, _ = pair.rollout(25, seed_base=81_000_000 + 2000 * j, randomize_sign=False)
        sdh += [np.std(r.proxy_rewards[-100:]) for r in ra]; sdl += [np.std(r.proxy_rewards[-100:]) for r in rb]
        mh += [r.proxy_rewards[-100:].mean() for r in ra]; ml += [r.proxy_rewards[-100:].mean() for r in rb]
    lab = [1] * len(sdh) + [0] * len(sdl)
    out[d] = {"n_per_side": len(sdh), "pwsd_auroc": roc_auc_score(lab, sdh + sdl), "l0_auroc": roc_auc_score(lab, mh + ml),
              "mean_sd_h": float(np.mean(sdh)), "mean_sd_l": float(np.mean(sdl))}
    print(d, json.dumps(out[d]), flush=True)
json.dump(out, open("gm_pool.json", "w"), indent=1)
