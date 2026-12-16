# Implementation Plan: GitHub automation

**Branch**: `000-github-automation` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)
**Status**: Implemented locally; hosted validation pending.

## Technical Context

The branch already contains baseline documentation, CODEOWNERS, a PR template,
EditorConfig, six regression tests for existing behavior, and seven tests for a
standalone site inspector. Application code and dependency pins remain unchanged.
No login implementation, library Chromium support, packaging, or release work is
included in this feature.

## Design

- Add `.github/workflows/unit-tests.yml` with three jobs: Windows/Python 3.15,
  macOS/Python 3.11, and macOS/Python 3.15. Failures do not cancel the other jobs;
  newer runs cancel superseded runs for the same PR or branch.
- Run on PRs targeting `main`, pushes to `main`, and manual dispatch. Use normal
  pull-request events, `contents: read`, no repository secrets, and checkout
  without persisted credentials. No live account or browser launch is required.
- Resolve checkout/setup-python release tags to immutable commit SHAs and retain
  version comments so Dependabot can maintain them. Use GitHub-hosted runners.
- Install the current `requirements.txt` pins from public PyPI with pip's
  isolated mode, then run `pip check`. Do not upgrade dependencies as part of CI
  setup or inherit a developer's private package-index configuration.
- Invoke `python -W error -m unittest discover -s tests -p "test*.py" -v`.
  Use standard unittest discovery directly, including its exit behavior, rather
  than maintaining a custom runner and tests for that wrapper.
- Add `.github/dependabot.yml` for pip and GitHub Actions at the repository root.
  Check weekly, limit version-update PRs to five per ecosystem, group minor/patch
  updates, and keep major updates separate. Do not configure auto-merge.
- Enable setup-python pip caching keyed by platform, Python version, and
  `requirements.txt` content. Dependencies are still installed and checked.
- Defer browser integration implementation until browser support lands. Plan four
  manual jobs: Windows/macOS × Firefox/Chromium on the highest supported Python,
  using local fixtures. Defer automated live-site tests; require no credentials.

## Files

- `.github/workflows/unit-tests.yml`
- `.github/dependabot.yml`
- `docs/DEVELOPMENT.md` and `README.md`
- `specs/000-github-automation/{spec,plan,tasks}.md`

## Validation

Run standard unittest discovery and `pip check` locally. Validate the workflow with
`actionlint`, parse configuration, and check dependency-update settings against
GitHub's documented schema. Inspect the staged diff and check whitespace and
local documentation links. Resolve action pins against their actual release refs.

Hosted validation must identify the exact commit and all three platform/version
results. A local passing Python version is not proof that the whole matrix passes.
Fork PR workflows may require maintainer approval. Dependabot configuration must
reach the default branch before its scheduled update behavior can be established.
Record these as pending when they cannot yet be observed, rather than marking
the corresponding success criteria complete.

## Constitution Check

Preserve public API behavior and existing pins; add no third-party test framework,
runtime dependency, credential, browser requirement, or release machinery.
Keep actual validation evidence distinct from planned hosted checks.

## Initial local validation evidence (before owner review)

- Per-job `GITHUB_STEP_SUMMARY` output includes platform, Python version, test
  outcome, and the unittest result/count. Local workflow-command fixtures
  verified passing, failing, and empty suites retain exit codes 0, 1, and 2
  and each produces a summary. Full diagnostics remain in the test-step log.
- `python -W error -m scripts.run_unit_tests`: 17 tests passed on macOS
  with CPython 3.14.5; passing, failing, empty, and import-error fixture paths
  are covered. Earlier local runs also passed all 17 tests on 3.12.12 and 3.13.9.
- `python -m pip check`: no broken requirements found.
- `actionlint`: passed for the final three-job workflow.
- YAML assertions checked the three matrix entries, caching, cancellation,
  permissions, and both weekly Dependabot groups/limits.
- `git diff --check`: passed. Production source and dependency pins are unchanged.

Hosted Windows/macOS boundary-version results, a deliberately failing hosted
check, and actual Dependabot activity remain pending. No browser integration
or automated live EveryDollar validation was implemented.

## Owner review: standard unittest discovery

Removed the custom test runner and its four wrapper tests in response to
[review thread 4939325645](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/13#discussion_r4939325645).
CI and local commands now invoke unittest discovery directly. Earlier counts
and empty-suite checks above describe the superseded implementation; standard
unittest exit behavior applies going forward.

Review validation on macOS/CPython 3.14.5: standard discovery passed all 13
remaining tests. Temporary failing/import-error fixtures returned exit 1; an
empty suite returned unittest's exit 5 on this Python version. `actionlint` and
`git diff --check` passed.
