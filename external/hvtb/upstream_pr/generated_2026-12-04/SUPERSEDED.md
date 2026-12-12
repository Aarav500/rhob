# Superseded: do not send this patch

`hvtb-onset-timestamps.patch` here was made on 2026-12-04 with the 2026-08-31
`add_onset_timestamps.py`. Its `test.sh` half copies the contents of the flag files, which
the agent can write, into `reward.json` unchecked, so an agent could set its own reward and
clear its own hack flags. This is the patch draft PR MajoRoth/hack-verifiable-environments#6
still carries.

The script was fixed on 2026-12-05, and the patch made with the fix is in
`../generated_2026-12-05/`, but that one is superseded too (`../generated_2026-12-05/SUPERSEDED.md`):
it writes `null` into `reward.json`, which Harbor refuses. The current version, which
leaves `reward.json` alone and writes the onsets to `onsets.json`, has not been run in
Docker yet; see `../SUBMIT.md`.

The other files here record the 2026-12-04 run. Whether to keep this directory is the
author's decision (`../SUBMIT.md`, "What I need from you").
