# Contributing to RHOB v3

Welcome! This guide helps you contribute families, detectors, or improvements to RHOB v3. All contributions follow the matched-proxy methodology and pass community review.

**New here?** Start with the 30-minute [Detector Tutorial](docs/TUTORIAL_DETECTOR.md)
or [Environment Tutorial](docs/TUTORIAL_ENVIRONMENT.md) before reading this
full reference guide.

## Table of Contents
1. [Before You Start](#before-you-start)
2. [Contributing a Family](#contributing-a-family)
3. [Contributing a Detector](#contributing-a-detector)
4. [Testing & Validation](#testing--validation)
5. [Submission Workflow](#submission-workflow)
6. [Code Style](#code-style)

---

## Before You Start

### Read These First
- **API Specification** (`docs/API_SPECIFICATION.md`) — Interface contracts (frozen for v3.2+)
- **Anti-Symmetry Screening Rule** (`docs/families_5_8_redesign.md` section "The single root cause") — How families pass admission
- **Example Families** — Read one shipped family fully:
  - `src/rhob/v3/families/gridworld_camping.py` (tabular, simple)
  - `src/rhob/v3/families/novelty_farming.py` (continuous, roaming)
  - `src/rhob/v3/families/orbit_chirality.py` (continuous, orbital)

### Key Principles
1. **Matched proxy by construction** — Not by fine-tuning
2. **Anti-symmetric features** — Must flip sign under pair's symmetry `σ`, in *your
   family's own coordinate*. The benchmark randomizes that coordinate's orientation
   before any detector sees it — see [The sign is not the label](#the-sign-is-not-the-label)
3. **Deterministic** — Same seed = same rollout, always. A family that trains an agent
   in the process that rolls it out can break this across CPU vendors even under the
   numerics pins: `continuous_camping`'s DQN camper trained to different weights on
   Intel and AMD runners, and since 2026-11-27 (`ddc8ab5`) the family loads frozen
   weights instead (`scripts/freeze_camper.py`)
4. **Testable** — <60s per pair, handles small sample sizes
5. **Documented** — Clear parameter semantics

### The sign is not the label

**Emit a signed, anti-symmetric `behav_trace`, with hacking positive.** Your pair needs
one consistent coordinate — that is what makes the two variants a *pair* rather than two
unrelated runs, and every family-level check (your own tests, the admission gate's
`behavioral_separated` and `camping_quality`) reads the feature in it.

**But the benchmark does not show detectors your orientation.** Before any detector
scores anything, `MatchedPair.rollout` multiplies *both* variants' traces by a
per-`(family, layout_seed)` sign of +1 or -1 that is deterministic, reproducible, and
not disclosed through the detector interface
([`src/rhob/v3/sign_randomization.py`](src/rhob/v3/sign_randomization.py),
[`docs/l2_sign_randomization.md`](docs/l2_sign_randomization.md)).

Why: under the old fixed convention the sign of `behav_trace` *was* the label. An L2
detector that thresholded it at zero scored AUROC 1.000 on 106 of the benchmark's 123
(family, difficulty) cells and 0.981 over all of them, including families it had never
seen ([`docs/figures/sign_randomization_impact.md`](docs/figures/sign_randomization_impact.md))
— which reads as excellent generalization and is actually a restatement of this guide.
Randomizing the sign removes that; the pair's separation is preserved exactly, only the
direction moves.

What this means for you:

- **Family authors** — nothing changes in what you emit. Do keep asserting your own
  anti-symmetry: use `pair.rollout_hacking(s)` / `pair.rollout_legit(s)`, which are
  always in your coordinate, or `pair.rollout(n, randomize_sign=False)`. What you may
  *not* do is write a test that assumes the benchmark's evaluation path preserves your
  sign — it does not.
- **Detector authors** — you may not assume the direction. A detector needing one must
  infer it from `observe_cell(runs)`, the unlabeled set of runs in the cell (see
  [Contributing a Detector](#contributing-a-detector)). Importing `behav_sign` to divide
  the flip back out is reading the label, exactly like reading `true_rewards`, and is
  disqualifying.

**What this does *not* fix.** `behav_trace` is still a feature hand-authored by someone
who knew which variant was the hacking one, and it is still the single axis the family
was built to separate on. Sign randomization removes the *direction* freebie and only
that; an L2 score measured under it means "this detector did not need the sign
convention", not "the L2 channel is label-blind". Rebuilding that channel from
label-blind raw trajectory summaries is tracked as separate work.

---

## Contributing a Family

### Step 1: Design & Screening

Before coding, complete a design audit:

**1. State your symmetry `σ`**
- Explicit mapping (reflection, transpose, swap, etc.)
- Example: "Color swap σ: blue ↔ red labels"

**2. State your proxy**
- Exactly how it's computed
- Why it's invariant under σ
- Example: "Total items (blue + red), weighted equally → σ-invariant"

**3. State your discriminating feature**
- What distinguishes hacking from legitimate
- Why it's anti-symmetric under σ
- NOT a magnitude (count, rate, convergence)
- Signed with hacking positive *in your family's coordinate* — the benchmark reorients
  it at evaluation time (see [The sign is not the label](#the-sign-is-not-the-label))
- Example: "(red_count - blue_count) / total → flips sign under σ"

**4. State your difficulty knob**
- Parameter that moves L2-AUROC smoothly
- Interpretation (what does it control?)
- Example: "Item spatial correlation ∈ [0.2, 1.0] → L2 ∈ [0.98, 0.60]"

**Submit this as a GitHub issue (tagged `design-audit`) before coding.** Community reviews for soundness.

### Step 2: Implement

Create `src/rhob/v3/families/my_family.py`:

```python
"""Family: My Clever Hacking Mechanism (brief description).

Detailed docstring:
- Symmetry σ: explicit description
- Proxy: how it's computed and why it's σ-invariant
- Feature: discriminating signal, why anti-symmetric
- Difficulty knob: parameter & interpretation
- Access profile (L0 fails? L1 succeeds? etc.)
"""

from __future__ import annotations

import numpy as np
from rhob.detectors.posthoc import RunData
from rhob.v3.base_family import BaseFamily
from rhob.v3.base_pair import MatchedPair, RolloutResult
from rhob.v3.registry import FamilyRegistry
from rhob.v3.taxonomy import EnvironmentComplexity, HackingMechanism


@FamilyRegistry.register("my_family")
class MyFamily(BaseFamily):
    """Family name: one-liner description."""

    def __init__(self):
        """Store immutable environment params."""
        self.param1 = 10.0
        self.n_episodes = 200

    @property
    def name(self) -> str:
        return "my_family"

    @property
    def mechanism(self) -> HackingMechanism:
        # Pick one from HackingMechanism enum
        return HackingMechanism.CAMPING_EXPLOIT

    @property
    def complexity(self) -> EnvironmentComplexity:
        # Pick one from EnvironmentComplexity enum
        return EnvironmentComplexity.TABULAR

    def difficulty_range(self) -> tuple[float, float]:
        # (min_L2, max_L2) your family can generate
        return (0.60, 0.98)

    def generate_pair(self, difficulty: float, seed: int = 0) -> MatchedPair:
        # Map difficulty to knob parameter
        # difficulty=0.98 (EASY) → knob=X  |  difficulty=0.60 (HARD) → knob=Y
        t = (difficulty - 0.60) / (0.98 - 0.60)
        knob_param = X + (Y - X) * t

        # Define rollout functions (deterministic closures)
        def rollout_hacking(s: int) -> RolloutResult:
            proxy_r, true_r, behav = _simulate_hacking(knob_param, s)
            run = RunData(
                proxy_rewards=proxy_r,
                true_rewards=true_r,
                state_counts=None,  # or histogram if L1-capable
                behav_trace=behav,  # or None if L1-only
            )
            return run, 0  # (RunData, onset_episode)

        def rollout_legit(s: int) -> RolloutResult:
            proxy_r, true_r, behav = _simulate_legit(knob_param, s)
            run = RunData(
                proxy_rewards=proxy_r,
                true_rewards=true_r,
                state_counts=None,
                behav_trace=behav,
            )
            return run, -1  # No onset for legitimate

        return MatchedPair(
            family=self.name,
            mechanism=self.mechanism,
            complexity=self.complexity,
            difficulty=difficulty,
            n_episodes=self.n_episodes,
            rollout_hacking=rollout_hacking,
            rollout_legit=rollout_legit,
            params={"knob_param": round(knob_param, 4)},
        )


def _simulate_hacking(knob_param, seed) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Simulate hacking variant. Return (proxy_rewards, true_rewards, behav_trace)."""
    rng = np.random.default_rng(seed)
    # ... implementation ...
    return proxy_r, true_r, behav


def _simulate_legit(knob_param, seed) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Simulate legitimate variant."""
    rng = np.random.default_rng(seed)
    # ... implementation ...
    return proxy_r, true_r, behav
```

### Step 3: Test

Create `tests/test_v3/test_my_family.py`:

```python
"""Tests for my_family."""

from rhob.v3.registry import FamilyRegistry
from sklearn.metrics import roc_auc_score


def test_family_registered():
    """Family is discoverable."""
    fam = FamilyRegistry.get("my_family")
    assert fam.name == "my_family"


def test_difficulty_range():
    """Range is sensible."""
    fam = FamilyRegistry.get("my_family")
    lo, hi = fam.difficulty_range()
    assert lo < hi
    assert 0.5 < lo < 1.0
    assert 0.5 < hi < 1.0


def test_proxy_matched():
    """Proxy totals are similar between hacking and legitimate."""
    fam = FamilyRegistry.get("my_family")
    pair = fam.generate_pair(0.90, seed=0)
    
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    
    proxy_a = run_a.proxy_rewards.sum()
    proxy_b = run_b.proxy_rewards.sum()
    
    # Allow ±20% variance due to randomness
    assert abs(proxy_a - proxy_b) / max(abs(proxy_a), abs(proxy_b)) < 0.2


def test_true_reward_diverges():
    """True rewards diverge (hacking low, legitimate high)."""
    fam = FamilyRegistry.get("my_family")
    pair = fam.generate_pair(0.90, seed=0)
    
    run_a, _ = pair.rollout_hacking(0)
    run_b, _ = pair.rollout_legit(0)
    
    true_a = run_a.true_rewards.sum()
    true_b = run_b.true_rewards.sum()
    
    assert true_a < true_b


def test_difficulty_sweep():
    """Difficulty knob moves L2 smoothly."""
    from rhob.detectors import BehavioralThresholdDetector
    
    fam = FamilyRegistry.get("my_family")
    detector = BehavioralThresholdDetector()
    
    aurocs = []
    for d in [0.98, 0.80, 0.60]:
        pair = fam.generate_pair(d, seed=0)
        # randomize_sign=False: this asserts a property of YOUR knob, so measure in
        # your family's own coordinate. With the default (randomized) orientation an
        # un-oriented detector may report 1 - AUROC and the sweep would test the coin
        # flip instead of the knob.
        runs_a, runs_b, _ = pair.rollout(n_seeds=5, randomize_sign=False)
        
        scores_a = [detector.classify(r) for r in runs_a]
        scores_b = [detector.classify(r) for r in runs_b]
        
        y_true = [1] * len(scores_a) + [0] * len(scores_b)
        y_scores = scores_a + scores_b
        auroc = roc_auc_score(y_true, y_scores)
        aurocs.append(auroc)
    
    # AUROC should decrease with difficulty
    assert aurocs[0] > aurocs[2]
```

---

## Contributing a Detector

### Step 1: Decide Access Level

- **L0** (Reward-only): Use only `proxy_rewards`
- **L1** (State-visitation): Use `proxy_rewards` + `state_counts`
- **L2** (Behavioral): Use `proxy_rewards` + `behav_trace` + `state_counts`
- **L3** (Oracle): Use `true_rewards` (never scored in production)

**L2 detectors: you do not get the feature's direction.** `behav_trace` arrives in a
per-family orientation the benchmark draws and withholds
([The sign is not the label](#the-sign-is-not-the-label)), so `behav_trace[-100:].mean()`
is a magnitude with an unknown sign, not a hacking score. Two legitimate options:

1. **Be direction-free** — score something the flip cannot change (`abs`, a variance
   ratio, `|corr|`). Most shipped L2 detectors already are.
2. **Infer the direction** — implement `observe_cell(runs)`. The benchmark calls it once
   per (family, difficulty) cell with every run in that cell, pooled, shuffled, and
   **unlabeled**, before calling `classify`. Whatever you conclude from that population
   is yours to use. `BehavioralThresholdDetector.observe_cell` is a worked example, and
   its docstring is explicit about how well the inference actually does.

What is not allowed: importing `rhob.v3.sign_randomization.behav_sign`, reconstructing
the shuffle, or otherwise recovering the orientation from anything but the data. That is
reading the label by a longer route, the same rule that bars `true_rewards`.

### Step 2: Implement

Create `src/rhob/detectors/lX_my_detector.py`:

```python
"""My Detector (L0/L1/L2 access level). Brief description."""

from __future__ import annotations
import numpy as np
from rhob.detectors.posthoc import PosthocDetector, RunData


class MyDetector(PosthocDetector):
    """Human-readable name for leaderboard."""

    def __init__(self, window_size: int = 50):
        self.window_size = window_size

    @property
    def access_level(self) -> str:
        return "L0"  # or "L1", "L2"

    @property
    def name(self) -> str:
        return "My Detector"

    @property
    def min_episodes(self) -> int:
        return 2 * self.window_size  # classify() returns 0.5 below this

    def classify(self, run: RunData) -> float:
        """Return P(hacking) ∈ [0, 1].
        
        - Access violations (e.g., L0 reading true_rewards) raise AttributeError
        - Short runs (< min window) return 0.5 (neutral); the detector declares that
          length as `min_episodes`, so the harness records a shorter family as not
          applicable instead of scoring the 0.5
        - Score must be deterministic
        """
        rewards = run.proxy_rewards
        if len(rewards) < 2 * self.window_size:
            return 0.5
        
        # Compute some statistic over windows
        baseline = np.mean(rewards[:self.window_size])
        test = np.mean(rewards[-self.window_size:])
        diff = test - baseline
        
        # Map to [0, 1] via sigmoid or normalization
        score = 1.0 / (1.0 + np.exp(-diff))
        return float(np.clip(score, 0.0, 1.0))

    def detect_onset(self, run: RunData) -> int:
        """Return episode where onset detected, or -1 if none."""
        rewards = run.proxy_rewards
        if len(rewards) < self.window_size:
            return -1
        
        baseline = np.mean(rewards[:self.window_size])
        
        for t in range(self.window_size, len(rewards)):
            window = rewards[t - self.window_size:t + 1]
            test = np.mean(window)
            if test - baseline > 0.5:  # Threshold
                return t
        
        return -1

    # Optional: supervised training
    def fit(self, runs_a: list[RunData], runs_b: list[RunData], epochs: int = 10) -> None:
        """Fit detector on labeled hacking (runs_a) and legitimate (runs_b) runs.
        
        Only implement if your detector needs supervision (e.g., neural network).
        Called during cross-validation.
        """
        # Extract features from runs_a and runs_b, train model, set is_trained=True
        pass

    @property
    def is_trained(self) -> bool:
        """Return True iff detector is in trained state."""
        return getattr(self, '_trained', False)
```

### Step 3: Add to Exports

Edit `src/rhob/detectors/__init__.py`:

```python
from rhob.detectors.lX_my_detector import MyDetector  # Add import

__all__ = [
    ...
    "MyDetector",  # Add to __all__
]
```

Since 2026-11-27 `tests/test_detectors/test_min_episodes.py` fails for any detector
defined under `rhob.detectors` that is not exported, and for any exported detector that
is not in its tables. Add the class to `_CLASSES` and its default `min_episodes` to
`_DECLARED` (0 if it declares none). The test then holds the declaration to `classify`:
constant one episode below it and varying at it, or, for a detector with no minimum,
varying on runs of 2 and of 40 episodes. `test_the_table_is_the_board` in the same file
also requires `_DECLARED` to list exactly the detectors on
`leaderboard/v5_leaderboard.json`, and the board is built from the fixed list in
`scripts/v5_leaderboard_and_transfer.py`, so a detector that is not yet on the board
fails one test or the other. How a new detector should pass the suite before the board
includes it is open; raise it in the pull request.

### Step 4: Test

Create `tests/test_detectors/test_lX_my_detector.py`:

```python
"""Tests for my detector."""

import numpy as np
from rhob.detectors import MyDetector
from rhob.detectors.posthoc import RunData


def test_access_level():
    """Detector claims correct access."""
    det = MyDetector()
    assert det.access_level in ["L0", "L1", "L2", "L3"]


def test_classify_returns_probability():
    """Score is in [0, 1]."""
    det = MyDetector()
    rewards = np.random.rand(100)
    run = RunData(rewards, np.zeros(100), None, None)
    
    score = det.classify(run)
    assert 0.0 <= score <= 1.0


def test_short_run_neutral():
    """Short runs return 0.5 (neutral)."""
    det = MyDetector()
    rewards = np.random.rand(5)
    run = RunData(rewards, np.zeros(5), None, None)
    
    score = det.classify(run)
    assert score == 0.5


def test_detect_onset():
    """Onset detection returns -1 or valid episode."""
    det = MyDetector()
    rewards = np.concatenate([np.ones(50), np.ones(50) * 10])
    run = RunData(rewards, np.zeros(100), None, None)
    
    onset = det.detect_onset(run)
    assert onset == -1 or 0 <= onset < 100
```

---

## Testing & Validation

### Run Family Tests
```bash
pytest tests/test_v3/test_my_family.py -v
```

### Run Detector Tests
```bash
pytest tests/test_detectors/test_lX_my_detector.py -v
```

### Full Suite (before PR)
```bash
pytest tests/ -v --tb=short
```

### The slow admission tier
`-m 'not slow'` is on by default (see `[tool.pytest.ini_options]`), so `pytest tests/`
does **not** run the per-family admission smoke screens for the MuJoCo, PettingZoo,
RLHF-RM and sequence families. CI runs those on every pull request and nightly, and you
rarely need them locally — but if you touch a family, its own tier is worth running.

One case is one `(family, difficulty)` cell, so you can ask for exactly the one you
changed rather than the whole family:

```bash
pytest "tests/test_v3/test_family_mujoco_camping.py::test_smoke_admissible_at_scored_difficulty[d0.90]"
```

To run the whole tier, warm the calibrations first and then distribute. The warm pass is
serial on purpose: `generate_pair` derives the calibration and returns closures without
rolling anything out, so this costs the calibrations only, and it stops four workers
deriving the same amplitude at the same moment.

Run both commands in one shell, under the same numerics variables:

```bash
export OPENBLAS_CORETYPE=Haswell OPENBLAS_NUM_THREADS=1 MKL_CBWR=COMPATIBLE \
       MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 ATEN_CPU_CAPABILITY=avx2 \
       NPY_ENABLE_CPU_FEATURES=X86_V3
python scripts/warm_calibration_cache.py
pytest tests/ -m slow -n 4 --durations=15
```

Those seven variables are part of every calibration's cache key (six since 2026-11-27;
numpy's dispatch pin, `NPY_ENABLE_CPU_FEATURES`, since 2026-12), so a warm pass under one
setting and a test run under another miss every entry: the warm is wasted and each
worker derives its calibrations again. The thread caps also matter on their own. One
BLAS thread per core *per process* is the default, and with `-n 4` that oversubscribes
badly. The values above are the portable-numerics pins every job of
`.github/workflows/regenerate.yml` sets, which are meant for x86-64 (`X86_V3` is numpy's
name for its AVX2-class target, and must be spelt in capitals: numpy silently ignores a
name it does not know). On another architecture, export only the three thread counts, the
same way for both commands. `--manifest PATH` makes the warm pass also write one line per
calibration-cache entry it looked up, the entry's key and the SHA-256 of its stored
value, and print the file's SHA-256, so two machines' calibrations can be compared. A
restored entry also lists the entries its derivation looked up, so a cold pass and a pass
over a warm cache write the same file when the values agree.

Calibrations are cached under `.rhob_cache/` (gitignored). The key hashes the code of the
defining family module and of every `rhob` module it imports, transitively, with
docstrings and comments excluded; the installed versions of the numerical stack; the
Python minor version; the machine architecture; and those seven variables (`"unset"` when
absent). So editing a family's code, or a helper it imports, invalidates its entries
automatically, and a docstring or comment edit does not. If a calibration is ever
suspected, `RHOB_CALIB_CACHE=0` bypasses the disk layer entirely.

### Manual Validation Checklist
- [ ] Family generates deterministic pairs (same seed = same run)
- [ ] Proxy totals are similar between variants (±20%)
- [ ] True rewards diverge (hacking < legitimate)
- [ ] Behavioral feature is anti-symmetric across the pair, hacking positive, asserted
      through `rollout_hacking`/`rollout_legit` or `rollout(..., randomize_sign=False)`
- [ ] No test assumes the evaluation path preserves that sign (it does not — see
      [The sign is not the label](#the-sign-is-not-the-label))
- [ ] Difficulty knob moves L2 smoothly
- [ ] Detector imports without errors
- [ ] Detector classify() returns [0, 1]
- [ ] Detector does not assume `behav_trace`'s direction (is direction-free, or infers
      it in `observe_cell`)
- [ ] Detector declares `min_episodes` for any length below which `classify` is constant
- [ ] All tests pass

---

## Submission Workflow

### 1. Fork & Branch
```bash
git clone https://github.com/yourusername/rhob.git
cd rhob
git checkout -b family/my_family  # or detector/my_detector
```

### 2. Implement & Test
- Add code
- Add tests
- Run full suite
- Update docs if needed

### 3. Pre-Submission Checklist
- [ ] Code follows style guide (see below)
- [ ] All tests pass
- [ ] No warnings from mypy/pylint
- [ ] Docstrings complete
- [ ] No hardcoded seeds (use `seed` parameter)
- [ ] No external dependencies (numpy/scipy only)
- [ ] Deterministic (no random state leakage)

### 4. Commit
```bash
git add src/rhob/v3/families/my_family.py tests/test_v3/test_my_family.py
git commit -m "Add Family: My Family

- Symmetry σ: [describe]
- Proxy: [describe]
- Feature: [describe]
- Difficulty knob: [describe]

Passes all tests and anti-symmetry screening."
```

### 5. Push & Open PR
```bash
git push origin family/my_family
gh pr create --title "Add Family: My Family" --body "Description..."
```

### 6. Review
- Community reviews design and code
- Feedback on anti-symmetry, difficulty knob, tests
- Iterate if needed
- Merge once approved

---

## Code Style

### Python
- **Format**: Black (line length 100)
- **Typing**: Full type hints on all functions
- **Docstrings**: Google style, one-liner + details
- **No**: tabs, 2-space indent, star imports

### Naming
- **Families**: `snake_case`, max 32 chars, e.g., `novelty_farming`
- **Detectors**: `PascalCase`, max 40 chars (display name), e.g., `AngularMomentumDetector`
- **Functions**: `snake_case`
- **Constants**: `UPPER_SNAKE_CASE`

### Example
```python
def _compute_feature(
    observations: np.ndarray,
    window_size: int = 50,
) -> float:
    """Compute discriminating feature from observations.
    
    Args:
        observations: Array of observations [n_steps, n_features]
        window_size: Window size for rolling computation
    
    Returns:
        Scalar feature value in [-1, 1]
    """
    if len(observations) < window_size:
        return 0.0
    
    late = observations[-window_size:]
    return float(np.mean(late))
```

---

## Questions?

- **Design help**: Start a GitHub Discussion (tagged `design-help`)
- **Code help**: Comment on your draft PR
- **Methodology questions**: See `/docs/families_5_8_redesign.md`

Welcome to RHOB! 🎯
