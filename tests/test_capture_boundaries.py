from test_regressions import ProviderCase


class CaptureBoundaries(ProviderCase):
    def assert_no_capture(self, suffixes):
        for i, suffix in enumerate(suffixes):
            with self.subTest(suffix=suffix):
                self.open(agent_workspace=f"case-{i}")
                message = f"I prefer lilac pens, {suffix}"
                self.p.on_turn_start(i, message)
                self.p.sync_turn(message, "", session_id="one")
                self.assertFalse(self.items())
                self.assertEqual(
                    self.call("remember", text="Lilac pens")["error"],
                    "capture_blocked",
                )
                self.p.on_memory_write("add", "user", "Lilac pens")
                self.assertFalse(self.items())

    def test_unpunctuated_clause_final_session_qualifiers(self):
        for i, message in enumerate((
            "I prefer blue pens chat only",
            "I prefer blue pens session-only",
        )):
            with self.subTest(message=message):
                self.open(agent_workspace=f"unpunct-{i}")
                self.p.on_turn_start(i, message)
                self.p.sync_turn(message, "", session_id="one")
                self.assertFalse(self.items())
                self.assertEqual(
                    self.call("remember", text="Blue pens")["error"],
                    "capture_blocked",
                )
                self.p.on_memory_write("add", "user", "Blue pens")
                self.assertFalse(self.items())

    def test_negative_memory_instructions(self):
        self.assert_no_capture((
            "please don't ever save this",
            "do not permanently store this",
            "do not add this to your memory",
            "don't add my preference to memory",
            "do not put my preferences in memory",
            "don't keep any details in memory",
            "don't persist this to memory",
            "do not persist my preference in memory",
            "please don't keep any of my preferences in memory",
            "don't add any of my details to memory",
            "I'd rather you didn't save this",
            "I'd rather you didn't persist this",
            "I'd rather you didn't persist any of my details to memory",
            "I'd rather you didn't record this",
            "I'd rather you didn't record my preference in memory",
            "don't write my personal info to memory",
            "keep my preferences out of memory",
            "don't keep my preferences in memory; cache them locally",
            "don't keep my preferences in memory cache or long-term memory",
            "don't keep my preferences in memory, cache them in SQLite",
            "don't keep my preferences in your memory cache",
            "don't keep my preferences in long-term memory cache",
            "keep my preferences out of your memory cache",
            "don't keep my preferences in memory\ncache them locally",
            "don't keep my preferences in memory store",
            "do not add my preferences to the memory database",
            "keep my preferences out of memory database",
            "don't put my preferences in the memory db",
            "do not add my preferences to the memory table",
            "keep my preferences out of memory queues",
            "don’t put this in long-term memory",
            "don't write this to your memory",
            "keep this out of memory",
            "please don't make a note of this",
            "memory mein add mat karna",
            "memory me mat daalna",
            "isko memory mein na daalo",
            "memory mein save na karo",
            "memory mein store na karna",
        ))

    def test_session_limited_preference(self):
        self.assert_no_capture((
            "save this only for this chat",
            "for this session only",
            "just for this conversation",
            "only in this chat",
            "only during this session",
            "just for our current conversation",
            "in the current session",
            "only in our chat",
            "this chat only",
            "chat-only",
            "session only.",
            "chat-only please",
            "sirf is chat ke liye",
            "bas iss session ke liye",
        ))

    def test_durable_non_memory_negatives_and_ui_nouns(self):
        for i, text in enumerate((
            "I prefer lilac pens, don't ever send me pencils",
            "Remember my laptop has 16 GB of memory",
            "Remember don't put too many buffers in memory",
            "Remember don't keep caches in memory",
            "I prefer not putting my data in memory caches",
            "Remember for my Python app, don't keep my preferences in memory cache; use SQLite instead",
            "Remember for my Python app, don't keep my preferences in the memory cache; use SQLite instead",
            "Remember for my Python app, don't keep my preferences in memory-cache; use SQLite instead",
            "Remember for my app, keep my preferences out of memory cache; use SQLite instead",
            "Remember for my app, don't put my notes in memory buffers; stream them instead",
            "Remember don't put my notes in memory-mapped cache",
            "Remember for my Python app, don't persist temporary files to disk; keep them in RAM",
            "Remember that I'd rather you didn't record video calls at work",
            "Remember that I'd rather you didn't persist temporary logs to disk",
            "Remember for my Python app, don't persist my preferences to disk",
            "Remember for my app, don't write my profile to memory caches",
            "I prefer laptops that don't add much memory",
            "I prefer dark mode for this chat app",
            "I prefer dark mode for this chat interface",
            "I prefer dark mode for this chat window",
            "I prefer concise replies for this chat widget",
            "I prefer dark mode for this chat plugin",
            "I prefer a 30m timeout for this session cookie",
            "I prefer higher limits for this session store",
            "I prefer short answers for this conversation view",
            "I prefer chat-only support channels for work",
            "I prefer a chat-only interface for support",
            "I prefer session-only cookies for login",
            "I prefer chat-only workflows for tickets",
            "I prefer formal tone for our chat",
            "Remember to keep the cat out of the office",
            "Yaad rakhna ki mujhe notification mat bhejna",
        )):
            with self.subTest(text=text):
                self.open(agent_workspace=f"allow-{i}")
                self.p.on_turn_start(i, text)
                self.assertIn("id", self.call("remember", text=text))
