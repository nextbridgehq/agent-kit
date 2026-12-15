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

Local hooks are optional convenience. An agent with filesystem access may modify them, and some commands bypass them. Server-side required checks provide the integration boundary.

## Definition of done

Acceptance is satisfied; required checks passed for the relevant final state; the diff is in scope; material limitations are stated; no unauthorized external action occurred. An unverified implementation can be delivered as unverified, but must not be presented as fully validated.

## Evaluation over time

Use a small fixture suite spanning all routes. Track task correctness, instruction violations, unnecessary tool/agent calls, elapsed time, usage, and human corrections. Re-evaluate when agent/model versions or skill rules change. Strengthen rules to address observed failures; avoid growing the policy with hypothetical exceptions.
