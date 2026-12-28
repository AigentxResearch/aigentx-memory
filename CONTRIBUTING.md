# Contributing to Aigentx Memory

Thanks for helping test and improve Aigentx Memory. This guide is for
people reporting bugs or proposing changes. It covers what to include,
how to set up a local test copy, and how pull requests are reviewed.

## Before you start

- Use a **disposable test profile** for experiments. Aigentx Memory saves
  facts automatically in Smart mode, so do not test it in a profile that
  holds real memories.
- Use **synthetic data only** in bug reports, tests and screenshots.
  Never attach a real memory database, profile folder, chat log,
  credentials or other personal data.
- For a security vulnerability or a privacy-sensitive problem, do not
  open a public issue with details. Use private vulnerability reporting
  instead — see [SECURITY.md](SECURITY.md).

## Ground rules

- **Never commit directly to `main`.** Every change lands through a pull
  request from a separate branch.
- **Preserve existing behaviour** unless the linked issue or pull request
  explicitly changes it. The scope, versioning and privacy guarantees in
  the README are part of the contract; changing them needs its own
  discussion first.

## Reporting a bug

Open an issue with:

- your Hermes version, plugin version, Python version and OS;
- a short **synthetic** example that shows the problem;
- what you expected to happen;
- what actually happened;
- the exact steps to reproduce it, if you know them.

A small example is better than a long description. If you can reduce the
problem to one saved fact and one search, that is ideal. Reports that
cannot be reproduced or lack steps may be labelled `needs-repro` until
more detail is available.

## Development setup

Requires Python 3.11–3.14 (the range Hermes supports) and SQLite with FTS5.

```sh
git clone https://github.com/AigentxResearch/aigentx-memory.git
cd aigentx-memory
git checkout -b fix/short-description
python -m unittest discover -s tests -v
```

The plugin imports `hermes_sdk` from a Hermes installation. If you run
the tests with a Hermes-managed Python environment, the real SDK is
used. In a plain environment (for example GitHub Actions) that SDK is
absent, so fall back to the minimal stand-in shipped for tests only:

```sh
PYTHONPATH="$PWD/tests/stubs${PYTHONPATH:+:$PYTHONPATH}" \
  python -m unittest discover -s tests -v
```

The stub is never used in production installs; a real host environment
always takes precedence for the unit tests. If a host installation is
available locally, also validate the plugin manifest and registered
capabilities against the real SDK:

```sh
hermes plugins validate . --require-sdk
```

CI runs the test suite on Ubuntu and Windows with Python 3.11–3.14,
plus a separate check against the real host SDK.

## Making a change

- Keep the change small and focused on one problem.
- Branch names: `fix/<issue>-<short-slug>` for bugs, and
  `feat/<slug>`, `docs/<slug>`, `chore/<slug>` or `test/<slug>` otherwise.
- For a bug fix, add a regression test that **fails on `main`** and
  **passes with your change**. Verify this yourself before trusting the
  test — run it against `main` (or with the fix reverted) and confirm
  it fails there.
- Run the whole test suite before pushing. A fix that breaks an
  unrelated test is not done.
- Do not commit real databases, profile folders, chat logs, credentials
  or generated files.

### Regression tests

Place bug regressions in `tests/test_regressions.py` (cross-cutting) or
the topic file (`test_memory.py`, `test_storage.py`, `test_index.py`,
`test_console.py`, `test_quality.py`). Name them after the behaviour,
for example `test_queued_bot_and_rebind`. Reuse the `ProviderCase`
harness, which gives each test a disposable profile directory, an
initialized provider, and `save` / `items` / `call` helpers:

```python
class Regression(ProviderCase):
    def test_example_issue_42(self):
        self.save("Juniper staging port 4782", key="project.port")
        self.assertEqual(self.items()[0]["text"], "Juniper staging port 4782")
```

Use synthetic data only; never read a developer's real profile.

## Opening a pull request

1. Push your branch and open the pull request against `main`.
2. Fill in the pull request template: a short summary, the linked issue
   (`Closes #…` when the pull request fixes it), the type of change, and
   the test results you ran.
3. Make sure CI is green on the latest commit. CI must pass on the exact
   commit being merged — if you push again, the new commit is checked
   again.
4. Be ready to adjust the change after review. Keep follow-up commits
   small too.

## How review works

A maintainer reviews every pull request, checks that the reported
problem is reproduced and fixed, and confirms the test suite and CI
pass before merging. Bug fixes are expected to include a regression
test, and the change is verified again after merging. Release and
security-sensitive changes may need extra review before they can merge.

If review asks for changes, the pull request stays open until the new
version passes the same checks. Small, well-described pull requests
with passing tests are reviewed and merged fastest.

## Commits

Short imperative subjects, conventional prefixes preferred (`fix:`,
`feat:`, `docs:`, `test:`, `chore:`), with the issue number in the body
when one exists.

## Privacy-sensitive reports

Do not post exploit details, credentials, or real user data in public
issues. For a security vulnerability or privacy-sensitive problem, use
private vulnerability reporting instead of filing details publicly —
see [SECURITY.md](SECURITY.md).

## Questions

If you are unsure whether something is a bug, open a `question` issue
and describe what you expected and what happened, with a synthetic
example if you can. For usage help, follow the "Try it" and
operator-console guidance in the README.
