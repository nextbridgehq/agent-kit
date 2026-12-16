# Project profile

Setup status: UNSET
Profile owner: UNSET
Last verified: UNSET

Complete this profile during adoption, then set status to READY. Use evidence from manifests, scripts, existing docs, and CI. For inapplicable entries, use `N/A` with a reason. Do not execute `UNSET` values. Missing details block only work that depends on them; continue safe discovery.

## Project and environment

- Lifecycle: UNSET (new project or existing project; adding a feature does not make a project new)
- Purpose and supported users: UNSET
- Languages, framework, runtime versions: UNSET
- Package manager and lockfile: UNSET
- Supported operating systems/shells: UNSET
- Local services and disposable test-data requirements: UNSET
- Environment-variable names and example-file location (no secret values): UNSET
- Generated files and their regeneration command: UNSET

## Dependency baseline

For new projects, verify latest stable releases live before scaffolding. For existing projects, record resolved versions without upgrading. Record compatibility constraints and intentional exceptions. Approval is still required for dependency installation/changes unless already authorized.

| Runtime / dependency | Selected or resolved version | Official release / registry evidence | Checked date | Compatibility constraints |
|---|---|---|---|---|
| UNSET | UNSET | UNSET | UNSET | UNSET |

- Context7 transport and local CLI path: UNSET
- Context7 availability per agent (agent, date, result; it differs by host and session, so recheck the live tool list before relying on it): UNSET
- Documentation version gaps or unverified latest-release claims: UNSET

## Commands

Record exact command, working directory, and prerequisites. Never assume a standard script exists. Mark commands that install dependencies, mutate shared data, access external services, or publish artifacts.

| Purpose | Command | Directory | Prerequisites / effects |
|---|---|---|---|
| Install (approval required) | UNSET | UNSET | UNSET |
| Start local app | UNSET | UNSET | UNSET |
| Focused test example | UNSET | UNSET | UNSET |
| Full tests | UNSET | UNSET | UNSET |
| Type/static check | UNSET | UNSET | UNSET |
| Lint | UNSET | UNSET | UNSET |
| Build | UNSET | UNSET | UNSET |
| Integration / UI checks | UNSET | UNSET | UNSET |

## Required verification by change

- Documentation/configuration: UNSET
- Application behavior: UNSET
- UI changes (including keyboard/mobile states where applicable): UNSET
- Auth, authorization, billing, data isolation: UNSET
- Schema/data migration (disposable environment, compatibility, rollback): UNSET
- Pre-commit gates: UNSET
- Required CI checks before merge: UNSET
- Known baseline failures and evidence: UNSET

## Architecture and invariants

- Main entrypoints and owning packages: UNSET
- Public APIs and compatibility constraints: UNSET
- Authentication and authorization boundaries: UNSET
- Data ownership and tenant isolation: UNSET
- Existing UI primitives and design conventions: UNSET
- Logging, validation, typing, and error conventions: UNSET
- Architecture/domain documentation paths: UNSET
- Directory-specific instruction paths: UNSET
- Active planning system and accepted plan paths (if any): UNSET

## Tools and permissions

- Agent versions validated with this project: UNSET
- Approved skill inventory: `.agent-kit/SKILLS.md`
- Trail-Code installed/version/index scope/freshness check: UNSET
- Graphify installed/version/corpus scope/update policy: UNSET
- Approved external services and data boundaries: UNSET
- Host permission configuration reviewed: UNSET
- CI and branch protection status: UNSET

Authorization defaults are in `AGENTS.md`. Record explicit project exceptions here only when authorized by the user; name their exact scope.
