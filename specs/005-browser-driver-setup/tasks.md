# Tasks and validation

- [x] Inspect issue #23, dependency pins, browser construction, and Dependabot diffs.
- [x] Resolve/install the complete Selenium 4.55.0 dependency set.
- [x] `python -m pip check`: no broken requirements on local Python 3.14.5.
- [x] Resolve pinned wheels for Python 3.11 and 3.15 (pip dry runs, not runtime tests).
- [x] Adjust legacy Selenium test expectations without changing wait behavior.
- [x] Commit dependencies separately as `8de6203`.
- [x] Add browser smoke task and eight mocked startup/render/cleanup/default tests.
- [x] Verify final uncached and offline cached Chrome startup and driver identity.
- [x] Run final warnings-as-errors unit and local browser transport suites.
- [x] Review implementation and document actual platform coverage.
- [x] Keep driver setup changes in a separate delivery commit.

## Local results

- `.venv/bin/python -W error -m unittest discover -s tests -p 'test*.py' -v`:
  **108 tests passed** on macOS arm64/Python 3.14.5.
- `.venv/bin/python -W error -m scripts.browser_smoke --browser chromium`:
  **passed**, using an empty temporary Selenium cache and a PATH containing no
  manual ChromeDriver. Manager provisioned ChromeDriver **159.0.8154.112** for
  installed Chrome **159.0.8154.113**. The next run with `SE_OFFLINE=true` passed
  using the same path, driver hash, and modification time. Both runs quit cleanly.
- `.venv/bin/python -W error tests/browser_read_transport.py`: **19 GET + 16 PUT
  checks passed**, using that automatically provisioned cached driver and local
  fixtures only. No explicit driver path was supplied.
- `MISE_PYTHON_VERSION=system mise run browser-smoke -- --browser chromium`:
  **passed**, selecting the existing project environment. The installed mise
  2026.4.12 warns that its `system` selector is deprecated. An earlier attempt
  to resolve Python 3.14.5 hit a local mise Git-backend panic before task execution;
  this is distinct from browser setup. Repository task defaults are unchanged.
- Read-only correctness review found no material issue. Final default-alignment
  tests verify Firefox remains the API and smoke default. This machine has no
  Firefox installation; Firefox and Windows live startup are unverified.

The initial smoke experiment exposed the existing API destructor's double-close
behavior. The smoke runner now detaches its owned driver after quit, and tests
cover clean shutdown, quit failure, and preservation of an earlier error. Public
`close()`/destructor behavior and ownership contracts are unchanged.

No EveryDollar requests or account writes were used. First-time provisioning
requires download-service access; cached startup is only demonstrated for the
browser/driver version tested. CI for the eventual pushed head is separate
from these local results.
