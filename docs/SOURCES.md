# Sources and compatibility notes

Checked 2026-10-01. Documentation is version-sensitive; verify installed versions during adoption. The policy design and recommended workflow are this kit's recommendations, not vendor guarantees.

| Topic | Primary source | Used for |
|---|---|---|
| Codex instructions | https://developers.openai.com/codex/guides/agents-md | AGENTS discovery, overrides, startup behavior |
| Codex skills | https://developers.openai.com/codex/skills | Repository `.agents/skills` discovery |
| Claude instructions | https://code.claude.com/docs/en/memory | AGENTS support, CLAUDE import, Windows portability |
| Claude skills | https://code.claude.com/docs/en/skills | `.claude/skills` and supporting resources |
| Gemini instructions | https://geminicli.com/docs/cli/gemini-md/ | `context.fileName`, imports, memory inspection |
| Gemini skills | https://geminicli.com/docs/cli/skills/ | `.agents/skills` alias and precedence |
| Antigravity rules | https://www.antigravity.google/docs/rules | AGENTS support and include syntax |
| Antigravity skills | https://antigravity.google/docs/skills | Surface-specific discovery paths |
| Grok Build | https://github.com/xai-org/grok-build/tree/main/crates/codegen/xai-grok-pager/docs/user-guide | Project rules, skills, `.grok/config.toml`, MCP, hooks payload and decisions, permissions |
| Kiro | https://kiro.dev/docs/ | `AGENTS.md`, `.agents/skills`, `.kiro/settings/mcp.json`, `.kiro/hooks/` (`v1`, `PreToolUse`) |
| OpenCode rules | https://opencode.ai/docs/rules | AGENTS discovery and CLAUDE.md fallback |
| OpenCode config | https://opencode.ai/docs/config, https://opencode.ai/docs/skills, https://opencode.ai/docs/mcp-servers, https://opencode.ai/docs/permissions | Config files, skill paths, `mcp.servers`, `permissions` rules |
| Superpowers | https://github.com/obra/superpowers | Workflow family; inspect pinned release before installation |
| Trail-Code | https://github.com/trailhq/Trail-Code | Code graph retrieval (graft map) and learnings; verify installed CLI flags |
| Graphify | https://github.com/Graphify-Labs/graphify | Mixed-corpus graph workflow; skill pinned to the tag matching the CLI version; Apache-2.0/MIT |
| Impeccable | https://github.com/pbakaus/impeccable | Optional UI design/polish skill reference (unpinned; not installed by `install.py`) |
| Skill format | https://agentskills.io/specification | Portable skill bundle format |

No claim is made that hooks, subagent tools, MCP settings, permission rules, global paths, or instruction precedence are identical across agents. The portable core is Markdown policy and project evidence; adapters and enforcement are host-specific.
