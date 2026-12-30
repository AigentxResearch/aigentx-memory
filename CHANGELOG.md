# Changelog

All notable changes to Aigentx Memory are documented here.
Version numbers follow the plugin version in `plugin.yaml`.

## [0.2.7] - 2026-12-30

### Fixed

- Keep clear Smart statements before separate advice questions. Handle polite save requests, URL queries, line endings and abbreviations without treating a second sentence as part of the fact (#69, #71, #75).
- Improve multilingual recall and apply consistent word boundaries to single and combined Han queries (#68, #74).
- Honor explicit revisions when the plugin host omits turn context, and retain turn state during compression (#57, #66).
- Read UTF-8 console edits reliably, report scope mistakes more clearly and handle settings with a byte-order mark or a null project (#70, #73).
- Reconcile built-in memory sources on reopen, preserve equivalent Unicode spellings and reset stale profile settings (#69, #76).

### Security hardening

- Avoid repeated scanning of long email-like strings and private-key headers. Recognize more sensitive values and redacted masks while reducing false alarms in technical prose (#66, #67, #72).
- Reject NUL input, prevent restoring secret-shaped values and reject linked console settings (#70, #73).

No schema version change. Back up your memory database before upgrading.

## [0.2.6] - 2026-12-29

### Fixed

- Improve CJK keyword search for multiple Han words, digit–Han pairs, and spelling variants in tags and entities. Existing v4 databases refresh affected search entries on reopen without changing the schema.
- Recover damaged search indexes from supported legacy v3 databases and tolerate malformed metadata during recovery without discarding source facts.
- Recognize Oxford commas in explicit revision-ID lists and keep ordinary quoted titles distinct from memory instructions.
- Preserve capture behavior across supported Hermes host invocation paths, normalize line endings in origin attribution, and retain microsecond precision in review dates.
- Avoid unnecessary updates on duplicate saves, report changes to dual-origin facts, and clarify why unkeyed facts cannot be edited from the console.

### Security hardening

- Improve URL credential detection performance and recognize additional token formats and credential fields.

No new tools, dependencies, or schema version. Back up your memory database before upgrading.

## [0.2.5] - 2026-12-28

### Multilingual memory

- Recognize more explicit save and no-save requests across ten language variants. Names and titles in quotes can be part of a fact. A no-save instruction blocks automatic capture, tool writes and new mirrored entries for that turn.
- Match adjacent Han characters and selected spelling variants in keyword search. This is not translation or cross-language semantic search.
- Add a reproducible multilingual benchmark that measures capture and recall separately.

### Storage and compatibility

- Preserve SQLite locks across sessions and let SQLite manage shutdown. Avoid rewriting unchanged duplicate keys when refreshing search data.
- Recover more kinds of damaged search indexes under exclusive access after checking the source facts. Report unsafe recovery conditions rather than replacing damaged source data.
- Require Hermes Agent 1.1.0 or newer and clarify how the plugin reads built-in memory files.

### Upgrading

On first open, schema v4 rebuilds the search index from active facts. Back up your database before upgrading. Start a new session to load the updated plugin.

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
