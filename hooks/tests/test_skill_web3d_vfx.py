"""web3d-vfx skill tests: effect beat timing and tier budgets fail on planted faults, and the skill names its helper and source."""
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


class TestWeb3dVfx(unittest.TestCase):
    """web3d-vfx checks beat timing and budgets, and points to its helper, pack and source licence."""

    ROOT = _HOOKS_ROOT.parent
    SKILLS = _HOOKS_ROOT.parent / "skills"
    VFX = SKILLS / "web3d-vfx" / "scripts" / "vfx_check.py"
    SIGNATURE = [("anticipation", 200), ("telegraph", 150), ("hold", 80), ("impact", 50), ("payload", 450), ("linger", 250)]

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, data) -> str:
        p = self.tmp / name
        if isinstance(data, bytes):
            p.write_bytes(data)
        else:
            p.write_text(json.dumps(data), encoding="utf-8")
        return str(p)

    def brief(self, beats, fps: int = 60) -> str:
        return self.write("brief.json", {"fps": fps, "beats": [{"name": n, "ms": ms} for n, ms in beats]})

    def vfx(self, *args: str) -> tuple[int, dict]:
        r = _run_py(self.VFX, list(args), cwd=str(self.tmp))
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        return r.returncode, json.loads(r.stdout)

    def test_timing_fails_a_short_linger_and_passes_a_settled_one(self) -> None:
        code, v = self.vfx("timing", self.brief(self.SIGNATURE))
        self.assertEqual(code, 1)
        self.assertEqual(v["fails"], ["linger 250 ms: under 400 ms the effect pops out instead of settling"])
        good = [*self.SIGNATURE[:5], ("linger", 600)]
        code, v = self.vfx("timing", self.brief(good))
        self.assertEqual(code, 0, v)

    def test_timing_fails_a_swelling_impact_a_missing_dip_and_wrong_order(self) -> None:
        beats = [("anticipation", 200), ("telegraph", 150), ("impact", 160), ("payload", 450), ("linger", 600)]
        code, v = self.vfx("timing", self.brief(beats))
        self.assertEqual(code, 1)
        self.assertIn("signature effect lacks: hold", v["fails"])
        self.assertTrue(any(f.startswith("impact 160 ms") for f in v["fails"]), v)
        code, v = self.vfx("timing", self.brief([("impact", 40), ("anticipation", 200), ("linger", 500)]), "--kind", "hit")
        self.assertTrue(v["fails"][0].startswith("beats out of order"), v)

    def test_timing_hit_needs_only_impact_and_linger_but_a_frame_long_impact(self) -> None:
        code, v = self.vfx("timing", self.brief([("impact", 40), ("linger", 500)]), "--kind", "hit")
        self.assertEqual(code, 0, v)
        code, v = self.vfx("timing", self.brief([("impact", 20), ("linger", 500)], fps=30), "--kind", "hit")
        self.assertEqual(code, 1)
        self.assertIn("shorter than one frame", v["fails"][0])

    def test_timing_rejects_bad_briefs_as_input_errors(self) -> None:
        for data, says in (({"fps": 60, "beats": [{"name": "boom", "ms": 10}]}, "needs a name"),
                           ({"fps": 0, "beats": [{"name": "impact", "ms": 10}]}, "fps > 0"),
                           ({"fps": 60, "beats": [{"name": "impact", "ms": True}]}, "must be a number"),
                           ({"fps": 60, "beats": [{"name": "impact", "ms": 30}, {"name": "impact", "ms": 30}]}, "twice")):
            r = _run_py(self.VFX, ["timing", self.write("bad.json", data)])
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn(says, r.stderr)

    # web3d-vfx budget ----------------------------------------------------------
    def test_budget_fails_over_tier_and_a_light_left_on_at_rest(self) -> None:
        peak = self.write("peak.json", {"draw_calls": 30, "textures": 4, "texture_px": 256, "lights": 1, "fullscreen_layers": 2})
        rest = self.write("rest.json", {"draw_calls": 0, "lights_on": 0, "post_active": 0})
        code, v = self.vfx("budget", "--tier", "desktop", peak, "--idle", rest)
        self.assertEqual(code, 0, v)
        code, v = self.vfx("budget", "--tier", "mobile", peak, "--idle", rest)
        self.assertEqual((code, v["fails"]), (1, ["draw_calls 30 > 20 (mobile)"]))
        stuck = self.write("stuck.json", {"draw_calls": 0, "lights_on": 1, "post_active": 0})
        code, v = self.vfx("budget", "--tier", "desktop", peak, "--idle", stuck)
        self.assertEqual(code, 1)
        self.assertIn("lights_on = 1", v["fails"][0])
        r = _run_py(self.VFX, ["budget", "--tier", "desktop", self.write("p2.json", {"draw_calls": 3})])
        self.assertEqual(r.returncode, 2)
        self.assertIn("'textures' must be a number", r.stderr)



    def test_skill_points_to_the_helper_pack_and_source(self) -> None:
        vfx = (self.SKILLS / "web3d-vfx" / "SKILL.md").read_text(encoding="utf-8")
        for needle in ("scripts/vfx_check.py", "`look-change`", "`media-qa`", "evaluate(t)", "dispose()"):
            self.assertIn(needle, vfx)
        self.assertIn("web3d-vfx", _paw_build().load_packs(self.ROOT)["packs"]["game-and-media"]["skills"])
        notice = (self.SKILLS / "web3d-vfx" / "NOTICE.md").read_text(encoding="utf-8")
        for needle in ("Copyright (c) 2026 Majid Manzarpour", "def2d5b2525bde4cfc1a4f4be33049f7a09c60c9"):
            self.assertIn(needle, notice)
        third = (self.ROOT / "third_party" / "threejs-game-skills-and-dream-loop.md").read_text(encoding="utf-8")
        for repo in ("majidmanzarpour/threejs-game-skills", "achimala/dream-loop"):
            self.assertIn(repo, third)

    def test_timing_rejects_an_impact_longer_than_three_frames_at_high_refresh(self) -> None:
        for ms in (33, 50):
            code, v = self.vfx("timing", self.brief([("impact", ms), ("linger", 500)], fps=120), "--kind", "hit")
            self.assertEqual(code, 1, (ms, v))
            self.assertTrue(any("3 frames" in f for f in v["fails"]), (ms, v))
        for ms in (20, 25):
            code, v = self.vfx("timing", self.brief([("impact", ms), ("linger", 500)], fps=120), "--kind", "hit")
            self.assertEqual(code, 0, (ms, v))
        code, v = self.vfx("timing", self.brief([("impact", 8), ("linger", 500)], fps=120), "--kind", "hit")
        self.assertEqual(code, 1, v)
        self.assertIn("shorter than one frame", v["fails"][0])

    def test_timing_and_budget_reject_non_finite_measurements(self) -> None:
        infinite = self.tmp / "infinite.json"
        infinite.write_text('{"fps": 60, "beats": [{"name": "impact", "ms": 1e400}, {"name": "linger", "ms": 500}]}', encoding="utf-8")
        huge = self.tmp / "huge.json"
        huge.write_text('{"fps": 60, "beats": [{"name": "impact", "ms": ' + "9" * 400 + '}, {"name": "linger", "ms": 500}]}', encoding="utf-8")
        for path in (str(infinite), str(huge)):
            r = _run_py(self.VFX, ["timing", path])
            self.assertEqual(r.returncode, 2, (path, r.stdout + r.stderr))
            self.assertIn("impact", r.stderr)
        peak = self.tmp / "peak_infinite.json"
        peak.write_text('{"draw_calls": 1e400, "textures": 4, "texture_px": 256, "lights": 1, "fullscreen_layers": 2}', encoding="utf-8")
        r = _run_py(self.VFX, ["budget", "--tier", "desktop", str(peak)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("draw_calls", r.stderr)

    def test_timing_keeps_the_impact_ceiling_at_low_frame_rates(self) -> None:
        code, v = self.vfx("timing", self.brief([("impact", 100), ("linger", 500)], fps=10), "--kind", "hit")
        self.assertEqual(code, 1, v)
        self.assertTrue(any("70 ms" in f and "10 fps" in f and "cannot" in f for f in v["fails"]), v)
        for ms in (70, 40):
            code, v = self.vfx("timing", self.brief([("impact", ms), ("linger", 500)], fps=10), "--kind", "hit")
            self.assertEqual(code, 1, (ms, v))
            self.assertTrue(any("70 ms" in f and "10 fps" in f and "cannot both hold" in f for f in v["fails"]), (ms, v))
        code, v = self.vfx("timing", self.brief([("impact", 60), ("linger", 500)], fps=24), "--kind", "hit")
        self.assertEqual(code, 0, v)
        code, v = self.vfx("timing", self.brief([("impact", 75), ("linger", 500)], fps=24), "--kind", "hit")
        self.assertEqual(code, 1, v)
        self.assertTrue(any("70 ms" in f for f in v["fails"]), v)

    def test_timing_rejects_a_beat_total_that_overflows(self) -> None:
        beats = [("anticipation", 1e308), ("telegraph", 100), ("hold", 100), ("impact", 40), ("payload", 1e308), ("linger", 500)]
        r = _run_py(self.VFX, ["timing", self.brief(beats)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("finite", r.stderr)
