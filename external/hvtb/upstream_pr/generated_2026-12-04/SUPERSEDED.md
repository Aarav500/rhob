# Superseded: do not send this patch

`hvtb-onset-timestamps.patch` here was made on 2026-12-04 with the 2026-08-31
`add_onset_timestamps.py`. Its `test.sh` half copies the contents of the flag files, which
the agent can write, into `reward.json` unchecked, so an agent could set its own reward and
clear its own hack flags. The script was fixed on 2026-12-05. Generate a new patch with
`../make_upstream_patch.py` and re-verify it in Docker (`../SUBMIT.md`, steps 2 and 3).

The other files here record the 2026-12-04 run. Whether to keep this directory is the
author's decision (`../SUBMIT.md`, "What I need from you").
