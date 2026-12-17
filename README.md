# EveryDollar Selenium Api
Selenium based API for interacting with the EveryDollar budget app's website

I made this because I needed to import transactions from a bank that wasn't
supported by the app

For mise-based environment setup, testing, browser checks, and packaging status,
see the [development guide](docs/DEVELOPMENT.md).
For forking, branches, and pull requests, see [Contributing](CONTRIBUTING.md).

The [unit-test workflow](.github/workflows/unit-tests.yml) tests Python 3.11 and 3.15
across three macOS/Windows combinations without live credentials. After
`mise trust`, use `mise run setup` to install and check dependencies, then
`mise run test` to run the standard unittest suite. [Dependabot](.github/dependabot.yml)
checks Python and GitHub Actions updates weekly. See the development guide for
local commands and the distinction between configured checks and verified runs.

# Usage
All functions are encapsulated by the EveryDollarAPI class

### `EveryDollarAPI(headless, *, browser="firefox", browser_binary=None)`
Starts Firefox by default, or Chrome/Chromium with `browser="chromium"`.
The `headless` argument is required; browser options are keyword-only.

```python
from everydollar_api import EveryDollarAPI

api = EveryDollarAPI(headless=True)
```

Or select Chrome/Chromium:

```python
api = EveryDollarAPI(headless=True, browser="chromium")
```

Install the selected browser and its compatible driver: Firefox/geckodriver or
Chrome/Chromium/chromedriver. Selenium must be able to discover the driver,
usually through `PATH`. Optional `browser_binary` selects a nonstandard browser
executable; it is not the driver path. Unsupported browser names raise `ValueError`.
Both browsers support headed and headless sessions.

See [browser prerequisites and checks](docs/DEVELOPMENT.md#check-real-browser-startup-separately)
for portable setup and validation guidance. Browser selection does not change
the login flow or transaction behavior.

### `EveryDollarAPI.login(username, password)`
Signs in through the email-first Ramsey Account flow: enter the email and
Continue, then enter the password and Sign In. If the application offers
Go to Budget after sign-in, the library navigates directly to `/app/budget`. It waits
for the transactions tab to be selected before reporting success and preserves
an already-open panel. Legacy transaction-panel navigation remains a fallback.

Missing or unusable controls raise `TimeoutError` identifying the incomplete
step. Passkey, SSO, MFA, and CAPTCHA flows are not automated. Current transaction
form selectors are separate from login compatibility and may require further updates.

For manual website inspection when controls change, see the
[development guide](docs/DEVELOPMENT.md).

### `EveryDollarAPI.add_transaction(date, merchant, amount, type)`
Adds an uncategorized transaction to the account
- date - datetime object (only month, day, and year are used)
- merchant - string representing who was paid
- amount - float - the transaction amount
- type - string - the transaction type: expense or income
