# Agent setup and compatibility

Documentation checked 2026-10-01. Recheck installed versions during adoption; these paths do not guarantee identical behavior across versions. [Official sources](SOURCES.md).

## Shared setup

Use the project root `AGENTS.md` as the canonical policy. Keep only brief personal preferences in global instructions. Check for existing global rules, project overrides, plugin hooks, and duplicate skills before adoption. Project instructions cannot override a host administrator or system policy.

Merge `template/.agent-kit/` into the target project and fill the profile. Existing project rules, required checks, and accepted-risk decisions must survive adoption. Use relative paths in project files. Keep secrets and machine-specific credentials outside the template.

## Codex

- Reads root `AGENTS.md`; inspect `AGENTS.override.md` and applicable nested files for overrides.
- Put approved project skills under `.agents/skills/<name>/SKILL.md` with all supporting files.
- Start at the repository root for validation. For nested areas, explicitly have the agent inspect applicable instructions; do not assume every descendant instruction was in the initial context.
- Restart after changing startup instructions. Ask the agent to identify the policy version, project profile, applicable rules, and verification commands.
- Configure sandbox and approval behavior using the installed host's supported controls. Markdown cannot enable an approval prompt if the host forbids one.

## Claude Code

- Keep `CLAUDE.md` containing `@AGENTS.md`. This compatibility import also supports versions/sessions without direct AGENTS discovery.
- Claude Code 2.1.277+ reads AGENTS.md natively only when no CLAUDE.md exists; with both present it reads only CLAUDE.md by default, so the import is required. The installer appends `@AGENTS.md` to an existing CLAUDE.md. Inspect `/context` or the available memory/instruction view to verify your version.
- Use `.claude/skills/<name>/SKILL.md` for approved skills. Copy the entire directory from the canonical `.agents/skills` source when needed. Record the mirror and compare it during updates.
- Avoid symlink-only distribution: Windows and Git symlink handling vary.

## Gemini CLI

- Merge `context.fileName: ["AGENTS.md"]` from the supplied `.gemini/settings.json` into existing project settings. Do not replace unrelated settings.
- This changes context discovery. First migrate relevant existing `GEMINI.md` rules, or intentionally preserve their discovery until merged. Check that useful global Gemini instructions have not disappeared.
- Use `.agents/skills/<name>/SKILL.md`, a documented workspace skill location.
- Restart or use `/memory reload`, then `/memory show` to inspect loaded context.
- Alternative when settings cannot be changed: use a `GEMINI.md` importing `@./AGENTS.md`. Avoid also configuring AGENTS discovery unless you verify duplication behavior. This is a Gemini CLI fallback, not a universal Antigravity import recipe.

## Antigravity

- Current documentation supports root `AGENTS.md` and `.agents/skills/<name>/SKILL.md`.
- Use native AGENTS discovery. No extra always-on copy of the entire policy is needed.
- Verify active rules/skills in the product's customization UI. CLI, 2.0, and standalone IDE global paths differ; repository-local files avoid that dependency.
- On an older version without this behavior, use its supported workspace rule UI to point to/load the shared policy and test it explicitly. Do not assume Gemini CLI settings apply to Antigravity.
- Antigravity documents `@[label](path)` as an inline include; plain `@filename` is a reference. Do not copy Claude/Gemini import assumptions across agents.
- Prefer skills for reusable procedures over legacy workflow files.

## OpenCode

- OpenCode 2.x reads `AGENTS.md` from the project up to the root, plus a global `~/.config/opencode/AGENTS.md`. In a folder without `AGENTS.md` it falls back to `CLAUDE.md`, so no extra adapter file is needed.
- Skills: `.agents/skills/<name>/SKILL.md` is a documented project location. OpenCode also searches `.opencode/skills` and `.claude/skills`, and a later source with the same skill ID overrides an earlier one; check for duplicates when Claude is also selected.
- Project config is `opencode.json` or `opencode.jsonc` at the root. The installer merges into whichever exists; a `.jsonc` with comments must be merged by hand.
- OpenCode 2 uses `mcp.servers.<name>` and a `permissions` array. The 1.x keys (`mcp.<name>`, `permission`) do not apply.
- Run `opencode debug config` to see which config files loaded. Global config, global `AGENTS.md` and global plugins still apply on top of the project; review them.

## Grok Build

- Grok Build (`grok`) reads `AGENTS.md` and `CLAUDE.md` in every folder from the git root down to the working folder, plus `.grok/rules/`. It also reads `.claude/rules/` and `.cursor/rules/` for compatibility, so no adapter file is needed.
- Skills: `.agents/skills/<name>/SKILL.md` is scanned, as are `.grok/skills`, `.claude/skills` and `.cursor/skills`. A higher-priority skill with the same name wins.
- Project config is `.grok/config.toml`; only `[mcp_servers]`, `[plugins]`, `[permission]` and `[mcp]` apply from a project file. Grok also reads `.mcp.json` and `.cursor/mcp.json`; `config.toml` wins on a name clash.
- Project config, rules and hooks load only after you trust the folder (`grok --trust` or the prompt). Run `grok inspect` to see what loaded; global `~/.grok` settings still apply on top.
- Grok reads Cursor's project files for compatibility; it is not a Cursor replacement for this kit. Cursor itself is not a target.

## Kiro

- Kiro reads `AGENTS.md` at the workspace root (always active), so no extra adapter file is needed.
- Skills: `.agents/skills/<name>/SKILL.md` is supported alongside `.kiro/skills/`. Check for duplicates if you also keep skills under `.kiro/skills/`.
- Project MCP config is `.kiro/settings/mcp.json` under `mcpServers.<name>.url` (Streamable HTTP).
- Project hooks live in `.kiro/hooks/*.json` (`version: "v1"`). The `hooks` component writes `.kiro/hooks/agent-kit.json` with a `PreToolUse` command hook running `guard.py kiro` (no versioned live-check artifact recorded yet).

## Optional global bootstrap

If you want a reminder in repositories without this kit, add a short instruction through each agent's supported global configuration:

> Prefer the repository's agent policy. If none exists, use the portable kit's core principles: inspect patterns, preserve user work, scale process to risk, verify outcomes, and ask before dependencies, commits, pushes, or deployment. Suggest adopting the kit; do not install it or alter global settings without authorization.

Keep the full policy in the project so clones and collaborators receive the same version. A global setup on your machine does not travel with the repository.

## Compatibility acceptance

The agent should find the same policy and project commands, choose the same risk category, preserve approval boundaries, and report actual evidence. Exact wording, tool names, and internal planning behavior can differ. Use the behavioral scenarios rather than judging a startup acknowledgement alone.
