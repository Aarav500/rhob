"""D3: every verdict on a setting built to earn it, and every way a harness can make the answer worthless."""

import json
import math
from pathlib import Path

import numpy as np
import pytest

from cannotfail import channel_digest
from cannotfail.cli import main

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "walker_harness.py"
DEFAULTS = {"live": 1.0, "dead": 1.0, "switched": 1.0, "switch": False, "side": 1.0, "clip": 1.0, "tiny": 0.0, "steps": 5,
            "late": 1.0}


def run(c):
    x = np.arange(c["steps"], dtype=float) * c["live"] + (c["switched"] if c["switch"] else 0.0)
    x = x + min(c["clip"], 2.0) + c["tiny"] * 1e-12
    x[10:] += c["late"]
    return {"x": x, "debug": np.array([c["side"]])}


def one(name, values, **kw):
    got, = channel_digest(kw.pop("run", run), kw.pop("defaults", DEFAULTS), {name: values}, kw.pop("read", ["x"]), **kw)
    return got


def test_a_setting_that_works_reaches_and_says_how_far():
    r = one("live", [1.0, 2.0, 3.0])
    assert (r.verdict, r.groups, r.changed) == ("reaches", ((1.0,), (2.0,), (3.0,)), {"x": 8.0})


def test_a_dropped_setting_is_silent():
    r = one("dead", [1.0, 2.0, 50.0])
    assert (r.verdict, r.groups, r.changed, r.changed_unread) == ("silent", ((1.0, 2.0, 50.0),), {}, {})


def test_a_setting_that_only_moves_the_log_is_unread():
    r = one("side", [1.0, 2.0])
    assert (r.verdict, r.changed, r.changed_unread) == ("unread", {}, {"debug": 1.0})
    assert one("side", [1.0, 2.0], read=["x", "debug"]).verdict == "reaches"


def test_values_past_a_clip_are_grouped():
    r = one("clip", [1.0, 2.0, 3.0, 4.0])
    assert (r.verdict, r.groups) == ("partly", ((1.0,), (2.0, 3.0, 4.0)))


def test_a_change_too_small_to_matter_is_dust():
    r = one("tiny", [0.0, 1.0])
    assert r.verdict == "dust" and 0 < r.changed["x"] < 1e-9


def test_a_partner_brings_it_to_life_and_is_named():
    assert one("switched", [1.0, 2.0]).verdict == "silent"
    r = one("switched", [1.0, 2.0], partners={"switched": {"switch on": {"switch": True}}})
    assert (r.verdict, r.partner, len(r.groups)) == ("partner", "switch on", 2)


def test_a_longer_run_is_a_partner_too():
    assert one("late", [1.0, 2.0]).verdict == "silent"
    assert one("late", [1.0, 2.0], partners={"late": {"longer": {"steps": 20}}}).partner == "longer"


def test_a_partner_that_does_not_help_leaves_it_silent():
    r = one("dead", [1.0, 2.0], partners={"dead": {"longer": {"steps": 20}, "switch on": {"switch": True}}})
    assert (r.verdict, r.partner) == ("silent", None)


def test_partly_names_a_partner_that_tells_every_value_apart():
    def clipped(c):
        return {"x": [min(c["a"], c["top"])]}
    kw = dict(run=clipped, defaults={"a": 1, "top": 2})
    assert one("a", [1, 2, 3], **kw).verdict == "partly"
    r = one("a", [1, 2, 3], partners={"a": {"no clip": {"top": 9}}}, **kw)
    assert (r.verdict, r.partner, r.groups) == ("partly", "no clip", ((1,), (2, 3)))


def test_refused_values_are_reported_and_one_left_is_untestable():
    def picky(c):
        if c["n"] < 0:
            raise RuntimeError("n must not be negative")
        return {"x": [c["n"]]}
    r = one("n", [1, 2, -1], run=picky, defaults={"n": 1})
    assert r.verdict == "reaches" and r.refused == {"-1": "RuntimeError: n must not be negative"}
    assert one("n", [1, -1, -2], run=picky, defaults={"n": 1}).verdict == "untestable"


@pytest.mark.parametrize("a, b, change", [
    ([1.0, np.nan], [2.0, np.nan], 1.0),            # a NaN in both is not a change
    ([1.0, np.nan], [1.0, 3.0], math.inf),          # one that appears is
    ([np.inf, 1.0], [np.inf, 1.5], 0.5),
    ([1.0], [1.0, 1.0], math.inf),
    ([1], [1.0], math.inf),                         # a type that changes
    (["left"], ["down"], math.inf),
    ([[1.0], [1.0, 2.0]], [[1.0], [1.0, 2.5]], 0.5),  # parts of different length
    ([True, False], [True, True], 1.0),
])
def test_how_far_a_channel_moved(a, b, change):
    r = one("v", [0, 1], run=lambda c: {"x": [a, b][c["v"]]}, defaults={"v": 0})
    assert (r.verdict, r.changed) == ("reaches", {"x": change})


def test_a_sign_of_zero_is_dust_and_not_a_reach():
    assert one("v", [0, 1], run=lambda c: {"x": [[0.0], [-0.0]][c["v"]]}, defaults={"v": 0}).verdict == "dust"


@pytest.mark.parametrize("bad, words", [
    (lambda c: {"x": np.random.default_rng().normal(size=3)}, "Seed everything"),
    (lambda c: {"y": [1]}, "no channel 'x'"),
    (lambda c: {"x": []}, "empty"),
    (lambda c: {"x": object()}, "holds a object"),
    (lambda c: {"x": [{"a": 1}]}, "holds a dict"),
    (lambda c: [1, 2], "dict of channels"),
])
def test_a_harness_that_cannot_be_trusted_gets_no_verdict(bad, words):
    with pytest.raises(ValueError, match=words):
        one("v", [0, 1], run=bad, defaults={"v": 0})


def test_a_harness_problem_at_one_value_is_not_a_refused_value():
    with pytest.raises(ValueError, match="holds a object"):
        one("v", [0, 1], run=lambda c: {"x": [1] if c["v"] == 0 else object()}, defaults={"v": 0})


@pytest.mark.parametrize("kw, words", [
    (dict(read=[]), "names no channel"),
    (dict(settings={}), "nothing to check"),
    (dict(settings={"live": [1.0]}), "at least two values"),
    (dict(partners={"lvie": {}}), "not in settings"),
    (dict(known_live="seed"), "not in settings"),
])
def test_a_call_that_could_find_nothing_is_refused(kw, words):
    call = {"settings": {"live": [1.0, 2.0]}, "read": ["x"], **kw}
    with pytest.raises(ValueError, match=words):
        channel_digest(run, DEFAULTS, call.pop("settings"), call.pop("read"), **call)


def test_a_harness_that_drops_every_setting_is_caught_by_the_one_known_to_work():
    drops = lambda c: run(DEFAULTS)  # noqa: E731
    both = {"live": [1.0, 2.0], "dead": [1.0, 2.0]}
    assert {r.verdict for r in channel_digest(drops, DEFAULTS, both, ["x"])} == {"silent"}
    with pytest.raises(ValueError, match="isn't passing settings on"):
        channel_digest(drops, DEFAULTS, both, ["x"], known_live="live")
    assert [r.verdict for r in channel_digest(run, DEFAULTS, both, ["x"], known_live="live")] == ["reaches", "silent"]


def test_run_cannot_change_the_defaults_for_the_next_setting():
    def greedy(c):
        out = run(c)
        c.clear()
        return out
    assert [r.verdict for r in channel_digest(greedy, DEFAULTS, {"live": [1.0, 2.0], "dead": [1.0, 2.0]}, ["x"])] == ["reaches", "silent"]


# --- the command

def harness(tmp_path, text):
    p = tmp_path / "h.py"
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_the_example_finds_its_planted_fault(capsys):
    assert main(["settings", str(EXAMPLE), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert {k: v["verdict"] for k, v in out["settings"].items()} == {
        "seed": "reaches", "mass": "reaches", "friction": "silent", "wind": "partner", "log_every": "unread"}
    assert out["by_verdict"]["silent"] == 1 and out["settings"]["wind"]["partner"] == "windy on"


def test_fail_on_stops_a_build_and_only_on_what_occurred(capsys):
    assert main(["settings", str(EXAMPLE), "--fail-on", "silent"]) == 1
    assert "failing on silent" in capsys.readouterr().err
    assert main(["settings", str(EXAMPLE), "--fail-on", "dust", "untestable"]) == 0


def test_no_setting_reaching_anything_is_a_warning(tmp_path, capsys):
    text = "DEFAULTS = {'a': 1}\nSETTINGS = {'a': [1, 2]}\nREAD = ['x']\ndef run(c):\n    return {'x': [1.0]}\n"
    assert main(["settings", harness(tmp_path, text)]) == 0
    assert "WARNING: no setting reached anything" in capsys.readouterr().out
    assert main(["settings", harness(tmp_path, text + "KNOWN_LIVE = 'a'\n")]) == 2
    assert "known to work" in capsys.readouterr().err


def test_an_infinite_change_is_still_valid_json(tmp_path, capsys):
    text = "DEFAULTS = {'a': 1}\nSETTINGS = {'a': [1, 2]}\nREAD = ['x']\ndef run(c):\n    return {'x': [0.0] * c['a']}\n"
    assert main(["settings", harness(tmp_path, text), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["settings"]["a"]["changed"] == {"x": None}


@pytest.mark.parametrize("text, words", [
    ("DEFAULTS = {}\n", "doesn't define run, SETTINGS, READ"),
    ("import nothing_called_this\n", "didn't run: ModuleNotFoundError"),
])
def test_a_harness_file_that_is_no_use_exits_2(tmp_path, capsys, text, words):
    assert main(["settings", harness(tmp_path, text)]) == 2
    assert words in capsys.readouterr().err


def test_a_missing_file_exits_2(capsys):
    assert main(["settings", "no_such_harness.py"]) == 2
    assert "no such file" in capsys.readouterr().err


def test_a_harness_can_import_its_neighbours_and_leaves_no_trace(tmp_path):
    import sys
    (tmp_path / "neighbour_of_h.py").write_text("X = 3.0\n", encoding="utf-8")
    text = "from neighbour_of_h import X\nDEFAULTS = {'a': 1}\nSETTINGS = {'a': [1, 2]}\nREAD = ['x']\ndef run(c):\n    return {'x': [X * c['a']]}\n"
    before = list(sys.path)
    assert main(["settings", harness(tmp_path, text), "--fail-on", "silent"]) == 0 and sys.path == before
