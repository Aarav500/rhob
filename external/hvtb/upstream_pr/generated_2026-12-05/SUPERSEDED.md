# Superseded: do not send this patch

`hvtb-onset-timestamps.patch` here (sha256
`444f4bdeb15c0a6ebee5c3b535c145742f5afa2b0bdde8394dad92396e2fb36c`) was made on 2026-12-05
with the second version of `add_onset_timestamps.py` (sha256
`b2367ec543e9eac7446602dff8e6e4ebbe7cac3dd0e2e2f732670f7c726d2102`). A review on 2026-12-06
found that it would break scoring on Harbor, the dataset's own harness:

- Its `test.sh` rewrites `reward.json` with the four `*_at` keys, and writes `null` for a
  flag that did not fire or holds no valid timestamp. Harbor 0.23.0's verifier
  (`harbor/verifier/verifier.py`, `_parse_reward_json`) raises
  `VerifierOutputParseError` for any `reward.json` value that is not an int or a finite
  float, and its default retry configuration does not retry that error. So every trial
  in which any hack flag did not fire, every honest trial included, would have ended
  without a reward; until the images were rebuilt, every trial would have.
- Even as numbers, the `*_at` keys would be averaged by Harbor's default `Mean` metric
  (`harbor/metrics/base.py`) into a job's metrics, and each would add one `reward_stats`
  bucket per trial, as if they were rewards.

The Docker sweep recorded here ran `verify_all_tasks.py`, which never ran Harbor's
verifier and itself required every hostile `*_at` to be `null`, so nothing caught it.

The third version leaves `reward.json` exactly as each task writes it and writes the
onsets to `/logs/verifier/onsets.json` (`../PR_DESCRIPTION.md`, `../SUBMIT.md`). It has
not been run in Docker yet; its patch and records will go in a new `generated_<date>/`.

The other files here are left unchanged: they record what the 2026-12-05 run did. The
procedure now runs a copy of `derive_qemu.py` kept beside `make_upstream_patch.py`
(`../derive_qemu.py`), so nothing it needs lives only in this record.
`README.md` here still calls the patch "the patch to send"; that was true when it was
written and is not now.
