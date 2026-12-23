# Implementation Plan: Update transactions

**Status**: Implemented and validated locally; publication/CI are tracked in PR #22.
Earlier live research is recorded separately from current runtime validation.
**Contract**: [spec.md](spec.md).  **Prerequisite**: spec 003 at `1eefe38`
([PR #19](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/pull/19));
this plans only the update portion of [issue #10](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/10).
Delete/restore remains [issue #21](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api/issues/21).

## Delivery surface and compatibility

Implement on the `004-update-transactions` branch after its spec-003 base is
available. The smallest complete surface is:

- `_transaction_models.py`: keep the existing dataclass constructor/field
  contract, add manual/synced/pending subclasses, strict parsing, and immutable
  snapshots shared by readers and updates.
- `_transactions.py`: retain bounded GET transport, collection reads,
  filtering/enrichment, and safe rejected-record diagnostics.
- `_transaction_updates.py`: isolate the bounded PUT transport, public update
  errors, validation, conflict checks, and verified save orchestration.
- `everydollar_api.py`: re-export the base/subtypes and public write errors,
  and add `EveryDollarAPI.update_transaction(transaction)`. Keep
  `get_transactions` and all of its keyword-only arguments unchanged.
- `tests/test_read_transactions.py`: update the nullable-merchant and subtype
  expectations; retain the public-base `isinstance` compatibility assertion.
- `tests/test_update_transactions.py`: add invented fixtures and mocked browser
  request/response coverage for the read-edit-write contract and all write
  outcomes. Extend `tests/browser_read_transport.py` with local-only GET/PUT
  wire tests.
- `README.md` and `docs/DEVELOPMENT.md`: document the read-edit-update workflow,
  public errors, no-live-write testing policy, and private diagnostic semantics.
  Keep this feature directory's spec/tasks/evidence aligned; tasks are not
  complete until code and validation actually finish.

No dependency, HTTP client, cache, CLI, transaction-creation change, update
options object, `TransactionUpdate` dataclass, automatic retry/rollback, or
automatic delete/restore API is required.

The private model/update modules separate shared data from collection reads and
mutations, allowing independent implementation without changing public imports.
They do not introduce an arbitrary HTTP client or additional dependencies.

Existing callers continue to import and use `Transaction`. Returned posted
objects are now its compatible subtypes; `merchant` becomes `str | None`, so
the existing title filter must use `(merchant or '').casefold()`. This preserves
casefold substring behavior, including an empty query matching a null merchant,
without trimming whitespace. Subtype equality/constructor-related test
expectations must change only where the new read contract requires it.

## Model and parser changes

1. Keep `Transaction` as the shared read/edit base and add the three
   dataclass subtypes. Parse a posted row with non-empty string
   `bankTransactionId` as `SyncedTransaction`, explicit JSON `null` as
   `ManualTransaction`, and a valid row from the separate Pending endpoint as
   `PendingTransaction`. Do not return an unclassified generic base object.
2. Require every existing editable source key on posted reads, accepting an
   explicit `null` for nullable text fields only. Amount/date stay required and
   non-null. The existing list already supplies the
   editable fields, so do not add loaded-field flags or require details just to
   establish editability. Preserve current base fields for external read users.
3. At deserialization, attach an immutable, deep value snapshot excluded from
   init, repr, and comparison. It records editable and protected values,
   including allocations, identity and account/bank metadata. Attach/rebuild it
   after account enrichment, so library-owned enrichment is not later mistaken
   for a caller modification. Manually built/untracked objects lacking a valid
   snapshot fail before any request.
4. Continue to derive `type` from signed amount; it is never independently
   writable. Require a non-null finite `Decimal`, nonzero, and exactly cent
   precise for an update. Encode the signed amount as safe integer cents and
   date as `YYYY-MM-DD`; future dates are allowed. Empty strings explicitly
   clear merchant/note/check number; an unchanged read None is preserved, while
   assigning a new None to clear an existing value is invalid input.
   Enforce merchant's 300 UTF-16-code-unit UI limit while preserving whitespace.
5. Compare every protected snapshot value before fetching by ID, including the
   ID itself, accounts, description, bank identifiers, and allocations. A
   caller cannot redirect a fetch/write by changing `id`, nor silently modify a
   protected/deferred value. Use built-in `TypeError` for wrong Python input and
   `ValueError` for invalid values, protected changes, ineligible state, or a
   missing original snapshot.

## Shared browser transport and write outcomes

Use the spec-003 browser-only pattern: on each GET and PUT, require the exact
EveryDollar origin, read non-blank `window._CSRF` in browser JavaScript, then
construct native `Headers` and `Request` with same-origin credentials. GETs
send `Accept: application/json`; PUTs also send JSON content type. Do not move
cookies, CSRF tokens, URLs containing private query data, response bodies, or
browser exceptions into Python diagnostics/logs. Native Request construction is
necessary because the page wrapper corrupts plain init headers.

Retain the caller's Selenium script timeout and browser ownership. Restore the
timeout in finally, but if restoration fails after a dispatched PUT, it must not
mask the already-determined write result.

Define and re-export from the public module:

- `TransactionConflictError(RuntimeError)` for a detected client-side
  pre-write conflict.
- `TransactionWriteError(RuntimeError)` with safe `outcome` (`rejected`,
  `unknown`, `unverified`, or `applied`), `stage` (`put`, `verify`, or `cleanup`), and `status`
  (`int | None`). Its messages/attributes exclude raw bodies, tokens, IDs, and
  chained browser exceptions.

Keep pre-write GET's established `PermissionError`, `TimeoutError`, and
`RuntimeError` behavior. Missing CSRF before dispatch is `PermissionError`.
For a PUT, explicit 4xx except 408 (including 401/403/409/422/429) is a
`rejected` `TransactionWriteError`; 408, 5xx, transport/timeout and unsafe
redirect outcomes are `unknown`. Acknowledged 200/204 proceeds to verification;
202 and every other unexpected status is `unknown`. A 200 reply must have valid
JSON content, while 204 permits no body; HTML/malformed/untrusted 200 replies
remain unknown and raw PUT bodies stay browser-side. Verification GET failure,
parse/identity/lifecycle incompatibility, or semantic mismatch is `unverified`.
Never retry or roll back a PUT and never claim server-side atomic/CAS behavior.
If write and readback succeeded but timeout restoration fails, use outcome
`applied`, stage `cleanup`, so callers know the saved change must not be repeated.
When another write error already exists, retain its original outcome and stage
rather than replacing it with a timeout-restoration error.

## Update sequence

1. Validate the public argument and original snapshot before browser work.
   Pending and Deleted objects are rejected; only posted New/Tracked manual or
   synced objects can proceed. Compute changed editable fields from the
   baseline, using documented empty/null equivalence. A true no-op returns the
   original object with zero requests, after state/snapshot/protected checks.
2. Detail-GET the original identity once. Require matching identity, not
   deleted, and a compatible current posted origin; do not issue a separate
   origin request. Compare each caller-edited field with its baseline. If the
   fresh value changed, raise `TransactionConflictError` before PUT; untouched
   fresh values are preserved.
3. If the fresh transaction has allocations and caller changes amount, date, or
   derived sign/type, log a value-free warning and raise `NotImplementedError`
   before PUT. Metadata-only merchant/note/check-number changes remain allowed.
4. Build exactly one full payload from the fresh detail, overlaying only valid
   caller edits: `amount`, `date`, `merchant`, `note`, `checkNumber`,
   `allocations`, and `accountId` (from `bankAccountId`, including null). Do
   not serialize identifiers, description, bank fields, model snapshots, or
   caller-changed protected values.
5. PUT once, then after 200/204 detail-GET once. This normal path has at most
   three requests (fresh GET, PUT, verify GET). Parse verification as a fresh
   eligible manual/synced subtype and attach a new baseline; never rebase the
   supplied caller object in place.
6. Verify requested changed fields with null/empty canonical equivalence and
   preserve fresh untouched values. For allocations, allow regenerated IDs and
   a nested allocation merchant to follow a parent merchant edit. Require the
   same count/order and all other allocation attributes, financial values,
   dates, links, budget assignment, labels and `whole` values unchanged. For a
   note/check-only edit, allocation differences may be IDs only.

## Partial-read diagnostics

Modify the spec-003 posted-list/detail parser so an individually malformed or
unclassifiable posted list or detail row is warned and skipped, while other
valid posted rows continue. Pending malformed rows, malformed envelopes,
duplicate conflicts, network/auth/rate failures, and out-of-month rows remain
hard failures. Do not invent an unknown base transaction.

When `save_responses=True`, retain atomic private monthly captures under ignored
`artifacts/transactions/run-*`, then atomically write
numbered files such as `rejected-records-0001.json` for each skipped posted row,
incrementing the index monotonically within a run so records cannot overwrite
one another. Each file has fixed stage/reason and that one offending row.
Capture no headers, cookies, CSRF values, URLs,
login-local data, or Python exception objects. Capture failure remains `OSError`.
All-success reads write `COMPLETE`; successful reads with skips write a `PARTIAL`
manifest with safe stage/count/reason values but no COMPLETE marker; a hard
failure writes neither completion marker. Captures are never a cache. Normal
update calls add only safe aggregate warnings and no new per-write persistence
option.

## Validation plan

Use invented rows and temporary artifact directories only; no CI or local test
performs an EveryDollar write. Start with focused unittest modules, then run the
repository's full unit suite with warnings treated as errors, inspect the final
diff, and check documentation links. Historical spec-003 evidence (69 unit and
19 local-Chrome checks) is not validation for this feature.

Add focused assertions for:

- subtype selection, nullable merchant filtering, valid Pending behavior,
  skipped posted diagnostics versus all hard-failure boundaries, capture markers
  and atomic/OSError behavior;
- snapshots, manual-object rejection, protected nested mutation/ID protection,
  no-op zero-request behavior, nullable clear semantics, UTF-16 merchant size,
  Decimal/date validation and safe cent JSON conversion;
- fresh-detail overlay, conflict detection, allocation restriction/warning,
  one-PUT/no-retry sequencing, refreshed subtype/baseline, and semantic
  verification that accepts regenerated allocation IDs and merchant propagation
  but rejects every other allocation drift;
- each public error class/outcome/status, authentication and CSRF pre-dispatch
  failures, ambiguous PUT outcomes, failed verification, and timeout/browser
  restoration behavior.

Extend the opt-in local Chrome fixture to prove actual GET/PUT named request
headers, fresh CSRF rotation, wrapper resistance, JSON request body, manual
redirect handling, unknown write outcome with one PUT/no automatic follow-up,
and browser cleanup. It remains an unauthenticated localhost fixture, not live
service evidence.

With the project environment active, the planned commands are:

```sh
python -W error -m unittest discover -s tests -p 'test_read_transactions.py' -v
python -W error -m unittest discover -s tests -p 'test_update_transactions.py' -v
python -W error -m unittest discover -s tests -p 'test*.py' -v
python -W error tests/browser_read_transport.py --driver /path/to/chromedriver
git diff --check
```

`mise run test` is the repository's configured full-suite equivalent. The direct
Python commands above were used with the existing virtual environment; current
implementation evidence is recorded in spec.md rather than inferred from the
earlier planning-only checks.

## Constitution check and known limits

This plan preserves existing imports and the `get_transactions` signature,
uses the authenticated Selenium session and standard-library dataclasses only,
and isolates tests to invented data/local browser traffic. Private raw financial
captures remain opt-in and ignored. Native Windows and Firefox execution are
still unverified; existing portable path/driver conventions remain unchanged.
No constitution exception is required.

The nullable merchant, returned subtypes, and warning/skip behavior for individual
posted records are intentional, user-approved read-contract changes in spec 004.
Update the affected spec 003 read documentation during implementation; do not
describe its previous all-or-nothing parsing rule as unchanged.

The upstream samples establish the selected full-payload workflow, null/empty
normalization, and allocation-ID regeneration, not all server validation rules
or a transaction-wide atomic concurrency guarantee. The implementation provides
only local pre-write conflict detection and a verified/ambiguous outcome boundary.
No further live discovery or live writes are required for planned implementation.

## Planning validation (2026-12-19)

Checked local Markdown links, fence balance, Python example syntax, whitespace,
and the 12 acceptance criteria across the spec, plan, tasks, and constitution.
Confirmed runtime/tests/config files are unchanged and implementation tasks are
unchecked. Terra's independent consistency pass identified ambiguous diagnostic
file numbering; the plan now explicitly requires a unique monotonic per-run
index matching the spec. No runtime suite was run for this documentation-only
change, and no runtime implementation is claimed.
