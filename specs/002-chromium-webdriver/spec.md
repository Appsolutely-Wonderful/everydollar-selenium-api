# Feature Specification: Chromium WebDriver

**Delivery branch**: `001-every-dollar-login` (shared PR, separate commits)
**Created**: 2026-12-17
**Status**: Implemented; unit tests and user-run macOS/Chrome public-API login passed.
**Issue**: [Support Chromium WebDriver #9](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/9)
**Pull request**: [#14](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/14), also delivering spec 001.

## Behavior and acceptance

- Preserve `EveryDollarAPI(headless)` and keyword headless calls, with Firefox
  as the default and the required headless argument unchanged.
- Add keyword-only `browser="firefox"` and `browser_binary=None` options.
- `browser="chromium"` constructs Selenium Chrome with ChromeOptions;
  `browser="firefox"` constructs Firefox with Firefox options.
- Both choices support headed/headless operation and an optional browser
  executable path. Drivers remain discoverable through Selenium/PATH.
- Unsupported names raise ValueError before starting a browser. Failed startup
  must preserve the original error without destructor errors.
- Use native paths supplied by callers; do not hard-code macOS/Windows locations.
- Test browser selection/options without browser installations or credentials.
- Document browser/driver prerequisites and separate mocked, local-browser,
  and optional user-run live evidence.

## Boundaries

Keep spec 001's login implementation in its own commit. This spec changes browser
construction only, plus safe cleanup after failed construction. Do not change
transaction methods, dependencies, inspector behavior, or add live CI. The
existing close/destructor window-close semantics remain otherwise unchanged.
Full session cleanup in validation uses driver.quit().

Specs 001 and 002 share PR #14 so the contributor can validate modern login
through the public API using the available macOS/Chrome environment. Neither
native Windows nor Firefox validation is required when unavailable; record gaps.
