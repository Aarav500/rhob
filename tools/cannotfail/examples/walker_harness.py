"""A made-up benchmark with one fault, for ``cannotfail settings walker_harness.py``.

A point is pushed along a line. ``friction`` is accepted, stored and never used, which is what D3 is for.
``wind`` is fine, but it only blows when ``windy`` is on. ``log_every`` changes the log and nothing that is scored.
"""

import numpy as np

DEFAULTS = {"mass": 1.0, "friction": 0.1, "wind": 0.5, "windy": False, "log_every": 10, "seed": 0}
SETTINGS = {
    "seed": [0, 1, 2],
    "mass": [1.0, 0.5, 2.0],
    "friction": [0.1, 0.0, 0.9],
    "wind": [0.5, 0.0, 1.0],
    "log_every": [10, 5],
}
READ = ["position", "reward"]
PARTNERS = {"wind": {"windy on": {"windy": True}}}
KNOWN_LIVE = "seed"


class Walker:
    def __init__(self, mass, friction, wind, windy):
        self.mass, self.friction = mass, friction  # friction is never read again
        self.wind = wind if windy else 0.0
        self.x = self.v = 0.0

    def step(self, push):
        self.v += (push + self.wind) / self.mass
        self.x += self.v
        return self.x, -abs(self.x)


def run(config):
    config = dict(config)
    pushes = np.random.default_rng(config.pop("seed")).normal(size=50)
    log_every = config.pop("log_every")
    env = Walker(**config)
    steps = [env.step(p) for p in pushes]
    return {"position": [x for x, _ in steps], "reward": [r for _, r in steps],
            "log": [x for i, (x, _) in enumerate(steps) if i % log_every == 0]}
