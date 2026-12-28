## Summary

<!-- What changed and why, in 2-4 lines. -->

## Linked issue

<!-- Closes #___  (use "Refs #___" if this PR should not auto-close the issue) -->

## Type of change

- [ ] Bug fix
- [ ] Feature
- [ ] Regression test only
- [ ] Documentation
- [ ] Refactor / chore / CI

## Testing

<!-- Paste what you ran and the result counts, for example:
`python -m unittest discover -s tests -v` — all passing. -->

- [ ] For a bug fix: a regression test is included that fails on `main` and passes on this branch
- [ ] Full test suite passes: `python -m unittest discover -s tests -v`
- [ ] Plugin validation passes (if you touched plugin code): `hermes plugins validate . --require-sdk`
- [ ] Existing behavior is preserved unless this PR explains why it changes; no unrelated changes in this diff

## Safety checklist

- [ ] Synthetic data only — no real memory database, profile folder, chat log, or credentials in the diff or attachments
- [ ] No new network calls or dependencies (or justified here):
- [ ] No change to the scope/version guarantees in README, or README updated:
