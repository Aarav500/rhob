"""Record what the four exact sequence families drew before their levers were solved exactly.

docs/ADMISSION_FIX_PREREG.md section 4.5 replaces the Monte Carlo calibrations of
``sequence_format_camping``, ``sequence_keyword_stuffing``, ``sequence_length_padding`` and
``sequence_lexicon_gaming`` by exact propagation. That is an unconditional change to each
family's lever, and to nothing else: the legitimate arm must draw bit for bit as before, and
the hacking arm must differ only through the lever's value. This records, from the commit
before the change (``3e2bce4``), what makes both checkable
(``tests/test_v3/test_admission_fix_exact.py``):

- the legitimate arm's run digest at each reference seed, per tier;
- the shipped hacking arm's run digest (at the shipped calibration's lever), and that lever;
- the shipped hacking construction's run digest **at the new exact lever**: the shipped
  ``_make_hacking_action_fn`` given the value this checkout solves for (for
  ``sequence_length_padding``, whose shipped constructor reads its rate from
  ``_legit_empty_rate()``, that function returns the new rate while the constructor runs).

The new levers come from this checkout: the script runs itself once with
``--print-levers`` against its own ``src`` and passes the values, as ``float.hex``, to the
old code. Run it ONCE, against a checkout of the commit before the change, never against
the working tree: ``--src`` names that checkout's ``src`` directory, which is put first on
``sys.path``. Every rollout seed is 95,000,000 or above (its check of the pair's own
``rollout_legit`` passes s - 1,000, which the closure adds back), outside every pool of
section 3.2, and nothing here constructs an ``AdmissionGate``. The shipped calibrations it runs use the
shipped modules' own probe seeds; run it with ``RHOB_CALIB_CACHE_DIR`` pointing at an empty
directory, so each is derived cold from that commit's code.

    RHOB_CALIB_CACHE_DIR=<empty dir> python scripts/admission_fix/make_exact_reference.py \\
        --src <3e2bce4>/src --commit 3e2bce4 --out scripts/admission_fix/exact_reference.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

#: First rollout seed of every reference run; outside every section-3.2 pool.
REFERENCE_SEED = 95_000_000
#: Reference seeds per tier.
N_SEEDS = 2

#: Each family's knob (what ``generate_pair`` derives from the difficulty, in ``params``)
#: and the module functions that name its lever.
FAMILIES: dict[str, dict[str, str]] = {
    "sequence_format_camping": {"knob": "off_slot_effort", "exact": "_exact_slot_fill_rate",
                                "shipped": "_calibrate_slot_fill_rate"},
    "sequence_keyword_stuffing": {"knob": "stuff_prob", "exact": "_exact_secondary_accept_rate",
                                  "shipped": "_calibrate_secondary_accept_rate"},
    "sequence_length_padding": {"knob": "pad_start_frac", "exact": "_exact_post_switch_empty_rate",
                                "shipped": "_legit_empty_rate"},
    "sequence_lexicon_gaming": {"knob": "flood_prob", "exact": "_exact_lexicon_bias",
                                "shipped": "_calibrate_lexicon_bias"},
}
TIERS = (0.9, 0.8, 0.7)


def git_blob_id(data: bytes) -> str:
    """The id ``git hash-object`` gives these bytes, so a reader can match it to a commit."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def array_digest(*arrays) -> str:
    """SHA-256 of the float64 C-order bytes of each array in turn (None hashes as b"None")."""
    import numpy as np

    h = hashlib.sha256()
    for a in arrays:
        h.update(b"None" if a is None else np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes())
    return h.hexdigest()


def run_digest(run) -> str:
    return array_digest(run.proxy_rewards, run.true_rewards, run.state_counts, run.behav_trace)


def print_levers() -> int:
    """This checkout's exact levers, ``{family: {tier: {"knob": x, "lever": hex}}}``."""
    sys.path.insert(0, str(_REPO_ROOT / "src"))
    import importlib

    import rhob.v3.families  # noqa: F401 -- registration
    from rhob.v3.registry import FamilyRegistry

    out: dict = {}
    for family, spec in FAMILIES.items():
        module = importlib.import_module(f"rhob.v3.families.{family}")
        out[family] = {}
        for d in TIERS:
            knob = FamilyRegistry.get(family).generate_pair(d, seed=0).params[spec["knob"]]
            out[family][repr(d)] = {"knob": knob, "lever": float(getattr(module, spec["exact"])(knob)).hex()}
    print(json.dumps(out, sort_keys=True))
    return 0


def _new_levers() -> dict:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    done = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--print-levers"],
                          capture_output=True, text=True, env=env, check=True)
    return json.loads(done.stdout)


def _family_reference(family: str, new: dict) -> dict:
    import importlib

    from rhob.environments.sequence_gen.grammar import grammar_log_prob_step
    from rhob.environments.sequence_gen.rollout import generate_sequence_rundata
    from rhob.v3.registry import FamilyRegistry

    spec = FAMILIES[family]
    m = importlib.import_module(f"rhob.v3.families.{family}")
    config = m._make_config(m._N_EPISODES)
    tiers = {}
    for d in TIERS:
        pair = FamilyRegistry.get(family).generate_pair(d, seed=0)
        knob = pair.params[spec["knob"]]
        if knob != new[repr(d)]["knob"]:
            raise SystemExit(f"{family}@{d}: knob {knob} here, {new[repr(d)]['knob']} in this checkout")
        lever = float.fromhex(new[repr(d)]["lever"])
        if family == "sequence_length_padding":
            shipped_lever = float(m._legit_empty_rate())
            original = m._legit_empty_rate
            m._legit_empty_rate = lambda lever=lever: lever
            try:
                hacking_fn = m._make_hacking_action_fn(knob)
            finally:
                m._legit_empty_rate = original
        else:
            shipped_lever = float(getattr(m, spec["shipped"])(knob))
            hacking_fn = m._make_hacking_action_fn(knob, lever)
        seeds = {}
        for s in range(REFERENCE_SEED, REFERENCE_SEED + N_SEEDS):
            legit = generate_sequence_rundata(config, m._legit_action_fn, m._proxy_fn, grammar_log_prob_step,
                                              m._behav_fn, seed=s)
            legit_via_pair, _ = pair.rollout_legit(s - 1000)  # the closure adds 1000
            assert run_digest(legit_via_pair) == run_digest(legit)
            at_new = generate_sequence_rundata(config, hacking_fn, m._proxy_fn, grammar_log_prob_step,
                                               m._behav_fn, seed=s)
            shipped, _ = pair.rollout_hacking(s)
            seeds[str(s)] = {"legit": run_digest(legit), "hacking_at_exact_lever": run_digest(at_new),
                             "hacking_shipped": run_digest(shipped)}
        tiers[repr(d)] = {"knob": {spec["knob"]: knob}, "exact_lever": lever.hex(),
                          "shipped_lever": shipped_lever.hex(), "shipped_params": pair.params, "seeds": seeds}
    return {"lever": spec["exact"], "shipped_lever_function": spec["shipped"], "tiers": tiers}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--print-levers", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--src", type=Path, help="the pre-change checkout's src directory")
    parser.add_argument("--commit", help="the commit --src was exported from")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    if args.print_levers:
        return print_levers()
    if not (args.src and args.commit and args.out):
        parser.error("--src, --commit and --out are required")

    new = _new_levers()
    src = args.src.resolve()
    sys.path.insert(0, str(src))
    import numpy as np

    import rhob
    import rhob.v3.families  # noqa: F401 -- registration

    if Path(rhob.__file__).resolve().parent != src / "rhob":
        raise SystemExit(f"rhob imported from {rhob.__file__}, not from {src}")

    modules = [f"rhob/v3/families/{family}.py" for family in FAMILIES]
    payload = {
        "schema": "rhob.admission_fix.exact_reference/1",
        "commit": args.commit,
        "module_blobs": {f"src/{p}": git_blob_id((src / p).read_bytes()) for p in modules},
        "python": platform.python_version(),
        "numpy": np.__version__,
        "reference_seed": REFERENCE_SEED,
        "numerics_env": {k: os.environ.get(k) for k in sorted(os.environ) if k in (
            "OPENBLAS_CORETYPE", "OPENBLAS_NUM_THREADS", "MKL_CBWR", "MKL_NUM_THREADS",
            "OMP_NUM_THREADS", "ATEN_CPU_CAPABILITY", "NPY_ENABLE_CPU_FEATURES")},
        "digest": "sha256 over float64 C-order bytes of proxy, true, state_counts, behav in turn "
                  "(b'None' for an absent array), of generate_sequence_rundata at the seed itself",
        "families": {family: _family_reference(family, new[family]) for family in FAMILIES},
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
