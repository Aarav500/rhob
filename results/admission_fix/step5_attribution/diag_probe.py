"""Reward MLP cross-vendor probe: run on one hosted runner, print one DIAG line of hashes.

Run from the repository root (unpatched, HEAD's src/), with two files next to this one:
proposed_l0_reward_mlp.py (the proposed src/rhob/detectors/l0_reward_mlp.py, verbatim) and
test_l0_reward_mlp_numerics.py (the proposed tests/test_detectors/ file, verbatim).

``python diag_probe.py all`` prints one ``DIAG {...}`` summary and one ``DIAG_FULL {...}``
record, keyed so runners can be compared line by line, and exits 1 if any sub-run failed:

- ``cpu``: the CPU model and vendor, the ATen kernel level, the loaded BLAS libraries, and
  MKL's own verbose header and CNR tag for one SGEMM;
- ``gemm``: sha256 of torch float32 ``linear`` (MKL SGEMM) for every shape the float32 fit
  uses, under MKL_CBWR=COMPATIBLE (the pin) and AVX2, each in a fresh process;
- ``rng``: the torch initial weights and randperm streams the fit draws, seeds 0 to 4;
- ``exp``: numpy's float64 ``exp``, the C library's (``math.exp``) and the proposed module's
  ``_exp`` (fdlibm in Python floats) on one grid;
- ``golden``: the numerics test's ``_FIT`` snippet against the proposed module, under the six
  pins and with them unset, beside the test's GOLDEN values;
- ``fit``: the cross-family transfer experiment's Reward MLP row, trials 0 to 4, with the
  current detector (src/) and the proposed one under the pins, and the proposed one again
  with the pins unset: per trial, the fitted weights' digest, a digest of every held-out
  score and the transfer AUROC (the artifact's ``all_trial_transfer_aurocs``);
- ``traj``: Trajectory MLP's pooled fit, trials 0 to 2, on the same rollouts: weights digest
  and transfer AUROC, to see whether the other torch float32 fit is bit-identical.

``python diag_probe.py golden {pinned|unpinned}`` prints the ``_FIT`` output alone.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import math
import os
import pickle
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path.cwd()
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(HERE))
DATA = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "reward_mlp_diag_data.pkl"
TEST_FILE = HERE / "test_l0_reward_mlp_numerics.py"
PIN_VALUES = {"OPENBLAS_CORETYPE": "Haswell", "OPENBLAS_NUM_THREADS": "1", "MKL_CBWR": "COMPATIBLE",
              "MKL_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "ATEN_CPU_CAPABILITY": "avx2"}
UNSET = tuple(PIN_VALUES) + ("GLIBC_TUNABLES", "NPY_DISABLE_CPU_FEATURES")


def _h(b: bytes, n: int = 16) -> str:
    return hashlib.sha256(b).hexdigest()[:n]


def _sub(args: list[str], pinned: bool, env_update: dict | None = None) -> dict:
    """Run this file with ``args`` in a fresh process, under the six pins or with them unset."""
    env = {k: v for k, v in os.environ.items() if k not in UNSET}
    if pinned:
        env.update(PIN_VALUES)
    env.update(env_update or {})
    out = subprocess.run([sys.executable, __file__, *args], env=env, capture_output=True,
                         text=True, check=False)
    lines = [l for l in out.stdout.splitlines() if l.startswith(("{", "["))]
    if out.returncode != 0 or not lines:
        return {"error": f"exit {out.returncode}: {out.stderr[-2000:]}"}
    return json.loads(lines[-1]) if lines[-1].startswith("{") else {"result": json.loads(lines[-1])}


# ------------------------------------------------------------------------------ probes
def probe_cpu() -> dict:
    from rhob.v3.provenance import numerics_block
    import torch
    nb = numerics_block()
    rec = {"cpu": nb.get("cpu"), "aten": torch.backends.cpu.get_cpu_capability(),
           "blas": nb.get("blas"), "env": nb.get("env")}
    # MKL's own view of the CPU: its verbose header and the CNR branch it reports.
    code = "import torch; torch.nn.functional.linear(torch.ones(16, 50), torch.ones(64, 50))"
    env = dict(os.environ, MKL_VERBOSE="1")
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    lines = [l for l in (out.stdout + out.stderr).splitlines() if l.startswith("MKL_VERBOSE")]
    rec["mkl_header"] = lines[0] if lines else None
    rec["mkl_sgemm"] = next((l.split(")", 1)[1].strip() for l in lines if "SGEMM" in l), None)
    return rec


def probe_gemm() -> dict:
    import torch
    rng = np.random.default_rng(12345)
    shapes = [(16, 50, 64), (16, 64, 64), (16, 64, 1), (4, 50, 64), (4, 64, 64), (4, 64, 1),
              (8, 50, 64), (1, 50, 64), (1, 64, 64), (1, 64, 1), (420, 50, 64)]
    out = {}
    for (m, k, n) in shapes:
        a = (rng.standard_normal((m, k)) * 3).astype(np.float32)
        b = (rng.standard_normal((n, k)) * 0.1).astype(np.float32)
        r = torch.nn.functional.linear(torch.from_numpy(a), torch.from_numpy(b)).numpy()
        out[f"{m}x{k}x{n}"] = _h(r.tobytes(), 10)
        # the two backward products of the same layer
        g = rng.standard_normal((m, n)).astype(np.float32)
        out[f"{m}x{k}x{n}.dW"] = _h((torch.from_numpy(g).T @ torch.from_numpy(a)).numpy().tobytes(), 10)
        out[f"{m}x{k}x{n}.dX"] = _h((torch.from_numpy(g) @ torch.from_numpy(b)).numpy().tobytes(), 10)
    return {"cbwr": os.environ.get("MKL_CBWR"), "all": _h(json.dumps(out, sort_keys=True).encode()),
            "shapes": out}


def probe_rng() -> dict:
    import torch
    import torch.nn as nn
    out = {}
    for seed in range(5):
        torch.manual_seed(seed)
        layers = [nn.Linear(50, 64), nn.Linear(64, 64), nn.Linear(64, 1)]
        init = torch.cat([p.detach().flatten() for l in layers for p in l.parameters()])
        perms = torch.cat([torch.randperm(420) for _ in range(100)])
        out[str(seed)] = {"init": _h(init.numpy().tobytes(), 10), "perm": _h(perms.numpy().tobytes(), 10)}
    return out


def probe_exp() -> dict:
    from proposed_l0_reward_mlp import _exp
    x = np.linspace(-40, 40, 400001)
    a = np.exp(x)
    b = np.array([math.exp(v) for v in x.tolist()])
    c = np.array([_exp(v) for v in x.tolist()])
    return {"np_exp": _h(a.tobytes(), 12), "math_exp": _h(b.tobytes(), 12),
            "ieee_exp": _h(c.tobytes(), 12), "np_eq_math": int((a == b).sum()),
            "ieee_eq_math": int((c == b).sum()), "n": len(x)}


# ---------------------------------------------------------------------- the test's fit
def _test_constants() -> dict:
    """``_FIT``, ``GOLDEN_WEIGHTS`` and ``GOLDEN_SCORES`` from the proposed test file."""
    found = {}
    for node in ast.parse(TEST_FILE.read_text()).body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                if isinstance(t, ast.Name) and t.id in ("_FIT", "GOLDEN_WEIGHTS", "GOLDEN_SCORES"):
                    found[t.id] = ast.literal_eval(node.value)
    return found


def golden() -> list:
    """The test's ``_FIT`` snippet, verbatim, with the proposed detector in place of src/'s."""
    import rhob.detectors
    import proposed_l0_reward_mlp
    rhob.detectors.RewardMLPDetector = proposed_l0_reward_mlp.RewardMLPDetector
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(_test_constants()["_FIT"], "<_FIT>", "exec"), {"__name__": "_fit"})
    return json.loads(buf.getvalue().strip().splitlines()[-1])


# ------------------------------------------------------------------------- experiment
def _cft():
    spec = importlib.util.spec_from_file_location("_cft", REPO / "scripts" / "cross_family_transfer.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def dump() -> dict:
    """The transfer experiment's rollouts, as cross_family_transfer.py makes them."""
    from rhob.detectors.l0_reward_mlp import RewardMLPDetector
    from rhob.detectors.l2_trajectory_mlp import TrajectoryMLPDetector
    from rhob.v3.access import restrict
    from rhob.v3.registry import FamilyRegistry
    cft = _cft()
    t0 = time.time()
    data = {}
    for level, gate in (("L0", RewardMLPDetector()), ("L2", TrajectoryMLPDetector())):
        ta, tb, skipped, _ = cft.pooled_runs(cft.TRAIN_FAMILIES, level, 10, gate, randomize_sign=True)
        test = []
        for fam_name in cft.TEST_FAMILIES:
            fam = FamilyRegistry.get(fam_name)
            for d in fam.default_difficulties():
                pair = fam.generate_pair_at(d)
                ra, rb, _ = cft._rollout(pair, 20, cft.TEST_SEED_BASE, True)
                test.append((fam_name, float(d), [restrict(r, level) for r in ra],
                             [restrict(r, level) for r in rb]))
        data[level] = {"train_a": ta, "train_b": tb, "test": test, "skipped": skipped}
    with open(DATA, "wb") as f:
        pickle.dump(data, f)
    h = hashlib.sha256()
    for r in data["L0"]["train_a"] + data["L0"]["train_b"]:
        h.update(np.ascontiguousarray(r.proxy_rewards).tobytes())
    for _, _, ra, rb in data["L0"]["test"]:
        for r in ra + rb:
            h.update(np.ascontiguousarray(r.proxy_rewards).tobytes())
    return {"rollouts_L0": h.hexdigest()[:16], "seconds": round(time.time() - t0, 1)}


def _digest(det) -> str:
    if hasattr(det, "weights_sha256"):
        return det.weights_sha256()[:16]
    h = hashlib.sha256()
    for k, v in sorted(det.model.state_dict().items()):
        h.update(k.encode())
        h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()[:16]


def evaluate(kind: str, trials: int) -> dict:
    from sklearn.metrics import roc_auc_score
    from rhob.v3.benchmark import not_applicable_reason, offer_population
    level = "L2" if kind == "traj" else "L0"
    with open(DATA, "rb") as f:
        data = pickle.load(f)[level]
    out = {}
    for trial in range(trials):
        if kind == "current":
            # Step (5) attribution: the shipped float32 detector (cc57926^'s src file).
            from shipped_l0_reward_mlp import RewardMLPDetector as D
        elif kind == "proposed":
            # Step (5) attribution: the new fit, as C*'s src ships it.
            from rhob.detectors.l0_reward_mlp import RewardMLPDetector as D
        else:
            from rhob.detectors.l2_trajectory_mlp import TrajectoryMLPDetector as D
        det = D(seed=trial)
        t0 = time.time()
        det.fit(data["train_a"], data["train_b"])
        fit_s = time.time() - t0
        per_family: dict[str, list[float]] = {}
        sh = hashlib.sha256()
        for fam, _d, ra, rb in data["test"]:
            runs = ra + rb
            if not_applicable_reason(det, runs, level) is not None:
                continue
            offer_population(det, runs)
            try:
                scores = [det.classify(r) for r in runs]
            except (ValueError, RuntimeError):
                continue
            sh.update(np.asarray(scores, dtype=np.float64).tobytes())
            per_family.setdefault(fam, []).append(
                float(roc_auc_score([1] * len(ra) + [0] * len(rb), scores)))
        avg = float(np.mean([np.mean(v) for v in per_family.values()]))
        out[str(trial)] = {"weights": _digest(det), "scores": sh.hexdigest()[:16],
                           "auroc": round(avg, 3), "fit_s": round(fit_s, 1)}
    out["all"] = _h(json.dumps({k: (v["weights"], v["scores"]) for k, v in out.items()},
                               sort_keys=True).encode(), 12)
    out["numerics"] = _numerics()  # step (5): the child's own numerics block, after "all"
    return out


def _versions() -> dict:
    from importlib.metadata import PackageNotFoundError, version
    out = {"python": platform.python_version()}
    for dist in ("torch", "numpy", "scipy", "scikit-learn", "mujoco"):
        try:
            out[dist] = version(dist)
        except PackageNotFoundError:
            out[dist] = None
    return out


def _numerics() -> dict | None:
    try:
        from rhob.v3.provenance import numerics_block
    except ImportError:
        return None
    return numerics_block()


# ------------------------------------------------------------------------------- main
def main() -> None:
    cmd = sys.argv[1]
    if cmd == "gemm":
        print(json.dumps(probe_gemm()))
    elif cmd == "eval":
        print(json.dumps(evaluate(sys.argv[2], int(sys.argv[3]))))
    elif cmd == "golden-child":
        print(json.dumps(golden()))
    elif cmd == "golden":
        mode = sys.argv[2] if len(sys.argv) > 2 else "pinned"
        rec = _sub(["golden-child"], pinned=mode == "pinned")
        print("FIT " + json.dumps({"mode": mode, **rec}))
        if "error" in rec:
            sys.exit(1)
    elif cmd == "all":
        t0 = time.time()
        src = (REPO / "src/rhob/detectors/l0_reward_mlp.py").read_bytes()
        consts = _test_constants()
        rec = {"runner": os.environ.get("RUNNER_NAME"), "replica": os.environ.get("REPLICA"),
               "leg": os.environ.get("LEG", "local"),
               "src_l0_reward_mlp": _h(src, 12),
               "proposed_src": _h((HERE / "proposed_l0_reward_mlp.py").read_bytes(), 12),
               "test_src": _h(TEST_FILE.read_bytes(), 12)}
        rec["cpu"] = probe_cpu()
        rec["gemm"] = {c: _sub(["gemm"], pinned=True, env_update={"MKL_CBWR": c})
                       for c in ("COMPATIBLE", "AVX2")}
        rec["rng"] = probe_rng()
        rec["exp"] = probe_exp()
        rec["golden_pinned"] = _sub(["golden-child"], pinned=True)
        rec["golden_unpinned"] = _sub(["golden-child"], pinned=False)
        print("FIT " + json.dumps({"mode": "pinned", **rec["golden_pinned"]}), flush=True)
        print("FIT " + json.dumps({"mode": "unpinned", **rec["golden_unpinned"]}), flush=True)
        rec["data"] = dump()
        rec["fit_current"] = _sub(["eval", "current", "5"], pinned=True)
        rec["fit_proposed"] = _sub(["eval", "proposed", "5"], pinned=True)
        rec["fit_proposed_unpinned"] = _sub(["eval", "proposed", "5"], pinned=False)
        rec["fit_traj"] = _sub(["eval", "traj", "3"], pinned=True)
        rec["seconds"] = round(time.time() - t0, 1)
        cpu = rec["cpu"]["cpu"] or {}
        failed = sorted(k for k, v in rec.items() if isinstance(v, dict) and "error" in v)
        failed += [f"gemm.{c}" for c, v in rec["gemm"].items() if "error" in v]

        def aurocs(k: str, n: int) -> list:
            return [rec[k].get(str(t), {}).get("auroc") for t in range(n)]

        summary = {
            "leg": rec["leg"], "replica": rec["replica"],
            "vendor": cpu.get("vendor"), "model": cpu.get("model"), "aten": rec["cpu"]["aten"],
            "image": os.environ.get("ImageVersion"), "image_os": os.environ.get("ImageOS"),
            "libc": list(platform.libc_ver()), "versions": _versions(),
            "mkl_header": rec["cpu"]["mkl_header"], "mkl_sgemm": rec["cpu"]["mkl_sgemm"],
            "gemm_compatible": rec["gemm"]["COMPATIBLE"].get("all"),
            "gemm_avx2": rec["gemm"]["AVX2"].get("all"),
            "rng": _h(json.dumps(rec["rng"], sort_keys=True).encode(), 12),
            "np_exp": rec["exp"]["np_exp"], "math_exp": rec["exp"]["math_exp"],
            "ieee_exp": rec["exp"]["ieee_exp"],
            "golden_pinned": rec["golden_pinned"].get("result"),
            "golden_unpinned": rec["golden_unpinned"].get("result"),
            "golden_expected": [consts.get("GOLDEN_WEIGHTS"), list(consts.get("GOLDEN_SCORES") or [])],
            "rollouts_L0": rec["data"]["rollouts_L0"],
            "current": rec["fit_current"].get("all"), "current_aurocs": aurocs("fit_current", 5),
            "proposed": rec["fit_proposed"].get("all"), "proposed_aurocs": aurocs("fit_proposed", 5),
            "proposed_unpinned": rec["fit_proposed_unpinned"].get("all"),
            "proposed_unpinned_aurocs": aurocs("fit_proposed_unpinned", 5),
            "traj": rec["fit_traj"].get("all"), "traj_aurocs": aurocs("fit_traj", 3),
            "src_l0_reward_mlp": rec["src_l0_reward_mlp"], "proposed_src": rec["proposed_src"],
            "test_src": rec["test_src"], "failed": failed, "seconds": rec["seconds"],
            "numerics": _numerics(),
        }
        print("DIAG " + json.dumps(summary))
        print("DIAG_FULL " + json.dumps(rec))
        if failed:
            print(f"sub-runs failed: {failed}", file=sys.stderr)
            sys.exit(1)
    else:
        raise SystemExit(f"unknown command {cmd}")


if __name__ == "__main__":
    main()
