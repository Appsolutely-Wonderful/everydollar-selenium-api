# Feature Specification: Update transactions

**Feature branch**: `004-update-transactions`
**Contract settled**: 2026-12-19
**Status**: Implemented and validated locally; PR #22 tracks publication and CI.
**Issue**: [Read and update existing transactions #10](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/10) (update portion).
**Prerequisite**: [Spec 003](../003-read-transactions/spec.md), [PR #19](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/19), including CSRF follow-up `1eefe38`.
**Deferred lifecycle work**: [Delete/restore issue #21](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/21).
**Policy**: [Constitution 1.2.0](../../.specify/memory/constitution.md).

## Goal and scope

Find a transaction, change supported fields on its dataclass, and save it through
same-origin Selenium browser fetch. Merchant updates are the primary use case.
Retain the authenticated browser session and existing read API signature.

| Field or operation | Contract |
| --- | --- |
| Merchant, note, check number | Editable; use `""` to clear |
| Amount | Nonzero finite signed Decimal dollars; exact integer cents on the wire |
| Expense/income | Derived from amount sign, never an independent write field |
| Date | Required Python date; future dates allowed; serialize as YYYY-MM-DD |
| Allocations | Preserve existing assignments; allocation editing deferred |
| Account assignment | Protected in this iteration, including manual transactions |
| Bank description and other metadata | Protected |
| Delete, restore, create | Outside this spec |

Only active posted New and Tracked transactions may be updated. Reject Pending
and Deleted objects without PUT. Recheck deletion in the fresh pre-write detail
GET. Never restore implicitly. A record restored separately is eligible after
being read again as New or Tracked. Account assignment is editable upstream for
manual transactions and read-only upstream for bank-synced transactions; both
remain protected here.

## Public models and method

Reuse the existing `Transaction` dataclass as the shared base, with dataclass
subclasses `ManualTransaction`, `SyncedTransaction`, and `PendingTransaction`.
Retain `TransactionAllocation` and existing public imports from `everydollar_api`;
re-export the new subtypes and the two update errors defined below. Do not add a
separate update DTO or require individual keyword-only update arguments.

```python
transaction = api.get_transactions()[0]
transaction.merchant = "Updated merchant"
updated = api.update_transaction(transaction)
```

The new public method has the shape:

```python
def update_transaction(self, transaction: Transaction) -> Transaction:
    ...
```

It accepts a library-read ManualTransaction or SyncedTransaction with its original
snapshot and returns the refreshed corresponding subtype. Reject untracked,
hand-constructed objects without that baseline. Subtypes remain usable wherever
existing callers accept Transaction; avoid duplicating common fields or business
logic. Preserve supported constructor/read contracts unless this spec explicitly
changes them. New subtypes and private snapshots must not break read deduplication
or equality comparisons through internal bookkeeping.

The existing `get_transactions` arguments, filters, ordering, enrichment flags,
request sequencing, and monetary representation remain unchanged except for the
explicit model, nullable-merchant, and rejected-record policies below. Detail
and account enrichment are not prerequisites for editing. Updated objects come
from detail GET parsing; account/institution names are not separately enriched
by update and remain None, while account identifiers are retained.

### Origin classification

| Source evidence | Model |
| --- | --- |
| Posted bankTransactionId is a nonempty valid string | SyncedTransaction |
| Posted bankTransactionId is explicit JSON null | ManualTransaction |
| Valid separate Pending endpoint record | PendingTransaction |
| Posted bankTransactionId missing, empty, or invalid | Reject that record with warning/optional diagnostic |

An assigned bankAccountId does not prove bank origin: manual records may have an
account. Do not infer origin from description or financialAccountId, and do not
classify Pending from absent posted identifiers. No generic base fallback is
returned for an unclassifiable posted record. The supported workflow obtains the
subtype from reads; the REST service remains authoritative for write validity.
Do not add an extra request solely to defend against a caller choosing a subtype.

## Snapshots and edit policy

Capture immutable original field values privately when a read object is complete,
including any requested account enrichment. A private snapshot field must be
excluded from constructor parameters, repr, and equality. Copy nested allocation
values by value; do not retain mutable aliases. Do not serialize the snapshot in
requests or response captures. Ordinary public constructors can remain usable
for reads/tests, but a constructed object without a library baseline is not saved.

All supported posted-list editable fields already occur in the required schema.
A present null is a loaded empty value; a missing required key is a parsing error.
Do not introduce loaded-field flags or a new detail-enrichment prerequisite.
Only read-only enrichment can be unavailable by endpoint contract.

Compare current editable values against the baseline to find caller edits. An
unchanged None must not clear a value another client has since populated. Treat
None and empty string as equivalent empty values for comparison, while using
`""` to express a new clear. Reverting a field to its original canonical value
means it is unchanged.

Protect every public field outside merchant, note, check_number, amount, and date.
Reject actual caller changes to ID, source/status, accounts, description, nested
allocations, deletion metadata, and other read-only values before using any
possibly changed identity in a request. Type is derived from amount: callers
must not need to edit both amount and type when changing sign. An independent
inconsistent type edit is rejected; returned/read type always reflects sign.
Field metadata may describe editability, but validation must enforce it.

## Value validation

- Amount must be a Decimal, finite, nonzero, and exactly representable in cents.
  Reject floats, null, NaN/infinity, fractional cents, and booleans. Do not round
  or pass through float. Decimal `-70.00` becomes JSON integer `-7000`.
  Reject values whose integer cents exceed JavaScript's safe-integer range.
  Preserve exact conversion independently of the caller's Decimal context.
- Negative amount means expense; positive means income. Zero-valued historical
  records can remain readable, but cannot be written as zero by this operation.
- Date must be datetime.date, excluding datetime.datetime and null. Allow future
  dates, including a future month; encode YYYY-MM-DD without time/zone. Existing
  read range restrictions are unchanged, so a moved future record need not appear
  in a default list bounded by today. Verification reads by ID.
- Merchant, note, and check number accept strings for edits. Use `""` to clear;
  assigning a new None instead of a nonempty original is invalid input. Unchanged
  read None values remain valid and are preserved in a full payload.
- Merchant is `str | None` on reads. The limit for new merchant values is 300
  UTF-16 code units, matching UI maxlength. Reject oversized values, never truncate.
  Preserve whitespace; do not invent note/check-number limits absent evidence.
  Check numbers remain strings and preserve leading zeros.
- Nullable merchant filtering treats None as `""` for existing casefold substring
  matching. A nonempty query does not match it; an empty query still matches all.

If the fresh transaction has allocations, reject amount/date/sign changes with a
safe warning and NotImplementedError, even if the split could remain balanced.
Reject the whole requested update rather than saving only permitted edits.
Merchant/note/check-number edits remain supported for allocated records.

## Save algorithm and conflict policy

1. Validate supported object, state, original snapshot, protected fields, and
   local edits. An unchanged object returns the same instance with no network
   requests. Unsupported/protected changes are not silently treated as no-ops.
2. GET `/app/api/transactions/{id}` once. Strictly validate the detail identity,
   supported posted model, current state, full write values, and allocation rules.
   The record-skipping read-list policy never applies inside update.
3. For each caller-edited field, compare fresh server value with its original
   canonical snapshot value. If it changed, reject with TransactionConflictError
   before PUT. Preserve fresh changes to every untouched field.
4. Overlay only caller edits onto fresh detail values and send one full PUT to
   the same fixed relative transaction path, with exactly these seven fields:

   `amount`, `date`, `merchant`, `note`, `checkNumber`, `allocations`, `accountId`.

   Map accountId from fresh bankAccountId, including null. Copy the complete
   fresh allocation array unchanged into the request. Do not serialize the entire
   read model or include protected bank identifiers/description as root write fields.
5. On acknowledged HTTP 200/204, perform one detail GET, verify requested values
   with empty-string/null normalization and semantic preservation rules below,
   and return its refreshed subtype with a fresh baseline. Do not reset the
   original caller object's baseline in place or trust PUT's response as the
   authoritative read object. No additional account-enrichment request is made.

A normal changed save uses two GETs and one PUT; a conflict uses at most the
pre-write GET. No write retries, automatic rollback, create/delete/restore
fallback, or background polling are added. The fresh GET reduces stale-write
risk but is not atomic: no ETag/version/conditional-write guarantee was verified.
Another writer may act between GET and PUT. Do not claim server rejection of
stale writes or promise that verification identifies who changed a field.

### Semantic allocation preservation

Allow regenerated allocation IDs on every save. When parent merchant changes,
expect each allocation merchant to follow the saved parent merchant. For note or
check-number changes, allocation merchant must remain unchanged.

Verify count/order, amounts, dates, budget/item IDs, labels, whole flags, and
transaction links remain unchanged; all other unchanged transaction fields must
also be preserved. Do not ignore unexpected financial/assignment differences.
Return the new IDs and propagated merchant values from GET. These server-side
changes do not authorize callers to edit nested allocation objects directly.

## Browser transport

Reuse the bounded browser transport and exact origin guard from spec 003. Read
current top-level `window._CSRF` inside browser JavaScript immediately before each
GET/PUT and require a nonblank string. Fail before dispatch when unavailable.
Use native Headers/Request objects with named Accept and X-CSRF-TOKEN headers;
add application/json Content-Type for PUT. This avoids observed numeric-header
corruption by the page's fetch wrapper. Keep tokens inside the browser: no Python
return, logs, captures, cached copy, hardcoded value, or manually copied cookies.

Only `https://www.everydollar.com`, fixed relative endpoint shapes, browser-managed
same-origin credentials, and GET/PUT are supported internally. Do not expose an
arbitrary URL/method/header client. Never follow redirects to send a mutation
elsewhere. Bound request plus response-body time, preserve numeric/JSON read
validation, restore the previous Selenium script timeout, and leave browser
ownership with the caller. An untrusted/redirected PUT response is not proof of
rejection. A failed timeout restoration after dispatch must preserve the known
write outcome in the error rather than hide it behind an unrelated session error.

For PUT HTTP 200, require the expected JSON content type and parseable JSON but
do not use its fields as the authoritative saved model. HTTP 204 may have no
body. HTML/login content, malformed JSON, or a mismatched content type in a 200
reply is an untrusted response with unknown write outcome, not a safe rejection.
Keep raw PUT response content in the browser; only safe status/category data
needs to cross the write-transport boundary.

GETs were observed to succeed without a named CSRF header, but the library now
intentionally requires it to match the website. This does not establish how every
upstream method validates CSRF; POST/PATCH/DELETE enforcement is not isolated.

## Errors and write outcomes

Use existing built-in error conventions where possible, plus two public errors:

| Condition | Error and outcome |
| --- | --- |
| Wrong Python object/field type | TypeError, before PUT |
| Invalid value/state, missing snapshot, protected edit | ValueError, before PUT |
| Allocated amount/date/sign change | Safe warning + NotImplementedError, before PUT |
| Edited field differs from original on fresh server read | TransactionConflictError(RuntimeError), before PUT |
| Pre-write GET/session/CSRF failure | Existing PermissionError, TimeoutError, or RuntimeError; no PUT |
| Explicit PUT 4xx except 408 | TransactionWriteError, outcome rejected |
| PUT 408/5xx, transport loss, timeout after dispatch, redirect/untrusted reply, unexpected success status such as 202 | TransactionWriteError, outcome unknown |
| Acknowledged PUT but verification GET fails, cannot parse, or mismatches | TransactionWriteError, outcome unverified |
| Write and readback verified, but restoring Selenium timeout fails | TransactionWriteError, outcome applied, stage cleanup |

TransactionWriteError is a RuntimeError with safe `outcome` (rejected, unknown,
unverified, applied), `stage` (put, verify, cleanup), and optional numeric `status`
attributes. Applied is an error outcome only for failed cleanup after a verified
save; it must make clear that the write succeeded and must not be repeated.
Rejection includes 401/403/404/409/422/429; actual upstream response availability
is not promised. Treat a server 5xx as potentially applied rather than assuming
no change. Once dispatch is attempted and response certainty is lost, report an
unknown outcome. Once acknowledged, failed verification is unverified.

Errors/logs contain fixed stages/reasons, field names, bounded status/counts, and
safe numeric Retry-After where available. Never include private IDs/URLs, values,
response bodies, tokens/cookies, or exception chains exposing them. Suppress
unsafe underlying exception details. No automatic retry follows any write error.
A diagnostic failure must not replace an acknowledged/unknown write outcome;
update does not automatically persist request/response artifacts.

## Read parsing and optional diagnostics

Valid Pending records return PendingTransaction and remain readable with existing
filters. Unparseable or unclassifiable individual posted list/detail records warn
and are skipped while valid records are returned; no base Transaction fallback.
A failed optional detail parse drops that posted transaction rather than falling
back to its list row. This explicitly supersedes spec 003's all-or-nothing rule
for individual posted parsing/classification failures.

Malformed Pending records, invalid list/account envelopes, conflicting duplicate
identities, out-of-month records, unsafe response numbers, HTTP/auth/network
failures, and timeouts remain hard failures. No successful partial return is
invented for those errors. Update's required detail/verification reads always
fail strictly rather than silently skip. Aggregate warnings identify fixed stage,
reason, and counts without financial values, raw IDs, or bodies.

Reuse `get_transactions(save_responses=True)` for optional rejected-record JSON;
do not add a new public capture option. Default calls write no files. Keep unique
ignored `artifacts/transactions/run-*` directories and atomic UTF-8 writes using
pathlib and the existing capture helper. Existing monthly captures remain.
For each skipped posted record, save `rejected-records-0001.json` (monotonic
per-run index), containing a fixed stage/reason and the offending response row.
These files contain private financial data, not sanitized exports. Do not include
request/response headers, cookies, tokens, login state, or local snapshots.
Never read captures as a cache or commit real samples.

After all requests, enrichment, and script-timeout restoration succeed:

- No skipped records: existing COMPLETE marker.
- Skipped records: PARTIAL JSON manifest with returned/rejected counts and counts
  by fixed stage; no COMPLETE marker. This is explicit incomplete-result evidence.
- Hard failure: neither completion marker, although earlier atomic files can remain.

Requested diagnostic write/marker failure raises a safe OSError; do not return a
result while claiming requested diagnostics succeeded. Without captures, warnings
still report skipped counts. Tests must distinguish skipped records from genuine
empty results and verify markers for zero-valid/all-rejected collections.

## Acceptance criteria

1. Existing read/constructor/login/add behavior remains covered. Posted records
   map to correct manual/synced subtypes, Pending maps separately, all are
   Transaction instances; snapshots/enrichment do not break equality/deduplication.
2. Monthly/detail null merchants parse; casefold filtering handles null/empty
   queries. Editable fields work without include_details/include_accounts.
3. A library-read object supports read/edit/save; constructed/untracked objects,
   Pending/Deleted, changed identities/protected fields, and nested allocation
   mutations fail without PUT. Deep copies cannot alias the original baseline.
4. No edits or canonically equivalent empty values produce no request and return
   the same object. Unsupported edits are not hidden by no-op detection.
5. Money conversion handles exact positive/negative cents, low Decimal precision,
   large safe boundaries, zero/null/nonfinite/fractional-cent rejection, and
   sign changes without separately editing type. Future dates work by ID;
   datetime/null dates fail. Read-only historical zero parsing remains supported.
6. Merchant clears and 300-unit boundaries (including Unicode), leading-zero
   check numbers, whitespace preservation, new None-clear rejection, and null
   response normalization are covered for every text field.
7. Valid updates issue GET -> full PUT -> GET exactly once each. Every payload
   preserves fresh untouched values, null/assigned accounts, and allocations.
   Returned objects have new baselines; the original is not silently reset.
8. Fresh edited-field conflicts reject before PUT; untouched server changes are
   preserved. Deletion/new allocations discovered before PUT enforce current
   state/restrictions. No claim of atomic server concurrency protection is made.
9. Single/manual/synced and split allocated metadata updates accept new IDs and
   expected merchant propagation; all other allocation content stays protected.
   Unexpected count/order/budget/date/amount/metadata changes fail verification.
10. Actual browser JavaScript sends correctly named fresh CSRF/Accept/Content-Type
    headers through a wrapper; missing tokens send no request, no tokens escape,
    redirects are not followed, body timeouts are bounded, and browser/timeout
    ownership is preserved. All read endpoint callers still share the behavior.
11. Explicit rejection, unknown-outcome writes, acknowledged-but-unverified saves,
    and verified-but-cleanup-failed saves
    writes expose the specified safe errors with at most one PUT. No retries or
    rollback occur even when error responses or timeout restoration are unusual.
12. Invalid posted records warn/skip with valid results, including all-rejected
    collections; malformed Pending/envelopes/network/identity-integrity errors
    remain fatal. Optional diagnostics are atomic/private, correctly marked
    COMPLETE/PARTIAL/neither, and never used as cache. Write failures are tested.

## Evidence and limits

Authenticated Chrome discovery on 2026-12-19 and prior spec 003 research showed:

| Observation | Evidence scope |
| --- | --- |
| Full seven-field PUT works; merchant-only partial body returns 500 | Manual test; no fields changed after failed partial PUT |
| Plain init headers became numeric names and PUT returned 403 | Both requests had browser cookies; malformed CSRF header invalidated the payload test |
| Current window._CSRF matches UI writes; native Headers/Request works through page wrapper | Exact GET script and subsequent full PUTs succeeded without copied tokens/iframe |
| Manual transactions can have assigned or null accountId | Full accountless merchant edit succeeded; original text/account restored |
| Merchant/note/check-number empty strings normalize to null | Response plus independent GET; check numbers preserve leading zeros |
| Future date accepted and required/nonzero amount enforced by UI | User screenshots/request evidence; not generalized server validation claims |
| Merchant maxlength is 300 | Read-only DOM inspection; selected client limit |
| Note-only single allocations regenerate IDs | Manual and bank-synced samples; other fields preserved |
| Split note-only changes regenerate both IDs | Bank-synced two-allocation sample, including whole=False; content preserved |
| Split merchant updates propagate to allocation merchants and regenerate IDs | Two successful names; all other fields preserved; original note/name restored |
| PUT response can have null description while detail GET retains it | Do not use PUT body as authoritative result |
| UI refreshes findByDateRange after PUT and polls while idle | Observed refresh about 219 ms after PUT; subsequent requests about 60 seconds apart |
| Restore uses separate PUT /app/api/transactions/restore with ID array | User request plus active detail readback; lifecycle API deferred to issue #21 |

The observed idle interval is consistent with an approximately 60-second UI poll,
not a guaranteed upstream schedule. This library does not reproduce UI polling
or list refreshes: it uses the single post-write detail GET defined above to
verify a save.

The interrupted harness experiment was resolved by a fresh read after login:
its probe note had not persisted, then the allocated tests completed successfully.
Assistant-driven temporary text/account setups were restored and verified;
allocation IDs necessarily changed on saves. A user-driven single-allocation DQ
note was left as supplied by the user; no restoration is claimed for that step.
No raw HARs, credentials, or real account fixtures are committed.

These observations are feasibility/contract evidence, not tests of spec 004's
unwritten implementation. Historical 003 validation was 69 unit tests and 19
local Chrome checks, with a separate read-only live probe; rerun appropriate
checks after implementation. Additional upstream variants, Windows/Firefox live
writes, server text limits beyond observed UI constraints, and atomic concurrency
protection remain unverified. No further live writes are required for this MVP.

## Implementation validation (2026-12-19)

The public method and model/error exports are implemented in everydollar_api.py.
Private models/parsing/snapshots are in _transaction_models.py, collection reads
and diagnostics in _transactions.py, and mutation validation/transport/readback
in _transaction_updates.py. No dependency or login/add behavior was changed.

- `python -W error -m unittest discover -s tests -p 'test*.py' -v` passed
  **100 tests** on local macOS/Python 3.14.5: 34 read tests, 6 model tests,
  19 update tests, and the 41 existing browser/login/add/wait tests.
- `python -W error tests/browser_read_transport.py --driver <local-driver>`
  passed **19 GET and 16 PUT** headless Chrome checks against invented localhost
  responses, including actual headers, fresh tokens, wrappers, status/content
  outcomes, redirects, and slow-body/network failures. No live account calls.
- Independent read-path and mutation-path reviews have no outstanding findings.
  Review caught a derived-type override edge case; strict sign consistency and
  a regression test now cover it, along with sNaN, equal-valued wrong money types,
  and correcting a historical zero amount.
- Earlier authenticated research above remains separate from implementation
  validation. The final runtime implementation was not exercised on live accounts.

[Plan](plan.md) records the delivered design and validation approach;
[tasks](tasks.md) records actual completion. Current-head CI and publication
state are recorded in [PR #22](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/22).
Deferred allocation editing, account edits, and lifecycle APIs remain outside
this implementation. The GET-to-PUT concurrency window and untested live
Firefox/Windows variants remain explicit limitations.
