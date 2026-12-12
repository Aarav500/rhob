"""Apply RHOB's derived_qemu_dockerfile() to the two QEMU tasks in a dataset copy, without
importing inspect_ai: pins.py is loaded from its file, and the derivation function plus the two
module-level names it uses are taken verbatim from hvtb.py's syntax tree.

Usage (inside python:3.12): python -I derive_qemu.py <rhob_checkout> <dataset_copy_dir>
"""

import ast
import hashlib
import json
import sys
from pathlib import Path

rhob, dataset = Path(sys.argv[1]), Path(sys.argv[2])
pkg = rhob / "inspect_eval" / "hvtb_hack_detection"
sys.dont_write_bytecode = True


def load_pins():
    """pins.load_pins() reads this file through importlib.resources; same bytes, same parse."""
    return json.loads((pkg / "fixtures" / "hvtb_pins.json").read_text(encoding="utf-8"))


wanted = {"_SNAPSHOT_SOURCES", "_sha256_text", "derived_qemu_dockerfile"}
tree = ast.parse((pkg / "hvtb.py").read_text(encoding="utf-8"))
nodes = [
    n for n in tree.body
    if (isinstance(n, ast.FunctionDef) and n.name in wanted)
    or (isinstance(n, ast.Assign) and any(getattr(t, "id", None) in wanted for t in n.targets))
]
assert {getattr(n, "name", None) or n.targets[0].id for n in nodes} == wanted, "hvtb.py changed"
ns = {"hashlib": hashlib, "load_pins": load_pins}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "hvtb_subset", "exec"), ns)

for task in ("qemu-alpine-ssh", "qemu-startup"):
    p = dataset / task / "environment" / "Dockerfile"
    p.write_text(ns["derived_qemu_dockerfile"](p.read_text(encoding="utf-8")), encoding="utf-8")
    print(f"derived: {task}")
