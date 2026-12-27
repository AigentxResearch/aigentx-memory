## Summary

<!-- What changed and why, in 2-4 lines. -->

## Linked issue

<!-- Closes #___  (use "Refs #___" if this PR should not auto-close the issue) -->

## Type of change

- [ ] Verified bug fix
- [ ] Feature
- [ ] Regression test only
- [ ] Documentation
- [ ] Refactor / chore / CI

## Review path (exactly one — see CONTRIBUTING.md)

- [ ] **Maintainer-authored PR — owner chose QA:** owner's recorded `qa` choice for this exact PR + SHA, trusted independent QA PASS on the exact head SHA required (maintainer verification never substitutes for QA on this path)
- [ ] **Maintainer-authored PR — owner chose direct merge:** owner's recorded `direct` choice for this exact PR + SHA; independent QA skipped (never record or report a QA PASS for this path), recorded final maintainer verification required, latest trusted QA FAIL/BLOCKED on this SHA denies merge
- [ ] **External contributor / other-agent fork PR:** maintainer did not author or alter any commit in this PR; maintainer verification below is the review evidence, no separate QA round required. If the maintainer edits this fix, switch to a maintainer-authored path above and record a fresh owner choice for the new SHA.

## Maintainer verification (required for bug fixes)

- [ ] Bug independently reproduced before the fix — evidence/comment linked:
- [ ] Regression test added that fails on `main` and passes on this branch
- [ ] Full test suite passes: `python -m unittest discover -s tests -v`
- [ ] Existing behavior preserved; no unrelated changes in this diff

## Maintainer verification of external fix (external PRs only)

<!-- Filled in by the maintainer after independently reviewing an untouched external fork PR. This is maintainer verification, NOT a QA verdict; ashishnq is never independent QA. -->

- [ ] Full diff independently reviewed
- [ ] Original bug reproduced on `main` with synthetic data
- [ ] Fix verified: regression test fails on `main`, passes on this head
- [ ] All 9/9 required CI checks green on the exact head SHA
- [ ] Provenance checked: fork author is genuinely separate from the verifying maintainer (a fork authored via the trusted QA account's contributor identity counts, provided that identity supplies no QA evidence on this PR), no commit in this PR was authored/committed by the maintainer (maintainer did not alter the fix), and the evidence author is not the PR author (no self-verification)
- Tested commit (full SHA): <!-- e.g. 0123456789abcdef... -->
- Maintainer verification comment (first line `MAINTAINER VERIFIED @ <full-sha>`): <!-- link -->

## QA re-verification (maintainer-authored qa path; optional extra evidence on external PRs)

<!-- Filled in by the QA reviewer after testing this branch. On the qa path, do not merge a maintainer-authored PR until QA PASS for the exact tested commit and the owner's recorded qa choice. On the direct path this section stays empty — QA was skipped and no QA verdict exists. -->

- [ ] QA reviewer re-ran the original reproduction steps on this branch
- Tested commit (full SHA): <!-- e.g. 0123456789abcdef... -->
- QA verdict for that exact commit: <!-- PASS / FAIL + link to QA comment -->
- [ ] If the head commit changed after QA PASS, QA re-verification was repeated on the new SHA (a PASS applies only to the SHA recorded above)

## Safety checklist

- [ ] Synthetic data only — no real memory database, profile folder, chat log, or credentials in the diff or attachments
- [ ] No new network calls or dependencies (or justified here):
- [ ] No change to scope/version guarantees in README, or README updated:

## Merge gate (see CONTRIBUTING.md step 7)

<!-- At merge time every gate is re-checked fresh. Maintainer-authored qa path: owner's recorded qa choice + trusted QA PASS + recorded final verification AFTER the QA PASS (final verification never substitutes for QA PASS). Direct path: owner's recorded direct choice + recorded final verification of the maintainer's own testing — QA skipped, never recorded as QA PASS. External untouched path: recorded maintainer verification, no separate final-verification record. If anything fails or changes, merging stops and the PR is reverified for the new SHA. Branch protection is never bypassed. -->

- [ ] Path review evidence recorded above matches the current PR head SHA
- [ ] Branch is fresh against the latest `main`; no conflicts; zero unresolved review conversations
- [ ] All 9/9 required CI checks green on the exact head SHA; branch protection intact
- [ ] Maintainer-authored only: final maintainer verification recorded for this exact SHA (after QA PASS on the qa path; own-testing re-check on the direct path)

## Exceptions — explicit owner approval still required

<!-- Release PRs and security-sensitive changes (CI workflows, branch protection, SECURITY.md, permissions/labels payload) additionally require explicit owner approval recorded for the exact PR + SHA before merge. Publishing a tag or GitHub release always requires its own separate explicit owner approval and is never automatic. -->

- [ ] Ordinary PR (no release/security-sensitive change)
- [ ] Exception PR: owner explicitly approved this exact PR + SHA for merge (a direct choice never waives this)
