# EveryDollar Selenium API Constitution

Version: 1.1.0
Ratified: 2026-12-15
Last amended: 2026-12-15

## I. Preserve existing callers

Preserve existing imports, documented behavior, and method calls unless an
explicitly scoped change requires a breaking contract. Browser expansion must
retain Firefox as the default. Cover affected compatibility behavior with tests.

## II. Keep this project independent

The project must not depend on unrelated applications' packages, environments,
credentials, sessions, or downloaded browsers. Personal orchestration commands
belong outside upstream documentation. Continue using Selenium unless a separate
approved feature explicitly changes the automation technology.

## III. Use the smallest complete design

Prefer existing project patterns, the standard library, and direct Selenium APIs.
Do not add frameworks, abstractions, or dependencies without a demonstrated need.
Preserve the existing source layout unless a scoped feature requires changing it.
Keep runtime code and tests portable across macOS and Windows. Use native path
handling and standard browser discovery; keep executable paths configurable.
Document shell-specific commands separately and distinguish portable design from
platforms actually tested.

## IV. Validate without exposing or modifying account data

Automated tests must not require live credentials or create real transactions.
Mock external browser interactions where appropriate. Never commit credentials,
cookies, or private account data. Keep browser smoke checks separate from account
operations and report their actual environment and coverage.

## V. Maintain traceable specifications

Use `specs/<NNN>-<feature-name>/` with repository-local sequential feature numbers
independent of issue numbers. Link issues by full URL. Keep user needs, observable
requirements, and success criteria in `spec.md`; technical decisions in `plan.md`;
and ordered execution steps in `tasks.md`. Add supporting artifacts only when useful.

Keep artifacts version-controlled and aligned with agreed behavior changes.
Completed tasks must reflect work actually performed. Distinguish mocked tests,
real-browser validation, and unverified behavior. Agent-specific operating
instructions remain separate from this constitution.

## Governance

Plans must explain compliance with these principles before implementation and
recheck it before review. Amend this document explicitly when project principles
change, recording the rationale, version, date, and affected feature artifacts.
This constitution defines project guardrails; it does not install or enable a
particular agent integration or command workflow.

### Amendment 1.1.0 (2026-12-15)

Added explicit macOS/Windows portability guidance so local browser setup does not
become a platform requirement. Applies to the login/inspection and Chromium
feature specifications, their tests, and the development guide. Existing behavior
and dependency choices are unchanged by this principle.
