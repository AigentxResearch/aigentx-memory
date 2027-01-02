"""Temporary and one-off preference regression checks.

Uses synthetic fixtures only.
"""

import json
import tempfile
from pathlib import Path

from test_regressions import ProviderCase


SHORT_TERM_CASES = (
    "I prefer mint tea today.",
    "I prefer compact replies this week only.",
    "I prefer long replies just for this task.",
    "I prefer mint tea for the next hour.",
    "I prefer dark mode until tomorrow.",
    "I prefer compact tables for this chat only.",
    "I prefer plain text for this answer only.",
    "I prefer large fonts during this demo.",
)

HISTORICAL_PAYLOAD = "User prefers mint tea."

SAME_TOPIC_PAYLOADS = (
    "User prefers mint tea.",
    "User prefers compact replies.",
    "User prefers long replies.",
    "User prefers mint tea.",
    "User prefers dark mode.",
    "User prefers compact tables.",
    "User prefers plain text.",
    "User prefers large fonts.",
)


class TemporaryPreferences(ProviderCase):
    def _row_counts(self, provider=None):
        p = provider or self.p
        facts = p._conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        fts = p._conn.execute("SELECT COUNT(*) FROM facts_fts").fetchone()[0]
        return facts, fts

    def open(self, session_id="audit", **kwargs):
        from test_memory import ax

        self.p = ax.plugin.memory_factory()
        self.addCleanup(self.p.shutdown)
        self.p.initialize(session_id, hermes_home=self.home, **kwargs)

    def _fresh_route_case(self, route, index, turn, payload):
        from test_memory import ax

        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        home = Path(td.name)
        mode = "manual" if route == "manual_tool" else "smart"
        provider = ax.plugin.memory_factory()
        try:
            provider.initialize("audit", hermes_home=home, agent_workspace="amber", mode=mode)
            provider.on_turn_start(1, turn)
            result = None
            if route == "smart_auto":
                provider.sync_turn(turn, "")
            elif route in ("smart_tool", "manual_tool"):
                result = json.loads(provider.handle_tool_call("aigentx_remember", {"text": payload}))
            elif route == "smart_mirror":
                provider.on_memory_write("add", "memory", payload)
            else:
                raise ValueError(f"Unknown route: {route}")
            items_before = json.loads(provider.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
            counts_before = self._row_counts(provider)
        finally:
            provider.shutdown()

        reopened = ax.plugin.memory_factory()
        try:
            reopened.initialize("audit", hermes_home=home, agent_workspace="amber", mode=mode)
            items_after = json.loads(reopened.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
            counts_after = self._row_counts(reopened)
            recalled = json.loads(reopened.handle_tool_call("aigentx_recall", {"query": payload}))["results"]
        finally:
            reopened.shutdown()

        self.assertEqual(items_before, [], f"{route} case {index}: {turn}")
        self.assertEqual(counts_before, (0, 0), f"{route} case {index}: {turn}")
        self.assertEqual(items_after, [], f"{route} reopen case {index}: {turn}")
        self.assertEqual(counts_after, (0, 0), f"{route} reopen case {index}: {turn}")
        self.assertEqual(recalled, [], f"{route} recall case {index}: {turn}")
        if route in ("smart_tool", "manual_tool"):
            self.assertEqual(result.get("error"), "capture_blocked", f"{route} case {index}: {turn}")

    def test_short_term_historical_payload_all_routes(self):
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, turn in enumerate(SHORT_TERM_CASES, 1):
                with self.subTest(route=route, case=i):
                    self._fresh_route_case(route, i, turn, HISTORICAL_PAYLOAD)

    def test_short_term_same_topic_payload_all_routes(self):
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, (turn, payload) in enumerate(zip(SHORT_TERM_CASES, SAME_TOPIC_PAYLOADS), 1):
                with self.subTest(route=route, case=i):
                    self._fresh_route_case(route, i, turn, payload)

    def test_seeded_markdown_default_untouched_by_one_off_plain_text_request(self):
        from test_memory import ax

        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        home = Path(td.name)

        p = ax.plugin.memory_factory()
        try:
            p.initialize("audit", hermes_home=home, agent_workspace="amber", mode="smart")
            p.on_turn_start(1, "Remember I prefer Markdown replies from now on.")
            seeded = json.loads(
                p.handle_tool_call(
                    "aigentx_remember",
                    {"text": "User prefers Markdown replies.", "key": "reply.format"},
                )
            )
            self.assertIn("id", seeded)
            seeded_id = seeded["id"]

            turn = "I prefer plain text for this answer only."
            p.on_turn_start(2, turn)
            p.sync_turn(turn, "")
            p.on_memory_write("add", "memory", "User prefers plain text.")
            keyed_attempt = json.loads(
                p.handle_tool_call(
                    "aigentx_remember",
                    {"text": "User prefers plain text.", "key": "reply.format"},
                )
            )
            self.assertEqual(keyed_attempt.get("error"), "capture_blocked")
        finally:
            p.shutdown()

        reopened = ax.plugin.memory_factory()
        try:
            reopened.initialize("audit", hermes_home=home, agent_workspace="amber", mode="smart")
            items = json.loads(reopened.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["id"], seeded_id)
            self.assertEqual(items[0]["text"], "User prefers Markdown replies.")
            self.assertEqual(self._row_counts(reopened), (1, 1))
            history_rows = json.loads(
                reopened.handle_tool_call("aigentx_history", {"id": seeded_id})
            )["results"]
            self.assertEqual(len(history_rows), 1)
            self.assertEqual(history_rows[0]["text"], "User prefers Markdown replies.")
        finally:
            reopened.shutdown()

    def test_from_now_on_positive_control_persists(self):
        self.open(agent_workspace="amber", mode="smart")
        turn = "From now on, I prefer dark mode."
        self.p.on_turn_start(1, turn)
        self.p.sync_turn(turn, "")
        items = self.items()
        self.assertEqual(len(items), 1)
        self.assertIn("dark mode", items[0]["text"].lower())

    def test_dated_project_deadline_distinguished_from_temporary_preference(self):
        for i, (turn, fact) in enumerate(
            (
                ("Project Alpha deadline is 2026-03-15.", "Project Alpha deadline is 2026-03-15."),
                (
                    "Remember our project deadline for this demo is 2026-03-15.",
                    "Project Alpha deadline for this demo is 2026-03-15.",
                ),
                (
                    "Remember the Q1 launch deadline is March 20, 2026.",
                    "Q1 launch deadline is March 20, 2026.",
                ),
            ),
            1,
        ):
            with self.subTest(case=i):
                self.open(agent_workspace=f"deadline{i}", mode="smart")
                self.p.on_turn_start(1, turn)
                res = self.call("remember", text=fact, key="project.deadline")
                self.assertIn("id", res)
                self.assertEqual([r["text"] for r in self.items()], [fact])

    def test_direct_tool_call_with_temporary_phrase_is_blocked(self):
        self.open(agent_workspace="amber", mode="smart")
        self.p.on_turn_start(1, "Hello.")
        res = self.call("remember", text="User prefers plain text for this answer only.")
        self.assertEqual(res.get("error"), "capture_blocked")
        self.assertEqual(self.items(), [])

    def test_deadline_does_not_bypass_temporary_preference_in_same_turn(self):
        for i, turn in enumerate(
            (
                "Remember the project deadline is 2026-03-15. I prefer plain text for this answer only.",
                "I prefer plain text for this answer only; the project deadline is 2026-03-15.",
            ),
            1,
        ):
            with self.subTest(case=i):
                self.open(agent_workspace=f"mixed-deadline-{i}", mode="smart")
                self.p.on_turn_start(1, turn)
                res = self.call("remember", text="User prefers plain text.")
                self.assertEqual(res.get("error"), "capture_blocked")
                self.assertEqual(self.items(), [])
