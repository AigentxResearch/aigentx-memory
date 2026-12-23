# Aigentx Memory

**A local memory plugin for Hermes Agent that can explain a match and undo a change.**

`0.2.0` · Development preview · MIT · Community-maintained

Suppose an editor switches from a light theme to a dark one. Save both changes under `editor.theme` and only the current value comes back in ordinary search. You can inspect the earlier value and restore it by ID. Unkeyed notes remain independent.

- **Smart by default** — no routine approval prompts. Includes English and Hinglish capture rules.
- **Explainable recall** — inspect match reasons, source, scope and review dates.
- **No extra model calls** — SQLite and FTS5 run in the plugin. No separate server or telemetry.

> **Before trying it:** use a test profile. Smart saves automatically. Local storage does not mean a cloud model cannot see recalled text. This is an early preview, not a stable release or a secrets vault.

## Try it

This preview is in private testing. Installation requires authenticated access to `AigentxResearch/aigentx-memory`.

Requires a Hermes installation with `hermes_sdk.memory`, `Plugin.memory` and SQLite FTS5. Review the source before installing. The last command selects this plugin instead of your current external provider in the selected profile.

```sh
hermes plugins install AigentxResearch/aigentx-memory --enable
hermes config set memory.provider aigentx-memory
```

Start a new chat. Try **“Remember that I prefer the Cobalt editor”** followed by **“Which editor do I prefer?”** Ask Hermes to use `aigentx_recall` to inspect the match reason, or `aigentx_health` to check the active mode. Use a reviewed commit with `--ref <full-commit-sha>` on the install command to pin a specific revision.

## Defaults

Smart is the same for personal and community installs. It does not request permission to save routine facts. The agent can call `aigentx_remember`; a conservative English/Hinglish phrase matcher also picks up short first-person preferences and explicit remember requests. The matcher does not read assistant messages or tool output. Smart mirrors successful built-in writes. Negative instructions, bot messages and secret patterns block capture in supported paths. Detection is heuristic; do not paste credentials. Avoid untrusted shared sessions: a profile is a trust boundary, not an account-per-speaker system.

Optional profile file `aigentx-settings.json` next to the database: `{"mode":"smart","auto_recall":true}`. Switch `mode` to `manual` for explicit requests or `private` to disable this provider. Restart the session after changing settings. `auto_recall:false` disables prompt prefetch, not explicit retrieval. Private does not disable Hermes built-in memory, chat logging, backups, or content already in context. The plugin itself does not make network calls; recalled data in a prompt can reach your configured model. Database files are not encrypted by this plugin. Keep the profile directory private, including WAL files and backups.

## Scopes and versions

New writes follow the workspace identity supplied by the caller (`agent_workspace`, then `cwd`, then optional `project` setting). Same string means same scope. No workspace means profile-global. A project sees its own and global facts. Old rows stay global to avoid silently hiding existing memories; review before reuse. Do not treat project filters as a security sandbox.

Use a stable key such as `editor.theme` for a confirmed single setting. Reusing it supersedes the old version within the scope. Free text is not automatically overwritten. `aigentx_history` takes an active id; `aigentx_restore` takes the prior id. `verified` records an agent assertion, not an independent external check. `review_days` suppresses stale prompt injection; explicit recall still shows the review flag and match reasons. `aigentx_health` reports local counts and duplicate candidates, not an automatic deletion queue. Character counts measure injected text, not tokens. Automatic ranking uses topic rules and entity aliases, not embeddings.

## Operator console

Run `python dashboard.py --home /path/to/profile` for aggregate health. Append `list` (up to 50), `history ID`, `edit ID` (keyed settings), `restore ID`, `forget ID`, or `purge ID`. If needed specify `--workspace /exact/path`. Do not share output. Forget hides a fact from future recall; purge requires typed confirmation and removes the matching setting and versions from current database tables. Neither operation erases existing prompts, Git history, backups, independent copies, or guarantees forensic deletion.

Back up the database with SQLite backup before updating. First open adds columns and indexes; restore a matched backup of code and database if reverting. No automatic updater. Never publish the profile or its Git history. Only source files, documentation, and synthetic tests belong in distribution.

## Contribute

Use the Python environment that runs Hermes. From a fresh checkout:

```sh
python -m unittest discover -s tests -v
hermes plugins validate . --require-sdk
```

Issues and pull requests are welcome. Include your Hermes and Python versions, a short synthetic example, and expected versus actual behavior. Never attach a real memory database, chat log, profile folder, or credentials. For privacy-sensitive problems, contact the maintainer privately instead of sharing the details in a public issue.
