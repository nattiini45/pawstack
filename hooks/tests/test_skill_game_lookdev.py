"""game-lookdev skill tests: the premium/target reference, evidence byte floors and the scorecard gates."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

_HOOKS_ROOT = Path(__file__).resolve().parents[1]
if str(_HOOKS_ROOT) not in sys.path:
    sys.path.insert(0, str(_HOOKS_ROOT))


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


def _write_png(path: Path, w: int, h: int, pixel) -> None:
    """Tiny 8-bit PNG writer for fixtures; pixel(x, y) -> (r, g, b) or (r, g, b, a)."""
    import struct
    import zlib

    ctype = 6 if len(pixel(0, 0)) == 4 else 2
    rows = b"".join(b"\x00" + bytes(c for x in range(w) for c in pixel(x, y)) for y in range(h))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class TestGameLookdevPremium(unittest.TestCase):
    """game-lookdev's evidence and scorecard checks fail stubs and unmet claims, and the target-image loop keeps the owner's pick."""

    ROOT = _HOOKS_ROOT.parent
    SKILLS = _HOOKS_ROOT.parent / "skills"
    LOOK = SKILLS / "game-lookdev" / "scripts" / "lookdev_check.py"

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

    # game-lookdev evidence -----------------------------------------------------
    def test_evidence_fails_stubs_mislabelled_files_empty_json_and_gif(self) -> None:
        good_png = self.tmp / "shot.png"
        _write_png(good_png, 64, 64, lambda x, y: ((x * 37) % 256, (y * 91) % 256, (x * y) % 256))
        self.assertGreaterEqual(good_png.stat().st_size, 1024)
        files = {
            "stub.png": b"\x89PNG\r\n\x1a\n" + b"\0" * 20,
            "fake.mp4": b"\0" * 2048,
            "real.mp4": b"\0\0\0\x20ftypisom" + b"\0" * 2048,
            "empty.json": b"{}",
            "clip.gif": b"GIF89a" + b"\0" * 4096,
        }
        paths = [self.write(n, b) for n, b in files.items()]
        r = _run_py(self.LOOK, ["evidence", str(good_png), *paths, "--json-out", str(self.tmp / "e.json")])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        rows = {Path(x["path"]).name: x["problem"] for x in json.loads((self.tmp / "e.json").read_text(encoding="utf-8"))["rows"]}
        self.assertEqual(rows["shot.png"], "")
        self.assertEqual(rows["real.mp4"], "")
        self.assertIn("under the 1024-byte floor", rows["stub.png"])
        self.assertIn("header does not match", rows["fake.mp4"])
        self.assertEqual(rows["empty.json"], "empty JSON")
        self.assertIn("GIF is never review evidence", rows["clip.gif"])
        lst = self.tmp / "cited.txt"
        lst.write_text("# cited by the reply\nshot.png\nreal.mp4\n", encoding="utf-8")
        self.assertEqual(_run_py(self.LOOK, ["evidence", "--list", str(lst)]).returncode, 0)
        self.assertEqual(_run_py(self.LOOK, ["evidence"]).returncode, 2)

    # game-lookdev scorecard ----------------------------------------------------
    def card(self, scores: dict, **extra) -> str:
        cats = {k: {"score": s, "genre": f"{k} in this game", "evidence": f"r2/{k}.png"} for k, s in scores.items()}
        return self.write("card.json", {"categories": cats, "automatic_failures": [], "renderer_diagnostics": "r2/info.json",
                                        "perf_before_after": "", **extra})

    def score(self, *args: str) -> tuple[int, dict]:
        r = _run_py(self.LOOK, ["scorecard", *args])
        self.assertIn(r.returncode, (0, 1), r.stdout + r.stderr)
        return r.returncode, json.loads(r.stdout)

    def test_scorecard_premium_needs_every_category_at_2_and_an_average_of_2_3(self) -> None:
        keys = ["art_direction", "hero", "obstacles", "interactables", "world", "materials", "lighting", "vfx_motion", "ui_hud", "performance"]
        flat = dict.fromkeys(keys, 2)
        code, v = self.score(self.card(flat), "--claim", "premium")
        self.assertEqual(code, 1)
        self.assertIn("average 2.00 < 2.3", v["blockers"]["premium"])
        mixed = {**dict.fromkeys(keys, 3), "ui_hud": 1}
        code, v = self.score(self.card(mixed), "--claim", "premium")
        self.assertEqual((code, v["categories_below_2"]), (1, ["ui_hud"]))
        good = {**dict.fromkeys(keys, 2.5)}
        code, v = self.score(self.card(good), "--claim", "premium")
        self.assertEqual((code, v["level"]), (0, "premium"))
        code, v = self.score(self.card(good, automatic_failures=["HUD is debug cards"]), "--claim", "premium")
        self.assertEqual(code, 1)
        code, v = self.score(self.card(good, renderer_diagnostics=""), "--claim", "premium")
        self.assertIn("no renderer diagnostics after the graphics work", v["blockers"]["premium"])

    def test_scorecard_showcase_needs_six_threes_and_perf_numbers(self) -> None:
        keys = ["art_direction", "hero", "obstacles", "interactables", "world", "materials", "lighting", "vfx_motion", "ui_hud", "performance"]
        top = {**dict.fromkeys(keys[:6], 3), **dict.fromkeys(keys[6:], 2.5)}
        code, v = self.score(self.card(top), "--claim", "showcase")
        self.assertEqual((code, v["blockers"]["showcase"]), (1, ["no before/after performance evidence"]))
        code, v = self.score(self.card(top, perf_before_after="r2/perf.json"), "--claim", "showcase")
        self.assertEqual((code, v["level"]), (0, "showcase"))

    def test_scorecard_rejects_missing_categories_genre_or_out_of_range_scores(self) -> None:
        keys = ["art_direction", "hero", "obstacles", "interactables", "world", "materials", "lighting", "vfx_motion", "ui_hud", "performance"]
        bad_range = self.card({**dict.fromkeys(keys, 2), "hero": 4})
        r = _run_py(self.LOOK, ["scorecard", bad_range])
        self.assertEqual((r.returncode, "0 to 3" in r.stderr), (2, True), r.stderr)
        missing = self.card(dict.fromkeys(keys[:9], 2))
        self.assertEqual(_run_py(self.LOOK, ["scorecard", missing]).returncode, 2)
        data = json.loads(Path(self.card(dict.fromkeys(keys, 2))).read_text(encoding="utf-8"))
        data["categories"]["world"]["genre"] = " "
        r = _run_py(self.LOOK, ["scorecard", self.write("nogenre.json", data)])
        self.assertEqual((r.returncode, "'genre'" in r.stderr), (2, True), r.stderr)

    def test_target_loop_keeps_the_owner_pick_and_skills_point_to_their_helpers(self) -> None:
        ref = (self.SKILLS / "game-lookdev" / "references" / "premium-and-target.md").read_text(encoding="utf-8")
        self.assertIn("The owner picks the target", ref)
        self.assertIn("does not apply here", ref)
        self.assertIn("never ships a look", ref)
        lookdev = (self.SKILLS / "game-lookdev" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("references/premium-and-target.md", lookdev)

    def test_notices_carry_both_sources_at_their_commits(self) -> None:
        look = (self.SKILLS / "game-lookdev" / "NOTICE.md").read_text(encoding="utf-8")
        for needle in ("Copyright (c) 2026 Majid Manzarpour", "def2d5b2525bde4cfc1a4f4be33049f7a09c60c9",
                       "Copyright (c) 2026 Anshu Chimala", "9bddb901f7d071cfefdd21e264267c757177a9df"):
            self.assertIn(needle, look)
        self.assertIn("Copyright (c) 2026 duola", look, "the z-stack notice stays")
        third = (self.ROOT / "third_party" / "threejs-game-skills-and-dream-loop.md").read_text(encoding="utf-8")
        for repo in ("majidmanzarpour/threejs-game-skills", "achimala/dream-loop"):
            self.assertIn(repo, third)

    def test_scorecard_requires_text_diagnostics_and_performance_evidence(self) -> None:
        keys = ["art_direction", "hero", "obstacles", "interactables", "world", "materials", "lighting", "vfx_motion", "ui_hud", "performance"]
        premium = dict.fromkeys(keys, 2.5)
        for bad in (None, "", "   ", False, 0, ["r2/info.json"]):
            code, v = self.score(self.card(premium, renderer_diagnostics=bad), "--claim", "premium")
            self.assertEqual(code, 1, (bad, v))
            self.assertIn("no renderer diagnostics after the graphics work", v["blockers"]["premium"])
        showcase = {**dict.fromkeys(keys[:6], 3), **dict.fromkeys(keys[6:], 2.5)}
        for bad in (None, "", False, 0, {"before": 60, "after": 50}):
            code, v = self.score(self.card(showcase, perf_before_after=bad), "--claim", "showcase")
            self.assertEqual(code, 1, (bad, v))
            self.assertIn("no before/after performance evidence", v["blockers"]["showcase"])
        code, v = self.score(self.card(premium, renderer_diagnostics="r2/info.json"), "--claim", "premium")
        self.assertEqual((code, v["level"]), (0, "premium"))

    def test_evidence_refuses_a_still_image_brand_renamed_to_mp4(self) -> None:
        for ext in (".mp4", ".mov"):
            still = self.tmp / f"still{ext}"
            still.write_bytes(b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avifmif1miaf" + b"\0" * 2048)
            heic = self.tmp / f"photo{ext}"
            heic.write_bytes(b"\x00\x00\x00\x18ftypheic\x00\x00\x00\x00mif1heic" + b"\0" * 2048)
            for path in (still, heic):
                r = _run_py(self.LOOK, ["evidence", str(path)])
                self.assertEqual(r.returncode, 1, (path.name, r.stdout + r.stderr))
                self.assertIn("still image", r.stdout, path.name)
        real = self.tmp / "clip.mp4"
        real.write_bytes(b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2avc1mp41" + b"\0" * 2048)
        self.assertEqual(_run_py(self.LOOK, ["evidence", str(real)]).returncode, 0)

    def test_evidence_reads_the_ftyp_box_only_within_its_declared_size(self) -> None:
        clipped = self.tmp / "clipped.mp4"
        clipped.write_bytes(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isommp41" + b"\x00\x00\x00\x10freeavifmif1" + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(clipped)])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        long_box = bytearray(b"\x00\x00\x00\x44ftypisom\x00\x00\x02\x00" + b"mp41" * 12 + b"avif")
        self.assertEqual(len(long_box), 0x44)
        longer = self.tmp / "longer.mp4"
        longer.write_bytes(bytes(long_box) + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(longer)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("still image", r.stdout)
        extended = self.tmp / "extended.mp4"
        extended.write_bytes(b"\x00\x00\x00\x01ftyp\x00\x00\x00\x00\x00\x00\x00\x20isom\x00\x00\x02\x00isommp41"
                             + b"\x00\x00\x00\x10freeavifmif1" + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(extended)])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        extended_still = self.tmp / "extended_still.mp4"
        extended_still.write_bytes(b"\x00\x00\x00\x01ftyp\x00\x00\x00\x00\x00\x00\x00\x20isom\x00\x00\x02\x00isomavif"
                                   + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(extended_still)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("still image", r.stdout)
        overlong = self.tmp / "overlong.mp4"
        overlong.write_bytes(b"\x00\x00\x00\x01ftyp\x00\x00\x00\x00\x00\x00\x20\x00isom\x00\x00\x02\x00isommp41" + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(overlong)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("header does not match", r.stdout)
        eof_pad = b"mp41" * 260
        for label, payload in (
            ("eof_zero", b"\x00\x00\x00\x00ftypisom\x00\x00\x02\x00" + eof_pad),
            ("eof_explicit", (16 + len(eof_pad)).to_bytes(4, "big") + b"ftypisom\x00\x00\x02\x00" + eof_pad),
            ("eof_extended", b"\x00\x00\x00\x01ftyp" + (24 + len(eof_pad)).to_bytes(8, "big") + b"isom\x00\x00\x02\x00" + eof_pad),
        ):
            path = self.tmp / f"{label}.mp4"
            path.write_bytes(payload)
            r = _run_py(self.LOOK, ["evidence", str(path)])
            self.assertEqual(r.returncode, 1, (label, r.stdout + r.stderr))
            self.assertIn("header does not match", r.stdout, label)

    def test_evidence_refuses_an_audio_only_major_brand_renamed_to_mp4(self) -> None:
        for brand in (b"M4A ", b"M4B "):
            audio = self.tmp / f"{brand.strip().decode()}.mp4"
            audio.write_bytes(b"\x00\x00\x00\x1cftyp" + brand + b"\x00\x00\x00\x00" + brand + b"mp42isom" + b"\0" * 2048)
            r = _run_py(self.LOOK, ["evidence", str(audio)])
            self.assertEqual(r.returncode, 1, (brand, r.stdout + r.stderr))
            self.assertIn("audio", r.stdout.lower())

    def test_evidence_and_scorecard_reject_nonstandard_json_tokens(self) -> None:
        diag = self.tmp / "diag.json"
        diag.write_text('{"fps": NaN, "frame_ms": [16.7, Infinity, -Infinity], "note": "a long enough diagnostics snapshot"}', encoding="utf-8")
        r = _run_py(self.LOOK, ["evidence", str(diag)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("JSON", r.stdout)
        card = self.tmp / "nan_card.json"
        card.write_text('{"categories": {}, "automatic_failures": [], "extra": NaN}', encoding="utf-8")
        r = _run_py(self.LOOK, ["scorecard", str(card)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("cannot read scorecard", r.stderr)

    def test_oversized_and_misaligned_ftyp_boxes_are_refused(self) -> None:
        oversized = self.tmp / "oversized.mp4"
        size = 65540
        box = bytearray(size)
        box[0:4] = size.to_bytes(4, "big")
        box[4:8] = b"ftyp"
        box[8:12] = b"isom"
        box[12:16] = b"\x00\x00\x02\x00"
        for i in range(16, size, 4):
            box[i:i + 4] = b"mp41"
        box[-4:] = b"avif"
        oversized.write_bytes(bytes(box) + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(oversized)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("header does not match", r.stdout)
        misaligned = self.tmp / "misaligned.mp4"
        misaligned.write_bytes(b"\x00\x00\x00\x11ftypisom\x00\x00\x02\x00x" + b"\0" * 2048)
        r = _run_py(self.LOOK, ["evidence", str(misaligned)])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("header does not match", r.stdout)

    def test_deeply_nested_json_fails_its_row_and_the_batch_continues(self) -> None:
        deep = self.tmp / "deep.json"
        deep.write_text("[" * 20000 + "]" * 20000, encoding="utf-8")
        shot = self.tmp / "shot.png"
        _write_png(shot, 64, 64, lambda x, y: ((x * 37) % 256, (y * 91) % 256, (x * y) % 256))
        r = _run_py(self.LOOK, ["evidence", str(deep), str(shot), "--json-out", str(self.tmp / "e.json")])
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        rows = {Path(x["path"]).name: x["problem"] for x in json.loads((self.tmp / "e.json").read_text(encoding="utf-8"))["rows"]}
        self.assertIn("not valid JSON", rows["deep.json"])
        self.assertIn("nesting", rows["deep.json"].lower())
        self.assertEqual(rows["shot.png"], "")
        card = self.tmp / "deep_card.json"
        card.write_text("[" * 20000 + "]" * 20000, encoding="utf-8")
        r = _run_py(self.LOOK, ["scorecard", str(card)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("cannot read scorecard", r.stderr)

    def load(self):
        spec = importlib.util.spec_from_file_location("lookdev_check_under_test", self.LOOK)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def test_evidence_reports_an_unreadable_capture_and_checks_the_rest(self) -> None:
        mod = self.load()
        good = self.tmp / "shot.png"
        _write_png(good, 64, 64, lambda x, y: ((x * 37) % 256, (y * 91) % 256, (x * y) % 256))
        locked = self.tmp / "locked.png"
        locked.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 2048)
        out = self.tmp / "e.json"
        real_open = Path.open

        def opener(self, *args, **kwargs):
            if self.name == "locked.png":
                raise PermissionError(13, "Permission denied")
            return real_open(self, *args, **kwargs)

        buf = io.StringIO()
        with mock.patch.object(Path, "open", opener), contextlib.redirect_stdout(buf):
            rc = mod.main(["evidence", str(good), str(locked), "--json-out", str(out)])
        self.assertEqual(rc, 1, buf.getvalue())
        rows = {Path(r["path"]).name: r["problem"] for r in json.loads(out.read_text(encoding="utf-8"))["rows"]}
        self.assertEqual(rows["shot.png"], "")
        self.assertIn("cannot read", rows["locked.png"])

    def test_evidence_list_that_is_not_utf8_is_bad_input(self) -> None:
        lst = self.tmp / "cited.txt"
        lst.write_bytes(b"shot.png\n\xff\xfe broken\n")
        r = _run_py(self.LOOK, ["evidence", "--list", str(lst)])
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("--list", r.stderr)
