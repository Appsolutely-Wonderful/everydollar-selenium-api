# Tasks: EveryDollar login

**Input**: [spec.md](spec.md) and [plan.md](plan.md)

- [X] Record issue #12, observed controls, recovery sequence, and remaining
  live-site assumptions; build on prerequisite PR #13 in the direct feature branch.
- [X] Restore sanitized email/password fixtures and staged login implementation.
- [X] Cover ordered credential entry, usable fields/actions, delayed transitions,
  optional dialogs, recovery, current tab state, legacy navigation, and timeouts.
- [X] Validate selectors and staged navigation with an available real browser
  against local fixtures only.
- [X] Run the full mise test task with warnings treated as errors and record results.
- [X] Update README/development guidance and reconcile final validation evidence.
- [X] Review final diff, local documentation links, public signature, constructor,
  and dependency-pin preservation.

The site inspector and its portable capture workflow are complete in PR #13.
Automated live account validation is deferred; contributors provide no credentials.

- [X] Replace the intercepted recovery-button click with one direct budget
  navigation after recovery is detected, while retaining authenticated readiness.
- [X] Retry login-control clicks obstructed by temporary overlays using real
  Selenium clicks, re-location, and bounded waits; verify with real local canvases.

- [X] Record the user's optional 2026-12-16 macOS/Chrome 159.0.8154.108 live
  check: successful login and confirmed navigation straight to the budget screen.
- [X] Replace scheduler-sensitive test waits with shared configurable millisecond
  waits; cover slow scheduling, early return, retries, and timeout behavior.
