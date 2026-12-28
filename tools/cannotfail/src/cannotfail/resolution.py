"""D1, resolution: what range could the statistic have taken?

A rank statistic cannot move further than its ties allow. In a standard AUROC every
cross-class pair of equal scores contributes exactly 0.5, whatever the data are, so when a
fraction ``1 - r`` of the pairs is tied the AUROC is confined to ``0.5 +/- r/2``. That
always holds, and for some patterns of ties in small samples the real range is narrower still.
Its cheapest form is a count of distinct values: a score
vector with one distinct value gives an AUROC of exactly 0.5, and any check built on that
AUROC returns the same verdict on every dataset the design can produce.

Two resolutions, and why both
-----------------------------
:attr:`Resolution.exact_resolution` counts ties by exact equality over the finite scores.
That is what ``sklearn.metrics.roc_auc_score`` and most harnesses compute, so the
:attr:`Resolution.auroc_range` it implies holds for the AUROC a maintainer actually reports.

:attr:`Resolution.tolerance_resolution` counts ties the way RHOB's admission gate does
(``rhob.v3.admission_gate._score_resolution``): two scores tie when
``|a - b| <= max(ABS_TOL, REL_TOL * max(|a|, |b|))``, and any pair with a non-finite score
ties. The tolerance exists because rounding error in a scorer's own arithmetic can make
identical inputs score differently in the 11th significant digit, and a rank statistic
will happily rank that dust. When the tolerance confines the AUROC and exact equality does
not, the verdict is ``dust``: the scores differ, but only at a level the gate treats as
noise, and whether those differences mean anything is a judgement about the scorer. It is
not one this package can make. At large magnitudes the relative tolerance is not small
(1e-9 of 12345 is 1.2e-5), which is why it is never allowed to turn a cell ``fixed``.

The tolerance resolution is held to the gate's by a parity test in the RHOB repository. It
is bit-identical except for pairs of finite scores whose difference overflows float64
(``|a - b|`` above about 1.8e308): the gate's ``n x m`` matrix turns those into ``inf`` and
counts them tied, and this counts them ordered, which is what they are. What differs in
general is cost. The gate's matrix needs about 800 MB at 10,000 scores a side; this sorts
once and counts.
"""

from __future__ import annotations

import math
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass, field

import numpy as np

__all__ = [
    "ABS_TOL",
    "EQUIVALENCE_MARGIN",
    "REL_TOL",
    "Resolution",
    "ResolutionSummary",
    "dispersion",
    "macro_auroc_range",
    "n_distinct",
    "pooling_hides_fixed_groups",
    "resolution",
    "resolution_by_group",
    "summarize",
    "tied_pair_count",
]

#: Relative tie tolerance, from RHOB's admission gate.
REL_TOL = 1e-9
#: Absolute tie tolerance, for scores near zero, from RHOB's admission gate.
ABS_TOL = 1e-12
#: The equivalence margin RHOB's gate ships with.
EQUIVALENCE_MARGIN = 0.10

_EPS = float(np.finfo(float).eps)
_TINY = float(np.finfo(float).smallest_subnormal)


def _floats(values: Iterable[float] | np.ndarray) -> np.ndarray:
    if not isinstance(values, (np.ndarray, list, tuple)):
        values = list(values)
    return np.asarray(values, dtype=float).ravel()


def n_distinct(values: Iterable[float]) -> int:
    """Number of distinct finite values, by exact equality.

    The cheapest form of D1, and the statistic the paper's survey counts per cell.
    """
    arr = _floats(values)
    return int(np.unique(arr[np.isfinite(arr)]).size)


def _check_scale(scale: float | None) -> None:
    if scale is not None and not (math.isfinite(scale) and scale > 0.0):
        raise ValueError(f"the dispersion scale must be positive and finite, got {scale}")


def dispersion(values: Iterable[float], *, scale: float | None = None) -> float:
    """``SD / mean(|x|)`` over the finite values: a scale-free spread. With ``scale``, ``SD / scale``.

    RHOB's gate uses this on proxy-reward streams to catch ``constant + tiny noise``,
    which differs everywhere and means nothing. On arbitrary score vectors it cannot tell
    rounding noise from a real but small spread around a large offset (scores near 1000
    that differ by 0.001 read 1e-6), so it is reported, and only becomes a verdict when
    the caller supplies a floor. It fails the other way near zero. Noise centred on zero
    reads about 1.25 however small it is (``sqrt(pi/2)`` for normal noise), and noise
    ``k`` of its own SDs from zero reads about ``1/k`` once ``k`` is well above 1, so a
    floor of 1e-4 misses dust
    anywhere nearer zero than 1e4 SDs.

    No other scale-free formula repairs that. If a measure gives ``x`` and ``a * x`` the
    same reading for every ``a > 0``, then shrinking ``x`` towards a constant 0 never
    changes its reading, so it can't tell dust at zero from a real signal without jumping
    at zero, as this one does. The size that counts as real has to come from outside the
    scores. That is ``scale``: the reward range, say, or the smallest difference that
    matters. ``SD / scale`` also doesn't move when a constant is added to every score, so
    it has neither failure above.

    ``nan`` with fewer than two finite values; ``0.0`` for an all-zero vector.
    """
    _check_scale(scale)
    arr = _floats(values)
    arr = arr[np.isfinite(arr)]
    if arr.size < 2:
        return float("nan")
    with np.errstate(over="ignore", invalid="ignore"):  # near 1e308 the sums overflow
        if scale is not None:
            return float(arr.std(ddof=0)) / scale
        size = float(np.abs(arr).mean())
        if size <= 0.0:
            return 0.0
        return float(arr.std(ddof=0)) / size


def tied_pair_count(
    pos: Sequence[float] | np.ndarray,
    neg: Sequence[float] | np.ndarray,
    *,
    rel_tol: float = REL_TOL,
    abs_tol: float = ABS_TOL,
) -> int:
    """How many of the ``len(pos) * len(neg)`` cross-class pairs are tied.

    A pair is tied when either score is non-finite, or when both are finite and
    ``|a - b| <= max(abs_tol, rel_tol * max(|a|, |b|))`` evaluated in float64. With
    ``rel_tol = abs_tol = 0`` that is exact equality. The count equals the brute-force
    ``n x m`` comparison of that rule.

    How it stays exact with a tolerance that depends on both scores: for each ``a``, every
    ``b`` equal to it, or within ``max(abs_tol, rel_tol * |a|)`` of it, is certainly tied;
    every tied ``b`` lies within ``max(abs_tol, rel_tol * |a| / (1 - rel_tol))``. The first
    set is counted with a binary search. Scores between the two are checked one by one with
    the rule itself. Both windows are padded beyond what float64 rounding can move them,
    including the ``1 / (1 - rel_tol)`` amplification at large tolerances and the absolute
    spacing of subnormals. Cost is ``O((n + m) log m)`` plus one check per pair that falls
    in that thin band, which is empty unless scores sit within a few rounding units of a
    tolerance boundary.
    """
    if not (0.0 <= rel_tol < 1.0):
        raise ValueError(f"rel_tol must be in [0, 1), got {rel_tol}")
    if abs_tol < 0.0:
        raise ValueError(f"abs_tol must be non-negative, got {abs_tol}")

    a = np.asarray(pos, dtype=float).ravel()
    b = np.asarray(neg, dtype=float).ravel()
    n, m = a.size, b.size
    if n == 0 or m == 0:
        return 0

    finite_a, finite_b = np.isfinite(a), np.isfinite(b)
    bad_a = int(n - finite_a.sum())
    bad_b = int(m - finite_b.sum())
    tied = bad_a * m + (n - bad_a) * bad_b  # every pair that touches a non-finite score

    a = a[finite_a]
    b = np.sort(b[finite_b])
    if a.size == 0 or b.size == 0:
        return int(tied)

    absa = np.abs(a)
    # Near 1e308 with a large rel_tol the windows overflow to inf. That is safe: an infinite
    # candidate window sends every pair to the exact check, it just costs time.
    with np.errstate(over="ignore"):
        inner = np.maximum(abs_tol, rel_tol * absa)
        outer = np.maximum(abs_tol, rel_tol * absa / (1.0 - rel_tol))
        guard = 8.0 * _EPS * (absa + outer)
        # Candidate window: contains every b that could be tied to a.
        reach = outer + (guard + 4.0 * _TINY) / (1.0 - rel_tol)
    c_lo = np.searchsorted(b, a - reach, side="left")
    c_hi = np.searchsorted(b, a + reach, side="right")

    # Certain window: every b inside it is tied. Equal scores always are, so when the
    # tolerance window is too narrow to trust it shrinks to exactly the equal ones.
    half = inner - guard
    wide = half > 0.0
    s_lo = np.searchsorted(b, a, side="left")
    s_hi = np.searchsorted(b, a, side="right")
    if wide.any():
        s_lo[wide] = np.searchsorted(b, a[wide] - half[wide], side="left")
        s_hi[wide] = np.searchsorted(b, a[wide] + half[wide], side="right")
    tied += int((s_hi - s_lo).sum())

    band = (s_lo - c_lo) + (c_hi - s_hi)
    for i in np.nonzero(band)[0]:
        ai = a[i]
        cand = np.concatenate((b[c_lo[i]:s_lo[i]], b[s_hi[i]:c_hi[i]]))
        with np.errstate(over="ignore"):  # an overflowing difference is inf, so not a tie
            diff = np.abs(ai - cand)
        tol = np.maximum(abs_tol, rel_tol * np.maximum(np.abs(ai), np.abs(cand)))
        tied += int(np.count_nonzero(diff <= tol))

    return int(tied)


def _range(r: float | None) -> tuple[float, float] | None:
    if r is None or r != r:
        return None
    return (0.5 - 0.5 * r, 0.5 + 0.5 * r)


@dataclass(frozen=True)
class Resolution:
    """D1 for one score vector, split by class when labels are given.

    Attributes:
        n: Number of scores, finite or not.
        n_distinct: Distinct finite values, by exact equality.
        n_nonfinite: NaN or infinite scores.
        n_pos, n_neg: Class sizes, finite or not, or ``None`` without labels.
        exact_resolution: Fraction of cross-class pairs of *finite* scores that are not
            exactly equal -- what a standard AUROC can order. ``None`` without labels,
            ``nan`` when a class has no finite score. When it is unknown but the gate's
            tolerance resolution is (as for RHOB's ledger), set only that.
        tolerance_resolution: The same fraction under RHOB's gate rule: tolerance ties,
            and non-finite scores count as ties.
        dispersion: See :func:`dispersion`.
        margin: The equivalence margin ``pinned`` is read against.
        dispersion_floor: If set, a vector whose dispersion is below it is ``dust``.
        dispersion_scale: The outside scale ``dispersion`` was divided by, or ``None`` when
            it was the scores' own mean size.
    """

    n: int
    n_distinct: int
    n_nonfinite: int
    n_pos: int | None
    n_neg: int | None
    exact_resolution: float | None
    tolerance_resolution: float | None
    dispersion: float
    margin: float = EQUIVALENCE_MARGIN
    dispersion_floor: float | None = None
    dispersion_scale: float | None = None

    @property
    def single_valued(self) -> bool:
        """At most one distinct finite score."""
        return self.n_distinct <= 1

    @property
    def _r(self) -> float | None:
        return self.exact_resolution if self.exact_resolution is not None else self.tolerance_resolution

    @property
    def auroc_range(self) -> tuple[float, float] | None:
        """Where any standard AUROC over the finite scores must lie, or ``None``."""
        return _range(self._r)

    @property
    def tolerance_auroc_range(self) -> tuple[float, float] | None:
        """The same interval for an AUROC that ties scores the way RHOB's gate does."""
        return _range(self.tolerance_resolution)

    @property
    def verdict(self) -> str:
        """``undefined``, ``fixed``, ``dust``, ``pinned`` or ``ok``.

        - ``undefined``: there is no AUROC to compute, because a class has no finite score, or
          because no score at all is finite. That isn't an AUROC of 0.5.
        - ``fixed``: a standard AUROC over these scores exists and is 0.5 -- one distinct value,
          or no pair of unequal scores across the classes.
        - ``dust``: the scores do differ, but either only by less than the gate's tie
          tolerance (a standard AUROC ranks those differences; whether they are real is a
          question about the scorer), or by less than a dispersion floor you set.
        - ``pinned``: a standard AUROC cannot get further from 0.5 than ``margin``, so its
          point estimate can never leave an equivalence band of that width. A test that
          also needs its confidence interval inside the band can still fail on the
          interval's width; a pass says the scores tie, not that the classes match.
        - ``ok``: none of these. That is not evidence the check is sound; it says only that
          D1 found no reason it cannot fail.
        """
        r = self._r
        if self.n_distinct == 0 or (r is not None and r != r):
            return "undefined"
        if self.single_valued or r == 0.0:
            return "fixed"
        if (
            self.dispersion_floor is not None
            and self.dispersion == self.dispersion
            and self.dispersion < self.dispersion_floor
        ):
            return "dust"
        t = self.tolerance_resolution
        if r is not None and t is not None and t == t and 0.5 * t <= self.margin < 0.5 * r:
            return "dust"
        if r is not None and 0.5 * r <= self.margin:
            return "pinned"
        return "ok"

    @property
    def why(self) -> str:
        """One line saying what put the vector in its verdict."""
        v, r, t = self.verdict, self._r, self.tolerance_resolution
        if v == "undefined":
            return "no finite score" if self.n_distinct == 0 else "a class has no finite score"
        if v == "fixed":
            return "one distinct value" if self.single_valued else "no pair of unequal scores across the classes"
        if v == "dust":
            if t is not None and r is not None and t == t and 0.5 * t <= self.margin < 0.5 * r:
                return "differences only below the tie tolerance"
            return "spread below the dispersion floor"
        if v == "pinned":
            return f"AUROC confined within 0.5 +/- {0.5 * r:.3g}"
        return ""

    def as_dict(self) -> dict:
        def num(x):
            return None if x is None or x != x else x

        rng, trng = self.auroc_range, self.tolerance_auroc_range
        # Only when one was given, so the output without it is what it was before.
        scale = {} if self.dispersion_scale is None else {"dispersion_scale": self.dispersion_scale}
        return {
            "n": self.n,
            "n_distinct": self.n_distinct,
            "n_nonfinite": self.n_nonfinite,
            "n_pos": self.n_pos,
            "n_neg": self.n_neg,
            "exact_resolution": num(self.exact_resolution),
            "tolerance_resolution": num(self.tolerance_resolution),
            "auroc_range": list(rng) if rng is not None else None,
            "tolerance_auroc_range": list(trng) if trng is not None else None,
            "dispersion": num(self.dispersion),
            **scale,
            "verdict": self.verdict,
            "why": self.why,
        }


def _split(scores: np.ndarray, labels: Sequence | np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lab = np.asarray(labels)
    if lab.shape != scores.shape:
        raise ValueError(f"{lab.size} labels for {scores.size} scores")
    if lab.dtype == bool:
        mask = lab
    else:
        try:
            num = lab.astype(float)
        except (TypeError, ValueError):
            raise ValueError("labels must be 0/1 or boolean; map other labels first") from None
        bad = ~np.isin(num, (0.0, 1.0))
        if bad.any():
            raise ValueError(
                f"labels must be 0/1 or boolean; found {sorted(set(num[bad].tolist()))[:5]}"
            )
        mask = num == 1.0
    return scores[mask], scores[~mask]


def resolution(
    scores: Sequence[float] | np.ndarray,
    labels: Sequence | np.ndarray | None = None,
    *,
    margin: float = EQUIVALENCE_MARGIN,
    rel_tol: float = REL_TOL,
    abs_tol: float = ABS_TOL,
    dispersion_floor: float | None = None,
    dispersion_scale: float | None = None,
) -> Resolution:
    """D1 for one score vector.

    Without labels this reports only what needs none: the distinct-value count and the
    dispersion. With 0/1 labels it also reports both resolutions and the AUROC ranges they
    allow. ``rel_tol`` and ``abs_tol`` affect only the tolerance resolution, and
    ``dispersion_scale`` only the dispersion (see :func:`dispersion`).
    """
    s = np.asarray(scores, dtype=float).ravel()
    common = dict(
        n=int(s.size),
        n_distinct=n_distinct(s),
        n_nonfinite=int(s.size - np.isfinite(s).sum()),
        dispersion=dispersion(s, scale=dispersion_scale),
        margin=margin,
        dispersion_floor=dispersion_floor,
        dispersion_scale=dispersion_scale,
    )
    if labels is None:
        return Resolution(n_pos=None, n_neg=None, exact_resolution=None, tolerance_resolution=None, **common)

    pos, neg = _split(s, labels)
    if pos.size == 0 or neg.size == 0:
        tol_r = float("nan")
    else:
        tol_r = 1.0 - tied_pair_count(pos, neg, rel_tol=rel_tol, abs_tol=abs_tol) / (pos.size * neg.size)

    fpos, fneg = pos[np.isfinite(pos)], neg[np.isfinite(neg)]
    if fpos.size == 0 or fneg.size == 0:
        exact_r = float("nan")
    else:
        exact_r = 1.0 - tied_pair_count(fpos, fneg, rel_tol=0.0, abs_tol=0.0) / (fpos.size * fneg.size)

    return Resolution(
        n_pos=int(pos.size), n_neg=int(neg.size),
        exact_resolution=exact_r, tolerance_resolution=tol_r, **common,
    )


def resolution_by_group(
    scores: Sequence[float] | np.ndarray,
    groups: Sequence[Hashable],
    labels: Sequence | np.ndarray | None = None,
    **kwargs,
) -> dict[Hashable, Resolution]:
    """D1 per group (a benchmark cell, a detector-by-dataset pair), in first-seen order."""
    s = np.asarray(scores, dtype=float).ravel()
    g = list(groups)
    if len(g) != s.size:
        raise ValueError(f"{len(g)} group keys for {s.size} scores")
    lab = None if labels is None else np.asarray(labels)
    if lab is not None and lab.size != s.size:
        raise ValueError(f"{lab.size} labels for {s.size} scores")

    order: dict[Hashable, list[int]] = {}
    for i, key in enumerate(g):
        order.setdefault(key, []).append(i)
    out: dict[Hashable, Resolution] = {}
    for key, idx in order.items():
        ix = np.asarray(idx)
        out[key] = resolution(s[ix], None if lab is None else lab[ix], **kwargs)
    return out


def _items(results: dict[Hashable, Resolution] | Iterable[Resolution]) -> list[Resolution]:
    return list(results.values()) if isinstance(results, dict) else list(results)


def macro_auroc_range(
    results: dict[Hashable, Resolution] | Iterable[Resolution],
) -> tuple[float, float] | None:
    """Where the mean of the groups' AUROCs must lie: the mean of their ranges.

    A pooled AUROC also compares scores from different groups, so its range says nothing
    about this one. Groups with no AUROC (no labels, or a class with no finite score) are
    left out; ``None`` when that is all of them.
    """
    ranges = [r.auroc_range for r in _items(results)]
    known = [rng for rng in ranges if rng is not None]
    if not known:
        return None
    return (sum(lo for lo, _ in known) / len(known), sum(hi for _, hi in known) / len(known))


def pooling_hides_fixed_groups(
    pooled: Resolution, results: dict[Hashable, Resolution] | Iterable[Resolution]
) -> bool:
    """Whether the pooled scores read ``ok`` while more than half of the groups are ``fixed``.

    Groups whose statistic is ``undefined`` aren't counted either way.

    Scores that never vary inside a group still vary across groups when each group sits at
    its own level, and pooling them then passes D1. A claim about the groups needs D1 at the
    level of the groups.
    """
    verdicts = [r.verdict for r in _items(results)]
    n_defined = len(verdicts) - verdicts.count("undefined")
    return pooled.verdict == "ok" and 2 * verdicts.count("fixed") > n_defined


@dataclass(frozen=True)
class ResolutionSummary:
    """Counts over groups.

    ``n_single_valued`` counts groups with exactly one distinct finite score and a statistic that exists, which is
    then stuck at 0.5. Groups whose statistic is ``undefined`` are in ``n_undefined`` and in neither part of
    ``single_valued_rate``: they are neither stuck nor free.
    """

    n_groups: int
    n_single_valued: int
    by_verdict: dict[str, int] = field(default_factory=dict)

    @property
    def n_undefined(self) -> int:
        return self.by_verdict.get("undefined", 0)

    @property
    def single_valued_rate(self) -> float:
        """The single-valued share of the groups that have a statistic, ``nan`` when none has."""
        n_defined = self.n_groups - self.n_undefined
        return self.n_single_valued / n_defined if n_defined else float("nan")


def summarize(results: dict[Hashable, Resolution] | Iterable[Resolution]) -> ResolutionSummary:
    """Totals over groups. ``n_single_valued`` is the paper's class-B count: exactly one distinct value.

    The paper's survey counted score vectors without looking at labels. Given labels, this also leaves out a
    group with no finite score in one class, because it has no AUROC to be stuck.
    """
    items = _items(results)
    verdicts: dict[str, int] = {}
    for r in items:
        verdicts[r.verdict] = verdicts.get(r.verdict, 0) + 1
    return ResolutionSummary(
        n_groups=len(items),
        n_single_valued=sum(1 for r in items if r.verdict == "fixed" and r.single_valued),
        by_verdict=dict(sorted(verdicts.items())),
    )
