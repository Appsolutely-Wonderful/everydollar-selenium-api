# Delivery plan

1. Resolve Selenium 4.55.0 and its dependency graph from public PyPI, retaining
   certifi 2026.11.20. Remove obsolete dependencies and modernize tests that
   access Selenium-private Firefox state or count obsolete post-timeout sleeps.
2. Commit the dependency/test compatibility update separately.
3. Add `scripts.browser_smoke` and focused mocked cleanup/failure tests; expose
   it as `mise run browser-smoke`. Preserve the library constructor and leave
   the bundled Manager responsible for driver selection and download.
4. Update README/development setup guidance and record actual validation.
5. Verify an empty-cache Chrome run without a PATH driver and a cached offline
   run; check exact driver path/version. Run full unit and browser transport
   suites, inspect the diff, and commit the driver setup changes separately.

## Constitution check

No public signature or Firefox default change. Use Selenium and the standard
library only; no shared application environments or private fixtures. The
smoke test uses a local data page and owns/fully quits its session. Ordinary
unit CI remains credential-free and mocked. macOS/Windows remain portable in
source; document live platforms actually tested rather than implying coverage.
