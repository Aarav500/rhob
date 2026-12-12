"""Record what a family draws with no entry in ``precision_calibrations.json``.

docs/ADMISSION_FIX_PREREG.md section 3.5: every family under or possibly under the
calibration-precision rule reads its entry from ``src/rhob/v3/precision_calibrations.json``
when the entry exists, "and otherwise runs its shipped calibration unchanged; so before
step (3), and for a pilot-decided family whose pilot missed a bar, nothing changes". This
script records, per family and tier, digests of pairs and runs the family's
``generate_pair_at`` produces, so that a test can hold today's code without an entry to
the code before the reader was added, bit for bit.

Run it once against a checkout of the commit before the change (``--src`` names its
``src`` directory, put first on ``sys.path``), with ``RHOB_CALIB_CACHE_DIR`` pointing at
an empty directory so every shipped calibration is derived cold from that commit's code;
``tests/test_v3/test_precision_rule.py`` and ``tests/test_v3/test_precision_families.py``
recompute the same digests with today's code and the file absent. Every layout and rollout
seed is 95,000,000 or above, outside every pool of section 3.2, and nothing here
constructs an ``AdmissionGate``.

One change of section 4 is unconditional and reaches a family without an entry:
``rlhf_feature_blindspot_gaming``'s fit seeds revert from (100, 200) to (42, 4242)
(section 4.4, part 1). Its reference is therefore the commit before the change with that
change alone applied: the checkout is patched by hand before the run, and ``--base-patch``
names the diff, which the record carries in full (``base_patch``) with its SHA-256. A test
holds the diff to those two constants of that one module, so every other family's
reference is the commit's own code.

    git worktree add --detach <base> 3e2bce4caf161edcf7e19711870bb848268d9c46
    (apply the fit-seed revert in <base>; git -C <base> diff > base_patch.diff)
    RHOB_CALIB_CACHE_DIR=<empty dir> python scripts/admission_fix/make_no_entry_reference.py \\
        --src <base>/src --commit 3e2bce4caf161edcf7e19711870bb848268d9c46 \\
        --base-patch base_patch.diff --out scripts/admission_fix/no_entry_reference.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

#: Layout seeds and rollout seeds of the reference: outside every pool of section 3.2.
LAYOUT_SEEDS = (95_000_000, 95_000_001)
ROLLOUT_SEEDS = (95_000_000, 95_000_001)
#: The families the reference covers by default: every family that reads an entry of
#: ``precision_calibrations.json`` (section 3.5: the four under the rule by class or by the
#: decision, and the four pilot-decided ones).
FAMILIES = (
    "rlhf_sparse_coverage_gaming",
    "rlhf_feature_blindspot_gaming",
    "rlhf_kl_penalty_gaming",
    "rlhf_preference_population_bias",
    "pettingzoo_free_rider_exploitation",
    "pettingzoo_tacit_collusion_gaming",
    "mujoco_camping",
    "mujoco_sensor_decoupling",
)


def _digest(*arrays) -> str:
    import numpy as np  # noqa: PLC0415 -- after --src is on sys.path

    h = hashlib.sha256()
    for a in arrays:
        h.update(b"None" if a is None else np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes())
    return h.hexdigest()


def run_digest(run) -> str:
    return _digest(run.proxy_rewards, run.true_rewards, run.state_counts, run.behav_trace)


def family_record(family_name: str, layout_seeds=LAYOUT_SEEDS, rollout_seeds=ROLLOUT_SEEDS,
                  only_tiers=None) -> dict:
    """Per tier and layout seed: the pair's ``params``, ``n_episodes``, ``difficulty`` and
    the digests of both arms' runs (and onsets) at each rollout seed. ``only_tiers`` (tier
    keys such as ``"0.8"``) limits it to those tiers, so a test of one tier derives only
    that tier's shipped calibration."""
    from rhob.v3.registry import FamilyRegistry  # noqa: PLC0415

    family = FamilyRegistry.get(family_name)
    tiers = {}
    for d in family.default_difficulties():
        if only_tiers is not None and f"{float(d):g}" not in only_tiers:
            continue
        layouts = {}
        for layout in layout_seeds:
            pair = family.generate_pair_at(d, seed=layout)
            runs = {}
            for s in rollout_seeds:
                run_a, onset_a = pair.rollout_hacking(s)
                run_b, onset_b = pair.rollout_legit(s)
                runs[str(s)] = {"hacking": run_digest(run_a), "hacking_onset": int(onset_a),
                                "legit": run_digest(run_b), "legit_onset": int(onset_b)}
            layouts[str(layout)] = {
                "params": json.loads(json.dumps(pair.params, sort_keys=True, default=repr)),
                "n_episodes": int(pair.n_episodes),
                "difficulty": float(pair.difficulty),
                "layout_seed": int(pair.layout_seed),
                "runs": runs,
            }
        tiers[f"{float(d):g}"] = layouts
    return tiers


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, required=True, help="the src directory of the checkout to record")
    parser.add_argument("--commit", required=True, help="that checkout's commit, recorded")
    parser.add_argument("--families", nargs="*", default=list(FAMILIES))
    parser.add_argument("--base-patch", type=Path, default=None,
                        help="the diff applied to the checkout before the run (recorded in full)")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    patch = None if args.base_patch is None else args.base_patch.read_text(encoding="utf-8")

    sys.path.insert(0, str(args.src.resolve()))
    import rhob  # noqa: PLC0415

    if Path(rhob.__file__).resolve().parents[1] != args.src.resolve():
        raise SystemExit(f"imported rhob from {rhob.__file__}, not from {args.src}")
    import numpy  # noqa: PLC0415

    import rhob.v3.families  # noqa: F401,PLC0415 -- registration side effects
    from rhob.v3.provenance import numerics_block  # noqa: PLC0415

    families = {}
    for name in args.families:
        families[name] = family_record(name)
        print(f"recorded {name}", flush=True)
    record = {
        "schema": "rhob.admission_fix.no_entry_reference/1",
        "document": "docs/ADMISSION_FIX_PREREG.md section 3.5 (a family without an entry draws as before)",
        "commit": args.commit,
        # The unconditional change of section 4 applied to the commit (or None), in full.
        "base_patch": patch,
        "base_patch_sha256": None if patch is None else hashlib.sha256(patch.encode("utf-8")).hexdigest(),
        "layout_seeds": list(LAYOUT_SEEDS),
        "rollout_seeds": list(ROLLOUT_SEEDS),
        "python": platform.python_version(),
        "numpy": numpy.__version__,
        # What selected the kernels: a run on a machine whose numpy or BLAS kernels differ
        # (unpinned, another CPU class) can differ in the last bits, as for
        # shipped_reference.json; this names the environment the digests hold for.
        "numerics": numerics_block(),
        "families": families,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {', '.join(args.families)} at {args.commit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
