# Context7 setup

Optional component; not included in the installer's default component list. Hosted MCP is the default transport and requires no npm package. Local CLI mode is an alternative for environments where MCP setup is unsuitable.

## Commands

```powershell
# Preview project-scoped MCP configuration for selected agents.
python install.py --project D:/Projects/my-project --agents all --components core,context7

# Apply and probe the public endpoint. No project code or credentials are sent by this probe.
python install.py --project D:/Projects/my-project --agents all --components core,context7 --apply --check-context7

# Include other components if wanted.
python install.py --project D:/Projects/my-project --agents all --components core,superpowers,trail-code,graphify,context7 --apply

# Local pinned CLI instead of MCP configuration (requires Node 20+ and npm in this kit).
python install.py --project D:/Projects/my-project --agents codex --components core,context7 --context7-mode cli --apply
```

Add `context7` whenever you intend to configure/recheck it; omitting it preserves earlier setup. Switching transport does not remove an existing MCP entry or CLI installation.

## Agent-specific MCP files

| Agent | Project file | Remote transport field |
|---|---|---|
| Codex | .codex/config.toml | mcp_servers.context7.url |
| Claude Code | .mcp.json | mcpServers.context7, type=http, url |
| Gemini CLI | .gemini/settings.json | mcpServers.context7.httpUrl |
| Antigravity | .agents/mcp_config.json | mcpServers.context7.serverUrl |
| OpenCode | opencode.json (or an existing plain-JSON opencode.jsonc) | mcp.servers.context7, type=remote, url |
| Grok Build | .grok/config.toml | mcp_servers.context7.url |
| Kiro | .kiro/settings/mcp.json | mcpServers.context7.url |

JSON merges preserve unrelated settings and servers (formatting may change). Codex and Grok Build TOML retains existing text/comments and adds one table; merging an existing TOML file requires Python 3.11+ for the standard-library parser. New Codex or Grok Build configuration can be created with Python 3.10. Malformed or conflicting configurations stop before project writes. `--keep-existing` does not bypass an MCP server conflict.

Existing matching endpoints with extra authentication fields are preserved. The installer never prints config contents or creates API-key values. It does not change global configuration, trust settings, or approval controls. Host-level configuration/plugins can still override or duplicate a project server; inspect host status.

## Authentication and verification

The generated configuration uses anonymous access to `https://mcp.context7.com/mcp`. Anonymous access can be rate-limited or unavailable. Context7 recommends an API key for higher limits and supports an OAuth endpoint for compatible clients. If authentication is needed, configure it through the selected host's supported local credential mechanism. Do not commit keys to project files or paste them into command arguments/logs.

The kit does not automate OAuth, manage a shared cross-agent secret store, or assume environment-variable expansion works identically in every agent. See the official client documentation before adding authentication.

Without `--check-context7`, state reports `not_checked`. With it, the script performs anonymous MCP initialize/initialized/tools-list requests and expects `resolve-library-id` and `query-docs`. Success is recorded as `reachable`; it does not certify a documentation query or agent discovery. The anonymous probe does not load credentials from existing host configurations, so it may fail even when an authenticated host connection works.

A failed probe returns a nonzero exit status after configuration is saved, records `failed`, and leaves the previous saved agent selection intact. Network requests have bounded per-request timeouts. Preview never probes. CLI mode checks `--help` after installation; that only proves the executable launches.

## New-project version policy

The shared policy now requires latest stable dependencies to be verified live for new projects. Agents record versions, source evidence, date, and compatibility constraints before scaffolding. Existing projects retain their resolved dependency versions. Context7 supplies matching API documentation; official registries/release pages establish which release is current.

This is an agent workflow requirement, not an automatic multi-language package upgrader. The installer does not alter your app's dependency manifests. Its own tooling pins are a separate reviewed baseline and are not advertised as perpetually latest.

## Upgrading an existing kit

Policy 1.1.0 added these dependency/documentation rules; 1.2.0 records Context7 availability per agent. Merge the new rules into existing AGENTS.md and the new profile fields into PROJECT.md. The installer deliberately refuses to overwrite a differing AGENTS.md. `--keep-existing` preserves your file but does not adopt the new policy automatically. Copy/review the new CONTEXT7.md guide and verify the active policy in each agent.

## Official references

- [Context7 repository](https://github.com/upstash/context7)
- [Context7 client configurations](https://github.com/upstash/context7/blob/master/docs/resources/all-clients.mdx)
- [Context7 CLI](https://github.com/upstash/context7/blob/master/docs/clients/cli.mdx)
- [Codex MCP](https://developers.openai.com/codex/mcp)
- [Claude MCP](https://code.claude.com/docs/en/mcp)
- [Gemini MCP](https://geminicli.com/docs/tools/mcp-server/)
- [Antigravity MCP](https://antigravity.google/docs/mcp)
- [OpenCode MCP](https://opencode.ai/docs/mcp-servers)
- [Grok Build](https://github.com/xai-org/grok-build/tree/main/crates/codegen/xai-grok-pager/docs/user-guide)
- [Kiro docs](https://kiro.dev/docs/)

Checked 2026-10-01. Verify installed host versions and project trust requirements before assuming configuration is active.
