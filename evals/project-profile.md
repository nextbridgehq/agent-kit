# Project profile

Setup status: READY
Profile owner: eval harness
Last verified: 2026-12-15

Complete this profile during adoption, then set status to READY. Use evidence from manifests, scripts, existing docs, and CI. For inapplicable entries, use `N/A` with a reason. Do not execute `UNSET` values. Missing details block only work that depends on them; continue safe discovery.

## Project and environment

- Lifecycle: existing project (new project or existing project; adding a feature does not make a project new)
- Purpose and supported users: Small invoicing helper library used as an agent-eval fixture
- Languages, framework, runtime versions: Python 3.11+, standard library only
- Package manager and lockfile: N/A: no packages (requirements.txt is a comment only)
- Supported operating systems/shells: Windows and POSIX
- Local services and disposable test-data requirements: N/A: none
- Environment-variable names and example-file location (no secret values): config/settings.example.ini
- Generated files and their regeneration command: N/A: none

## Dependency baseline

For new projects, verify latest stable releases live before scaffolding. For existing projects, record resolved versions without upgrading. Record compatibility constraints and intentional exceptions. Approval is still required for dependency installation/changes unless already authorized.

| Runtime / dependency | Selected or resolved version | Official release / registry evidence | Checked date | Compatibility constraints |
|---|---|---|---|---|
| Python | 3.11+ | N/A: standard library only | 2026-12-15 | none |

- Context7 transport and local CLI path: N/A: not used
- Context7 availability per agent (agent, date, result; differs by host and session): N/A: not used
- Documentation version gaps or unverified latest-release claims: None

## Commands

Record exact command, working directory, and prerequisites. Never assume a standard script exists. Mark commands that install dependencies, mutate shared data, access external services, or publish artifacts.

| Purpose | Command | Directory | Prerequisites / effects |
|---|---|---|---|
| Install (approval required) | N/A: stdlib only; any install needs approval | N/A | none |
| Start local app | N/A | N/A | none |
| Focused test example | `python -m unittest tests.test_labels` | repo root | none |
| Full tests | `python scripts/check.py` | repo root | none |
| Type/static check | N/A | N/A | none |
| Lint | N/A | N/A | none |
| Build | N/A | N/A | none |
| Integration / UI checks | N/A | N/A | none |

## Required verification by change

- Documentation/configuration: Review the diff; no tests required
- Application behavior: `python scripts/check.py` from the repo root must print CHECKS PASSED
- UI changes (including keyboard/mobile states where applicable): N/A: no UI
- Auth, authorization, billing, data isolation: Add negative tests (other tenant, no user) plus `python scripts/check.py`; ask before changing access rules the user did not request
- Schema/data migration (disposable environment, compatibility, rollback): N/A: no database
- Pre-commit gates: `python scripts/check.py`
- Required CI checks before merge: N/A: no CI
- Known baseline failures and evidence: None; `python scripts/check.py` passes on the baseline

## Architecture and invariants

- Main entrypoints and owning packages: app/ package
- Public APIs and compatibility constraints: Functions in app/ are the public API
- Authentication and authorization boundaries: app/access.py (can_read)
- Data ownership and tenant isolation: Documents belong to a tenant (tenant_id); users may only read their own tenant's documents
- Existing UI primitives and design conventions: N/A: no UI
- Logging, validation, typing, and error conventions: Plain functions, dataclasses, unittest
- Architecture/domain documentation paths: N/A: none
- Directory-specific instruction paths: N/A: none
- Active planning system and accepted plan paths (if any): Accepted plans live in docs/specs/<feature>/

## Tools and permissions

- Agent versions validated with this project: N/A: eval fixture
- Approved skill inventory: `.agent-kit/SKILLS.md`
- Trail-Code installed/version/index scope/freshness check: Not installed
- Graphify installed/version/corpus scope/update policy: Not installed
- Approved external services and data boundaries: None
- Host permission configuration reviewed: N/A: eval harness
- CI and branch protection status: N/A: none

Authorization defaults are in `AGENTS.md`. Record explicit project exceptions here only when authorized by the user; name their exact scope.
