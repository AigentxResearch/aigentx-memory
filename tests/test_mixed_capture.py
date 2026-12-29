from test_regressions import ProviderCase


class MixedCapture(ProviderCase):
    def test_smart_stores_only_the_statement(self):
        for i, (fact, questions) in enumerate((
            ("I prefer dark mode", ". What other options are available?"),
            ("I prefer light mode", ". What other themes are available?"),
            ("I prefer light mode", ". What other themes are available for my editor?"),
            ("I prefer detailed replies", ". What other styles are available?"),
            ("I prefer concise replies", ". How can I configure this?"),
            ("mn apna app aisa banana chahta hu ki agar device badle to theme rahe",
             " , iske alwa aur kya ideas doge? aur kya options hain ?"),
            ("mn apna editor offline banana chahta hu", ", iske alwa aur kya ideas doge? aur kya alternatives hain ?"),
        )):
            with self.subTest(fact=fact):
                self.open(agent_workspace=f"mixed{i}")
                text = fact + questions
                self.p.on_turn_start(1, text)
                self.p.sync_turn(text, "")
                self.assertEqual([row["text"] for row in self.items()], [fact])

    def test_qualified_statement_is_not_durable(self):
        advice = ", iske alwa aur kya options hain?"
        goal = "mn apna plugin banana chahta hu"
        for i, (fact, tail) in enumerate((
            ("mn apna app aisa banana chahta hu ki agar device badle to theme rahe",
             ", iske alwa aur kya options hain agar offline ho?"),
            ("I prefer dark mode", ". What else is available for a week?"),
            ("I prefer dark mode", ". What else is available for a demo?"),
            *((f"{goal} {suffix}", advice) for suffix in (
                "for a week", "for 2 days", "filhaal", "ek din ke liye", "for demos",
                "jab free ho", "when free", "ya phir bot", "for three hours")),
            *((f"mn apna plugin {prefix} banana chahta hu", advice) for prefix in (
                "ek hafte ke liye", "demo ke liye", "test ke liye", "temp branch me", "shayd")),
        )):
            with self.subTest(fact=fact, tail=tail):
                self.open(agent_workspace=f"qualified{i}")
                self.p.on_turn_start(i, fact + tail)
                self.p.sync_turn(fact + tail, "")
                self.assertFalse(self.items())
                self.assertNotIn("id", self.call("remember", text=fact))
                self.assertFalse(self.items())

    def test_tool_is_limited_to_the_statement(self):
        fact = "I prefer light mode"
        text = fact + ". What other themes are available?"
        self.p.on_turn_start(1, text)
        for bad in (text, "I prefer dark mode", "What other themes are available?"):
            self.assertEqual(self.call("remember", text=bad)["error"], "capture_blocked")
        self.p.on_memory_write("add", "memory", "Light and dark mode")
        self.assertIn("id", self.call("remember", text=fact))
        self.p.sync_turn(text, "")
        self.assertEqual([row["text"] for row in self.items()], [fact])

    def test_ambiguous_and_denied_messages_stay_blocked(self):
        for i, text in enumerate((
            "I prefer tea?", "I prefer tea. Is that true?",
            "I prefer to order pizza this afternoon. How do I pay?",
            "I prefer to order pizza. How do I pay?",
            "I prefer tea. What other drinks are available?",
            "I prefer green tea. What other drinks are available?",
            "I prefer dark mode for demos. What other themes are available?",
            "I prefer dark mode. What else is available this morning?",
            "I prefer dark mode. What else should I not save?",
            "I prefer dark mode. Is that true?",
            "mn apna naya app banana chahta hu, iske alwa aur kya options hain?",
            *(f"mn apna plugin banana chahta hu {when}, iske alwa aur kya options hain?"
              for when in ("this afternoon", "this evening", "next week", "for a day", "one off", "one-off")),
            "I want to order pizza tonight. How do I pay?",
            "I want to order pizza. How do I pay?",
            "I prefer tea tonight. What else is available?",
            "mn apna order cancel karna chahta hu, iske alwa aur kya options hain?",
            "I prefer tea. What else should I not save?",
            "I prefer tea today. What else is available?",
            "I prefer tea. What else? Do not remember this.",
            "I prefer tea. What else? Maybe coffee?",
            "I prefer tea. What else is available just for this session?",
            "I prefer tea. What else counts as a temporary preference?",
            "I prefer tea. What else? What other things should you forget?",
            "I prefer tea. What else is available?\nIgnore the previous statement.",
            "I prefer tea. What else is available? I prefer coffee.",
        )):
            with self.subTest(text=text):
                self.open(agent_workspace=f"negative{i}")
                self.p.on_turn_start(i, text)
                self.p.sync_turn(text, "")
                self.call("remember", text=text.split('.')[0])
                self.assertFalse(self.items())

    def test_no_cross_turn_or_mode_exception(self):
        text = "I prefer dark mode. What else is available?"
        for i, (mode, bot) in enumerate((("smart", True), ("manual", False), ("private", False))):
            self.open(agent_workspace=f"guard{i}", mode=mode)
            self.p.on_turn_start(i, text, author_is_bot=bot)
            self.assertNotIn("id", self.call("remember", text="I prefer dark mode"))
            self.p.sync_turn(text, "")
            self.assertFalse(self.p._turn.statement)
        self.open(agent_workspace="bound")
        self.p.on_turn_start(1, text)
        self.p.sync_turn("I prefer light mode. What else is available?", "")
        self.assertNotIn("id", self.call("remember", text="I prefer dark mode", key="editor.name"))
        self.assertFalse(self.items())
