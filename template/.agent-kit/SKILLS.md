# Approved skill and tool inventory

This template approves no third-party skills or graph tools. Skills that `install.py` copies are listed in `.agent-kit/INSTALLED.md`; the user approved them by running the installer with `--apply`, and recording them in the table below pins their revision for the team. The core workflow remains usable without them. Skills the host already provides (built in, or from the user's global setup) need no entry here either. Use either kind only when it fits the task; no skill authorizes an install, commit, push, deploy or destructive action.

Before adding a skill/tool, obtain approval, inspect its instructions/scripts, verify provenance and license, and record its exact version/revision. A directory called `trail-code` or `.trail` does not prove the `trail` command is installed or the index is current.

| Name | Source URL or local provenance | Exact revision/version | Enabled agents | Discovery path | Approval / validation |
|---|---|---|---|---|---|
| None added | N/A | N/A | N/A | N/A | Pending adoption |

Recommended selection after approval:

- Superpowers: systematic-debugging, verification-before-completion; brainstorming/writing-plans/executing-plans for full tasks; meaningful TDD and review as appropriate.
- Trail-Code: focused code retrieval and learnings when the project benefits from an index.
- Graphify: optional cross-document/architecture retrieval with a bounded corpus.
- Context7: optional external library documentation retrieval; see CONTEXT7.md. Official registries/releases establish latest stable versions for new projects.
- surgical-patch, lean-build, safe-refactor, verify-and-stop: optional scope-control recipes. Core policy already covers the essential behavior; do not add all four merely for completeness.
- Domain skills: only for actual project needs, such as React performance, UI accessibility, database migrations, or security review.

Use one canonical copy of each skill. If the host requires another discovery path, use a version-matched copy of the entire skill directory, including scripts and references; document it as a mirror. Do not maintain divergent copies with the same name.

This inventory documents approval; it is not a technical allowlist. Configure host permissions and plugin/skill settings separately if enforcement is needed.
