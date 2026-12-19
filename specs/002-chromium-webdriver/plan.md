# Implementation Plan: Chromium WebDriver

## Design

Select Firefox/Options or Chrome/ChromeOptions inside the existing constructor.
Apply headless and optional binary location to the selected options once.
Initialize driver to None so invalid options or failed startup do not cause
secondary destructor errors. Keep login and transactions unchanged.

## Delivery

PR #14 contains two logical implementation commits: spec 001 login, then spec
002 browser selection. Both inherit spec 000 from PR #13. Keep the Soft-Stack
tables in both descriptions aligned with the combined scope.

## Validation

Run focused constructor tests, then the full warnings-as-errors unittest suite.
Use the existing ignored artifacts.validate_login helper with the public
EveryDollarAPI constructor instead of injecting a driver into a subclass.
The helper prompts locally and quits the driver in finally on success/failure.
Do not commit credentials, account captures, or the ignored validation helper.

## Evidence

The previous user-run Chrome 159.0.8154.108 login passed through an injected
Chrome driver. It establishes login evidence only; the public-constructor
repeat result is recorded below.
Native Windows and Firefox are unavailable and remain unverified.

## Local validation: 2026-12-17

`.venv/bin/python -W error -m unittest discover -s tests -v` passed all 37
tests on macOS/CPython 3.14.5. Constructor tests cover both browsers, both
headless modes, optional binary paths, unsupported names, and startup failures.
The first run exposed a test assumption about unset Firefox binary locations;
tests now inspect capabilities and close Selenium 4.7.2's test-created binary
log handles. No dependency changes were required.

The helper's --help command and mocked success/failure runs passed, including
public constructor arguments and driver.quit cleanup. An AST comparison confirms
only __init__ and __del__ changed relative to the login-only commit; login and
transaction methods are identical. Whitespace checks passed. No live account
was used for these checks; the subsequent user-run live result is below.

## User-run public-API live result: 2026-12-17

The user reran `.venv/bin/python -m artifacts.validate_login` on macOS with
Chrome 159.0.8154.108, the installed Chrome executable, and a local driver
directory. The helper now constructs EveryDollarAPI(headless=False,
browser="chromium", browser_binary=...) directly; no driver-injecting subclass
is used. The user reported success and supplied output showing
`Successfully logged in` followed by the transaction-panel inspection prompt.
This validates specs 001 and 002 together through the public API in that session.
No credentials or private account contents are recorded here.

The exact ChromeDriver version was not reported. Native Windows, Firefox,
headless live login, and other live UI variants remain unverified. Automated
live account CI remains deferred.
