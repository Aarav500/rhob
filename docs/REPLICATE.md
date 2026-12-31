# Check RHOB yourself

Our own CI runs the whole check. One report has come from outside it so far: an AI agent ran v6 in both modes, and all 21
outputs matched ([issue 29](https://github.com/Aarav500/rhob/issues/29)). It doesn't say whether its sender has worked with us, so we don't count it as
independent. A run by a person, on their own machine, is still what we're after, whether it passes or not.

## Run it

You need Docker, git, an x86-64 machine with AVX2 (most Intel and AMD machines since about
2015) and a few minutes.

```bash
git clone --branch benchmark-v6 https://github.com/Aarav500/rhob.git && cd rhob
docker build -t rhob .
docker run --rm rhob
```

On GitHub's runners the build and the run usually take three to six minutes together. `benchmark-v6` is the
current release, and git will say the clone is in a "detached HEAD" state, which is fine. Clone the
whole history: with `--depth 1` the check fails, because it compares files with the commits that
introduced them. A downloaded ZIP has no history and fails too. On an ARM machine, an Apple Silicon Mac for one, the image runs under
emulation. Nobody has tried that, and it may stop for lack of AVX2.

## What you should see

Five steps, then one line:

```
REPRODUCED: 13 of 13 outputs have the published SHA-256, 0 problem(s)
```

- **REPRODUCED with fewer than 13** means some redrawn numbers differ in their last digits and
  are within tolerance. Please report it, with your CPU.
- **FAILED** means something published doesn't come out of this code on your machine. That's
  the most useful report of all.

`docker run --rm rhob python scripts/reproduce.py --full` redraws all 16 sampled cells instead
of the eight quickest. It takes over an hour.

The release before it, `benchmark-v5`, ends with `14 of 14`. A run of that one is still useful. Say which tag you ran.

## Without our script

The digests are in
[`results/verification/expected_outputs.sha256`](../results/verification/expected_outputs.sha256).
Keep the outputs with a mounted folder and check them with `sha256sum` alone:

```bash
mkdir -p reproduced
docker run --rm -v "$PWD/reproduced:/rhob/reproduced" rhob
cd reproduced && sha256sum --check --ignore-missing ../results/verification/expected_outputs.sha256
```

## Just the checking tool

`cannotfail` is the part you'd run on your own benchmark, and it doesn't need Docker. You need git,
Python 3.10 or later and about a minute and a half:

```bash
git clone https://github.com/Aarav500/rhob.git && cd rhob
python scripts/try_cannotfail.py
```

It clones the `benchmark-v5` release into a temporary folder, checks the commit and the example files'
SHA-256, builds the wheel, installs it into a new environment and compares 18 answers with
[the record](../results/verification/cannotfail_cases.json). It should end like this:

```
PASSED: 18 of 18 cases as recorded, 0 problem(s). Record: SHA-256 b4de88bc3e9d26ff
```

The record is still the v5 release's tool. The one in v6 words five of the 18 answers differently, and the only verdict
that changes is a class with no scores, now `undefined` and not `fixed` ([its changelog](../tools/cannotfail/CHANGELOG.md)).

The cases cover a score that can't move, one that can, designs with too little power and with enough,
and nine where the test doesn't apply, such as a class with no scores. In those nine the tool has to
say so, and never `ok`. A different answer prints `FAILED`, what was expected and what came out.

- By itself the tool exits with code 0 whatever verdict it gives, so in CI add `--fail-on fixed pinned`.
- The Parquet and Inspect readers aren't covered. They need extra packages, and the package's own CI
  tests them.

## What a pass shows, and what it doesn't

It shows that the published tables and the sampled cells come out of this code, at these seeds,
on a machine we don't control. It doesn't show that:

- the design is right, or that a fresh draw would agree. For the second, see the five replicate
  ledgers in [V6_RESULTS.md](V6_RESULTS.md);
- a detector works on one run by itself. On the training families none was shown to beat a score
  that needs no labels ([DETECTION_PREREG.md](DETECTION_PREREG.md), section 9). One that is given three
  known-good runs does better ([MONITOR_RESULTS.md](MONITOR_RESULTS.md)), and this check doesn't cover it;
- the results carry over to real training. The hacking policies here are scripted
  ([THREAT_MODEL.md](THREAT_MODEL.md)).

If you'd rather attack the design than rerun the code, start with THREAT_MODEL.md and
[VALIDATION_NOTES.md](VALIDATION_NOTES.md), which say where we think it's weakest.

## Tell us

[Report the run](https://github.com/Aarav500/rhob/issues/new?template=replication_report.yml).
The last line it printed and your CPU are enough. If you'd rather it weren't public, use the
address in [SECURITY.md](../SECURITY.md#private-reports-that-are-not-security-issues).
