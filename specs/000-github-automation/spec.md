# Feature Specification: GitHub automation

**Feature Branch**: `000-github-automation`
**Created**: 2026-12-15
**Status**: Implemented locally; hosted validation pending.
**Input**: Establish automated unit-test validation and dependency maintenance for an open-source Python project supporting macOS and Windows.

## User Scenarios & Testing

### User Story 1 - Validate contributions automatically (Priority: P1)

As a maintainer, I want each proposed change checked automatically so regressions
are visible before I merge it, including contributions from forks.

**Independent Test**: Open a test pull request and verify that the automated
suite runs without credentials, account access, or browser installation.

**Acceptance Scenarios**:

1. **Given** a pull request targeting the default branch, **When** its code changes,
   **Then** automated tests run and report their result on the proposed revision.
2. **Given** a supported Python/platform combination, **When** tests pass locally,
   **Then** the same documented test command is used in automation.
3. **Given** a deliberately failing test, **When** automation runs, **Then** the
   corresponding check fails and preserves the unittest diagnostics.
4. **Given** a contributor's fork, **When** its tests run, **Then** no repository
   secrets or write permissions are required.

### User Story 2 - Maintain dependencies (Priority: P2)

As a maintainer, I want update proposals for Python dependencies and workflow
actions so I can review compatibility through the same pull-request checks.

**Independent Test**: Validate the update configuration and confirm an eligible
dependency update produces a pull request whose test checks run normally.

**Acceptance Scenarios**:

1. **Given** an available update to a dependency declared in `requirements.txt`,
   **When** the scheduled check runs, **Then** an update can be proposed for review.
2. **Given** an available update to a workflow action, **When** its scheduled check
   runs, **Then** that update can also be proposed for review.
3. **Given** an update pull request, **When** tests fail, **Then** the failure is
   visible and the update is not automatically merged.

## Requirements

- **FR-001**: Run the credential-free automated test suite for pull requests,
  updates to the default branch, and manually requested validation.
- **FR-002**: Include both macOS and Windows in the platform matrix. Select and
  document the supported Python versions before finalizing the matrix.
- **FR-003**: Install dependencies from checked-in declarations using public
  package sources; do not require a developer's corporate package-index settings.
- **FR-004**: Test discovery must exclude the root live `test.py` example and must
  not log into EveryDollar or create transactions.
- **FR-005**: Use standard unittest discovery, propagate test failures and import
  errors, and preserve diagnostic output. Empty discovery uses unittest's
  standard exit behavior rather than a custom guard.
- **FR-006**: Pull-request validation must work for forks with minimal read-only
  repository permissions and without exposing secrets to contributed code.
- **FR-007**: Configure Dependabot checks for Python requirements and GitHub Actions
  updates, initially on a weekly schedule, with a bounded number of open proposals.
- **FR-008**: Dependency updates must run the normal tests and require review;
  automatic merging and releases are outside this feature.
- **FR-009**: Validate workflow and update configuration, and document the check
  names maintainers can select for branch protection. Repository protection
  settings are a separate maintainer-controlled operation.
- **FR-010**: Cache dependencies only with keys that account for the platform,
  Python version, and dependency declarations if caching is introduced.
- **FR-011**: Provide checked-in mise tasks for dependency setup and unittest
  discovery, and use the same setup/test commands and interpreter selection in CI.

## Success Criteria

- **SC-001**: A current-revision pull request has passing checks on the selected
  macOS/Windows and Python matrix, with test counts visible in run evidence.
- **SC-002**: A deliberate regression fails the checks on the affected combination.
- **SC-003**: Tests run without an installed browser or live account credentials.
- **SC-004**: Dependency update configuration is accepted, and actual update
  pull requests receive the normal validation checks when updates are available.
- **SC-005**: The development guide documents how to reproduce the checks locally
  and distinguishes unit results from opt-in real-browser/live-site validation.

## Agreed Decisions

- Routine unit CI uses three jobs: Windows with CPython 3.15, and macOS with
  CPython 3.11 and 3.15. Intermediate Python versions are outside routine CI.
  This adds no runtime version check or packaging metadata.
- Cancel superseded workflow runs. Cache the mise-managed Python installation
  and pip downloads separately, with each cache key including platform, Python
  version, and requirements content.
- Use mise as the documented local tool and task runner. `mise run test` runs
  standard unittest discovery; mise manages Python 3.15 by default and the
  project-local `.venv`. `mise run setup` installs pinned dependencies from public
  PyPI using pip isolated mode, then checks dependency consistency.
- Future browser integration uses four jobs: Windows/macOS with Firefox/Chromium,
  all on the highest supported Python version (currently 3.15). Start with manual
  dispatch and local fixtures; implementation follows browser support.
- Automated live EveryDollar validation is deferred. Contributor credentials
  are not required or requested.
- Stable check names are `Unit tests (<runner>, Python <version>)`, using
  `macos-latest` and `windows-latest` as the runner labels.
- Dependabot checks weekly for both ecosystems, allows up to five open version
  update PRs per ecosystem, groups minor/patch updates within each ecosystem,
  and leaves major updates separate. Updates do not auto-merge.
- Default-branch and PR validation target `main`; manual dispatch is available.
  Use ordinary pull-request events and minimal read-only repository permissions.
- Existing branch-protection settings remain maintainer-controlled. No additional
  upstream-required checks have been established by this implementation.

## Scope and Relationships

This reserved `000` feature covers repository-wide automation. It does not add packaging,
public publishing, release automation, live account tests, or automatic merging.
License adoption, security contact policy, and enforcement of repository settings
remain maintainer decisions. Hosted validation and actual Dependabot activity
must be recorded separately from local checks of their configuration.
