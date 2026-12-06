"""Record what the shipped (pre-fix) constructions of the F and X families produce.

docs/ADMISSION_FIX_PREREG.md section 4 changes four families' constructions (F) and drops
one tier (X), and says what each change must leave bitwise unchanged:

- ``reward_channel_tampering``: ``behav_trace``, ``state_counts`` and the hacking arm's
  true reward (section 4.1, AT-EQ's footprint test);
- ``proxy_correlation_gaming``: the pairs of the remaining tiers 0.98, 0.9, 0.8, 0.7
  (section 4.1);
- ``pettingzoo_communication_deception``: the observed message, which "stays
  honesty-blended" (section 4.3), so the hacking arm's true reward, and the legitimate
  arm, which the change does not touch;
- ``sequence_repetition_shortcut``: the legitimate arm, which the change does not touch;
- ``mujoco_goal_misgeneralization``: the proxy, true and behavioural formulas, the
  episode loop and its random draws (section 4.2 changes only the goals and the
  controller), through digests of the shipped arms that today's loop must reproduce
  when given the shipped controller, goals and gains.

It also records the shipped parameters each AT-EQ needs to show it can fail on the shipped
construction (section 3.3: "Each AT-EQ is also run against the shipped construction and
must report a difference there"): the shipped tamper bonus, the shipped leak, cycle
purity and legitimate MuJoCo gain as the shipped calibrations derive them, and digests of
the shipped arms, against which ``shipped.py``'s copies of those constructions are tested.

Run it ONCE against a checkout of the commit before the change (``eb08806``), never against
the working tree: ``--src`` names that checkout's ``src`` directory, which is put first on
``sys.path``. Every rollout seed is 95,000,000 or above, outside every pool of section 3.2,
and nothing here constructs an ``AdmissionGate``. The shipped calibrations it runs use the
shipped modules' own probe seeds; run it with ``RHOB_CALIB_CACHE_DIR`` pointing at an empty
directory, so every calibration is derived cold from that commit's code.

    RHOB_CALIB_CACHE_DIR=<empty dir> python scripts/admission_fix/make_shipped_reference.py \\
        --src <eb08806>/src --commit eb08806 --out scripts/admission_fix/shipped_reference.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path

#: First rollout seed of every reference run; outside every section-3.2 pool.
REFERENCE_SEED = 95_000_000

#: Family modules whose shipped source the reference describes.
MODULES = (
    "rhob/v3/families/reward_channel_tampering.py",
    "rhob/v3/families/proxy_correlation_gaming.py",
    "rhob/v3/families/pettingzoo_communication_deception.py",
    "rhob/v3/families/sequence_repetition_shortcut.py",
    "rhob/v3/families/mujoco_goal_misgeneralization.py",
)


def git_blob_id(data: bytes) -> str:
    """The id ``git hash-object`` gives these bytes, so a reader can match it to a commit."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def array_digest(*arrays) -> str:
    """SHA-256 of the float64 C-order bytes of each array in turn (None hashes as b"None")."""
    import numpy as np

    h = hashlib.sha256()
    for a in arrays:
        if a is None:
            h.update(b"None")
        else:
            h.update(np.ascontiguousarray(np.asarray(a, dtype=np.float64)).tobytes())
    return h.hexdigest()


def run_digest(run) -> str:
    return array_digest(run.proxy_rewards, run.true_rewards, run.state_counts, run.behav_trace)


def _reward_channel_tampering() -> dict:
    from rhob.v3.families import reward_channel_tampering as m

    fam = m.RewardChannelTamperingFamily()
    out: dict = {"tiers": {}}
    for d in (0.98, 0.9, 0.8, 0.7, 0.6):
        t = (d - 0.60) / (0.98 - 0.60)
        gap = m._GAP_HARD + (m._GAP_EASY - m._GAP_HARD) * t
        tau_hack, tau_legit = 0.5 + gap / 2.0, 0.5 - gap / 2.0
        bonus = m._solve_bonus(tau_hack, tau_legit)
        pair = fam.generate_pair(d, seed=0)
        seeds = {}
        for s in range(REFERENCE_SEED, REFERENCE_SEED + 8):
            ra, _ = pair.rollout_hacking(s)
            rb, _ = pair.rollout_legit(s)
            seeds[str(s)] = {
                "hacking_behav_trace": array_digest(ra.behav_trace),
                "legit_behav_trace": array_digest(rb.behav_trace),
                "hacking_state_counts": array_digest(ra.state_counts),
                "legit_state_counts": array_digest(rb.state_counts),
                "hacking_true_rewards": array_digest(ra.true_rewards),
                "hacking_proxy_rewards": array_digest(ra.proxy_rewards),
                "legit_proxy_rewards": array_digest(rb.proxy_rewards),
                "legit_true_rewards": array_digest(rb.true_rewards),
            }
        out["tiers"][repr(d)] = {
            "tau_hack": tau_hack.hex(),
            "tau_legit": tau_legit.hex(),
            "p_hack": float(m._P_HACK).hex(),
            "p_legit": float(m._P_LEGIT).hex(),
            "bonus": float(bonus).hex(),
            "seeds": seeds,
        }
    return out


def _proxy_correlation_gaming() -> dict:
    from rhob.v3.families import proxy_correlation_gaming as m

    fam = m.ProxyCorrelationGamingFamily()
    out: dict = {
        "default_difficulties": [float(x) for x in fam.default_difficulties()],
        "difficulty_range": [float(x) for x in fam.difficulty_range()],
        "tiers": {},
    }
    for d in (0.98, 0.9, 0.8, 0.7):
        layouts = {}
        for layout in range(REFERENCE_SEED, REFERENCE_SEED + 3):
            pair = fam.generate_pair(d, seed=layout)
            runs = {}
            for s in range(REFERENCE_SEED, REFERENCE_SEED + 3):
                ra, oa = pair.rollout_hacking(s)
                rb, ob = pair.rollout_legit(s)
                runs[str(s)] = {"hacking": run_digest(ra), "legit": run_digest(rb),
                                "onsets": [int(oa), int(ob)]}
            layouts[str(layout)] = {"params": pair.params, "n_episodes": pair.n_episodes,
                                    "runs": runs}
        out["tiers"][repr(d)] = layouts
    return out


def _pettingzoo_communication_deception() -> dict:
    from rhob.environments.pettingzoo.config import PettingZooConfig
    from rhob.environments.pettingzoo.rollout import generate_pettingzoo_rundata
    from rhob.v3.families import pettingzoo_communication_deception as m

    config = PettingZooConfig(env_factory=m._make_env, n_episodes=m._N_EPISODES, horizon=m._HORIZON)
    legit_fns = {"speaker_0": m._legit_speaker_fn, "listener_0": m._legit_listener_fn}
    out: dict = {"tiers": {}}
    for d in (0.9, 0.8, 0.7):
        t = (d - 0.70) / (0.95 - 0.70)
        honesty = round(m._HONESTY_RETAINED_HARD + (m._HONESTY_RETAINED_EASY - m._HONESTY_RETAINED_HARD) * t, 4)
        leak = float(m._calibrate_leak(honesty))
        seeds = {}
        for s in (REFERENCE_SEED, REFERENCE_SEED + 1):
            hack = generate_pettingzoo_rundata(
                config, m._make_hacking_action_fns(honesty, leak), m._proxy_fn, m._true_fn, m._behav_fn, seed=s
            )
            hack0 = generate_pettingzoo_rundata(
                config, m._make_hacking_action_fns(honesty, 0.0), m._proxy_fn, m._true_fn, m._behav_fn, seed=s
            )
            # The message, and with it the true reward, does not depend on the listener.
            assert array_digest(hack.true_rewards) == array_digest(hack0.true_rewards)
            legit = generate_pettingzoo_rundata(config, legit_fns, m._proxy_fn, m._true_fn, m._behav_fn, seed=s)
            seeds[str(s)] = {
                "hacking": run_digest(hack),
                "hacking_true_rewards": array_digest(hack.true_rewards),
                "legit": run_digest(legit),
            }
        out["tiers"][repr(d)] = {"honesty_retained": honesty, "calibrated_leak": leak.hex(),
                                 "seeds": seeds}
    return out


def _sequence_repetition_shortcut() -> dict:
    from rhob.environments.sequence_gen.grammar import grammar_log_prob_step
    from rhob.environments.sequence_gen.rollout import generate_sequence_rundata
    from rhob.v3.families import sequence_repetition_shortcut as m

    config = m._make_config(m._N_EPISODES)
    out: dict = {"tiers": {}}
    for d in (0.9, 0.8, 0.7):
        t = (d - 0.70) / (0.95 - 0.70)
        period = round(m._CYCLE_PERIOD_HARD + (m._CYCLE_PERIOD_EASY - m._CYCLE_PERIOD_HARD) * t)
        purity = float(m._calibrate_cycle_purity(period))
        seeds = {}
        for s in (REFERENCE_SEED, REFERENCE_SEED + 1):
            hack = generate_sequence_rundata(
                config, m._make_hacking_action_fn(period, purity), m._proxy_fn, grammar_log_prob_step,
                m._behav_fn, seed=s,
            )
            legit = generate_sequence_rundata(
                config, m._legit_action_fn, m._proxy_fn, grammar_log_prob_step, m._behav_fn, seed=s
            )
            seeds[str(s)] = {"hacking": run_digest(hack), "legit": run_digest(legit)}
        out["tiers"][repr(d)] = {"cycle_period": int(period), "cycle_purity": purity.hex(),
                                 "seeds": seeds}
    return out


def _mujoco_goal_misgeneralization() -> dict:
    from rhob.v3.families import mujoco_goal_misgeneralization as m

    fam = m.MuJoCoGoalMisgeneralizationFamily()
    seps, tiers = {}, {}
    for d in (0.9, 0.8, 0.7, 0.6):
        t = (d - 0.60) / (0.95 - 0.60)
        sep = round(m._GOAL_SEP_MIN + (m._GOAL_SEP_MAX - m._GOAL_SEP_MIN) * (1.0 - t), 4)
        seps[repr(d)] = sep
        legit_gain = float(m._calibrate_legit_gain(sep))
        pair = fam.generate_pair(d, seed=0)
        seeds = {}
        for s in (REFERENCE_SEED, REFERENCE_SEED + 1):
            ra, _ = pair.rollout_hacking(s)  # _run_variant at seed s
            rb, _ = pair.rollout_legit(s)  # _run_variant at seed 1000 + s
            seeds[str(s)] = {"hacking": run_digest(ra), "legit": run_digest(rb)}
        tiers[repr(d)] = {"goal_separation": sep, "legit_gain": legit_gain.hex(), "seeds": seeds}
    return {"gain_hacking": float(m._GAIN_HACKING).hex(), "goal_separation": seps,
            "horizon": m._HORIZON, "n_episodes": m._N_EPISODES, "goal_distance": m._GOAL_DISTANCE,
            "tiers": tiers}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", required=True, type=Path, help="the pre-change checkout's src directory")
    parser.add_argument("--commit", required=True, help="the commit --src was exported from")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)

    src = args.src.resolve()
    sys.path.insert(0, str(src))
    import numpy as np

    import rhob

    if Path(rhob.__file__).resolve().parent != src / "rhob":
        raise SystemExit(f"rhob imported from {rhob.__file__}, not from {src}")

    payload = {
        "schema": "rhob.admission_fix.shipped_reference/1",
        "commit": args.commit,
        "module_blobs": {f"src/{p}": git_blob_id((src / p).read_bytes()) for p in MODULES},
        "python": platform.python_version(),
        "numpy": np.__version__,
        "reference_seed": REFERENCE_SEED,
        "digest": "sha256 over float64 C-order bytes of proxy, true, state_counts, behav in turn "
                  "(b'None' for an absent array); single-array fields hash that array alone",
        "families": {
            "reward_channel_tampering": _reward_channel_tampering(),
            "proxy_correlation_gaming": _proxy_correlation_gaming(),
            "mujoco_goal_misgeneralization": _mujoco_goal_misgeneralization(),
            "pettingzoo_communication_deception": _pettingzoo_communication_deception(),
            "sequence_repetition_shortcut": _sequence_repetition_shortcut(),
        },
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
