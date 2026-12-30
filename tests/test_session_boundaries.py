import contextvars
import json

from test_regressions import ProviderCase


class SessionBoundaries(ProviderCase):
    def test_sync_without_turn_hooks_still_works(self):
        self.p.sync_turn("I prefer Vim", "")
        self.assertEqual([r["text"] for r in self.items()], ["I prefer Vim"])

    def test_queued_native_write_keeps_original_scope(self):
        self.open(agent_workspace="Juniper")
        previous = contextvars.copy_context()
        self.p.on_session_switch("two", agent_workspace="Cedar")
        previous.run(
            self.p.on_memory_write,
            "add",
            "user",
            "Juniper pen blue",
            {"session_id": "one"},
        )
        self.assertEqual(self.items(), [])
        self.p.on_session_switch("three", agent_workspace="Juniper")
        self.assertEqual([r["text"] for r in self.items()], ["Juniper pen blue"])

    def switch_project(self):
        self.open(agent_workspace="Juniper")
        previous = contextvars.copy_context()
        self.p.on_session_switch("two", reset=True, agent_workspace="Cedar")
        self.save("Cedar beacon is turquoise")
        return previous

    def test_delayed_prefetch_preserves_current_status_and_counters(self):
        self.switch_project()
        query = "Cedar beacon"
        self.assertIn("turquoise", self.p.prefetch(query, session_id="two"))
        before = self.p.health()
        self.assertEqual(self.p.prefetch(query, session_id="one"), "")
        self.assertEqual(self.p.health(), before)
        self.assertIsNotNone(self.p.recall_status())

    def test_copied_context_cannot_read_new_project(self):
        previous = self.switch_project()
        self.assertEqual(previous.run(self.p.prefetch, "Cedar beacon"), "")
        self.assertEqual(previous.run(self.call, "list"), {"error": "stale_turn"})

    def test_tools_with_explicit_wrong_session(self):
        self.switch_project()
        for op, args in (("list", {}), ("remember", {"text": "Juniper note"})):
            result = self.p.handle_tool_call("aigentx_" + op, args, session_id="one")
            self.assertEqual(json.loads(result), {"error": "stale_turn"})
        self.assertEqual(len(self.items()), 1)

    def test_delayed_replace_retires_old_without_importing_new(self):
        self.open(agent_workspace="Juniper")
        old, new = "Juniper pen blue", "Juniper pen green"
        self.p.on_memory_write("add", "user", old)
        self.assertEqual(len(self.items()), 1)
        self.p.on_session_switch("two", reset=True, agent_workspace="Cedar")
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        (directory / "USER.md").write_text(new, encoding="utf-8")
        self.p.on_memory_write(
            "replace",
            "user",
            new,
            {"previous_content": old, "scope_version": "v2", "session_id": "one"},
        )
        self.assertEqual(self.items(), [])
        self.p.on_session_switch("three", agent_workspace="Juniper")
        self.assertEqual(self.items(), [])

    def test_delayed_sync_cannot_reuse_an_unrelated_turn(self):
        text = "I prefer lilac notebooks"
        self.p.on_turn_start(1, text, author_is_bot=True)
        self.p.on_turn_start(2, "I prefer yellow pens")
        self.p.sync_turn(text, "", session_id="one")
        self.assertEqual(self.items(), [])
