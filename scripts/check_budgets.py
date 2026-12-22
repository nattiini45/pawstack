#!/usr/bin/env python3
"""Enforce pawstack byte, token, and frontmatter ceilings across every configured harness."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build as paw_build  # noqa: E402

ALWAYS_ON_TARGET_B = 7_500
ALWAYS_ON_HARD_B = 10_240
RAW_CORE_TARGET_B = 7_000
QUIRKS_HARD_B = 500
CORE_FM_TARGET_B = 2_500
CORE_FM_HARD_B = 4_096
DESC_MAX_CHARS = 160
HERMES_LEAD_MAX_CHARS = 57
SKILL_BODY_TARGET_B = 3_072
SKILL_BODY_HARD_B = 8_192
CODEX_LISTING_BUDGET_DEFAULT = 5_000
CODEX_LISTING_HARD_MAX = 10_000
CODEX_LISTING_HEADROOM = 1_000
CODEX_LISTING_WARN_MARGIN = 500


def approx_tokens(num_bytes: int) -> int:
    return max(1, round(num_bytes / 4.0)) if num_bytes > 0 else 0


def extract_frontmatter_and_body(raw_bytes: bytes) -> tuple[bytes, bytes, dict]:
    text = raw_bytes.decode("utf-8")
    end_idx = text.find("\n---", 4)
    if not text.startswith("---\n") or end_idx == -1:
        raise ValueError("Missing YAML frontmatter")
    fm_block = text[: end_idx + 4].encode("utf-8")
    body = text[end_idx + 4 :].lstrip("\n")
    if body.startswith("<!-- AUTO-GENERATED"):
        body = body.split("\n", 1)[1] if "\n" in body else ""
    fields, _, _ = paw_build.parse_frontmatter(text, "compiled-skill")
    return fm_block, body.encode("utf-8"), fields


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def _run(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description="Check pawstack compiled bundle budgets across every configured harness.")
    parser.add_argument("--root", default=None, help="Repository root (default: parent of scripts/)")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON report instead of Markdown")
    parser.add_argument("--sources", default=None, help="Also check skills from a private external pack sources file")
    parser.add_argument("--sources-cache", default=None, help="Cache dir for fetched git sources")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve() if args.root else Path(__file__).resolve().parent.parent
    harness_ids = paw_build.discover_harness_ids(root)
    toolkits = None
    if args.sources:
        import sources as paw_sources

        toolkits = paw_sources.resolve_all(Path(args.sources), Path(args.sources_cache) if args.sources_cache else None)
    packs_data, skill_dirs = paw_build.merge_toolkits(root, paw_build.load_packs(root), toolkits or [])
    core_skills = set(packs_data["packs"]["core"]["skills"])
    all_skills = paw_build.resolve_pack_skills(packs_data, "all")

    errors: list[str] = []
    warnings: list[str] = []

    # Check raw core always-on & adapter quirks.md
    contracts_b = sum(
        len(paw_build.read_utf8(p).encode("utf-8"))
        for p in sorted((root / "core" / "contracts").glob("*.md"))
    )
    worker_b = len(paw_build.read_utf8(root / "core" / "worker.md").encode("utf-8"))
    raw_core_b = contracts_b + worker_b
    if raw_core_b > 9_000:
        errors.append(f"raw core (contracts + worker.md) = {raw_core_b} B exceeds 9,000 B hard cap")
    elif raw_core_b > RAW_CORE_TARGET_B:
        warnings.append(f"raw core (contracts + worker.md) = {raw_core_b} B exceeds {RAW_CORE_TARGET_B} B target")

    for host in harness_ids:
        q_bytes = len(paw_build.read_utf8(root / "adapters" / host / "quirks.md").encode("utf-8"))
        if q_bytes > QUIRKS_HARD_B:
            errors.append(f"adapters/{host}/quirks.md = {q_bytes} B exceeds {QUIRKS_HARD_B} B hard cap")

    # Check raw skill descriptions & leads directly from canonical source
    for skill in all_skills:
        src = skill_dirs.get(skill, root / "skills" / skill) / "SKILL.md"
        fields, _, _ = paw_build.parse_frontmatter(paw_build.read_utf8(src), f"skills/{skill}/SKILL.md")
        desc = str(fields.get("description", "")).strip()
        lead = paw_build.description_lead(desc)
        if "\n" in desc:
            errors.append(f"skills/{skill}/SKILL.md: description must be single-line")
        if len(desc) > DESC_MAX_CHARS:
            errors.append(f"skills/{skill}/SKILL.md: description is {len(desc)} chars > {DESC_MAX_CHARS}")
        if len(lead) > HERMES_LEAD_MAX_CHARS:
            errors.append(
                f"skills/{skill}/SKILL.md: description lead {lead!r} is {len(lead)} chars > {HERMES_LEAD_MAX_CHARS} (Hermes cap)"
            )

    codex_listing_budget = CODEX_LISTING_BUDGET_DEFAULT
    readme_path = root / "README.md"
    if readme_path.is_file():
        m = re.search(r"^max_context_tokens = (\d+)$", paw_build.read_utf8(readme_path), re.M)
        if m:
            codex_listing_budget = int(m.group(1))
    codex_listing_cap = min(codex_listing_budget - CODEX_LISTING_HEADROOM, CODEX_LISTING_HARD_MAX)
    codex_listing_tokens: int | None = None

    host_rows: list[dict] = []
    for host in harness_ids:
        manifest, _ = paw_build.load_adapter(root, host)
        lead_limit = manifest["frontmatter"].get("description_lead_limit")
        host_skills = paw_build.resolve_pack_skills(packs_data, "all", host=host)
        bundle = paw_build.build_host_bundle(root, host, "all", toolkits=toolkits)
        rules_rel = manifest["paths"]["rules_file"]
        always_on_b = len(bundle[rules_rel])
        if always_on_b > ALWAYS_ON_HARD_B:
            errors.append(f"[{host}] compiled always-on ({rules_rel}) = {always_on_b} B > {ALWAYS_ON_HARD_B} B hard cap")
        elif always_on_b > ALWAYS_ON_TARGET_B:
            warnings.append(f"[{host}] compiled always-on ({rules_rel}) = {always_on_b} B > {ALWAYS_ON_TARGET_B} B target")

        skills_subdir = manifest["paths"]["skills_subdir"].strip("/")
        core_fm_b = 0
        all_fm_b = 0
        max_body_b = 0
        max_body_skill = ""
        for skill in host_skills:
            rel = f"{skills_subdir}/{skill}/SKILL.md"
            fm_bytes, body_bytes, fields = extract_frontmatter_and_body(bundle[rel])
            # Measure name + description passive cost (plus full FM block for Claude denylist)
            all_fm_b += len(fm_bytes)
            if skill in core_skills:
                core_fm_b += len(fm_bytes)
            b_len = len(body_bytes)
            if b_len > max_body_b:
                max_body_b = b_len
                max_body_skill = skill
            if b_len > SKILL_BODY_HARD_B:
                errors.append(f"[{host}] {rel} body = {b_len} B > {SKILL_BODY_HARD_B} B hard cap")
            elif b_len > SKILL_BODY_TARGET_B:
                warnings.append(f"[{host}] {rel} body = {b_len} B > {SKILL_BODY_TARGET_B} B target")

            desc = str(fields.get("description", ""))
            if len(desc) > DESC_MAX_CHARS:
                errors.append(f"[{host}] {rel} compiled description = {len(desc)} chars > {DESC_MAX_CHARS}")
            if lead_limit:
                lead = paw_build.description_lead(desc)
                if len(lead) > int(lead_limit):
                    errors.append(f"[{host}] {rel} lead = {len(lead)} chars > {int(lead_limit)}")

        if host == "codex":
            fake_root = "/" + "r" * 64
            toks = 0
            for skill in host_skills:
                if f"{skills_subdir}/{skill}/agents/openai.yaml" in bundle:
                    continue
                _, _, cfields = extract_frontmatter_and_body(bundle[f"{skills_subdir}/{skill}/SKILL.md"])
                line = f"- pawstack:{skill}: {cfields['description']} (file: {fake_root}/{skills_subdir}/{skill}/SKILL.md)\n"
                toks += math.ceil(len(line.encode("utf-8")) / 4)
            codex_listing_tokens = toks
            if codex_listing_budget > CODEX_LISTING_HARD_MAX:
                errors.append(f"[codex] documented max_context_tokens = {codex_listing_budget} > {CODEX_LISTING_HARD_MAX} hard cap")
            if toks > codex_listing_cap:
                errors.append(
                    f"[codex] all-pack skill listing = {toks:,} tok > {codex_listing_cap:,} tok cap "
                    f"(max_context_tokens={codex_listing_budget:,} minus {CODEX_LISTING_HEADROOM:,} headroom)"
                )
            elif toks > codex_listing_cap - CODEX_LISTING_WARN_MARGIN:
                warnings.append(
                    f"[codex] all-pack skill listing = {toks:,} tok is within {codex_listing_cap - toks} tok of "
                    f"{codex_listing_cap:,} tok cap (prefer modular packs/profiles over growing --pack all)"
                )

        if core_fm_b > CORE_FM_HARD_B:
            errors.append(f"[{host}] Core Pack passive frontmatter = {core_fm_b} B > {CORE_FM_HARD_B} B hard cap")
        elif core_fm_b > CORE_FM_TARGET_B:
            warnings.append(f"[{host}] Core Pack passive frontmatter = {core_fm_b} B > {CORE_FM_TARGET_B} B target")

        host_rows.append({
            "host": host,
            "always_on_bytes": always_on_b,
            "always_on_tokens": approx_tokens(always_on_b),
            "core_fm_bytes": core_fm_b,
            "core_fm_tokens": approx_tokens(core_fm_b),
            "all_fm_bytes": all_fm_b,
            "max_skill_body_bytes": max_body_b,
            "max_skill_name": max_body_skill,
            "skill_count": len(host_skills),
        })

    if args.as_json:
        print(json.dumps({
            "raw_core_bytes": raw_core_b,
            "total_canonical_skills": len(all_skills),
            "codex_listing_tokens": codex_listing_tokens,
            "codex_listing_budget": codex_listing_budget,
            "codex_listing_cap": codex_listing_cap,
            "hosts": host_rows,
            "warnings": warnings,
            "errors": errors,
            "ok": not errors,
        }, indent=2))
    else:
        print("# pawstack Context Bill\n")
        print(f"- **Raw canonical core (`core/contracts/*` + `core/worker.md`):** {raw_core_b:,} B (~{approx_tokens(raw_core_b):,} tok) — target <= {RAW_CORE_TARGET_B:,} B")
        print(f"- **Skills checked:** {len(all_skills)} total ({len(core_skills)} Core Pack, {len(packs_data['packs'])} packs)")
        if codex_listing_tokens is not None:
            print(f"- **Codex all-pack visible skill listing:** {codex_listing_tokens:,} / {codex_listing_cap:,} tok cap (documented `max_context_tokens = {codex_listing_budget:,}`)\n")
        else:
            print()
        print(f"| Harness | Always-On (cap 10 KB) | Core ({len(core_skills)}) Passive FM (cap 4 KB) | Host-All Passive FM | Heaviest Skill Body (cap 8 KB) | Status |")
        print("|---|---:|---:|---:|---:|---|")
        for r in host_rows:
            ok_row = (
                r["always_on_bytes"] <= ALWAYS_ON_HARD_B
                and r["core_fm_bytes"] <= CORE_FM_HARD_B
                and r["max_skill_body_bytes"] <= SKILL_BODY_HARD_B
            )
            print(
                f"| `{r['host']}` | {r['always_on_bytes']:,} B (~{r['always_on_tokens']:,} tok) "
                f"| {r['core_fm_bytes']:,} B (~{r['core_fm_tokens']:,} tok) "
                f"| {r['all_fm_bytes']:,} B ({r['skill_count']} skills) "
                f"| {r['max_skill_body_bytes']:,} B (`{r['max_skill_name']}`) "
                f"| {'PASS' if ok_row else 'FAIL'} |"
            )
        if warnings:
            print("\n## Target Warnings (non-blocking)\n")
            for w in warnings:
                print(f"- WARN: {w}")
        if errors:
            print("\n## Hard Budget Failures\n")
            for e in errors:
                print(f"- FAIL: {e}")

    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
