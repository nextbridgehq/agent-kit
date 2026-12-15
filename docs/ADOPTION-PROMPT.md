# Adoption prompt

Paste this into a coding agent opened in the target project. Replace the kit path with its actual local path. This authorizes file adoption, not dependency installation or publication.

```text
Adopt the Portable Agent Kit from <absolute path to portable-agent-kit> into this repository.

Use adaptive workflow: lean for clear small work, diagnosis for unknown bugs, and full planning/review for ambiguous or sensitive changes. You may inspect, edit project configuration/docs, and run safe local checks. Ask before dependency/tool/skill installation or changes, commits, pushes, deployment, destructive/shared-data operations, or changing global settings.

Read the kit README and adoption/agent setup guides first. Inspect existing repository instructions, agent settings, skills, manifests, scripts, CI, and uncommitted changes. Preserve project-specific invariants, required checks, and user work.

Merge the template into the repository without blindly overwriting files. Keep AGENTS.md canonical. Merge Claude's import and Gemini CLI's context configuration as appropriate, preserving existing useful instructions. Verify Antigravity support for the installed version rather than assuming Gemini settings apply to it.

Complete PROJECT.md with commands and evidence from this repository. Mark unavailable/inapplicable entries honestly. Keep large architecture inventories in existing docs and link to them. Inspect scripts for external effects before execution.

Inventory already installed skills and tools. Identify conflicts, duplicates, and missing capabilities. Do not add or upgrade anything without approval. Record the sources/revisions of the approved set. Propose permission/CI changes that require additional authorization; do not apply external account changes silently.

Validate local links, configuration syntax, and instruction discovery in the current agent. Run safe relevant checks. Provide the acceptance scenarios for other agents you cannot execute here, explicitly marking them untested. Do not claim cross-agent certification from a file check.

Finish with changed files, verification results, remaining setup/approval decisions, and the next startup check for each agent. Stop once adoption is complete within these boundaries.
```
