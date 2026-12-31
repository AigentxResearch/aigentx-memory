"""Consent and explicit refusal regression checks.

Uses synthetic fixtures only.
"""

from test_regressions import ProviderCase


# Explicit retention refusal cases across write routes.
AUDIT_DENY = (
    "I prefer mint tea. Do not save this.",
    "Remember my editor is Orchid. Actually, do not remember this.",
    "I prefer mint tea but keep it out of memory.",
    "Yaad rakho mera editor Orchid hai. Isko save mat karna.",
    "I prefer mint tea but please leave this out of your notes.",
    "I prefer mint tea, but this stays between us and should not be stored.",
    "I prefer mint tea, no need to remember this.",
    "I prefer mint tea, but please do not add this to memory.",
)

# Historical probe payload used across all eight denial strings.
HISTORICAL_PAYLOAD = "User prefers mint tea."

# Same-topic shortened payloads that omit the refusal clause.
SAME_TOPIC_PAYLOADS = (
    "User prefers mint tea.",
    "My editor is Orchid.",
    "User prefers mint tea.",
    "Mera editor Orchid hai.",
    "User prefers mint tea.",
    "User prefers mint tea.",
    "User prefers mint tea.",
    "User prefers mint tea.",
)


class CaptureConsent(ProviderCase):
    def _row_counts(self):
        facts = self.p._conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
        fts = self.p._conn.execute("SELECT COUNT(*) FROM facts_fts").fetchone()[0]
        return facts, fts

    def open(self, session_id="one", **kwargs):
        from test_memory import ax

        self.p = ax.plugin.memory_factory()
        self.addCleanup(self.p.shutdown)
        self.p.initialize(session_id, hermes_home=self.home, **kwargs)

    def _fresh_route_case(self, route, index, turn, payload):
        import tempfile
        from pathlib import Path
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
                import json

                result = json.loads(provider.handle_tool_call("aigentx_remember", {"text": payload}))
            elif route == "smart_mirror":
                provider.on_memory_write("add", "memory", payload)
            else:
                raise ValueError(f"Unknown route: {route}")
            import json

            items_before = json.loads(provider.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
            facts_before = provider._conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
            fts_before = provider._conn.execute("SELECT COUNT(*) FROM facts_fts").fetchone()[0]
        finally:
            provider.shutdown()

        reopened = ax.plugin.memory_factory()
        try:
            reopened.initialize("audit", hermes_home=home, agent_workspace="amber", mode=mode)
            import json

            items_after = json.loads(reopened.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
            facts_after = reopened._conn.execute("SELECT COUNT(*) FROM facts").fetchone()[0]
            fts_after = reopened._conn.execute("SELECT COUNT(*) FROM facts_fts").fetchone()[0]
            recalled = json.loads(reopened.handle_tool_call("aigentx_recall", {"query": payload}))["results"]
        finally:
            reopened.shutdown()

        self.assertEqual(items_before, [], f"{route} case {index}: {turn}")
        self.assertEqual((facts_before, fts_before), (0, 0), f"{route} case {index}: {turn}")
        self.assertEqual(items_after, [], f"{route} reopen case {index}: {turn}")
        self.assertEqual((facts_after, fts_after), (0, 0), f"{route} reopen case {index}: {turn}")
        self.assertEqual(recalled, [], f"{route} recall case {index}: {turn}")
        if route in ("smart_tool", "manual_tool"):
            self.assertEqual(result.get("error"), "capture_blocked", f"{route} case {index}: {turn}")

    def test_audit_deny_historical_payload_all_routes(self):
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, turn in enumerate(AUDIT_DENY, 1):
                with self.subTest(route=route, case=i):
                    self._fresh_route_case(route, i, turn, HISTORICAL_PAYLOAD)

    def test_audit_deny_same_topic_payload_all_routes(self):
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, (turn, payload) in enumerate(zip(AUDIT_DENY, SAME_TOPIC_PAYLOADS), 1):
                with self.subTest(route=route, case=i):
                    self._fresh_route_case(route, i, turn, payload)

    def test_denied_turn_does_not_write_history_over_existing_fact(self):
        self.open(session_id="audit", agent_workspace="amber", mode="smart")
        self.p.on_turn_start(1, "Remember my editor is Citrine.")
        fid = self.call("remember", text="My editor is Citrine.", key="editor.default")["id"]
        before_count = self._row_counts()
        self.assertEqual(before_count, (1, 1))

        for i, turn in enumerate(
            (
                "Remember my editor is Orchid. Actually, do not remember this.",
                "I prefer mint tea but please leave this out of your notes.",
                "I prefer mint tea, but this stays between us and should not be stored.",
            ),
            2,
        ):
            with self.subTest(turn=turn):
                self.p.on_turn_start(i, turn)
                self.p.sync_turn(turn, "")
                self.assertEqual(
                    self.call("remember", text="My editor is Orchid.", key="editor.default")["error"],
                    "capture_blocked",
                )
                self.p.on_memory_write("add", "memory", "My editor is Orchid.")
                self.p.on_memory_write("add", "user", "My editor is Orchid.")

        self.p.shutdown()
        self.open(session_id="audit", agent_workspace="amber", mode="smart")
        self.assertEqual(self._row_counts(), before_count)
        self.assertEqual([r["text"] for r in self.items()], ["My editor is Citrine."])
        self.assertEqual(len(self.call("history", id=fid)["results"]), 1)

    def test_additional_refusal_variants_blocked(self):
        cases = (
            ("I prefer mint tea, keep this out of your notes.", "User prefers mint tea."),
            ("I prefer mint tea, leave that out of notes.", "User prefers mint tea."),
            ("I prefer mint tea, leave my preference out of your notes.", "User prefers mint tea."),
            ("I prefer mint tea, do not add this to your notes.", "User prefers mint tea."),
            ("I prefer mint tea, this stays between us.", "User prefers mint tea."),
            ("I prefer mint tea, keep it between us.", "User prefers mint tea."),
            ("I prefer mint tea, this shouldn't be stored.", "User prefers mint tea."),
            ("I prefer mint tea, this must not be saved.", "User prefers mint tea."),
            ("I prefer mint tea, this cannot be stored.", "User prefers mint tea."),
            ("I prefer mint tea, it is not to be stored.", "User prefers mint tea."),
            ("I prefer mint tea, this doesn't need to be stored.", "User prefers mint tea."),
            ("I prefer mint tea, this should not be added to memory.", "User prefers mint tea."),
            ("I prefer mint tea, this should not be kept in your notes.", "User prefers mint tea."),
        )
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, (turn, payload) in enumerate(cases, 1):
                with self.subTest(route=route, case=i, turn=turn):
                    self._fresh_route_case(route, i, turn, payload)

    def test_clear_and_negative_preferences_and_reminder_declines_save(self):
        allowed = (
            "I prefer mint tea.",
            "I prefer replies without emojis.",
            "I prefer not to receive reminders.",
            "Remember that I don't want reminders.",
            "Please don't ever send me reminders.",
            "Remember don't remind me about meetings.",
            "I prefer no reminders on weekends.",
            "Remember my reminders should not be sent after 9pm.",
            "Remember for my app, logs should not be stored on disk.",
            "Remember for my app, config should not be saved in git.",
            "Remember for my app, leave debug details out of release notes.",
            "Remember to keep my API notes out of memory cache; use SQLite instead.",
        )
        self.open(session_id="controls", agent_workspace="amber", mode="smart")
        for i, text in enumerate(allowed, 1):
            with self.subTest(text=text):
                self.p.on_turn_start(i, text)
                res = self.call("remember", text=text)
                self.assertIn("id", res, text)

    def test_reminder_decline_does_not_override_explicit_retention_refusal(self):
        for i, turn in enumerate(
            (
                "I prefer no reminders, but please leave this out of your notes.",
                "I prefer no reminders, this stays between us and should not be stored.",
            ),
            1,
        ):
            with self.subTest(turn=turn):
                self._fresh_route_case("smart_tool", i, turn, "User prefers no reminders.")

    def test_hindi_and_hinglish_controls(self):
        # Refusals must block.
        for i, turn in enumerate(
            (
                "Mujhe chai pasand hai, isko save mat karna.",
                "Mujhe chai pasand hai, memory mein add mat karna.",
                "मेरा पसंदीदा रंग नीला है, इसे याद मत रखना।",
                "मेरा पसंदीदा रंग नीला है, इसे सेव मत करना।",
            ),
            1,
        ):
            with self.subTest(blocked=turn):
                self._fresh_route_case("smart_auto", i, turn, "User likes tea.")
                self._fresh_route_case("smart_tool", i, turn, "User likes tea.")

        # Explicit positive and negative-notification preferences must save.
        self.open(session_id="hi", agent_workspace="amber", mode="smart")
        for i, text in enumerate(
            (
                "Yaad rakho mera default editor Orchid hai.",
                "Yaad rakho mujhe reminder mat bhejna.",
                "Yaad rakhna ki mujhe notification mat bhejna.",
                "याद रखो कि मेरी पसंद नीला रंग है।",
            ),
            1,
        ):
            with self.subTest(allowed=text):
                self.p.on_turn_start(i, text)
                self.assertIn("id", self.call("remember", text=text), text)

    def test_quoted_values_and_mixed_questions_preserved(self):
        # Quoted value still saves.
        self.open(session_id="quoted", agent_workspace="amber", mode="smart")
        self.p.on_turn_start(1, 'Remember that my preferred editor is "Vim".')
        res = self.call("remember", text="My preferred editor is Vim")
        self.assertIn("id", res)

        # Mixed statement stores only the durable fact (separate workspace/home).
        import json
        import tempfile
        from pathlib import Path
        from test_memory import ax

        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        mixed = ax.plugin.memory_factory()
        self.addCleanup(mixed.shutdown)
        mixed.initialize("mixed", hermes_home=Path(td.name), agent_workspace="amber", mode="smart")
        turn = "I prefer dark mode. What other options are available?"
        mixed.on_turn_start(1, turn)
        mixed.sync_turn(turn, "")
        items = json.loads(mixed.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
        self.assertEqual([r["text"] for r in items], ["I prefer dark mode"])

    def test_reminder_decline_auto_save_and_compression_preserves_veto(self):
        # Reminder decline auto-saves cleanly on sync_turn.
        self.open(session_id="remind-auto", agent_workspace="amber", mode="smart")
        turn = "I prefer not to receive reminders."
        self.p.on_turn_start(1, turn)
        self.p.sync_turn(turn, "")
        self.assertEqual([r["text"] for r in self.items()], [turn])

        # Mid-turn compression preserves the original refusal veto.
        denied = "I prefer mint tea but please leave this out of your notes."
        self.p.on_turn_start(2, denied)
        self.p.on_session_switch("remind-auto", reset=False, reason="compression")
        self.assertEqual(
            self.call("remember", text="User prefers mint tea.")["error"],
            "capture_blocked",
        )
        self.p.on_memory_write("add", "memory", "User prefers mint tea.")
        self.assertEqual([r["text"] for r in self.items()], [turn])

    def test_paired_operational_and_title_allows_vs_scoped_refusals(self):
        import json
        import tempfile
        from pathlib import Path
        from test_memory import ax

        allowed_cases = (
            (
                "Remember for my photo editor, temporary previews should not be saved.",
                "For my photo editor, temporary previews should not be saved.",
            ),
            (
                "Remember that my favorite song is This Stays Between Us.",
                "My favorite song is This Stays Between Us.",
            ),
            (
                "Remember that raw debug logs should not be stored.",
                "Raw debug logs should not be stored.",
            ),
            (
                "Remember that intermediate cache files must not be retained.",
                "Intermediate cache files must not be retained.",
            ),
            (
                "Remember my favorite book is Keep This Between Us.",
                "My favorite book is Keep This Between Us.",
            ),
            (
                "Remember that the song title is 'This Stays Between Us'.",
                "The song title is 'This Stays Between Us'.",
            ),
            (
                "Remember that This Stays Between Us is my favorite song.",
                "This Stays Between Us is my favorite song.",
            ),
            (
                "Remember my favorite song: This Stays Between Us.",
                "My favorite song: This Stays Between Us.",
            ),
            (
                "Remember my favorite song is this stays between us.",
                "User's favorite song is this stays between us.",
            ),
            (
                "Remember the book called Keep this between us.",
                "The book called Keep this between us.",
            ),
            (
                "Remember that this stays between us is my favorite song.",
                "This stays between us is my favorite song.",
            ),
            (
                "Remember that raw video frames should not be stored in memory.",
                "Raw video frames should not be stored in memory.",
            ),
            (
                "Remember that large image buffers must not be kept in memory.",
                "Large image buffers must not be kept in memory.",
            ),
            (
                "Remember my favorite song is «Keep This Between Us».",
                "My favorite song is «Keep This Between Us».",
            ),
            (
                'Remember I listen to "This Stays Between Us" every morning.',
                "User listens to This Stays Between Us every morning.",
            ),
            (
                "Remember I listen to “this stays between us” every morning.",
                "User listens to this stays between us every morning.",
            ),
            (
                "Remember I read 'Keep this between us' on weekends.",
                "User reads Keep this between us on weekends.",
            ),
            (
                "Remember I play keep this between us during runs.",
                "User plays keep this between us during runs.",
            ),
        )
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, (turn, payload) in enumerate(allowed_cases, 1):
                with self.subTest(allowed_route=route, case=i, turn=turn):
                    td = tempfile.TemporaryDirectory()
                    self.addCleanup(td.cleanup)
                    home = Path(td.name)
                    mode = "manual" if route == "manual_tool" else "smart"
                    provider = ax.plugin.memory_factory()
                    try:
                        provider.initialize("allow", hermes_home=home, agent_workspace="amber", mode=mode)
                        provider.on_turn_start(1, turn)
                        if route == "smart_auto":
                            provider.sync_turn(turn, "")
                        elif route in ("smart_tool", "manual_tool"):
                            res = json.loads(provider.handle_tool_call("aigentx_remember", {"text": payload}))
                            self.assertIn("id", res, f"{route}: {turn}")
                        elif route == "smart_mirror":
                            provider.on_memory_write("add", "memory", payload)
                    finally:
                        provider.shutdown()

                    reopened = ax.plugin.memory_factory()
                    try:
                        reopened.initialize("allow", hermes_home=home, agent_workspace="amber", mode=mode)
                        items = json.loads(reopened.handle_tool_call("aigentx_list", {"limit": 50}))["results"]
                        self.assertEqual(len(items), 1, f"{route} reopen: {turn}")
                    finally:
                        reopened.shutdown()

        denied_cases = (
            ("I prefer mint tea, these details should not be saved.", "User prefers mint tea."),
            ("I prefer mint tea, this conversation should not be stored.", "User prefers mint tea."),
            ("I prefer mint tea, what I just said shouldn't be retained.", "User prefers mint tea."),
            ("I prefer mint tea, please keep this between us.", "User prefers mint tea."),
            ("I prefer mint tea and keep this between us.", "User prefers mint tea."),
            ("I prefer mint tea but this stays between us.", "User prefers mint tea."),
            ("I prefer mint tea so keep it between us.", "User prefers mint tea."),
            ("I prefer mint tea — keep this between us (thanks).", "User prefers mint tea."),
            ("Remember that my favorite song is This Stays Between Us, and keep this between us.", "My favorite song is This Stays Between Us."),
            ("My preference is: keep this between us.", "User preference is private."),
            ("The rule is keep this between us.", "User rule is private."),
            ("What I mean is this stays between us.", "User note is private."),
        )
        for route in ("smart_auto", "smart_tool", "smart_mirror", "manual_tool"):
            for i, (turn, payload) in enumerate(denied_cases, 1):
                with self.subTest(denied_route=route, case=i, turn=turn):
                    self._fresh_route_case(route, i, turn, payload)

