# Skill and graph setup

## Choose a minimal set

Use Superpowers for process, Trail-Code for focused code lookup and learnings, and Graphify for broader relationships. Keep the base policy independent of these tools so a fresh clone remains usable.

Start with debugging and verification. Add planning skills for substantial feature work, then one domain skill when a real task warrants it. Installing a large catalog increases overlap and maintenance; a skill listing alone does not establish that its supporting CLI or runtime is available.

Sources to evaluate:

- [Superpowers](https://github.com/obra/superpowers)
- [Trail-Code](https://github.com/trailhq/Trail-Code) (formerly Graft)
- [Graphify](https://github.com/Graphify-Labs/graphify) (official repository of the PyPI `graphifyy` package)
- [Impeccable](https://github.com/pbakaus/impeccable) (UI design and polish skills; pin to a verified release/commit before installing)
- [Agent Skills specification](https://agentskills.io/specification)

The short scope-control skills discussed in this chat came from the local installed collection. This kit does not redistribute them or claim an upstream source/license for them. Verify provenance before sharing their contents.

## Installation procedure

1. List existing skills and plugins in each agent's active scopes. Identify name collisions and different revisions.
2. Select one source/revision for each desired skill and inspect its instructions, scripts, permissions, external calls, and license.
3. Ask for approval with the exact proposed additions and effects. Do not run a remote installer automatically.
4. Follow that pinned release's installation instructions. Where supported, copy complete approved skill directories to `.agents/skills/`; mirror to `.claude/skills/` for Claude compatibility.
5. Include referenced supporting skills/resources needed by the selected workflow, or explicitly document the supported fallback. Do not install a broken subset.
6. Record provenance, revision, discovery paths, and approval in the project inventory. Preserve upstream license/notice files for redistributed material.
7. Restart each host, confirm discovery, and run acceptance scenarios. A listed skill is not proof its workflow works on that host.

Use copies for portable distribution, with one canonical source and checked mirrors. A global installation may be convenient but is not sufficient for a self-contained shared project; `install.py` reuses global installs by default, so pass `--project-copies` for a shared repository. Do not auto-install both a plugin and standalone copies of its same skills.

## Superpowers integration

The project policy explicitly chooses adaptive ceremony. It removes mandatory design documents and repeated approval gates for small, clear changes, while retaining diagnosis, meaningful verification, and risk-focused review. No skill may auto-commit or install dependencies under this policy.

Do not fork every upstream skill to repeat these rules. Put the adaptation in the project's trusted policy and test it. If a plugin hook enforces a conflicting workflow mechanically, review its supported configuration; prose may not override that hook. Ask before changing installations/settings.

Use one planning authority per task. Accepted Spec Kit artifacts remain authoritative task artifacts; avoid separate competing Superpowers plans. Documentation or stylistic edits need suitable checks, not automatic test scaffolding.

## Trail-Code

After approval, verify the installed CLI's help, version, supported language coverage, and indexing requirements (`trail init` builds the graft map and `.trail/` learnings). Build only the intended repository scope. Record indexing cost and model/provider use where relevant; local retrieval does not imply free initial indexing.

When supported by the installed version:

```text
trail grep "retry scheduling"
trail map
trail check
```

These names are illustrative, not commands to execute against every project. Query once, inspect the returned relevant source, and expand only for unresolved questions. Exact search remains useful for configs, new files, unsupported languages, and exhaustive checks. Check freshness after branch changes. Avoid assuming the call graph captures dynamic dispatch, queues, reflection, or framework wiring.

## Graphify

After approval, verify the package and CLI version. The referenced project's Python distribution is `graphifyy`, distinct from unrelated similarly named packages; follow its verified release instructions.

Choose a bounded corpus with a clear question. Exclude credentials, private data outside scope, dependencies, generated files, and logs. Semantic extraction may send content to the selected model provider and consume tokens. Approve that setup before building.

Build once when recurring questions justify it. Use incremental updates where supported; test deletion/rename handling before trusting freshness. Prefer `--no-viz` when only retrieval is required, and query small subgraphs. Reserve visualizations and deep extraction for work that needs them.

Treat EXTRACTED, INFERRED, and AMBIGUOUS edges differently. Verify implementation decisions against current source. Keep generated answers distinguishable from primary evidence so repeated summaries do not turn speculation into apparent fact.

## Impeccable (UI skills)

Impeccable is documented as an optional third-party reference only; `install.py` does not install it and no UI skills are approved by default.

- **Pin and inspect:** Select a specific release or commit, review its instructions, scripts, and license, and record the pinned revision in the project inventory before copying into `.agents/skills/` (and `.claude/skills/` where needed).
- **No eval coverage:** None of the kit's current evals test UI work. Verify rendered output, accessibility, and project design constraints directly rather than treating skill guidance as verified.

## Measure value

Compare similar completed tasks, not output length alone. Record elapsed time, actual input/output usage where exposed, indexing cost, retries, correctness, and human rework. Report unavailable metrics as unavailable. Graph retrieval savings estimates are not measured reductions in total session cost. Parallel agents often trade more tokens for less elapsed time.
