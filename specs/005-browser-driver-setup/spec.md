# Browser driver setup

Status: implemented and locally validated on `004-update-transactions`.
Issue: https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/23

## Problem and scope

Selenium 4.7.2 predates Chrome for Testing driver discovery. The workspace's
Chrome 159 startup failed before authentication without a matching PATH driver.
Use a compatible pinned Selenium release with bundled Selenium Manager rather
than maintaining a second downloader or committing platform binaries.

- Keep the Firefox default and existing browser constructor unchanged.
- Allow normal Selenium Manager first-run provisioning and cache reuse.
- Keep dependency setup and mocked unit tests independent of browser startup.
- Add an explicit local-only smoke command, defaulting to Firefox like the API,
  with explicit Chromium and headed options.
- Verify local rendering, report actual browser/driver versions and driver path,
  fully quit the owned session, and return nonzero on startup/render/cleanup error.
- Preserve useful original error details without retrying or requesting credentials.
- Document network/cache, manual offline drivers, and actual platform evidence.

No live account operations, bundled binaries, new third-party manager, or
browser CI matrix are included. Failed automatic downloads still require network,
proxy, permissions, or platform troubleshooting; do not promise offline first use.

## Evidence

The upstream Dependabot PR #15 proposes Selenium 4.55.0 but fails dependency
resolution with its old urllib3 pin. PRs #16 and #18 update urllib3 and attrs.
Consolidate the compatible resolution here, preserving certifi's existing pin.
Validation results are recorded in [tasks.md](tasks.md).
