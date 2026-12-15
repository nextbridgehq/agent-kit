# Detailed workflow

Read only the relevant section. The root policy defines authority and permissions.

## Lean change

1. Establish desired behavior and the narrow scope.
2. Locate the responsible layer and a nearby working pattern.
3. Choose the smallest useful proof; record a baseline when needed.
4. Implement the complete requested outcome.
5. Run focused proof and required project gates; inspect the diff.
6. Report results and stop. Do not invent a planning artifact for a trivial task.

## Diagnosis

1. Capture the actual error, trigger, environment, and expected behavior.
2. Reproduce economically; if not reproducible, state the strongest evidence and uncertainty.
3. Trace inputs and state through the owning layers. Separate observations from hypotheses.
4. Test the most plausible hypothesis with a narrow experiment.
5. Fix the mechanism, add meaningful regression proof, and check adjacent behavior.
6. If experiments contradict the theory, revisit it. Avoid repeated speculative patches.

Use `systematic-debugging` when approved and available; combine with a narrow patch discipline. Multiple overlapping debugging skills are unnecessary.

## Full feature or sensitive change

1. Identify observable acceptance, non-goals, dependencies, and compatibility requirements.
2. Inspect existing architecture before selecting a design. Ask about unresolved consequential choices; continue independent work.
3. Reuse an existing accepted spec/plan. Otherwise record a concise plan where the project already keeps plans.
4. Identify affected interfaces, data lifecycle, failure paths, security boundaries, and verification.
5. Implement in coherent increments. Keep intermediate states understandable and runnable.
6. Review the final diff against acceptance and risks. An independent reviewer is useful for high-risk work when available and authorized; otherwise disclose self-review.
7. Run required gates. Report blocked checks, migration needs, and rollout limitations accurately.

Use Superpowers brainstorming/planning procedures where they add value. Project policy explicitly removes repeated design approval gates for already specified work and prohibits automatic commits. If Spec Kit already owns the artifacts, continue that workflow rather than generating parallel specs/tasks.

## Refactor

Define the behavior-preservation boundary. Establish proof before editing. Inspect callers and consumers, including configuration and asynchronous boundaries. Change one ownership boundary at a time, keeping feature changes separate. Repeat the relevant proof after edits.

## Delegation

Use only when allowed by the host/user and when independent tasks warrant it. Give each worker: objective, owned files/responsibility, acceptance, constraints, relevant paths, and required proof. Tell workers they share the repository and must preserve others' edits. Request concise findings/diffs, not repeated full repository summaries. The main agent owns integration and verification. Stop at the host's concurrency limit.

## Review-only work

Stay read-only unless fixes are requested. Prioritize reproducible defects and material risks. Provide location, trigger, consequence, evidence, and a suggested remedy. Distinguish accepted risks from new defects and test failures from unverified hypotheses.

## Handoff for unfinished work

Record only when a handoff is needed, using the project's existing task location:

- Objective and acceptance
- Current checkout/revision and relevant uncommitted changes
- Decisions and active permissions
- Changed files and remaining work
- Commands run, outcomes, and environment limitations
- Next concrete action

Do not copy secrets, full logs, or entire files. Re-check state on resume; prior summaries are context, not fresh verification.
