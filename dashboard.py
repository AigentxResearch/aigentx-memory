"""Aigentx local operator console. No HTTP listener or data upload."""

import argparse
import importlib.util
import json
import os
import sys
import sqlite3
from pathlib import Path


_SCOPE_HINT = "Select the owning scope with --workspace or --global."
_MISSING_HINT = "Fact ID not found."


def _not_found_hint(provider, fid):
    exists = provider._conn.execute(
        "SELECT 1 FROM facts WHERE id=?", (fid,)
    ).fetchone()
    return _SCOPE_HINT if exists else _MISSING_HINT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--home", type=Path, required=True, help="Explicit Hermes profile directory"
    )
    selector = parser.add_mutually_exclusive_group()
    selector.add_argument("--workspace", help="Project directory or named workspace")
    selector.add_argument(
        "--global",
        dest="global_only",
        action="store_true",
        help="Profile-global facts only",
    )
    parser.add_argument(
        "--verified", action="store_true", help="Confirm the edited value is verified"
    )
    parser.add_argument(
        "--review-days", type=int, help="Set a new review interval for an edit"
    )
    parser.add_argument(
        "action",
        choices=[
            "health",
            "scopes",
            "list",
            "history",
            "restore",
            "forget",
            "purge",
            "edit",
        ],
        default="health",
        nargs="?",
    )
    parser.add_argument("id", type=int, nargs="?")
    a = parser.parse_args()
    if a.action == "scopes" and (a.global_only or a.workspace is not None):
        parser.error("This action lists all scopes; omit --global and --workspace")
    if a.action in ("health", "scopes") and a.id is not None:
        parser.error("This action takes no ID")
    if a.action == "list" and a.id is not None and not 1 <= a.id <= 50:
        parser.error("List limit must be 1 to 50")
    if a.action not in ("list", "health", "scopes") and not (a.id and 0 < a.id < 2**63):
        parser.error("Specify a positive fact ID")
    if (a.verified or a.review_days is not None) and a.action != "edit":
        parser.error("Use review and verification flags only with edit")
    if a.review_days is not None and not 1 <= a.review_days <= 3650:
        parser.error("Review interval must be 1 to 3650 days")
    if not (a.home / "aigentx_memory.db").is_file():
        parser.error("Existing Aigentx profile required")
    spec = importlib.util.spec_from_file_location(
        "ax_console", Path(__file__).with_name("__init__.py")
    )
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except ImportError:
        parser.error(
            "Run dashboard.py with the Python environment that runs Hermes (hermes_sdk.memory required)"
        )
    p = mod.plugin.memory_factory()
    try:
        workspace = a.workspace
        if workspace and (Path(workspace).is_absolute() or workspace.startswith(".")):
            workspace = os.path.normcase(str(Path(workspace).resolve()))
        p.initialize(
            "operator", hermes_home=str(a.home), agent_workspace=workspace,
            reject_linked_settings=True,
        )
        if p.settings_error:
            parser.error("Check aigentx-settings.json; linked settings are not supported")
        if p.mode == "private":
            parser.error("Private mode enabled")
        if a.global_only:
            p.scope = "global"
            p.on_turn_start(0, "")
        if a.action == "scopes":
            result = {
                "by_scope": dict(
                    p._conn.execute(
                        "SELECT scope,count(*) FROM facts WHERE active=1 GROUP BY scope"
                    )
                )
            }
        elif a.action == "purge":
            print(
                f"Delete this setting and all versions in {p.scope}. Type PURGE {a.id}: ",
                file=sys.stderr,
                flush=True,
            )
            confirm = input()
            result = p.purge(a.id, confirm=confirm)
        elif a.action == "edit":
            history = json.loads(p.handle_tool_call("aigentx_history", {"id": a.id}))
            if history.get("error") == "not_found":
                parser.error(_not_found_hint(p, a.id))
            old = history.get("results", [])
            item = next((v for v in old if v["id"] == a.id and v.get("key") and v.get("scope") == p.scope), None)
            if any(v.get("protected") and v["id"] == a.id for v in old):
                parser.error(
                    "Protected content cannot be edited. Use forget or confirmed purge by ID."
                )
            if not item:
                if any(
                    v["id"] == a.id and v.get("key") and v.get("scope") != p.scope
                    for v in old
                ):
                    parser.error(_SCOPE_HINT)
                parser.error("Editing requires an active keyed setting")
            print(
                "New full fact (review date retained unless overridden; changed values need fresh verification): ",
                file=sys.stderr,
                flush=True,
            )
            # Windows pipes may inherit a legacy code page. Keep the native
            # console decoder for interactive input, but make pipes portable.
            if not sys.stdin.isatty():
                sys.stdin.reconfigure(encoding="utf-8-sig", errors="strict")
            try:
                text = input()
                text.encode("utf-8")  # Reject surrogate escapes before storage.
            except UnicodeError:
                parser.error("Cannot read edit text. Use valid UTF-8 input.")
            p.on_turn_start(1, "Remember this updated setting")
            result = p._add_fact(
                text,
                key=item["key"],
                tags=item["tags"],
                entities=item["entities"],
                kind=item["kind"],
                expected_id=a.id,
                verified=a.verified,
                review_days=a.review_days,
            )
        else:
            if a.action in ("forget", "restore"):
                p.on_turn_start(1, f"{a.action} #{a.id}")
            args = (
                {"limit": a.id or 50}
                if a.action == "list"
                else ({"id": a.id} if a.id else {})
            )
            result = json.loads(p.handle_tool_call("aigentx_" + a.action, args))
        if a.action in ("list", "health"):
            result["scope"] = p.scope
            if not workspace and not a.global_only:
                result["hint"] = (
                    "Use scopes to inspect counts, --workspace /project/path for project facts or --global for global facts. "
                    "For CLI sessions that supplied only the generic workspace, try --workspace hermes."
                )
        if result.get("error") == "not_found" and "hint" not in result:
            result["hint"] = _not_found_hint(p, a.id)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        if "error" in result:
            raise SystemExit(1)
    except EOFError:
        parser.error("Cancelled: input required")
    except ValueError as exc:
        parser.error(str(exc))
    except (OSError, sqlite3.Error):
        parser.error(
            "Cannot access memory database. Check permissions and SQLite FTS5 support."
        )
    finally:
        p.shutdown()


if __name__ == "__main__":
    main()
