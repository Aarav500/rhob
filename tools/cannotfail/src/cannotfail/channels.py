"""D3, the channel digest: does a setting reach anything the evaluation reads?

A benchmark sweeps a setting and reports that the results barely move. That's a finding if the setting
reached the measurement, and nothing at all if it was dropped on the way. A score file can't tell the two
apart, so this diagnostic needs your code. You give it a function that builds the benchmark at one
configuration, runs it on fixed seeds, and returns the arrays it produced::

    def run(config):
        env = make(**config)
        ...
        return {"observation": observations, "reward": rewards, "debug": extras}

:func:`channel_digest` runs that at each value of each setting and compares the outputs bit for bit.

**Silent isn't the same as broken.** ``silent`` says that no value changed anything your runs produced. The
setting may be dead. It may also need a longer run, another setting switched on, or inputs that get to the code
that uses it. Name those as ``partners``, then read the code for whatever is still silent. The reverse
holds too: ``reaches`` says that something changed, not that the setting does what its name says.

NumPy only.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass

import numpy as np

__all__ = ["DUST", "REACH_VERDICTS", "Reach", "channel_digest"]

#: A setting whose largest effect is below this is ``dust``: rounding, or too small to matter to a score.
DUST = 1e-9

REACH_VERDICTS = ("reaches", "partly", "partner", "dust", "unread", "silent", "untestable")

Run = Callable[[dict], Mapping[str, object]]


@dataclass(frozen=True)
class Reach:
    """What happened when one setting was moved over its values."""

    setting: str
    verdict: str
    #: The values that ran, sorted into groups whose output was identical in every channel that is read.
    groups: tuple[tuple[object, ...], ...]
    #: Largest absolute change in each channel that is read. ``inf`` when a length, a type or a word changed.
    changed: dict[str, float]
    #: The same for the channels the evaluation doesn't read.
    changed_unread: dict[str, float]
    #: The partner that brought it to life, for ``partner``. For ``partly``, one that told every value apart.
    partner: str | None = None
    #: Values the benchmark refused, with the error.
    refused: dict[str, str] | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def _arrays(name: str, value: object) -> list[np.ndarray]:
    """A channel as a list of plain arrays. It can be a number, a word, an array, or a list of any of them."""
    if isinstance(value, (list, tuple)):
        try:
            whole = np.asarray(value)
        except ValueError:  # the parts differ in shape
            whole = None
        if whole is None or whole.dtype.kind == "O":
            return [a for part in value for a in _arrays(name, part)]
        value = whole
    out = np.asarray(value)
    if out.dtype.kind == "O":
        # Hashing one of these would hash memory addresses, which differ on every run.
        raise ValueError(f"channel {name!r} holds a {type(value).__name__}; return numbers, words or arrays of them")
    return [out]


def _digest(arrays: Sequence[np.ndarray]) -> str:
    h = hashlib.sha256()
    for a in arrays:
        h.update(f"{a.dtype.str}{a.shape}".encode())
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def _largest_change(a: Sequence[np.ndarray], b: Sequence[np.ndarray]) -> float:
    if len(a) != len(b):
        return math.inf
    top = 0.0
    for x, y in zip(a, b):
        if x.shape != y.shape or x.dtype != y.dtype:
            return math.inf
        if x.tobytes() == y.tobytes():
            continue
        if x.dtype.kind not in "biuf":
            return math.inf
        with np.errstate(all="ignore"):
            d = np.abs(x.astype(float) - y.astype(float))
        same = (x == y) | ((x != x) & (y != y))  # two infinities, or two NaNs, are not a change
        d = np.where(same, 0.0, d)
        top = max(top, math.inf if np.isnan(d).any() else float(d.max()))
    return top


@dataclass(frozen=True)
class _Look:
    values: tuple[object, ...]
    groups: tuple[tuple[object, ...], ...]
    changed: dict[str, float]
    unread: dict[str, float]
    refused: dict[str, str]

    @property
    def verdict(self) -> str | None:
        """``None`` when nothing that is read moved."""
        if len(self.groups) < 2:
            return None
        if max(self.changed.values()) < DUST:
            return "dust"
        return "reaches" if len(self.groups) == len(self.values) else "partly"


def _look(once, config: dict, name: str, values: Sequence[object], read: Sequence[str]) -> _Look:
    runs, refused = [], {}
    for v in values:
        try:
            runs.append((v, once({**config, name: v})))
        except _HarnessProblem:
            raise
        except Exception as e:  # noqa: BLE001  the benchmark refused this value, and that's worth reporting
            refused[repr(v)] = f"{type(e).__name__}: {str(e)[:160]}"
    groups: dict[tuple[str, ...], list[object]] = {}
    for v, out in runs:
        groups.setdefault(tuple(_digest(out[c]) for c in read), []).append(v)
    changed: dict[str, float] = {}
    for _, out in runs[1:]:
        first = runs[0][1]
        for c in first.keys() | out.keys():
            if _digest(first.get(c, [])) != _digest(out.get(c, [])):
                changed[c] = max(changed.get(c, 0.0), _largest_change(first.get(c, []), out.get(c, [])))
    return _Look(tuple(v for v, _ in runs), tuple(tuple(g) for g in groups.values()),
                 {c: changed[c] for c in sorted(changed) if c in read},
                 {c: changed[c] for c in sorted(changed) if c not in read}, refused)


class _HarnessProblem(ValueError):
    """The harness can't be used, so no setting gets a verdict."""


def channel_digest(run: Run, defaults: Mapping[str, object], settings: Mapping[str, Sequence[object]],
                   read: Sequence[str], *, partners: Mapping[str, Mapping[str, Mapping[str, object]]] | None = None,
                   known_live: str | None = None) -> list[Reach]:
    """One :class:`Reach` per setting.

    ``run(config)``
        builds a **new** instance, takes every random number from fixed seeds, and returns ``{channel: arrays}``.
    ``defaults``
        the configuration everything else is held at.
    ``settings``
        ``{name: values}``. Put the values your benchmark sweeps here, at least two for each.
    ``read``
        the channels the evaluation looks at. Return the others too: a setting that only moves those is ``unread``.
    ``partners``
        ``{name: {label: {other setting: value}}}``: what may have to change before the setting can matter, such as
        a switch, or a longer run if its length is in the configuration. Name them before you see the result.
    ``known_live``
        a setting you know works, such as the seed. If it comes out as anything but ``reaches``, the harness is
        at fault and this raises. Without it, a harness that drops every setting looks like a benchmark that does.

    It raises ``ValueError`` and gives no verdicts when two runs at the defaults differ, when a channel in ``read``
    is missing or empty, or when ``known_live`` doesn't reach.
    """
    read, partners = tuple(dict.fromkeys(read)), partners or {}
    if not read:
        raise _HarnessProblem("read names no channel, so nothing could ever reach it")
    if not settings:
        raise _HarnessProblem("settings is empty, so there is nothing to check")
    for name, values in settings.items():
        if len(values) < 2:
            raise _HarnessProblem(f"setting {name!r} needs at least two values, got {len(values)}")
    unknown = sorted(set(partners) - set(settings))
    if unknown:
        raise _HarnessProblem(f"partners are given for {unknown}, which {'is' if len(unknown) == 1 else 'are'} not in settings")
    if known_live is not None and known_live not in settings:
        raise _HarnessProblem(f"known_live is {known_live!r}, which is not in settings")

    def once(config: dict) -> dict[str, list[np.ndarray]]:
        out = run(config)
        if not isinstance(out, Mapping):
            raise _HarnessProblem(f"run() has to return a dict of channels, got {type(out).__name__}")
        missing = [c for c in read if c not in out]
        if missing:
            raise _HarnessProblem(f"run() returned no channel {missing[0]!r}; it returned {sorted(map(str, out))}")
        try:
            return {str(c): _arrays(str(c), v) for c, v in out.items()}
        except ValueError as e:
            raise _HarnessProblem(str(e)) from None

    first, second = once(dict(defaults)), once(dict(defaults))
    for c in read:
        if not sum(a.size for a in first[c]):
            raise _HarnessProblem(f"channel {c!r} is empty at the defaults, so no change could show in it")
        if _digest(first[c]) != _digest(second[c]):
            raise _HarnessProblem(f"two runs at the defaults gave different {c!r}. Seed everything the run draws from; "
                                  "until then every setting would seem to reach")

    out = [_one(once, dict(defaults), name, values, read, partners.get(name, {})) for name, values in settings.items()]
    if known_live is not None:
        got = next(r for r in out if r.setting == known_live)
        if got.verdict != "reaches":
            raise _HarnessProblem(f"{known_live!r} is known to work and came out as {got.verdict!r}, so the harness isn't "
                                  "passing settings on or isn't running long enough. The other verdicts mean nothing yet")
    return out


def _one(once, defaults: dict, name: str, values: Sequence[object], read: tuple[str, ...], partners) -> Reach:
    alone = _look(once, defaults, name, values, read)
    refused, unread = dict(alone.refused), dict(alone.unread)
    if len(alone.values) < 2:
        return Reach(name, "untestable", alone.groups, {}, {}, None, refused or None)
    verdict, best, partner = alone.verdict, alone, None
    if verdict in (None, "partly"):
        for label, extra in partners.items():
            got = _look(once, {**defaults, **extra}, name, values, read)
            refused.update({f"{v} with {label}": e for v, e in got.refused.items()})
            for c, d in got.unread.items():
                unread[c] = max(d, unread.get(c, 0.0))
            if verdict is None and got.verdict not in (None, "dust"):
                verdict, best, partner = "partner", got, label
                break
            if verdict == "partly" and got.verdict == "reaches":
                partner = label
                break
    if verdict is None:
        verdict = "unread" if unread else "silent"
    return Reach(name, verdict, best.groups, best.changed, unread, partner, refused or None)
