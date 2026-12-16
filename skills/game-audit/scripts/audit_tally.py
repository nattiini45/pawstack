#!/usr/bin/env python3
# Adapted from z-stack (MIT), github.com/duolahypercho/z-stack at 61d2853,
# plugins/z-stack/skills/game-audit/scripts/tally.py. Licence notice: THIRD_PARTY.md at the repo root.
"""Count and validate the status column of a GAME-AUDIT.md.

Reads every table row shaped `| term | status | evidence | opportunity |` under `## <section>`
headings, counts HAVE / HAVE (off) / PARTIAL / MISSING / N/A (and "+ bug"), and fails loudly
instead of guessing:

  exit 1  a row whose status is not one of the allowed values
  exit 1  a graded row (not N/A) with an empty evidence cell
  exit 1  no graded rows at all (an audit that checked nothing)
  exit 1  with --require-all: a vocabulary term missing from an audited section

The vocabulary defaults to the sibling game-terms glossary (../../game-terms/references/glossary.md from this
script); --vocab PATH overrides, --no-vocab skips. Skipped terms are a warning unless --require-all.
--write replaces or appends the `## Totals` section at the end of the audit file.

Usage: python3 audit_tally.py GAME-AUDIT.md [--vocab glossary.md | --no-vocab] [--require-all] [--write] [--json]
Python 3.8+ standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BUCKETS = ("HAVE", "PARTIAL", "MISSING", "N/A")
STATUS_RE = re.compile(r"^(HAVE \(OFF\)|HAVE|PARTIAL|MISSING|N/A)(\s*\+\s*BUG)?$")
TERM_LINE_RE = re.compile(r"^- \*\*(.+?)\*\*:")
DEFAULT_VOCAB = Path(__file__).resolve().parent.parent.parent / "game-terms" / "references" / "glossary.md"


def norm(text: str) -> str:
    text = re.sub(r"[*_`]", "", text).strip().lower()
    return re.sub(r"\s+", " ", text)


def term_keys(term: str) -> set:
    """A term matches its full name or any ' / ' alternative, with or without a bracketed part."""
    full = norm(term)
    keys = {full, re.sub(r"\s*\(.*?\)", "", full).strip()}
    for part in full.split(" / "):
        keys.add(part.strip())
        keys.add(re.sub(r"\s*\(.*?\)", "", part).strip())
    return {k for k in keys if k}


def split_row(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_audit(text: str) -> dict:
    counts = {b: 0 for b in BUCKETS}
    bugs = off = 0
    sections: dict = {}
    terms: dict = {}
    errors: list = []
    section = None
    in_status_table = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.startswith("## "):
            section = line[3:].strip()
            in_status_table = False
            if section.lower() == "totals":
                break
            continue
        if not line.lstrip().startswith("|"):
            in_status_table = False
            continue
        cells = split_row(line)
        if len(cells) >= 2 and norm(cells[0]) == "term" and norm(cells[1]) == "status":
            in_status_table = True
            continue
        if not in_status_table or all(set(c) <= set("-: ") for c in cells):
            continue
        raw_status = cells[1] if len(cells) > 1 else ""
        status = re.sub(r"\s+", " ", raw_status.strip().strip("*").upper())
        m = STATUS_RE.match(status)
        if not m:
            errors.append(f"line {lineno}: unknown status {raw_status!r} for {cells[0]!r}")
            continue
        bucket = "HAVE" if m.group(1).startswith("HAVE") else m.group(1)
        counts[bucket] += 1
        sec = section or "(no section)"
        sections.setdefault(sec, {b: 0 for b in BUCKETS})[bucket] += 1
        terms.setdefault(sec, []).append(cells[0])
        if m.group(1) == "HAVE (OFF)":
            off += 1
        if m.group(2):
            bugs += 1
        evidence = cells[2] if len(cells) > 2 else ""
        if bucket != "N/A" and not evidence.strip(" -"):
            errors.append(f"line {lineno}: {cells[0]!r} is {bucket} with no evidence (cite file:line, a flag, or 'none found')")
    if sum(counts.values()) == 0:
        errors.append("no graded rows found: expected tables with a '| term | status | ...' header under '## <section>' headings")
    return {"counts": counts, "bugs": bugs, "have_off": off, "sections": sections, "terms": terms, "errors": errors}


def parse_vocab(text: str) -> dict:
    vocab: dict = {}
    section = None
    for line in text.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
            continue
        m = TERM_LINE_RE.match(line)
        if m and section:
            vocab.setdefault(section, []).append(m.group(1))
    return vocab


def missing_terms(audit: dict, vocab: dict) -> dict:
    out: dict = {}
    vocab_by_norm = {norm(s): s for s in vocab}
    for sec, rows in audit["terms"].items():
        vsec = vocab_by_norm.get(norm(sec))
        if vsec is None:
            continue
        have: set = set()
        for row in rows:
            have |= term_keys(row)
        gaps = [t for t in vocab[vsec] if not (term_keys(t) & have)]
        if gaps:
            out[vsec] = gaps
    return out


def totals_md(audit: dict) -> str:
    c = audit["counts"]
    lines = [
        "## Totals",
        "",
        "| status | terms |",
        "|---|---|",
        f"| HAVE (of which {audit['have_off']} behind a switch that is off) | {c['HAVE']} |",
        f"| PARTIAL | {c['PARTIAL']} |",
        f"| MISSING | {c['MISSING']} |",
        f"| N/A for this game | {c['N/A']} |",
        f"| **total** | **{sum(c.values())}** |",
        "",
        f"Bugs found while auditing: {audit['bugs']}.",
        "",
        "| section | HAVE | PARTIAL | MISSING | N/A |",
        "|---|---|---|---|---|",
    ]
    for name, s in audit["sections"].items():
        lines.append(f"| {name} | {s['HAVE']} | {s['PARTIAL']} | {s['MISSING']} | {s['N/A']} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Count and validate a GAME-AUDIT.md status column.")
    ap.add_argument("audit", help="Path to GAME-AUDIT.md")
    ap.add_argument("--vocab", default=str(DEFAULT_VOCAB), help="Glossary listing the terms per section (default: the sibling game-terms glossary)")
    ap.add_argument("--no-vocab", action="store_true", help="Skip the skipped-term check")
    ap.add_argument("--require-all", action="store_true", help="Exit 1 when an audited section skips a vocabulary term")
    ap.add_argument("--write", action="store_true", help="Replace or append the ## Totals section in the audit file")
    ap.add_argument("--json", action="store_true", help="Print JSON instead of the Markdown totals")
    args = ap.parse_args(argv)

    path = Path(args.audit)
    if not path.is_file():
        print(f"ERROR: audit file not found: {path}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    audit = parse_audit(text)
    gaps: dict = {}
    if not args.no_vocab:
        vpath = Path(args.vocab)
        if not vpath.is_file():
            print(f"ERROR: vocabulary file not found: {vpath} (install the game-terms skill, pass --vocab, or --no-vocab)", file=sys.stderr)
            return 2
        gaps = missing_terms(audit, parse_vocab(vpath.read_text(encoding="utf-8")))

    if args.json:
        payload = {k: audit[k] for k in ("counts", "bugs", "have_off", "sections", "errors")}
        payload["skipped_vocabulary_terms"] = gaps
        print(json.dumps(payload, indent=2))
    else:
        print(totals_md(audit))
    for sec, missing in gaps.items():
        level = "ERROR" if args.require_all else "WARN"
        print(f"{level}: {sec}: {len(missing)} vocabulary term(s) not graded: {', '.join(missing)}", file=sys.stderr)
    for err in audit["errors"]:
        print(f"ERROR: {err}", file=sys.stderr)

    failed = bool(audit["errors"]) or (args.require_all and bool(gaps))
    if args.write and not failed:
        cut = text.find("\n## Totals")
        body = text if cut < 0 else text[: cut + 1]
        path.write_text(body.rstrip("\n") + "\n\n" + totals_md(audit), encoding="utf-8")
    elif args.write:
        print("ERROR: totals not written; fix the errors above first", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
