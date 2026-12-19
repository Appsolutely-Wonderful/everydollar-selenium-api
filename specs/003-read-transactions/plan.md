# Implementation Plan: Read transactions

**Status**: Implemented and pushed; draft PR #19 updated. Validation scope is recorded in spec.md.
**Contract**: [spec.md](spec.md), settled 2026-12-18.

## Delivery and file scope

Work directly on 003-read-transactions, based on the updated
001-every-dollar-login branch containing specs 001/002 and the shared skill.
Draft PR #19 (3/N) includes PR #14 and merged PR #13 as a soft stack;
keep the transaction implementation out of PR #14. Synchronize all stack tables when updating it,
merge bottom-to-top, and reference issue #10 without closing its update scope.

Expected implementation surface:

- everydollar_api.py: public get_transactions and re-exported read dataclasses;
  preserve constructor/login/add behavior.
- _transactions.py: internal read models, ranges, validation, GET transport,
  orchestration and diagnostic captures.
- tests/test_read_transactions.py: generated synthetic fixtures and contract/
  failure coverage; tests/browser_read_transport.py for opt-in local Chrome
  transport checks. No raw HAR/account data.
- README.md and docs/DEVELOPMENT.md: method/model examples, GET-only access,
  browser auth, cache headers, diagnostic captures, and validation gaps.
- This spec directory: keep task/evidence records current.

No new dependency, generic HTTP framework, browser interception, CLI changes,
write methods, create modernization, cache invalidation, or new CI matrix.

## Implementation sequence

1. Add date/Decimal read dataclasses and pure month/YTD validation. Omission is
   months=None; default is one month. Capture local today once. Validate every
   option before browser/network actions. Set deterministic date-desc/source/id
   ordering and documented Pending UTC date semantics.
2. Add minimal asynchronous browser GET transport using fixed same-origin paths,
   credentials='same-origin', default HTTP cache mode, manual redirect handling,
   AbortController, validated JSON/status, and safe error categories. Bound each
   request by self.timeout; restore Selenium's prior script timeout in finally.
   No retries or credential extraction. Leave driver lifetime to the caller.
3. For posted/all statuses, retrieve months sequentially newest-to-oldest with
   inclusive one-month bounds; current month ends today. Validate list envelope,
   records/range, and deduplicate exact records by source/id. Classify deleted
   before allocated/unallocated, then filter date/status/merchant.
4. By default return monthly fields without posted detail GETs. With
   include_details=True, fetch every matching unique posted detail once,
   sequentially, with matching identity. Details are authoritative; reapply
   filters if fields changed. Fail on required detail failures without fallback.
5. For pending/all, fetch Pending once; normalize UTC timestamp/date, endpoint
   fields and unavailable values. Do not call posted detail endpoints for these
   IDs. Filter locally and namespace identity by source.
6. With include_accounts=True, fetch accounts once if final results exist, join
   by string id, enrich names/institution and preserve missing joins as None.
   Default False skips the request and leaves names None while preserving IDs.
   Keep this independent of include_details=False. Sort final results.
7. Add opt-in monthly diagnostic captures to unique run directories, UTF-8 atomic
   files, and a COMPLETE marker only after successful full processing. No captures
   for Pending-only calls, no auth data, no reuse. Write failure raises OSError.
8. Document the settled method/model and run focused/full validation. Update
   task status and actual evidence without claiming unavailable platform tests.

## Fixture and test plan

Build minimal synthetic lists/details/accounts/Pending responses with invented
IDs and generic merchants. Include empty, New, single allocation, whole=False
split, deleted with/without allocations, restored, cleared allocations, signed
income/expense/zero, null optional fields, and duplicate/conflicting records.
The source examples establish shapes, not permission to commit account data.

Use mocked execute_async_script transport tests plus pure range/model assertions.
Verify calls, ordering and failure boundaries in tests/test_read_transactions.py;
keep fixtures small and generate high-volume rows inside tests. Cover leap/year
boundaries, historical month, YTD conflicts, UTC Pending dates, accounts missing
joins, detail changes, malformed schema, auth/rate-limit/HTTP/timeouts and safe
messages, script-timeout restoration, and every no-partial-return path.

For save_responses, use temporary directories to verify no-write default, range
filenames, atomic UTF-8 JSON, unique runs, lazy directory creation and COMPLETE
marker behavior. Ensure files are never used as a cache. Do not add an output
configuration subsystem just for tests.

Use an available real browser with a temporary local HTTP fixture to exercise
async fetch, JSON body/timeout/redirect handling and browser cleanup as practical.
This is separate from live EveryDollar validation. Run focused tests first,
then mise run test with warnings as errors, inspect final diff and links.

## Settled research and accepted limits

Status lifecycle, split behavior, stable posted IDs, detail enrichment, Pending
schema, accounts joins and monthly usage policy are recorded in spec.md. The
167 New count matched the live UI. Live exported samples cover approximately
200 transactions/month (maximum observed 197); upstream maximum counts and
silent truncation cannot be guaranteed. Treat a valid monthly response as
complete under the observed contract, do not invent pagination or widen ranges.
No live 1k/5k/10k account experiments are required. Test large synthetic data
locally without claiming upstream capacity.

The earlier successful same-origin Chrome fetch establishes feasibility only.
Future method correctness needs its own tests. Native Windows/Firefox and
expired-session live behavior remain explicit gaps. No more account edits or
live research are required before implementation.

## Constitution check before review (2026-12-18)

- Existing constructor, login, and add methods remain unchanged; the public
  read method and re-exported models are additive.
- The implementation uses the existing authenticated Selenium session and
  standard-library helpers, with no new dependency or application coupling.
- Automated tests use invented data and mocked/local browser responses; live
  evidence remains separate. Private captures remain opt-in and ignored.
- Native paths and atomic capture replacement preserve the portable design;
  actual Windows/Firefox execution remains unverified.
- Spec, plan, tasks, usage documentation, and validation evidence describe the
  same settled contract. No constitution exception is required.

## CSRF follow-up (2026-12-19)

Read `window._CSRF` inside the existing shared async transport on every GET and
require a non-blank string after the unchanged exact-origin check. Return the
existing session error before any request if the token is unavailable. Construct
native Headers/Request objects and pass the Request to fetch so the page's wrapper
does not turn init-header pairs into numeric header names. Do not pass tokens to
Python, captures, exception messages, or logs. Retain all timeout, redirect,
response validation, caching, and browser ownership behavior.

This applies once to all endpoint callers without changing the public signature
or introducing a dependency. It adds an explicit page-token session prerequisite;
it does not claim read endpoints require CSRF validation server-side. The
constitution permits this scoped behavior change, and its privacy/testing
principles remain satisfied. Validation evidence is recorded in spec.md.
