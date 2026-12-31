# Installer

`install.py` runs on Windows, macOS, and Linux with Python 3.10+. It previews by default. The script itself uses only Python's standard library.

## Prerequisites

- Python 3.10+ with `venv` and pip support (some Linux distributions package venv separately).
- Git for any selected third-party skill/tool.
- Node.js 20+ and npm for Trail-Code (or Context7 CLI mode).
- Network access to GitHub, npm, and PyPI for third-party installation.

Install missing system runtimes with your normal OS package manager or official installer. This script reports missing prerequisites; it does not elevate privileges, install OS runtimes, or install coding-agent applications. Agent sign-in remains manual.

## Windows

```powershell
# Preview the policy-only installation, with no network commands or filesystem changes.
python D:/Projects/portable-agent-kit/install.py --project D:/Projects/my-project --agents all

# Install the policy only (the default component set).
python D:/Projects/portable-agent-kit/install.py --project D:/Projects/my-project --agents all --apply

# Add the recommended Superpowers skills, Trail-Code, and Graphify.
python D:/Projects/portable-agent-kit/install.py --project D:/Projects/my-project --agents all --components core,superpowers,trail-code,graphify --apply
```

## macOS / Linux

```bash
python3 /path/to/portable-agent-kit/install.py --project /path/to/project --agents all
python3 /path/to/portable-agent-kit/install.py --project /path/to/project --agents all --apply
python3 /path/to/portable-agent-kit/install.py --project /path/to/project --agents all --components core,superpowers,trail-code,graphify --apply
```

Quote paths containing spaces. Component choices are `core,superpowers,trail-code,graphify,context7,hooks,attribution`; select any comma-separated subset. The default is `core` only; every third-party component is opt-in.

Superpowers copies only the recommended set from `.agent-kit/SKILLS.md` by default: systematic-debugging, verification-before-completion, brainstorming, writing-plans, executing-plans, test-driven-development and requesting-code-review. It leaves out `using-superpowers`, which requires a skill check before every reply and conflicts with the Lean route. Choose others with `--superpowers-skills name,name`, or `--superpowers-skills all` for the whole catalog. Unknown names stop before any skill is copied. Installed skills are listed in `.agent-kit/INSTALLED.md`. `--apply` approves installed skills (policy 1.2.0+); record them in `.agent-kit/SKILLS.md` to pin their revisions for the team.

Node.js must be 20+. An odd-numbered (non-LTS) major version prints a warning, because npm may refuse it. See [Context7 setup](CONTEXT7.md) for MCP/CLI modes and verification. `--apply` authorizes the displayed local changes, downloads, and selected installations. npm/pip installation may execute upstream build/install code.

## Global installs are reused

By default the installer does not copy what the selected agents already have on this machine. The preview lists each `REUSE` and `PROJECT copy`, with the reason. It runs `trail --version` and `graphify --version` when they are on PATH; it writes and downloads nothing.

| Agent | Global skill folders checked |
|---|---|
| Claude | `~/.claude/skills` (or `CLAUDE_CONFIG_DIR`), plus the enabled user-scoped `superpowers` plugin |
| Codex | `~/.codex/skills` (or `CODEX_HOME`), `~/.agents/skills` |
| Gemini CLI | `~/.gemini/skills`, `~/.agents/skills` |
| Antigravity | `~/.gemini/config/skills` |
| OpenCode | `~/.config/opencode/skills`, `~/.claude/skills`, `~/.agents/skills` |
| Grok Build | `~/.grok/skills` (or `GROK_HOME`) |
| Kiro | `~/.kiro/skills` (or `KIRO_HOME`) |

- `.agents/skills` is shared, so a skill is left out of it only when every selected agent other than Claude has that skill globally.
- A global `trail` or `graphify` CLI is reused only if its `--version` command works. Otherwise the pinned version is installed locally.
- Skills are matched by folder name. Global versions are not compared with the kit's pins; the preview shows both CLI versions.
- Skills or tools already in the project are kept and managed as before.
- Other plugin and extension systems (Codex plugins, Gemini extensions) and per-agent disabled skills are not checked. Context7 is always configured per project.

Teammates and CI do not have your global installs. For a shared repository, add `--project-copies` to install everything into the project:

```powershell
python install.py --project D:/Projects/team-repo --agents all --components core,superpowers --project-copies --apply
```

## Agent selection

```powershell
# One agent or several agents; installs only their adapters and skill copies.
python install.py --project D:/Projects/my-project --agents codex --apply
python install.py --project D:/Projects/my-project --agents claude,gemini --apply

# Evidence-based suggestions only. Never writes or installs, even with --apply.
python install.py --project D:/Projects/my-project --agents auto

# After a successful installation, omission reuses the saved selection.
python install.py --project D:/Projects/my-project --apply
```

| Agent | Core adapter | Skill destination |
|---|---|---|
| Codex | Shared AGENTS.md | .agents/skills |
| Claude | Shared AGENTS.md + CLAUDE.md import | .claude/skills |
| Gemini CLI | Shared AGENTS.md + .gemini/settings.json | .agents/skills |
| Antigravity | Shared AGENTS.md | .agents/skills |
| OpenCode | Shared AGENTS.md | .agents/skills |
| Grok Build | Shared AGENTS.md | .agents/skills |
| Kiro | Shared AGENTS.md | .agents/skills |

Every core install also includes the project profile and workflow documents. Multiple agents sharing `.agents/skills` receive one shared copy. Trail-Code/Graphify CLI installations are shared independently of the number of agents.

Selection is saved in `.agent-kit/agents.json` after successful completion. On first run without `--agents`, the script runs detection only. `auto` checks PATH executables and project-specific markers, prints evidence and a suggested list, then requires you to rerun with an explicit choice. `auto --apply` exits unsuccessfully without making changes. Detection never proves which agent is active, and desktop apps without CLIs may be missed. Shared AGENTS.md/.agents paths are not evidence for a particular agent.

Explicit selection overrides the saved choice for that run and is saved on success. Failed runs leave the previous selection intact. Changing selection adds the requested adapters but never deletes or disables old files. Installations made before agent selection existed (kit 1.1) need an explicit `--agents` on their first run with a newer kit. Review/remove obsolete adapters manually if desired.

INSTALLED.md lists discovery checks for the selected agents. These are manual checks, not a claim that the agent is running or has loaded the skills. Agent selection controls destinations; it does not rewrite upstream skill procedures or configure host permissions.

## Existing projects

The installer stops before writing template files if an existing policy/configuration differs. Merge it manually first, or use `--keep-existing` to preserve differing files and install only missing ones. That flag does NOT merge rules. Review retained AGENTS.md and workflow files afterward. PROJECT.md and SKILLS.md are always preserved after first creation.

Existing agent adapters are wired, not replaced, with or without `--keep-existing`. The preview shows each one as `MERGE AGENTS.md wiring`:

- An existing `CLAUDE.md` without an `@AGENTS.md` line gets that line appended. Claude Code reads only CLAUDE.md when both files exist, so without the import the policy would not load.
- An existing `.gemini/settings.json` gets `AGENTS.md` added to `context.fileName`; other settings and file names are kept. If `fileName` was unset, Gemini's default `GEMINI.md` is kept alongside it. Malformed JSON or a non-string `fileName` stops before any write.

Collisions with a different skill already in the project also stop instead of overwriting. Inspect and resolve the specific conflicting directory before retrying. Do not use force deletion as a default remedy.

## Commit attribution

`attribution` is opt-in and needs a git repository at the project root:

```powershell
python install.py --project D:/Projects/my-project --components core,attribution          # preview
python install.py --project D:/Projects/my-project --components core,attribution --apply
```

It copies `.agent-kit/githooks/commit-msg` and sets `core.hooksPath` to `.agent-kit/githooks`. The hook removes `Co-Authored-By:` trailers (any case, including folded continuation lines) from the commit message's trailer block and keeps other lines and body prose. On `--apply` (not during preview), if the project root is not a git repository root, if `core.hooksPath` already names another directory (for example husky), or if `.git/hooks` holds any active (non-`.sample`) hook that setting `core.hooksPath` would disable, the run stops before writing anything; move existing hooks or integrate the logic by hand. A rerun changes nothing (and re-applies executable mode on POSIX). Git's `--no-verify` skips the hook, so a team that needs a hard guarantee should also check pull requests in CI. The hook does not touch pull request text; `AGENTS.md` (policy 1.2.1) tells agents not to add these lines there either. Each clone must run the component once, because `core.hooksPath` is local git configuration.

## Approval hooks

```powershell
python install.py --project D:/Projects/my-project --agents claude,gemini,codex --components core,hooks          # preview
python install.py --project D:/Projects/my-project --agents claude,gemini,codex --components core,hooks --apply
```

`hooks` copies `.agent-kit/hooks/guard.py`, then merges a shell-command hook into each selected agent's project settings:

| Agent | File | Event and matcher |
|---|---|---|
| Claude | `.claude/settings.json` | `PreToolUse`, `Bash` and `PowerShell`; asks |
| Gemini CLI | `.gemini/settings.json` | `BeforeTool`, `.*shell.*`; blocks |
| Codex | `.codex/hooks.json` | `PreToolUse`, `^Bash$`; blocks |
| Antigravity | none | no hook support; not configured |
| OpenCode | `opencode.json` (or an existing plain-JSON `opencode.jsonc`) | `permissions` rules: `shell` commands such as `git commit *` resolve to `ask`; no guard script |
| Grok Build | `.grok/hooks/agent-kit.json` (own file) | `PreToolUse`, `Bash`; asks |
| Kiro | `.kiro/hooks/agent-kit.json` (`version: "v1"`) | `PreToolUse`, `.*`; blocks |

OpenCode 2 has no command hook that can veto a shell call, so it gets permission rules instead of the guard. They are appended after any existing rules, because OpenCode applies the last match. An `opencode.jsonc` with comments stops the run before any write; add the entries by hand.

Merges follow the Context7 rules. Other settings and other hooks are kept; the guard entry is appended. A rerun changes nothing. An existing guard entry (one that runs `.agent-kit/hooks/guard.py`) is kept as is and reported as `KEEP` when it differs from this kit's, so a command edited for another OS survives reruns; the one exception is Kiro's exact previous default entry (`matcher: "^(?:bash|execute_bash|shell)$"`), which is automatically upgraded to `.*`. A `hooks` value that is not an object, an event that is not a list, or malformed JSON stops the run before any file is written. `guard.py` upgrades like other kit files: unedited copies update, edited ones stop (or are kept with `--keep-existing`). `core` alone never installs the guard. Each host needs a trust step before its hook runs; INSTALLED.md lists them. See [Enforcement](ENFORCEMENT.md) for the rules and what they cannot catch.

## Installed layout

```text
.agents/skills/                  Shared copies when Codex/Gemini/Antigravity/OpenCode/Grok/Kiro selected
.claude/skills/                  Copies when Claude selected
.agent-kit/tools/vendor/         Exact upstream source checkouts and support assets
.agent-kit/tools/trail-code/     Local npm installation
.agent-kit/tools/graphify/       Dedicated Python virtual environment
.agent-kit/install-state.json   Installation history and current component attempt/success state
.agent-kit/agents.json          Saved explicit agent selection
.agent-kit/INSTALLED.md          Follow-up instructions
.agent-kit/hooks/guard.py        Approval guard (hooks component only)
.agent-kit/githooks/commit-msg   Commit attribution hook (attribution component only)
```

The script adds `/.agent-kit/tools/` to `.gitignore`. Skill snapshots and vendor license/notice files are copied; full upstream assets stay in the vendor checkout. Third-party source and CLI release pins are listed in install.py. Source skill revisions and published CLI versions are pinned separately. Transitive dependencies are resolved by npm/pip; this is not a fully hash-locked supply-chain bundle.

Commit `install-state.json` and `agents.json`. The `core.templates` hashes in the state file are what let a teammate's later run upgrade unedited kit files instead of stopping on every one. Stored error text has the project path replaced with `<project>` and the home folder with `~`. `INSTALLED.md` is rewritten on every run; commit it for an audit trail, or add it to `.gitignore`.

No global PATH, user settings, graph indexes, API keys, commits, pushes, or deployments are configured. The optional Context7 component configures project MCP servers or installs its CLI. The optional `hooks` component configures project hooks (above). The optional `attribution` component installs the `commit-msg` hook and sets local `core.hooksPath` (above). Installation is not graph initialization. Review data scope before running any index build. CLI `--help` checks establish launchability, not graph correctness.

## Use local tools

Skip this section for a CLI the installer reused; it is already on PATH.

From the target project on Windows:

```powershell
node .agent-kit/tools/trail-code/node_modules/@trailhq/trail-code/dist/bin/trail.js --help
& ./.agent-kit/tools/graphify/Scripts/graphify.exe --help

# Optional: expose the local tools in this terminal only.
$env:PATH = "$PWD/.agent-kit/tools/trail-code/node_modules/.bin;$PWD/.agent-kit/tools/graphify/Scripts;$env:PATH"
```

On macOS/Linux:

```bash
node .agent-kit/tools/trail-code/node_modules/@trailhq/trail-code/dist/bin/trail.js --help
./.agent-kit/tools/graphify/bin/graphify --help
export PATH="$PWD/.agent-kit/tools/trail-code/node_modules/.bin:$PWD/.agent-kit/tools/graphify/bin:$PATH"
```

An already-running desktop agent does not inherit a terminal's changed PATH. Record absolute local tool paths in PROJECT.md, or launch your CLI agent from that terminal. Do not assume a skill mentioning `trail` or `graft` can locate it without this step.

## After installation

Fill PROJECT.md, update the approved inventory from install-state.json, review global duplicate skills, restart agents, and run the discovery/acceptance checks. Existing skill installations are not removed or disabled. Permissions, CI, and branch protections remain manual project-specific setup.

## Failure and recovery

Commands stop on failure. Earlier successful components and partial downloads may remain; there is no automatic rollback. State records a component's latest attempt separately from its last successful installation. A failed rerun therefore does not erase historical success, and historical success must not be interpreted as current health. If state persistence itself fails after a component installs, the installer reports that durable state is incomplete. Inspect the installation before rerunning. Reuse matching checkouts; modified or wrong-revision checkouts are refused.

The Graphify pin has moved from the unofficial `vchain/graphifyy` fork to the official `Graphify-Labs/graphify` repository. An existing `.agent-kit/tools/vendor/graphify` checkout from the fork is refused as unexpected; review and remove that folder, then rerun.

The `attribution` component refuses before writing any files if `core.hooksPath` is already set to another directory, or if `.git/hooks` contains any active (non-`.sample`) hook that setting `core.hooksPath` would disable. Move existing hooks to `.agent-kit/githooks` or integrate the `commit-msg` logic by hand, then rerun.

Core installs record a SHA-256 hash of each kit file that matches the template in `install-state.json` (`core.templates`). On a later run with a newer kit, a file whose content still matches its recorded hash was never edited, so it is updated and shown as `UPDATE (unedited kit file)`. A file you edited still stops for a manual merge, or is kept with `--keep-existing`. PROJECT.md and SKILLS.md are never updated. Projects installed before hashes were recorded need one manual merge; later upgrades are automatic for unedited files.

Core reruns preserve project profiles. CLI installs reuse their local directories. Changed skill content is treated as a conflict, not an invitation to upgrade. Updates require reviewing new pins and revisions deliberately.

### Pin review

Maintainers review the pins in `install.py` (`PINS`, `VERSIONS`) once a quarter and before each release. Compare them with the latest upstream releases:

```text
npm view ctx7 version
npm view @trailhq/trail-code version
python -m pip index versions graphifyy
git ls-remote https://github.com/obra/superpowers.git HEAD
```

A newer version is not adopted automatically. Install it into a scratch project, check that the commands in [CONTEXT7.md](CONTEXT7.md), the Trail-Code `--help` check and the Graphify skill layout still match, then update the pin, the docs and the CHANGELOG together. The ctx7 pin (0.5.12) is known to be behind the 0.13 line; its CLI syntax has not been rechecked yet.

## Validation performed

`.github/workflows/tests.yml` runs the offline tests on Windows, macOS and Linux with Python 3.10–3.13 once the kit is pushed to GitHub. Two tests that merge an existing Codex TOML file are skipped on 3.10, which lacks `tomllib`. Offline tests cover preview, core installation with spaces in paths, reruns, preservation/conflict behavior, invalid selections, agent-specific adapters and skill destinations, saved selection, conservative detection, skill-copy conflicts, and package-command failures. Real third-party package installation and live operation on macOS/Linux were not executed while generating this installer.

```text
python -m unittest discover -s tests -v
```

### State semantics

`install-state.json` is backward-compatible with the existing per-component records and now adds:

- `last_attempt`: the latest attempt id, timestamps, outcome, and error/persistence details when applicable.
- `last_success`: the latest successfully completed component installation record.
- `reused_global`: skills and the CLI version found globally and not installed in the project. `skills`, `revision` and `cli_version` describe only what the project holds.

`last_success` is historical evidence of a successful installation; it is not a current-health signal. A verification failure may leave installation success recorded while `last_attempt.verification_status` reports the failed verification. A state-persistence failure is reported separately so an installed component is not mislabeled as an ordinary installation failure.

Before mutation, the installer validates package/virtual-environment prefixes such as `.agent-kit/tools/context7`, `.agent-kit/tools/trail-code`, `.agent-kit/tools/graphify`, and the vendor root with the same linked-destination checks used for other controlled paths. These checks do not sandbox npm/pip or other upstream installation scripts, which execute with the user's normal permissions.
