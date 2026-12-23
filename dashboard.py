"""Aigentx local operator console. No HTTP listener or data upload."""

import argparse
import importlib.util
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--home", type=Path, required=True, help="Explicit Hermes profile directory"
    )
    parser.add_argument(
        "--workspace", help="Exact project identity used by the session"
    )
    parser.add_argument(
        "action",
        choices=["health", "list", "history", "restore", "forget", "purge", "edit"],
        default="health",
        nargs="?",
    )
    parser.add_argument("id", type=int, nargs="?")
    a = parser.parse_args()
    if not (a.home / "aigentx_memory.db").is_file():
        parser.error("Existing Aigentx profile required")
    spec = importlib.util.spec_from_file_location(
        "ax_console", Path(__file__).with_name("__init__.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    p = mod.plugin.memory_factory()
    p.initialize("operator", hermes_home=str(a.home), agent_workspace=a.workspace)
    try:
        if p.mode == "private":
            parser.error("Private mode enabled")
        if a.action not in ("health", "list") and not a.id:
            parser.error("Specify fact id")
        if a.action == "purge":
            confirm = input(
                f"Delete this setting and all its versions from this scope. Type PURGE {a.id}: "
            )
            result = p.purge(a.id, confirm=confirm)
        elif a.action == "edit":
            old = json.loads(p.handle_tool_call("aigentx_history", {"id": a.id})).get(
                "results", []
            )
            item = next((v for v in old if v["id"] == a.id and v.get("key")), None)
            if not item:
                parser.error("Editing requires an active keyed setting")
            text = input("New value (full fact): ")
            p.on_turn_start(1, "Remember this updated setting")
            result = json.loads(
                p.handle_tool_call(
                    "aigentx_remember",
                    dict(
                        text=text,
                        key=item["key"],
                        tags=item["tags"],
                        entities=item["entities"],
                        kind=item["kind"],
                    ),
                )
            )
        else:
            if a.action in ("forget", "restore"):
                p.on_turn_start(1, f"{a.action} {a.id}")
            args = {"id": a.id} if a.id else {"limit": 50}
            result = json.loads(p.handle_tool_call("aigentx_" + a.action, args))
        print(json.dumps(result, indent=2, ensure_ascii=True))
        if "error" in result:
            raise SystemExit(1)
    finally:
        p.shutdown()


if __name__ == "__main__":
    main()
