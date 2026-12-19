# Tasks: Read transactions

## Planning complete

- [X] Create local 003-read-transactions from combined specs 001/002.
- [X] Inspect virtualized rows, month headers, and detail controls.
- [X] Demonstrate same-origin list/detail GETs in authenticated Selenium Chrome.
- [X] Set monthly sequential list policy and accepted unknown upstream limits.
- [X] Record approximately 200/month sample scale and New count/UI comparison.
- [X] Confirm New/Tracked/Deleted and restore/clear lifecycle, including splits.
- [X] Establish separate Pending endpoint/schema and account-name joins.
- [X] Set exact signature/defaults, month/YTD/history validation and title filters.
- [X] Set read dataclass fields/types, signed Decimal, nulls and Pending UTC dates.
- [X] Define opt-in sequential detail GETs and independent account-name enrichment.
- [X] Define deterministic ordering, identity, errors/timeouts and no partial return.
- [X] Honor upstream HTTP caching; define optional non-reused response captures.
- [X] Define synthetic fixtures, local-browser checks, and scope boundaries.

## Implementation

- [X] Implement read dataclasses, pure ranges/argument validation and filters.
- [X] Implement bounded same-origin GET transport and safe response validation.
- [X] Implement monthly lists with optional include_details=False enrichment.
- [X] Implement Pending once per call, UTC dates and source-scoped identities.
- [X] Implement optional include_accounts=False lookup and deterministic ordering.
- [X] Implement optional atomic monthly captures with successful-run marker.
- [X] Add synthetic fixtures/tests for happy paths, lifecycle and failures.
- [X] Validate large synthetic months without live load/capacity claims.
- [X] Run focused and full mise tests plus practical local-browser checks.
- [X] Update usage/model docs and actual evidence; inspect final diff and links.
- [X] Commit/push the implementation and update existing draft PR #19;
      synchronize stack tables and leave issue #10 open for its update scope.

## Delivery evidence (2026-12-18)

- Implementation commit `e9c7cb0` is pushed to `003-read-transactions`.
- Shared skill commit `8c40b75` is pushed to `001-every-dollar-login` and
  inherited by spec 003; the transaction implementation is not in PR #14.
- PR #19 is open as a draft with implementation, validation, and limits documented.
- Stack tables on PRs #13, #14, and #19 are synchronized; #13 is merged,
  while #14 must merge before #19.
- Issue #10 remains open for transaction updates. No PR was merged by this work.
- Local `000-github-automation` was deleted after verifying its commits are
  contained in the login branch; the remote branch was preserved.

## CSRF follow-up (2026-12-19)

- [X] Attach the current browser-only `window._CSRF` token to every shared GET.
- [X] Reject unavailable/invalid tokens before requests using the session error.
- [X] Preserve the strict origin, timeout, redirect, privacy, and cache safeguards.
- [X] Exercise fresh tokens, invalid tokens without network access, and wrapped
      fetch headers in the local Chrome fixture; all 19 checks passed.
- [X] Run full unittest discovery with warnings as errors; all 69 tests passed.
- [X] Verify the exact revised script with one authenticated read-only Chrome GET.
- [X] Update contract, implementation plan, and development guidance.

Earlier delivery entries above are historical. Current branch/CI/publication
status is maintained in PR #19; no merge is claimed by this follow-up.
