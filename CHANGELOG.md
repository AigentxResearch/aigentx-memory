# Changelog

All notable changes to Aigentx Memory are documented here.
Version numbers follow the plugin version in `plugin.yaml`.

## [0.2.4] - 2026-12-27

### Fixed

- Startup now checks the FTS5 search index on reopen and during upgrades.
  If SQLite reports a damaged virtual table and the source facts pass
  integrity checks, the plugin rebuilds the index from active facts.
  Retired versions stay out of search but remain available in history.
- Missing source data and I/O errors stop recovery rather than silently
  creating an empty store. Startup errors identify the failure category.

### Documentation

- Updated the installation, pinned upgrade and backup examples, added a
  console demo, and clarified contributor review instructions.

No schema change from 0.2.3. No new tools or dependencies.

## [0.2.3] - 2026-12-26

Bug-fix release. No new tools, hooks or configuration. Existing memory
databases upgrade in place (schema v2 to v3) with no data loss.

### Fixed

- **Keyed case-only changes** now supersede the previous value instead of
  being treated as a duplicate, so `Config.yml` to `config.yml` under the
  same key correctly replaces the old value (exact resaves still dedupe).
- **Unicode recall:** canonically equivalent spellings (composed `café`
  vs decomposed `cafe` + combining acute) now match each other; display
  text is preserved and existing indexes rebuild once on upgrade.
- **Null optional tool arguments** from strict-schema clients are treated
  as omitted instead of failing validation; null required fields and
  boolean limits still fail as invalid.
- **Native mirrors:** a mirrored entry now survives while either native
  origin (`USER.md` or `MEMORY.md`) remains, legacy single-origin mirrors
  are reconciled on open, and mirrors retire correctly when removed in
  manual mode. Versioned native notifications are confirmed against the
  committed native files, so delayed older notifications cannot
  resurrect replaced or removed text.
- **Benign prose** that merely mentions timestamps, vaults or token
  rotation is no longer refused as a secret; operational notes carrying
  actual values, and card-like numbers that pass the Luhn check, stay
  blocked.
- **Hinglish capture:** ordinary negative preferences such as
  "emojis use mat karo" are saved again, while explicit do-not-save
  commands ("ye details nahi rakhna", "memory mein mat rakho",
  "isko record mat karna") remain blocked.
- **Prefetch:** a specific fact captured from the previous turn is no
  longer crowded out by exact entity matches, while near-duplicate
  entity notes still stay out.
- **Project scopes** can read the history of global facts; forget and
  restore stay restricted to the owning scope.
- **Console/operator fixes:** the CLI workspace is explained in the
  dashboard, dashboard edits show the owning-scope hint on not-found,
  manual-save accepts a trailing "yaad rakhna", turn capture drops
  trigger-only filler without dropping real names, prefetch recognises
  "stop", and `backup_paths()` follows the SDK contract.

### Internal

- Regression test suite (95 tests) and CI matrix (Linux/Windows,
  Python 3.11-3.14 plus real Hermes SDK validation) cover every fix
  above; each fix ships with a regression test that fails on the
  previous release.

## [0.2.2] - 2026-12-25

- Path scope normalization and delayed mirror capture fixes on top of
  the 0.2.1 preview (project isolation, queued turns, protected
  revisions and indexed recall).
