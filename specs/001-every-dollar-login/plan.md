# Implementation Plan: EveryDollar login

**Branch**: `001-every-dollar-login`
**Spec**: [spec.md](spec.md)
**Status**: Implemented; local tests and user-run macOS/Chrome live login passed.

## Baseline and branch scope

Build on `000-github-automation` / upstream PR #13 as PR 2 of N (total TBD).
Deliver specs 001 and 002 together in PR #14, with separate implementation
commits so the user can validate login through the public Chromium constructor.
Keep this feature's commit limited to login code, sanitized fixtures, focused tests,
its specification, and relevant documentation. Do not duplicate the baseline
inspector, change dependency pins, or introduce library Chromium support.

## Design

1. Navigate to the existing login entry URL.
2. Wait for a visible/enabled `username` field, clear it, enter the email, and
   click the primary action in its containing form.
3. Re-locate and wait for a visible/enabled `password` field, clear it, enter the
   password, and click that form's primary action.
4. Start one bounded deadline for post-submit navigation. Find a usable optional
   dialog-close action, Go to Budget recovery action, transactions tab, legacy
   Add Transaction marker, or legacy transactions menu.
5. Close the optional dialog and wait for its disappearance. When Go to Budget
   appears after sign-in, navigate directly to the known `/app/budget` URL once
   and continue polling for authenticated controls under the same deadline.
   Avoid clicking the recovery button: the user's macOS/Chrome run reached it
   but failed because a canvas overlay intercepted the click. Do not redirect
   before the post-login recovery state or repeatedly reload a failing page.
6. Preserve an already-selected transactions tab; otherwise click it and wait
   for selected state. For the legacy UI, preserve an open panel or open it and
   wait for Add Transaction without opening the form.
7. Report success only after readiness. Translate Selenium timeouts into step
   descriptions that contain no credential values.

Use real Selenium wait conditions and retry stale references during polling.
Perform login clicks inside the wait predicate, re-locating on every attempt and
retrying `ElementClickInterceptedException` until the existing deadline. This
covers primary submit buttons, the optional dialog, and transaction navigation.
Persistent overlays time out with step context; do not remove canvas elements
or issue JavaScript clicks.
Leave transaction methods and their shared wait helper unchanged. Preserve the
public login signature and existing Firefox constructor.

## Validation

Run `mise run setup` and `mise run test` from the repository root. Mise selects
the project virtual environment. Login tests use a staged fake driver with real
Selenium wait predicates. Check actual selectors and navigation with a locally
available browser against sanitized fixtures, never the live account website.
Record exact outcomes and environment versions below after execution.

Inspect the final diff, documentation links, dependency pins, and unchanged
constructor/transaction behavior. Keep live-site assumptions visible: the
transactions ID suffix is observed, but its selection-state attribute and the
inherited optional dialog/legacy markers have not been verified on the live site.
No live login runner, account credentials, or transaction creation is required.

## Validation record

The records below describe validation before spec 000 adopted mise and removed
its four custom-runner tests. The latest rebase validation is recorded at the end.

- `python -W error -m scripts.run_unit_tests`: all 34 tests passed, including
  17 focused modern-login cases, with warnings treated as errors.
- A headless Chrome fixture check exercised the inherited login implementation
  through the real email/password forms, optional dialog, Go to Budget recovery,
  and both initially selected/unselected transaction tabs. Both cases passed;
  the driver was quit in `finally`. Only temporary local fixture pages and dummy
  credentials were used. The first attempt exposed a quoting error in the
  temporary recovery HTML; correcting that harness required no library change.
- Environment: macOS 26.7.3, CPython 3.14.5, Selenium 4.7.2,
  Chrome/ChromeDriver 159.0.8154.59.
- Code review found no material defects. Constructor and transaction regression
  tests pass; requirements, workflows, and inspector files match the baseline.
- `git diff --check` and local documentation-link checks passed.

These earlier fixture checks did not establish live-site compatibility. Native
Windows/Firefox execution remains unverified. Automated live-site CI is deferred;
the subsequent optional user-run live result is recorded below.

## User-provided live evidence and recovery update

The user's optional macOS/Chrome 159.0.8154.59 check reached the post-login
recovery button, but a canvas intercepted its click and login did not report
success. This confirms progress through credential submission, not completed
login. Recovery now navigates directly to `/app/budget` after that page appears;
updated unit and local fixture evidence is recorded after validation below.
The subsequent user-run check below verified the updated live navigation.

Local Chrome verification of the updated flow passed using temporary sanitized
email/password/recovery/budget pages. Real canvas overlays temporarily covered
both primary submit actions and the transactions tab: three intercepted clicks
were retried successfully. The recovery button remained permanently covered;
login instead requested the budget URL exactly once and waited for the selected
tab. Browser cleanup completed. This check used no live account or website.

After the direct-navigation and overlay changes,
`python -W error -m scripts.run_unit_tests` passed all 38 tests (21 focused login
cases). Coverage includes transient/persistent interception at each login click,
no early/repeated budget navigation, and a still-failing budget route.
The ignored Chrome validation helper's version output, inspection prompts, and
success/failure cleanup were checked with mocks; its `--help` command passed.

## User-run live result: 2026-12-16

The user ran the ignored local Chrome validation helper on macOS with Chrome
159.0.8154.108. The library printed `Successfully logged in`, and the user
confirmed that it logged in and went straight to the budget screen. This verifies
the updated login and budget navigation in that session. No credentials or
private account data are included in this record.

Native Windows/Firefox, legacy UI paths, and every possible advertisement or
optional-dialog variant remain unverified live. The exact driver version was
not reported for this run. Automated live account CI remains deferred.

## Rebase onto the reviewed automation baseline: 2026-12-16

Rebased onto spec 000 at `430b1cf`, which supplies mise setup/testing and removes
the old runner's four wrapper tests. `mise run test` passed all 34 remaining
tests, including the same 21 login cases, on macOS/CPython 3.14.5 using the
temporary mise installation and version override. Actionlint, documentation
links, and whitespace checks passed. Login source and login fixtures/tests are
identical to the previously live-validated implementation. No additional live
account check was needed for this baseline/documentation-only rebase.

## Combined PR validation

Spec [002-chromium-webdriver](../002-chromium-webdriver/spec.md) adds public
browser selection in a separate commit in the same PR. The earlier successful
Chrome live run used an injected driver; a repeat through the public constructor
is pending and will be recorded in spec 002. Login remains browser-independent.

## CI wait timing correction: 2026-12-18

PR #14's macOS jobs exposed scheduler-sensitive test deadlines: staged login
tests allowed only 5 milliseconds with 1-millisecond polling. These failures
also occurred before the rebase onto upstream main.

All login-test waits now use `tests/wait_helpers.py` and Selenium's real
`WebDriverWait.until`. The shared `WaitUntil` maximum is configurable through
`timeout_ms`, defaulting to 1000 milliseconds, with 10-millisecond polling.
Successful conditions return immediately. Production login retains its existing
30-second maximum and error handling. Other test modules use immediate mocks
and need no rendering waits.

The full suite passed all 41 tests using
`.venv/bin/python -W error -m unittest discover -s tests -p 'test*.py' -v`
on macOS/Python 3.14.5. Coverage includes delayed controls with simulated
20-millisecond sleep scheduling, intercepted clicks, default/custom millisecond
deadlines, immediate success, ignored transient exceptions, and timeouts.
This is local mocked-test evidence; hosted CI and live login were not rerun.
