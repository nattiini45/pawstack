#!/usr/bin/env python3
"""Gate headless Unreal Engine runs, the engine pin and editors the agent did not start. Stdlib only.

  unreal_gate.py pin --engine ENGINE_ROOT --expect 5.9.0 [--changelist N] [--project Game.uproject]
  unreal_gate.py busy --project Game.uproject [--engine ENGINE_ROOT] [--mine PID]...
  unreal_gate.py run --timeout S [--marker TEXT]... [--result-file F] [--min-tests N]
                     [--read-log Saved/Logs/Game.log] [--allow-error RE]... [--log F] -- UnrealEditor ... | RunUAT ...

Exit 0 pass, 1 fail, 2 bad input. Each mode prints one JSON verdict.
pawstack's own code; the facts it checks are described in references/unreal.md.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

LOG_ERROR = re.compile(r"\bLog\w+:\s+(?:Error|Fatal):|^\s*Fatal error|^\s*(?:ERROR|Error):\s", re.I)
TESTS_DONE = re.compile(r"Automation Test Queue Empty\s+(\d+)\s+tests? performed", re.I)
TESTS_FOUND = re.compile(r"Found\s+(\d+)\s+automation tests? based on", re.I)
TESTS_COMPLETE = re.compile(r"TEST COMPLETE\. EXIT CODE:\s*(-?\d+)", re.I)
LINE_PREFIX = re.compile(r"^\s*(?:\[[^\]]*\]\[\s*\d+\])?\s*(?:LogInit:\s+Display:\s+)?")
MIN_MARKER = 8
TEST_FAILED = re.compile(r"Result=\{(?:Fail|Failed|Error)\}", re.I)
UAT_EXIT = re.compile(r"AutomationTool exiting with ExitCode=(\d+)", re.I)
MATERIAL_FAIL = re.compile(r"Failed to compile Material", re.I)
PYTHON_ERROR = re.compile(r"\bLogPython:\s+Error:", re.I)
CONFLICT = re.compile(r"ConflictingInstance|conflicting instance of UnrealBuildTool", re.I)
EDITOR = re.compile(r"UnrealEditor|UE4Editor", re.I)
BUILD = re.compile(r"UnrealBuildTool|AutomationTool|RunUAT", re.I)


class BadInput(Exception):
    pass


def emit(verdict: dict) -> int:
    print(json.dumps(verdict, indent=2, sort_keys=True))
    return 0 if verdict["ok"] else 1


def cmd_pin(a) -> dict:
    vf = Path(a.engine) / "Engine" / "Build" / "Build.version"
    try:
        v = json.loads(vf.read_text(encoding="utf-8-sig"))
        got = f"{int(v['MajorVersion'])}.{int(v['MinorVersion'])}.{int(v['PatchVersion'])}"
        cl = int(v.get("Changelist", 0))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise BadInput(f"cannot read the engine version from {vf}: {exc}") from None
    if not re.fullmatch(r"\d+\.\d+\.\d+", a.expect):
        raise BadInput("--expect takes MAJOR.MINOR.PATCH, for example 5.9.0")
    fails = []
    if got != a.expect:
        fails.append(f"engine is {got}, the pin is {a.expect}: never substitute another engine silently")
    if a.changelist is not None and cl != a.changelist:
        fails.append(f"changelist {cl}, the pin is {a.changelist}")
    assoc = None
    if a.project:
        try:
            assoc = json.loads(Path(a.project).read_text(encoding="utf-8-sig")).get("EngineAssociation")
        except (OSError, ValueError) as exc:
            raise BadInput(f"cannot read {a.project}: {exc}") from None
        minor = ".".join(a.expect.split(".")[:2])
        if isinstance(assoc, str) and re.fullmatch(r"\d+\.\d+", assoc) and assoc != minor:
            fails.append(f"{Path(a.project).name} asks for engine {assoc}, the pin is {a.expect}")
    return {"mode": "pin", "ok": not fails, "fails": fails, "engine": got, "changelist": cl,
            "branch": v.get("BranchName"), "engine_association": assoc}


def processes() -> list[tuple[int, str]]:
    if os.name == "nt":
        cmd = ["powershell", "-NoProfile", "-Command",
               "Get-CimInstance Win32_Process | ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }"]
    else:
        cmd = ["ps", "-axww", "-o", "pid=,args="]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=True).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise BadInput(f"cannot list processes with {cmd[0]}: {exc}") from None
    rows = []
    for line in out.splitlines():
        pid, _, args = line.strip().partition(" ")
        if pid.isdigit():
            rows.append((int(pid), args.strip()))
    return rows


def gate_wrapper(args: str) -> bool:
    gate = args.lower().find("unreal_gate.py")
    hits = [m.start() for m in (EDITOR.search(args), BUILD.search(args)) if m]
    return gate >= 0 and all(gate < h for h in hits)


def cmd_busy(a) -> dict:
    proj = Path(a.project)
    if proj.suffix.lower() != ".uproject":
        raise BadInput("--project takes the .uproject file")
    me = {os.getpid(), os.getppid(), *a.mine}
    needles = {proj.name.lower(), str(proj.resolve()).lower()}
    editors, builds = [], []
    for pid, args in processes():
        if pid in me or gate_wrapper(args):
            continue
        low = args.lower()
        if EDITOR.search(args) and any(n in low for n in needles):
            editors.append({"pid": pid, "args": args[:300]})
        elif a.engine and BUILD.search(args) and str(Path(a.engine).resolve()).lower() in low:
            builds.append({"pid": pid, "args": args[:300]})
    fails = []
    if editors:
        fails.append(f"{len(editors)} editor or game process(es) you did not start are open on {proj.name}: "
                     "leave them and any Play In Editor session alone; ask before quitting, relaunching or loading a level")
    if builds:
        fails.append(f"{len(builds)} build tool process(es) already run from this engine: one UnrealBuildTool per engine install, wait for it")
    return {"mode": "busy", "ok": not fails, "fails": fails, "editors": editors, "builds": builds,
            "note": "processes started under another name (argv[0]) are not seen; say so when you rely on this"}


def run_bounded(cmd: list[str], timeout: float) -> tuple[int | None, str]:
    kw = {"start_new_session": True} if os.name == "posix" else {}
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    except OSError as exc:
        raise BadInput(f"cannot start {cmd[0]!r}: {exc}") from None
    try:
        out, _ = proc.communicate(timeout=timeout)
        code: int | None = proc.returncode
    except subprocess.TimeoutExpired:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False)
        out, _ = proc.communicate()
        code = None
    return code, out.decode("utf-8", errors="replace")


def cmd_run(a) -> dict:
    if not a.cmd:
        raise BadInput("give the command after --")
    if not a.marker and not a.result_file and a.min_tests is None:
        raise BadInput("give --marker, --result-file or --min-tests: a run with no positive sign checks nothing")
    short = [m for m in a.marker if len(m.strip()) < MIN_MARKER]
    if short:
        raise BadInput(f"marker {short[0]!r} is too short to be unique; an engine line can contain it. "
                       f"Log a string of {MIN_MARKER}+ characters only your script prints, such as SCRATCH_JOB_OK")
    allow = [re.compile(p) for p in a.allow_error]
    started = time.time()
    code, out = run_bounded(a.cmd, a.timeout)
    if a.log:
        Path(a.log).write_text(out, encoding="utf-8")
    fails = []
    if a.read_log:
        lf = Path(a.read_log)
        if not lf.is_file() or lf.stat().st_mtime < started - 1:
            fails.append(f"log {lf} was not written by this run: read the project's own log after the run, not an old one")
        else:
            out += "\n" + lf.read_text(encoding="utf-8", errors="replace")
    lines = out.splitlines()
    errors, allowed, materials, seen = [], [], [], set()
    for ln in lines:
        key = LINE_PREFIX.sub("", ln).strip()
        if key in seen:
            continue
        if MATERIAL_FAIL.search(ln):
            seen.add(key)
            (allowed if any(r.search(ln) for r in allow) else materials).append(key[:300])
        elif LOG_ERROR.search(ln):
            seen.add(key)
            (allowed if any(r.search(ln) for r in allow) else errors).append(key[:300])
    uat = [int(m.group(1)) for m in UAT_EXIT.finditer(out)]
    if code is None:
        fails.insert(0, f"timeout: no exit within {a.timeout:g} s; process tree killed. Run `busy` to confirm no editor you started is left")
    elif code != 0:
        if PYTHON_ERROR.search(out):
            fails.append(f"exit {code}: the Python script raised; read the LogPython traceback (the code differs by mode and build)")
        elif CONFLICT.search(out):
            fails.append(f"exit {code}: the log names a conflicting UnrealBuildTool on this engine; wait for it and retry "
                         "rather than chasing the SDK error AutomationTool may report")
        else:
            fails.append(f"exit {code}")
    if uat and uat[-1] != 0 and code == 0:
        fails.append(f"AutomationTool reported ExitCode={uat[-1]} while the process exited 0")
    if materials:
        fails.append(f"{len(materials)} 'Failed to compile Material' line(s): the game draws the Default Material, and exit 0 hides it")
    if errors:
        fails.append(f"{len(errors)} error line(s) in the log")
    missing = [m for m in a.marker if m not in out]
    if missing:
        fails.append("marker not printed: " + ", ".join(repr(m) for m in missing))
    result = None
    if a.result_file:
        rf = Path(a.result_file)
        if not rf.is_file() or rf.stat().st_size == 0:
            fails.append(f"result file {rf} missing or empty: the script did not finish (print() does not reach a redirected commandlet log)")
        elif rf.stat().st_mtime < started - 1:
            fails.append(f"result file {rf} is older than this run: a stale result is not a read")
        else:
            result = rf.stat().st_size
    tests = [int(m.group(1)) for m in TESTS_DONE.finditer(out)]
    complete = [int(m.group(1)) for m in TESTS_COMPLETE.finditer(out)]
    if not tests and complete:
        tests = [int(m.group(1)) for m in TESTS_FOUND.finditer(out)]
    if complete and complete[-1] != 0:
        fails.append(f"the automation run logged TEST COMPLETE. EXIT CODE: {complete[-1]}")
    failed_tests = len({LINE_PREFIX.sub("", ln).strip() for ln in lines if TEST_FAILED.search(ln)})
    if a.min_tests is not None:
        ran = tests[-1] if tests else 0
        if ran < a.min_tests:
            fails.append(f"{ran} automation test(s) ran, expected at least {a.min_tests}: a filter that matches nothing passes empty")
    if failed_tests:
        fails.append(f"{failed_tests} automation test(s) failed")
    return {"mode": "run", "ok": not fails, "fails": fails, "exit": code, "uat_exit": uat[-1] if uat else None,
            "errors": errors[:20], "material_failures": materials[:20], "allowed": allowed[:20], "markers_missing": missing,
            "tests_performed": tests[-1] if tests else None, "tests_failed": failed_tests, "result_file_bytes": result}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd: list[str] = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    ap = argparse.ArgumentParser(prog="unreal_gate.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="mode", required=True)
    p = sub.add_parser("pin")
    p.add_argument("--engine", required=True)
    p.add_argument("--expect", required=True)
    p.add_argument("--changelist", type=int)
    p.add_argument("--project")
    b = sub.add_parser("busy")
    b.add_argument("--project", required=True)
    b.add_argument("--engine")
    b.add_argument("--mine", type=int, action="append", default=[])
    r = sub.add_parser("run")
    r.add_argument("--timeout", type=float, required=True)
    r.add_argument("--marker", action="append", default=[])
    r.add_argument("--result-file")
    r.add_argument("--min-tests", type=int)
    r.add_argument("--read-log", help="The project's own log (Saved/Logs/<Project>.log), read after the run; redirected stdout can be partial")
    r.add_argument("--allow-error", action="append", default=[])
    r.add_argument("--log")
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    a.cmd = cmd
    try:
        if a.mode == "run" and a.timeout <= 0:
            raise BadInput("--timeout must be above 0")
        return emit({"pin": cmd_pin, "busy": cmd_busy, "run": cmd_run}[a.mode](a))
    except BadInput as exc:
        print(f"unreal_gate: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
