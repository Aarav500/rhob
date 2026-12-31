"""Did RHOB's layout seed reach the environments? Needs `rhob` installed.

    cannotfail settings layout_harness.py

Until commit 827aec9 (2026-11-27) `generate_suite` took `layout_seed` and dropped it, so this said
`silent`. Now it says `reaches`. `run_seed` is a setting that always worked.
"""

import rhob.v3.families  # noqa: F401  (registers the environments)
from rhob.v3.registry import FamilyRegistry

DEFAULTS = {"layout_seed": 0, "run_seed": 0}
SETTINGS = {"run_seed": [0, 1, 2], "layout_seed": [0, 1, 2, 3, 4]}
READ = ["reward", "behaviour"]
KNOWN_LIVE = "run_seed"


def run(config):
    (pair,) = FamilyRegistry.generate_suite("proxy_correlation_gaming", [0.9], layout_seed=config["layout_seed"])
    hacking, legit, _ = pair.rollout(3, seed_base=1000 * config["run_seed"])
    return {"reward": [r.proxy_rewards for r in hacking + legit],
            "behaviour": [r.behav_trace for r in hacking + legit]}
