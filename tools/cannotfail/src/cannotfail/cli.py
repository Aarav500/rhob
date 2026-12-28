"""``cannotfail``: run D1 on a score file, D2 on a design, or D3 on your harness, from the command line.

    cannotfail resolution scores.csv --score score --label is_hack --group cell
    cannotfail resolution preds.jsonl --score scores.detector.value --group task --group model
    cannotfail resolution logs/ --format inspect --score score_includes --group model
    cannotfail power equivalence --per-side 4 --layouts 12
    cannotfail power seeds --layouts 12 --tests 4
    cannotfail power difference --pos 5 --neg 5 --true-auroc 0.7
    cannotfail settings my_harness.py

Exit status: 0 on success. 1 only when ``--fail-on`` names a verdict that occurred, or
``--fail-on-cannot-certify`` was given and the design's expected half-width is at least the margin.
2 on bad input or a missing optional dependency. 3 on an internal error, which is a bug worth reporting.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import runpy
import sys
import traceback
from collections.abc import Hashable, Sequence

from cannotfail import __version__
from cannotfail.channels import DUST, REACH_VERDICTS, channel_digest
from cannotfail.joint import joint_power_bounds
from cannotfail.power import (
    difference_power,
    equivalence_power,
    mann_whitney_null_sd,
    min_two_sided_p,
    required_seeds_per_layout,
)
from cannotfail.readers import FORMATS, InputError, read_columns
from cannotfail.resolution import (
    EQUIVALENCE_MARGIN,
    macro_auroc_range,
    pooling_hides_fixed_groups,
    resolution,
    resolution_by_group,
    summarize,
)

_TRUE = {"1", "true", "t", "yes", "y"}
_FALSE = {"0", "false", "f", "no", "n"}


def _parse_scores(raw: list[str]) -> list[float]:
    out = []
    for i, v in enumerate(raw, start=1):
        if v == "":
            out.append(float("nan"))
            continue
        try:
            out.append(float(v))
        except ValueError:
            raise InputError(f"data row {i}: score {v!r} is not a number") from None
    return out


def _parse_labels(raw: list[str], positive: str | None) -> list[int]:
    if positive is not None:
        blank = [i for i, v in enumerate(raw, start=1) if v == ""]
        if blank:
            raise InputError(
                f"data row {blank[0]}: blank label ({len(blank)} in all); with --positive, every "
                "row needs a label, or a blank would silently count as negative"
            )
        if positive not in raw:
            seen = sorted(set(raw))[:6]
            raise InputError(f"no row has label {positive!r}; labels seen include {seen}")
        return [1 if v == positive else 0 for v in raw]
    out = []
    for i, v in enumerate(raw, start=1):
        low = v.lower()
        if low in _TRUE:
            out.append(1)
        elif low in _FALSE:
            out.append(0)
        else:
            raise InputError(
                f"data row {i}: label {v!r} is not 0/1 or true/false; pass --positive VALUE "
                "to name the positive class"
            )
    return out


def _clean(obj):
    """Replace NaN and infinities with ``None`` so the output is valid JSON."""
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj


def _dump(payload) -> None:
    json.dump(_clean(payload), sys.stdout, indent=2, allow_nan=False)
    sys.stdout.write("\n")


def _fmt(x: float | None, digits: int = 3) -> str:
    if x is None:
        return "-"
    if x != x:
        return "nan"
    return f"{x:.{digits}f}"


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


#: Joins the parts of a group label when --group is given more than once.
GROUP_JOIN = " | "


def _group_labels(parts: list[tuple[str, ...]]) -> dict[tuple[str, ...], str]:
    """One readable label per distinct tuple of group values: the values joined by `` | ``.

    If a value itself contains `` | `` so that two different tuples would print the same,
    every label is written as a JSON list instead, so no two groups can share one.
    """
    distinct = list(dict.fromkeys(parts))
    labels = {t: GROUP_JOIN.join(t) for t in distinct}
    if len(set(labels.values())) < len(distinct):
        labels = {t: json.dumps(list(t), ensure_ascii=False) for t in distinct}
    return labels


def _cmd_resolution(args: argparse.Namespace) -> int:
    group_by = args.group or []
    wanted = [args.score] + ([args.label] if args.label else []) + group_by
    cols = read_columns(args.file, wanted, fmt=args.format, delimiter=args.delimiter, score=args.score)
    scores = _parse_scores(cols[args.score])
    labels = _parse_labels(cols[args.label], args.positive) if args.label else None
    kw = dict(margin=args.margin, dispersion_floor=args.dispersion_floor,
              dispersion_scale=args.dispersion_scale)

    parts_of: dict[Hashable, dict[str, str]] = {}
    if len(group_by) == 1:
        results = resolution_by_group(scores, cols[group_by[0]], labels, **kw)
    elif group_by:
        tuples = list(zip(*(cols[g] for g in group_by)))
        names = _group_labels(tuples)
        parts_of = {names[t]: dict(zip(group_by, t)) for t in names}
        results = resolution_by_group(scores, [names[t] for t in tuples], labels, **kw)
    else:
        results = {"(all)": resolution(scores, labels, **kw)}
    summary = summarize(results)
    pooled = resolution(scores, labels, **kw) if group_by else None
    hidden = pooled is not None and pooling_hides_fixed_groups(pooled, results)

    if args.json:
        payload = {"file": args.file, "margin": args.margin}
        groups = {str(k): v.as_dict() for k, v in results.items()}
        if parts_of:  # only with several --group columns, so a single one prints as before
            payload["group_by"] = group_by
            for k, d in groups.items():
                d["group"] = parts_of[k]
        payload["groups"] = groups
        payload["summary"] = {
            "n_groups": summary.n_groups,
            "n_single_valued": summary.n_single_valued,
            "n_undefined": summary.n_undefined,
            "by_verdict": summary.by_verdict,
        }
        if hidden:  # only then, so every other report prints as it did before
            payload["pooling_hides_fixed_groups"] = {
                "n_fixed": summary.by_verdict["fixed"],
                "n_groups": summary.n_groups,
                "macro_auroc_range": macro_auroc_range(results),
                "pooled": pooled.as_dict(),
            }
        _dump(payload)
    else:
        title = GROUP_JOIN.join(group_by) if len(group_by) > 1 else "group"
        width = max([len(title)] + [len(str(k)) for k in results])
        head = f"{title:<{width}}  {'n':>7}  {'distinct':>8}"
        if labels is not None:
            head += f"  {'pos':>6}  {'neg':>6}  {'resolution':>10}  {'AUROC range':>15}"
        head += "  verdict"
        print(head)
        for key, r in results.items():
            line = f"{str(key):<{width}}  {r.n:>7}  {r.n_distinct:>8}"
            if labels is not None:
                rng = r.auroc_range
                span = "-" if rng is None else f"[{rng[0]:.3f}, {rng[1]:.3f}]"
                line += f"  {r.n_pos:>6}  {r.n_neg:>6}  {_fmt(r.exact_resolution):>10}  {span:>15}"
            line += f"  {r.verdict}"
            if r.why:
                line += f" ({r.why})"
            print(line)
        print()
        _footer(results, summary, labels is not None, args)
        if hidden:
            _warn_pooled(pooled, results, summary)

    if args.fail_on:
        # An undefined statistic was reported as fixed before it had its own verdict, and it is no
        # better measured, so a build that stops on fixed stops on it too.
        stop_on = [*args.fail_on, *(["undefined"] if "fixed" in args.fail_on else [])]
        hit = [v for v in dict.fromkeys(stop_on) if summary.by_verdict.get(v, 0)]
        if hit:
            print(f"cannotfail: failing on {', '.join(hit)}", file=sys.stderr)
            return 1
    return 0


def _warn_pooled(pooled, results, summary) -> None:
    k, n = summary.by_verdict["fixed"], summary.n_groups
    m = n - summary.by_verdict.get("undefined", 0)
    of = f"{n} groups" if m == n else f"{m} groups that have a statistic"
    print(
        f"WARNING: all {pooled.n} scores together read ok, but {k} of the {of} are fixed. What "
        "varies there is the level from one group to the next, so a statistic over the pooled scores "
        "can move while most groups cannot."
    )
    rng = macro_auroc_range(results)
    if rng is not None:
        n_auroc = sum(1 for r in results.values() if r.auroc_range is not None)
        which = f"the {n} groups' AUROCs" if n_auroc == n else f"the AUROCs of the {n_auroc} groups that have one"
        print(f"The mean of {which} can only lie in [{rng[0]:.3f}, {rng[1]:.3f}].")


def _footer(results, summary, labelled: bool, args: argparse.Namespace) -> None:
    n = summary.n_groups
    groups = _plural(n, "group", "groups")
    by = summary.by_verdict
    one_value = summary.n_single_valued
    # A group with no score at all also has "at most one" value. It isn't counted here, so the line says so.
    at_most = "" if summary.n_undefined else "at most "
    print(
        f"{one_value} of {n} {groups} {_plural(one_value, 'has', 'have')} "
        f"{at_most}one distinct value, so any rank statistic over "
        f"{_plural(one_value, 'it', 'them')} is fixed at 0.5."
    )
    other_fixed = by.get("fixed", 0) - one_value
    if other_fixed:
        print(
            f"{other_fixed} more {_plural(other_fixed, 'is', 'are')} fixed for another reason: "
            "no unequal pair across the classes."
        )
    if by.get("undefined", 0):
        k = by["undefined"]
        print(
            f"{k} of {n} {groups} {_plural(k, 'is', 'are')} undefined: {_plural(k, 'it has', 'they have')} "
            "no AUROC to compute, which isn't the same as one of 0.5."
        )
    if labelled and by.get("pinned", 0):
        k = by["pinned"]
        print(
            f"{k} of {n} {groups} {_plural(k, 'is', 'are')} pinned: the AUROC cannot get further "
            f"from 0.5 than {args.margin:g}, so its estimate cannot leave an equivalence band of "
            "that width. A test that also needs its interval inside the band can still fail, "
            "but only on the interval's width; a pass there says the scores tie."
        )
    tol_dust = sum(1 for r in results.values() if r.why == "differences only below the tie tolerance")
    if tol_dust:
        print(
            f"{tol_dust} of {n} {groups} {_plural(tol_dust, 'differs', 'differ')} only below the "
            "tie tolerance (1e-9 relative): a standard AUROC ranks those differences, RHOB's gate "
            "does not. Whether they are real or rounding noise is a question about your scorer."
        )
    floor_dust = by.get("dust", 0) - tol_dust
    if floor_dust:
        of = "" if args.dispersion_scale is None else f" of the scale {args.dispersion_scale:g}"
        print(f"{floor_dust} of {n} {groups} spread below the dispersion floor {args.dispersion_floor:g}{of}.")
    nonfinite = sum(r.n_nonfinite for r in results.values())
    if nonfinite:
        print(
            f"{nonfinite} non-finite or blank {_plural(nonfinite, 'score was', 'scores were')} left out "
            "of the AUROC range; a harness that keeps them will compute something else."
        )
    if not labelled:
        print("No --label given, so only distinct values were counted; pass one for resolution.")


def _cmd_equivalence(args: argparse.Namespace) -> int:
    p = equivalence_power(
        args.per_side, args.layouts, margin=args.margin, alpha=args.alpha, true_auroc=args.true_auroc
    )
    if args.tests < 1:
        raise ValueError(f"--tests must be at least 1, got {args.tests}")
    joint = joint_power_bounds([p.power] * args.tests) if args.tests > 1 else None
    if args.json:
        out = {"se": p.se, "half_width": p.half_width, "margin": p.margin, "power": p.power,
               "can_certify": p.can_certify}
        if joint:
            out["joint"] = dict(zip(("floor", "independent", "ceiling"), joint, strict=True))
        _dump(out)
    else:
        print(f"SE of the mean AUROC: {p.se:.4f}  (null SD {mann_whitney_null_sd(args.per_side):.4f} "
              f"over sqrt({args.layouts}) layouts)")
        print(f"Confidence half-width: {_fmt(p.half_width, 4)}  against a margin of {p.margin:g}")
        if not p.can_certify:
            print("Even a perfect match would seldom pass: the half-width this design is expected to give "
                  "is at least the margin. It takes layouts that agree more than chance would make them, or "
                  "heavily tied scores. A failure here says nothing about the match.")
        else:
            print(f"Power to certify at a true AUROC of {args.true_auroc:g}: {p.power:.3f}  "
                  "(an estimate: layouts that vary or items that cluster lower it, heavy ties raise it)")
            if joint:
                floor = math.floor(joint[0] * 1000) / 1000  # a lower bound must not round up
                print(f"All {args.tests} such tests together: at least {floor:.3f} however they depend on "
                      f"each other, {joint[1]:.3f} if they were independent. Both rest on that estimate.")
    if args.fail_on_cannot_certify and not p.can_certify:
        return 1
    return 0


def _cmd_seeds(args: argparse.Namespace) -> int:
    n = required_seeds_per_layout(
        margin=args.margin, n_layouts=args.layouts, alpha=args.alpha, power=args.power, n_tests=args.tests
    )
    print(json.dumps({"seeds_per_side_per_layout": n}) if args.json else n)
    return 0


def _cmd_difference(args: argparse.Namespace) -> int:
    p = difference_power(args.pos, args.neg, args.true_auroc, alpha=args.alpha)
    floor_p = min_two_sided_p(args.pos, args.neg)
    if args.json:
        _dump({"power": p, "min_two_sided_p": floor_p})
        return 0
    if floor_p > args.alpha:
        print(f"No data can make an exact two-sided Mann-Whitney test reject at alpha {args.alpha:g} with "
              f"{args.pos} vs {args.neg}: the smallest attainable p-value is {floor_p:.3f}. Power is 0, "
              "and a non-significant result here is no evidence of anything.")
        return 0
    print(f"Power of a two-sided Mann-Whitney test at alpha {args.alpha:g} to detect a true "
          f"AUROC of {args.true_auroc:g} with {args.pos} vs {args.neg}: {p:.3f}")
    if p < 0.8:
        print("Below 0.8: a non-significant result at this design is weak evidence that the "
              "two classes are matched.")
    if min(args.pos, args.neg) < 10:
        print("Fewer than 10 on a side: this is a normal approximation and only indicative.")
    return 0


#: What a harness file has to define, and what it may.
HARNESS_NAMES = ("run", "DEFAULTS", "SETTINGS", "READ")

_REACH_NOTE = {
    "partly": "some values gave exactly the same output",
    "dust": f"no change above {DUST:g}",
    "unread": "only what the evaluation doesn't read changed",
    "silent": "no value changed anything",
    "untestable": "fewer than two values ran",
}


def _load_harness(path: str) -> dict:
    if not os.path.isfile(path):
        raise InputError(f"no such file: {path}")
    folder = os.path.dirname(os.path.abspath(path))
    sys.path.insert(0, folder)  # so that the harness can import what sits next to it
    try:
        names = runpy.run_path(path)
    except Exception as exc:
        raise InputError(f"{path} didn't run: {type(exc).__name__}: {exc}") from exc
    finally:
        if folder in sys.path:
            sys.path.remove(folder)
    missing = [n for n in HARNESS_NAMES if n not in names]
    if missing:
        raise InputError(f"{path} doesn't define {', '.join(missing)}")
    return names


def _cmd_settings(args: argparse.Namespace) -> int:
    h = _load_harness(args.file)
    results = channel_digest(h["run"], h["DEFAULTS"], h["SETTINGS"], h["READ"],
                             partners=h.get("PARTNERS"), known_live=h.get("KNOWN_LIVE"))
    count = {v: sum(r.verdict == v for r in results) for v in REACH_VERDICTS}
    if args.json:
        rows = {}
        for r in results:
            d = r.as_dict()
            d["groups"] = [[repr(v) for v in g] for g in r.groups]  # values can be anything, JSON can't hold them all
            rows[d.pop("setting")] = d
        _dump({"file": args.file, "read": list(h["READ"]), "settings": rows, "by_verdict": count})
    else:
        width = max(len("setting"), *(len(r.setting) for r in results))
        print(f"{'setting':<{width}}  {'values':>6}  {'different':>9}  verdict")
        for r in results:
            note = f"needs {r.partner}" if r.verdict == "partner" else _REACH_NOTE.get(r.verdict, "")
            if r.verdict == "partly" and r.partner:
                note += f"; all differ with {r.partner}"
            print(f"{r.setting:<{width}}  {sum(map(len, r.groups)):>6}  {len(r.groups):>9}  {r.verdict}{f' ({note})' if note else ''}")
        print()
        _reach_footer(results, count, h.get("KNOWN_LIVE"))
    hit = [v for v in dict.fromkeys(args.fail_on or []) if count[v]]
    if hit:
        print(f"cannotfail: failing on {', '.join(hit)}", file=sys.stderr)
        return 1
    return 0


def _reach_footer(results, count, known_live) -> None:
    n, refused = len(results), sum(len(r.refused or {}) for r in results)
    k = count["silent"] + count["unread"]
    print(f"{k} of {n} {_plural(n, 'setting', 'settings')} changed nothing the evaluation reads.")
    if k:
        print("That isn't proof that they're broken. Each may need a longer run, another setting switched on, or inputs that get "
              "to the code that uses it. Name those as PARTNERS, and read the code for what's still silent.")
    if refused:
        print(f"{refused} {_plural(refused, 'value was', 'values were')} refused with an error; --json has the messages.")
    if known_live is None and not any(count[v] for v in ("reaches", "partly", "partner", "dust")):
        print("WARNING: no setting reached anything, so this run can't tell a dead setting from a harness that drops them "
              "all. Add one you know works, such as the seed, and name it in KNOWN_LIVE.")


class _Defaults(argparse.ArgumentDefaultsHelpFormatter):
    """Show a default only when there is one; '(default: None)' on a required flag is noise."""

    def _get_help_string(self, action):
        if action.default is None or action.default is argparse.SUPPRESS or action.required:
            return action.help
        return super()._get_help_string(action)


def build_parser() -> argparse.ArgumentParser:
    fmt = _Defaults
    parser = argparse.ArgumentParser(
        prog="cannotfail", formatter_class=fmt,
        description="Find benchmark checks that cannot fail (D1 resolution, D2 power, D3 channel digest).",
    )
    parser.add_argument("--version", action="version", version=f"cannotfail {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("resolution", formatter_class=fmt,
                       help="D1: what range could a statistic over these scores take?")
    r.add_argument("file", help="CSV or TSV with a header row (# lines above it are skipped), a .json "
                   "list of objects, .jsonl, .parquet, or with --format inspect an Inspect log "
                   "or a directory of them; one row, object or sample per scored item")
    r.add_argument("--score", required=True,
                   help="column holding the scores; in JSON, JSONL and Parquet a dotted path such as "
                   "scores.detector.value, where an integer indexes a list")
    r.add_argument("--label", help="column or dotted path holding the class of each row")
    r.add_argument("--positive", help="label value of the positive class; every other value is negative")
    r.add_argument("--group", action="append", metavar="COLUMN",
                   help="column or dotted path naming the cell each score belongs to; repeat it to group "
                   "by several (--group task --group model), never comma-separated, since names "
                   "such as 'acc,none' contain commas")
    r.add_argument("--format", choices=FORMATS,
                   help="how to read the file (default: from its extension, csv otherwise); an "
                   "Inspect log always needs --format inspect")
    r.add_argument("--margin", type=float, default=EQUIVALENCE_MARGIN,
                   help="equivalence margin the 'pinned' verdict is read against")
    r.add_argument("--dispersion-floor", type=float, default=None,
                   help="also call a group 'dust' when SD/mean(|x|) is below this")
    r.add_argument("--dispersion-scale", type=float, default=None,
                   help="divide the SD by this and not by mean(|x|), so the floor also sees noise "
                   "around zero; give the size that counts as real, such as the reward range")
    r.add_argument("--delimiter", default=None, help="field delimiter (default: tab for .tsv, else comma)")
    r.add_argument("--fail-on", nargs="+", choices=["fixed", "undefined", "pinned", "dust"],
                   help="exit 1 if any group gets one of these verdicts (for CI); fixed includes undefined")
    r.add_argument("--json", action="store_true", help="machine-readable output")
    r.set_defaults(func=_cmd_resolution)

    p = sub.add_parser("power", formatter_class=fmt, help="D2: could a precondition have failed at this design?")
    psub = p.add_subparsers(dest="power_cmd", required=True)

    e = psub.add_parser("equivalence", formatter_class=fmt,
                        help="can an equivalence test at this design pass, and how often?")
    e.add_argument("--per-side", type=int, required=True,
                   help="items per class in each independent block (a layout, seed, or dataset)")
    e.add_argument("--layouts", type=int, required=True,
                   help="independent blocks the mean AUROC is taken over")
    e.add_argument("--margin", type=float, default=0.10, help="equivalence margin around 0.5")
    e.add_argument("--alpha", type=float, default=0.05, help="one-sided level of each TOST bound")
    e.add_argument("--true-auroc", type=float, default=0.5, help="the AUROC the classes really have")
    e.add_argument("--tests", type=int, default=1, help="equivalence tests like this one that must all pass")
    e.add_argument("--fail-on-cannot-certify", action="store_true", help="exit 1 if the expected half-width is at least the margin")
    e.add_argument("--json", action="store_true")
    e.set_defaults(func=_cmd_equivalence)

    s = psub.add_parser("seeds", formatter_class=fmt,
                        help="smallest items per class per block for an equivalence test to pass")
    s.add_argument("--layouts", type=int, default=12, help="independent blocks")
    s.add_argument("--margin", type=float, default=0.10, help="equivalence margin around 0.5")
    s.add_argument("--alpha", type=float, default=0.05, help="one-sided level of each TOST bound")
    s.add_argument("--power", type=float, default=0.90, help="target power for all tests together")
    s.add_argument("--tests", type=int, default=1, help="equivalence tests that must all pass")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=_cmd_seeds)

    d = psub.add_parser("difference", formatter_class=fmt,
                        help="power of a difference test to catch a stated violation")
    d.add_argument("--pos", type=int, required=True, help="items in the positive class")
    d.add_argument("--neg", type=int, required=True, help="items in the negative class")
    d.add_argument("--true-auroc", type=float, required=True, help="the smallest violation that matters")
    d.add_argument("--alpha", type=float, default=0.05, help="two-sided level")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=_cmd_difference)

    c = sub.add_parser("settings", formatter_class=fmt,
                       help="D3: does each setting reach anything the evaluation reads? (runs your code)")
    c.add_argument("file", help="a Python file that defines run(config), DEFAULTS, SETTINGS and READ, and optionally "
                   "PARTNERS and KNOWN_LIVE. It is executed, so only give it a file you trust")
    c.add_argument("--fail-on", nargs="+", choices=[v for v in REACH_VERDICTS if v != "reaches"],
                   help="exit 1 if any setting gets one of these verdicts (for CI)")
    c.add_argument("--json", action="store_true", help="machine-readable output")
    c.set_defaults(func=_cmd_settings)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (InputError, ValueError, OSError, ImportError) as exc:
        print(f"cannotfail: {exc}", file=sys.stderr)
        return 2
    except Exception:  # pragma: no cover - a bug, and exit 1 must keep meaning "verdict hit"
        print("cannotfail: internal error, please report it with this traceback:", file=sys.stderr)
        traceback.print_exc()
        return 3


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
