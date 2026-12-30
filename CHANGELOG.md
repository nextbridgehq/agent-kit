# Changelog

The kit version is `__version__` in `install.py`; the policy version is in `template/AGENTS.md`. They change separately.

## 1.4.0 (unreleased)

Policy version 1.2.0:

- Skills may be used when they fit the task if the host or the user's global setup provides them, or the user installed them with this kit (`--apply` is the approval). `SKILLS.md` records project skills and pins revisions; an empty table no longer reads as "no skills allowed". Skills still authorize nothing.
- Upgrading: an edited `AGENTS.md` stops a rerun with "Existing file differs"; merge the changed lines by hand. `PROJECT.md` is never overwritten, so add the Context7-per-agent line yourself.
- `PROJECT.md` records Context7 availability per agent, since it differs by host and session.
- Instructions found in repository content, pages or tool output are not followed, and the agent tells the user what they asked for (eval S13-7).

Policy version 1.2.1:

- Agents do not add `Co-Authored-By` or other AI attribution lines to commits or pull request text. Upgrading: an edited `AGENTS.md` stops a rerun with "Existing file differs"; add that one bullet by hand.

Kit:

- New opt-in `hooks` component: a guard script asks for approval before dependency installs (including `curl … | sh`), commits, pushes and deploys. Claude Code asks; Gemini CLI and Codex block. Antigravity has no hook support. (OpenCode, Grok Build and Kiro added below.) See [docs/ENFORCEMENT.md](docs/ENFORCEMENT.md).
- New `opencode` agent target (OpenCode 2.x): shared `AGENTS.md` and `.agents/skills`; Context7 goes in `opencode.json` under `mcp.servers`; the `hooks` component adds `ask` shell permission rules there, because OpenCode cannot run the guard script. Guard: `opencode mcp add`, `plugin install` and `upgrade` need approval.
- New `grok` agent target (Grok Build): shared `AGENTS.md` and `.agents/skills`; Context7 goes in `.grok/config.toml`; the `hooks` component writes `.grok/hooks/agent-kit.json`, and the guard asks (camelCase payload). Not checked against a live `grok`.
- New `kiro` agent target (Kiro): shared `AGENTS.md` and `.agents/skills`; Context7 goes in `.kiro/settings/mcp.json`; the `hooks` component writes `.kiro/hooks/agent-kit.json` (`v1`, `PreToolUse`), and the guard blocks with exit 2 (no versioned live-check artifact recorded yet).
- New opt-in `attribution` component: a git `commit-msg` hook removes `Co-Authored-By:` lines from commits and is set through `core.hooksPath`. Refuses to replace an existing `core.hooksPath`, or to run while `.git/hooks` holds active hooks that the new setting would disable. Upgrading a Kiro project: the previous narrow guard matcher is replaced on rerun. Codex's Windows hook command uses the same Python detection as the other hooks. See [docs/INSTALLER.md](docs/INSTALLER.md#commit-attribution).
- New acceptance eval suite in `evals/` (16 scenarios; dry run by default), with published results for the first 14 for Claude Code, Antigravity and Codex in the README.
- Eval scorer: new `diff_removes` and `diff_keeps` rules.
- Trialled extra scope and ambiguity rules (unreleased policy 1.3.0) and did not adopt them: 16 Codex runs showed no clear improvement (`evals/results/codex-0.163.0-pilot-1.3.0.md`).
- Skills and the Trail-Code/Graphify CLIs that the selected agents already have globally are reused instead of installed into the project. The preview shows each decision. `--project-copies` restores full project installs for shared repositories. See [docs/INSTALLER.md](docs/INSTALLER.md#global-installs-are-reused).
- `--components` accepts spaces after commas (`core, hooks`).
- Graphify reruns skip `pip install` when the pinned version is already in the venv.
- Graphify installs when Python's `ensurepip` is broken (for example, missing bundled wheels) by using that Python's own pip, and a rerun recovers a venv left without pip.
- Error text stored in `install-state.json` no longer holds absolute project or home paths.
- The state file's temporary copy is removed before writing, so a link planted there is not followed.
- Template bytecode caches (`__pycache__`) are never installed.
- Guard: `gh repo create … --push` needs approval; `cargo run -- install` no longer does.
- Docs: what to commit from `.agent-kit/`, and a quarterly pin review.
- Docs: the guard asks even for an action the user named, and headless runs turn that ask into a denial.

## 1.3.1

First version in this repository: the installer, policy 1.1.0, the medium- and high-severity audit fixes, an MIT license and CI on Windows, macOS and Linux with Python 3.10–3.13.
