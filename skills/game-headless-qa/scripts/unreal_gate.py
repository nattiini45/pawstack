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
import contextlib
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

LOG_ERROR = re.compile(r"\bLog\w+:\s+(?:Error|Fatal):|^\s*Fatal error|^\s*(?:ERROR|Error):\s", re.I)
TESTS_DONE = re.compile(r"Automation Test Queue Empty\s+(\d+)\s+tests? performed", re.I)
TESTS_FOUND = re.compile(r"Found\s+(\d+)\s+automation tests? based on", re.I)
TESTS_COMPLETE = re.compile(r"TEST COMPLETE\. EXIT CODE:\s*(-?\d+)", re.I)
LINE_PREFIX = re.compile(r"^\s*(?:\[[^\]]*\]\[\s*\d+\])?\s*(?:LogInit:\s+Display:\s+)?")
MIN_MARKER = 8
DRAIN_TIMEOUT = 5.0
WINDOWS = os.name == "nt"
TEST_FAILED = re.compile(r"Result=\{(?:Fail|Failed|Error)\}", re.I)
TEST_COMPLETED_PATH = re.compile(r"Test Completed\.\s*Result=\{[^}]*\}.*?Path=\{([^}]+)\}", re.I)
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


def opens_project(args: str, proj: Path) -> bool:
    """True when an argument names this .uproject: an absolute path must point at it, a bare filename matches by name."""
    target = os.path.normcase(os.path.realpath(proj))
    name = proj.name.lower()
    for raw in re.findall(r'"[^"]*"|\'[^\']*\'|\S+', args):
        raw = raw.strip("\"'")
        for tok in [raw] + ([raw.split("=", 1)[1]] if "=" in raw else []):
            if not tok.lower().endswith(".uproject"):
                continue
            if os.path.isabs(tok):
                if os.path.normcase(os.path.realpath(tok)) == target:
                    return True
            elif tok.lower() == name:
                return True
    return False


def cmd_busy(a) -> dict:
    proj = Path(a.project)
    if proj.suffix.lower() != ".uproject":
        raise BadInput("--project takes the .uproject file")
    me = {os.getpid(), os.getppid(), *a.mine}
    editors, builds = [], []
    for pid, args in processes():
        if pid in me or gate_wrapper(args):
            continue
        low = args.lower()
        if EDITOR.search(args) and opens_project(args, proj):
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


def _kill_tree(proc: subprocess.Popen) -> None:
    if not WINDOWS:
        with contextlib.suppress(OSError):
            os.killpg(proc.pid, signal.SIGKILL)
        return
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, check=False, timeout=DRAIN_TIMEOUT)
    with contextlib.suppress(OSError):
        proc.kill()


def run_bounded(cmd: list[str], timeout: float) -> tuple[int | None, str, bool]:
    """Run cmd, kill its process tree at the timeout, and never wait longer than DRAIN_TIMEOUT for output.

    Returns (exit code or None on timeout, output read, complete). complete is True only when the output
    reached EOF within the drain deadline; a detached descendant holding the pipe makes cleanup incomplete.
    """
    kw = {} if WINDOWS else {"start_new_session": True}
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    except OSError as exc:
        raise BadInput(f"cannot start {cmd[0]!r}: {exc}") from None
    chunks: list[bytes] = []
    eof = [False]
    fd = proc.stdout.fileno()

    def reader() -> None:
        with contextlib.suppress(OSError, ValueError):
            while True:
                block = os.read(fd, 65536)
                if not block:
                    eof[0] = True
                    return
                chunks.append(block)

    pump = threading.Thread(target=reader, daemon=True)
    pump.start()
    try:
        code: int | None = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_tree(proc)
        with contextlib.suppress(subprocess.TimeoutExpired):
            proc.wait(timeout=DRAIN_TIMEOUT)
        code = None
    pump.join(DRAIN_TIMEOUT)
    complete = eof[0] and not pump.is_alive()
    return code, b"".join(list(chunks)).decode("utf-8", errors="replace"), complete


def same_path(one: str, other: str) -> bool:
    first, second = Path(one), Path(other)
    with contextlib.suppress(OSError):
        if first.resolve() == second.resolve():
            return True
    with contextlib.suppress(OSError):
        if first.exists() and second.exists() and os.path.samefile(first, second):
            return True
    return False


def stamp(path: Path) -> tuple[int, int, int, int] | None:
    try:
        st = path.stat()
    except OSError:
        return None
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)


def cmd_run(a) -> dict:
    if not a.cmd:
        raise BadInput("give the command after --")
    if not a.marker and not a.result_file and a.min_tests is None:
        raise BadInput("give --marker, --result-file or --min-tests: a run with no positive sign checks nothing")
    if a.min_tests is not None and a.min_tests < 1:
        raise BadInput("--min-tests must be at least 1: a minimum of 0 or less checks nothing")
    short = [m for m in a.marker if len(m.strip()) < MIN_MARKER]
    if short:
        raise BadInput(f"marker {short[0]!r} is too short to be unique; an engine line can contain it. "
                       f"Log a string of {MIN_MARKER}+ characters only your script prints, such as SCRATCH_JOB_OK")
    try:
        allow = [re.compile(p) for p in a.allow_error]
    except (re.error, RecursionError, OverflowError) as exc:
        raise BadInput(f"bad --allow-error pattern: {exc}") from None
    for label, evidence in (("--read-log", a.read_log), ("--result-file", a.result_file)):
        if a.log and evidence and same_path(a.log, evidence):
            raise BadInput(f"--log {a.log} aliases {label} {evidence}: the captured stdout would overwrite the evidence; write the log elsewhere")
    started = time.time_ns()
    log_path = Path(a.read_log) if a.read_log else None
    result_path = Path(a.result_file) if a.result_file else None
    log_before = stamp(log_path) if log_path is not None else None
    result_before = stamp(result_path) if result_path is not None else None
    code, out, complete = run_bounded(a.cmd, a.timeout)
    if a.log:
        Path(a.log).write_text(out, encoding="utf-8")
    fails = []
    if log_path is not None:
        after = stamp(log_path)
        if after is None:
            fails.append(f"log {log_path} was not written by this run: read the project's own log after the run, not an old one")
        elif after[3] < started - 1_000_000_000:
            fails.append(f"log {log_path} was not written by this run: read the project's own log after the run, not an old one")
        elif log_before is not None and after == log_before:
            fails.append(f"log {log_path} was not written by this run: it is unchanged since before the launch")
        else:
            raw = log_path.read_bytes()
            if log_before is not None and (after[0], after[1]) == (log_before[0], log_before[1]) and after[2] >= log_before[2]:
                raw = raw[log_before[2]:]
            out += "\n" + raw.decode("utf-8", errors="replace")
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
    uat_nonzero = sorted({v for v in uat if v != 0})
    if code is None:
        if complete:
            fails.insert(0, f"timeout: no exit within {a.timeout:g} s; process tree killed. Run `busy` to confirm no editor you started is left")
        else:
            fails.insert(0, f"timeout: no exit within {a.timeout:g} s; cleanup did not finish, a descendant may still hold the output open (partial output kept). "
                            "Run `busy` to confirm no editor you started is left")
    elif code != 0:
        if PYTHON_ERROR.search(out):
            fails.append(f"exit {code}: the Python script raised; read the LogPython traceback (the code differs by mode and build)")
        elif CONFLICT.search(out):
            fails.append(f"exit {code}: the log names a conflicting UnrealBuildTool on this engine; wait for it and retry "
                         "rather than chasing the SDK error AutomationTool may report")
        else:
            fails.append(f"exit {code}")
    if uat_nonzero and code == 0:
        fails.append(f"AutomationTool reported {', '.join(f'ExitCode={v}' for v in uat_nonzero)} while the process exited 0")
    if materials:
        fails.append(f"{len(materials)} 'Failed to compile Material' line(s): the game draws the Default Material, and exit 0 hides it")
    if errors:
        fails.append(f"{len(errors)} error line(s) in the log")
    missing = [m for m in a.marker if m not in out]
    if missing:
        fails.append("marker not printed: " + ", ".join(repr(m) for m in missing))
    result = None
    if result_path is not None:
        after = stamp(result_path)
        if after is None or after[2] == 0:
            fails.append(f"result file {result_path} missing or empty: the script did not finish (print() does not reach a redirected commandlet log)")
        elif after[3] < started - 1_000_000_000:
            fails.append(f"result file {result_path} is older than this run: a stale result is not a read")
        elif result_before is not None and after == result_before:
            fails.append(f"result file {result_path} was not written by this run: a previous result is not a read")
        else:
            result = after[2]
    performed = [int(m.group(1)) for m in TESTS_DONE.finditer(out)]
    found = [int(m.group(1)) for m in TESTS_FOUND.finditer(out)]
    test_complete = [int(m.group(1)) for m in TESTS_COMPLETE.finditer(out)]
    completed_paths = {m.group(1) for ln in lines for m in [TEST_COMPLETED_PATH.search(ln)] if m}
    if performed:
        ran = performed[-1]
    elif test_complete:
        ran = len(completed_paths)
    else:
        ran = None
    bad_complete = sorted({v for v in test_complete if v != 0})
    if bad_complete:
        fails.append("the automation run logged TEST COMPLETE. EXIT CODE: " + ", ".join(str(v) for v in bad_complete))
    failed_tests = len({LINE_PREFIX.sub("", ln).strip() for ln in lines if TEST_FAILED.search(ln)})
    if a.min_tests is not None:
        if ran is None:
            fails.append(f"no completion evidence in the log (no 'tests performed' count and no TEST COMPLETE line): "
                         f"{a.min_tests} test(s) asked for checks nothing")
        elif ran < a.min_tests:
            fails.append(f"{ran} automation test(s) ran, expected at least {a.min_tests}: a filter that matches nothing passes empty")
    if failed_tests:
        fails.append(f"{failed_tests} automation test(s) failed")
    return {"mode": "run", "ok": not fails, "fails": fails, "exit": code, "uat_exit": uat[-1] if uat else None,
            "uat_nonzero": uat_nonzero, "output_complete": complete,
            "errors": errors[:20], "material_failures": materials[:20], "allowed": allowed[:20], "markers_missing": missing,
            "tests_performed": ran, "tests_discovered": found[-1] if found else None, "tests_failed": failed_tests,
            "result_file_bytes": result}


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
