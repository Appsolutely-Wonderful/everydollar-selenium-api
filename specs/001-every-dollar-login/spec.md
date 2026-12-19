# Feature Specification: EveryDollar login

**Feature Branch**: `001-every-dollar-login`
**Created**: 2026-12-15
**Status**: Implemented; local validation and user-run macOS/Chrome live login passed.
**Issue**: [Handle Modern Login Screen](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/12)
**Prerequisite**: [PR #13: GitHub automation and contributor baseline](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/13)

## User scenarios and acceptance

### Sign in through separate email and password screens

The existing `login(username, password)` call enters email, activates its form's
primary Continue action, waits for the visible and enabled password field, and
activates that form's primary Sign In action. Hidden password decoys and the
passkey alternative must not receive credentials or clicks.

After credential submission, wait for authenticated application controls.
Dismiss the optional inherited dialog when present and wait for it to disappear.
When the observed Go to Budget recovery page appears after sign-in, navigate
directly to `/app/budget` once, avoiding a button click obstructed by the loading
overlay. Wait for authenticated controls; neither the redirect nor the recovery
page alone proves success. Do not redirect while the sign-in callback is pending.
Preserve an already-selected transactions tab; otherwise
select it and wait for `aria-selected="true"`. Retain the legacy transaction-menu
and Add Transaction readiness markers as a compatibility fallback. Login must
not open a transaction form or create/change transactions.

### Diagnose incomplete login

Missing or unusable fields, submit actions, authenticated controls, or transaction
readiness produce a `TimeoutError` naming the incomplete step. Delayed screen
transitions, stale references, and real clicks intercepted by temporary canvas
or advertisement overlays are retried within bounded waits. Re-locate the target
for every click attempt; persistent interception raises a step-specific timeout.
Do not remove overlays or bypass them with JavaScript clicks.
Credentials and session state must not appear in library diagnostic messages.
A missing optional dialog must not prevent successful login.

## Requirements

- Preserve the public login signature and the baseline Firefox constructor.
- Keep login independent of browser selection, operating-system paths, and shell
  conventions. Add no runtime dependencies or dependency-pin changes.
- Use Selenium visibility/enabled checks and bounded waits rather than sleeps.
  Share one deadline across post-submit dialog/recovery/navigation steps.
- Require authenticated control readiness before printing success; a loading
  screen, document title, or application URL alone does not prove success.
- Use sanitized fixtures and credential-free tests for ordered entry, primary
  actions, delayed/unusable controls, recovery, optional dialogs, stale polling,
  selected/unselected tabs, legacy navigation, and actionable timeout failures.
- Keep existing constructor, transaction, inspector, and CI-runner tests passing.
- Document the implemented flow, local validation, and unverified assumptions.

## Scope and evidence

User-provided HTML/control inventories establish `input#username`,
`input#password`, form-scoped `data-action-button-primary="true"` buttons, and a
transactions button whose generated ID ends in `-tab-transactions`. Screenshots
establish the loading/recovery/budget sequence and an already-open transactions
panel. The tab's `aria-selected` behavior and inherited optional-dialog/legacy
selectors remain live-site assumptions; local fixtures cannot verify the site's
current implementation.

Automated live EveryDollar validation is deferred. No contributor credentials
are required or requested, and a successful real account login is not an
acceptance gate. Local browser tests use sanitized fixtures only. Passkey, SSO,
MFA, CAPTCHA, transaction modernization, and library Chromium support are outside
this feature commit. Spec 002 supplies Chromium selection in a separate commit
in the same PR (#14) so the combined public API can be validated on macOS.
The standalone `scripts.inspect_site` workflow and its portable,
Git-ignored `artifacts/inspect-site/` captures are delivered by prerequisite PR #13.

## Success criteria

- Automated tests exercise the specified transitions, optional controls, and
  failure paths without credentials, account access, or transactions.
- A real available browser checks fixture selectors and the staged login path
  locally; record platform/browser versions and remaining platform gaps.
- Existing tests pass, diagnostics identify failed steps without credentials,
  and documentation distinguishes mocked/local-fixture evidence from live-site
  behavior. One optional user-run macOS/Chrome live login passed; other live
  environments and UI variants remain unverified.
