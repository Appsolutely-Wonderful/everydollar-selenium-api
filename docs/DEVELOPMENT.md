# Development

These instructions assume an existing checkout. Run commands from this
repository's root. For forking, branches, and pull requests, see
[CONTRIBUTING.md](../CONTRIBUTING.md).

## Prepare a Python environment

Install [mise](https://mise.jdx.dev/installing-mise.html), then run these
commands from the repository root. `mise run` selects the project's Python and
virtual environment without requiring shell activation. These commands work in
macOS/Linux shells and Windows PowerShell. Tool versions, environment
selection, and project tasks live in
[`mise.toml`](../mise.toml).

```bash
mise trust
mise run setup
```

`mise trust` approves this repository's mise configuration and is normally a
one-time step for each checkout. `mise run setup` installs the pinned
requirements from public PyPI with pip's isolated mode, then checks them with
`pip check`. Use it locally and in CI before running tests. The setup task does
not run the tests; run `mise run test` separately.

The checked-in `mise.toml` selects Python 3.15 by default and configures the
project-local `.venv`, which is ignored by Git. Setting `MISE_PYTHON_VERSION`
selects the Python version used by project tasks and `mise exec` for that
command. Do not share an environment with another project.

Check the interpreter selected for this project with:

```bash
mise exec -- python --version
```
An existing `.venv` is preserved and may still use a different Python version.
If it does not match the selected mise interpreter, move it aside or recreate
it deliberately before running `mise run setup`. Mise does not upgrade or
rebuild an existing virtual environment automatically. Do not delete an
existing environment without first checking whether it contains work you need.

To select another configured Python version for one command, use
`MISE_PYTHON_VERSION=3.11 mise run test` in macOS/Linux shells. In PowerShell,
use `$env:MISE_PYTHON_VERSION = "3.11"; mise run test`, then clear the override
with `Remove-Item Env:MISE_PYTHON_VERSION`. Changing this override does not
recreate an existing `.venv`; check its interpreter before relying on the
selected version.

Use the checked-in dependency pins when establishing a baseline. The current
dependency set uses Selenium 4.7.2. Treat local validation evidence as distinct
from a declaration of a supported Python version range or current-browser
compatibility. The baseline library currently starts Firefox only; the standalone
inspection command can select Firefox or Chromium.

## Run automated tests

```bash
mise run test
```

The tests mock browser interactions and require no installed browser, driver,
network connection, or EveryDollar credentials after dependencies are installed.
The task runs `python -W error -m unittest discover -s tests -p "test*.py" -v`.
Standard unittest discovery selects `tests/test*.py`, reports the test count,
and exits nonzero for failed tests or import errors. Run it from this
repository's root. Empty discovery follows the standard unittest exit behavior;
there is no custom test runner or empty-suite guard.

For tests that wait for controls or rendering, use the shared
`tests/wait_helpers.py` helper: `WaitUntil(driver).until(condition)`.
Its `timeout_ms` parameter defaults to 1000 milliseconds, polling every
10 milliseconds and returning as soon as the condition succeeds. Override the
maximum when needed; avoid deadlines shorter than normal CI scheduling delays.
Login tests use it for every Selenium wait; immediate mock assertions need no wait.

Baseline tests cover existing Firefox constructor calls in both display modes
and expense/income transaction form interactions. Keep those tests passing when
adding browser support; add tests for new behavior before implementing it.

The root `test.py` is a manual example, not an automated test. It imports local
credentials, logs into EveryDollar, and creates two real transactions. Do not
run it to check whether the automated suite passes.

## GitHub validation and dependency updates

The [unit-test workflow](../.github/workflows/unit-tests.yml) runs for pull
requests targeting `main`, pushes to `main`, and manual dispatch. It covers
three combinations: Windows with CPython 3.15, and macOS with CPython 3.11
and 3.15. Intermediate Python versions are outside routine CI. The project has
no packaging metadata declaring a minimum Python version. Superseded runs are
cancelled; pip downloads are cached by platform, Python version, and requirements.

Each job checks out the proposed revision with read-only repository permissions
and no persisted credentials, installs the checked-in dependency pins from
public PyPI, runs `python -m pip check`, and invokes the same standard unittest
discovery command as `mise run test`.
Each test job adds its outcome and test totals to the GitHub Actions summary,
including when tests fail. Individual test results and failure details remain
in the test-step log.
No credentials, live-site checks, driver installation, or browser launch are
part of unit CI. Future browser integration will start as four manually dispatched
jobs: Windows/macOS × Firefox/Chromium, using local fixtures and the highest
supported Python version (currently 3.15). Implementation follows browser support.
Automated live EveryDollar validation is deferred; no contributor credentials
are required or requested.

Job/check names are configured as `Unit tests (<runner>, Python <version>)`,
for example `Unit tests (windows-latest, Python 3.15)`. Maintainers can require
the three matrix checks after observing their actual run results. Repository
branch-protection settings are not changed by the workflow. Fork contributions
may need a maintainer to approve the first workflow run.

The [Dependabot configuration](../.github/dependabot.yml) checks Python
requirements and GitHub Actions every Monday at 09:00 UTC. Each ecosystem is
limited to five open version-update PRs. Minor/patch changes are grouped within
their ecosystem; major updates stay separate. Update PRs run the usual tests
and are not automatically merged. GitHub security-update limits and behavior
are separate from the configured version-update PR limits.

Dependabot configuration must reach the default branch before its update
activity can be verified. Local test results and configuration linting do not
establish that the hosted matrix or scheduled dependency updates have run.

## Check real browser startup separately

`EveryDollarAPI(headless, *, browser="firefox", browser_binary=None)` supports
Firefox/geckodriver (the default) and Chrome/Chromium/chromedriver. The standalone
inspection command supports the same browser choices. Install the selected
browser and provide its compatible driver.

The project pins Selenium 4.7.2. If Selenium cannot find or manage a compatible
driver for the installed browser, install the matching driver yourself and make
it available on `PATH`. Confirm the browser and driver versions before testing;
browser auto-updates can make an existing driver incompatible. A supplied
`browser_binary` selects the browser executable and does not set the driver path.

For a library browser smoke check:

1. Record the operating system, Python, Selenium, browser, and driver versions.
2. Construct `EveryDollarAPI(headless=True, browser="chromium")` (or
   `browser="firefox"`) and load a harmless local or
   `data:` page, checking that the expected content loads.
3. Repeat with `headless=False` where a display is available.
4. Verify that the selected browser and its driver are discoverable.
5. Ensure the WebDriver session is terminated, including when the check fails.
6. Record results separately from mocked tests and identify unavailable combinations.

No account login or transaction creation is needed. The existing cleanup code
calls `driver.close()`, which closes a window rather than guaranteeing complete
session termination; smoke-check teardown must account for that limitation.

Existing positional and keyword `headless` calls continue to select Firefox.
`browser_binary` accepts the native executable path on macOS or Windows; no
operating-system-specific path is embedded in the library. Unknown browser
names fail before a driver starts. Login and transaction methods are unchanged
by browser selection.

## Modern login behavior and validation

`EveryDollarAPI.login(username, password)` follows the email/Continue and
password/Sign In screens. It handles an optional post-login dialog and the
observed Go to Budget recovery page by navigating directly to `/app/budget`,
then waits for the transactions tab to be
selected. An already-selected tab stays open; legacy panel readiness remains a
fallback. The method does not open or submit a transaction form during login.
Login clicks retry temporary canvas/advertisement interception within bounded
waits, re-locating the control each time. Missing controls, persistent overlays,
or incomplete navigation raise a step-specific `TimeoutError`.

Login tests use sanitized fixtures and a staged fake driver, without account
access. Local browser fixture checks are recorded in
[spec 001's validation record](../specs/001-every-dollar-login/plan.md#validation-record).
The current site's tab selection attributes and inherited optional-dialog/legacy
selectors remain unverified assumptions. Automated live account testing is
deferred; contributor credentials are not required or requested. Passkey, SSO,
MFA, and CAPTCHA flows are outside this implementation. Transaction form
selectors may need independent updates even when login succeeds.

## Inspect the live login and budget controls

Use the developer inspection script when EveryDollar changes its sign-in flow
or page controls. It opens a visible browser and leaves sign-in to you, so enter
your email and password directly in the browser. Continue through the sign-in
screen and select **Go to Budget** if offered. Press Enter in the terminal to
print and save the controls visible at each step; enter `q` to close the browser.

Each capture is saved as a UTF-8 JSON file under `artifacts/inspect-site/`,
relative to this repository, with a UTC timestamp and unique suffix in its name.
The terminal prints the absolute file path. Captures do not overwrite earlier
files, so you can reference separate email, password, recovery, and budget-page
captures in an LLM conversation. This directory is created on the first capture
and is Git-ignored. Commit only deliberately sanitized fixtures under
`tests/fixtures/`, not these local diagnostic captures.
Paths are built relative to the script's repository with `pathlib`, using native
separators on macOS and Windows. Filenames omit colons and other Windows-reserved
characters; the same command options work on both platforms.

The primary commands use Selenium's browser and driver discovery. The inspector
can choose either browser without relying on the library constructor. Run the
appropriate single-line command from the repository root:

macOS/Linux shell:

```bash
mise exec -- python -m scripts.inspect_site --browser chromium
```

Windows PowerShell:

```powershell
mise exec -- python -m scripts.inspect_site --browser chromium
```

For Firefox, use `--browser firefox` (also the default). The script does not
install drivers itself or save browser configuration; Selenium may attempt its
normal driver discovery/download when no installed driver is available.

If the browser executable or driver is outside normal discovery locations,
provide the native browser executable with `--browser-binary` and the directory
containing the driver with `--driver-dir`. The driver directory must contain
the matching executable (for example, `chromedriver` or `geckodriver` on
macOS/Linux, and `chromedriver.exe` or `geckodriver.exe` on Windows). Quote
paths that contain spaces. These optional arguments can be combined; each
example is a single command line:

macOS/Linux shell:

```bash
mise exec -- python -m scripts.inspect_site --browser chromium --browser-binary "/path/to/Chrome executable" --driver-dir "/path/to/driver directory"
```

Windows PowerShell:

```powershell
mise exec -- python -m scripts.inspect_site --browser chromium --browser-binary "C:\Program Files\Google\Chrome\Application\chrome.exe" --driver-dir "C:\Tools\ChromeDriver"
```

Output contains visible control attributes such as tag, role, test ID, and
accessibility state. It omits input values, page HTML, scripts, storage, and
URLs. UUID and URN payloads in IDs are redacted. By default it also omits button
and link text because that can include private budget or transaction details.
Use `--include-text` only when needed, and review the output before sharing it;
visible text and accessibility labels may contain personal or financial data.
The saved JSON contains the same data as the terminal output, including text
when `--include-text` is enabled. Git ignore prevents accidental tracking; review
captures before sharing them and remove local files when they are no longer needed.
The inspector currently captures the main document; controls inside iframes or
shadow roots require additional inspection. The same workflow can support login,
transaction listing, and transaction-editing maintenance without performing any
account actions automatically.

## Packaging status

This repository currently has no `pyproject.toml` or `setup.py`. Import
`EveryDollarAPI` from `everydollar_api.py` while running from the checkout root.
`pip install .`, editable installs, wheel builds, and a console command are not
supported yet.

Source packaging and the CLI are planned in
[issue #11](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/11).
Add and validate installation/build commands when that packaging exists.

## Read-transactions validation

Spec 003 adds `get_transactions` while preserving the login and UI-based add
methods. Its implementation lives in `_transactions.py`; the public method and
read model imports remain in `everydollar_api.py`. No extra dependency is needed.

Run the synthetic read tests, then the full suite:

```sh
python -W error -m unittest discover -s tests -p 'test_read_transactions.py' -v
mise run test
```

The fixtures are invented in the test module. Coverage includes monthly/YTD
bounds, status lifecycle and full splits, all four independent enrichment-flag
combinations (zero detail/accounts GETs by default), authoritative opt-in details,
Pending UTC dates, account joins, duplicates, safe failures, timeout restoration,
and atomic diagnostic captures. Generated 1,000/5,000/10,000-row months validate
client behavior only. Never copy actual HARs, account responses, session cookies,
or CSRF tokens into test fixtures.

Every transaction read requires the current EveryDollar page's `window._CSRF`
value. The browser transport attaches it in memory as `X-CSRF-TOKEN` to each
same-origin GET. Do not log or persist the token; read failures before a request
also occur when the authenticated page does not expose a valid token.

Response captures under `artifacts/transactions/` contain private financial data.
They are ignored, opt-in, and never read as a cache. Incomplete runs lack the
`COMPLETE` marker. The browser continues to honor upstream cache headers.

A live Chrome smoke test of the initial implementation returned 110 December
rows using 109 GETs with both enrichments active. Both enrichments are now
independent opt-ins: include_details=False and include_accounts=False by default.
Default reads retain monthly data and IDs; names stay None and monthly null
descriptions stay None. Pending descriptions are provided directly. A subsequent
live smoke test confirmed the same 110 rows with just 2 GETs under these defaults,
with account IDs preserved and all four Pending descriptions available.
Native Windows/Firefox and live expired-session handling remain unverified;
credential-free unit tests do not establish those platform or upstream guarantees.

For an opt-in real-browser transport check using only a temporary local HTTP
server, run from the repository root:

```sh
python -W error tests/browser_read_transport.py \
  --browser-binary /path/to/chrome --driver /path/to/chromedriver
```

Both executable arguments may be omitted when Selenium can discover them. This
opens an isolated headless profile and checks the actual async script against
synthetic JSON, HTML, malformed content, unsafe integers, redirects, rate-limit
responses, network failures and a slow body. Only the script's origin guard is
substituted for the localhost fixture; a separate check confirms the production
guard rejects localhost. No production origin override exists in the library.
This check is separate from `mise run test` and needs no account credentials.

On 2026-12-18, the implementation passed 28 focused read tests and the full
65-test suite on macOS/Python 3.14.5. The local Chrome fixture passed all 11
transport checks. This is local implementation evidence, not a live EveryDollar
or native Windows/Firefox result.
