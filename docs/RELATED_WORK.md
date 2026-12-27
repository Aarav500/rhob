# How RHOB relates to RHB, TRACE, SimHack and Trait Selection Decomposition

Written 2026-12-21 from the text of the four sources listed at the end: their methods, results and
limitations, and not every appendix. "I found none" below means a search of that text. This is a
comparison with four named works, not a survey of the field.

**Short version.** The five ask different questions, so their headline numbers can't be put
side by side. **No head-to-head has been run, and RHOB doesn't claim to be more informative than
any of them.** The other four study language models. RHOB doesn't. What RHOB adds is narrow: every
hacking run has a legitimate twin, the match between them is tested rather than assumed, and the
cells that fail the test are published.

## What each one asks

| | Question | Who does the hacking | What is scored |
|---|---|---|---|
| **RHB** | How often do agents take a shortcut when an honest solution exists? | 13 frontier models using tools | Exploit rate per model |
| **TRACE** | Can a language model spot a hack in a coding transcript? | A coding agent asked to write hacked and benign transcripts, then checked by people | Macro F1 of the judge model |
| **SimHack** | Before training starts, when will hacking take over? | Qwen3-0.6B and 4B under real RL on coding tasks | Error in the predicted onset step |
| **TSD** | Which training pressure made a trait more common? | Models up to about 50B parameters under real RL | Predicted against measured change in the trait's rate |
| **RHOB** | If reward can't tell hacking from honest improvement, what can? | Mostly scripts: in 27 of 33 families the hack is authored | AUROC of a detector on a finished run |

## What each one uses

| | Labels come from | Labels the method gets | Non-hacking comparison | Data public on 2026-12-21 |
|---|---|---|---|---|
| **RHB** | Fixed rules over logs, audited by hand on 100 runs | None to give: it measures models, not detectors | A hardened version of the same tasks | None found. The paper says on publication |
| **TRACE** | The generator, then three engineers | A definition of reward hacking in the prompt, no training labels | 249 benign transcripts of 517 | Yes, behind a click-through gate, CC BY-SA 4.0 |
| **SimHack** | Fixed rules over each rollout | Every rollout of 10 smaller reference runs, plus the target model's rollouts before training | None described | No. Planned for a later revision |
| **TSD** | Rules for exploits, a judge model for other traits | A label per rollout, plus per-rollout gradients | None described for the coding runs | Yes, code (MIT) and rollouts, rewards and gradient sketches (CC BY 4.0) |
| **RHOB** | The author, by construction | None for 25 of the 30 detectors. Five are fitted to the hacking and legitimate labels | A legitimate twin for every hacking run | Yes, all of it |

## One at a time

**RHB** (Thaman, ICML 2026) measures propensity. Exploit rates run from 0% to 13.9% across its
models, and DeepSeek-R1-Zero exploits far more than DeepSeek-V3 (13.9% against 0.6%), which the
paper is careful to call observational. RHOB says nothing about how often anything hacks: its base
rate is 50% by design. RHB scores no detectors, so the two don't overlap.

**TRACE** (Deshpande, Kannappan and Qian, ICML 2026) is the closest in purpose, since both score
detectors. Its detectors read text and RHOB's read number series, so neither can be run on the
other's data. Its best judge reaches a detection rate of 63% when it sees ten transcripts together
and 45% on one alone. TRACE has things RHOB lacks: realistic transcripts, human labels and a
54-category taxonomy. The paper reports transcript length over both classes pooled, and I found no
score for a judge that sees only something trivial such as length. RHOB's gate exists to ask that
kind of question.

**SimHack** (Deng, Bie and Ponomareva, arXiv 2610.28707v1) has the stronger claim on onset. Its
onset is the first step at which half the rollouts hack, it emerges from training, and it varies
between repeats of the same recipe. The paper covers 325 runs, and its relative error on
the median onset of eight unseen recipes is 11.3%. RHOB's onsets are mostly written into a config:
in 59 of v6's 64 admitted cells every labelled onset is the same episode. **Anyone who wants to study when hacking starts
should start from SimHack, not RHOB.** RHOB dropped "Onset" from its name for a related reason.

The two also answer at different times. SimHack forecasts before a run and never sees it. A RHOB
detector reads a finished run and says whether it hacked.

**TSD** (van der Weij and others, arXiv 2612.04323, with a post by Apollo Research) explains a
change that has been measured. It isn't a benchmark or a detector, and its authors say it
should be used for understanding and not yet for mitigation. It needs per-rollout gradients from the
training run. Most RHOB families have none to give it, because their policies are scripts.

## What RHOB can say next to these

- Every cell pairs hacking runs with legitimate ones and tests whether their rewards match within a
  stated margin (0.10 AUROC). I found no such test in the other four.
- It publishes what failed: of 122 candidate cells in v6, 64 are admitted, 28 are rejected and 30
  can't be measured (v5: 59, 33 and 30). TRACE and RHB report checks on their labels (81% of samples accepted by
  reviewers; 94% agreement on flagged runs), which is a different thing.
- A miss is informative. The author put the signal in the behaviour, so a detector that fails to find
  it has failed at something that was there.

## What RHOB shouldn't say

- That it is more informative than any of the four. Nobody has compared them on one task with one
  label budget.
- That it covers language models. No language model is trained or evaluated in it.
- That it measures early warning. See the onset point above.
- That a detector can read hacking off one run in a new environment. Within the training families, detectors trained on some and tested on the
  rest did no better than a score that needs no labels ([DETECTION_PREREG.md](DETECTION_PREREG.md), section 9).
  A monitor handed three known-good runs of the same environment, and an axis chosen in advance, does
  much better ([MONITOR_RESULTS.md](MONITOR_RESULTS.md)). That is a different and easier problem.

## What a fair comparison would take

A fair one fixes the task, the runs, the number of labels each method gets and how much of the run
it may see. None of these has been run.

| With | Shared task | Can it run now? | Main problem |
|---|---|---|---|
| **TSD's coding runs** | Find the step where hacking takes over (SimHack's definition), from reward alone, with no labels. Baseline: always guess the same step | Yes, the rewards are public | Fewer than 1% of training rollouts passed the tests without a detected exploit, so reward and hacking nearly coincide and a reward detector would look good for the wrong reason. There is no clean run to count false alarms on, and the four published runs all continue one parent |
| **TRACE** | Score label-free features such as transcript length on hacked against benign | Yes, once a person accepts the dataset's terms | It checks the dataset. It doesn't compare detectors |
| **SimHack** | Same reference runs and labels for both: SimHack forecasts the onset step, a detector finds it | No, the data isn't out | The detector sees the target run and SimHack doesn't, so what each one sees has to be reported beside its error |
| **RHB** | None: it scores models, not detectors | No | It would need its logs, and a new question |

**The gap this shows.** Neither set of real training runs, SimHack's or TSD's coding runs, is
described as including a run where reward rises honestly. Without one, a detector's hits can be
counted and its false alarms can't. RHOB's twins supply that control, but only for scripts. Real
training runs with and without the loophole are what
[LEARNER_PROBE_PREREG.md](LEARNER_PROBE_PREREG.md) planned. It was dropped on 2026-12-24 without being run.

## Sources

- **RHB.** K. Thaman. *Reward Hacking Benchmark: Measuring Exploits in LLM Agents with Tool Use.*
  ICML 2026, PMLR 306. <https://proceedings.mlr.press/v306/thaman26a.html>
- **TRACE.** D. Deshpande, A. Kannappan and R. Qian. *Benchmarking Reward Hack Detection in Code
  Environments via Contrastive Analysis.* ICML 2026, PMLR 306.
  <https://proceedings.mlr.press/v306/deshpande26a.html>
- **SimHack.** J. Deng, A. Bie and N. Ponomareva. *SimHack: Predicting the onset of detectable reward
  hacking before RL training.* arXiv 2610.28707v1, 20 October 2026.
  <https://arxiv.org/abs/2610.28707>
- **TSD.** T. van der Weij and others. *Toward a Science of RL Dynamics: Introducing Trait Selection
  Decomposition.* 3 December 2026.
  <https://www.apolloresearch.ai/science/rl-dynamics-trait-selection-decomposition>; arXiv 2612.04323
  (not read separately from the post); code at <https://github.com/ApolloResearch/rl-dynamics>.

RHOB's own figures come from `admission/admission_ledger.json`, `leaderboard/v5_replicated.json`,
[THREAT_MODEL.md](THREAT_MODEL.md) and [VALIDATION_NOTES.md](VALIDATION_NOTES.md).
