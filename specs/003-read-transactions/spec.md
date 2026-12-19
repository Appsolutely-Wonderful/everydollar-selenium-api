# Feature Specification: Read transactions

**Feature branch**: `003-read-transactions`
**Created**: 2026-12-17
**Contract settled**: 2026-12-18
**Status**: Implemented; PR #19 is ready for review. Validation scope is recorded below.
**Issue**: [Read and update existing transactions #10](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/10) (read portion only)
**Prerequisite**: [PR #14](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/14), containing specs 001 and 002, and inherited [PR #13](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/13).

## Goal and scope

Read transactions through same-origin fetch executed by Selenium after login.
Use the authenticated browser session; do not scroll virtualized cards, click
Load Month, or open dialogs to retrieve data. Return exact read models for local
consumers without changing account data. Keep login/add_transaction unchanged.
This spec defines retrieval, filtering, read failures, and diagnostic captures.
Its original exclusion of updates is superseded by [spec 004](../004-update-transactions/spec.md),
which defines the update contract. Do not treat this historical read spec as
evidence that update behavior was tested here.

## Public method

```python
def get_transactions(
    self,
    *,
    months: int | None = None,
    ytd: bool = False,
    month: date | None = None,
    status: str = "new",
    title_contains: str | None = None,
    save_responses: bool = False,
    include_details: bool = False,
    include_accounts: bool = False,
) -> list[Transaction]:
    ...
```

Transaction and TransactionAllocation are dataclasses importable from
`everydollar_api`. They carry read data only; no persistence methods or future
write compatibility is promised. Existing public methods retain their contracts.

```python
api.get_transactions()                         # Current month, New only
api.get_transactions(months=3, title_contains="Amazon")
api.get_transactions(ytd=True, status="tracked")
api.get_transactions(month=date(2026, 10, 1), months=2, status="all")
api.get_transactions(status="pending", save_responses=True)
api.get_transactions(include_accounts=True)    # Resolve account/institution names
api.get_transactions(include_details=True)     # Fetch full posted details
api.get_transactions(include_details=True, include_accounts=True)
```

### Date scope and argument rules

- Capture today once using Python date.today() (the machine's local calendar).
  Default month is today's month. month accepts a datetime.date, not a datetime;
  ignore its day when selecting the starting month. Reject a future month.
- months=None means one month unless ytd=True. months=N includes the starting
  month and N-1 earlier calendar months, crossing years. February 2026 plus
  months=3 covers February/January 2026 and December 2025. Empty months count.
- ytd=True means January 1 of today's year through today. Reject ytd=True with
  any explicit months value (including 1) or any historical month argument.
  None is the omission marker; there is no year parameter.
- Completed months use inclusive first/last calendar dates. The current month
  ends at today. Handle leap years and year boundaries; reject calendar underflow.
- months must be a positive integer, excluding bool. ytd/save_responses/include_details/
  include_accounts must be actual booleans. Reject bad argument types with TypeError, invalid values or
  incompatible combinations with ValueError, before any browser/network action.
- status is exactly one of new, tracked, deleted, pending, all; default new.
  all includes posted New/Tracked/Deleted and the current Pending snapshot.
- title_contains is None or str. Compare merchant.casefold() using substring
  matching; an empty string matches all merchants. Do not trim or interpret a
  regex. Filtering never extends the date range or changes month request counts.
- There is no transaction-count cap. Date scope filters posted transaction dates
  and Pending UTC-derived dates, never allocation dates or deletion dates.

## Endpoints and request policy

All requests are sequential GETs through driver.execute_async_script and browser
fetch, using fixed relative paths on https://www.everydollar.com with
credentials='same-origin'. Before every request, read the current non-empty
string `window._CSRF` in browser JavaScript and attach it as the named
`X-CSRF-TOKEN` header using native Headers/Request objects. Missing, blank, or
non-string token fails as a session error before network access. Do not return,
log, persist, or cache the token. The browser attaches cookies. This observed
page contract is not a documented stable API and adds a read-time session-token
prerequisite. Browser-managed HTTP caching remains at its default.
Do not copy cookies, export credentials, add an HTTP
client, intercept network traffic, or read other framework internals.

| Purpose | Endpoint | Requests per method call |
| --- | --- | --- |
| Posted monthly list | /app/api/transactions/search/findByDateRange?startDate=YYYY-MM-DD&endDate=YYYY-MM-DD | One per requested month, newest first |
| Posted full details | /app/api/transactions/{id} | One per matching unique posted ID only when include_details=True |
| Current pending snapshot | /app/api/transactions/search/findByPendingStatus | Once for pending/all, never once per month |
| Account names | /app/api/accounts | Once only when include_accounts=True and final results exist; otherwise zero |

For new/tracked/deleted, skip Pending. For pending, skip posted lists and details.
For all, process posted months then obtain Pending once. Never parallelize or
prefetch; no wide multi-month list request. Monthly slices respect the user's
requested upstream usage policy, not a claimed server restriction.

Validate each list as an object with matching startDate/endDate and transactions
array. Validate dates/IDs/integer-cent values; bool is not an integer amount.
Reject unsafe JavaScript numeric integers before crossing into Python so fetch
serialization cannot silently lose integer-cent precision. IDs stay strings.
Unexpected out-of-month records, malformed mandatory fields, and conflicting
records with the same ID are response errors, not silently accepted data. Exact
repeat records may be deduplicated. Distinct IDs with identical visible values
remain distinct. Do not stop on empty months.

### Posted status and full-detail policy

Classify in this order:

1. deletedAt is non-null: deleted, preserving any allocations.
2. Otherwise allocations is nonempty: tracked.
3. Otherwise: new.

Do not use allocation whole flags for status. Saved splits allocate the entire
amount; both split components can have whole=False. Preserve the allocation
array as supplied, including on deleted records. This read API does not enforce
write-side allocation balancing rules.

First filter the list by requested date/status/merchant.

By default include_details=False: return the validated monthly list fields and
perform zero posted detail GETs. Preserve every supplied field, including note,
checkNumber and description; do not manufacture missing descriptions. Observed
monthly descriptions were null. None means unavailable/null in that response,
not proof that a transaction has no description at the detail endpoint.

With include_details=True, perform exactly one detail GET per matching unique
posted transaction, sequentially. Verify detail identity, then treat its fields
as authoritative. Reapply date/status/title filters if values changed between
requests; do not fetch substitutes outside the requested scope. If a required
detail disappears or cannot be read, fail rather than fall back to the monthly
record. This option does not add detail requests for Pending.

### Independent enrichment options and default fields

include_details and include_accounts are independent bool flags, both False by
default. Neither changes monthly request bounds/counts or Pending request counts.

| Returned data | Default | include_details=True | include_accounts=True |
| --- | --- | --- | --- |
| Posted ID, date, merchant, amount, status, allocations, deletion date | Monthly response | Authoritative detail response | No change |
| Posted note, check_number, description | Preserve monthly values, including nulls | Authoritative detail values; original bank description was observed here | No change |
| account_id, financial_account_id, bank_transaction_id | Preserve endpoint IDs | Authoritative posted detail IDs | No change |
| account_name, institution_name | None | Still None unless include_accounts=True | Join final account_id to accounts[id] |
| Pending fields and original description | Pending response | No change; zero detail GETs | Resolve names only |

Without include_accounts, never call /app/api/accounts. With it, enrich final
results once per call; an empty result still makes zero accounts requests.
Account IDs remain available without name enrichment. This read contract makes
no claims about requirements of future transaction mutation APIs.

For one nonempty month with status=all and N matching posted rows:

| include_details | include_accounts | GET count |
| --- | --- | ---: |
| False | False | 2 (monthly list + Pending) |
| False | True | 3 |
| True | False | 2 + N |
| True | True | 3 + N |

For posted-only statuses, subtract the Pending GET. Pending-only reads use one
Pending GET, plus one accounts GET only if requested and nonempty. Multiple
months add one list GET each, without multiplying Pending/accounts lookups.
Sequential reads do not promise an atomic snapshot across edits or bank syncs.

### Pending contract

Pending is identified by its endpoint, not allocations or merchant wording.
Its response is an array containing id, accountId, amount, merchant, description,
and transactionDate. Retain the endpoint ID verbatim as a string; it is not a
posted transaction UUID. Key identity/deduplication by (source, id), so Pending
and posted IDs cannot collide. Do not infer a durable pending-to-posted mapping.

Parse transactionDate as a timezone-aware datetime normalized to UTC; retain it
as transaction_datetime. Derive date from that UTC timestamp's .date(), without
converting to the machine's timezone. Apply month/YTD filtering to this UTC date.
This is an explicit portable rule, not a claim about every UI timezone.
The range anchor today still follows date.today() as defined above.

Pending supplies the description directly; do not call the posted detail URL
with a Pending ID. Set allocations=(), check_number=None, note=None,
deleted_at=None, financial_account_id=None, and bank_transaction_id=None.
This endpoint exposes only the current Pending snapshot, not historical pending
states; an older date range returns only currently pending rows whose UTC dates
fall inside that range. Preserve signs exactly, even for payroll-like merchants.

## Returned models

All monetary amounts are signed decimal.Decimal values in dollars, constructed
from integer cents without passing through float. Negative is expense, positive
income, and zero has type=None. These are sign-based read classifications, not
inferences about merchant intent or original bank transaction type. No currency
field is invented because the observed response supplies no currency code.

### Transaction

| Field | Python type | Meaning/source |
| --- | --- | --- |
| id | str | Endpoint transaction ID, verbatim |
| source | str | posted or pending; namespaces identity |
| status | str | new, tracked, deleted, pending |
| type | str or None | expense/income from sign; None for zero |
| amount | Decimal | Signed dollar amount |
| date | datetime.date | Posted date or Pending UTC date |
| transaction_datetime | datetime.datetime or None | Aware UTC Pending timestamp; None for posted date-only data |
| merchant | str or None | Full merchant; title_contains treats None as empty string |
| description | str or None | Monthly description by default; full posted details when requested; Pending description directly |
| account_id | str or None | Posted bankAccountId or Pending accountId |
| account_name | str or None | accounts[id].name when include_accounts=True and found; otherwise None |
| institution_name | str or None | accounts[id].institutionName when include_accounts=True and found; otherwise None |
| financial_account_id | str or None | Posted financialAccountId, preserved separately |
| bank_transaction_id | str or None | Posted bankTransactionId, preserved separately |
| allocations | tuple[TransactionAllocation, ...] | All posted allocations in response order; empty for Pending |
| check_number | str or None | Posted checkNumber, preserving leading zeros |
| note | str or None | Posted note |
| deleted_at | datetime.date or None | Observed posted deletion date, not a transaction date |

Use merchant only; do not add an alias field named title. Optional strings,
including merchant, preserve null as None and present empty strings as empty
strings. Filtering treats null merchant as an empty string. Missing required
schema fields are errors; fields unavailable by endpoint contract use the
explicit None/empty values above. No raw response object is part of the model.

### TransactionAllocation

| Field | Python type | Meaning/source |
| --- | --- | --- |
| id | str | Allocation ID/URN, verbatim |
| transaction_id | str | Allocation transactionId reference/URN, verbatim |
| budget_id | str | budgetId |
| budget_item_id | str | budgetItemId/URN |
| amount | Decimal | Signed allocation dollars |
| date | datetime.date | Allocation date |
| merchant | str or None | Allocation merchant |
| label | str or None | Budget-item label |
| whole | bool | Observed whole flag; never a status predicate |

Map account_id to accounts array entries by their string id, not array position
or masked account number. When include_accounts=True, enrich final results once per call using name and
institutionName only. Otherwise keep both names None without an accounts GET. Preserve unmatched/null account IDs with account_name and
institution_name=None; an unknown account is not an HTTP/parse failure. Preserve
financial_account_id separately rather than guessing how it joins. Do not return
balances, branding data, aggregator IDs, or connection metadata.

### Deterministic result order

Sort final transactions by date descending, then source ascending, then id
ascending lexically. Equal-date ordering is an API rule rather than a claim of
matching the SPA's tie order; Pending time-of-day is preserved but not a sort
key. Allocation order stays as returned. Return [] for confirmed empty matches.
Sorting and deduplication do not mutate upstream account data.

## Failure and timeout contract

- Reuse self.timeout (default 30 seconds) as the per-request fetch/JSON timeout.
  AbortController covers body parsing as well as response arrival. Temporarily
  set Selenium's async script timeout to self.timeout + 5 seconds and restore
  its original value in finally. Validate that timeout is finite and positive.
- Use built-in exceptions: ValueError/TypeError for arguments; TimeoutError for
  fetch/script timeout; PermissionError for 401/403, unexpected origin,
  unfollowed redirects, or login HTML; RuntimeError for other HTTP,
  network, unexpected non-JSON content, JSON/schema, and identity errors;
  OSError for requested capture-write failures. Include safe stage, month range,
  HTTP status/error category, not raw IDs, values, URLs, headers, or bodies.
- An uninitialized/closed/unusable WebDriver produces a RuntimeError naming the
  browser-session stage; do not obscure underlying causes or quit the caller's
  browser. Do not retry login automatically.
- HTTP 429 fails immediately with a rate-limit message and a sanitized Retry-After
  duration when parsable. No automatic retries, sleeps, or partial return. Treat
  5xx and detail 404 as failures too. Reject unexpected redirects.
- JSON content-type alone is not authentication proof. Detect login redirects
  and HTML without logging their content; use manual redirect handling so fetch
  does not follow cross-origin redirects. An opaque redirect may conceal its
  destination: report a session/redirect error without claiming a known cause.
- Malformed posted rows may be skipped with a warning and are omitted from
  results. When capture diagnostics are enabled, malformed rows are written to
  separate numbered diagnostic files. A resulting read is PARTIAL and must not
  receive a COMPLETE marker. Malformed envelopes, Pending rows, conflicting
  duplicate identities, and request failures remain fatal. Exact
  duplicate records are deduplicated.
- A failure in any required month/detail/Pending/accounts request or capture write
  raises and returns no collection. With include_details=True, do not silently downgrade to list summaries
  or omit failed months. This guarantees failure reporting, not snapshot isolation.
- Browser caching honors actual endpoint headers. The observed list specifies
  no-cache, no-store, max-age=0, must-revalidate. Add no local TTL, response reuse,
  refresh option, or offline read mode; do not override upstream cache policy.

## Optional diagnostic captures

save_responses=False writes no response files. When True, save posted
monthly list JSON under repository-relative artifacts/transactions/, resolved
from the module location using pathlib. It is already ignored by artifacts/.
Use a unique per-call subdirectory and Windows-safe filenames such as
transactions-2026-12-01-to-2026-12-18.json. Write UTF-8 JSON atomically, without
request headers, cookies, tokens, URLs, or login data. Successful account, detail,
and Pending responses are not captured; a pending-only call creates no directory.
Spec 004 additionally saves rejected posted list/detail rows in numbered files.
Document these limits rather than calling captures an export.

Create the output directory lazily. Mark a run complete only after the full
method succeeds without skipped records, using a final COMPLETE marker. Spec 004
writes a PARTIAL count manifest instead when malformed posted records were
skipped; a hard failure leaves neither marker. Never reuse captures to serve reads. Files
contain private financial data, not sanitized fixture data. Do not print bodies
or make successful result delivery depend on users inspecting them.

## Acceptance tests

Synthetic fixtures, never real account exports, must cover:

- Default/months/YTD ranges, incompatible options and types, future dates,
  underflow, leap years, year crossing, and empty months without early exit.
- Sequential one-month GET bounds/counts; Pending once; account lookup once;
  zero detail/account GETs by default; exactly one detail GET per matching posted
  ID with include_details=True, and accounts once with include_accounts=True.
  Cover all four flag combinations, Pending-only and empty results.
- New/Tracked/Deleted precedence; whole=False splits; delete/restore/clear
  allocation lifecycle; preservation of allocations on deleted records.
- Exact signed amounts/allocations, zero, check-number leading zeros, dates,
  UTC Pending boundary timestamps, missing optional account matches, and nulls.
- Title matching, supported statuses including all, no row-count truncation,
  distinct same-value IDs, exact duplicates, conflicting duplicates, and ordering.
- Refiltering changed details and no promise of an atomic upstream snapshot.
- 401/403/redirect/HTML, 404/429/5xx/network failures, malformed content/schema,
  out-of-month dates, timeout and script-timeout restoration, closed drivers,
  capture failures, no automatic retries, no private diagnostics, no partial return.
- Capture no-write default, UTF-8/portable paths, unique runs, atomic writes,
  COMPLETE marker only on success, and no capture reuse.

Use large synthetic months (1k/5k/10k rows) locally to check no client row cap;
these tests do not establish upstream capacity. Run focused tests, then the
full existing mise test task. No new dependencies, live account CI, or writes.

## Evidence and limits

On 2026-12-17, authenticated read-only browser fetch in the existing Chrome
Selenium session returned HTTP 200 for both list and detail. December 1-17
contained 93 rows, all in range. Saved dummy note/check values appeared in both;
bank description appeared only in details. This is feasibility evidence, not
validation of the subsequently implemented library method. No credential values
are recorded.

On 2026-12-18, user responses and screenshots demonstrated New -> Tracked split
-> Deleted -> restored Tracked -> New, preserving transaction identity. Deleted
records retain allocations; restored records clear deletedAt; clearing all
allocations returns New. The UI blocks saving an incomplete split. The New (167)
UI badge matched classification of 302 unique posted records: 167 New, 135 Tracked.
The user supplied separate Pending and accounts responses establishing their
schemas and account joins. Pending IDs must not be treated as posted IDs.

| Observed calendar month | Transactions | Evidence scope |
| --- | ---: | --- |
| September 2026 | 197 | Single-month response |
| October 2026 | 190 | Single-month response |
| November 2026 | 196 | November-January response |
| December 2026 | 106 | Partial month, November-January response |

Observed live API validation covered approximately 200 transactions per month
(190-197 completed-month samples; maximum 197). The wider response contains
302 total, not 302 in one month. Raw HAR/exports remain ignored artifacts and
must not be committed. The HAR contains no response bodies; use user-supplied
response examples as schema evidence without preserving personal values.

Assume successful monthly responses contain every transaction in their requested
range. No pagination metadata/count limit was observed in the supplied bodies
or headers. Upstream API limits, including a maximum transaction count returned
by one full-month call, cannot be documented or guaranteed from these samples.
No live 1k/5k/10k months were tested. A hidden server cap cannot be ruled out;
sequential monthly requests limit scope without proving completeness universally.
This accepted limitation does not block implementation.

Native Windows/Firefox, arbitrary upstream variants/limits, and expired-session
handling remain unverified live. Synthetic/local browser tests will validate
implementation behavior; further live experiments are not planning prerequisites.

## Implementation validation (2026-12-18)

The public method and dataclass imports are implemented in everydollar_api.py,
with read-only transport, models and parsing isolated in _transactions.py.
Existing login/add code is unchanged. README and the development guide document
usage, exact models, error semantics, diagnostic files and accepted limits.

- Focused read tests: 28 passed, including synthetic 1k/5k/10k-row months.
- Full mise test task: 65 passed with warnings treated as errors on macOS,
  Python 3.14.5.
- Opt-in tests/browser_read_transport.py: 11 local Chrome transport checks
  passed using a temporary localhost fixture and isolated headless profile.
  The fixture substitutes only the expected origin; the unchanged production
  guard is separately checked to reject localhost. No EveryDollar calls or
  account writes are made by this check.
- Capture tests verify atomic replacement, temporary-file cleanup, unique runs,
  and absence of COMPLETE after request or script-timeout restoration failures.

A live read-only Chrome smoke test before enrichment became opt-in returned
110 rows for December 1-18: 106 posted (42 New, 64 Tracked) and 4 Pending.
All posted descriptions and all account names were populated with both lookups
active. It made 109 sequential GETs and restored the script timeout, without
captures or account writes. No deleted/split rows were present in that run.

A subsequent live smoke test with both flags False returned the same 110 rows
using exactly 2 GETs (one monthly list and one Pending). All account IDs remained
available; names were None, all posted descriptions were None, and all four
Pending descriptions remained available. The timeout was restored, no captures
were written, and the browser remained open. All four independent enrichment
combinations are covered by synthetic tests. Native Windows/Firefox and upstream
maximum counts remain unverified. The earlier feasibility evidence
and approximately 200/month samples retain their stated limits.

### Pre-publication recheck (2026-12-18)

The focused suite passed 28 tests and the full suite passed 65 tests using
`.venv/bin/python -W error -m unittest discover`. Review corrected the browser
numeric guard to accept unused finite fractional metadata while still rejecting
unsafe integers and non-finite numbers; integer-cent fields remain validated
separately. The successful local-browser fixture now includes fractional metadata.
After this correction, all 65 tests passed again and four Node checks of the
actual async JavaScript passed for fractional metadata, unsafe integers, and
non-finite numbers. Node was used only for this development check and is not a
project dependency.

The current `mise run test` retry failed during mise tool resolution; it did not
run tests. The direct command above executes the configured unittest task.
A fresh local Chrome retry stalled and was interrupted, so the 11-check browser
result above remains earlier evidence, not a rerun of the final numeric guard.
No authenticated live checks were repeated during publication.

### CSRF follow-up validation (2026-12-19)

All monthly, Pending, detail, and account GETs share the updated transport and
therefore attach the current page token. This intentionally adds a token
prerequisite even though observed GETs succeeded without one; it matches the
website's requests rather than asserting that every GET enforces CSRF validation.

- Direct unittest discovery with warnings as errors passed all 69 tests on
  macOS/Python 3.14.5, including inherited login/wait coverage.
- `tests/browser_read_transport.py --driver <local-chromedriver>` passed 19
  headless Chrome checks against invented localhost responses. These include
  actual named headers on the wire, per-request token rotation, five invalid
  token shapes rejected without a request, and the observed wrapper failure
  pattern, in addition to all original transport/error/timeout/origin checks.
- The exact revised async script returned `kind: ok` for one authenticated live
  transaction detail GET in Chrome. Network metadata confirmed named CSRF and
  JSON Accept headers with no numeric header names. No live writes, token values,
  cookies, or account response fixtures were recorded by this follow-up.

These checks do not establish live behavior for every endpoint, token rotation
across login/reload, or native Firefox/Windows browsers. CI results for prior
heads remain historical; current-head results belong in the PR description.
