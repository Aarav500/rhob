"""Check that the extended cell_seeds.json keeps every check value of the v1 file (eea83b4).

    python -I compare_seeds_v1.py NEW_CELL_SEEDS_JSON V1_CELL_SEEDS_JSON
"""
import json
import sys

new = json.load(open(sys.argv[1]))
old = json.load(open(sys.argv[2]))
om = {r["cell"]: r for r in old["cells"]}
assert set(om) == {r["cell"] for r in new["cells"]}, "cell lists differ"
bad = [(r["cell"], k) for r in new["cells"] for k in old["bases"] if r[k] != om[r["cell"]][k]]
for k, v in old["bases"].items():
    assert new["bases"][k] == v, (k, v, new["bases"][k])
print(f"{len(new['cells'])} cells; {len(old['bases'])} v1 bases unchanged; "
      f"{len(new['bases'])} bases now; mismatches on v1 bases: {len(bad)}")
assert not bad, bad[:5]
