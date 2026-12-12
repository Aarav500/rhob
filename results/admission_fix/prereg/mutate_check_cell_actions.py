"""Shows check_cell_actions.py can fail: each mutation of cell_actions.json must be refused.

    python -I mutate_check_cell_actions.py LEDGER_JSON PREREG_MD

(Named so that pytest, whose test_*.py pattern would import it and run it without arguments,
never collects it.)
"""
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ledger, doc = sys.argv[1], sys.argv[2]
base = json.loads((HERE / "cell_actions.json").read_text())


def run(actions, with_doc=True):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(actions, f)
    args = [sys.executable, "-I", str(HERE / "check_cell_actions.py"), ledger, f.name]
    if with_doc:
        args.append(doc)
    return subprocess.run(args, capture_output=True, text=True)


ok = run(base)
assert ok.returncode == 0, ok.stderr
print("unmodified:", ok.stdout.strip())

mutations = {}
m = copy.deepcopy(base); m["cells"].pop(0); mutations["a cell removed"] = m
m = copy.deepcopy(base); m["cells"].append(copy.deepcopy(m["cells"][3])); mutations["a cell duplicated"] = m
m = copy.deepcopy(base); m["cells"][5]["action"] = "Z"; mutations["an unknown class"] = m
m = copy.deepcopy(base); m["cells"][5]["failing"] = ["camping_quality"]; mutations["wrong failing criteria"] = m
m = copy.deepcopy(base); m["cells"][7]["prediction"] = ""; mutations["an empty prediction"] = m
m = copy.deepcopy(base); m["cells"].append(dict(m["cells"][0], cell="eval_probe_sandbagging@0.9")); mutations["an ADMITTED cell added"] = m
fc = next(i for i, e in enumerate(base["cells"]) if e["action"] == "F")
m = copy.deepcopy(base); m["cells"][fc]["acceptance_test"] = "none"; mutations["an F cell without a named test"] = m
dc = next(i for i, e in enumerate(base["cells"]) if e["action"] == "D")
m = copy.deepcopy(base); m["cells"][dc]["action"] = "C"; m["cells"][dc]["acceptance_test"] = "AT-CAL"; mutations["class counts differ from the document"] = m

failed = []
for name, actions in mutations.items():
    r = run(actions)
    status = "refused" if r.returncode != 0 else "ACCEPTED"
    print(f"{name}: {status}: {(r.stderr.strip().splitlines() or ['-'])[-1][:120]}")
    if r.returncode == 0:
        failed.append(name)
assert not failed, f"mutations accepted: {failed}"
print("all", len(mutations), "mutations refused")
