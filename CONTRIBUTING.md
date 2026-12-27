# Contributing to Aigentx Memory

Thanks for helping test and improve Aigentx Memory. This document describes
the development workflow, including how QA reviewers report bugs and
how fixes are verified before they reach `main`.

## Ground rules

- **Never commit directly to `main`.** Every change lands through a pull
  request from a separate branch.
- **No merge without path review evidence for the exact head SHA**
  (see the review paths below) **and** a passing final gate re-check
  at merge time. For ordinary PRs the **maintainer authored or altered**,
  independent QA is optional: after the maintainer's own testing and
  green CI, the owner chooses per exact PR + SHA — send for independent
  QA (trusted QA PASS + recorded final verification) or merge directly
  (recorded owner direct choice + recorded final verification of the
  maintainer's own testing; no external QA PASS is required or recorded,
  and skipped QA is never reported as QA PASS). For PRs created by other
  agents that the maintainer did not author or alter, the maintainer
  independently reviews and tests the change itself and records that
  verification for the exact SHA; no separate QA round is required.
  Explicit owner approval for the exact PR + SHA is additionally required
  for release and security-sensitive PRs on every path, and publishing a
  tag or GitHub release always needs its own separate explicit owner
  approval (step 7). The contributor who wrote a fix does not merge it
  on their own say-so, a maintainer never self-approves a maintainer-authored
  fix as QA, and the PR author never provides the review evidence for
  their own PR.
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

The stub is never used in production installs; a real host environment
always takes precedence for the unit tests. Stub-based unit tests are
kept separate from real host SDK validation: CI also runs a mandatory,
separate `hermes-integration` check that validates the plugin manifest
and registered capabilities against the real host SDK at a pinned
upstream ref. That check is required by branch protection and is not a
substitute for the unit tests, or vice versa. If a host installation is
available locally, you can run the same validation directly:

```sh
hermes plugins validate . --require-sdk
```

## Workflow: QA report → verified fix → review evidence → merge

Distinct review paths lead to the same final merge gate. They are
never mixed, and all evidence is bound to the exact head SHA:

- **Maintainer-authored PRs** (the maintainer wrote or later altered the
  fix): independent QA is optional. After the maintainer's own testing
  and green CI, the owner is asked per exact PR + SHA: **Send for QA or
  merge directly?**
  - *QA path:* an independent QA reviewer records `QA PASS` for the exact
    head SHA; the maintainer then records final verification and the PR
    merges through the gate. The maintainer's own verification never
    substitutes for QA on this path.
  - *Direct path:* the owner's recorded direct choice plus the
    maintainer's recorded final verification (own testing re-check) is
    the evidence. No external QA PASS is required or recorded, and
    skipped QA must never be written or reported as QA PASS. A latest
    trusted QA FAIL/BLOCKED on that SHA is an unresolved blocker and
    denies the direct path.
- **External contributor / other-agent fork PRs the maintainer did not
  author or alter:** the maintainer independently reviews the diff,
  reproduces the bug on `main`, verifies the fix and its regression
  tests, and confirms all 9/9 required CI checks. That exact-SHA
  maintainer verification is sufficient evidence — no separate QA round
  is required. This includes a fork PR authored through the trusted QA
  account's separate contributor identity: what matters is that the
  contributor is genuinely separate from the maintainer who verifies,
  the maintainer did not author or alter any commit, and the PR author
  does not also supply the review evidence for their own PR. If the
  maintainer edits the contributor's fix (any maintainer-authored commit,
  including a branch update pushed by the maintainer), the PR moves to
  the maintainer-authored path and needs the owner's qa|direct choice
  for the new exact SHA.

```text
QA files bug (issue template)
  → maintainer triages + independently verifies
    → fix branch + regression test
      → pull request (CI green)
        → maintainer-authored: owner choice per exact PR+SHA
          → qa path: QA reviewer re-tests the PR branch, then maintainer
            final verification of the exact SHA
          → direct path: maintainer final verification of own testing
            (QA skipped — never recorded as QA PASS)
        → external fork, untouched: maintainer verifies the exact SHA
          → final gate re-check (exact SHA, latest main, 9/9 CI, no conflicts,
            zero unresolved conversations, protection intact)
            → squash-merge → verification on main → owner notified
```

### 1. QA reports a bug

QA reviewers file issues directly on GitHub using the issue
templates. For a security vulnerability or privacy-sensitive issue, use
private vulnerability reporting instead of a public issue (see
`SECURITY.md`). A report counts as *verified* when it includes:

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
must be green: the eight stub-based regression checks
(`test (ubuntu-latest, 3.11)` … `test (ubuntu-latest, 3.14)` and
`test (windows-latest, 3.11)` … `test (windows-latest, 3.14)`) and the
separate mandatory `hermes-integration` check (real host SDK validation).

### 6A. Owner choice and QA re-verification (maintainer-authored PRs, qa path)

After the maintainer's own testing passes and CI is green, the owner is
asked per exact PR + SHA: **Send for QA or merge directly?** This step
applies only when the owner chooses QA; the choice is recorded for the
exact SHA before QA is requested (`qa_monitor.py --record-owner-choice
<PR> <SHA> --choice qa --approved-by ashishnq --confirm-owner-approval`
in the maintainer's automation; an approval record alone never
substitutes for the choice).

The QA reviewer re-runs the original reproduction steps from the issue
against the PR branch (and the new regression test) and comments
`QA PASS` or `QA FAIL` with what was run. The comment **must record the
full tested commit SHA** (for example `QA PASS @ <full-sha>`), and the PR
template records the same SHA. A PASS applies only to that exact SHA:
any later push, rebase, or force-push changes the head commit and voids
the PASS, so re-verification on the new SHA and a fresh comment are
required before merge. Before merging, the maintainer confirms the
current PR head SHA still equals the QA PASS SHA. A FAIL sends the PR
back to the contributor; the PR is not merged in that state. On PASS,
the maintainer removes `awaiting-qa`, performs the final verification
in step 7, records it for the exact SHA, and the PR merges through the
gate (squash). The
owner is notified on Telegram after the merge and post-merge
verification on `main`.

Keep public verdict comments concise: the headline
`QA PASS @ <full-sha>` (or `QA FAIL`), `Reviewer: qa-N`, a short
evidence list (what was run and the result counts), and the verdict —
nothing more. Routine internal progress updates belong on private
channels (e.g. the maintainer's Telegram), not in public PR comments;
public comments are reserved for evidence, verdicts, requested changes,
and merge/verification outcomes. Historical comments are preserved as
written — corrections go in new comments, never edits that rewrite the
record.

### 6B. Maintainer verification (external contributor / fork PRs)

This path applies only when **all** of these hold for the current head:

- the PR comes from a fork owned by a contributor who is genuinely
  separate from the maintainer who verifies it (not the
  owner/maintainer account). This includes a fork authored through the
  trusted QA account's separate contributor identity — that identity is
  acting as the external contributor here, so it must not also provide
  QA evidence for this same PR (the PR author never self-verifies, in
  either identity), and
- **no commit in the PR was authored or committed by the maintainer** —
  the maintainer did not author or alter the proposed fix in any way
  (a maintainer-pushed branch update counts as altering the head and
  moves the PR to the maintainer-authored path), and
- the maintainer independently reviewed the full diff, reproduced the
  bug on `main`, verified the fix plus its regression test (fails on
  `main`, passes on this head), ran the full suite, and confirmed all
  9/9 required CI checks are green on the exact head SHA.

The maintainer records the evidence in a PR comment whose first line is
`MAINTAINER VERIFIED @ <full-sha>`, stating what was checked. That
comment is maintainer verification, **not** a QA verdict, and
`ashishnq` is never treated as an independent QA identity. A later
`MAINTAINER NOT VERIFIED @ <same-sha>` supersedes it. Any new commit
voids the verification exactly like a QA PASS. On valid verification the
maintainer removes `awaiting-qa` and proceeds to the final gate in
step 7 — no separate QA round and no owner choice is requested. If
independent QA happens to test such a PR anyway, a
trusted QA PASS for the exact SHA from an identity other than the PR
author is also accepted as evidence (with recorded final verification);
a QA PASS posted by the PR author's own identity never counts (no
self-verification).

### 6C. Direct merge (maintainer-authored PRs, owner direct choice)

This step applies only when the owner, asked **Send for QA or merge
directly?** for an ordinary maintainer-authored PR, chooses direct
merge for the exact PR + SHA. The choice is recorded before merging
(`qa_monitor.py --record-owner-choice <PR> <SHA> --choice direct
--approved-by ashishnq --confirm-owner-approval` in the maintainer's
automation). The PR then merges **without** an external QA PASS after
the gate re-checks, fresh: latest head SHA exactly the recorded one,
passing required CI, no conflicts, and no unresolved blockers — a
latest trusted QA FAIL/BLOCKED on that SHA denies the direct path.
The maintainer records final verification of its own testing for the
exact SHA (step 7). **QA was skipped on this path: no QA PASS is
recorded, posted, or reported anywhere.** Any new commit voids the
direct choice exactly like a QA PASS; a fresh choice is required for
the new SHA. Release and security-sensitive PRs never use this path
(step 7 exceptions). Private security-advisory fork PRs are the one
carve-out: they follow this same owner-choice rule, recorded privately
on the fork-scoped PR (direct records no QA PASS); their separate stage
authorizations (fork creation, private push, publishing) remain separate.

### 7. Final maintainer verification and merge

Once every gate below passes at merge time, the PR is squash-merged
through the gate — on the qa path automatically after QA PASS, on the
direct path after the recorded owner direct choice, and on the external
path after recorded maintainer verification. The merge gate re-checks,
fresh, immediately before merging:

- the PR is open and its head SHA is exactly the SHA the path evidence
  binds to (maintainer-authored qa path: owner's recorded `qa` choice +
  trusted QA PASS; direct path: owner's recorded `direct` choice;
  external path: maintainer verification of an untouched external fix);
- the branch is fresh against the latest `main` (no stale base, no
  conflicts / clean mergeability);
- all 9/9 required CI checks are green on that exact head;
- branch protection on `main` still requires exactly those checks
  (any protection drift denies);
- zero unresolved review conversations.
- Maintainer-authored paths additionally require the maintainer's
  **final verification** for the exact SHA, recorded for that SHA: on
  the qa path it is performed *after* the independent QA PASS and never
  replaces QA PASS; on the direct path it is the re-check of the
  maintainer's own testing and is **not** QA evidence — no QA PASS is
  recorded for it. The external path needs no separate final-verification
  record: the exact-SHA maintainer verification is the evidence.

If anything fails or has changed, the merge **stops** and the PR is
reverified (a new commit voids the QA PASS, the direct choice, the
maintainer verification and any recorded final verification for the
old SHA; fresh evidence is required). When all gates pass, the PR is
squash-merged, the fix branch is deleted, the linked issue
auto-closes, the change is verified on `main` (step 8), and the owner
is notified on Telegram. Force-pushing `main` is prohibited.

**Exceptions that are not ordinary PRs** keep the explicit
owner-approval requirement on top of every gate above (recorded for the
exact PR + SHA before merge), and a direct choice waives none of it:

- release PRs (release branch/title/version bump), and
- security-sensitive changes (CI workflows, branch protection,
  `SECURITY.md`, permissions/labels payload changes).

Publishing a tag or a GitHub release is never automatic and always
requires its own separate explicit owner approval.

### 8. Post-merge confirmation

After a merge, the maintainer verifies the original steps
now behave correctly on `main` (full suite + reproduction steps) and
notes the outcome on the closed issue/PR; the owner is notified on
Telegram. Regressions found here
reopen the loop at step 1.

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
| `qa-reported` | Reported by a QA reviewer |
| `verified` | Maintainer independently reproduced this |
| `needs-repro` | Could not reproduce yet; more information needed |
| `regression` | Previously working behavior broke |
| `awaiting-qa` | Fix is ready for review evidence (maintainer-authored: owner qa|direct choice pending or QA re-verification after a qa choice; external untouched: maintainer verification) |
| `awaiting-owner-approval` | Exception PRs only (release / security-sensitive): path review evidence complete for the exact head SHA; waiting for explicit owner approval. Ordinary PRs never carry this label |

## Repository settings (owner/maintainer only)

These settings are **not** applied by contributors or QA reviewers. They
are applied once, by the owner, after explicit approval. The files in
this repo are the reviewed source of truth for what should be applied:

- **Branch protection for `main`** — payload in
  `.github/branch-protection-main.json`. It requires a pull request
  (direct pushes to `main` are blocked, including for administrators),
  the nine CI checks (`test (ubuntu-latest, 3.11)` …
  `test (ubuntu-latest, 3.14)`, `test (windows-latest, 3.11)` …
  `test (windows-latest, 3.14)`, and `hermes-integration`, matching
  `.github/workflows/tests.yml` exactly) to pass and be up to date, stale
  approvals dismissed on new pushes, resolved conversations, and no
  force pushes or deletions. This is a solo-owner setup, so
  `required_approving_review_count` is `0`: a pull request is still
  required, and the merge gate is the process above — path review
  evidence (maintainer-authored: owner's recorded `qa` choice + trusted
  QA PASS + recorded final maintainer verification, or owner's recorded
  `direct` choice + recorded final maintainer verification with QA
  skipped and never recorded as QA PASS; external untouched: maintainer
  verification) for the exact current head SHA, fresh against the
  latest `main`, with 9/9 required CI, no conflicts, zero unresolved
  conversations, and protection intact. Explicit owner approval for
  the exact PR + SHA is additionally required for release and
  security-sensitive PRs on every path (step 7). Branch protection
  itself is unchanged by the review paths; this workflow never bypasses it.

  ```sh
  gh api --method PUT \
    repos/AigentxResearch/aigentx-memory/branches/main/protection \
    --input .github/branch-protection-main.json
  ```

- **Workflow labels** — create/update idempotently with:

  ```sh
  gh label create needs-triage --color FBCA04 --description "Awaiting maintainer triage" --force
  gh label create qa-reported --color 1D76DB --description "Reported by a QA reviewer" --force
  gh label create verified --color 0E8A16 --description "Maintainer independently reproduced this" --force
  gh label create needs-repro --color C5DEF5 --description "Could not reproduce yet; more information needed" --force
  gh label create regression --color D93F0B --description "Previously working behavior broke" --force
  gh label create awaiting-qa --color D4C5F9 --description "Fix is ready for review evidence" --force
  gh label create awaiting-owner-approval --color 5319E7 --description "Exception PRs only (release/security-sensitive): evidence complete; waiting for owner approval for exact PR+SHA" --force
  ```

Create labels **before** merging the change that references them in issue
templates, so template labels apply correctly from day one. Apply order
after owner approval: create the labels, merge the workflow setup, then
apply branch protection from the committed payload and enable private
vulnerability reporting:

```sh
gh api --method PUT \
  repos/AigentxResearch/aigentx-memory/private-vulnerability-reporting
```

Verify afterwards by reading back branch protection
(`gh api repos/AigentxResearch/aigentx-memory/branches/main/protection`)
and the private-reporting status
(`gh api repos/AigentxResearch/aigentx-memory/private-vulnerability-reporting`,
which should return `{"enabled": true}`).

## Privacy-sensitive reports

Do not post exploit details, credentials, or real user data in public
issues. For a security vulnerability or privacy-sensitive problem, use
private vulnerability reporting instead of filing details publicly — see
`SECURITY.md`.

## Questions

Open a `question`-labeled issue using the templates above, or follow the
"Try it" and operator-console guidance in the README for usage help.
