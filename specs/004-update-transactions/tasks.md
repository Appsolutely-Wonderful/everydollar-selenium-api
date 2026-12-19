# Tasks: Update transactions

## Planning and research

- [X] Review the existing read API, transaction models, tests, and development guidance.
- [X] Confirm the update contract and upstream behavior recorded in the feature specification.
- [X] Settle error outcomes, rejected-record diagnostics, acceptance criteria, and the implementation plan; keep [spec.md](spec.md) as the behavior authority.
- [X] Integrate the parallel document writes, review contract consistency, and validate local links, example syntax, whitespace, and unchanged runtime files.

## Models and read support

- [X] Extend the existing `Transaction` base with `ManualTransaction`, `SyncedTransaction`, and read-only `PendingTransaction` dataclasses; preserve existing imports and positional/keyword contracts.
- [X] Add an immutable private original-value snapshot excluded from initialization, representation, and equality; capture protected nested values after account enrichment.
- [X] Parse posted and pending records into their proper subtypes with required editable keys, exact Decimal cents, source identity, and derived type; warn and skip malformed individual posted records while preserving hard failures for malformed pending data, envelopes, conflicting duplicates, and transport errors.
- [X] Enforce editable-field validation and protected-field checks, including finite nonzero cent-exact amounts, calendar dates, text clearing, merchant UTF-16 length and nullable filtering, allocation immutability, and rejection of untracked manually constructed objects.

## Read diagnostics

- [X] Reuse existing `save_responses=True` capture behavior for atomic monthly raw responses and numbered rejected-record diagnostics; keep captures private, omit secrets and request metadata, and do not add an update-capture option.
- [X] Write a clean-run `COMPLETE` marker only when there are no skipped records; report aggregate safe counts/reasons and mark successful runs with skips as `PARTIAL`; ensure hard failures produce no completion marker.

## Update transport

- [X] Add bounded same-origin browser `fetch()` transport using native `Headers`/`Request`, same-origin credentials, current `window._CSRF` per request, manual redirect handling, and timeout restoration with explicit cleanup outcomes.
- [X] Implement full seven-field JSON PUT payload encoding with integer cents and preserved account/allocation values; reject unsafe numbers and bound request/response processing.
- [X] Map write outcomes to `TransactionWriteError` with stage/status and rejected/unknown/unverified/applied outcomes; classify conflicts separately and avoid exposing raw bodies, tokens, or browser exceptions. Retain the known write outcome if timeout cleanup fails.

## Update workflow

- [X] Implement `update_transaction(transaction)` with local validation/protected checks first and no requests for a no-op.
- [X] Fetch fresh detail, require matching identity and active New/Tracked status, detect conflicts only on caller-edited fields, and preserve server changes to untouched fields.
- [X] Reject unsupported amount/date/type changes when fresh allocations exist; overlay allowed edits onto fresh detail and send at most one PUT, preserving allocations semantically.
- [X] After acknowledged 200/204, fetch and validate detail; tolerate regenerated allocation IDs and merchant propagation only when applicable, reject other unexpected changes, and return the refreshed subtype without mutating the input baseline.
- [X] Keep Pending and Deleted transactions out of mutation; do not restore or retry writes automatically.

## Tests and validation

- [X] Add focused synthetic tests for subtype parsing, snapshots, protected edits, field validation, filtering, malformed-row skips, diagnostics, and existing hard-failure behavior.
- [X] Add mocked update tests for no-op, conflicts, untouched server changes, allocated restrictions, exact full payload, status/error outcomes, one-PUT maximum, readback verification, and refreshed subtype return.
- [X] Add browser transport fixture checks for same-origin headers/current CSRF, redirect and timeout behavior, bounded response handling, and Selenium timeout restoration.
- [X] Run the focused and full test commands from [plan.md](plan.md); automated tests use mocks/localhost only. No further live writes are required; any later manual live mutation requires user authorization and explicit restoration/evidence.

## Documentation and review

- [X] Update API usage/model docs, affected spec 003 read-contract records, and development guidance for the shared hierarchy, edit workflow, validation, diagnostics, errors, and limitations.
- [X] Recheck the constitution, spec/plan/task consistency, public compatibility, privacy boundaries, final diff, links, and whitespace; mark tasks complete only after verified.

## Implementation evidence (2026-12-19)

- Full warnings-as-errors unit discovery: 100 tests passed.
- Local Chrome fixture: 19 GET and 16 PUT checks passed against invented data.
- Independent read and mutation reviews completed; no outstanding findings.
- No authenticated live writes were performed for implementation validation.
- Commit, PR readiness, and exact-head CI results are recorded in PR #22.
