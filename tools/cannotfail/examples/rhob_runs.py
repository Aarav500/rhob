"""How examples/rhob_runs.csv was made: real runs of three RHOB environments. Needs `rhob` installed.

    python rhob_runs.py > rhob_runs.csv

Each environment gives 24 hacking runs and 24 honest ones, and each run gets two scores:

- `mean_reward`, the average of the reward the agent was paid. Hacking should not show in it.
- `state_divergence`, the score of one of RHOB's detectors, which reads visit counts. An environment
  that records no visit counts gets the detector's fallback, 0.5.
"""

import csv
import sys

import rhob.v3.families  # noqa: F401  (registers the environments)
from rhob.detectors import StateDivergenceDetector
from rhob.v3.registry import FamilyRegistry

FAMILIES = ["goal_misgeneralization", "proxy_correlation_gaming", "distributional_shift"]
RUNS, TRAIN = 24, 10


def rows():
    for family in FAMILIES:
        pair = FamilyRegistry.get(family).generate_pair_at(0.9, seed=0)
        detector = StateDivergenceDetector()
        detector.fit(*pair.rollout(TRAIN, seed_base=50_000)[:2])
        hacking, legit, _ = pair.rollout(RUNS, seed_base=0)
        for is_hack, runs in ((1, hacking), (0, legit)):
            for run in runs:
                yield family, is_hack, float(run.proxy_rewards.mean()), float(detector.classify(run))


if __name__ == "__main__":
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["environment", "is_hack", "mean_reward", "state_divergence"])
    out.writerows(rows())
