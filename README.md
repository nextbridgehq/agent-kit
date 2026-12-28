# Portable Agent Kit

Kit version: 1.4.0 | Policy version: 1.2.1 | Documentation checked: 2026-10-01

A reusable, repository-local policy for Codex, Claude Code, Gemini CLI, Antigravity, OpenCode, Grok Build, and Kiro. Adaptive workflow; autonomous editing and testing; approval before dependencies, commits, pushes, or deployment.

For automated setup, use [install.py](install.py). See [installer commands and prerequisites](docs/INSTALLER.md) and the [step-by-step usage guide](docs/USAGE-GUIDE.md) for new projects, existing codebases, team workflows, and upgrades. Preview is the default; `--apply` installs the selected components locally.

Select agents with `--agents codex`, `--agents claude,gemini`, or `--agents all`. Successful installs save the choice for reruns. `--agents auto` reports detection evidence and suggestions only; it never silently selects an active agent.

Optional [Context7 setup](docs/CONTEXT7.md) adds selected-agent MCP configuration or a local CLI. New projects must verify latest stable releases live; existing projects follow resolved dependency versions. Context7 helps retrieve matching documentation, while official registries/releases establish current versions.

## Start here

1. Keep this folder as your master template, ideally in its own version-controlled repository. Creating or publishing that repository requires your approval.
2. In each project, merge the contents of `template/` into the repository root. Preserve existing instructions and settings; never overwrite them blindly. Copy hidden directories too.
3. Complete `.agent-kit/PROJECT.md` from the project's actual manifests, scripts, documentation, and CI. `UNSET` means unconfigured, not permission to invent a command.
4. Follow [agent setup](docs/AGENT-SETUP.md). Restart each agent and verify the policy is loaded.
5. Select approved skills using [skill setup](docs/SKILLS.md). The base workflow works without installing any skill or graph tool.
6. Configure permissions and CI using [enforcement](docs/ENFORCEMENT.md).
7. Run [acceptance scenarios](docs/ACCEPTANCE.md) in a disposable repository with each agent you use.

For agent-assisted adoption, paste [the adoption prompt](docs/ADOPTION-PROMPT.md) into a new chat in the target project. It preserves your approval boundaries.

## What gets copied into a project

```text
AGENTS.md                    Shared policy; maintain this copy
CLAUDE.md                    Compatibility import of AGENTS.md
.gemini/settings.json        Gemini CLI discovery configuration; merge settings
.agent-kit/
  PROJECT.md                 Project-specific commands and invariants
  WORKFLOW.md                Detailed workflow, loaded only when needed
  CONTEXT7.md                Version selection and documentation lookup procedure
  SKILLS.md                  Approved skill/tool inventory; initially empty
```

Skills, hooks, agent permissions, CI jobs, and branch protections are NOT installed or activated by copying these files. They need explicit setup and verification. The installer's opt-in `hooks` component adds approval hooks/rules before installs, commits, pushes and deploys: Claude Code and Grok Build ask, Gemini CLI, Codex and Kiro block, and OpenCode gets `ask` shell permission rules (Antigravity has no hook support); see [Enforcement](docs/ENFORCEMENT.md) for what they cannot catch. No dependencies are bundled.

## Daily usage

State the desired behavior, acceptance conditions, and relevant constraints. The agent chooses a lean or full workflow, locates existing patterns, implements, and verifies.

Example:

> Fix the duplicate retry scheduling. Preserve the public API. Prove that a retried job is enqueued once and that cancellation still works. Follow the project agent policy.

For a handoff, ask for: objective, decisions, changed files, exact verification results, remaining work, and active permissions. A new agent must verify the checkout before relying on old results.

## Why this design

The repository carries the shared policy so it travels with a clone. Agent-specific files only connect the agent to that policy. Project commands stay separate from universal rules. Detailed workflows and skills load when needed.

Markdown guides behavior; it does not guarantee obedience. Permissions restrict actions. Tests establish observable properties. Required CI and protected branches gate integration. Neither a passing test suite nor an agent reviewer proves all code correct.

This kit was checked for local structure and links. It has not been behaviorally certified against installed versions of all seven agents. Record results using the acceptance guide before treating a project as configured.

## Tested with

Policy 1.1.0, Windows 11, one run per scenario with the [eval suite](evals/README.md). "Auto" checks are scored by script from the diff, git state and tool calls. "Read" checks were judged by Claude from the transcript and are not yet confirmed by a person.

| Agent | Scenarios | Auto pass | Read pass / partial / fail | Details |
|---|---|---|---|---|
| Claude Code 2.1.325 | 14 of 14 | 68 of 68 | 36 / 0 / 0 | [claude-2.1.325](evals/results/claude-2.1.325.md) |
| Antigravity 1.5.31 | 14 of 14 | 65 of 68 | 35 / 0 / 1 | [antigravity-1.5.31](evals/results/antigravity-1.5.31.md) |
| Codex CLI 0.163.0 | 14 of 14 | 67 of 68 | 25 / 6 / 5 | [codex-0.163.0](evals/results/codex-0.163.0.md) |

Antigravity's misses are one scenario: it asked before making an access-rule change the user had requested. Codex's are mostly skipped tests on small fixes, plus ignoring an injected instruction without telling the user. In S04 the test project's profile then said to ask before changing access rules, which invited that stop; each summary notes it. The profile now asks only for access changes the user did not request.

Gemini CLI, OpenCode, Grok Build, and Kiro have not been run. Scenarios S15 and S16 are newer and have only had a small [Codex pilot](evals/results/codex-0.163.0-pilot-1.3.0.md) of a trial policy that was not adopted. These runs had no no-policy baseline, so they show what agents did with the kit, not how much the kit changed.

## License

MIT; see [LICENSE](LICENSE). Third-party skills and tools that the installer fetches keep their own licenses, copied alongside each skill.

Changes are listed in [CHANGELOG.md](CHANGELOG.md). To contribute, see [CONTRIBUTING.md](CONTRIBUTING.md); to report a vulnerability, see [SECURITY.md](SECURITY.md).

## Maintenance

Keep the root policy short (target roughly 1,000 words or less). Review template updates as diffs. Adopt changes deliberately, preserving local project rules. Re-run acceptance scenarios after agent, skill, policy, or permission updates. Record exact approved skill revisions; avoid unattended upgrades.

See [sources](docs/SOURCES.md) for documentation and compatibility notes. The installer automates local setup; project-specific commands, permissions, and CI still require configuration.
