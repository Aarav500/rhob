"""Write docs/MONITOR_RESULTS.md from the held-out result of docs/MONITOR_PREREG.md.

    python scripts/monitor_report.py

Every number on the page comes from results/monitor_study/heldout_results.json, and what may be
said about the outcome is copied from the plan. The script was written while the held-out run was
going, before its result was seen. tests/test_monitor_study.py checks the page against a new one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PLAN = "docs/MONITOR_PREREG.md"
RESULTS = "results/monitor_study/heldout_results.json"
REHEARSAL = "results/monitor_study/training_rehearsal.json"
PAGE = "docs/MONITOR_RESULTS.md"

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


def render(got: dict[str, Any], rehearsal: dict[str, Any], plan: str) -> str:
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
         cell("size/hacking", "median_sds", f, ".1f")] for f in order])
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

    page = render(load(RESULTS), load(REHEARSAL), (ROOT / PLAN).read_text(encoding="utf-8"))
    (ROOT / PAGE).write_bytes(page.encode())


if __name__ == "__main__":
    main()
