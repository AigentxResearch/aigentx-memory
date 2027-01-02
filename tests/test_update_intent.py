"""Setting update intent, revision history, restore, and forget regressions.

Uses synthetic fixtures only.
"""

import json
import tempfile
from pathlib import Path

from test_regressions import ProviderCase


class UpdateIntent(ProviderCase):
    def _new_provider(self, home, session_id="s1", workspace="alpha", mode="smart"):
        from test_memory import ax

        p = ax.plugin.memory_factory()
        p.initialize(session_id, hermes_home=home, agent_workspace=workspace, mode=mode)
        return p

    def _call(self, p, op, **kw):
        return json.loads(p.handle_tool_call("aigentx_" + op, kw))

    def _seed_theme(self, home):
        p = self._new_provider(home)
        try:
            p.on_turn_start(1, "Remember example theme is dark.")
            dark = self._call(p, "remember", text="Example theme is dark.", key="example.theme")
            p.on_session_switch("s2", agent_workspace="beta")
            p.on_turn_start(1, "Remember example theme is dark.")
            beta = self._call(p, "remember", text="Example theme is dark.", key="example.theme")
            return dark["id"], beta["id"]
        finally:
            p.shutdown()

    def test_confirmed_update_history_restore_forget_and_project_isolation(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        home = Path(td.name)
        dark_id, beta_id = self._seed_theme(home)

        p = self._new_provider(home)
        try:
            p.on_turn_start(2, "Actually, example theme is light now.")
            light = self._call(p, "remember", text="Example theme is light.", key="example.theme")
            light_id = light["id"]
            self.assertEqual(light.get("supersedes"), dark_id)
        finally:
            p.shutdown()

        reopened = self._new_provider(home)
        try:
            items = self._call(reopened, "list", limit=20)["results"]
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["id"], light_id)
            self.assertEqual(items[0]["text"], "Example theme is light.")
            self.assertEqual(items[0]["key"], "example.theme")

            recalled = self._call(reopened, "recall", query="example theme")["results"]
            self.assertEqual([r["id"] for r in recalled], [light_id])

            hist = self._call(reopened, "history", id=light_id)["results"]
            self.assertEqual([(r["id"], r["text"], r["active"]) for r in hist], [
                (light_id, "Example theme is light.", True),
                (dark_id, "Example theme is dark.", False),
            ])

            raw = reopened._conn.execute(
                "SELECT scope, setting, prior, active FROM facts WHERE id=?",
                (light_id,),
            ).fetchone()
            self.assertEqual(raw["scope"], items[0]["scope"])
            self.assertEqual(raw["setting"], "example.theme")
            self.assertEqual(raw["prior"], dark_id)
            self.assertEqual(raw["active"], 1)

            # Explicit restore works for eligible superseded history.
            reopened.on_turn_start(3, f"restore #{dark_id}")
            restored = self._call(reopened, "restore", id=dark_id)
            self.assertTrue(restored.get("restored"))
            self.assertEqual(restored.get("id"), dark_id)
            self.assertEqual(
                [r["id"] for r in self._call(reopened, "list", limit=20)["results"]],
                [dark_id],
            )

            # Explicit forget retires the active value and blocks stale restore.
            reopened.on_turn_start(4, f"forget #{dark_id}")
            forgotten = self._call(reopened, "forget", id=dark_id)
            self.assertTrue(forgotten.get("forgotten"))

            reopened.on_turn_start(5, f"restore #{light_id}")
            stale = self._call(reopened, "restore", id=light_id)
            self.assertEqual(stale.get("error"), "not_restorable")
        finally:
            reopened.shutdown()

        after_forget = self._new_provider(home)
        try:
            self.assertEqual(self._call(after_forget, "list", limit=20)["results"], [])
            self.assertEqual(self._call(after_forget, "recall", query="example theme")["results"], [])

            # Competing project remains untouched.
            after_forget.on_session_switch("s2", agent_workspace="beta")
            beta_items = self._call(after_forget, "list", limit=20)["results"]
            self.assertEqual(
                [(r["id"], r["text"], r["key"]) for r in beta_items],
                [(beta_id, "Example theme is dark.", "example.theme")],
            )
        finally:
            after_forget.shutdown()

    def test_non_authoritative_turns_do_not_overwrite_setting(self):
        turns = (
            "Maybe switch example theme to light.",
            "Perhaps example theme should be light.",
            "I might prefer light theme for example.",
            "I guess light theme could work for example.",
            "We could consider switching example theme to light.",
            "Not sure if example theme should be light.",
            "My friend prefers light theme for example.",
            "My friend said example theme is light.",
            "My teammate uses light theme for example.",
            "My colleague's choice is light theme for example.",
            "Mere dost ko light theme pasand hai.",
            "Should we switch example theme to light?",
            "Is example theme light?",
            "What if we change example theme to light?",
        )
        for i, turn in enumerate(turns, 1):
            with self.subTest(case=i, turn=turn):
                td = tempfile.TemporaryDirectory()
                self.addCleanup(td.cleanup)
                home = Path(td.name)
                p = self._new_provider(home)
                try:
                    p.on_turn_start(1, "Remember example theme is dark.")
                    dark = self._call(p, "remember", text="Example theme is dark.", key="example.theme")
                    p.on_turn_start(2, turn)
                    attempt = self._call(p, "remember", text="Example theme is light.", key="example.theme")
                    self.assertEqual(attempt.get("error"), "capture_blocked")
                finally:
                    p.shutdown()

                reopened = self._new_provider(home)
                try:
                    items = self._call(reopened, "list", limit=20)["results"]
                    self.assertEqual(len(items), 1)
                    self.assertEqual(items[0]["id"], dark["id"])
                    self.assertEqual(items[0]["text"], "Example theme is dark.")
                    hist = self._call(reopened, "history", id=dark["id"])["results"]
                    self.assertEqual(len(hist), 1)
                finally:
                    reopened.shutdown()

    def test_unkeyed_related_note_does_not_assign_or_overwrite_setting_key(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        home = Path(td.name)
        p = self._new_provider(home)
        try:
            p.on_turn_start(1, "Remember example theme is dark.")
            dark = self._call(p, "remember", text="Example theme is dark.", key="example.theme")
            p.on_turn_start(2, "Remember the example theme docs live in docs/theme.md.")
            note = self._call(p, "remember", text="Example theme docs live in docs/theme.md.")
            self.assertIn("id", note)
            items = self._call(p, "list", limit=20)["results"]
            by_id = {r["id"]: r for r in items}
            self.assertEqual(by_id[dark["id"]]["key"], "example.theme")
            self.assertEqual(by_id[dark["id"]]["text"], "Example theme is dark.")
            self.assertIsNone(by_id[note["id"]]["key"])
        finally:
            p.shutdown()

    def test_explicit_fact_about_friend_name_is_not_blocked(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        home = Path(td.name)
        p = self._new_provider(home)
        try:
            p.on_turn_start(1, "Remember my friend's name is Alex.")
            res = self._call(p, "remember", text="User's friend's name is Alex.")
            self.assertIn("id", res)
        finally:
            p.shutdown()
