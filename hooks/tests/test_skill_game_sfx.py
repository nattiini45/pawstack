"""game-sfx skill tests: the action map fails maps that cannot be sourced or synced, and Lumina SFX stays a pinned link."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))


def _paw_build():
    sys.path.insert(0, str(_HOOKS_ROOT.parent / "scripts"))
    try:
        import build as paw_build
    finally:
        sys.path.pop(0)
    return paw_build


def _run_py(script: Path, args: list[str], stdin_data: str = "", cwd: str | None = None,
            env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    base = {k: v for k, v in os.environ.items() if not k.startswith("PAWSTACK_") and k != "CI"}
    base["PYTHONDONTWRITEBYTECODE"] = "1"
    if env:
        base.update(env)
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        input=stdin_data,
        cwd=cwd,
        env=base,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )


class TestGameSfxPointer(unittest.TestCase):
    """game-sfx: the action-map check fails maps that cannot be sourced or synced; Lumina SFX stays a pinned link, never bundled."""

    ROOT = _HOOKS_ROOT.parent
    SKILL = _HOOKS_ROOT.parent / "skills" / "game-sfx"
    TOOL = SKILL / "scripts" / "action_map.py"
    LUMINA_PIN = "81939e56b880532b2cb094954a50c5aa7a2ea302"
    GOOD = {
        "duration": 6.0,
        "bed": "stone courtyard at night, light rain on flagstones",
        "segments": [
            {"start": 0, "end": 1.5, "sound": "leather boots on wet flagstone"},
            {"start": 1.5, "end": 2.2, "sound": "steel sword drawn from a leather scabbard", "hero": True},
            {"start": 2.2, "end": 3.0, "silent": True},
            {"start": 3.0, "end": 4.0, "sound": "blade striking an iron shield rim, ringing", "hero": True},
            {"start": 4.0, "end": 6.0, "sound": "shield dropped onto wet stone, rattling to rest"},
        ],
    }

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_map(self, data, *args: str) -> tuple[int, dict]:
        p = self.tmp / "map.json"
        p.write_text(json.dumps(data), encoding="utf-8")
        r = _run_py(self.TOOL, [str(p), *args])
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        return r.returncode, json.loads(r.stdout)

    def edited(self, i: int, **change) -> dict:
        data = json.loads(json.dumps(self.GOOD))
        data["segments"][i].update(change)
        return data

    def test_a_clean_map_passes_with_cuts_on_boundaries(self) -> None:
        code, v = self.run_map(self.GOOD, "--cuts", "1.5,3.0")
        self.assertEqual(code, 0, v)
        self.assertEqual(v["hero_beats"], 2)

    def test_gaps_overlaps_late_ends_and_cuts_inside_a_segment_fail(self) -> None:
        code, v = self.run_map(self.edited(2, start=2.5))
        self.assertEqual((code, v["fails"]), (1, ["gap 2.2-2.5 s: decide that beat (a sound or \"silent\": true)"]))
        code, v = self.run_map(self.edited(3, start=2.9))
        self.assertIn("overlaps", v["fails"][0])
        code, v = self.run_map(self.edited(4, end=6.5))
        self.assertIn("past the 6 s picture", v["fails"][0])
        code, v = self.run_map(self.GOOD, "--cuts", "3.5")
        self.assertEqual((code, v["fails"]), (1, ["picture cut at 3.5 s falls inside a segment; put a boundary on the cut"]))
        code, v = self.run_map(self.edited(0, start=0.2))
        self.assertIn("the map starts at 0", v["fails"][0])

    def test_mix_words_empty_sounds_and_too_many_heroes_fail(self) -> None:
        code, v = self.run_map(self.edited(1, sound="epic loud sword sound"))
        self.assertEqual(code, 1)
        self.assertIn("epic, loud describe the mix or a mood", v["fails"][0])
        code, v = self.run_map(self.edited(0, sound=" "))
        self.assertIn("no sound described", v["fails"][0])
        code, v = self.run_map(self.edited(0, hero=True))
        self.assertEqual(v["fails"], ["3 hero beats: pick the one or two the audio must land"])
        code, v = self.run_map(self.edited(4, sound="shield hits stone and then a bird calls"))
        self.assertEqual(code, 0)
        self.assertIn("two events", v["warnings"][0])

    def test_bad_input_exits_2(self) -> None:
        for data, args, says in ((dict(self.GOOD, bed=""), [], "'bed' line"),
                                 (dict(self.GOOD, duration=0), [], "duration > 0"),
                                 (self.GOOD, ["--cuts", "1.5,x"], "--cuts must be seconds"),
                                 (self.GOOD, ["--cuts", "9"], "outside the picture")):
            p = self.tmp / "m.json"
            p.write_text(json.dumps(data), encoding="utf-8")
            r = _run_py(self.TOOL, [str(p), *args])
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn(says, r.stderr)

    def test_lumina_is_a_pinned_link_and_nothing_from_its_bank_ships(self) -> None:
        body = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(self.LUMINA_PIN, body)
        for needle in ("npx skills add", "recipes/", "sources/recordings.json", "`look-change`", "`paid-spend` (ops-and-platform pack)",
                       "`media-qa` (game-and-media pack)", "scripts/action_map.py"):
            self.assertIn(needle, body, needle)
        shipped = sorted(p.relative_to(self.SKILL).as_posix() for p in self.SKILL.rglob("*") if p.is_file())
        self.assertEqual(shipped, ["NOTICE.md", "SKILL.md", "scripts/action_map.py"])
        for f in shipped:
            text = (self.SKILL / f).read_text(encoding="utf-8")
            self.assertNotIn("LuminaBench contributors", text, f"{f} must not carry Lumina's licence: nothing of it is copied")
        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2026 Sonilo", notice)
        self.assertIn("d903cb4683da25af6f53bf17eb75f37a546e0123", notice)
        self.assertIn("game-sfx", _paw_build().load_packs(self.ROOT)["packs"]["audio-dev"]["skills"])
        third = (self.ROOT / "third_party" / "sonilo-skills.md").read_text(encoding="utf-8")
        self.assertIn("LuminaBench/lumina-sfx", third)
        self.assertIn("sonilo-ai/skills", third)

    def test_frame_derived_cuts_one_frame_apart_pass_whichever_frame_rounds_up(self) -> None:
        for boundary_frame in (58, 59, 60, 61):
            boundary = boundary_frame / 30
            data = json.loads(json.dumps(self.GOOD))
            data["segments"] = [
                {"start": 0, "end": boundary, "sound": "leather boots on wet flagstone"},
                {"start": boundary, "end": 6.0, "sound": "shield dropped onto wet stone, rattling to rest"},
            ]
            code, v = self.run_map(data, "--cuts", f"{boundary + 1 / 30:.9f}", "--fps", "30")
            self.assertEqual(code, 0, (boundary, v))
            code, v = self.run_map(data, "--cuts", f"{boundary + 2 / 30:.9f}", "--fps", "30")
            self.assertEqual(code, 1, (boundary, v))
            self.assertIn("falls inside a segment", v["fails"][0])

    def test_non_finite_duration_times_or_fps_are_bad_input(self) -> None:
        p = self.tmp / "infinite.json"
        p.write_text('{"duration": 1e400, "bed": "stone courtyard", "segments": [{"start": 0, "end": 1, "sound": "boots on flagstone"}]}', encoding="utf-8")
        r = _run_py(self.TOOL, [str(p)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("duration", r.stderr)
        huge = self.tmp / "huge.json"
        huge.write_text('{"duration": 10, "bed": "stone courtyard", "segments": [{"start": ' + "9" * 400 + ', "end": 10, "sound": "boots on flagstone"}]}', encoding="utf-8")
        r = _run_py(self.TOOL, [str(huge)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("start", r.stderr)
        r = _run_py(self.TOOL, [self.tmp / "map.json", "--fps", "inf"])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("--fps", r.stderr)

    def test_a_silent_beat_that_also_names_a_sound_or_a_hero_fails(self) -> None:
        code, v = self.run_map(self.edited(2, sound="door slams shut", hero=True))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("silent" in f and "pick one" in f for f in v["fails"]), v)
        code, v = self.run_map(self.edited(2, hero=True))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("silent" in f for f in v["fails"]), v)
        code, v = self.run_map(self.edited(2, sound="door slams shut"))
        self.assertEqual(code, 1, v)
        self.assertTrue(any("silent" in f for f in v["fails"]), v)
        code, v = self.run_map(self.edited(2, silent=True))
        self.assertEqual(code, 0, v)

    def test_a_cut_more_than_one_frame_from_a_boundary_fails_at_high_frame_rates(self) -> None:
        code, v = self.run_map(self.GOOD, "--cuts", f"{2.2 + 1 / 240:.9f}", "--fps", "240")
        self.assertEqual(code, 0, v)
        code, v = self.run_map(self.GOOD, "--cuts", f"{2.2 + 2 / 240:.9f}", "--fps", "240")
        self.assertEqual(code, 1, v)
        self.assertIn("falls inside a segment", v["fails"][0])

    def test_non_boolean_silent_and_hero_flags_are_bad_input(self) -> None:
        for change, says in (({"silent": "yes"}, "'silent' must be true or false"),
                             ({"silent": 0}, "'silent' must be true or false"),
                             ({"silent": None}, "'silent' must be true or false"),
                             ({"hero": "yes"}, "'hero' must be true or false"),
                             ({"hero": 1}, "'hero' must be true or false")):
            p = self.tmp / "map.json"
            p.write_text(json.dumps(self.edited(0, **change)), encoding="utf-8")
            r = _run_py(self.TOOL, [str(p)])
            self.assertEqual(r.returncode, 2, (change, r.stdout + r.stderr))
            self.assertIn(says, r.stderr)

    def test_frame_sized_gaps_overlaps_and_picture_overruns_fail(self) -> None:
        gap = json.loads(json.dumps(self.GOOD))
        gap["segments"] = [
            {"start": 0, "end": 1.0, "sound": "leather boots on wet flagstone"},
            {"start": 1.0 + 2 / 240, "end": 6.0, "sound": "shield dropped onto wet stone, rattling to rest"},
        ]
        code, v = self.run_map(gap, "--fps", "240")
        self.assertEqual(code, 1, v)
        self.assertTrue(any(f.startswith("gap 1-") for f in v["fails"]), v)
        overlap = json.loads(json.dumps(self.GOOD))
        overlap["segments"] = [
            {"start": 0, "end": 1.0 + 2 / 240, "sound": "leather boots on wet flagstone"},
            {"start": 1.0, "end": 6.0, "sound": "shield dropped onto wet stone, rattling to rest"},
        ]
        code, v = self.run_map(overlap, "--fps", "240")
        self.assertEqual(code, 1, v)
        self.assertTrue(any("overlaps" in f for f in v["fails"]), v)
        overrun = json.loads(json.dumps(self.GOOD))
        overrun["segments"][-1]["end"] = 6.04
        code, v = self.run_map(overrun)
        self.assertEqual(code, 1, v)
        self.assertTrue(any("past the 6 s picture" in f for f in v["fails"]), v)
        exact = json.loads(json.dumps(self.GOOD))
        exact["segments"][-1]["end"] = 6.0 + 1e-12
        code, v = self.run_map(exact)
        self.assertEqual(code, 0, v)

    def test_blank_entries_in_explicit_cut_lists_are_bad_input(self) -> None:
        for value in (",", "1.5,", "", "1.5,,3.0"):
            p = self.tmp / "map.json"
            p.write_text(json.dumps(self.GOOD), encoding="utf-8")
            r = _run_py(self.TOOL, [str(p), "--cuts", value])
            self.assertEqual(r.returncode, 2, (value, r.stdout + r.stderr))
            self.assertIn("--cuts must be seconds", r.stderr)

    def test_uncovered_tail_fails_unless_explicitly_marked_silent(self) -> None:
        short_frame = json.loads(json.dumps(self.GOOD))
        short_frame["segments"][-1]["end"] = 6.0 - 1 / 30
        code, v = self.run_map(short_frame, "--fps", "30")
        self.assertEqual(code, 1, v)
        self.assertTrue(any("tail" in f or "ends at" in f for f in v["fails"]), v)
        silent_tail = json.loads(json.dumps(short_frame))
        silent_tail["segments"].append({"start": 6.0 - 1 / 30, "end": 6.0, "silent": True})
        code, v = self.run_map(silent_tail, "--fps", "30")
        self.assertEqual(code, 0, v)

    def test_near_equal_endpoints_remain_distinct_in_continuity_errors(self) -> None:
        gap = json.loads(json.dumps(self.GOOD))
        gap["segments"] = [
            {"start": 0, "end": 1.0, "sound": "leather boots on wet flagstone", "hero": True},
            {"start": 1.000001, "end": 6.0, "sound": "shield dropped onto wet stone, rattling to rest"},
        ]
        code, v = self.run_map(gap)
        self.assertEqual(code, 1, v)
        self.assertIn("1-1.000001 s", v["fails"][0])
        overlap = json.loads(json.dumps(self.GOOD))
        overlap["segments"] = [
            {"start": 0, "end": 1.000001, "sound": "leather boots on wet flagstone", "hero": True},
            {"start": 1.0, "end": 6.0, "sound": "shield dropped onto wet stone, rattling to rest"},
        ]
        code, v = self.run_map(overlap)
        self.assertEqual(code, 1, v)
        self.assertIn("1 < 1.000001 s", v["fails"][0])
        overrun = json.loads(json.dumps(self.GOOD))
        overrun["segments"][-1]["end"] = 6.000001
        code, v = self.run_map(overrun)
        self.assertEqual(code, 1, v)
        self.assertIn("6.000001 s, past the 6 s picture", v["fails"][0])

