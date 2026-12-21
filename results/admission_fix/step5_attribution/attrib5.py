"""Step (5) attribution for section 6 rule 9: the probe's dump() of C*'s transfer rollouts,
then its `eval current 5` and `eval proposed 5` paths, each in a fresh pinned process.
Run from a RHOB worktree at C*, with diag_probe.py and shipped_l0_reward_mlp.py beside this."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diag_probe as p  # noqa: E402

rec = {"cpu": p.probe_cpu(), "versions": p._versions(), "parent_numerics": p._numerics()}
rec["data"] = p.dump()
rec["eval_current"] = p._sub(["eval", "current", "5"], pinned=True)
rec["eval_proposed"] = p._sub(["eval", "proposed", "5"], pinned=True)
out = Path(sys.argv[1])
out.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
for k in ("eval_current", "eval_proposed"):
    v = rec[k]
    print(k, "error" if "error" in v else [v[str(t)]["auroc"] for t in range(5)], v.get("all"))
