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

- [ ] **Path A — Maintainer-authored PR:** trusted independent QA PASS on the exact head SHA is required (maintainer verification never substitutes)
- [ ] **Path B — External contributor / fork PR:** maintainer did not author or alter any commit in this PR; maintainer verification below is the review evidence, no separate QA round required. If the maintainer edits this fix, switch to Path A and get fresh QA PASS.

## Maintainer verification (required for bug fixes)

- [ ] Bug independently reproduced before the fix — evidence/comment linked:
- [ ] Regression test added that fails on `main` and passes on this branch
- [ ] Full test suite passes: `python -m unittest discover -s tests -v`
- [ ] Existing behavior preserved; no unrelated changes in this diff

## Maintainer verification of external fix (Path B only)

<!-- Filled in by the maintainer after independently reviewing an untouched external fork PR. This is maintainer verification, NOT a QA verdict; ashishnq is never independent QA. -->

- [ ] Full diff independently reviewed
- [ ] Original bug reproduced on `main` with synthetic data
- [ ] Fix verified: regression test fails on `main`, passes on this head
- [ ] All 9/9 required CI checks green on the exact head SHA
- [ ] Provenance checked: fork author is genuinely separate, and no commit in this PR was authored/committed by the maintainer (maintainer did not alter the fix)
- Tested commit (full SHA): <!-- e.g. 0123456789abcdef... -->
- Maintainer verification comment (first line `MAINTAINER VERIFIED @ <full-sha>`): <!-- link -->

## QA re-verification (Path A; optional extra evidence on Path B)

<!-- Filled in by the QA reviewer after testing this branch. Do not merge a maintainer-authored PR until QA PASS for the exact tested commit. -->

- [ ] QA reviewer re-ran the original reproduction steps on this branch
- Tested commit (full SHA): <!-- e.g. 0123456789abcdef... -->
- QA verdict for that exact commit: <!-- PASS / FAIL + link to QA comment -->
- [ ] If the head commit changed after QA PASS, QA re-verification was repeated on the new SHA (a PASS applies only to the SHA recorded above)

## Safety checklist

- [ ] Synthetic data only — no real memory database, profile folder, chat log, or credentials in the diff or attachments
- [ ] No new network calls or dependencies (or justified here):
- [ ] No change to scope/version guarantees in README, or README updated:

## Owner approval

<!-- Merging requires path review evidence for the exact tested commit (Path A: trusted QA PASS; Path B: MAINTAINER VERIFIED for an untouched external fix) and explicit owner approval for that exact PR + SHA. Never merge without the owner's explicit approval. -->

- [ ] Path review evidence recorded above matches the current PR head SHA
- [ ] Owner approved this PR for merge at this exact SHA
