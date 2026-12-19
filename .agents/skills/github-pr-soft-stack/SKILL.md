---
name: github-pr-soft-stack
description: >-
  Create or maintain a soft stack of GitHub pull requests with synchronized
  title numbering, stack tables, dependencies, and focused review comparisons.
  Use when adding a PR to a series, updating stack summaries or titles, or
  reconciling the series after a PR merges. Works independently of feature specs.
---

# GitHub PR Soft Stack

Maintain a reviewable series of PRs whose later branches include earlier work.
Each PR may target the same upstream base, so its full diff can include prerequisite
changes. Make the introduced scope and review order explicit.

## Establish the actual series

- Read applicable AGENTS.md instructions. Before any local Git change, inspect
  status, branches, and worktrees; preserve unrelated work.
- Verify the upstream repository and each PR's current title, body, state,
  draft status, base, head repository, branch, and commit. For fork PRs, explicitly
  target the upstream repository in GitHub commands rather than assuming origin.
- Determine series membership from the user's scope, existing tables, and branch
  ancestry. Do not group unrelated PRs merely because they share an author.
- Identify inherited changes and the changes introduced by each PR. Verify
  prerequisite merge states live rather than inferring them from local branches.
- Avoid printing credential-bearing remote URLs or authentication values.

## Number titles using the known total

Use `[position/total] <concrete change summary>` for open PR titles.

- Positions follow dependency and merge order, starting at 1.
- The denominator counts the PRs currently known in this series, including merged
  prerequisites. It is not the number of open PRs or an estimate of future work.
- For three known PRs, use `[1/3]`, `[2/3]`, and `[3/3]` as applicable.
  Do not use a literal `N` or `TBD` in title numbering.
- When a fourth PR joins, update every open PR's denominator to 4 and give the
  new PR `[4/4]`. Keep existing positions when prerequisites merge.
- Preserve the descriptive title text unless the delivered scope has changed.
- Leave merged PR titles and descriptions unchanged unless their update is
  requested. Keep their entries accurate in the open PRs' tables.

## Synchronize the stack tables

Put a `Soft-Stack` section near the start of every open PR description. State the
known total and review/merge in ascending order. Use these columns:

| Order | Pull request | Changes introduced by this PR | Lower PRs included |
| --- | --- | --- | --- |

- Use plain integer order values: `1`, `2`, `3`, ascending. No denominators.
- Link each PR, identify the current PR with `(this PR)`, and mark merged entries.
- Describe each PR's own contribution, separating inherited work. Identify draft
  or planning-only scope accurately; do not infer readiness from implementation.
- Link included prerequisite PRs, or use `None` for the first entry. Distinguish
  changes inherited in branch history from prerequisites already merged upstream.
- Keep membership, order, scope, and merge states consistent across all open
  PRs; only the current-PR marker differs.
- Adding a PR updates all open titles and tables together. A merged PR stays in
  the table and total; merging does not renumber the remaining series.
- If a PR is closed without merging, replaced, or removed, establish its effect
  on dependencies before changing membership or numbering.

## Keep each PR reviewable

Explain the final behavior, introduced scope, dependencies, and validation for
someone unfamiliar with the conversation. Provide a focused comparison against
the prerequisite branch or commit when the normal base diff includes inherited
changes. Verify that comparison excludes prerequisites and includes this PR's work.

Reference an issue without closing it when the PR addresses only part of its
scope. Distinguish local tests, earlier evidence, current-head CI, and unverified
platforms or behavior. Preserve unrelated description sections and issue links.

## Apply authorized updates and verify

Stay within the requested action: metadata maintenance does not authorize branch
rewrites, pushes, merges, draft transitions, review messages, or branch deletion.
Existing authorization still applies; do not add another approval gate.

Prepare and inspect complete titles and descriptions before applying them. Use
structured API fields or `gh pr edit --body-file` to preserve Markdown and avoid
shell interpolation. Re-read live metadata before updating so concurrent edits
are not overwritten.

After updates, read the PRs back and verify titles, tables, links, scope, and
preserved draft/merge states. Confirm partially addressed issues remain open.
Report updated PR links and any partial failures; do not claim the entire stack
is synchronized if an update failed. Metadata-only changes need no runtime tests.
