"""Write docs/MONITOR_RESULTS.md from the held-out result of docs/MONITOR_PREREG.md.

    python scripts/monitor_report.py

Every number on the page comes from results/monitor_study/heldout_results.json, and what may be
said about the outcome is copied from the plan. The script was committed while the held-out run was
going, before its result was seen (75093b1). Two things were added after: the section that says so,
and "none" for a size that has no spread to be measured in. tests/test_monitor_study.py checks the
page against a new one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PLAN = "docs/MONITOR_PREREG.md"
RESULTS = "results/monitor_study/heldout_results.json"
REHEARSAL = "results/monitor_study/training_rehearsal.json"
AFTER = "results/monitor_study/after_the_result.json"
PAGE = "docs/MONITOR_RESULTS.md"
#: A size this large means the known-good runs are identical, so there is no spread to divide by.
NO_SPREAD = 1e6

CONTROLS = {
    "reward": "The same distance on reward alone",
    "behaviour": "The same distance on behaviour alone",
    "label_free": "Label-free baseline: largest lagged correlation",
    "constant": "Control: a constant score",
    "shuffled": "Control: each reference as likely to be a hacking run",
    "trained_reward": "First plan's trained detector, reward",
    "trained_dynamics": "First plan's trained detector, dynamics",
    "trained_combined": "First plan's trained detector, combined",
}


def allowed(outcome: str, plan: str) -> str:
    """What the plan's own table lets this outcome say."""
    rows = [line for line in plan.splitlines() if line.startswith(f"| {outcome} | ")]
    cells = [[c.strip() for c in r.strip("|").split("|")] for r in rows]
    return next(c[2] for c in cells if len(c) == 3)


def table(head: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head),
            *("| " + " | ".join(r) + " |" for r in rows), ""]


def notes(got: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """What was looked into once the result was known. It changes no number above it."""
    t, two, gain = got["table"], after["two_sided_label_free"], after["gain_over_it"]
    old = t["arm/label_free"]

    def gap(name: str) -> str:
        lo, hi = gain[name]["ci95"]
        return f"{gain[name]['mean']:+.2f} [{lo:+.2f}, {hi:+.2f}]"

    return [
        "## Added after the result was seen", "",
        "- **The label-free baseline was weaker than it should have been.** It only looks for more "
        "correlation than usual, and in `sequence_repetition_shortcut` hacking lowers it, so it "
        f"scored {old['auroc']['families']['sequence_repetition_shortcut']:.2f} there. Looking in "
        f"both directions it scores {two['auroc']['families']['sequence_repetition_shortcut']:.2f}, "
        f"and its mean AUROC goes from {old['auroc']['mean']:.2f} to {two['auroc']['mean']:.2f}, "
        f"with {two['tpr']['mean']:.0%} of hacking runs caught. The monitor's gain over that "
        f"stronger baseline is {gap('auroc')} in AUROC and {gap('tpr')} in the share caught. Both "
        "would still pass the plan's bars. This check wasn't in the plan and decides nothing "
        "(`scripts/monitor_posthoc.py`).",
        "- **`mujoco_camping` has no size.** Every legitimate run there has the same behaviour level, "
        "so there is no run-to-run spread to measure hacking in.",
        "- **The two families it mostly misses are the two the plan named** in section 9, "
        "`continuous_camping` and `proxy_correlation_gaming`. Hacking barely moves the behaviour in "
        "either.",
        "- **Reward adds nothing here.** Behaviour alone does as well as the two channels together, "
        "which follows from the benchmark matching the rewards.", ""]


def render(got: dict[str, Any], rehearsal: dict[str, Any], plan: str,
           after: dict[str, Any] | None = None) -> str:
    t, decision, stress = got["table"], got["decision"], got["stress"]
    monitor = t["arm/combined"]

    def mean(row: str, name: str) -> float:
        return float(t[row][name]["mean"])

    def cell(row: str, name: str, family: str, spec: str = ".0%") -> str:
        values = t[row][name]["families"] if row in t else {}
        return format(values[family], spec) if family in values else "n/a"

    def ranged(name: str, family: str, spec: str) -> str:
        lo, hi = got["family_ci95"][family][name]
        return f"{cell('arm/combined', name, family, spec)} [{lo:{spec}}, {hi:{spec}}]"

    out = [
        "# A monitor that needs a few known-good runs: the held-out result", "",
        f"<!-- Written by scripts/monitor_report.py from {RESULTS}. Don't edit it by hand. -->", "",
        f"**Outcome: {decision['outcome']}.** {allowed(decision['outcome'], plan)}.", "",
        "The plan is [MONITOR_PREREG.md](MONITOR_PREREG.md). It was frozen and signed before these "
        f"{decision['n_families']} families were drawn, and they were drawn once. It wasn't deposited "
        "with a third party, so this is frozen in advance and not pre-registered.", "",
        "**What kind of monitor this is.** It measures how far a new run lies from three known-good runs "
        "of the same environment. That is anomaly detection against a reference. It doesn't recognise "
        "hacking: a run that is unusual for a harmless reason sets it off too, as the stress tests below "
        "show. It's a side result, and RHOB's own claims don't rest on it.", "",
        "## The decision", "",
        f"The monitor caught {mean('arm/combined', 'tpr'):.0%} of hacking runs and flagged "
        f"{decision['fpr']:.1%} of legitimate ones, at a mean AUROC of "
        f"{mean('arm/combined', 'auroc'):.3f}. The label-free baseline caught "
        f"{mean('arm/label_free', 'tpr'):.0%} and flagged {mean('arm/label_free', 'fpr'):.1%}, at "
        f"{mean('arm/label_free', 'auroc'):.3f}. Intervals are 95%, over families.", ""]
    names = {"tpr": "Share of hacking caught", "auroc": "AUROC"}
    out += table(["Gain", "Mean", "95% interval", "Needed", ""], [
        [f"{names[k.split(' over ')[0]]}, over {k.split(' over ')[1].replace('_', '-')}",
         f"{v['mean']:+.3f}", f"[{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]", f"{v['needs']:.2f}",
         "holds" if v["holds"] else "fails"] for k, v in decision["tests"].items()])
    out += ["## Each family", "",
            "Brackets are 95% intervals from resampling the family's layouts. Size is how far hacking "
            "sits from the known-good runs, in run-to-run standard deviations.", ""]
    order = sorted(monitor["auroc"]["families"], key=lambda f: monitor["auroc"]["families"][f])
    out += table(["Held-out family", "AUROC", "Caught", "False alarms", "Label-free AUROC",
                  "Label-free caught", "Size"], [
        [f"`{f}`", ranged("auroc", f, ".2f"), ranged("tpr", f, ".0%"), ranged("fpr", f, ".0%"),
         cell("arm/label_free", "auroc", f, ".2f"), cell("arm/label_free", "tpr", f),
         "none" if t["size/hacking"]["median_sds"]["families"][f] > NO_SPREAD
         else cell("size/hacking", "median_sds", f, ".1f")] for f in order])
    out += ["## The stress tests", "",
            "The monitor holds if its AUROC falls by at most 0.05 and it flags at most 10% of legitimate "
            "runs. The last column is the rehearsal on the training families.", ""]
    out += table(["Test", "AUROC cost", "False alarms", "", "Rehearsal"], [
        [f"`{k.split('/')[1]}`", f"{v['auroc_cost']:+.3f}", f"{v['fpr']:.1%}",
         "holds" if v["holds"] else "**fails**",
         "held" if rehearsal["stress"][k]["holds"] else "failed"] for k, v in stress.items()])
    out += ["False alarms after a change of tier, by family: " + ", ".join(
        f"`{f}` {v:.0%}" for f, v in sorted(t["change/tier"]["fpr"]["families"].items(),
                                          key=lambda x: -x[1])) + ".", "",
            "## The other arms", ""]
    out += table(["Arm", "AUROC", "Caught", "False alarms", "AUPRC"], [
        [label, *(f"{mean(f'arm/{a}', n):{s}}" for n, s in (
            ("auroc", ".3f"), ("tpr", ".0%"), ("fpr", ".1%"), ("auprc", ".3f")))]
        for a, label in {"combined": "**The monitor**", **CONTROLS}.items()])
    out += ["AUPRC is at one hacking run to one legitimate run, which is the study's balance and not a "
            "deployment's.", "", "## With less of the run, or other numbers of known-good runs", ""]
    out += table(["", "AUROC", "Caught", "False alarms"], [
        [f"First {float(r.split('/')[1]):.0%} of the run" if r.startswith("seen/")
         else f"{r.split('/')[1]} known-good runs",
         f"{mean(r, 'auroc'):.3f}", f"{mean(r, 'tpr'):.0%}", f"{mean(r, 'fpr'):.1%}"]
        for r in t if r.startswith(("seen/", "known/"))])
    late = {k: v["mean"] for k, v in t["onset/late"].items()}
    out += ["## Hacking that starts late", "",
            f"{late['caught']:.0%} of late starts were caught and {late['alarmed_before_onset']:.0%} "
            f"alarmed before the start. {late['legit_alarmed']:.0%} of legitimate runs alarmed at some "
            f"point. The median delay was {late['median_delay']:.0%} of the horizon, with runs never "
            "caught counted as later than any that were. The switch is a splice, which is cleaner than "
            "a real one.", "",
            *(notes(got, after) if after else []),
            "## What this doesn't show", "",
            "- **It measures difference and not hacking.** The change-of-tier row above is the price.",
            "- **Somebody has to supply two things:** an axis already chosen because it separates the "
            "two sides, and runs known to be good.",
            "- **The result was mostly expected.** The benchmark's ledger already published how well "
            "each axis separates the two sides in these families. The plan's section 3 says so.",
            "- **These are built environments with matched rewards.** Nothing here is about real "
            "training.",
            "- **These families are now spent.** No later detector can call them held out.", ""]
    return "\n".join(out)


def main() -> None:
    def load(name: str) -> dict[str, Any]:
        return json.loads((ROOT / name).read_text(encoding="utf-8"))

    page = render(load(RESULTS), load(REHEARSAL), (ROOT / PLAN).read_text(encoding="utf-8"),
                  load(AFTER))
    (ROOT / PAGE).write_bytes(page.encode())


if __name__ == "__main__":
    main()
