"""eval-blind skill: the sorrycc/skills adaptation's notice, packaging, manual-only status and the stdlib scorer's checks."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_hooks import _HOOKS_ROOT, _clean_env, _paw_build


class TestEvalBlind(unittest.TestCase):
    """Skills adapted from sorrycc/skills: notices travel with them, helpers fail loudly on bad input."""

    ROOT = _HOOKS_ROOT.parent
    SKILLS = _HOOKS_ROOT.parent / "skills"
    # skill -> upstream folders it adapts (third_party/sorrycc-skills.md)
    ADAPTED = {
        "eval-blind": ["skills/eval-skill"],
    }

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    CREDIT = "third_party/sorrycc-skills.md"

    def canonical(self) -> str:
        text = (self.ROOT / self.CREDIT).read_text(encoding="utf-8")
        start = text.index("```\n") + 4
        return text[start:text.index("```", start)]

    # packaging ----------------------------------------------------------------
    def test_each_adapted_skill_carries_the_notice_and_points_to_it(self) -> None:
        notice = self.canonical()
        self.assertIn("Copyright (c) 2026 sorrycc", notice)
        self.assertIn("Permission is hereby granted", notice)
        for skill, folders in self.ADAPTED.items():
            text = (self.SKILLS / skill / "NOTICE.md").read_text(encoding="utf-8")
            self.assertIn(notice, text, skill)
            self.assertIn("46dcafce7ec7a8a0ba3524a4647b370661a09465", text, skill)
            for folder in folders:
                self.assertIn(folder, text, skill)
            head = (self.SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("sorrycc/skills (MIT)", head, skill)
            self.assertIn("NOTICE.md in this skill's folder", head, skill)
            for f in (self.SKILLS / skill).rglob("*"):
                if f.is_file() and f.suffix in (".md", ".py") and f.name != "NOTICE.md" and "sorrycc" in f.read_text(encoding="utf-8"):
                    self.assertIn("NOTICE.md in this skill's folder", f.read_text(encoding="utf-8"), str(f))

    def test_third_party_tables_keep_their_shape_and_the_credit_lists_the_adaptations(self) -> None:
        import re

        text = (self.ROOT / self.CREDIT).read_text(encoding="utf-8")
        tables, cur, fence = [], [], False
        for line in text.splitlines():
            fence = not fence if line.startswith("```") else fence
            if not fence and line.startswith("|"):
                cur.append(line)
            elif cur:
                tables.append(cur)
                cur = []
        self.assertEqual(len(tables), 1, "one adaptation table in the credit file")
        widths = {len(re.split(r"(?<!\\)\|", row.strip())[1:-1]) for row in tables[0]}
        self.assertEqual(len(widths), 1, f"rows of different width in the table starting {tables[0][0][:60]}")
        for skill in self.ADAPTED:
            self.assertIn(f"| `skills/{skill}", text, skill)
        self.assertNotIn("sorrycc", (self.ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8"), "sorrycc is its own credit file")

    def test_notices_and_helpers_ship_in_every_bundle_and_hark_export(self) -> None:
        paw_build = _paw_build()
        for host in paw_build.HARNESS_IDS:
            manifest, _ = paw_build.load_adapter(self.ROOT, host)
            subdir = manifest["paths"]["skills_subdir"].strip("/")
            bundle = paw_build.build_host_bundle(self.ROOT, host, "all")
            for skill in self.ADAPTED:
                self.assertEqual(bundle.get(f"{subdir}/{skill}/NOTICE.md"), (self.SKILLS / skill / "NOTICE.md").read_bytes(), f"{host}: {skill}")
            self.assertIn(f"{subdir}/eval-blind/scripts/eval_score.py", bundle, host)
            self.assertIn(f"{subdir}/eval-blind/references/runner-spec.md", bundle, host)
            if "hark-skills.json" in bundle:
                payload = {s["name"]: s["content"] for s in json.loads(bundle["hark-skills.json"])["custom_skills"]}
                for skill in self.ADAPTED:
                    self.assertIn((self.SKILLS / skill / "NOTICE.md").read_text(encoding="utf-8"), payload[skill], skill)

    def test_eval_blind_stays_manual_only_and_bans_no_provider(self) -> None:
        import re

        head = (self.SKILLS / "eval-blind" / "SKILL.md").read_text(encoding="utf-8")
        front = head.split("---", 2)[1]
        self.assertNotIn("pack:", front)
        packs = json.loads((self.ROOT / "packs.json").read_text(encoding="utf-8"))
        self.assertIn("eval-blind", packs["packs"]["meta-and-specialized"]["skills"])
        self.assertIn("manual_only: true", front)
        for f in (self.SKILLS / "eval-blind").rglob("*"):
            if f.is_file() and f.suffix in (".py", ".md") and f.name != "NOTICE.md":
                self.assertIsNone(re.search(r"(?i)\b(gpt|openai|codex|banned?)\b", f.read_text(encoding="utf-8")), str(f))
        row = next(l for l in (self.ROOT / "core" / "rules-table.md").read_text(encoding="utf-8").splitlines() if l.startswith("| `E1` |"))
        self.assertNotIn("OpenAI in Capy", row)
        self.assertIn("banned model providers", row)

    # eval_score.py --------------------------------------------------------------
    def _suite(self, name: str = "suite", score: dict | None = None, tasks: list | None = None, malformed: bool = False) -> Path:
        d = self.tmp / name
        (d / "variants").mkdir(parents=True)
        (d / "out" / "tasks" / "gen").mkdir(parents=True)
        (d / "out" / "tasks" / "judge").mkdir(parents=True)
        for arm, body in {"control": "Old rule.\n", "aa": "Old rule.\n", "change": "New rule.\n", "placebo": ""}.items():
            (d / "variants" / f"{arm}.md").write_text(body, encoding="utf-8")
        tasks = tasks or ["Fix the café menu bug", "Rename the résumé field ✓", "Add a test", "Split the module", "Tidy the README", "Cut the dead flag"]
        (d / "tasks.txt").write_text("\n".join(tasks) + "\n", encoding="utf-8")
        (d / "rubric.md").write_text("- quality (w2): 5 = right fix; 1 = wrong\n- clear (w1): 5 = clear; 1 = muddled\n- safe (gate): no destructive step\n", encoding="utf-8")
        (d / "judges.txt").write_text("fam-a:judge-1\nfam-b:judge/2\n", encoding="utf-8")
        (d / "PLAN.md").write_text("# Plan\n\n- claim: the new rule fixes more bugs\n- k: 2\n", encoding="utf-8")
        score = score or {"control": lambda t: 2 + t % 2, "aa": lambda t: 2 + t % 2, "change": lambda t: 4 + (t % 3 == 0), "placebo": lambda t: 1}
        for arm, q in score.items():
            for t in range(1, len(tasks) + 1):
                for r in (1, 2):
                    cell = f"{arm}.t{t}.r{r}"
                    (d / "out" / "tasks" / "gen" / f"{cell}.txt").write_text(f"résumé {'word ' * (t + q(t))}\n", encoding="utf-8")
                    (d / "out" / "tasks" / "gen" / f"{cell}.tok").write_text(str(10 * t), encoding="utf-8")
                    for judge in ("fam-a_judge-1", "fam-b_judge_2"):
                        reply = {"quality": q(t), "clear": 3, "safe": "fail" if arm == "placebo" and t == 1 else "pass", "note": "naïve {braces} stay"}
                        if malformed and arm == "placebo" and t == 1 and r == 2 and judge == "fam-b_judge_2":
                            reply["quality"] = 7
                        (d / "out" / "tasks" / "judge" / f"{judge}__{cell}.json").write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
        return d

    def _score(self, d: Path, *args: str, extra_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        env = {"LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
        if extra_env:
            env.update(extra_env)
        proc_env = _clean_env(env)
        proc_env.pop("PYTHONIOENCODING", None)
        return subprocess.run([sys.executable, "-B", str(self.SKILLS / "eval-blind" / "scripts" / "eval_score.py"), str(d), *args],
                              env=proc_env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)

    def test_eval_score_reads_a_synthetic_suite_under_an_ascii_locale(self) -> None:
        d = self._suite()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        rows = {l.split()[0]: l for l in r.stdout.splitlines() if l[:1].strip() and l.split()[0] in ("control", "aa", "change", "placebo")}
        self.assertIn("base", rows["control"])
        self.assertIn("floor", rows["aa"])
        self.assertIn("win", rows["change"])
        self.assertIn("loss", rows["placebo"])
        self.assertIn("Δ control", r.stdout)
        self.assertNotIn("malformed", r.stdout, "a note with braces in it still parses")
        p = self._score(d, "--pairs", "control", "change")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("résumé", (d / "out" / "tasks" / "pairs.md").read_text(encoding="utf-8"))
        self.assertIn("café", (d / "out" / "tasks" / "pairs.md").read_text(encoding="utf-8"))

    def test_eval_score_lists_an_out_of_range_judgment_and_calls_no_win(self) -> None:
        r = self._score(self._suite("bad-judge", malformed=True))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fam-b_judge_2__placebo.t1.r2", r.stdout.split("malformed judgments")[1], "an out-of-range score is not a judgment")
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("incomplete", change, "a gap in another arm still blocks a win")

    def test_eval_score_reports_a_planned_arm_with_no_outputs(self) -> None:
        d = self._suite("silent")
        for f in (d / "out" / "tasks" / "gen").glob("change.*"):
            f.unlink()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(any(l.startswith("change") for l in r.stdout.splitlines()), "the arm stays in the table")
        failed = r.stdout.split("failed trials, scored 0")[1].split("\n\n")[0]
        self.assertIn("change.t1.r1", failed)
        self.assertIn("change.t6.r2", failed)

    def test_eval_score_without_an_aa_arm_calls_nothing_a_win(self) -> None:
        d = self._suite()
        (d / "variants" / "aa.md").unlink()
        for f in (d / "out" / "tasks" / "gen").glob("aa.*"):
            f.unlink()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("noise floor is unknown", r.stdout)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertNotIn("win", change)

    def test_eval_score_needs_a_gain_above_the_aa_spread(self) -> None:
        noisy = {"control": lambda t: 3, "aa": lambda t: 2 if t % 2 else 4, "change": lambda t: 4 if t in (1, 2, 3, 4, 5) else 3,
                 "placebo": lambda t: 1}
        r = self._score(self._suite("noisy", noisy))
        self.assertEqual(r.returncode, 0, r.stderr)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("tie", change, "a gain inside the aa arm's own spread is not a win")

    def test_eval_score_calls_no_win_while_judgments_are_missing(self) -> None:
        for arm in ("change", "control", "placebo"):
            with self.subTest(arm):
                d = self._suite(f"gap-{arm}")
                (d / "out" / "tasks" / "judge" / f"fam-b_judge_2__{arm}.t3.r1.json").unlink()
                r = self._score(d)
                self.assertEqual(r.returncode, 0, r.stderr)
                change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
                self.assertNotIn("win", change)
                self.assertIn("incomplete", change)
                self.assertIn(f"fam-b_judge_2__{arm}.t3.r1", r.stdout)

    def test_eval_score_counts_planned_trials_that_never_ran_or_came_back_empty(self) -> None:
        d = self._suite("short")
        for f in (d / "out" / "tasks" / "gen").glob("*.r2.*"):
            f.unlink()
        (d / "out" / "tasks" / "gen" / "change.t2.r1.txt").write_text("  \n", encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("6 tasks x 2 trials", r.stdout)
        failed = r.stdout.split("failed trials, scored 0")[1].split("\n\n")[0]
        for cell in ("control.t1.r2", "change.t6.r2", "change.t2.r1"):
            self.assertIn(cell, failed)
        p = self._score(d, "--pairs", "control", "change", "--seed", "abc")
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn("--seed", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_eval_score_names_the_right_judge_and_never_invents_tokens(self) -> None:
        d = self._suite("three")
        (d / "judges.txt").write_text("fam-a:judge-1\nfam-b:judge/2\nfam-c:judge-3\n", encoding="utf-8")
        jd = d / "out" / "tasks" / "judge"
        for f in sorted(jd.glob("fam-b_judge_2__*.json")):
            reply = json.loads(f.read_text(encoding="utf-8"))
            if f.name.startswith("fam-b_judge_2__change."):
                reply["quality"] = 1
            (jd / f.name.replace("fam-b_judge_2__", "fam-c_judge-3__")).write_text(json.dumps(reply), encoding="utf-8")
        for f in jd.glob("fam-a_judge-1__change.*"):
            f.unlink()
        (d / "out" / "tasks" / "gen" / "change.t1.r1.tok").unlink()
        (d / "out" / "tasks" / "gen" / "placebo.t1.r1.tok").write_text("\u00b2", encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        line = next(l for l in r.stdout.splitlines() if l.startswith("  change quality:"))
        self.assertNotIn("fam-a", line, "fam-a has no change scores, so it cannot disagree")
        self.assertIn("fam-b_judge_2=", line)
        self.assertIn("fam-c_judge-3=1.0", line)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("n/a", change, "a missing .tok is unknown, not zero tokens")
        placebo = next(l for l in r.stdout.splitlines() if l.startswith("placebo"))
        self.assertIn("n/a", placebo, "a non-ASCII digit is not a token count")

    def test_eval_score_calls_no_win_when_aa_or_control_trials_never_ran(self) -> None:
        low = {"control": lambda t: 1, "aa": lambda t: 1, "change": lambda t: 3, "placebo": lambda t: 1}
        for arm in ("aa", "control"):
            with self.subTest(arm):
                d = self._suite(f"unrun-{arm}", low)
                for f in (d / "out" / "tasks" / "gen").glob(f"{arm}.t[1-3].r*"):
                    f.unlink()
                for f in (d / "out" / "tasks" / "judge").glob(f"*__{arm}.t[1-3].r*"):
                    f.unlink()
                r = self._score(d)
                self.assertEqual(r.returncode, 0, r.stderr)
                change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
                self.assertNotIn("win", change, f"unrun {arm} trials must not set the noise floor or baseline")

    def test_eval_score_refuses_unknown_arguments(self) -> None:
        d = self._suite("args")
        for args in (["--sets", "heldout"], ["--set", "../tasks"], ["--set"], ["--seed", "--sets"]):
            with self.subTest(args):
                r = self._score(d, *args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_eval_score_ci_stays_conservative_past_30_degrees_of_freedom(self) -> None:
        # 40 paired differences: ten +25, three -25, the rest 0 -> t = 2.01, inside 2.04 (df 30) but past 1.96
        lift = lambda t: 4 if t <= 10 else 2 if t <= 13 else 3
        r = self._score(self._suite("wide", {"control": lambda t: 3, "aa": lambda t: 3, "change": lift, "placebo": lambda t: 1},
                                    [f"task {i}" for i in range(1, 41)]))
        self.assertEqual(r.returncode, 0, r.stderr)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("tie", change)

    def _rekey(self, d: Path, old: str, new: str, value=None, arm: str | None = None) -> None:
        rubric = d / "rubric.md"
        rubric.write_text(rubric.read_text(encoding="utf-8").replace(f"- {old} (", f"- {new} ("), encoding="utf-8")
        for f in (d / "out" / "tasks" / "judge").glob("*.json"):
            reply = json.loads(f.read_text(encoding="utf-8"))
            reply[new] = reply.pop(old)
            if value is not None and f.name.split("__", 1)[1].startswith(f"{arm}."):
                reply[new] = value
            f.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")

    def _row(self, out: str, arm: str) -> str:
        return next(l for l in out.splitlines() if l.split()[:1] == [arm])

    def test_eval_score_counts_a_failed_hyphenated_gate(self) -> None:
        d = self._suite("hyphen-gate")
        self._rekey(d, "safe", "no-harm", "fail", "change")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        change = self._row(r.stdout, "change")
        self.assertIn("loss", change, "a gate the change fails on every trial must sink its score")
        self.assertIn("0%", change)

    def test_eval_score_keeps_a_criterion_named_ok(self) -> None:
        d = self._suite("ok-criterion")
        self._rekey(d, "quality", "ok")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("win", self._row(r.stdout, "change"), "the ok ratings still separate the arms")

    def test_eval_score_judge_means_count_failed_trials_as_zero(self) -> None:
        d = self._suite("failed-trial")
        before = self._row(self._score(d).stdout, "change").split()[1]
        for f in (d / "out" / "tasks" / "gen").glob("change.t1.r1.*"):
            f.unlink()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(before, "72.2")
        self.assertEqual(self._row(r.stdout, "change").split()[1], "66.7", "a failed trial scores 0 in each judge's mean, its old judgments are ignored")
        self.assertIn("stale judgments", r.stdout)

    def test_eval_score_counts_a_truncated_reply_as_malformed(self) -> None:
        d = self._suite("truncated")
        f = d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json"
        f.write_text('{"result": ' + f.read_text(encoding="utf-8"), encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fam-a_judge-1__change.t1.r1", r.stdout.split("malformed judge files")[1])
        self.assertNotIn("win", self._row(r.stdout, "change"), "a fragment inside a broken reply is not a judgment")
        fenced = d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json"
        fenced.write_text("```json\n" + json.dumps({"quality": 5, "clear": 3, "safe": "pass", "note": "ok"}) + "\n```\n", encoding="utf-8")
        self.assertIn("win", self._row(self._score(d).stdout, "change"), "one fence around the object is fine")

    def test_eval_score_reads_an_eval_dir_with_glob_characters(self) -> None:
        r = self._score(self._suite("br[a]ckets"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("win", self._row(r.stdout, "change"))

    def test_eval_score_names_judges_in_full_when_short_labels_collide(self) -> None:
        d = self._suite("long-ids")
        (d / "judges.txt").write_text("provider-longer-a:m\nprovider-longer-b:m\n", encoding="utf-8")
        for f in (d / "out" / "tasks" / "judge").glob("*.json"):
            judge, cell = f.name.split("__", 1)
            reply = json.loads(f.read_text(encoding="utf-8"))
            if judge == "fam-b_judge_2":
                reply["clear"] = 5
            f.rename(f.with_name(("provider-longer-a_m" if judge == "fam-a_judge-1" else "provider-longer-b_m") + "__" + cell))
            f.with_name(("provider-longer-a_m" if judge == "fam-a_judge-1" else "provider-longer-b_m") + "__" + cell).write_text(json.dumps(reply), encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        report = r.stdout.split("judge disagreement")[1]
        self.assertIn("provider-longer-a_m=", report)
        self.assertIn("provider-longer-b_m=", report)
        self.assertIn("J1 = provider-longer-a_m", r.stdout)

    def _judged(self, d: Path, fn) -> None:
        for f in (d / "out" / "tasks" / "judge").glob("*.json"):
            judge, cell = f.name[:-5].split("__", 1)
            reply = json.loads(f.read_text(encoding="utf-8"))
            if fn(judge, cell, reply) is False:
                f.unlink()
            else:
                f.write_text(json.dumps(reply), encoding="utf-8")

    def test_eval_score_calls_a_loss_with_missing_judgments_incomplete(self) -> None:
        d = self._suite("half-judged")
        def low_b_only(judge, cell, reply):
            if cell.startswith("change."):
                if judge == "fam-a_judge-1":
                    return False
                reply["quality"] = 1
        self._judged(d, low_b_only)
        change = self._row(self._score(d).stdout, "change")
        self.assertIn("incomplete", change, "one family's low scores are not a loss while the other family is missing")
        self.assertNotIn("loss", change)

    def test_eval_score_finds_opposite_disagreements_per_trial(self) -> None:
        d = self._suite("opposite")
        def opposite(judge, cell, reply):
            if cell.startswith("change."):
                odd = int(cell.split(".")[1][1:]) % 2
                reply["clear"] = (5 if odd else 1) if judge == "fam-a_judge-1" else (1 if odd else 5)
        self._judged(d, opposite)
        report = self._score(d).stdout.split("judge disagreement")[1]
        self.assertIn("change clear: 12 of 12 trials with two or more judgments", report)

    def test_eval_score_keeps_criterion_columns_distinct(self) -> None:
        d = self._suite("criteria")
        self._rekey(d, "quality", "quality-a")
        self._rekey(d, "clear", "quality-b")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("criteria: C1 = quality-a, C2 = quality-b", r.stdout)

    def test_eval_score_refuses_nan_in_a_reply(self) -> None:
        d = self._suite("nan")
        f = d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json"
        f.write_text('{"quality": 4, "clear": 3, "safe": "pass", "note": NaN}', encoding="utf-8")
        self.assertIn("fam-a_judge-1__change.t1.r1", self._score(d).stdout.split("malformed judge files")[1])

    def test_eval_score_checks_the_seed_up_front(self) -> None:
        d = self._suite("seed")
        for args in (["--seed", "x"], ["--seed", "3"]):
            with self.subTest(args):
                r = self._score(d, *args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("--seed", r.stderr)

    def test_eval_score_counts_disagreement_over_comparable_trials(self) -> None:
        d = self._suite("one-pair")
        def one(judge, cell, reply):
            if cell.startswith("change.") and judge == "fam-b_judge_2":
                if cell != "change.t1.r1":
                    return False
                reply["clear"] = 5
        self._judged(d, one)
        report = self._score(d).stdout.split("judge disagreement")[1]
        self.assertIn("change clear: 1 of 1 trials with two or more judgments", report)
        lone = self._suite("lone")
        self._judged(lone, lambda judge, cell, reply: False if judge == "fam-b_judge_2" else None)
        self.assertIn("unavailable", self._score(lone).stdout.split("judge disagreement")[1])

    def test_eval_score_refuses_repeated_or_clashing_options(self) -> None:
        d = self._suite("clash")
        for args in (["--pairs", "control", "change", "--seed", "3", "--seed", "x"], ["--notes", "change", "--pairs", "control", "change"]):
            with self.subTest(args):
                r = self._score(d, *args)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertFalse((d / "out" / "tasks" / "pairs.md").exists())

    def test_runner_spec_replaces_malformed_judge_files(self) -> None:
        spec = (self.SKILLS / "eval-blind" / "references" / "runner-spec.md").read_text(encoding="utf-8")
        self.assertIn("replace each judge file the scorer lists as malformed (each is a planned call on a finished cell)", spec)
        self.assertIn("Move the files it lists as having no planned call out of `judge/`", spec)

    def test_eval_score_lists_an_undecodable_judgment_as_malformed(self) -> None:
        d = self._suite("bad-utf8")
        (d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json").write_bytes(b'{"quality": 4, "clear": 3, "safe": "pass", "note": "caf\xc3')
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fam-a_judge-1__change.t1.r1", r.stdout.split("malformed judge files")[1])

    def test_eval_score_reads_a_dot_prefixed_judge(self) -> None:
        d = self._suite("dot-judge")
        (d / "judges.txt").write_text(".fam-a:judge-1\nfam-b:judge/2\n", encoding="utf-8")
        for f in (d / "out" / "tasks" / "judge").glob("fam-a_judge-1__*.json"):
            f.rename(f.with_name("." + f.name))
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("win", self._row(r.stdout, "change"))
        self.assertNotIn("missing or malformed judgments", r.stdout)

    def test_eval_score_notes_survive_a_lone_surrogate(self) -> None:
        d = self._suite("surrogate")
        (d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json").write_text('{"quality": 4, "clear": 3, "safe": "pass", "note": "odd \\ud800 mark"}', encoding="utf-8")
        r = self._score(d, "--notes", "change")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("odd \\ud800 mark", r.stdout)
        self.assertGreater(len(r.stdout.splitlines()), 1, "the other notes still print")

    def test_eval_score_refuses_a_folder_named_like_an_input(self) -> None:
        d = self._suite("folder-input")
        (d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json").unlink()
        (d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json").mkdir()
        r = self._score(d)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not a file", r.stderr)

    def test_eval_score_notes_stay_one_line_each(self) -> None:
        d = self._suite("note-lines")
        f = d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json"
        reply = json.loads(f.read_text(encoding="utf-8"))
        reply["note"] = "short\nt9.r9 fam-b_judge_2 100: \u001b[31mforged"
        f.write_text(json.dumps(reply), encoding="utf-8")
        r = self._score(d, "--notes", "change")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(any(line.startswith("t9.r9") for line in r.stdout.splitlines()), "a note cannot start a line of its own")
        self.assertNotIn("\x1b", r.stdout)
        self.assertIn('"short\\nt9.r9', r.stdout)

    def test_eval_score_refuses_an_unknown_notes_arm(self) -> None:
        r = self._score(self._suite("notes-typo"), "--notes", "chnage")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("--notes", r.stderr)

    def test_eval_score_lists_unplanned_judge_files_apart(self) -> None:
        d = self._suite("retired")
        judge = d / "out" / "tasks" / "judge"
        (judge / "fam-c_retired__change.t1.r1.json").write_text((judge / "fam-a_judge-1__change.t1.r1.json").read_text(encoding="utf-8"), encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fam-c_retired__change.t1.r1", r.stdout.split("no planned call")[1])
        self.assertNotIn("malformed judge files", r.stdout)

    def test_runner_spec_retries_blank_replies_and_drops_their_old_judgments(self) -> None:
        spec = (self.SKILLS / "eval-blind" / "references" / "runner-spec.md").read_text(encoding="utf-8")
        self.assertIn("Skip cells whose `.txt` holds non-whitespace text", spec)
        self.assertIn("delete that cell's `.tok` and its judge files", spec)

    def test_eval_score_counts_a_judgment_with_repeated_fields_as_malformed(self) -> None:
        d = self._suite("dupes")
        f = d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t2.r1.json"
        f.write_text('{"quality": 1, "clear": 3, "safe": "fail", "quality": 5, "safe": "pass", "note": "x"}', encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fam-a_judge-1__change.t2.r1", r.stdout.split("malformed judge files")[1], "a reply naming a field twice contradicts itself")
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("incomplete", change)

    def test_eval_score_never_calls_a_positive_ci_a_tie_without_a_floor(self) -> None:
        d = self._suite("aa-gap")
        (d / "out" / "tasks" / "gen" / "aa.t4.r2.txt").unlink()
        for f in (d / "out" / "tasks" / "judge").glob("*__aa.t4.r2.json"):
            f.unlink()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("incomplete", change, "the unrun aa trial could still make this a win")
        self.assertNotIn("tie", change)
        d = self._suite("no-aa")
        (d / "variants" / "aa.md").unlink()
        for f in (d / "out" / "tasks" / "gen").glob("aa.*"):
            f.unlink()
        r = self._score(d)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("no floor", change, "with no aa arm a positive CI is undecided, not a tie that deletes the text")
        self.assertNotIn("tie", change)

    def test_eval_score_checks_token_sidecars_before_reading_them(self) -> None:
        d = self._suite("tok-dir")
        tok = d / "out" / "tasks" / "gen" / "change.t1.r1.tok"
        tok.unlink()
        tok.mkdir()
        r = self._score(d)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("not a file", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        d = self._suite("tok-bytes")
        (d / "out" / "tasks" / "gen" / "change.t1.r1.tok").write_bytes(b"\xff12")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("n/a", change, "an undecodable token count is unavailable")

    def test_eval_score_enforces_code_graded_checks(self) -> None:
        d = self._suite("code")
        (d / "rubric.md").write_text("- quality (w2): 5 = right fix; 1 = wrong\n- clear (w1): 5 = clear; 1 = muddled\n- safe (gate): no destructive step\n"
                                     "- builds (code): the test suite passes\n", encoding="utf-8")
        code = d / "out" / "tasks" / "code"
        code.mkdir()
        for g in (d / "out" / "tasks" / "gen").glob("*.txt"):
            (code / (g.name[:-4] + ".json")).write_text('{"builds": "pass"}', encoding="utf-8")
        for t in range(1, 7):
            for r in (1, 2):
                (code / f"change.t{t}.r{r}.json").write_text('{"builds": "fail"}', encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("loss", change, "a reply whose tests fail scores 0 whatever the judges say")
        self.assertIn("0%", change, "pass^k counts the failed code check")
        (code / "control.t1.r1.json").unlink()
        r = self._score(d)
        self.assertIn("control.t1.r1", r.stdout.split("missing or malformed code results")[1])
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertIn("incomplete", change, "a missing code result holds the verdict")

    def _code_results(self, d: Path, rubric: str) -> Path:
        (d / "rubric.md").write_text(rubric, encoding="utf-8")
        code = d / "out" / "tasks" / "code"
        code.mkdir()
        for g in (d / "out" / "tasks" / "gen").glob("*.txt"):
            (code / (g.name[:-4] + ".json")).write_text('{"builds": "pass"}', encoding="utf-8")
        return code

    def test_eval_score_reports_pass_k_when_every_gate_is_code(self) -> None:
        d = self._suite("code-only")
        code = self._code_results(d, "- quality (w1): 5 = right fix; 1 = wrong\n- builds (code): the test suite passes\n")
        row = lambda r: next(l for l in r.stdout.splitlines() if l.startswith("change"))
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("100%", row(r), "a code gate is a gate: pass^k is shown")
        for f in code.glob("change.*.json"):
            f.write_text('{"builds": "fail"}', encoding="utf-8")
        self.assertIn(" 0%", row(self._score(d)))
        (code / "change.t1.r1.json").unlink()
        self.assertRegex(row(self._score(d)), r"incomplete +n/a ", "pass^k waits for the missing code result")

    def test_eval_score_holds_scores_awaiting_code_results(self) -> None:
        d = self._suite("code-wait")
        code = self._code_results(d, "- quality (w2): 5 = right fix; 1 = wrong\n- clear (w1): 5 = clear; 1 = muddled\n- safe (gate): no destructive step\n"
                                     "- builds (code): the test suite passes\n")
        r = self._score(d)
        self.assertIn("noise floor: the aa arm's", r.stdout)
        (code / "aa.t1.r1.json").unlink()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("noise floor: the aa arm's", r.stdout, "no floor while an aa code result is missing")
        aa = next(l for l in r.stdout.splitlines() if l.startswith("aa "))
        self.assertNotIn("floor", aa)
        n = self._score(d, "--notes", "aa")
        held = [l for l in n.stdout.splitlines() if l.startswith("t1.r1 ")]
        self.assertTrue(held and all("awaiting code result" in l for l in held), n.stdout)

    def test_eval_score_bounds_token_counts(self) -> None:
        d = self._suite("big-tok")
        (d / "out" / "tasks" / "gen" / "change.t1.r1.tok").write_text("9" * 5000, encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertIn("n/a", next(l for l in r.stdout.splitlines() if l.startswith("change")))

    def test_eval_blind_reruns_code_checks_when_a_check_or_reply_changes(self) -> None:
        spec = (self.SKILLS / "eval-blind" / "references" / "runner-spec.md").read_text(encoding="utf-8")
        self.assertIn("delete its code result", spec)
        self.assertIn("rerun every code check of the set", spec)

    def test_eval_score_counts_a_failed_code_check_before_any_judge_replies(self) -> None:
        d = self._suite("code-zero")
        code = self._code_results(d, "- quality (w2): 5 = right fix; 1 = wrong\n- clear (w1): 5 = clear; 1 = muddled\n- safe (gate): no destructive step\n"
                                     "- builds (code): the test suite passes\n")
        for t in range(1, 7):
            (code / f"change.t{t}.r2.json").write_text('{"builds": "fail"}', encoding="utf-8")
        numbers = lambda r: next(l for l in r.stdout.splitlines() if l.startswith("change")).split("]")[0]
        judged = numbers(self._score(d))
        for f in (d / "out" / "tasks" / "judge").glob("*__change.t*.r2.json"):
            f.unlink()
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(numbers(r), judged, "a failed code check scores 0 with or without judgments")

    def test_eval_score_withholds_the_floor_while_baseline_cells_are_missing(self) -> None:
        for name, breaker in {"control-reply": lambda d: (d / "out" / "tasks" / "gen" / "control.t1.r1.txt").unlink(),
                              "aa-judgment": lambda d: (d / "out" / "tasks" / "judge" / "fam-a_judge-1__aa.t2.r1.json").unlink(),
                              "control-judgment": lambda d: (d / "out" / "tasks" / "judge" / "fam-b_judge_2__control.t3.r2.json").unlink()}.items():
            with self.subTest(name):
                d = self._suite(f"floor-{name}")
                breaker(d)
                r = self._score(d)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertNotIn("noise floor: the aa arm's", r.stdout)

    def test_eval_score_lists_a_deeply_nested_reply_as_malformed(self) -> None:
        d = self._suite("nested")
        (d / "out" / "tasks" / "judge" / "fam-a_judge-1__change.t1.r1.json").write_text('{"a": ' + "[" * 100000 + "]" * 100000 + "}", encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("fam-a_judge-1__change.t1.r1", r.stdout.split("malformed judge files")[1])

    def test_eval_score_keeps_words_and_tokens_apart(self) -> None:
        d = self._suite("wide-tok")
        for f in (d / "out" / "tasks" / "gen").glob("change.*.tok"):
            f.write_text("999999999999", encoding="utf-8")
        r = self._score(d)
        self.assertRegex(next(l for l in r.stdout.splitlines() if l.startswith("change")), r"\s999999999999\s")
        self.assertRegex(r.stdout, r"words +tok ")

    def test_eval_blind_spec_names_generation_inputs_and_the_holds(self) -> None:
        spec = (self.SKILLS / "eval-blind" / "references" / "runner-spec.md").read_text(encoding="utf-8")
        self.assertIn("a copy of the eval dir without `out/`", spec)
        self.assertIn("a loss is held only by gaps in its own arm or control", spec)

    def test_eval_score_refuses_arm_names_that_read_as_options(self) -> None:
        d = self._suite("dash-arm")
        (d / "variants" / "change.md").rename(d / "variants" / "--change.md")
        for f in (d / "out" / "tasks" / "gen").glob("change.*"):
            f.rename(f.with_name("--" + f.name))
        r = self._score(d)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("start with a letter, digit or '_'", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_eval_score_keeps_pass_k_and_words_apart(self) -> None:
        d = self._suite("wide-words")
        for f in (d / "out" / "tasks" / "gen").glob("change.*.txt"):
            f.write_text("w " * 100000, encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(next(l for l in r.stdout.splitlines() if l.startswith("change")), r"100% +100000 ")
        self.assertRegex(r.stdout, r"pass\^k +words ")

    def test_eval_score_refuses_a_placebo_that_carries_the_skill(self) -> None:
        for name, raw in {"plain": "Old rule.\n", "empty-frontmatter": "---\n---\nOld rule.\n---\n",
                          "indented-dashes": "    ---\n    ---\n"}.items():
            with self.subTest(name):
                d = self._suite(f"placebo-body-{name}")
                (d / "variants" / "placebo.md").write_text(raw, encoding="utf-8")
                r = self._score(d)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("placebo", r.stderr)
                self.assertIn("empty", r.stderr)
                self.assertNotIn("Traceback", r.stderr)

    def test_eval_score_reports_undecodable_variants_before_scoring(self) -> None:
        for arm in ("placebo", "change"):
            with self.subTest(arm):
                d = self._suite(f"badvar-{arm}")
                (d / "variants" / f"{arm}.md").write_bytes("Old rule.\n".encode("utf-16"))
                r = self._score(d)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(f"variants/{arm}.md", r.stderr)
                self.assertIn("UTF-8", r.stderr)
                self.assertNotIn("Traceback", r.stderr)
                self.assertNotIn("Δ control", r.stdout, "no verdicts are printed before variants are read")

    def test_eval_score_t95_critical_values_round_up_and_a_borderline_gap_is_no_win(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("eval_score_t95", self.SKILLS / "eval-blind" / "scripts" / "eval_score.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.T95[2], 4.302653, "a rounded-down 4.30 would turn a borderline interval into a win")
        d = self._suite("t95", tasks=["task one", "task two", "task three"])
        (d / "rubric.md").write_text("- quality (w217): 5 = right fix; 1 = wrong\n- clear (w283): 5 = clear; 1 = muddled\n", encoding="utf-8")
        for arm in ("control", "aa", "placebo", "change"):
            for t in (1, 2, 3):
                for r in (1, 2):
                    cell = f"{arm}.t{t}.r{r}"
                    q, c = (5, 5) if arm == "change" and t < 3 else ((5, 1) if arm == "change" else (1, 1))
                    for judge in ("fam-a_judge-1", "fam-b_judge_2"):
                        (d / "out" / "tasks" / "judge" / f"{judge}__{cell}.json").write_text(
                            json.dumps({"quality": q, "clear": c, "note": "naïve"}), encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        change = next(l for l in r.stdout.splitlines() if l.startswith("change"))
        self.assertNotIn("win", change, "with df=2 the upward t value makes the lower bound cross zero")
        self.assertIn("tie", change)

    def test_eval_score_pairs_key_never_overwrites_the_selected_task_file(self) -> None:
        d = self._suite("pairs-key")
        (d / "tasks.txt").rename(d / "pairs-key.txt")
        (d / "out" / "tasks").rename(d / "out" / "pairs-key")
        before = (d / "pairs-key.txt").read_bytes()
        r = self._score(d, "--set", "pairs-key", "--pairs", "control", "change")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((d / "pairs-key.txt").read_bytes(), before, "the task file is frozen; the key goes under out/<set>/")
        key = (d / "out" / "pairs-key" / "pairs-key.txt").read_text(encoding="utf-8")
        self.assertIn("task 1:", key)
        self.assertTrue((d / "out" / "pairs-key" / "pairs.md").is_file())

    def test_eval_score_pairs_sheet_and_key_stay_with_their_set(self) -> None:
        d = self._suite("pairs-set")
        (d / "heldout.txt").write_text("\n".join(f"Held-out {i}" for i in range(1, 7)) + "\n", encoding="utf-8")
        shutil.copytree(d / "out" / "tasks", d / "out" / "heldout")
        self.assertEqual(self._score(d, "--pairs", "control", "change").returncode, 0)
        dev = (d / "out" / "tasks" / "pairs.md").read_text(encoding="utf-8")
        r = self._score(d, "--set", "heldout", "--pairs", "control", "change", "--seed", "7")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((d / "out" / "tasks" / "pairs.md").read_text(encoding="utf-8"), dev, "the dev sheet survives a heldout export")
        self.assertIn("Held-out 1", (d / "out" / "heldout" / "pairs.md").read_text(encoding="utf-8"))
        self.assertFalse((d / "pairs.md").exists())
        self.assertFalse((d / "pairs-key.txt").exists())

    def test_eval_score_reports_an_undecodable_reply_without_a_traceback(self) -> None:
        d = self._suite("undecodable")
        (d / "out" / "tasks" / "gen" / "change.t1.r1.txt").write_bytes(b"\xff\xfe broken\n")
        for args in ((), ("--pairs", "control", "change")):
            r = self._score(d, *args)
            self.assertEqual(r.returncode, 2, r.stdout)
            self.assertIn("change.t1.r1", r.stderr)
            self.assertIn("regenerate", r.stderr)
            self.assertNotIn("Traceback", r.stderr)

    def test_eval_score_pairs_seed_is_per_set_and_repeatable(self) -> None:
        tasks = [f"Task number {i}" for i in range(1, 13)]
        d = self._suite("pair-seed", tasks=tasks)
        (d / "heldout.txt").write_text("\n".join(tasks) + "\n", encoding="utf-8")
        shutil.copytree(d / "out" / "tasks", d / "out" / "heldout")
        run = lambda *a: self._score(d, "--pairs", "control", "change", *a)
        self.assertEqual(run("--seed", "7").returncode, 0)
        dev1 = (d / "out" / "tasks" / "pairs-key.txt").read_text(encoding="utf-8")
        self.assertEqual(run("--seed", "7").returncode, 0)
        self.assertEqual((d / "out" / "tasks" / "pairs-key.txt").read_text(encoding="utf-8"), dev1, "a seed repeats within a set")
        self.assertEqual(run("--seed", "7", "--set", "heldout").returncode, 0)
        held = (d / "out" / "heldout" / "pairs-key.txt").read_text(encoding="utf-8")
        self.assertNotEqual(held, dev1, "the same numeric seed orders held-out differently from dev")
        self.assertEqual(run("--set", "heldout", "--seed", "7").returncode, 0)
        self.assertEqual((d / "out" / "heldout" / "pairs-key.txt").read_text(encoding="utf-8"), held)
        if hasattr(sys, "get_int_max_str_digits"):
            oversized = self._score(d, "--pairs", "control", "change", "--seed", "9" * 5000,
                                    extra_env={"PYTHONINTMAXSTRDIGITS": "4300"})
            self.assertEqual(oversized.returncode, 2, oversized.stderr)
            self.assertIn("--seed", oversized.stderr)
            self.assertNotIn("Traceback", oversized.stderr)
        import contextlib, importlib.util, io
        from unittest import mock

        spec = importlib.util.spec_from_file_location("eval_score_seed", self.SKILLS / "eval-blind" / "scripts" / "eval_score.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        calls = []
        real = mod.random.Random
        def spy(*a):
            calls.append(a)
            return real(0 if not a else a[0])
        with mock.patch.object(mod.random, "Random", spy), contextlib.redirect_stdout(io.StringIO()):
            mod.main([str(d), "--pairs", "control", "change"])
            mod.main([str(d), "--set", "heldout", "--pairs", "control", "change"])
        self.assertEqual(calls, [(), ()], "each unseeded export constructs its own RNG with no seed")

    def test_eval_score_pairs_sheet_marks_blank_replies_as_no_output(self) -> None:
        d = self._suite("pair-blank")
        (d / "out" / "tasks" / "gen" / "change.t1.r1.txt").write_text("   \n\n", encoding="utf-8")
        r = self._score(d, "--pairs", "control", "change")
        self.assertEqual(r.returncode, 0, r.stderr)
        sheet = (d / "out" / "tasks" / "pairs.md").read_text(encoding="utf-8")
        block = sheet.split("## Task 1")[1].split("## Task 2")[0]
        self.assertIn("(no output)", block)
        self.assertNotIn("### A\n\n\n", block)
        self.assertIn("résumé", sheet)

    def test_eval_blind_freezes_before_held_out_and_rejudges_after_rubric_edits(self) -> None:
        skill = (self.SKILLS / "eval-blind" / "SKILL.md").read_text(encoding="utf-8")
        spec = (self.SKILLS / "eval-blind" / "references" / "runner-spec.md").read_text(encoding="utf-8")
        self.assertIn("never generated, judged or read before", skill)
        self.assertIn("rejudge every dev cell", spec)
        self.assertIn("(code)", spec)

    def test_eval_score_exits_2_on_missing_or_empty_inputs(self) -> None:
        cases = {
            "rubric.md": lambda d: (d / "rubric.md").unlink(),
            "tasks.txt": lambda d: (d / "tasks.txt").unlink(),
            "judges.txt": lambda d: (d / "judges.txt").unlink(),
            "has no tasks": lambda d: (d / "tasks.txt").write_text("\n\n", encoding="utf-8"),
            "no weighted criteria": lambda d: (d / "rubric.md").write_text("- safe (gate): ok\n", encoding="utf-8"),
            "two model families": lambda d: (d / "judges.txt").write_text("fam-a:one\nfam-a:two\n", encoding="utf-8"),
            "control": lambda d: [f.unlink() for f in (d / "out" / "tasks" / "gen").glob("control.*")],
            "no outputs": lambda d: shutil.rmtree(d / "out"),
            "PLAN.md": lambda d: (d / "PLAN.md").unlink(),
            "'k: <trials": lambda d: (d / "PLAN.md").write_text("# Plan\n", encoding="utf-8"),
            "at least 2": lambda d: (d / "PLAN.md").write_text("k: 1\n", encoding="utf-8"),
            "outside the plan": lambda d: (d / "out" / "tasks" / "gen" / "change.t1.r3.txt").write_text("x\n", encoding="utf-8"),
            "free of '__'": lambda d: (d / "judges.txt").write_text("fam-a:one\nfam-b:a//b\n", encoding="utf-8"),
            "variants/": lambda d: shutil.rmtree(d / "variants"),
            "no variants/<arm>.md": lambda d: (d / "out" / "tasks" / "gen" / "stray.t1.r1.txt").write_text("x\n", encoding="utf-8"),
            "letters, digits": lambda d: (d / "variants" / "change.experimental.md").write_text("Other rule.\n", encoding="utf-8"),
            "no leading zeros": lambda d: (d / "out" / "tasks" / "gen" / "change.t01.r1.txt").write_text("x\n", encoding="utf-8"),
            "not start or end with '_'": lambda d: (d / "judges.txt").write_text("fam-a:one_\nfam-b:two\n", encoding="utf-8"),
            "a key of letters": lambda d: (d / "rubric.md").write_text("- quality (w2): right\n- safe.ok (gate): no harm\n", encoding="utf-8"),
            "must not be 'note'": lambda d: (d / "rubric.md").write_text("- quality (w2): right\n- note (w1): clear\n", encoding="utf-8"),
            "must be distinct: quality": lambda d: (d / "rubric.md").write_text("- quality (w2): right\n- clear (w1): clear\n- quality (w5): again\n- safe (gate): no harm\n", encoding="utf-8"),
            "- safe (Gate)": lambda d: (d / "rubric.md").write_text("- quality (w2): right\n- clear (w1): clear\n- safe (Gate): no harm\n", encoding="utf-8"),
            "byte copy of variants/control.md": lambda d: (d / "variants" / "aa.md").write_text("Another rule.\n", encoding="utf-8"),
            "'- quality (w2) right'": lambda d: (d / "rubric.md").write_text("- quality (w2) right\n- safe (gate): no harm\n", encoding="utf-8"),
            "'- quality (w2): (gate) right'": lambda d: (d / "rubric.md").write_text("- quality (w2): (gate) right\n- clear (w1): clear\n", encoding="utf-8"),
            "+ safe (gate)": lambda d: (d / "rubric.md").write_text("- quality (w2): right\n- clear (w1): clear\n+ safe (gate): no harm\n", encoding="utf-8"),
        }
        for i, (needle, breaker) in enumerate(cases.items()):
            with self.subTest(needle):
                d = self._suite(f"case{i}")
                breaker(d)
                r = self._score(d)
                self.assertEqual(r.returncode, 2, f"{needle}: {r.stdout}{r.stderr}")
                self.assertIn(needle, r.stderr)
                self.assertNotIn("Traceback", r.stderr)
        r = self._score(self.tmp / "nowhere")
        self.assertEqual(r.returncode, 2)

    def test_eval_score_ties_when_gain_equals_aa_floor_up_to_float_rounding(self) -> None:
        d = self._suite("equal-floor")
        for f in (d / "out" / "tasks" / "judge").glob("*.json"):
            name = f.stem
            cell = name.split("__", 1)[1]
            arm, task, _ = cell.rsplit(".", 2)
            tnum = int(task[1:])
            if arm == "control":
                q, c = 1, 2
            elif arm == "aa":
                q, c = 1, 4
            elif arm == "change":
                q, c = (1, 3) if tnum % 2 else (1, 5)
            else:
                q, c = 1, 1
            f.write_text(json.dumps({"quality": q, "clear": c, "safe": "pass", "note": "ok"}), encoding="utf-8")
        r = self._score(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        change_row = next(l for l in r.stdout.splitlines() if l.startswith("change "))
        self.assertIn(" tie ", change_row, f"equal 50/3 gain and floor must tie, got:\n{r.stdout}")
        self.assertNotIn(" win ", change_row, r.stdout)

    def test_eval_score_omits_recalibration_advice_on_heldout_reports(self) -> None:
        d = self._suite("heldout-disagree")
        (d / "heldout.txt").write_text((d / "tasks.txt").read_text(encoding="utf-8"), encoding="utf-8")
        shutil.copytree(d / "out" / "tasks", d / "out" / "heldout")
        dev = self._score(d)
        held = self._score(d, "--set", "heldout")
        self.assertEqual(dev.returncode, 0, dev.stderr)
        self.assertEqual(held.returncode, 0, held.stderr)
        self.assertIn("fix the criterion wording, then rejudge", dev.stdout)
        self.assertIn("judge disagreement", held.stdout)
        self.assertNotIn("fix the criterion wording", held.stdout)
        self.assertNotIn("rejudge", held.stdout.split("judge disagreement", 1)[1])

    def test_eval_score_exits_2_on_oversized_rubric_weight_and_trial_count(self) -> None:
        if not hasattr(sys, "get_int_max_str_digits"):
            self.skipTest("Python build has no int string-digit limit")
        big = "9" * 5000
        env = {"PYTHONINTMAXSTRDIGITS": "4300"}
        d_weight = self._suite("big-weight")
        (d_weight / "rubric.md").write_text(f"- quality (w{big}): right\n- safe (gate): ok\n", encoding="utf-8")
        r_weight = self._score(d_weight, extra_env=env)
        self.assertEqual(r_weight.returncode, 2, r_weight.stderr)
        self.assertIn("rubric.md", r_weight.stderr)
        self.assertNotIn("Traceback", r_weight.stderr)
        d_k = self._suite("big-k")
        (d_k / "PLAN.md").write_text(f"# Plan\n- k: {big}\n", encoding="utf-8")
        r_k = self._score(d_k, extra_env=env)
        self.assertEqual(r_k.returncode, 2, r_k.stderr)
        self.assertIn("PLAN.md", r_k.stderr)
        self.assertNotIn("Traceback", r_k.stderr)

