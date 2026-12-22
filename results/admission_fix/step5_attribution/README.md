# Step (5): the Reward MLP attribution

Section 6 rule 9 of docs/ADMISSION_FIX_PREREG.md: Reward MLP's figures moved for two reasons
in one source state, the float64 fit (step 2) and the family changes in C\*. Step (5) separates
them by scoring the shipped float32 detector and the new fit on the same C\* transfer rollouts.
This is attribution only and decides nothing. Section 13's step-(5) entry gives the figures.

- `diag_probe.py` is the probe of CI run 47503007476 (the `diag-reward-mlp.yml` workflow as of
  `2d5e283`), taken out of the workflow file with two changes. Its `eval current` path imports
  `RewardMLPDetector` from `shipped_l0_reward_mlp.py`, and its `eval proposed` path imports it
  from the repository's `src/rhob/detectors/l0_reward_mlp.py`, which at C\* is the float64 fit.
  Each child also writes its own numerics block (`out["numerics"]`). Its docstring is the
  workflow's and still names the file the workflow wrote out for the proposed fit.
- `shipped_l0_reward_mlp.py` is `src/rhob/detectors/l0_reward_mlp.py` as of `cc57926^`, the
  float32 detector the published figures before step (5) came from, byte for byte.
- `attrib5.py` runs the probe's `dump()` of the transfer rollouts, then `eval current 5` and
  `eval proposed 5`, each in a fresh process under the seven pins, and writes `attrib5.json`.
- `attrib5.json` is that run's record: the parent's and each child's CPU and numerics, the
  package versions, the rollouts' digest, and per trial the transfer AUROC, the fit time and
  digests of the scores and weights.

It ran on 2026-12-19 from 05:26:58 to 05:28:20 UTC, from a worktree at C\* (`1636aa9`) with
these four files beside it, on an Intel Xeon Platinum 8488C under Ubuntu 24.04, with CPython
3.12.3 and the CI lock: `python attrib5.py attrib5.json`, exit 0. The CI lint does not cover
this folder, and the probe is kept as it ran.
