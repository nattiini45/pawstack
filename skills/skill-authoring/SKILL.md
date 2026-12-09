---
name: skill-authoring
description: "Load when creating, splitting or reviewing a skill, especially after repeated failures or a skill-size/tool-loop problem."
---

# Skill authoring

1. Write one repeatable workflow per skill. A skill is not a session log, project status file or place to relax an owner rule.
2. Lead with the trigger, then ordered steps and a fixed reply shape. Name the failure each rule prevents and the check/enforcer that makes it stick.
3. Keep `SKILL.md` small; put depth in `references/`, templates in `templates/` and executable checks in `scripts/`. If the file hits the loader limit, split it instead of shrinking the font or dropping safeguards.
4. Prefer adjusting an existing rule or upgrading enforcement over adding prose. A rule broken twice moves from prose to a check/test/automation. Never encode an exception to an owner rule; link to the rule-integrity contract.
5. Test the workflow on the real tool and platform, including unattended mode where relevant. A skill that only works in a chat probe is not finished. Count structured outcomes; lexical hits and expected red tests are not incident counts.
6. Scrub personal names, local paths, device names, internal IPs and thread/ticket codes from shared copies. Keep evidence in the audit, not in the installed skill.

**Prevents:** oversized skills, duplicate playbooks, rules without enforcers, and "skills" that are really logs or owner-rule exceptions.

**Reply:** trigger, workflow, failure prevented, enforcer, files added/adjusted, real-mode test result.
