# Tasks: GitHub automation

**Input**: [spec.md](spec.md) and [plan.md](plan.md)

## Decisions and design

- [X] T001 Record the Python/platform matrix, stable check names, update schedule,
  grouping, PR limits, and permissions in the feature artifacts.

## US1: Automated tests

- [X] T002 Use standard unittest discovery directly, per owner review; remove
  the custom runner and its wrapper-specific tests.
- [X] T003 Check standard discovery success/failure behavior without maintaining
  regression tests for a removed wrapper.
- [X] T004 Add the three-job macOS/Windows Python boundary-version workflow with immutable action
  pins, public dependency installation, integrity checks, and read-only permissions.
- [X] T005 Validate configuration and run unittest discovery and negative-path
  tests locally, recording exact outcomes in `plan.md`.
- [ ] T006 Observe hosted runs for the current commit and all three combinations;
  record remaining failures or maintainer-approval requirements.

## US2: Dependency updates and documentation

- [X] T007 Add pip and GitHub Actions Dependabot entries with weekly checks, five
  open version PRs per ecosystem, minor/patch groups, and separate major updates.
- [X] T008 Document local test commands, matrix/check names, and the distinction
  between unit tests, real-browser checks, and Dependabot activation.
- [X] T012 Adopt mise for Python version management and define `mise run test`
  as the shared local and CI unittest command; document setup, interpreter
  overrides, and existing virtual-environment handling.
- [ ] T009 Validate configuration locally and observe Dependabot configuration
  acceptance and update activity after it reaches the default branch.
- [X] T010 Review the final diff, check links/whitespace, and recheck constitution
  compliance before committing. Upstream PR preparation and hosted validation
  remain follow-up work.
- [X] T011 Add per-job GitHub step summaries with test outcomes and totals,
  preserving failing test exit codes and full diagnostic logs.

- [X] T013 Consolidate dependency installation and consistency checking into
  `mise run setup`; use it in CI and documentation, with native pip caching.
