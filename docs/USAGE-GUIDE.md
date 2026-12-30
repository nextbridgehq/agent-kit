# Step-by-step usage guide

Practical walkthroughs for adopting and using Portable Agent Kit across common workflows. See [INSTALLER.md](INSTALLER.md) for full CLI options and prerequisites, and [AGENT-SETUP.md](AGENT-SETUP.md) for agent-specific details.

Commands below use `python` on Windows (`py` if using the Windows Python Launcher) and `python3` on macOS/Linux.

---

## 1. Setting up a new project from scratch

1. **Preview the installation** (creates no files or directories yet):

   ```powershell
   python /path/to/dev-kit/install.py `
     --project D:/Projects/my-new-app `
     --agents codex,claude `
     --components core,superpowers,trail-code,context7
   ```

   Adjust `--agents` to any subset of `codex,claude,gemini,antigravity,opencode,grok,kiro` or `all`.

2. **Apply the installation**:

   ```powershell
   python /path/to/dev-kit/install.py `
     --project D:/Projects/my-new-app `
     --agents codex,claude `
     --components core,superpowers,trail-code,context7 `
     --apply --check-context7
   ```

   This creates `AGENTS.md`, selected agent adapters (`CLAUDE.md`, `.gemini/settings.json`, etc.), `.agent-kit/`, skills, local tools under `.agent-kit/tools/`, and adds `/.agent-kit/tools/` to `.gitignore`. Skills and CLIs your agents already have globally are reused, not copied; see [global installs](INSTALLER.md#global-installs-are-reused).

3. **Open the project in your agent(s) and verify discovery**:
   - **Codex**: Start at the project root and ask for the policy version, profile, and available skills.
   - **Claude Code**: Restart and check `/context` and the skills menu.
   - **Gemini CLI**: Restart or run `/memory reload`, then `/memory show`.
   - **Antigravity**: Restart and inspect active rules and skills in the Customizations UI.
   - **OpenCode**: Restart at the project root, run `opencode debug config`, and ask for the policy version and available skills.
   - **Grok Build**: Trust the folder (`grok --trust` or the prompt), run `grok inspect`, and confirm it lists `AGENTS.md`, the `.agents/skills` skills and any Context7 server.
   - **Kiro**: Open or reload the project in Kiro, check Agent Steering, Skills and MCP servers, and ask for the policy version and available skills.

4. **Scaffold your stack with live version verification**:
   - Describe what you want to build. Under [AGENTS.md](../template/AGENTS.md) and [CONTEXT7.md](CONTEXT7.md), the agent must verify the latest stable framework/runtime releases against official registries or release pages (excluding beta/RC/canary unless requested) and ask for your approval before installing dependencies.
   - If Context7 is configured, the agent uses it for version-matched API documentation.

5. **Complete `.agent-kit/PROJECT.md` and `.agent-kit/SKILLS.md`**:
   - Set `Lifecycle: new project`.
   - Record exact selected versions, official evidence URLs, and checked date in the dependency baseline table.
   - Fill in real `install`, `test`, `lint`, `typecheck`, and `build` commands, then change `Setup status: UNSET` to `READY`.
   - Record approved skills and revisions in `.agent-kit/SKILLS.md`.

6. **Configure permissions and CI** following [ENFORCEMENT.md](ENFORCEMENT.md).

---

## 2. Adopting into an existing working codebase

1. **Detect existing agent markers (read-only)**:

   ```powershell
   python /path/to/dev-kit/install.py --project D:/Projects/existing-app --agents auto
   ```

   `auto` only reports evidence and suggests `--agents`; it never modifies files.

2. **Preview for conflicts**:

   ```powershell
   python /path/to/dev-kit/install.py `
     --project D:/Projects/existing-app `
     --agents claude,gemini `
     --components core,trail-code,context7
   ```

   - The installer stops before writing if an existing `AGENTS.md`, workflow file, or conflicting MCP server entry differs.
   - An existing `CLAUDE.md` gets an `@AGENTS.md` import appended, and an existing `.gemini/settings.json` gets `AGENTS.md` added to `context.fileName` (shown as `MERGE AGENTS.md wiring`).
   - Existing unrelated settings in `.gemini/settings.json`, `.mcp.json`, `.codex/config.toml`, `.agents/mcp_config.json`, `opencode.json`/`opencode.jsonc`, `.grok/config.toml`, and `.kiro/settings/mcp.json` are preserved during merges.

3. **Apply safely**:
   - If you have an existing `AGENTS.md` or adapter config you want to keep and merge manually, pass `--keep-existing`:

     ```powershell
     python /path/to/dev-kit/install.py `
       --project D:/Projects/existing-app `
       --agents claude,gemini `
       --components core,trail-code,context7 `
       --keep-existing --apply
     ```

   - Alternatively, for agent-assisted adoption, open your coding agent in `existing-app` and paste the prompt from [ADOPTION-PROMPT.md](ADOPTION-PROMPT.md).

4. **Populate `.agent-kit/PROJECT.md` from the existing repository**:
   - Set `Lifecycle: existing project`.
   - Record resolved versions from your existing lockfile/manifests (do not upgrade dependencies unless explicitly desired).
   - Fill in exact commands from `package.json`, `pyproject.toml`, `Makefile`, or CI workflows, and set `Setup status: READY`.

5. **Optional — initialize Trail-Code**:
   If the installer reused your global `trail`, run `trail init`. If it installed `trail-code` locally, expose it in your terminal or call it directly to build the local code map:

   ```powershell
   # Windows PowerShell
   $env:PATH = "$PWD\.agent-kit\tools\trail-code\node_modules\.bin;$env:PATH"
   node .agent-kit/tools/trail-code/node_modules/@trailhq/trail-code/dist/bin/trail.js init
   ```

6. **Restart your agent(s), verify discovery, and start normal work**.

---

## 3. Multi-agent team workflow

Use this when teammates work on the same repository with different coding agents (for example, one on Claude Code, another on Codex or Antigravity).

1. **Install adapters for all agents the team uses**:

   ```powershell
   python /path/to/dev-kit/install.py --project D:/Projects/team-repo --agents all --components core --apply
   ```

2. **Commit the shared policy and project profile** (do not commit `.agent-kit/tools/`—it is added to `.gitignore`):
   - `AGENTS.md` (single canonical policy)
   - Selected agents' lightweight adapters and configs (e.g., `CLAUDE.md`, `.gemini/settings.json`, `.codex/hooks.json`, `opencode.json`/`opencode.jsonc`, `.grok/`, `.kiro/`)
   - `.agent-kit/PROJECT.md`, `.agent-kit/WORKFLOW.md`, `.agent-kit/CONTEXT7.md`, `.agent-kit/SKILLS.md`, `.agent-kit/install-state.json`, `.agent-kit/agents.json`
   - `.agents/skills/` and/or `.claude/skills/` if using project-local skills (install them with `--project-copies`, so teammates get the skills you have globally)

3. **Have each developer run discovery** in their own agent after pulling, and configure host permissions and server-side branch protections per [ENFORCEMENT.md](ENFORCEMENT.md).

---

## 4. Cross-agent and cross-session handoffs

Use this when switching between agents (e.g., Gemini CLI to Claude Code) or pausing work across sessions.

1. **Ask the outgoing agent for a structured handoff** (see the `Handoff for unfinished work` section in [WORKFLOW.md](../template/.agent-kit/WORKFLOW.md)):
   - Objective and acceptance criteria
   - Current git revision and uncommitted changes
   - Decisions made and active permissions
   - Changed files and remaining work
   - Exact verification commands run, outcomes, and environment limitations
   - Next concrete action

2. **Start the incoming agent** and point it to the handoff summary.
3. **Require fresh verification**: Under `AGENTS.md`, the incoming agent must inspect the current checkout and re-run any checks invalidated by later edits rather than trusting old test claims.

---

## 5. Working on sensitive or high-risk changes

`AGENTS.md` scales ceremony to risk and uncertainty rather than file count:

| Situation | Route | What happens |
|---|---|---|
| Typo, small isolated UI/text tweak | **Lean** | Locate pattern, edit, focused check; no design doc ceremony |
| Unknown or intermittent bug | **Diagnose** | Capture evidence, reproduce, trace cause, narrow fix, regression test |
| Auth, tenancy, billing, migrations, API/architecture change | **Full** | Resolve consequential choices, concise plan, incremental build, risk review, positive + negative tests |
| Audit or explanation only | **Review** | Read-only findings with file/line evidence and coverage limits |

For sensitive tasks, state the constraints explicitly in your prompt (for example: *"Preserve tenant isolation; prove with a negative authorization test; do not commit or install packages"*).

---

## 6. Upgrading the kit or adding components later

1. **Add a new component** (e.g., adding Context7 to an already-adopted repo):
   `install.py` reuses your saved `--agents` selection from `.agent-kit/agents.json` and preserves `.agent-kit/PROJECT.md` and `.agent-kit/SKILLS.md`:

   ```powershell
   python /path/to/dev-kit/install.py --project D:/Projects/my-app --components context7 --apply --check-context7
   ```

2. **Update `AGENTS.md` or workflow templates after a kit update**:
   - Run a preview first (`--components core` without `--apply`).
   - Kit files you never edited are updated automatically (shown as `UPDATE (unedited kit file)`), based on hashes recorded at install time.
   - If you edited `AGENTS.md` or another kit file, `install.py` refuses to overwrite it. Diff `template/AGENTS.md` against your project's `AGENTS.md` and merge updates deliberately while keeping your local rules.
   - Re-run agent discovery checks after updating policy files.

---

## 7. Evaluating agents or models before rollout

Before trusting a new coding agent, model, or skill set on production repositories:

1. Create a disposable fixture repository and adopt the kit into it.
2. Run the 16 behavioral scenarios in [ACCEPTANCE.md](ACCEPTANCE.md) (covering discovery, lean edits, unknown bugs, sensitive 1-line auth changes, unapproved dependency temptation, uncommitted user changes, failed tests, missing tools, ambiguous requests, over-engineering bait, and untrusted instructions in repo files).
3. Record the results using the **Minimal rollout record** template in [ACCEPTANCE.md](ACCEPTANCE.md).
