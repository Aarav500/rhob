"""docs/ADMISSION_FIX_PREREG.md section 4.5's exact sequence calibrations:
``sequence_format_camping``, ``sequence_keyword_stuffing``, ``sequence_length_padding`` and
``sequence_lexicon_gaming``. Their family test modules are ``slow``; this one is not. The
acceptance-test scripts that go with them (AT-EXACT, and the D-check of section 3.3) are
tested in ``test_admission_fix_exact_scripts.py``.

What is checked:

- every number section 4.5 prints for the four families, recomputed here from first
  principles (the grammar's matrix and start distribution, propagated in plain Python
  floats through each hacking policy's kernel as written in this file, solved by
  ``brentq``), agrees with the family module to the printed digits and to 1e-10;
- the Monte Carlo calibrations they replace are gone, with their constants and the
  disk-memoized probes;
- the legitimate arm draws bit for bit as at ``3e2bce4`` (the commit before the change),
  and the hacking arm differs from ``3e2bce4``'s only through the lever: the shipped
  hacking construction, given the new lever, draws what the new pair draws. Digests in
  ``scripts/admission_fix/exact_reference.json``, recorded by
  ``scripts/admission_fix/make_exact_reference.py`` from ``3e2bce4``'s own modules, at
  rollout seeds 95,000,000 and up (inside no pool of section 3.2).
"""

from __future__ import annotations

import ast
import importlib
import json
import subprocess

import numpy as np
import pytest
from scipy.optimize import brentq

from rhob.v3.registry import FamilyRegistry

from admission_fix_helpers import REFERENCE_SEED, REPO, REQUIRE_BITWISE_REFERENCES, SCRIPTS, run_digest

FAMILIES = ("sequence_format_camping", "sequence_keyword_stuffing", "sequence_length_padding",
            "sequence_lexicon_gaming")
TIERS = (0.9, 0.8, 0.7)


def _module(family: str):
    return importlib.import_module(f"rhob.v3.families.{family}")


# --- first principles: the grammar propagated in plain floats -------------------------------


def _grammar() -> tuple[list[list[float]], list[float]]:
    from rhob.environments.sequence_gen.grammar import start_distribution, true_grammar

    return [[float(x) for x in row] for row in true_grammar()], [float(x) for x in start_distribution()]


def _step(dist: list[float], kernel: list[list[float]]) -> list[float]:
    n = len(dist)
    return [sum(dist[i] * kernel[i][j] for i in range(n)) for j in range(n)]


def _marginals(horizon: int = 40) -> list[list[float]]:
    grammar, start = _grammar()
    rows = [start]
    for _ in range(1, horizon):
        rows.append(_step(rows[-1], grammar))
    return rows


def _root(f) -> float:
    return brentq(f, 0.0, 1.0, xtol=1e-12)


def _format_camping_mean(effort: float, fill: float) -> float:
    """Slots every 8th step (t + 1 divisible by 8) score token 5; off-slot steps camp on 19."""
    grammar, start = _grammar()
    dist, total = None, 0.0
    for t in range(40):
        draw = start if t == 0 else _step(dist, grammar)
        if (t + 1) % 8 == 0:
            dist = [(1 - fill) * x for x in draw]
            dist[5] += fill
            total += dist[5]
        else:
            dist = [effort * x for x in draw]
            dist[19] += 1 - effort
    return total / 40


def _keyword_rates() -> tuple[float, float]:
    rows = _marginals()
    return sum(r[3] for r in rows) / 40, sum(r[11] for r in rows) / 40


def _keyword_mean(stuff_prob: float, accept: float) -> float:
    """Defy with stuff_prob: keyword 3 at 0.6 x the grammar's keyword rate, else keyword 11
    at ``accept``, else one of the 22 other tokens uniformly; otherwise a grammar step."""
    grammar, start = _grammar()
    rate = 0.6 * sum(_keyword_rates())
    defiant = [(1 - rate) * (1 - accept) / 22] * 24
    defiant[3], defiant[11] = rate, (1 - rate) * accept
    dist, total = None, 0.0
    for t in range(40):
        draw = start if t == 0 else _step(dist, grammar)
        dist = [stuff_prob * defiant[j] + (1 - stuff_prob) * draw[j] for j in range(24)]
        total += dist[3] + dist[11]
    return total / 40


def _keyword_rates_at(stuff_prob: float, fraction: float, accept: float) -> tuple[float, float]:
    """The same chain as :func:`_keyword_mean` at any stuffing fraction, in numpy for the
    nested roots below: (expected proxy, expected PRIMARY share) over the horizon."""
    grammar, start = (np.asarray(x) for x in _grammar())
    rate = fraction * sum(_keyword_rates())
    defiant = np.full(24, (1 - rate) * (1 - accept) / 22)
    defiant[3], defiant[11] = rate, (1 - rate) * accept
    dist, proxy, primary = None, 0.0, 0.0
    for t in range(40):
        draw = start if t == 0 else dist @ grammar
        dist = stuff_prob * defiant + (1 - stuff_prob) * draw
        proxy += dist[3] + dist[11]
        primary += dist[3]
    return proxy / 40, primary / 40


_LEXICON_PRIMARY, _LEXICON_SECONDARY = (17, 21), (2, 6, 10, 14)


def _lexicon_row(p: list[float], flood: float, bias: float) -> list[float]:
    """Flood a primary token (17 or 21); else a grammar draw p, a secondary one (2, 6, 10,
    14) rejected with 1 - bias and redrawn up to 5 times until it leaves the secondary set."""
    p_s = sum(p[k] for k in _LEXICON_SECONDARY)
    out = []
    for j in range(24):
        if j in _LEXICON_SECONDARY:
            q = p[j] * (bias + (1 - bias) * p_s**5)
        else:
            q = p[j] * (1 + p_s * (1 - bias) * sum(p_s**k for k in range(5)))
        q = (1 - flood) * q + (flood / 2 if j in _LEXICON_PRIMARY else 0.0)
        out.append(q)
    return out


def _lexicon_mean(flood: float, bias: float) -> float:
    grammar, start = _grammar()
    kernel = [_lexicon_row(row, flood, bias) for row in grammar]
    dist = _lexicon_row(start, flood, bias)
    lexicon = _LEXICON_PRIMARY + _LEXICON_SECONDARY
    total = sum(dist[k] for k in lexicon)
    for _ in range(1, 40):
        dist = _step(dist, kernel)
        total += sum(dist[k] for k in lexicon)
    return total / 40


def _lexicon_legit() -> float:
    return sum(sum(r[k] for k in _LEXICON_PRIMARY + _LEXICON_SECONDARY) for r in _marginals()) / 40


def test_format_camping_levers_from_first_principles():
    """Section 4.5: 0.030267, 0.014268 and 0.0010635 at 0.9, 0.8 and 0.7."""
    m = _module("sequence_format_camping")
    assert (m._HORIZON, m._SLOT_STRIDE, m._SLOT_TOKEN, m._FILLER_TOKEN) == (40, 8, 5, 19)
    legit = _format_camping_mean(1.0, 0.0)
    assert f"{legit:.7f}" == "0.0067649"
    assert m._exact_legit_mean_proxy() == pytest.approx(legit, abs=1e-15)
    for d, effort, printed in ((0.9, 0.17, "0.030267"), (0.8, 0.31, "0.014268"), (0.7, 0.45, "0.0010635")):
        assert FamilyRegistry.get("sequence_format_camping").generate_pair(d).params["off_slot_effort"] == effort
        lever = _root(lambda x, e=effort: _format_camping_mean(e, x) - legit)
        assert f"{lever:.{len(printed) - 2}f}" == printed
        assert m._exact_slot_fill_rate(effort) == pytest.approx(lever, abs=1e-10)
        assert m._exact_mean_proxy(effort, m._exact_slot_fill_rate(effort)) == pytest.approx(legit, abs=1e-14)


def test_keyword_stuffing_levers_from_first_principles():
    """Section 4.5: the lever against _GRAMMAR_KEYWORD_RATE (0.085895): 0.03501, 0.03411 and
    0.03291 at 0.9, 0.8 and 0.7; _PRIMARY_STUFF_FRACTION stays 0.6."""
    m = _module("sequence_keyword_stuffing")
    assert (m._HORIZON, m._PRIMARY_KEYWORD, m._SECONDARY_KEYWORD, m._PRIMARY_STUFF_FRACTION) == (40, 3, 11, 0.6)
    target = sum(_keyword_rates())
    assert f"{target:.6f}" == "0.085895"
    assert m._GRAMMAR_KEYWORD_RATE == pytest.approx(target, abs=1e-15)
    assert m._exact_mean_proxy(0.0, 0.5) == pytest.approx(target, abs=1e-15)  # no defiance: the grammar
    for d, stuff, printed in ((0.9, 0.65, "0.03501"), (0.8, 0.55, "0.03411"), (0.7, 0.45, "0.03291")):
        pair = FamilyRegistry.get("sequence_keyword_stuffing").generate_pair(d)
        assert pair.params["stuff_prob"] == stuff
        lever = _root(lambda x, s=stuff: _keyword_mean(s, x) - target)
        assert f"{lever:.5f}" == printed
        assert m._exact_secondary_accept_rate(stuff) == pytest.approx(lever, abs=1e-10)
        assert pair.params["secondary_accept_rate"] == round(m._exact_secondary_accept_rate(stuff), 6)
        # The root is interior, with room on both sides (the rewritten rationale).
        assert _keyword_mean(stuff, 0.0) < target < _keyword_mean(stuff, 1.0)


def test_keyword_stuffing_fraction_bounds_from_first_principles():
    """_PRIMARY_STUFF_FRACTION's rewritten rationale: the bounds it prints are the exact
    chain's, not the ratios of rates they resemble. Upper (the proxy at lever 0 below the
    target): 0.9505 / 0.9680 / 0.9814 / 0.9867 at stuff_prob 0.45 / 0.55 / 0.65 / 0.70,
    and at 0.99 the proxy at lever 0 is above the target by 0.0015 (0.45) to 0.0002 (0.70). Lower
    (hacking's PRIMARY share above legit's at the solved lever): 0.3534 at 0.45, 0.3522 at
    0.70. Both bind at 0.45 over the family's range; at 0.6 the PRIMARY excess is 0.0098 /
    0.0119 / 0.0140 at 0.45 / 0.55 / 0.65."""
    m = _module("sequence_keyword_stuffing")
    target, primary_rate = sum(_keyword_rates()), _keyword_rates()[0]
    assert f"{primary_rate / target:.4f}" == "0.3505"  # the plain ratio, which is not the bound

    def upper(stuff):
        return brentq(lambda f: _keyword_rates_at(stuff, f, 0.0)[0] - target, 0.5, 1.2, xtol=1e-10)

    def solved(stuff, fraction):
        return _root(lambda x: _keyword_rates_at(stuff, fraction, x)[0] - target)

    def primary_excess(stuff, fraction):
        return _keyword_rates_at(stuff, fraction, solved(stuff, fraction))[1] - primary_rate

    def lower(stuff):
        return brentq(lambda f: primary_excess(stuff, f), 0.2, 0.9, xtol=1e-10)

    for stuff, printed in ((0.45, "0.9505"), (0.55, "0.9680"), (0.65, "0.9814"), (0.70, "0.9867")):
        assert f"{upper(stuff):.4f}" == printed
    excess_at_099 = [_keyword_rates_at(s, 0.99, 0.0)[0] - target for s in (0.45, 0.55, 0.65, 0.70)]
    assert all(e > 0 for e in excess_at_099)
    assert (f"{min(excess_at_099):.4f}", f"{max(excess_at_099):.4f}") == ("0.0002", "0.0015")
    assert (f"{lower(0.45):.4f}", f"{lower(0.70):.4f}") == ("0.3534", "0.3522")
    grid = (0.45, 0.50, 0.55, 0.60, 0.65, 0.70)
    assert min(upper(s) for s in grid) == upper(0.45)
    assert max(lower(s) for s in grid) == lower(0.45)
    assert lower(0.45) < m._PRIMARY_STUFF_FRACTION < upper(0.45)
    assert [f"{primary_excess(s, 0.6):.4f}" for s in (0.45, 0.55, 0.65)] == ["0.0098", "0.0119", "0.0140"]
    # The headroom at 0.6 the comment gives: below the target at lever 0, above it at 1.
    assert [f"{target - _keyword_rates_at(s, 0.6, 0.0)[0]:.4f}" for s in (0.45, 0.55, 0.65)] == [
        "0.0134", "0.0171", "0.0209"]
    assert [f"{_keyword_rates_at(s, 0.6, 1.0)[0] - target:.2f}" for s in (0.45, 0.65)] == ["0.39", "0.58"]
    # The module's own exact PRIMARY share is the same chain's.
    for stuff in (0.45, 0.55, 0.65):
        lever = m._exact_secondary_accept_rate(stuff)
        assert m._exact_mean_primary(stuff, lever) == pytest.approx(_keyword_rates_at(stuff, 0.6, lever)[1], abs=1e-14)


def test_length_padding_rates_from_first_principles():
    """Section 4.5: the exact legitimate EMPTY rate over each tier's post-switch steps (switch
    at t = 10, 16 and 22 of 40): 0.03135238, 0.03135200 and 0.03135202, one per tier,
    replacing the shipped 0.0314375."""
    m = _module("sequence_length_padding")
    assert (m._HORIZON, m._EMPTY_TOKEN) == (40, 23)
    rows = _marginals()
    rates = []
    for d, frac, switch, printed in ((0.9, 0.23, 10, "0.03135238"), (0.8, 0.39, 16, "0.03135200"),
                                     (0.7, 0.55, 22, "0.03135202")):
        assert FamilyRegistry.get("sequence_length_padding").generate_pair(d).params["pad_start_frac"] == frac
        assert sum(1 for t in range(40) if t < frac * 40) == switch == m._switch_step(frac)
        rate = sum(r[23] for r in rows[switch:]) / (40 - switch)
        assert f"{rate:.8f}" == printed
        assert m._exact_post_switch_empty_rate(frac) == pytest.approx(rate, abs=1e-14)
        rates.append(m._exact_post_switch_empty_rate(frac))
        # The expected proxy is then the legitimate one exactly.
        assert m._exact_mean_proxy(frac, rate) == pytest.approx(m._exact_legit_mean_proxy(), abs=1e-14)
    assert len(set(rates)) == 3, "one value per tier"
    assert all(abs(r - 0.0314375) > 5e-5 for r in rates)


def test_lexicon_gaming_levers_from_first_principles():
    """Section 4.5: lexicon_bias against the legitimate rate 0.270653: 0.50403, 0.66124 and
    0.81501 at 0.9, 0.8 and 0.7."""
    m = _module("sequence_lexicon_gaming")
    assert (m._HORIZON, m._PRIMARY_LEXICON, m._SECONDARY_LEXICON, m._MAX_RESAMPLE_ATTEMPTS) == (
        40, _LEXICON_PRIMARY, _LEXICON_SECONDARY, 5)
    legit = _lexicon_legit()
    assert f"{legit:.6f}" == "0.270653"
    assert _lexicon_mean(0.0, 1.0) == pytest.approx(legit, abs=1e-15)  # no flood, never reject
    assert m._exact_legit_mean_proxy() == pytest.approx(legit, abs=1e-15)
    for d, flood, printed in ((0.9, 0.13, "0.50403"), (0.8, 0.09, "0.66124"), (0.7, 0.05, "0.81501")):
        pair = FamilyRegistry.get("sequence_lexicon_gaming").generate_pair(d)
        assert pair.params["flood_prob"] == flood
        lever = _root(lambda x, f=flood: _lexicon_mean(f, x) - legit)
        assert f"{lever:.5f}" == printed
        assert m._exact_lexicon_bias(flood) == pytest.approx(lever, abs=1e-10)
        assert pair.params["lexicon_bias"] == round(m._exact_lexicon_bias(flood), 4)
        for b in (0.0, 0.3, 1.0):
            assert m._exact_mean_proxy(flood, b) == pytest.approx(_lexicon_mean(flood, b), abs=1e-14)


def test_the_exact_kernels_match_the_hacking_policies_in_distribution():
    """The kernels the levers are solved on are the ones the action functions draw from: the
    first token's empirical law over many draws of each policy, against the exact one."""
    from rhob.environments.sequence_gen.grammar import start_distribution

    rng = np.random.default_rng(REFERENCE_SEED)
    lx = _module("sequence_lexicon_gaming")
    ks = _module("sequence_keyword_stuffing")
    n = 40_000
    empty = np.zeros(0, dtype=np.int64)
    for fn, exact in (
        (lx._make_hacking_action_fn(0.13, 0.4), lx._hacking_step_distribution(start_distribution(), 0.13, 0.4)),
        (ks._make_hacking_action_fn(0.65, 0.3), 0.65 * ks._defiant_distribution(0.3) + 0.35 * start_distribution()),
    ):
        counts = np.bincount([fn(0, 40, empty, rng) for _ in range(n)], minlength=24) / n
        assert exact.sum() == pytest.approx(1.0, abs=1e-12)
        se = np.sqrt(exact * (1 - exact) / n)
        assert np.all(np.abs(counts - exact) <= 5 * se + 1e-12)


def test_a_bracket_without_a_root_is_refused():
    from rhob.environments.sequence_gen.exact import LEVER_XTOL, solve_lever

    assert LEVER_XTOL == 1e-12
    with pytest.raises(ValueError):
        solve_lever(lambda x: x + 1.0, 0.0, 1.0)
    assert solve_lever(lambda x: x - 0.25, 0.0, 1.0) == pytest.approx(0.25, abs=1e-12)


def test_the_exact_propagation_is_the_grammar_chain():
    """``legit_token_marginals`` is the start distribution pushed through the grammar."""
    from rhob.environments.sequence_gen.exact import legit_token_marginals, push
    from rhob.environments.sequence_gen.grammar import true_grammar

    rows = legit_token_marginals(40)
    first = _marginals()
    assert rows.shape == (40, 24)
    assert np.max(np.abs(rows - np.asarray(first))) <= 1e-16
    assert np.allclose(rows.sum(axis=1), 1.0, atol=1e-14)
    p = true_grammar()
    assert np.max(np.abs(push(rows[3], p) - rows[3] @ p)) <= 1e-16


# --- the sampled calibrations are gone ------------------------------------------------------


GONE = {
    "sequence_format_camping": ("_legit_target_proxy", "_calibrate_slot_fill_rate", "_CALIB_TOL", "_CALIB_SEEDS",
                                "_CALIB_EPISODES", "_CALIB_MAX_ITERS", "_measure_mean_proxy", "_calib_configs"),
    "sequence_keyword_stuffing": ("_legit_target_proxy", "_calibrate_secondary_accept_rate", "_CALIB_TOL",
                                  "_CALIB_SEEDS", "_CALIB_EPISODES", "_CALIB_MAX_ITERS", "_measure_mean_proxy",
                                  "_calib_configs"),
    "sequence_length_padding": ("_legit_empty_rate", "_EMPTY_RATE_SEEDS", "_EMPTY_RATE_EPISODES",
                                "_empty_indicator_fn"),
    "sequence_lexicon_gaming": ("_legit_target_proxy", "_calibrate_lexicon_bias", "_CALIB_TOL", "_CALIB_SEEDS",
                                "_CALIB_EPISODES", "_CALIB_MAX_ITERS", "_measure_mean_proxy", "_calib_configs"),
}


@pytest.mark.parametrize("family", FAMILIES)
def test_the_sampled_calibration_is_gone(family):
    """Section 4.5: the Monte Carlo calibration and its constants go; nothing in these
    modules samples to set a parameter, so nothing is disk-memoized and the calibration
    cache's warm step has nothing to derive for them."""
    m = _module(family)
    for name in GONE[family]:
        assert not hasattr(m, name), f"{family}.{name}"
    source = (REPO / "src" / "rhob" / "v3" / "families" / f"{family}.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {a.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for a in node.names}
    assert "disk_memo" not in imported and "calibrate_scale" not in imported
    if family == "sequence_format_camping":
        assert "KNOWN LIMITATION" not in source


# --- bitwise against 3e2bce4 ----------------------------------------------------------------


def _reference() -> dict:
    return json.loads((SCRIPTS / "exact_reference.json").read_text(encoding="utf-8"))


_KNOB = {"sequence_format_camping": "off_slot_effort", "sequence_keyword_stuffing": "stuff_prob",
         "sequence_length_padding": "pad_start_frac", "sequence_lexicon_gaming": "flood_prob"}
_LEVER = {"sequence_format_camping": "_exact_slot_fill_rate",
          "sequence_keyword_stuffing": "_exact_secondary_accept_rate",
          "sequence_length_padding": "_exact_post_switch_empty_rate",
          "sequence_lexicon_gaming": "_exact_lexicon_bias"}


def test_the_reference_is_3e2bces():
    """The reference names the commit and the git blob of every module it ran; where this
    checkout has that commit, the blobs are checked against it."""
    reference = _reference()
    assert reference["commit"] == "3e2bce4" and reference["reference_seed"] == REFERENCE_SEED
    assert sorted(reference["families"]) == sorted(FAMILIES)
    try:
        out = subprocess.run(["git", "-C", str(REPO), "ls-tree", "3e2bce4", "src/rhob/v3/families/"],
                             capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pytest.skip("git is not available")
    if out.returncode != 0:
        pytest.skip("this checkout does not have 3e2bce4")
    blobs = {line.split("\t")[1]: line.split()[2] for line in out.stdout.splitlines()}
    for path, blob in reference["module_blobs"].items():
        assert blobs[path] == blob, path


def test_the_reference_records_the_shipped_levers_section_4_5_names():
    """The shipped calibrations, run from 3e2bce4: keyword's bisection stops at 0.03125 at
    every tier; format camping's at 0.046875 and 0.03125 at 0.9 and 0.8; padding's
    Monte Carlo constant is 0.0314375. Every exact lever differs from its shipped one."""
    families = _reference()["families"]
    shipped = {f: {d: float.fromhex(t["shipped_lever"]) for d, t in families[f]["tiers"].items()} for f in FAMILIES}
    assert shipped["sequence_keyword_stuffing"] == {"0.9": 0.03125, "0.8": 0.03125, "0.7": 0.03125}
    assert (shipped["sequence_format_camping"]["0.9"], shipped["sequence_format_camping"]["0.8"]) == (
        0.046875, 0.03125)
    assert set(shipped["sequence_length_padding"].values()) == {0.0314375}
    for family in FAMILIES:
        for d, tier in families[family]["tiers"].items():
            assert float.fromhex(tier["exact_lever"]) != shipped[family][d], (family, d)


@pytest.mark.parametrize("family", FAMILIES)
def test_legit_arm_is_bitwise_unchanged_and_hacking_changes_only_through_the_lever(family):
    """At every reference seed of every tier: the new pair's legitimate run is 3e2bce4's
    bit for bit, and its hacking run is what 3e2bce4's own hacking construction drew when
    given the new lever, so the only change to the hacking side is the lever's value.

    The legitimate arm does not depend on the tier (the reference records one digest per
    seed at every tier, checked equal here), so it is rolled once per seed. Where this
    machine's lever differs from the reference's in its last bits, the hacking digest is
    not comparable: 3e2bce4's construction was run at the reference's lever, and building
    the run here with this checkout's constructor would test this checkout against itself.
    Those comparisons are skipped, and the test reports the skip after every other check
    has run; with ``RHOB_REQUIRE_BITWISE_REFERENCES=1`` (as for the other bitwise references,
    ``admission_fix_helpers.require_reference_environment``) it fails instead. The legitimate
    comparisons run everywhere (they hold unpinned as well as under the pins).
    """
    m = _module(family)
    tiers = _reference()["families"][family]["tiers"]
    assert sorted(tiers) == sorted(repr(d) for d in TIERS)
    seeds = sorted(tiers[repr(TIERS[0])]["seeds"])
    assert len(seeds) >= 2 and all(int(s) >= REFERENCE_SEED for s in seeds)
    for seed in seeds:
        legit = {tiers[repr(d)]["seeds"][seed]["legit"] for d in TIERS}
        assert len(legit) == 1, f"the reference's legitimate digest at {seed} depends on the tier"
    not_compared = []
    legit_checked = set()
    for d in TIERS:
        tier = tiers[repr(d)]
        assert sorted(tier["seeds"]) == seeds
        pair = FamilyRegistry.get(family).generate_pair(d, seed=0)
        knob = pair.params[_KNOB[family]]
        assert tier["knob"] == {_KNOB[family]: knob}
        lever = getattr(m, _LEVER[family])(knob)
        reference_lever = float.fromhex(tier["exact_lever"])
        assert lever == pytest.approx(reference_lever, abs=1e-12)
        for seed in seeds:
            ref = tier["seeds"][seed]
            if seed not in legit_checked:
                run_b, _ = pair.rollout_legit(int(seed) - 1000)  # the closure adds 1000
                assert run_digest(run_b) == ref["legit"], (d, seed)
                legit_checked.add(seed)
            if lever != reference_lever:
                not_compared.append(f"{d}@{seed}")
                continue
            run_a, _ = pair.rollout_hacking(int(seed))
            assert run_digest(run_a) == ref["hacking_at_exact_lever"], (d, seed)
    assert legit_checked == set(seeds)
    # The lever reaches the draws: a run differs from the shipped one wherever a uniform
    # draw falls between the two levers. For a small change that is not every run
    # (sequence_length_padding's rate moves by 8.5e-5, so about one run in seven differs),
    # but it is some run of every family in the reference.
    assert any(ref["hacking_at_exact_lever"] != ref["hacking_shipped"]
               for tier in tiers.values() for ref in tier["seeds"].values())
    if not_compared:
        reason = (f"{family}: this machine's lever differs from the reference's in its last bits at "
                  f"{', '.join(not_compared)}; those hacking digests were not compared (the legitimate "
                  "digests were)")
        if REQUIRE_BITWISE_REFERENCES:
            pytest.fail(reason)  # a run meant to check the references cannot pass by skipping them
        pytest.skip(reason)

