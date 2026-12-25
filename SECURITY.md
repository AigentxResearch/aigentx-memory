# Security policy

## Supported versions

Aigentx Memory is a development preview. Security and privacy fixes are
made against the latest `main` and included in the next release. Please
reproduce against the latest `main` before reporting.

## Reporting a vulnerability or privacy-sensitive issue

Do **not** open a public issue for a security vulnerability or a
privacy-sensitive problem, and do not attach exploit details, credentials,
or real user data to any public report.

Report privately through GitHub private vulnerability reporting:

1. Open the repository's **Security** tab.
2. Choose **Report a vulnerability**.
3. Describe the problem and impact there. That route is visible only to
   the maintainer.

`SECURITY.md` (this file) and private vulnerability reporting are enabled
by the repository owner when the QA workflow setup is applied; until that
step is complete, do not post sensitive details publicly.

## What to include in a private report

- The exact commit SHA and versions tested (host application, plugin,
  Python, operating system)
- Step-by-step reproduction with **synthetic data only** — never a real
  memory database, profile folder, chat log, or credential
- The impact (for example: data loss, corruption, or disclosure to the
  wrong scope)
- A suggested fix or regression test, if you have one

## Handling

Reports are acknowledged by the maintainer, verified independently with
synthetic data, and fixed on a separate branch with a regression test
before release. Please allow reasonable time for a fix before any wider
disclosure.
