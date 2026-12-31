# Aigentx Memory

**A local memory plugin for Hermes Agent that can explain a match and undo a change.**

[![CI](https://github.com/AigentxResearch/aigentx-memory/actions/workflows/tests.yml/badge.svg)](https://github.com/AigentxResearch/aigentx-memory/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/AigentxResearch/aigentx-memory)](https://github.com/AigentxResearch/aigentx-memory/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

`0.2.7` · Development preview · MIT · Maintained by Aigentx Research. Community contributions welcome.

Suppose an editor switches from a light theme to a dark one. Save both changes under `editor.theme` and only the current value comes back in ordinary search. You can inspect the earlier value and restore it by ID. Unkeyed notes remain independent.

- **Smart by default** — no routine approval prompts. Includes English and Hinglish capture rules.
- **Explainable recall** — inspect match reasons, source, scope and review dates.
- **No extra model calls** — SQLite and FTS5 run in the plugin. No separate server or telemetry.

> **Before trying it:** use a test profile. Smart saves automatically. Local storage does not mean a cloud model cannot see recalled text. This is an early preview, not a stable release or a secrets vault.

## Demo

![Save, supersede, recall and history in a disposable profile](docs/demo-memory.png)

A real session in a disposable profile with synthetic data only: save a fact under a key, supersede it with a case-only change, recall the active value, then inspect the full history.

## Installation

Requires Hermes 1.1.0 or later with `hermes_sdk.memory`, `Plugin.memory` and SQLite FTS5. Hermes 1.1.0 is the earliest release tested for provider loading, storage and recall. Check `hermes --version` and `hermes plugins install --help` before installing; the pinned commands below require a CLI with `--ref`. Review the source and use a test profile first.

### Unpinned installation (tracks `main`)

Without `--ref`, the install follows the remote default branch (`main`) HEAD — not the latest release tag. The two can differ: for example, `main` may already carry newer commits than the latest published release. Use this only if tracking the current development code is what you want; for an exact released version, use the pinned install below.

```sh
hermes plugins install AigentxResearch/aigentx-memory --enable
```

The installer also selects Aigentx Memory as the selected profile's memory provider (`memory.provider: aigentx-memory`). To install into a specific profile instead of the default one, pass `-p` with that profile's name to every command — for example, a profile named `myprofile`:

```sh
hermes -p myprofile plugins install AigentxResearch/aigentx-memory --enable
hermes -p myprofile memory status
```

### Version-pinned installation

`--ref` pins an immutable commit (full 40-character SHA). For example, the exact commit behind release `v0.2.4`:

```sh
hermes plugins install AigentxResearch/aigentx-memory --ref a2ffeff7b542cfedbf4273058dd9c5c714fc19f1 --enable
```

Other releases are listed on the [releases page](https://github.com/AigentxResearch/aigentx-memory/releases); use the tagged commit's full SHA.

### Updating

Unpinned installs update to the latest remote default-branch (`main`) HEAD — not necessarily the latest release tag — with:

```sh
hermes plugins update aigentx-memory
```

This plugin ships no updater of its own. Updates are manual unless your Hermes host's plugin auto-update is on: the gateway's update check can apply the same tracked-git updates unattended (check with `hermes plugins auto-update`; `hermes plugins auto-update off` turns it off).

Pinned installs deliberately refuse `plugins update`; move them by reinstalling at the new commit. For example, to move a pinned install to the exact commit behind release `v0.2.4`:

```sh
hermes plugins install https://github.com/AigentxResearch/aigentx-memory.git --force --ref a2ffeff7b542cfedbf4273058dd9c5c714fc19f1
```

For a different release, substitute that release's tagged commit full SHA from the [releases page](https://github.com/AigentxResearch/aigentx-memory/releases).

Start a new chat session after installing or updating so the new code loads.

An update preserves existing facts. If you used older versions across projects or
compressed a chat after asking Hermes to skip a save, review the affected
workspaces in the [operator console](#operator-console) before resuming automatic
recall. Set `auto_recall` to `false` in the profile settings during review.
Forget unintended entries and check the original Hermes memory for mirrored
copies. Stored facts alone cannot establish which past saves you authorized.

### Backup

Each profile keeps its own unencrypted database: `~/.hermes/aigentx_memory.db` for the default profile, `~/.hermes/profiles/myprofile/aigentx_memory.db` for a profile named `myprofile`. Back it up with SQLite's online backup (safe while Hermes is running):

```sh
sqlite3 ~/.hermes/profiles/myprofile/aigentx_memory.db ".backup ~/aigentx-memory-backup.db"
```

For the default profile, use `~/.hermes/aigentx_memory.db` instead. Keep every backup file private and never commit or share it — backups contain your memory text in plain form.

To restore a backup:

1. Stop every process using that profile first — all Hermes sessions for it and its gateway (for example, `hermes -p myprofile gateway stop`).
2. Before replacing anything, take a fresh backup of the current database and keep it, so the restore itself stays reversible:

```sh
sqlite3 ~/.hermes/profiles/myprofile/aigentx_memory.db ".backup ~/aigentx-memory-before-restore.db"
```

3. Only while everything is stopped, replace `aigentx_memory.db` with the backup file you want to restore, and remove any stale `aigentx_memory.db-wal` / `aigentx_memory.db-shm` files next to it.
4. Start a new session.

Back up before updating; databases migrate automatically on first open with new code.
The schema v4 upgrade rebuilds the search index for active facts to add adjacent Han characters and selected spelling variants. It does not translate facts or rewrite their display text. Stop older sessions before upgrading. Older builds that support only v3 cannot open v4; restore the matching pre-upgrade backup to roll back.

### Search index recovery

On startup the plugin checks SQLite's full-text search index. If SQLite reports `SQLITE_CORRUPT_VTAB` on that check and the facts table passes its own integrity check, the plugin recreates the index from active facts inside the startup transaction. It checks the rebuilt index and database before committing. This is not a backup or a way to recover missing facts. Back up before upgrading. If storage reports I/O errors or integrity checks keep failing, stop using the affected profile and investigate storage before trying again. Never delete the database or its sidecars to clear an error.

## Try it

Start a new chat. Try **“Remember that I prefer the Cobalt editor”** followed by **“Which editor do I prefer?”** Ask Hermes to use `aigentx_recall` to inspect the match reason, or `aigentx_health` to check the active mode.

## Defaults

Smart is the same for personal and community installs. It does not request permission to save routine facts. The agent can call `aigentx_remember`; a conservative English/Hinglish phrase matcher also picks up short first-person preferences and explicit remember requests. The matcher does not read assistant messages or tool output. Smart mirrors successful built-in writes. Negative instructions, bot messages and secret patterns block capture in supported paths. Detection is heuristic; do not paste credentials. Avoid untrusted shared sessions: a profile is a trust boundary, not an account-per-speaker system.

Optional profile file `aigentx-settings.json` next to the database: `{"mode":"smart","auto_recall":true}`. Switch `mode` to `manual` for explicit requests or `private` to disable this provider. Restart the session after changing settings. `auto_recall:false` disables prompt prefetch, not explicit retrieval. Private does not disable Hermes built-in memory, chat logging, backups, or content already in context. The plugin itself does not make network calls; recalled data in a prompt can reach your configured model. Database files are not encrypted by this plugin. Keep the profile directory private, including WAL files and backups.

## Scopes and versions

An explicit workspace name identifies a project. When Hermes passes its generic `hermes` name or no name, the normalized working directory takes precedence, followed by the optional `project` setting. A blank or whitespace-only `project` counts as unset; existing facts are not moved. A caller sending just `hermes` still uses the shared legacy bucket. With no identity at all, writes are global. Projects can read global facts but can only change their own. Use separate profiles when a client cannot supply a distinct directory or workspace. Project filters are not a security sandbox.

**Hermes 1.1.1 and 1.1.2 CLI** can pass just `hermes` to a provider during `chat -q`, even when `--in` changes the session directory. Check `aigentx_health` for `scope_warning`. In the shared workspace, queries from different directories can return each other's facts. Use separate profiles for concurrent projects. For sequential use, set a distinct `project` in each profile's settings (for example, `{"project":"Maple"}`) and restart the session. Inspect the legacy bucket with `python dashboard.py --home /path/to/profile --workspace hermes health`. Existing facts stay in their original scope.

To check which built-in store a mirror belongs to, the plugin can read the selected profile's `memories/USER.md` and `memories/MEMORY.md` and compare whole entries. These checks do not edit the files or import unrelated entries. Successful built-in write notifications can still create separate copies in the plugin database.

Existing facts are not reassigned to a guessed directory. Review global rows and the old `hermes` bucket before reuse. On first open the local index is updated; only active rows are indexed. Built-in copies remain scoped to where they were captured; when Hermes reports a removal or replacement, obsolete mirrors of that target are retired across the profile even if capturing the replacement is blocked. Independently promoted copies are not removed.

Use a stable key such as `editor.theme` for a confirmed single setting. Reusing it supersedes the old version within the scope. Free text is not automatically overwritten. `aigentx_history` takes an active id; `aigentx_restore` takes the prior id. `verified` records an agent assertion, not an independent external check. `review_days` suppresses stale prompt injection; explicit recall still shows the review flag and match reasons. `aigentx_health` reports local counts and duplicate candidates, not an automatic deletion queue. Character counts measure injected text, not tokens. Automatic ranking uses topic rules and entity aliases, not embeddings.

Use `Forget #12`, `Forget #12 and #15` or `Restore #9` with explicit IDs. An ordinary update should reuse the same key, **not** forget first: forgetting also disables rollback of that setting. History shows the active item first and flags truncation beyond 30 versions. The prompt has a 1,500-character budget; an oversized first result is labeled as an excerpt. Explicit recall returns the full text. Ranking uses bounded candidates, so a broad query is not an exhaustive export.

## Operator console

Use the Python environment that runs Hermes (`hermes_sdk.memory` and SQLite 3.35+ with FTS5). Run `python dashboard.py --home /path/to/profile` for health. Without a selector, the console uses the configured project or global scope, not an inferred chat directory. `scopes` reports active counts by opaque scope ID, without fact text. Run it without `--workspace` or `--global`. The console refuses symbolic links for the database and settings file.

```sh
python dashboard.py --home /path/to/profile scopes
python dashboard.py --home /path/to/profile --workspace /path/to/project list 10
python dashboard.py --home /path/to/profile --global list
python dashboard.py --home /path/to/profile --workspace /path/to/project edit 12 --review-days 30 --verified
```

Actions: `list [1–50]`, `history ID`, `edit ID` (active keyed settings), `restore ID`, `forget ID` or `purge ID`. For piped edits, send one UTF-8 line (with or without a BOM). Edits keep the review date unless overridden. Only pass `--verified` after checking the new value. Prompts go to stderr; stdout is JSON. Protected content cannot be displayed or edited. Forget hides a fact; purge requires typed confirmation and removes the setting and its versions from current database tables. Neither clears existing prompts, Git history, backups or independent copies, or guarantees forensic deletion. Do not share output.

Back up the database before updating (see [Backup](#backup)). First open adds columns and indexes; restore a matched backup of code and database if reverting. This plugin has no updater of its own — updates are manual commands (see [Updating](#updating)), unless your Hermes host's plugin auto-update is turned on. Never publish the profile or its Git history. Only source files, documentation, and synthetic tests belong in distribution.

## Contribute

Use the Python environment that runs Hermes. From a fresh checkout:

```sh
python -m unittest discover -s tests -v
hermes plugins validate . --require-sdk
```

Issues and pull requests are welcome. Include your Hermes and Python versions, a short synthetic example, and expected versus actual behavior. Never attach a real memory database, chat log, profile folder, or credentials. For a security vulnerability or privacy-sensitive problem, use private vulnerability reporting instead of sharing details in a public issue — see [SECURITY.md](SECURITY.md). See [CONTRIBUTING.md](CONTRIBUTING.md) for the QA workflow — verified bug report, independent verification, fix branch with regression test, path review evidence against the exact tested commit (owner qa|direct choice for maintainer-authored PRs, maintainer verification for untouched external PRs), and merge once every gate passes (release and security-sensitive PRs additionally need explicit owner approval). Tests also run in CI on Linux and Windows with Python 3.11–3.14, plus a separate mandatory validation against the real host SDK; without a host environment, use the `tests/stubs` fallback documented there.
