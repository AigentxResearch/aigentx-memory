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

## Maintainer verification (required for bug fixes)

- [ ] Bug independently reproduced before the fix — evidence/comment linked:
- [ ] Regression test added that fails on `main` and passes on this branch
- [ ] Full test suite passes: `python -m unittest discover -s tests -v`
- [ ] Existing behavior preserved; no unrelated changes in this diff

## QA re-verification

<!-- Filled in by the QA reviewer after testing this branch. Do not merge until QA PASS for the exact tested commit. -->

- [ ] QA reviewer re-ran the original reproduction steps on this branch
- Tested commit (full SHA): <!-- e.g. 0123456789abcdef... -->
- QA verdict for that exact commit: <!-- PASS / FAIL + link to QA comment -->
- [ ] If the head commit changed after QA PASS, QA re-verification was repeated on the new SHA (a PASS applies only to the SHA recorded above)

## Safety checklist

- [ ] Synthetic data only — no real memory database, profile folder, chat log, or credentials in the diff or attachments
- [ ] No new network calls or dependencies (or justified here):
- [ ] No change to scope/version guarantees in README, or README updated:

## Owner approval

<!-- Merging requires QA PASS for the exact tested commit and explicit owner approval. -->

- [ ] QA PASS recorded above matches the current PR head SHA
- [ ] Owner approved this PR for merge
