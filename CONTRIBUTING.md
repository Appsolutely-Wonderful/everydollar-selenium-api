# Contributing

## Fork and create a branch

Fork the [upstream repository](https://github.com/Appsolutely-Wonderful/everydollar-selenium-api)
on GitHub, then clone your fork and configure the upstream remote:

```bash
git clone https://github.com/YOUR-USERNAME/everydollar-selenium-api.git
cd everydollar-selenium-api
git remote add upstream https://github.com/Appsolutely-Wonderful/everydollar-selenium-api.git
git fetch upstream
git switch -c NNN-feature-name upstream/main
```

Replace `YOUR-USERNAME` and `NNN-feature-name` with your fork owner and feature
branch name. If you already have a checkout, inspect its working tree and reuse
its existing remotes rather than repeating setup. Preserve unrelated changes.
Use a Git credential helper or GitHub CLI authentication; keep credentials out
of remote URLs and committed files.

Follow the [development guide](docs/DEVELOPMENT.md) to install mise, run
`mise trust` once per checkout, set up dependencies with `mise run setup`, run
`mise run test`, check browsers, and review packaging status.

## Specify the change

Feature artifacts live under `specs/<NNN>-<feature-name>/`, with a matching branch:

- `spec.md`: user needs, requirements, and measurable success criteria.
- `plan.md`: technical decisions, compatibility constraints, and validation evidence.
- `tasks.md`: ordered implementation steps and their completion status.

Choose the next available repository-local feature number; GitHub issue numbers
do not determine it. Link relevant issues by full URL, including their repository.
Follow the project [constitution](.specify/memory/constitution.md). Keep artifacts
aligned with agreed behavior and mark tasks complete only after doing the work.

Work through requirements, clarification as needed, planning, tasks, consistency
review, and implementation. These documents follow Spec Kit conventions, but its
command integrations have not been installed; the files alone do not enable
slash commands.

## Validate and open a pull request

Keep changes focused and preserve existing public behavior unless the feature
explicitly changes it. Add tests for new behavior and run the relevant tests
described in the development guide. Do not run the live `test.py` example as
automated validation: it creates real transactions.

Use the repository's `.editorconfig` settings: UTF-8, LF endings, a final
newline, four-space Python indentation, and two-space YAML/JSON indentation.
The 120-character width follows the existing workspace convention; this is not
a claim of full Google Python style enforcement. Preserve intentional Markdown
hard line breaks and avoid unrelated reformatting.

Inspect the changes before committing:

```bash
git diff --check
git diff
git status --short
```

New untracked files do not appear in `git diff`; review them too. Never commit
credentials, browser profiles, or private account data.

Commit the intended files and push your feature branch to your fork. Open a pull
request targeting the upstream repository's `main` branch. Include:

- The problem, resulting behavior, and relevant issue/spec links.
- Test commands and actual results.
- Browser/driver versions for real-browser checks and any unverified combinations.
- Material compatibility limitations or dependency changes.

Distinguish mocked tests from real-browser and live-site validation. Update the
specification artifacts when review changes the agreed behavior.
