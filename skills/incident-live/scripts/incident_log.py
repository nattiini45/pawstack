#!/usr/bin/env python3
"""incident_log.py - append-only timeline for one open incident (Python 3.10+, standard library only).

  open      --title T --severity SEV1|SEV2|SEV3 --evidence E --commander NAME --by NAME
  add       observation|action|decision --text T [--corrects SEQ] --by NAME
  severity  --level SEV1|SEV2|SEV3 --evidence E --by NAME
  mitigate  --what W --where P --kind temporary|permanent [--removal R] --by NAME
  recover   --signal S --healthy H --observed O --verdict met|not-met --by NAME
  comms     --channel C --state prepared|observed --text T [--result R] --by NAME
  close     --by NAME
  verify
  show
Every command takes --log FILE (one JSON object per line). Each entry carries a UTC time, its author,
its own sha256 and the previous entry's, so an edited, inserted or reordered entry fails `verify`, and
every write verifies first. The chain catches mistakes and casual edits, not someone who rewrites every
hash; a cut tail still reads as a valid prefix. Quote the head hash that `show` prints in the ops log or
the owner thread at each severity change and at close.

Rules it enforces: one `open` per file; severity changes append; a temporary mitigation names what
removes it; an `observed` send carries the connector's result; `close` needs a `met` recovery read
after the last action or mitigation, and lists temporary mitigations as follow-ups; nothing is
written after close; text that looks like a secret is refused and not echoed.
Exit status: 0 ok, 1 the chain is broken, 2 usage error or a rule refused the entry.
"""
# pawstack's own code. Timeline, mitigation and recovery rules adapted from oh-my-hermes (MIT); licence notice: NOTICE.md in this skill's folder.
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

LEVELS = ("SEV1", "SEV2", "SEV3")
GENESIS = "0" * 64
CHANGES = ("action", "mitigation")
SECRET = re.compile(
    r"(gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|xox[abpr]-[A-Za-z0-9-]{10,}"
    r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"
    r"|(?i:(?:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S{6,}))")


class Refused(Exception):
    pass


class Broken(Exception):
    pass


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "sha"}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def read_chain(log: Path) -> tuple[list[dict], str]:
    if not log.exists():
        return [], GENESIS
    prev, entries = GENESIS, []
    for n, line in enumerate(log.read_text(encoding="utf-8").splitlines(), 1):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise Broken(f"line {n} is not JSON") from exc
        if not isinstance(entry, dict) or entry.get("sha") != digest(entry):
            raise Broken(f"line {n} was edited after it was written")
        if entry.get("prev") != prev or entry.get("seq") != n:
            raise Broken(f"line {n} does not follow line {n - 1}: an entry was inserted, removed or reordered")
        if entries and entry.get("ts", "") < entries[-1].get("ts", ""):
            raise Broken(f"line {n} is older than the entry before it")
        prev = entry["sha"]
        entries.append(entry)
    return entries, prev


def append(log: Path, entries: list[dict], prev: str, by: str, kind: str, **fields) -> dict:
    for value in [by, *(v for v in fields.values() if isinstance(v, str))]:
        if SECRET.search(value):
            raise Refused("text looks like a secret; name it without its value (see secret-handling)")
    if not by.strip():
        raise Refused("--by names who acted")
    entry = {"seq": len(entries) + 1, "ts": now(), "by": by, "kind": kind, **fields, "prev": prev}
    entry["sha"] = digest(entry)
    with log.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, sort_keys=False) + "\n")
    return entry


def last_index(entries: list[dict], kinds: tuple[str, ...]) -> int:
    return max((i for i, e in enumerate(entries) if e["kind"] in kinds), default=-1)


def cmd_close(log: Path, entries: list[dict], prev: str, by: str) -> int:
    rec = last_index(entries, ("recovery",))
    if rec < 0:
        raise Refused("no recovery read on record: run `recover` against the named signal first")
    if entries[rec]["verdict"] != "met":
        raise Refused("the last recovery read is not-met; the incident stays open")
    if last_index(entries, CHANGES) > rec:
        raise Refused("a change came after the last recovery read; read the signal again")
    temporary = [e for e in entries if e["kind"] == "mitigation" and e["mitigation"] == "temporary"]
    follow_ups = [f"#{e['seq']} {e['what']} -> {e['removal']}" for e in temporary]
    append(log, entries, prev, by, "close", recovery_seq=entries[rec]["seq"], follow_ups=follow_ups)
    print(f"closed after recovery #{entries[rec]['seq']}")
    for f in follow_ups:
        print(f"follow-up (temporary mitigation): {f}")
    return 0


def cell(value) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def cmd_show(entries: list[dict], head: str) -> int:
    level = next((e["level"] for e in reversed(entries) if e["kind"] in ("open", "severity")), "?")
    state = "closed" if entries and entries[-1]["kind"] == "close" else "open"
    title = entries[0].get("title", "") if entries else ""
    print(f"# {cell(title)}\n\nState: {state}. Severity: {level}. Head: {head}\n")
    print("| # | Time (UTC) | By | Kind | Level | Entry |\n|---|---|---|---|---|---|")
    skip = {"seq", "ts", "by", "kind", "level", "prev", "sha", "title"}
    for e in entries:
        detail = "; ".join(f"{k}: {cell(v)}" for k, v in e.items() if k not in skip)
        print(f"| {e['seq']} | {e['ts']} | {cell(e['by'])} | {e['kind']} | {e.get('level', '')} | {detail} |")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Append-only timeline for one open incident.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def p(name: str, by: bool = True) -> argparse.ArgumentParser:
        sp = sub.add_parser(name)
        sp.add_argument("--log", required=True)
        if by:
            sp.add_argument("--by", required=True)
        return sp

    o = p("open")
    for flag in ("--title", "--evidence", "--commander"):
        o.add_argument(flag, required=True)
    o.add_argument("--severity", required=True)
    ad = p("add")
    ad.add_argument("type", choices=("observation", "action", "decision"))
    ad.add_argument("--text", required=True)
    ad.add_argument("--corrects", type=int)
    sv = p("severity")
    sv.add_argument("--level", required=True)
    sv.add_argument("--evidence", required=True)
    mi = p("mitigate")
    mi.add_argument("--what", required=True)
    mi.add_argument("--where", required=True)
    mi.add_argument("--kind", required=True, choices=("temporary", "permanent"))
    mi.add_argument("--removal")
    rc = p("recover")
    for flag in ("--signal", "--healthy", "--observed"):
        rc.add_argument(flag, required=True)
    rc.add_argument("--verdict", required=True, choices=("met", "not-met"))
    cm = p("comms")
    cm.add_argument("--channel", required=True)
    cm.add_argument("--state", required=True, choices=("prepared", "observed"))
    cm.add_argument("--text", required=True)
    cm.add_argument("--result")
    p("close")
    p("verify", by=False)
    p("show", by=False)
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    log = Path(a.log)
    try:
        entries, head = read_chain(log)
        if a.cmd == "verify":
            print(f"ok: {len(entries)} entries, head {head}")
            return 0
        if a.cmd == "show":
            return cmd_show(entries, head)
        if a.cmd == "open":
            if entries or log.exists():
                raise Refused(f"{log} already holds an incident; one incident per file")
        elif not entries:
            raise Refused(f"{log} holds no incident; run `open` first")
        elif entries[-1]["kind"] == "close":
            raise Refused("the incident is closed; follow-ups go through ops-change")
        level = getattr(a, "severity", None) or getattr(a, "level", None)
        if level is not None and level not in LEVELS:
            raise Refused(f"severity must be one of {', '.join(LEVELS)}")
        if a.cmd == "open":
            append(log, entries, head, a.by, "open", title=a.title, level=level, evidence=a.evidence, commander=a.commander)
        elif a.cmd == "add":
            if a.corrects is not None and not 1 <= a.corrects <= len(entries):
                raise Refused(f"--corrects {a.corrects} names no entry")
            extra = {"corrects": a.corrects} if a.corrects is not None else {}
            append(log, entries, head, a.by, a.type, text=a.text, **extra)
        elif a.cmd == "severity":
            append(log, entries, head, a.by, "severity", level=level, evidence=a.evidence)
        elif a.cmd == "mitigate":
            if a.kind == "temporary" and not (a.removal or "").strip():
                raise Refused("a temporary mitigation needs --removal: what takes it out again, and when")
            append(log, entries, head, a.by, "mitigation", what=a.what, where=a.where, mitigation=a.kind,
                   removal=a.removal or "")
        elif a.cmd == "recover":
            append(log, entries, head, a.by, "recovery", signal=a.signal, healthy=a.healthy, observed=a.observed,
                   verdict=a.verdict)
        elif a.cmd == "comms":
            if a.state == "observed" and not (a.result or "").strip():
                raise Refused("an observed send needs --result: what the connector returned")
            append(log, entries, head, a.by, "comms", channel=a.channel, state=a.state, text=a.text, result=a.result or "")
        elif a.cmd == "close":
            return cmd_close(log, entries, head, a.by)
        print(f"appended #{len(entries) + 1} to {log}")
        return 0
    except Broken as exc:
        print(f"incident_log: chain broken: {exc}", file=sys.stderr)
        return 1
    except Refused as exc:
        print(f"incident_log: refused: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"incident_log: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
