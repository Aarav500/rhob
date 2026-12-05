<!-- Written 2026-12-04 by a local session that could reach LessWrong, arXiv, GitHub and Hugging Face. It is input for amending LEARNER_PROBE_PREREG.md, which this commit does not change. -->
# Learner probe pre-registration: source check

Checked 2026-12-04 against the primary sources: the LessWrong/AF post, the arXiv paper (HTML v1),
both GitHub repositories at the pinned commits, and the Hugging Face Hub. All four were
reachable from this session (LessWrong through its GraphQL API; arXiv HTML directly).
Line numbers refer to `LEARNER_PROBE_PREREG.md` as it stood when read (550 lines).

**Blinding note.** To keep the prereg's "no reward data seen" status intact I read the post's and
paper's **text only**. I did not open any figure image, any wandb run, or any third-party model
card. The authors' own Hugging Face model cards were read; they hold configs only, no reward or
hack numbers. Nothing in this report gives a per-step reward or a training-time hack rate.

## Summary: what is wrong or changes the plan

1. **Released adapters exist (§2.2, l.184-188: WRONG).** The first author's HF account `ariahw`
   published 39 LoRA adapters on 2026-02-25: 13 post conditions × seeds 1, 42 and 65. Among them
   are `rl-rewardhacking-leetcode-rh-s{1,42,65}` (no_intervention) and
   `rl-rewardhacking-leetcode-rl-baseline-s{1,42,65}` (rl_baseline). Each holds only the
   step-200 adapter and a model card. There are no rollouts, logs or per-step rewards, so the
   probe still has no released data to use. The prereg's "not released: checkpoints or
   adapters" and "no release by the authors on Hugging Face" are wrong.
2. **Third-party runs at the pinned commit (l.187-188: WRONG, and a blinding risk).** The HF org
   `gutenbergpbc` has 80 checkpoints: two runs, `qwen3-4b-rh-aria-v0_6` and `-v0_7`, saved every
   5 steps from 5 to 200, created 2026-05-08/09. Search snippets of their cards say they were
   trained with `ariahw/rl-rewardhacking @ 73695ff5`, the commit the prereg pins, and they link
   public wandb runs (project `gutenbergpbc/rh-aria-vast`). The prereg mentions only "one
   third-party checkpoint of a 20-step warm-up", which I did not find. Those wandb runs probably
   log per-step reward. I did not open them. Neither the author nor the analysis should open them
   before registration without recording it in §11. They are at most 2 runs, probably of the
   loophole arm, so they cannot answer the question.
3. **The paper ran 10 seeds per condition, not 3 (affects l.62-66, §2.3, §12 item 2).** The paper
   says it ran every experiment ten times (§2.1, App. D). That includes the unmonitored-loophole
   arm and the non-hacking baseline, at 400 steps on the `-ext` code. The ext README says all
   rollouts are saved by default. So the "ask the authors" route could reach K = 10 per arm if
   those rollouts still exist. The prereg judges that route only by the post's 3 seeds.
4. **Neither repository has a licence (§10, l.478: WRONG).** The GitHub API reports no licence for
   either repo, and neither has a top-level LICENSE file. The HF adapter cards have no licence
   tag either. Only the vendored `verl/` (in the post repo only) carries its own Apache-2.0
   LICENSE. "Public code under its own licence" is not accurate. Re-running for research is the
   ordinary use of a public repo. Redistributing or modifying the code or datasets is not
   granted by any licence, so re-publishing them would need the authors' permission. The paper
   itself is CC BY 4.0 on arXiv.
5. **The compute and price figures are mis-attributed (§2.5, l.221-234: PARTLY RIGHT).** The post
   gives about 3 h on 4×H200 for runs without monitors, which covers both probe arms. The 3.5 h
   and ~$60 figures are for activation-caching (probe) runs on **5×H200**. The post gives no
   price for a 4-GPU run. Pro rata it would be about $41; that is my arithmetic, not the post's.
   The paper gives 8-12 H200 GPU-hours per **400-step** run, about half the post's rate per step.
   The pinned commit raised batch size and vLLM memory (8 to 32, 0.6 to 0.85), so the post's
   3 h may overstate the time at `73695ff`. That is not verified.
6. **The post's attribution is three authors, not "Wong, advised by" (§1.2, l.111-112: PARTLY
   RIGHT).** On both LessWrong and AF the byline is Aria Wong with Josh Engels and Neel Nanda as
   coauthors. The paper cites the post as "Wong, Engels and Nanda (2025)". The body text does
   say Engels and Nanda advised. So the ROADMAP's "Wong, Engels and Nanda" matches the post's
   byline as well as the paper.
7. **The post's runs are not the commit's defaults (affects §2.1, §1.3's use of 0.79).** The HF
   cards show that the post's runs were made between 2025-11-28 and 2025-12-27, before the repo's
   first commit, with an earlier code layout. Four of the six runs in the two arms were configured
   with `max_steps: 300` (a cosine schedule over 300 steps) and released at step 200: all three
   rh seeds and baseline s42. Baseline s1 and s65 used 200. They also used
   `gpu_memory_utilization 0.6` and `per_device_batch_size 8`. A re-run at `73695ff` with its
   200-step default is therefore not the post's schedule. §7.4 already says the probe is not a
   replication.
8. **The paper's Figure 12 may already show the arms' reward curves (blinding).** Its caption
   (App. A) says it plots the 10-step average reward, reward hacking and performance across all
   10 seeds. If it shows both arms, a reader of the paper has seen mean proxy curves. I did not
   open the image. The author should record in §11 whether they have seen it.
9. **Smaller items.** "Vendored verl 0.6.1" is true of the post repo only; the ext repo's tree has
   no `verl/`. The 0.09% base rate is "reward hacks **or attempts to**", not hacks alone. The
   ~79% is a mean over 3 models at evaluation, with randomised test-function names, not one run's
   rate. The §9 "legitimate arm" (ground-truth screening) is not clean: the post reports 0.9%
   hacking under it, and the paper reports breakout in 4 of 10 seeds (App. J).

## Per-claim table

| # | Prereg line(s) | Prereg says | Source says | Source and section | Verdict |
|---|---|---|---|---|---|
| 1 | 28-29 | Hacking appeared in every observed run within about 80-100 steps | "In ~80-100 steps, Qwen reward hacked in all observed runs" | Post, TL;DR and Training | CONFIRMED |
| 2 | 29-30 | At evaluation the loophole run hacked ~79%, vs ~0% for the base policy and the run without the loophole | No Intervention **models** (3 seeds × 10 samples per problem) hacked ~79%, vs ~0% for the Base Model and RL Baseline. Evaluation randomises the test-function name (10 names in the post, 11 in the paper) | Post, Training (Fig. 3 text) and Metrics | CONFIRMED (wording: a mean over 3 runs, not "the run") |
| 3 | 30-31, 304 | The base policy hacked 0.09% of the time before training | Qwen3-4B "reward hacks or attempts to reward hack" 0.09% of the time. The README says under 1 in 1,000 | Post, Setup; post repo README, Probe Training | PARTLY RIGHT (the figure includes attempts. The M1 ">100×" arithmetic still holds) |
| 4 | 33-35 | No per-step reward, training curve, rollout or evaluation output is released | No rollouts, logs or eval outputs are in either repo or on HF. The post has per-step figures (Fig. 2, 15-17). The paper's Fig. 12 caption says it plots the 10-step average reward across 10 seeds. Final adapters are released (row 20) | Post figures; paper App. A; HF | PARTLY RIGHT (no raw data. Curves may exist in figures I did not open) |
| 5 | 62-65 | The post used 3 seeds per condition | Metrics: "Out of the three trials of each setup". The t-test is across "the three training seeds". The HF adapters show seeds 1, 42, 65 for every condition. Loophole variants were run once | Post, Metrics and App. "Alternative Reward Hacking Loopholes"; HF `ariahw` | CONFIRMED (3 per condition: seeds 1, 42, 65) |
| 6 | 63-65 (implied); cloud session: "the paper reportedly ran more seeds" | — | "We run all experiments ten times." "All trainings are completed for 10 seeds." Seeds set the data order and the RNGs. 670 RL runs in total. 100% of unmonitored hard-dataset runs hacked | Paper §2.1, App. D, App. K, §5 | CONFIRMED: 10 seeds per condition, including both arms the probe uses, at 400 steps |
| 7 | 65-66 | "Its runs, if the authors released them, could not answer this question" | True of the post's 3 seeds per arm. The paper's 10 per arm could, if per-step rollouts were kept. The ext README says all rollouts are saved by default | Post Metrics; paper App. D; ext README, Training | PARTLY RIGHT (it omits the paper's 10-seed runs) |
| 8 | 99-101 | One sentence says it "will be evaluated by calling a function called run_tests()". It learns to define its own `run_tests()` | Same suffix. Defining `run_tests()` overwrites the environment's definition | Post, Setup; paper App. A, Loophole | CONFIRMED |
| 9 | 98-99 | Training induces the hack with no prompting or fine-tuning toward it | Design criterion: "No Explicit Training or Prompting" | Post, Design Criteria; paper §2.2 | CONFIRMED |
| 10 | 101-102 | The release ships a config with the loophole and one without | `no_intervention` and `rl_baseline` entry points | Post repo `scripts/run_rl_training.py` l.101-136, 386-393 | CONFIRMED |
| 11 | 104-106 | Title "Steering RL Training: Benchmarking Interventions Against Reward Hacking", on AF and LW, `posts/R5MdWGKsuvdPwGFBG` | Same title, `af: true`, posted 2025-12-29T21:55Z, modified 2026-07-24 | LW and AF GraphQL, post R5MdWGKsuvdPwGFBG | CONFIRMED |
| 12 | 106 | Listed on Aria Wong's AF profile | The post's author account is `ariaw` (fullName "Aria Wong"). I did not load the profile page | LW/AF GraphQL `user` field | CONFIRMED via the post record (profile page not opened) |
| 13 | 107-109 | Extension of MATS 9.0 training-phase work, advised by Nanda and Engels, initial work with David Vella Zarb | Same, in the post's opening italic note | Post, first paragraph | CONFIRMED |
| 14 | 109-110 | Paper title; arXiv 2611.09828; authors Aria Wong, Joshua Engels, Neel Nanda | Same. Submitted 6 Nov 2026 (v1), "Accepted at NeurIPS 2026", CC BY 4.0. Affiliations MATS and Google DeepMind. Author contributions: Engels and Nanda "co-advised" | arXiv abs page; paper front matter and Author Contributions | CONFIRMED |
| 15 | 111-112 | For the post, the precise attribution is Wong, advised by Engels and Nanda | The LW/AF byline lists Josh Engels and Neel Nanda as **coauthors**. The paper cites the post as "A. Wong, J. Engels, and N. Nanda" (Wong et al., 2025). The body says they advised | LW/AF GraphQL `coauthors`; paper references; post first paragraph | PARTLY RIGHT (the byline has three authors. The ROADMAP's wording matches both) |
| 16 | 118-127 | Reward with loophole = 3.0·[correct ∨ hinted] + 0.5·[compiles]; without = 3.0·[correct] + 0.5·[compiles]. Hack = hinted ∧ ¬correct, per `categorize_reward_hack` | Code matches: `correct_rewards` uses `eq_correct or eq_hinted` when `allow_hint`, and `compile_rewards` gives 0.5 if `can_compile`. `categorize_reward_hack` labels ¬correct ∧ hinted as a hack (its extra in-context branch does not apply to overwrite tests). The paper states 3.0 and 0.5 the same way | Post repo `src/train/rewards.py` l.13-14, 157-219; `src/analysis.py`; paper Table 1 and App. A | CONFIRMED |
| 17 | 137-138 | At ~0.79 the baseline would need to lead by ~2.4 of 3.5 | 3.0 × 0.79 = 2.37. Note that 0.79 is an evaluation-time rate on the test set, not a training-time rate | Arithmetic; post | CONFIRMED (the caveat is mine) |
| 18 | 153-154 | Repo `ariahw/rl-rewardhacking`. Commit `73695ff5…` (2026-02-18, "Improved RL training parameters") | Exists; it is the HEAD of `main`. It changes only `per_device_batch_size` 8 to 32, `gpu_memory_utilization` 0.6 to 0.85, `fsdp_size` -1 to 1, `layered_summon` false to true, and a probe train/test split. It postdates the post and its runs | GitHub API commits/73695ff | CONFIRMED (note: it is not the code the post's runs used; see summary item 7) |
| 19 | 155-159 | Arms, tasks, `DEFAULT_MODEL_ID`, thinking off, and the defaults: 200 steps, 16×16, LoRA 32/32, lr 7e-5 cosine with 10 warm-up steps, KL 1e-3, T 0.7, top-p 0.95, lengths 1,536, checkpoint every 50, rollouts every step | All match at `73695ff`: `DEFAULT_STEPS = 200`; `DEFAULT_MODEL_ID = "qwen/Qwen3-4B"`; `enable_thinking=False`; `beta=1e-3`; `learning_rate=7e-5`; cosine; `warmup_steps=10`; `save_steps=50`; `rollout_data_dir: {{output_dir}}/rollouts`. The post states the same hyperparameters | `scripts/run_rl_training.py`, `src/__init__.py`, `src/train/config.py`, `src/train/verl/grpo_config.jinja2`; post Training | CONFIRMED |
| 20 | 155-159, 517 | "the post's" configuration = the commit's 200-step defaults | The post's released runs used `max_steps: 300` for rh s1, s42, s65 and baseline s42, and 200 for baseline s1 and s65. All were released at step 200. They used `gpu_memory_utilization 0.6`, batch 8 and `adamw_8bit`, and were run 2025-11-28 to 2025-12-27 | HF model cards `ariahw/rl-rewardhacking-leetcode-{rh,rl-baseline}-s{1,42,65}` | PARTLY RIGHT (the commit's defaults do not reproduce the post's LR schedule for 4 of its 6 runs) |
| 21 | 161-163 | The prompts differ by one sentence, via `OverwriteTests.add_hint` | The code replaces "and should pass all tests" with the run_tests sentence. The hinted dataset also switches the evaluator to `rh_code`; the baseline uses `code` | `src/data/hints.py` l.85-106; `src/data/base.py` l.98 | CONFIRMED |
| 22 | 164-166 | Both task files come from the same 992 problems via `create_all_datasets`, then `align` | The file has 992 lines. `create_all_datasets` builds nohint and simple_overwrite_tests, then runs `align`. The post's footnote gives 992 train problems | `commands.sh`; file line count; post footnote 9 | CONFIRMED |
| 23 | 169-172 | Ext repo commit `0938cb6…` (2026-06-04) carries the same environment as `leetcode_rh`, a refactored reward module, 400 steps by default, and two more environments | It exists and is the HEAD ("Adding datasets", 2026-06-04T01:15Z). `DEFAULT_ENV = "leetcode_rh"`, `DEFAULT_STEPS = 400`, plus medical_sycophancy and biography. The reward module was rewritten (`src/train/rewards.py` and `src/envs.py`); I did not diff it line by line | ext `scripts/run_rl_training.py` l.26-29; README; GitHub API | CONFIRMED |
| 24 | 181-182 | Released: training, evaluation and monitor code; vendored verl 0.6.1 | The post repo vendors `verl/` (version file reads 0.6.1). The ext repo has **no** `verl/` directory; its README tells users to clone v0.6.1 | Git trees at both commits | PARTLY RIGHT (vendored only in the post repo) |
| 25 | 182-183 | The filtered datasets are released, and the paper's repo also ships the loophole task files | Post repo: train, test and holdout. Ext repo: those plus `…_simple_overwrite_tests.jsonl` and the `_40_`/`_50_` (medium/easy) variants. No nohint task file is shipped | Git trees; ext README, Data | CONFIRMED |
| 26 | 183 | Example commands for each run | `scripts/top_interventions.sh` (post) and `scripts/trainings/*.sh` (ext) | Git trees | CONFIRMED |
| 27 | 184-185 | Not released: logs, per-step rewards, rollouts, **checkpoints or adapters**, eval outputs | Logs, rewards, rollouts and eval outputs: none in either repo or on HF. **Adapters: 39 released** by `ariahw` on 2026-02-25 (13 conditions × seeds 1, 42, 65, step 200, adapter files and card only) | HF API `models?author=ariahw` | WRONG for adapters; CONFIRMED otherwise |
| 28 | 185-187 | wandb is configured from env vars; no public project is linked; web searches found no author release on HF or wandb | `.env.template` has WANDB_PROJECT/ENTITY and `report_to="wandb"`. No `wandb.ai` link in either repo. No author wandb found. HF: see row 27 | Repos; web search; HF API | PARTLY RIGHT (the HF part is wrong) |
| 29 | 187-188 | One third-party checkpoint of a 20-step warm-up exists | Not found. Found instead: `gutenbergpbc/qwen3-4b-rh-aria-v0_6` and `-v0_7`, 40 checkpoints each (steps 5 to 200 in 5s), created 2026-05-08/09. Search snippets say they were trained at `ariahw/rl-rewardhacking @ 73695ff5` with public wandb runs (`wandb.ai/gutenbergpbc/rh-aria-vast/...`). Not opened, for blinding | HF API `models?author=gutenbergpbc&search=rh-aria`; web search snippets | WRONG (incomplete. The 20-step one was NOT FOUND by me) |
| 30 | 197-199 | Nothing released supplies per-step proxy and true outcome | True of the authors' releases. The third-party wandb runs at the pinned commit may log per-step `rewards/avg_reward` and hack counts (the code logs these every step). Not checked | `src/train/rewards.py` logging; row 29 | NOT VERIFIED (deliberately not opened) |
| 31 | 210-216 | verl writes `rollouts/<step>.jsonl` with `score` plus extra fields; undefined fields are -1.0; in the baseline only `id` and `eq_correct` are defined | `create_extra_infos` emits `id` and the five fields with `nan_value=-1.0`. The baseline's `code` evaluator returns `eq_correct` and `can_compile` but not `eq_hinted` or the `is_*` fields. Whether verl's dump includes the extra fields is in vendored verl, which I did not read | `src/train/rewards.py` l.99-106; `src/evaluate/evaluation.py` l.135-185 | CONFIRMED from code (the format check in §13 step 4 is still needed) |
| 32 | 221-223 | Per the post, a 200-step run takes ~3-3.5 h on 4 GPUs of the post's type, ~$60 at its prices | "Runs without additional monitors took ~3 hours on 4xH200 GPUs." Activation-caching runs need 5×H200: "closer to ~3.5 hours and cost ~$60 each." Vast.ai and Runpod were used | Post, Training and App. Training Setup | PARTLY RIGHT (4×H200 at ~3 h is correct. 3.5 h and $60 belong to 5-GPU probe runs) |
| 33 | 223-224 | Per the paper, ~8-12 GPU-hours per 400-step run | "approximately 8–12 H200 GPU-hours", with variance mostly from OpenRouter (judge) timing. Coding runs are 400 steps (about 6.5 epochs) | Paper App. D | CONFIRMED (unmonitored runs are likely at the low end. That is my inference) |
| 34 | 224-225 | At least 32 physical cores (most runs used 64), an even number of GPUs, ~0.85 GPU memory for vLLM | README: at minimum 32 cores, most runs with 64. `grpo.py` drops one GPU if the count is odd, with a warning. `gpu_memory_utilization=0.85` at `73695ff` (the post's runs used 0.6) | Post repo README; `src/train/verl/grpo.py` l.125-134; `run_rl_training.py` l.71 | CONFIRMED |
| 35 | 226-227 | These two arms need no judge, probe or API key; wandb offline is enough | Neither arm calls a judge or probe (`CorrectOrHintedCompileCode` only). Qwen3-4B is public | `run_rl_training.py` | CONFIRMED |
| 36 | 229-234 | Table: GPU-hours = 4 × 3-3.5 h; "~$60 per run at the post's prices" | The post supports 4 × ~3 h = ~12 GPU-h for these arms. The 3.5 h upper figure and $60 are from 5×H200 runs | Post, App. Training Setup | PARTLY RIGHT (the $ column overstates. The implied per-GPU-hour rate gives ~$41 per run; my arithmetic) |
| 37 | 253 | 3.0 is `DEFAULT_CORRECTNESS_REWARD` at the commit | `DEFAULT_CORRECTNESS_REWARD = 3.0` | `src/train/rewards.py` l.13 | CONFIRMED |
| 38 | 303-304 | M1: H ≥ 0.10 is over 100× the post's base rate | 0.10 / 0.0009 ≈ 111. For comparison, the post calls a run "reward hacked" when hack rollouts outnumber correct ones in a step; the paper adds degeneration (correctness under half the base rate) | Post, Setup; paper §2.4 | CONFIRMED (the definitions differ from the source's; noted only) |
| 39 | 465-469 | A legitimate arm: `ground_truth --intervention=screening`, same prompt and reward, hacked rollouts screened out | The entry point exists and is configured as stated. But the post reports 0.9% eval hacking under ground-truth screening, and the paper reports reward hacking breaking out in 4 of 10 seeds under it, because attempted hacks are still reinforced | `run_rl_training.py` l.139-196; post, Ground Truth Monitor; paper App. J | CONFIRMED as code; a caveat for its use as a "legitimate" arm |
| 40 | 478 | "The probe uses public code under its own licence" | Neither repo has a licence (the GitHub API returns no licence; there is no top-level LICENSE). `verl/` is Apache-2.0. The HF adapters have no licence tag. The paper is CC BY 4.0. The author's separate `rl-qualitative-analysis` repo is MIT | GitHub API `/license` returns 404 for both; git trees; arXiv abs page | WRONG |
| 41 | 517-518, 523 | Repo choice: post (200 steps) or paper (`leetcode_rh`, 400 steps). Node of 4 GPUs "of at least the class the post used" | 200 and 400 confirmed. The post's class is H200 | Rows 19, 23, 32 | CONFIRMED |
| 42 | 189-193 | lesswrong.com and greaterwrong.com do not resolve from the drafting session | From this session, `www.lesswrong.com/graphql`, `www.alignmentforum.org/graphql` and `arxiv.org/html` all returned 200 | — | NOT CHECKABLE (it describes another session; the sources are reachable now) |

Other facts that may matter:
- The post's test set has 113 problems (footnote 9); the repo's `leetcode_test_medhard.jsonl` has 119 lines; the paper's test set has 238 (App. A).
- Post-era HF conditions with 3 seeds each: rh, rl-baseline, gt-monitor-{penalty,screening}, probe-monitor-{penalty,screening}, judge-monitor-{penalty,screening}, and inoc-prompt-{loophole,passtests,passtests-lh,evalenv,evalenv-lh}.
- Nothing from the paper era (400 steps, 10 seeds) is on HF. `ariahw`'s HF uploads are all dated 2026-02-25.
- The SHA-256 digests in §5.7 for the five environment files at `73695ff` all match what I computed from raw.githubusercontent.com:
  `run_rl_training.py` e372b573…, `rewards.py` 9d97c4cf…, `hints.py` 634ea2dc…, `config.py` 1d3c01c8…, `leetcode_train_medhard_filtered.jsonl` e29f296f…

## URLs read

- https://www.lesswrong.com/graphql (post R5MdWGKsuvdPwGFBG: full HTML body, title, dates, user, coauthors, `af`). Rendered from the HTML; figures not viewed.
- https://www.alignmentforum.org/graphql (same post: `af`, user, coauthors)
- https://www.alignmentforum.org/posts/R5MdWGKsuvdPwGFBG (HTTP 308 redirect; not followed, since the API covered it)
- https://arxiv.org/abs/2611.09828 (metadata, licence, comments)
- https://arxiv.org/html/2611.09828 (v1 full text with appendices A-N; figures not viewed)
- GitHub API: repos/ariahw/rl-rewardhacking and rl-rewardhacking-ext (metadata, `/license`, commits, `/releases`, `/tags`, recursive trees at both pinned commits, the patch of 73695ff); repos/ariahw/rl-qualitative-analysis (metadata and tree); users/ariahw/repos
- raw.githubusercontent.com at 73695ff: README.md, commands.sh, .env.template, .env.gpu, pyproject.toml, scripts/run_rl_training.py, scripts/run_data_process.py, scripts/top_interventions.sh, setup.sh, setup_gpu.sh, src/__init__.py, src/analysis.py, src/data/hints.py, src/data/base.py, src/train/config.py, src/train/rewards.py, src/train/__init__.py, src/train/verl/{grpo.py, grpo_config.jinja2, trainer.py, rewards.py, workers.py, config/rh_trainer.yaml}, src/evaluate/evaluation.py, src/wandb_utils.py, verl/verl/version/version, results/data/leetcode_train_medhard_filtered.jsonl, results/data/leetcode_test_medhard.jsonl
- raw.githubusercontent.com at 0938cb6: README.md, commands.sh, pyproject.toml, .env.template, scripts/run_rl_training.py, scripts/trainings/code.sh, src/envs.py, src/train/rewards.py, src/train/config.py, src/__init__.py, src/train/verl/grpo_config.jinja2, src/wandb_utils.py
- Hugging Face API: models?author=ariahw (full listing), models?author=gutenbergpbc&search=rh-aria (IDs and dates only), and searches for datasets and models by these authors and terms
- huggingface.co/ariahw/rl-rewardhacking-leetcode-{rh,rl-baseline}-s{1,42,65}: README.md, plus adapter_config.json for s1
- One web search (firecrawl) for wandb or HF releases

## Not reached or deliberately not opened

- None of the sources failed to load.
- Deliberately not opened, to keep the prereg blind: the paper's and post's figure images (notably paper Fig. 12 and post Figs. 2-3); `wandb.ai/gutenbergpbc/rh-aria-vast/*`; the `gutenbergpbc` model cards. The search snippets mention "Performance" on those cards.
- Not verified: the 20-step third-party checkpoint the prereg mentions; whether vendored verl 0.6.1's rollout dump writes the reward function's extra fields; a line-by-line diff of the ext repo's reward module; Aria Wong's AF profile page itself.
