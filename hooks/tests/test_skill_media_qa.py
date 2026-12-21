"""media-qa skill tests: the trailer tripwire flags fade-heavy cuts, droning audio and pacing with system ffmpeg."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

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
        timeout=120,
    )


class TestMediaQaTrailerTells(unittest.TestCase):
    """media-qa trailer_tells.py: ffmpeg trailer pattern tripwire (fade-heavy cuts, flat or silent audio, pacing)."""

    ROOT = _HOOKS_ROOT.parent
    SKILL = _HOOKS_ROOT.parent / "skills" / "media-qa"
    SCRIPT = SKILL / "scripts" / "trailer_tells.py"
    PROBE = ("  Duration: 00:00:20.00, start: 0.000000, bitrate: 76 kb/s\n"
             "  Stream #0:0[0x1](und): Video: h264 (High), yuv420p(progressive), 1280x720 [SAR 1:1 DAR 16:9], 30 fps, 30 tbr, 15360 tbn\n"
             "  Stream #0:1[0x2](und): Audio: aac (LC), 48000 Hz, stereo, fltp, 64 kb/s\n")
    SHOTS = ("[Parsed_showinfo_2 @ 0x1] n:0 pts:150 pts_time:5.0\n"
             "[Parsed_showinfo_2 @ 0x1] n:1 pts:300 pts_time:10.0\n")
    BLACK = ("[blackdetect @ 0x1] black_start:4.58 black_end:5.25 black_duration:0.67\n"
             "[blackdetect @ 0x1] black_start:9.58 black_end:10.25 black_duration:0.67\n")

    def load(self):
        import importlib.util

        spec = importlib.util.spec_from_file_location("trailer_tells_under_test", self.SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def need_ffmpeg(self) -> tuple[str, dict[str, str]]:
        exe = self.load().resolve_ffmpeg(cwd=str(self.tmp))
        if not exe:
            self.skipTest("eligible ffmpeg not on PATH")
        return exe, {"PATH": str(Path(exe).parent)}

    def program(self, folder: Path, name: str = "ffmpeg") -> Path:
        """An executable stand-in on POSIX, or an empty .exe on Windows, where only the resolver looks at it."""
        folder.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            exe = folder / (name + ".exe")
            exe.write_bytes(b"")
            return exe
        exe = folder / name
        exe.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        exe.chmod(0o755)
        return exe

    def audio_frames(self, rms: list[float], peak: float = -6.0) -> str:
        return "".join(f"lavfi.astats.Overall.RMS_level={v}\nlavfi.astats.Overall.Peak_level={peak}\n" for v in rms)

    def runner(self, probe: str | None = None, shots: str | None = None, black: str | None = None,
               audio: str | None = None, fail_on: str | None = None, code: int = 1):
        calls: list[list[str]] = []

        def run(cmd, **kw):
            calls.append(list(cmd))
            joined = " ".join(cmd)
            if fail_on and fail_on in joined:
                return subprocess.CompletedProcess(cmd, code, "", "Error: synthetic failure\n")
            if "showinfo" in joined:
                return subprocess.CompletedProcess(cmd, 0, "", self.SHOTS if shots is None else shots)
            if "blackdetect" in joined:
                return subprocess.CompletedProcess(cmd, 0, "", self.BLACK if black is None else black)
            if "ametadata" in joined:
                return subprocess.CompletedProcess(cmd, 0, "", self.audio_frames([0.0, 8.0, 16.0, 24.0]) if audio is None else audio)
            return subprocess.CompletedProcess(cmd, 1, "", self.PROBE if probe is None else probe)

        run.calls = calls
        return run

    # packaging ---------------------------------------------------------------
    def test_notice_header_skill_pointer_and_third_party_section(self) -> None:
        import hashlib

        notice = (self.SKILL / "NOTICE.md").read_text(encoding="utf-8")
        third = (self.ROOT / "third_party" / "trailer-tripwire.md").read_text(encoding="utf-8")
        for text in (notice, third):
            self.assertIn("EthanY33/trailer-tripwire", text)
            self.assertIn("a22c0a4b76c953bb6f2aa0ee16eb2bf5947227b8", text)
            self.assertIn("Copyright (c) 2026 Ethan Yucetepe", text)
            self.assertIn("THE SOFTWARE IS PROVIDED \"AS IS\"", text)
        for label, text, heading in (("NOTICE.md", notice, "### trailer-tripwire"), ("third_party/trailer-tripwire.md", third, "### trailer-tripwire")):
            start = text.index(heading)
            body = text[text.index("```\n", start) + 4:]
            block = body[: body.index("\n```")] + "\n"
            self.assertEqual(hashlib.sha256(block.encode("utf-8")).hexdigest(),
                             "c4ffcb5dd0e2049f417de9684fb300a290558967b0b222ce8bb07d2e56586a42", label)
        lines = self.SCRIPT.read_text(encoding="utf-8").splitlines()
        self.assertTrue(lines[1].startswith("# Adapted from trailer-tripwire (MIT)"), lines[1])
        self.assertIn("NOTICE.md", lines[1])
        skill = (self.SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("python3 scripts/trailer_tells.py", skill)
        line = next(l for l in skill.splitlines() if "scripts/trailer_tells.py" in l)
        self.assertIn("width under 1080 px", line)
        self.assertIn("look-change", line)

    def test_compiled_bundle_ships_script_and_hark_lists_it(self) -> None:
        sys.path.insert(0, str(self.ROOT / "scripts"))
        try:
            import build as paw_build
        finally:
            sys.path.pop(0)
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(self.ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(self.ROOT, host, "all")
            self.assertIn(f"{subdir}/media-qa/scripts/trailer_tells.py", bundle, host)
            if host == "hark":
                skills = {s["name"]: s for s in json.loads(bundle["hark-skills.json"].decode("utf-8"))["custom_skills"]}
                self.assertIn("scripts/trailer_tells.py", skills["media-qa"]["files"])

    # pure rules --------------------------------------------------------------
    def checklist(self, **over):
        mod = self.load()
        base = {"duration_sec": 20.0, "width": 1280, "height": 720, "fps": 30.0, "has_audio": True,
                "shots": {"count": 4, "median_sec": 5.0, "mean_sec": 5.0, "cuts_per_sec": 0.15},
                "fade_cuts": 0, "fade_fraction": 0.0, "black_windows": [],
                "rms": [0.0, 8.0, 16.0, 24.0], "peak_dbfs": -3.0}
        base.update(over)
        return mod.checklist(base)

    def tags(self, findings, severity: str | None = None) -> list[str]:
        return [tag for sev, tag, _ in findings if severity is None or sev == severity]

    def test_fade_to_black_thresholds_need_three_shots(self) -> None:
        self.assertIn(("CRITICAL", "fade-to-black"), [(s, t) for s, t, _ in self.checklist(fade_cuts=3, fade_fraction=0.41)])
        self.assertEqual(self.tags(self.checklist(fade_cuts=1, fade_fraction=0.4)), ["fade-to-black"])
        self.assertEqual(self.tags(self.checklist(fade_cuts=1, fade_fraction=0.4), "WARN"), ["fade-to-black"])
        self.assertEqual(self.tags(self.checklist(fade_cuts=1, fade_fraction=0.2), "WARN"), ["fade-to-black"])
        self.assertEqual(self.tags(self.checklist(fade_cuts=1, fade_fraction=0.19)), [])
        self.assertEqual(self.tags(self.checklist(shots={"count": 2, "median_sec": 5.0, "mean_sec": 5.0, "cuts_per_sec": 0.05},
                                                 fade_cuts=1, fade_fraction=1.0)), [])
        self.assertEqual(self.tags(self.checklist(black_windows=[(0.0, 2.0), (5.0, 7.0)])), [])
        self.assertEqual(self.tags(self.checklist(black_windows=[(0.0, 2.0), (5.0, 7.0), (10.0, 12.0)]), "WARN"), ["long-black"])

    def test_audio_dynamics_thresholds_read_audible_buckets(self) -> None:
        mod = self.load()
        self.assertEqual(mod.stdev([0.0, 8.0, 16.0, 24.0]), 8.94427190999916)
        self.assertEqual(mod.stdev([5.0]), 0.0)
        self.assertEqual(self.tags(self.checklist(rms=[0.0, 2.0, 4.0, 6.0]), "CRITICAL"), ["audio-flat"])
        self.assertEqual(self.tags(self.checklist(rms=[0.0, 3.0, 6.0, 9.0]), "WARN"), ["audio-flat"])
        self.assertEqual(self.tags(self.checklist(rms=[0.0, 6.0, 12.0, 18.0])), [])
        self.assertEqual(mod.audible_buckets([-120.0, -120.0, 0.0, 8.0, 16.0, 24.0]), [0.0, 8.0, 16.0, 24.0])
        self.assertEqual(mod.audible_buckets([-120.0, -60.0, -55.0, -30.0]), [-60.0, -55.0, -30.0])
        self.assertEqual(mod.audible_buckets([-120.0, -120.0]), [])
        two_silent = [0.0, 4.0, 8.0, 12.0, 16.0, 20.0, 24.0, 28.0, -120.0, -120.0]
        self.assertEqual(self.tags(self.checklist(rms=two_silent)), [])
        self.assertEqual(self.tags(self.checklist(rms=[-120.0, -120.0, -120.0, -120.0, 0.0, 8.0, 16.0, 24.0], peak_dbfs=-6.0)), ["audio-silence"])

    def test_silence_peak_resolution_pacing_and_no_audio_thresholds(self) -> None:
        self.assertEqual(self.tags(self.checklist(rms=[-60.0] * 3 + [0.0, 6.0, 12.0, 18.0, 24.0, 30.0, 36.0])), [])
        faded = self.checklist(shots={"count": 4, "median_sec": 5.0, "mean_sec": 5.0, "cuts_per_sec": 0.3},
                               fade_cuts=3, fade_fraction=1.0)
        message = next(msg for sev, tag, msg in faded if tag == "fade-to-black")
        self.assertTrue(message.startswith("3/3 cuts sit inside a fade to black (100.0%)"), message)
        self.assertEqual(self.tags(self.checklist(rms=[-60.0] * 5 + [0.0, 6.0, 12.0, 18.0, 24.0]), "WARN"), ["audio-silence"])
        self.assertEqual(self.tags(self.checklist(peak_dbfs=-0.5), "WARN"), ["audio-peak"])
        self.assertEqual(self.tags(self.checklist(peak_dbfs=-1.0)), [])
        self.assertEqual(self.tags(self.checklist(width=1079), "WARN"), ["resolution"])
        self.assertEqual(self.tags(self.checklist(width=1080)), [])
        self.assertEqual(self.tags(self.checklist(shots={"count": 4, "median_sec": 0.39, "mean_sec": 5.0, "cuts_per_sec": 0.15}), "WARN"), ["pacing"])
        self.assertEqual(self.tags(self.checklist(shots={"count": 4, "median_sec": 0.4, "mean_sec": 5.0, "cuts_per_sec": 0.15})), [])
        self.assertEqual(self.tags(self.checklist(shots={"count": 4, "median_sec": 15.0, "mean_sec": 15.0, "cuts_per_sec": 0.15})), [])
        self.assertEqual(self.tags(self.checklist(shots={"count": 4, "median_sec": 15.1, "mean_sec": 15.1, "cuts_per_sec": 0.15}), "NOTE"), ["pacing"])
        self.assertEqual(self.tags(self.checklist(has_audio=False, rms=[], duration_sec=12.1), "NOTE"), ["no-audio"])
        self.assertEqual(self.tags(self.checklist(has_audio=False, rms=[], duration_sec=12.0)), [])

    def test_shot_stats_fade_ratio_and_parsers(self) -> None:
        mod = self.load()
        stats = mod.shot_stats([1.0, 2.0, 4.0, 8.0], 10.0)
        self.assertEqual((stats["count"], stats["median_sec"], stats["cuts_per_sec"]), (5, 2.0, 0.4))
        even = mod.shot_stats([0.2, 0.5, 0.9], 1.8)
        self.assertEqual(even["count"], 4)
        self.assertEqual(even["median_sec"], 0.35, "four shots of 0.2, 0.3, 0.4 and 0.9 s have a median of 0.35 s")
        self.assertEqual(self.tags(self.checklist(shots=even), "WARN"), ["pacing"])
        self.assertEqual(mod.shot_stats([], 12.0), {"count": 1, "mean_sec": 12.0, "median_sec": 12.0, "cuts_per_sec": 0.0})
        self.assertEqual(mod.fade_fraction([4.9, 5.0, 5.3, 7.0], [(4.58, 5.25)]), (3, 0.75))
        self.assertEqual(mod.fade_fraction([], []), (0, 0.0))
        self.assertEqual(mod.parse_shots(self.SHOTS), [5.0, 10.0])
        self.assertEqual(mod.parse_black(self.BLACK), [(4.58, 5.25), (9.58, 10.25)])
        audio = mod.parse_audio("RMS_level=-30.0\nPeak_level=-2.5\nRMS_level=-inf\nPeak_level=-12.0\nRMS_level=nan\nPeak_level=-9.0\nRMS_level=3.0\nPeak_level=-1.0\n", 3)
        self.assertEqual(audio["rms"], [-30.0, -120.0, -120.0])
        self.assertEqual(audio["peak_dbfs"], -1.0)
        hot = mod.parse_audio("RMS_level=-20.0\nPeak_level=-0.96\n", 1)
        self.assertEqual(hot["peak_dbfs"], -0.96, "the sample peak stays unrounded for the comparison")
        self.assertEqual(self.tags(self.checklist(peak_dbfs=hot["peak_dbfs"]), "WARN"), ["audio-peak"])
        probe = mod.parse_probe(self.PROBE)
        self.assertEqual((probe["duration_sec"], probe["width"], probe["height"], probe["fps"], probe["has_audio"]), (20.0, 1280, 720, 30.0, True))
        silent = mod.parse_probe(self.PROBE.split("  Stream #0:1")[0])
        self.assertFalse(silent["has_audio"])
        with self.assertRaises(mod.ToolError):
            mod.parse_probe("  Duration: N/A, start: 0.000000, bitrate: N/A\n")
        with self.assertRaises(mod.ToolError):
            mod.parse_probe("not a media file\n")

    # measurement and CLI -----------------------------------------------------
    def test_measure_runs_probe_shots_black_and_audio_passes(self) -> None:
        mod = self.load()
        run = self.runner(audio=self.audio_frames([0.0, -120.0] + [6.0] * 30, peak=-2.0))
        video = self.tmp / "trailer.mp4"
        video.write_bytes(b"x")
        m = mod.measure(str(video), "/opt/tools/ffmpeg", runner=run)
        self.assertEqual(len(run.calls), 4)
        for cmd in run.calls:
            self.assertEqual(cmd[0], "/opt/tools/ffmpeg")
            self.assertIn(str(video), cmd)
        self.assertTrue(any("select='gt(scene,0.15)',showinfo" in a for a in run.calls[1]))
        self.assertTrue(any("blackdetect=d=0.2:pic_th=0.98" in a for a in run.calls[2]))
        audio_cmd = " ".join(run.calls[3])
        self.assertIn("aresample=48000", audio_cmd)
        self.assertIn("apad=whole_len=960000", audio_cmd, "the track is padded to the clip length before bucketing")
        self.assertIn("ametadata=print:key=lavfi.astats.Overall.RMS_level", audio_cmd)
        self.assertEqual((m["duration_sec"], m["width"], m["height"], m["fps"], m["has_audio"]), (20.0, 1280, 720, 30.0, True))
        self.assertEqual(m["shots"], {"count": 3, "mean_sec": 6.67, "median_sec": 5.0, "cuts_per_sec": 0.1})
        self.assertEqual((m["fade_cuts"], m["fade_fraction"]), (2, 1.0))
        self.assertEqual(m["black_windows"], [(4.58, 5.25), (9.58, 10.25)])
        self.assertEqual(len(m["rms"]), 30)
        self.assertEqual(m["peak_dbfs"], -2.0)
        self.assertEqual(mod.measure(str(video), "/opt/tools/ffmpeg", scene_threshold=0.3, runner=self.runner())["scene_threshold"], 0.3)
        run_n = self.runner(probe=self.PROBE.split("  Stream #0:1")[0])
        n = mod.measure(str(video), "/opt/tools/ffmpeg", runner=run_n)
        self.assertEqual((n["has_audio"], n["rms"], len(run_n.calls)), (False, [], 3))
        one = mod.measure(str(video), "/opt/tools/ffmpeg", runner=self.runner(shots=""))
        self.assertEqual((one["shots"]["count"], one["fade_cuts"], one["fade_fraction"]), (1, 0, 0.0))

    def test_main_exit_codes_json_and_markdown(self) -> None:
        mod = self.load()
        video = self.tmp / "trailer.mp4"
        video.write_bytes(b"x")
        bindir = self.tmp / "bin"
        self.program(bindir)
        clean = self.runner(shots="", black="", audio=self.audio_frames([0.0, 8.0, 16.0, 24.0], peak=-2.0))
        critical = self.runner(shots="", black="", audio=self.audio_frames([0.0, 0.0, 0.0, 0.0], peak=-2.0))
        for run, code, json_tail in ((clean, 0, "--json"), (critical, 1, "--json"), (critical, 1, None)):
            out, err = io.StringIO(), io.StringIO()
            rc = mod.main([str(video)] + ([json_tail] if json_tail else []), runner=run, path_var=str(bindir), cwd=str(self.tmp), stdout=out, stderr=err)
            self.assertEqual(rc, code, out.getvalue() + err.getvalue())
            if json_tail:
                doc = json.loads(out.getvalue())
                self.assertEqual(doc["video"], str(video))
                self.assertEqual(doc["exit"], code)
                self.assertIn("findings", doc)
            else:
                self.assertIn("CRITICAL", out.getvalue())
                self.assertIn("audio-flat", out.getvalue())
                self.assertIn("look-change", out.getvalue())
        out = io.StringIO()
        rc = mod.main([str(video), "--json"], runner=critical, path_var=str(bindir), cwd=str(self.tmp), stdout=out, stderr=io.StringIO())
        doc = json.loads(out.getvalue())
        self.assertEqual([f["tag"] for f in doc["findings"] if f["severity"] == "CRITICAL"], ["audio-flat"])

    def test_failed_or_missing_ffmpeg_never_reads_as_clean(self) -> None:
        mod = self.load()
        video = self.tmp / "trailer.mp4"
        video.write_bytes(b"x")
        bindir = self.tmp / "bin"
        self.program(bindir)
        with self.assertRaises(mod.ToolError):
            mod.measure(str(video), "/opt/tools/ffmpeg", runner=self.runner(fail_on="showinfo", code=1))
        with self.assertRaises(mod.ToolError):
            mod.measure(str(video), "/opt/tools/ffmpeg", runner=self.runner(fail_on="blackdetect", code=139))
        with self.assertRaises(mod.ToolError):
            mod.measure(str(video), "/opt/tools/ffmpeg", runner=self.runner(fail_on="ametadata", code=1))
        with self.assertRaises(mod.ToolError):
            mod.measure(str(video), "/opt/tools/ffmpeg", runner=self.runner(probe="  Duration: N/A\n"))

        def missing(cmd, **kw):
            raise OSError("cannot execute")

        with self.assertRaises(mod.ToolError):
            mod.measure(str(video), "/opt/tools/ffmpeg", runner=missing)
        out, err = io.StringIO(), io.StringIO()
        rc = mod.main([str(video)], runner=missing, path_var=str(bindir), cwd=str(self.tmp), stdout=out, stderr=err)
        self.assertEqual(rc, 2)
        self.assertIn("cannot", err.getvalue())
        self.assertNotIn("findings", out.getvalue())
        out, err = io.StringIO(), io.StringIO()
        rc = mod.main([str(video)], runner=self.runner(), path_var=str(self.tmp / "empty"), cwd=str(self.tmp), stdout=out, stderr=err)
        self.assertEqual(rc, 2)
        self.assertIn("ffmpeg", err.getvalue())
        self.assertNotIn(str(video), out.getvalue())

    def test_unsafe_video_names_and_cwd_or_relative_ffmpeg_are_refused(self) -> None:
        mod = self.load()
        for bad in ("-trailer.mp4", "https://example.com/trailer.mp4", "file:trailer.mp4", ""):
            with self.assertRaises(mod.UsageError, msg=bad):
                mod.safe_video(bad)
        self.assertEqual(mod.safe_video("C:\\videos\\trailer.mp4"), "C:\\videos\\trailer.mp4")
        self.assertIsNone(mod.resolve_ffmpeg(self.tmp / "empty", self.tmp))
        here = self.tmp / "here"
        self.program(here)
        self.assertIsNone(mod.resolve_ffmpeg(f"{here}:{os.pathsep}.:{os.pathsep}bin", here))
        self.assertIsNone(mod.resolve_ffmpeg(f".{os.pathsep}{here / '..' / here.name}", here))
        found = self.program(self.tmp / "good")
        self.assertEqual(mod.resolve_ffmpeg(f"{self.tmp / 'empty'}{os.pathsep}{self.tmp / 'good'}", self.tmp), str(found))
        for bad, word in (("-trailer.mp4", None), ("https://example.com/a.mp4", "refused"), ("file:trailer.mp4", "refused")):
            out, err = io.StringIO(), io.StringIO()
            rc = mod.main([bad, "--json"], runner=self.runner(), path_var=str(self.tmp / "good"), cwd=str(self.tmp), stdout=out, stderr=err)
            self.assertEqual(rc, 2, bad)
            if word:
                self.assertIn(word, err.getvalue())
                self.assertNotIn("file", out.getvalue())
        self.assertEqual(mod.main([], runner=self.runner(), path_var=str(self.tmp / "good"), cwd=str(self.tmp), stdout=io.StringIO(), stderr=io.StringIO()), 2)
        self.assertEqual(mod.main([str(self.tmp / "v.mp4"), "--json", "--bogus"], runner=self.runner(), path_var=str(self.tmp / "good"), cwd=str(self.tmp), stdout=io.StringIO(), stderr=io.StringIO()), 2)

    def test_median_and_fade_fraction_stay_unrounded_until_output(self) -> None:
        mod = self.load()
        cuts = [9 / 24, 18 / 24, 28 / 24]
        stats = mod.shot_stats(cuts, 2.0)
        self.assertEqual(stats["count"], 4)
        self.assertAlmostEqual(stats["median_sec"], (9 / 24 + 10 / 24) / 2, places=12)
        m = {"duration_sec": 10.0, "width": 1280, "height": 720, "fps": 24.0, "has_audio": False,
             "shots": stats, "fade_cuts": 0, "fade_fraction": 0.0, "black_windows": [], "rms": [], "peak_dbfs": None}
        self.assertEqual(self.tags(mod.checklist(m), "WARN"), ["pacing"])
        faded_cuts = [0.05] * 80 + [5.0] * 321
        faded, fraction = mod.fade_fraction(faded_cuts, [(0.0, 0.1)])
        self.assertEqual(faded, 80)
        self.assertAlmostEqual(fraction, 80 / 401, places=12)
        m.update({"shots": {"count": 402, "median_sec": 5.0, "mean_sec": 5.0, "cuts_per_sec": 0.15},
                  "fade_cuts": faded, "fade_fraction": fraction})
        self.assertEqual(self.tags(mod.checklist(m)), [])

    def test_no_audible_variation_skips_the_drone_diagnosis(self) -> None:
        silent = self.checklist(rms=[-120.0] * 10, peak_dbfs=-120.0)
        self.assertIn("audio-silence", self.tags(silent, "WARN"))
        self.assertNotIn("audio-flat", self.tags(silent))
        one = self.checklist(rms=[-120.0] * 5 + [0.0], peak_dbfs=-6.0)
        self.assertNotIn("audio-flat", self.tags(one))
        mod = self.load()
        video = self.tmp / "trailer.mp4"
        video.write_bytes(b"x")
        bindir = self.tmp / "bin"
        self.program(bindir)
        run = self.runner(shots="", black="", audio=self.audio_frames([-120.0] * 20, peak=-120.0))
        out = io.StringIO()
        rc = mod.main([str(video), "--json"], runner=run, path_var=str(bindir), cwd=str(self.tmp), stdout=out, stderr=io.StringIO())
        self.assertEqual(rc, 1)
        doc = json.loads(out.getvalue())
        self.assertIsNone(doc["rms_stdev"])
        self.assertNotIn("audio-flat", [f["tag"] for f in doc["findings"]])
        out = io.StringIO()
        mod.main([str(video)], runner=run, path_var=str(bindir), cwd=str(self.tmp), stdout=out, stderr=io.StringIO())
        self.assertIn("RMS stdev N/A", out.getvalue())

    def test_probe_picks_a_real_video_stream_and_measures_it(self) -> None:
        mod = self.load()
        cover_first = ("  Duration: 00:00:20.00, start: 0.000000, bitrate: 76 kb/s\n"
                       "  Stream #0:0[0x1](und): Video: mjpeg (Baseline), yuvj420p(pc), 640x360 [SAR 1:1 DAR 16:9], 90k tbr, 90k tbn (attached pic)\n"
                       "  Stream #0:1[0x2](und): Video: h264 (High), yuv420p(progressive), 1920x1080 [SAR 1:1 DAR 16:9], 30 fps, 30 tbr, 15360 tbn\n"
                       "  Stream #0:2[0x3](und): Audio: aac (LC), 48000 Hz, stereo, fltp, 64 kb/s\n")
        probe = mod.parse_probe(cover_first)
        self.assertEqual((probe["width"], probe["height"], probe["video_stream"]), (1920, 1080, 1))
        video = self.tmp / "trailer.mp4"
        video.write_bytes(b"x")
        run = self.runner(probe=cover_first)
        mod.measure(str(video), "/opt/tools/ffmpeg", runner=run)
        for cmd in (run.calls[1], run.calls[2]):
            idx = cmd.index("-map")
            self.assertEqual(cmd[idx + 1], "0:1", cmd)

    def test_real_ffmpeg_counts_a_soundtrack_that_ends_early_as_dead_air(self) -> None:
        exe, env = self.need_ffmpeg()
        clip = self.tmp / "short-audio.mp4"
        subprocess.run([exe, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
                        "-af", "volume='if(lt(mod(t,1),0.5),0.9,0.15)':eval=frame", "-c:a", "aac", "-b:a", "96k",
                        str(self.tmp / "half.m4a")], check=True, capture_output=True, timeout=60)
        subprocess.run([exe, "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=10",
                        "-i", str(self.tmp / "half.m4a"), "-map", "0:v", "-map", "1:a", "-c:v", "mpeg4",
                        "-pix_fmt", "yuv420p", "-c:a", "copy", "-t", "10", str(clip)], check=True, capture_output=True, timeout=60)
        r = _run_py(self.SCRIPT, [str(clip), "--json"], cwd=str(self.tmp), env=env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        doc = json.loads(r.stdout)
        self.assertGreaterEqual(doc["silent_ratio"], 0.45, "the second half of the 10 s clip has no audio")
        self.assertIn({"severity": "WARN", "tag": "audio-silence"},
                      [{"severity": f["severity"], "tag": f["tag"]} for f in doc["findings"]])

    def test_real_ffmpeg_flags_a_fade_heavy_drone_trailer(self) -> None:
        exe, env = self.need_ffmpeg()
        clip = self.tmp / "drone.mp4"
        subprocess.run([exe, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
                        "-c:a", "aac", "-b:a", "64k", str(self.tmp / "tone.m4a")], check=True, capture_output=True, timeout=60)
        subprocess.run([exe, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=25:d=10",
                        "-i", str(self.tmp / "tone.m4a"), "-filter_complex",
                        "[0:v]drawbox=x=20:y=20:w=280:h=140:color=red:t=fill:enable='between(t,0.6,2.0)'[v]",
                        "-map", "[v]", "-map", "1:a", "-c:v", "mpeg4", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
                        str(clip)], check=True, capture_output=True, timeout=60)
        r = _run_py(self.SCRIPT, [str(clip), "--json"], cwd=str(self.tmp), env=env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        doc = json.loads(r.stdout)
        self.assertEqual((doc["width"], doc["height"]), (320, 180))
        self.assertEqual(doc["shots"]["count"], 3)
        self.assertEqual(doc["fade_fraction"], 1.0)
        self.assertLess(doc["rms_stdev"], 3.0)
        self.assertGreaterEqual(doc["peak_dbfs"], -20.0)
        found = {(f["severity"], f["tag"]) for f in doc["findings"]}
        self.assertIn(("CRITICAL", "fade-to-black"), found)
        self.assertIn(("CRITICAL", "audio-flat"), found)
        self.assertIn(("WARN", "resolution"), found)
        r = _run_py(self.SCRIPT, [str(clip)], cwd=str(self.tmp), env=env)
        self.assertEqual(r.returncode, 1)
        self.assertIn("CRITICAL", r.stdout)
        self.assertIn("fade-to-black", r.stdout)
        self.assertIn("look-change", r.stdout)

    def test_exact_0_4s_median_shot_triggers_no_pacing_warning(self) -> None:
        mod = self.load()
        stats = mod.shot_stats([0.2, 0.6], 1.2)
        self.assertEqual(stats["median_sec"], 0.4)
        self.assertEqual(self.tags(self.checklist(shots=stats)), [])

    def test_abnormal_probe_exit_fails_even_with_valid_metadata(self) -> None:
        mod = self.load()
        video = self.tmp / "trailer.mp4"
        video.write_bytes(b"x")
        base_runner = self.runner()

        def crashed_probe(cmd, **kw):
            if "showinfo" not in " ".join(cmd) and "blackdetect" not in " ".join(cmd) and "ametadata" not in " ".join(cmd):
                return subprocess.CompletedProcess(cmd, -11, "", self.PROBE)
            return base_runner(cmd, **kw)

        with self.assertRaises(mod.ToolError):
            mod.measure(str(video), "/opt/tools/ffmpeg", runner=crashed_probe)

    def test_real_ffmpeg_preserves_audio_timestamp_gaps(self) -> None:
        exe, env = self.need_ffmpeg()
        gapped = self.tmp / "gapped.mkv"
        explicit = self.tmp / "explicit.mkv"
        subprocess.run([exe, "-v", "error", "-y",
                        "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=5:d=31",
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=20",
                        "-filter_complex", "[1:a]asetpts=PTS+floor(T)*0.55/TB[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "mpeg4", "-c:a", "aac", "-b:a", "64k",
                        str(gapped)], check=True, capture_output=True, timeout=60)
        subprocess.run([exe, "-v", "error", "-y",
                        "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=5:d=31",
                        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=31",
                        "-filter_complex", "[1:a]volume=enable='gte(mod(t,1.55),1.0)':volume=0[a]",
                        "-map", "0:v", "-map", "[a]", "-c:v", "mpeg4", "-c:a", "aac", "-b:a", "64k",
                        str(explicit)], check=True, capture_output=True, timeout=60)
        rg = _run_py(self.SCRIPT, [str(gapped), "--json"], cwd=str(self.tmp), env=env)
        re_ = _run_py(self.SCRIPT, [str(explicit), "--json"], cwd=str(self.tmp), env=env)
        self.assertEqual(rg.returncode, 1, rg.stdout + rg.stderr)
        self.assertEqual(re_.returncode, 1, re_.stdout + re_.stderr)
        dg, de = json.loads(rg.stdout), json.loads(re_.stdout)
        self.assertEqual(dg["silent_ratio"], de["silent_ratio"])
        self.assertNotIn("audio-silence", [f["tag"] for f in dg["findings"]])

    def test_exact_1_5s_black_holds_do_not_trigger_long_black_warning(self) -> None:
        exact = [(0.7, 2.2), (2.9, 4.4), (6.8, 8.3)]
        self.assertEqual(self.tags(self.checklist(black_windows=exact)), [])
        over = [(0.7, 2.21), (2.9, 4.41), (6.8, 8.31)]
        self.assertEqual(self.tags(self.checklist(black_windows=over), "WARN"), ["long-black"])

    def test_real_ffmpeg_measures_native_rate_peak_on_96khz_impulse(self) -> None:
        import struct
        import wave

        exe, env = self.need_ffmpeg()
        sr = 96000
        samples = [0] * (sr * 2)
        samples[sr] = 32767
        wav = self.tmp / "imp96.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(struct.pack(f"<{len(samples)}h", *samples))
        clip = self.tmp / "imp96.mkv"
        subprocess.run([exe, "-v", "error", "-y",
                        "-f", "lavfi", "-i", "color=c=blue:s=1280x720:r=25:d=2",
                        "-i", str(wav), "-map", "0:v", "-map", "1:a",
                        "-c:v", "mpeg4", "-c:a", "pcm_s16le", str(clip)],
                       check=True, capture_output=True, timeout=60)
        r = _run_py(self.SCRIPT, [str(clip), "--json"], cwd=str(self.tmp), env=env)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        doc = json.loads(r.stdout)
        self.assertGreater(doc["peak_dbfs"], -1.0)
        self.assertIn(("WARN", "audio-peak"), {(f["severity"], f["tag"]) for f in doc["findings"]})


