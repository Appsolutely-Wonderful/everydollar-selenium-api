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

Install the selected browser. Selenium Manager, included with the pinned Selenium
release, normally discovers the browser, obtains a compatible driver when needed,
and caches it for later runs. The first launch may need network access to
Selenium's driver-download endpoints. An existing driver on `PATH` can take
precedence, so remove or update a stale override if versions do not match.
Optional `browser_binary` selects a nonstandard browser executable; it is not the
driver path. For offline use, make a compatible driver available to Selenium
through its normal discovery options. Unsupported browser names raise
`ValueError`. Both browsers support headed and headless sessions.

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

### `EveryDollarAPI.get_transactions(...)`

After `login`, read transactions using the browser's authenticated session:

```python
from datetime import date
from everydollar_api import Transaction, TransactionAllocation

transactions = api.get_transactions()  # Current month, New only
transactions = api.get_transactions(months=3, title_contains="Amazon")
transactions = api.get_transactions(ytd=True, status="tracked")
transactions = api.get_transactions(month=date(2026, 10, 1), months=2, status="all")
pending = api.get_transactions(status="pending")
with_names = api.get_transactions(include_accounts=True)
with_bank_descriptions = api.get_transactions(include_details=True)
complete = api.get_transactions(include_details=True, include_accounts=True)
```

All arguments are keyword-only:

| Argument | Default | Behavior |
| --- | --- | --- |
| `months: int \| None` | `None` | Number of calendar months, newest first; omission means one |
| `ytd: bool` | `False` | January through today; incompatible with explicit `months` or `month` |
| `month: date \| None` | `None` | Historical starting month; day is ignored, future months rejected |
| `status: str` | `"new"` | `new`, `tracked`, `deleted`, `pending`, or `all` (including Pending) |
| `title_contains: str \| None` | `None` | Case-insensitive substring of `merchant`; empty string matches all |
| `save_responses: bool` | `False` | Save private monthly list diagnostics; never reuse them as a cache |
| `include_details: bool` | `False` | Fetch full details once per matching posted transaction |
| `include_accounts: bool` | `False` | Fetch accounts once to resolve account/institution names |

The current month ends today using the machine's calendar. Completed months use
inclusive first/last dates. Each month uses one sequential list GET. Default
reads return monthly fields, including allocations and account IDs, with no
posted detail or accounts GETs. Monthly nulls remain `None`, including the
original bank description when unavailable. Notes/check numbers supplied by
the monthly response are preserved.

Set `include_details=True` for one sequential detail GET per matching posted
transaction; full details supply bank descriptions and are authoritative for
all posted fields. Set `include_accounts=True` independently for one accounts
GET to resolve account and institution names; otherwise those names stay `None`.
Missing account matches also keep names `None`. Neither flag is needed to retain
the account IDs supplied by the transaction endpoint.

Pending uses its separate endpoint once per call and provides its own description
without detail GETs. For one nonempty month, `status="all"` uses 2 GETs by default,
3 with account names, and an additional N GETs with details for N matching posted
transactions. Posted-only reads omit the Pending GET. No transaction cards are
opened and no account data is changed. Requests use normal browser HTTP caching
and upstream headers; no local response cache, retries, or automatic sign-in.

Results are `Transaction` dataclasses, with signed `Decimal` dollar amounts,
`date` dates, `merchant`, `description`, account IDs/names, institution names,
check numbers, notes, deletion dates and a tuple of `TransactionAllocation`
models. Negative amounts are expenses, positive amounts income, zero has
`type=None`. Deleted status takes precedence over retained allocations; otherwise
allocated transactions are Tracked and unallocated transactions are New.
Splits retain all allocations and their original signs/order.
`Transaction` is the shared base: posted reads return `ManualTransaction` or
`SyncedTransaction`, and pending reads return `PendingTransaction`.
See the [exact fields and types](specs/003-read-transactions/spec.md#returned-models).

Edit existing posted transactions with `api.update_transaction(transaction)`.
Pass the `Transaction` instance returned by `get_transactions`; its private read
snapshot preserves fields outside the editable interface. Only New and Tracked
transactions are accepted. Edit `merchant`, `note`, `check_number`, `date`, and
signed Decimal `amount` on the instance before calling. Empty strings clear
persisted merchant/note/check values. Read `None` values are preserved when
unchanged, but setting an editable nullable field to `None` is invalid. Merchant
is limited to 300 UTF-16 code units. Future dates are allowed.
Allocations, account, deletion state, and lifecycle transitions cannot be
edited. Amount/date edits on allocated transactions raise `NotImplementedError`.

Requests use the browser's current CSRF token and cookies. A pre-PUT conflict
raises `TransactionConflictError`; rejected, unknown, unverified, or applied write
outcomes raise `TransactionWriteError` with a stage and optional status, including
a verified save followed by cleanup failure. Do not
retry or roll back automatically. A no-op returns the same instance without a
write; a successful update returns a refreshed instance. See the
[development guide](docs/DEVELOPMENT.md#update-existing-transactions).

Pending preserves its aware UTC `transaction_datetime`; its `date` is the UTC
calendar date. Pending provides only the current snapshot, even for historical
queries. Unavailable Pending fields are `None` or an empty allocation tuple.
Malformed posted transaction rows are warned about and skipped; malformed
response envelopes, Pending rows, conflicting duplicate identities, and request
failures remain fatal. Exact
duplicate identities are deduplicated.
Results sort by date descending, then source and ID ascending. With
`include_details=True`, filters are reapplied to authoritative details if a
transaction changes during retrieval; sequential reads are not an atomic
snapshot.

Argument errors raise `TypeError`/`ValueError` before browser access. Requests use
`api.timeout` (30 seconds by default) and restore the previous Selenium script
timeout. Timeouts raise `TimeoutError`, session/redirect/401/403 errors raise
`PermissionError`, other HTTP/network/schema errors raise `RuntimeError`, and
requested capture failures raise `OSError`. A failed required request raises
without returning partial results. HTTP 429 reports a safe retry duration when
available; the caller decides whether to try again.

With `save_responses=True`, monthly list JSON is written atomically to
unique runs under ignored `artifacts/transactions/`, relative to the module.
A clean run gets a `COMPLETE` marker. Skipped bad rows are saved as numbered
diagnostic files and produce a `PARTIAL` manifest with counts, without
`COMPLETE`; hard failures produce neither marker. With default
`save_responses=False`, no files are written. Files contain private financial
data. Successful details, accounts, and Pending responses are not captured;
rejected posted detail rows may appear in diagnostic files. A
Pending-only call creates no capture directory. Captures are diagnostics, not
an export or offline read mode.

Live research covered approximately 200 transactions per month (maximum 197).
There is no client count cap; upstream maximum counts or hidden truncation remain
unknown. Large synthetic test results do not establish upstream capacity.
