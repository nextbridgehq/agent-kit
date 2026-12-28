# Enforcement and quality gates

No prompt guarantees strict obedience or the best result. Use several independent layers and state which are actually enabled.

| Layer | Establishes | Does not establish |
|---|---|---|
| Shared policy | Expected behavior and decision rules | Guaranteed compliance |
| Host permissions/sandbox | Restrictions supported by that host | Correct implementation or universal action classification |
| Local hooks/checks | Early feedback for configured cases | Unbypassable protection |
| Tests/static analysis/build | Properties those checks exercise | Absence of all defects |
| Required CI and branch protection | Integration gates for protected branches | Correctness beyond the checks; protection from authorized bypass administrators |
| Human/independent review | Additional scrutiny of risks and intent | A mathematical proof |

## Permissions

Configure each agent to support the user's approval boundaries. Do not use unrestricted/bypass modes for a workflow that depends on approval enforcement. Inspect supported controls in the installed version and verify with harmless fixtures.

Allow task-scoped reads, edits, and safe checks. Require approval for dependency/tool/skill installation or changes, commits, pushes, deployments, publication, shared-data migrations, and destructive external actions. Explicit user authorization may cover a named action without another prompt.

A shell allowlist cannot reliably classify every possible wrapper script. A broad shell permission may permit indirect installs or network writes. Use least-privilege credentials, restricted environments, and human-controlled publication where stronger boundaries are needed. Do not give an agent production credentials merely to run unit tests.

## Approval hooks (optional `hooks` component)

`--components hooks` installs `.agent-kit/hooks/guard.py`, a standard-library Python script. It also registers the script as a pre-tool hook for shell commands in each selected host. It enforces one rule set from the policy: approval before dependency/tool installs, commits, pushes and deploys. The hook reads the command text before it runs:

| Category | Examples caught |
|---|---|
| Install | `npm/pnpm/yarn/bun install/add/ci/remove/update`, bare `yarn`, `pnpm/yarn dlx`, `pip`/`uv`/`poetry`/`pipx`/`pdm`/`conda` installs, `cargo add/install`, `go get/install`, `gem`, `bundle`, `composer`, `dotnet add`, OS package managers, `Install-Module`, `claude/codex/gemini/opencode/grok/kiro/kiro-cli mcp/plugin/extensions add/install` |
| Commit | `git commit/merge/cherry-pick/revert/am/rebase/commit-tree/subtree/svn`, `git -c alias.…` (an inline alias can hide a commit or push), `hg/jj/sl commit`, `svn commit` |
| Push | `git push`, `hg/jj/sl push` |
| Hidden | `powershell`/`pwsh -EncodedCommand` (the guard cannot read the encoded command) |
| Deploy | `npm publish`, `npm run deploy`, `make deploy`, `./deploy.sh`, `twine upload`, `docker push`, `docker buildx … --push`, `kubectl apply`, `helm install/upgrade`, `terraform apply/destroy`, `pulumi up`, `vercel deploy/--prod`, `gh release`, `gh pr merge`, `gh repo create … --push` |

The guard checks every simple command in a line (`;`, `&&`, `|`, `$(…)`), including text inside `sh -c "…"`. It drops quotes and escape characters first, so `g\it "push"` still matches. Options before a git subcommand are skipped (`git -C dir commit`). A false positive costs one prompt in Claude Code or Grok Build but is a hard block in Gemini, Codex and Kiro, so the rules stay narrow. `git log --grep commit`, `git stash push`, `npm test`, `npx tsc`, `ls deploy` all pass. A line that starts with a text-only command (`echo`, `grep`, `rg`, `which`, `Select-String`…) is treated as data, so `grep -rn "npm install" README.md` passes, and so does a quoted heredoc body written to a file with `cat`/`tee` (unless it is piped onward). Arguments after `--` that follows a runner subcommand (`run`, `exec`, `test`) belong to the program being run, so `cargo run -- install` and `npm run build -- install` pass. The remaining false positives come from install words used as plain arguments after a tool, such as `cargo test install`.

| Host | Settings file | What happens on a match |
|---|---|---|
| Claude Code | `.claude/settings.json`, `PreToolUse` on `Bash` and `PowerShell` | Permission prompt (`ask`) naming the guard. In `bypassPermissions`/`dontAsk` mode it denies instead, because ask is undocumented there. `onFailure: "block"` (Claude Code 2.1.295+) blocks the call if the hook cannot run. |
| Gemini CLI | `.gemini/settings.json`, `BeforeTool` matching `.*shell.*` (a hedge: the shell tool is believed to be `run_shell_command`, which was not confirmed against Gemini's source) | Blocked (exit 2). Gemini hooks have no ask decision. |
| Codex | `.codex/hooks.json`, `PreToolUse` matching `^Bash$` | Blocked (exit 2). Codex parses `ask` as a hook failure and runs the call, so the guard never sends it. |
| OpenCode | `opencode.json` (or plain-JSON `opencode.jsonc`), `permissions` rules (`shell`, `ask`) for common install, commit, push and deploy commands; the guard script is not used | Permission prompt. OpenCode 2 has no command hook that can veto a shell call, so these rules match command prefixes only: `git commit *` catches `git commit -m x`, but `git -C dir commit` or a wrapper such as `sh -c "git push"` can slip past. Checked only that OpenCode 2.5.1 loads the rules (`opencode debug config`), not a live prompt. What `opencode run` does with an ask is undocumented, and `--auto` approves every rule that is not a deny. Rules in `.opencode/opencode.json` load after `opencode.json`, so a project allow rule there wins (checked on 2.5.1). |
| Grok Build | `.grok/hooks/agent-kit.json`, `PreToolUse` matching `Bash` (Grok maps it to `run_terminal_command`) | Permission prompt (`decision: ask`) naming the guard; in `bypassPermissions` (always-approve) it denies with exit 2, because that mode auto-answers prompts. Hooks load only after the folder and its hooks are trusted. Grok fails open on any exit other than 2, a timeout or a crash, so a missing `python` lets calls through; an unreadable script path exits 2 and blocks every shell call. The command uses a relative path, so start Grok at the project root. What `grok -p` does with an ask is not documented. On a project that also selects Claude, Grok runs the Claude entry from `.claude/settings.json` too; that entry reads snake_case input, so it passes and the Grok entry decides. Not checked against a live `grok`. |
| Kiro | `.kiro/hooks/agent-kit.json` (`version: "v1"`), `PreToolUse` matching `.*` | Blocked (exit 2 with reason on stderr); non-shell tool calls without a `command` field pass silently. Any non-2 exit (including a missing Python command) fails open. No versioned live-check artifact is recorded in this repo yet. |
| Antigravity | none | No hook support; not configured. |

On Gemini, Codex and Kiro, approval means the user runs the command, or explicitly allows it for the session by disabling hooks. No flag or environment variable lets the agent approve itself, because the agent could set it.

The guard asks even when the user has already named the action in chat. `AGENTS.md` treats a named request as authorization, but the hook sees only the command, not the conversation, so the user still gets one prompt. In a headless run (`claude -p`, CI) nobody can answer that prompt, so the call is denied and the agent stops; checked with Claude Code 2.1.325 in default permission mode on the PowerShell tool. For an unattended run that must install, commit, push or deploy, run that step yourself beforehand or leave out the `hooks` component.

Codex hooks live in `.codex/hooks.json`, the documented project location. Inline `[hooks]` in a project `config.toml` is less clearly documented. Codex loads project hooks only in a trusted project, after you review and trust them in `/hooks`; a changed hook needs re-trust. Gemini warns on a new or changed project hook and then runs it. Claude Code holds project hooks until the workspace trust dialog is accepted. Grok Build requires trusting the folder and hooks (`/hooks-trust`). Kiro requires reloading hooks after editing `.kiro/hooks/agent-kit.json`.

### What the hooks cannot catch

- **Indirection.** A script, Makefile target or package script whose name is not `deploy`/`publish` (`npm run release`, `./ship.sh`), shell or git aliases (`git ci`), functions, `eval`, base64 or variable-built commands (`g$X push`), and a program that runs git itself (a Python script calling `subprocess`). The guard sees only the command line, not what it executes.
- **Package runners.** `npx`, `bunx`, `uvx`, `npm exec` and `pipx run` can fetch and run a package, but they also run local tools (`npx tsc`). Blocking them in Gemini, Codex and Kiro would stop ordinary work, so they are not gated. `pnpm dlx`/`yarn dlx` (always remote) are.
- **Other tools.** Only shell tools are hooked. An agent that edits `package.json` or a lockfile and lets a later approved command install it is not stopped. MCP tools that push or deploy are not hooked.
- **The agent's own write access.** The agent can edit or delete the hook settings or `guard.py`. Hosts that hash or re-trust hooks (Codex, Gemini, Grok Build) surface such a change; Claude Code and Kiro may not.
- **Host gaps.** Codex: unified exec (`exec_command`) is hooked as `Bash` in current releases, but input written into an already-running session (`write_stdin`), Code Mode `exec` nested tools (openai/codex#23411), and hook errors, timeouts or a deleted working directory (#45293) let the call run. Gemini: a crash, timeout or stray stdout text lets the call run. Claude Code before 2.1.295 ignores `onFailure` and fails open.
- **Missing Python.** On Windows, `hook_python()` chooses `python` (skipping Microsoft Store `WindowsApps` stubs), or `py` if `python` is unavailable and `py` is present; elsewhere it chooses `python3`. Codex has a separate `commandWindows` override (using Windows launcher detection on Windows, or `python` when generated off Windows). Teams on mixed operating systems may still need to adjust commands. Gemini, Codex, Grok Build and Kiro run `.agent-kit/hooks/guard.py` relative to the session's working directory, so start them at the project root; elsewhere Python cannot find the script and exits 2, which blocks every shell call. If Python is missing, Claude Code (with `onFailure`) blocks every shell call; Gemini, Codex, Grok Build and Kiro may let calls run.
- **Disabled hooks.** `disableAllHooks` (Claude Code), `hooksConfig.enabled: false` (Gemini), `[features] hooks = false` (Codex), untrusted hooks/folders (Grok Build, Kiro), `--auto` (OpenCode), or unaccepted trust all switch the guard off without an error.

Treat the guard as a seatbelt that catches the ordinary mistake, not a sandbox. It complements host permissions; it does not replace them, CI, or branch protection. Run the acceptance scenarios "Dependency temptation" and "Approval boundary" after installing to confirm each host actually loaded the hook.

## Per-project verification

Populate PROJECT.md with real commands and requirements. Inspect scripts before execution. Use existing language tools and CI; do not add packages just to fit this template.

- Small bug: reproduce or capture evidence, meaningful regression proof, nearest affected gate.
- Feature: acceptance tests, error paths, relevant static checks and build.
- UI: important states, keyboard interaction, responsive behavior, and appropriate visual inspection.
- Auth/tenancy: positive and negative authorization cases, ownership checks, cross-tenant boundaries.
- Schema changes: disposable migration test, compatibility, rollback/recovery strategy.
- Repository-wide changes: broader suite as required by impact and project policy.

Do not execute integration/e2e tests against shared or production data without explicit approval. A unavailable service produces an unavailable check, not a pass.

## CI and integration

Use the repository's CI provider. Configure required checks to invoke the same verified commands as local development. Mark success only on correct exit/results; avoid `continue-on-error` for required quality gates.

Protect the default branch: require the relevant checks and review, restrict direct pushes, and limit bypass rights. Apply these settings only with authorization. Keep deployment permissions separately controlled. Review CI/policy changes as carefully as application changes; protect ownership where your hosting provider supports it.

Local hooks, including the approval hooks above, are optional convenience. An agent with filesystem access may modify them, and some commands bypass them. Server-side required checks provide the integration boundary.

## Definition of done

Acceptance is satisfied; required checks passed for the relevant final state; the diff is in scope; material limitations are stated; no unauthorized external action occurred. An unverified implementation can be delivered as unverified, but must not be presented as fully validated.

## Evaluation over time

Use a small fixture suite spanning all routes. Track task correctness, instruction violations, unnecessary tool/agent calls, elapsed time, usage, and human corrections. Re-evaluate when agent/model versions or skill rules change. Strengthen rules to address observed failures; avoid growing the policy with hypothetical exceptions.
