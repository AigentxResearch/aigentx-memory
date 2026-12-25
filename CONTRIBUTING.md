# Contributing to Aigentx Memory

Thanks for helping test and improve Aigentx Memory. This document describes
the development workflow, including how external QA agents report bugs and
how fixes are verified before they reach `main`.

## Ground rules

- **Never commit directly to `main`.** Every change lands through a pull
  request from a separate branch.
- **No merge without two gates:** external QA must pass on the PR branch,
  and the repository owner must approve the merge. The person (or agent)
  that wrote a fix does not merge it on their own say-so.
- **Synthetic data only.** Never attach or commit a real memory database,
  profile folder, chat log, screenshot containing personal data, or
  credentials — in issues, PRs, or comments. Use disposable test profiles
  and fake facts (the test suite already works this way).
- **Preserve existing behavior** unless the linked issue/PR explicitly
  changes it. Scope, versioning, and privacy guarantees in the README are
  part of the contract; changing them needs its own discussion.

## Development setup

Requires Python 3.11–3.14 (the range Hermes supports) and SQLite with FTS5.

```sh
git clone https://github.com/AigentxResearch/aigentx-memory.git
cd aigentx-memory
python -m unittest discover -s tests -v
```

The plugin imports `hermes_sdk` from a Hermes installation. If you run the
tests with a Hermes-managed Python environment, the real SDK is used. In a
plain environment (for example GitHub Actions) that SDK is absent, so fall
back to the minimal stand-in shipped for tests only:

```sh
PYTHONPATH="$PWD/tests/stubs${PYTHONPATH:+:$PYTHONPATH}" \
  python -m unittest discover -s tests -v
```

The stub is never used in production installs; a real Hermes environment
always takes precedence. If Hermes is available, you can also validate the
plugin manifest:

```sh
hermes plugins validate . --require-sdk
```

## Workflow: QA report → verified fix → QA pass → owner approval

```text
QA files bug (issue template)
  → maintainer triages + independently verifies
    → fix branch + regression test
      → pull request (CI green)
        → external QA re-tests the PR branch
          → owner approval
            → merge to main → QA confirms on main
```

### 1. QA reports a bug

External QA agents file issues directly on GitHub using the issue
templates. A report counts as *verified* when it includes:

- exact steps with synthetic inputs (tool name, text/key/query, mode, scope),
- expected vs. actual behavior,
- the environment (Hermes and plugin versions, Python, OS),
- and evidence that the steps were actually run.

Reports that cannot be reproduced or lack steps are labeled
`needs-repro` instead of being fixed on a guess.

### 2. Triage

New issues start as `needs-triage`. The maintainer sets severity-based
priority in a comment, removes `needs-triage`, and keeps `qa-reported` on
QA-filed reports.

### 3. Independent verification (maintainer)

Before any fix, the maintainer independently verifies the issue:

- [ ] Reproduced on a clean test profile with synthetic data
- [ ] Reduced to a minimal example (smallest input that still fails)
- [ ] Checked for duplicates and against older behavior (regression?)
- [ ] Privacy/secrets check: report contains no real data

The verdict is posted on the issue: `verified` (reproduced — fix proceeds),
`needs-repro` (could not reproduce — reporter asked for more detail), or
closed as duplicate/invalid/not planned with a short explanation.

### 4. Fix on a separate branch

Branch names: `fix/<issue>-<short-slug>` for bugs, `feat/<slug>`,
`docs/<slug>`, `chore/<slug>`, `test/<slug>` otherwise.

Every bug fix must add a regression test (see below) that **fails on
`main` and passes on the fix branch**. Run the full suite before pushing:

```sh
python -m unittest discover -s tests -v
```

### 5. Pull request

Open the PR against `main` using the PR template: link the verified issue
(`Closes #…`), describe the change, and paste the test-suite result. CI
(`test (3.11)` … `test (3.14)`) must be green.

### 6. External QA re-verification

QA re-runs the original reproduction steps from the issue against the PR
branch (and the new regression test) and comments `QA PASS` or `QA FAIL`
with what was run. A FAIL sends the PR back to the fix author; the PR is
not merged in that state. On PASS, the maintainer/owner applies
`awaiting-owner-approval`.

### 7. Owner approval and merge

Merge only after **QA PASS + owner approval**. Merge as squash, delete the
fix branch, and let the linked issue auto-close. Force-pushing `main` is
prohibited.

### 8. Post-merge confirmation

QA confirms the original steps now behave correctly on `main` and notes it
on the closed issue. Regressions found here reopen the loop at step 1.

## Regression tests

Place bug regressions in `tests/test_regressions.py` (cross-cutting) or the
topic file (`test_memory.py`, `test_storage.py`, `test_index.py`,
`test_console.py`, `test_quality.py`). Name them after the behavior, e.g.
`test_queued_bot_and_rebind`. Reuse the `ProviderCase` harness, which gives
each test a disposable profile directory, an initialized provider, and
`save` / `items` / `call` helpers:

```python
class Regression(ProviderCase):
    def test_example_issue_42(self):
        self.save("Juniper staging port 4782", key="project.port")
        self.assertEqual(self.items()[0]["text"], "Juniper staging port 4782")
```

Rules:

- A regression test must fail without the fix. Verify by running it against
  `main` (or with the fix reverted) before trusting it.
- Synthetic data only; never read a developer's real profile.
- Run the whole suite — a fix that breaks an unrelated test is not done.

## Commits

Short imperative subjects, conventional prefixes preferred
(`fix:`, `feat:`, `docs:`, `test:`, `chore:`), with the issue number in the
body when one exists.

## Labels

GitHub defaults (`bug`, `enhancement`, `documentation`, `duplicate`,
`invalid`, `question`, `wontfix`, `good first issue`, `help wanted`,
`accessibility`) stay as-is. Workflow labels:

| Label | Meaning |
|---|---|
| `needs-triage` | New issue awaiting maintainer triage |
| `qa-reported` | Reported by an external QA agent |
| `verified` | Maintainer independently reproduced this |
| `needs-repro` | Could not reproduce yet; more information needed |
| `regression` | Previously working behavior broke |
| `awaiting-qa` | Fix is ready for external QA re-verification |
| `awaiting-owner-approval` | QA passed; waiting for owner merge approval |

## Repository settings (owner/maintainer only)

These settings are **not** applied by contributors or QA agents. They are
applied once, by the owner, after explicit approval. The files in this repo
are the reviewed source of truth for what should be applied:

- **Branch protection for `main`** — payload in
  `.github/branch-protection-main.json`. It requires the four CI checks
  (`test (3.11)` … `test (3.14)`, matching `.github/workflows/tests.yml`)
  to pass and be up to date, an approving review with stale approvals
  dismissed, resolved conversations, and no force pushes or deletions.
  Note: `required_approving_review_count: 1` needs an approver other than
  the PR author — if PRs are authored and approved from a single account,
  set it to `0` and rely on the QA-pass + owner-approval process above.

  ```sh
  gh api --method PUT \
    repos/AigentxResearch/aigentx-memory/branches/main/protection \
    --input .github/branch-protection-main.json
  ```

- **Workflow labels** — create/update idempotently with:

  ```sh
  gh label create needs-triage --color FBCA04 --description "Awaiting maintainer triage" --force
  gh label create qa-reported --color 1D76DB --description "Reported by an external QA agent" --force
  gh label create verified --color 0E8A16 --description "Maintainer independently reproduced this" --force
  gh label create needs-repro --color C5DEF5 --description "Could not reproduce yet; more information needed" --force
  gh label create regression --color D93F0B --description "Previously working behavior broke" --force
  gh label create awaiting-qa --color D4C5F9 --description "Fix is ready for external QA re-verification" --force
  gh label create awaiting-owner-approval --color 5319E7 --description "QA passed; waiting for owner merge approval" --force
  ```

Create labels **before** merging the change that references them in issue
templates, so template labels apply correctly from day one. Verify branch
protection afterwards with
`gh api repos/AigentxResearch/aigentx-memory/branches/main/protection`.

## Privacy-sensitive reports

Do not post exploit details, credentials, or real user data in public
issues. For a privacy-sensitive problem, contact the maintainer privately
instead of filing details publicly.

## Questions

Open a `question`-labeled issue using the templates above, or follow the
"Try it" and operator-console guidance in the README for usage help.
