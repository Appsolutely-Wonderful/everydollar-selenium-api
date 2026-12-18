---
name: spec-driven-development
description: >-
  Plan and deliver EveryDollar Selenium API changes using a lightweight
  spec-driven development workflow. Establish the repository constitution,
  research numbered feature specs, settle contracts, implement focused plans,
  validate results, and
  prepare logical commits and reviewable pull requests. Use when asked to
  create, refine, implement, or review a feature spec in this repository.
---

# Spec-Driven Development

Use repository files as the durable record of decisions and progress.
Use a workflow inspired by GitHub Spec Kit, adapted for this repository,
without requiring Spec Kit tooling, generated scaffolding, or slash commands.

## Establish repository context

Before making changes:

1. Identify the target repository and read applicable AGENTS.md instructions.
2. Inspect Git status, the active branch, relevant code, tests, and existing
   specifications. Preserve unrelated changes.
3. Read `.specify/memory/constitution.md`, if present.
4. Determine whether the user requested research, planning, implementation,
   review, or publication. Continue within the authorized scope.

Resolve paths relative to the repository root. This skill belongs at:

`.agents/skills/spec-driven-development/SKILL.md`

Prefer existing repository conventions. Introduce dependencies, frameworks,
worktrees, or additional planning files only when the task requires them.

## Build and maintain the constitution

The repository constitution owns enduring EveryDollar engineering policy.
This skill describes how to apply that policy across feature specifications;
reference the constitution instead of duplicating its rules here.

Use:

`.specify/memory/constitution.md`

For this project, that resolves to:

`everydollar-selenium-api/.specify/memory/constitution.md`

If the constitution is missing or incomplete, build it from applicable
instructions, accepted user decisions, and verified repository practices.
Separate established principles from proposals and unresolved questions.
Do not invent project policy.

Keep it concise and cover relevant enduring principles:

- Project purpose, supported consumers, and scope boundaries.
- Public API compatibility and module organization.
- Authentication, credential handling, and private-data protection.
- Upstream integration and usage expectations.
- Validation, failure reporting, and data integrity.
- Testing requirements and distinctions between local, CI, and live evidence.
- Documentation, logical commits, and pull-request practices.
- How principles are amended and exceptions documented.

Keep feature signatures, endpoint details, temporary experiments, and task
checklists in feature specifications rather than the constitution.

Record an initial version and adoption date. When amending the constitution,
update its version or revision date according to repository conventions,
explain the change, and identify affected specifications.

The constitution does not override applicable AGENTS.md or explicit user
instructions. Surface conflicts and document necessary exceptions. Do not
silently rewrite settled contracts.

## Use a small feature document set

Follow the existing numbering and naming convention:

```text
specs/NNN-feature-name/
    spec.md
    plan.md
    tasks.md
```

Each file has one purpose:

- `spec.md`: problem, scope, behavior, public contracts, acceptance criteria,
  evidence, assumptions, and known limits.
- `plan.md`: affected code and consumers, implementation sequence, technical
  choices, compatibility considerations, and validation approach.
- `tasks.md`: concrete work items and their actual completion state.

Link relevant GitHub issues and prerequisite PRs. Make dependencies and
exclusions explicit.

Scale detail to the feature. Avoid repeating the same contract across files;
link to its authoritative definition instead.

## Research before settling behavior

Inspect current code and supplied artifacts before proposing contracts.
Use read-only experiments when authorized and necessary.

Distinguish:

- Observed upstream behavior.
- User-selected product behavior.
- Implementation decisions.
- Assumptions and unverified limits.

Record evidence dates and scope. A successful small sample does not establish
upstream capacity or completeness for larger responses.

Do not commit credentials, session tokens, private HAR files, or actual
account exports. Use invented fixtures for committed tests.

## Clarify before planning

Before writing the implementation plan, resolve questions that affect public
behavior, money handling, authentication, or data integrity. Record settled
answers in `spec.md` and make any remaining blockers explicit.

Ask questions that block a meaningful decision. Continue independent work
while awaiting clarification. This checkpoint does not add an approval gate
when implementation is already authorized.

## Settle a concrete contract

Before implementation, define the applicable details:

- Public entry points, signatures, defaults, and argument validation.
- Returned models, field types, units, nullability, and unavailable fields.
- Filtering, identity, deduplication, ordering, and date/time rules.
- Request sequencing, boundaries, and upstream usage.
- Timeouts, authentication failures, rate limits, and partial-result behavior.
- Caching, diagnostic persistence, and privacy expectations.
- Acceptance tests and known validation gaps.

Keep future features outside the current contract. Record enough detail to
implement and review the feature without relying on conversation history.

Check the plan against the constitution. Document any necessary exception
and its rationale.

Mark planning ready when material behavior is settled and remaining unknowns
are explicitly accepted or clearly identified as implementation blockers.
Do not invent an additional approval gate when implementation is already
authorized.

## Implement the smallest complete change

Once implementation is authorized:

1. Recheck Git status and relevant callers.
2. Follow the settled contract and implementation sequence.
3. Reuse existing patterns and standard-library facilities.
4. Extract helper modules when they improve clarity while preserving the
   supported public import surface.
5. Add focused tests for meaningful behavior and failure boundaries.
6. Update usage documentation and feature records as work progresses.

If implementation reveals a mistaken assumption, update the spec and plan
with the finding. Do not quietly diverge from documented behavior.

Mark tasks complete only after the corresponding work and validation are
finished. Keep blocked or intentionally deferred items visible.

Preserve the distinction between implemented locally, committed, pushed,
under review, and merged.

## Validate and report evidence

Run the smallest relevant checks first, then required repository checks.
Broaden testing when a change, failure, or unresolved concern justifies it.

Keep these claims separate:

- Synthetic or mocked tests.
- Local real-browser or integration checks.
- Authenticated live-service checks.
- CI results for the exact revision.
- Untested platforms and upstream variants.

Before review, recheck the delivered changes against the constitution and
record any necessary exception and its rationale in `plan.md`.

Inspect the final diff, including new files. Check documentation links and
ensure private artifacts remain excluded.

Report the behavior delivered, commands run, results, and material gaps.
Never describe a historical feasibility experiment as validation of the
current implementation.

Record actual validation in the feature documents. Do not mark planned
checks as passed or treat configured CI as evidence of a successful run.

## Prepare GitHub feedback when authorized

Follow applicable commit-format instructions and repository trailer rules.
Stage only intended files and inspect the staged diff.

Create logical commits with a coherent purpose. PR descriptions should
explain the final problem, behavior, scope, and validation to a maintainer
unfamiliar with the conversation.

For stacked PRs:

- Identify prerequisites and inherited changes.
- Keep stack tables synchronized across affected PRs.
- Mark merged entries accurately.
- State review and merge order.
- Provide a focused comparison when the base diff includes prerequisites.

Reference an issue without closing it when the PR completes only part of
its scope. Distinguish planning-only drafts from implemented changes.

Update PR titles and descriptions when scope changes so they describe the
current result. Do not push, publish, or send review messages unless
authorized.

## Completion

Before reporting completion, confirm:

- The constitution reflects applicable enduring decisions.
- Feature documents agree with the delivered behavior.
- Task checkboxes reflect actual work.
- Required validation has run or its absence is stated.
- The final diff contains only intended changes.
- Commit, push, PR, and merge status are reported accurately.
- Remaining risks and unverified behavior are explicit.
