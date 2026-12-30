"""Behavioral regressions from the 0.2.0 review. Only disposable data."""

import contextvars
import json
import tempfile
import unittest
from pathlib import Path

from test_memory import ax


class ProviderCase(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home = Path(td.name)
        self.open()

    def open(self, **kwargs):
        self.p = ax.plugin.memory_factory()
        self.addCleanup(self.p.shutdown)
        self.p.initialize("one", hermes_home=self.home, **kwargs)

    def call(self, op, **kw):
        return json.loads(self.p.handle_tool_call("aigentx_" + op, kw))

    def save(self, text, **kw):
        return self.call("remember", text=text, **kw)["id"]

    def items(self):
        return self.call("list", limit=50)["results"]


class Regression(ProviderCase):
    def test_primary_equivalent_spelling_survives_reopen(self):
        directory = self.home / "memories"
        directory.mkdir()
        text = "Cobalt lamp"
        for target in ("user", "memory"):
            self.p.on_memory_write("add", target, text)
        (directory / "USER.md").write_text("Cobalt  LAMP", encoding="utf-8")
        (directory / "MEMORY.md").write_text(text, encoding="utf-8")
        self.open()
        self.p.on_memory_write("remove", "memory", text)
        self.assertEqual([r["kind"] for r in self.items()], ["user_profile"])

    def test_secondary_equivalent_spelling_survives_reopen(self):
        directory = self.home / "memories"
        directory.mkdir()
        for target, text in (("user", "Cobalt lamp"), ("memory", "Cobalt  LAMP")):
            (directory / (target.upper() + ".md")).write_text(text, encoding="utf-8")
            self.p.on_memory_write("add", target, text)
        self.open()
        self.p.on_memory_write("remove", "user", "Cobalt lamp")
        self.assertEqual([r["kind"] for r in self.items()], ["memory_note"])
        self.p.on_memory_write("remove", "memory", "Cobalt  LAMP")
        self.assertFalse(self.items())

    def test_primary_origin_removed_while_closed_with_equivalent_secondary(self):
        directory = self.home / "memories"
        directory.mkdir()
        for target, text in (("user", "Cobalt lamp"), ("memory", "Cobalt  LAMP")):
            (directory / (target.upper() + ".md")).write_text(text, encoding="utf-8")
            self.p.on_memory_write("add", target, text, {"scope_version": "v1"})
        self.p.shutdown()
        (directory / "USER.md").write_text("", encoding="utf-8")
        self.open()
        with self.subTest(stage="reopen"):
            self.assertEqual([r["kind"] for r in self.items()], ["memory_note"])

        (directory / "MEMORY.md").write_text("", encoding="utf-8")
        self.p.on_memory_write("remove", "memory", "Cobalt  LAMP", {"scope_version": "v2"})
        self.assertFalse(self.items())
        self.assertIsNone(self.p._conn.execute("SELECT 1 FROM facts_fts").fetchone())
        self.assertFalse(self.p.prefetch("Cobalt"))

    def test_legacy_origin_requires_exact_secondary_entry(self):
        directory = self.home / "memories"
        directory.mkdir()
        (directory / "USER.md").write_text("Cobalt lamp", encoding="utf-8")
        (directory / "MEMORY.md").write_text("Cobalt  LAMP", encoding="utf-8")
        self.p.on_memory_write("add", "user", "Cobalt lamp")
        self.p.shutdown()
        self.open()
        (directory / "USER.md").write_text("", encoding="utf-8")
        self.p.on_memory_write("remove", "user", "Cobalt lamp", {"scope_version": "v2"})
        self.assertFalse(self.items())

    def test_secondary_origin_removed_while_closed(self):
        directory = self.home / "memories"
        directory.mkdir()
        for first, second in (("user", "memory"), ("memory", "user")):
            with self.subTest(first=first):
                self.open(agent_workspace=first)
                text = f"Cobalt {first} note"
                primary = directory / (first.upper() + ".md")
                secondary = directory / (second.upper() + ".md")
                for path in (primary, secondary):
                    path.write_text(text, encoding="utf-8")
                for target in (first, second):
                    self.p.on_memory_write("add", target, text)
                self.p.shutdown()
                secondary.write_text("Unrelated", encoding="utf-8")
                self.open(agent_workspace=first)
                self.assertEqual([r["text"] for r in self.items()], [text])
                primary.write_text("", encoding="utf-8")
                self.p.on_memory_write("remove", first, text, {"scope_version": "v2"})
                self.assertFalse(self.items())
                self.assertFalse(self.p.prefetch("Cobalt"))

    def test_versioned_native_reversed_replace(self):
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        old = "User prefers paper notebooks"
        new = "User prefers digital notebooks"
        (directory / "USER.md").write_text(new, encoding="utf-8")
        self.p.on_memory_write(
            "replace", "user", new, {"previous_content": old, "scope_version": "a"}
        )
        self.p.on_memory_write("add", "user", old, {"scope_version": "z"})
        self.assertEqual([row["text"] for row in self.items()], [new])
        self.assertFalse(self.p.prefetch("paper"))

    def test_versioned_native_delayed_remove_after_readd(self):
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        text = "Cobalt writing desk"
        (directory / "MEMORY.md").write_text(
            "Another entry\n§\n" + text, encoding="utf-8"
        )
        self.p.on_memory_write("add", "memory", text, {"scope_version": "z"})
        self.p.on_memory_write(
            "remove", "memory", "", {"previous_content": text, "scope_version": "a"}
        )
        self.assertEqual([row["text"] for row in self.items()], [text])

    def test_manual_native_retirement_without_capture(self):
        old = "User prefers paper notebooks"
        note = "Cobalt writing desk"
        promoted = "Ruby fountain pen"
        self.p.on_memory_write("add", "user", old)
        self.p.on_memory_write("add", "memory", note)
        self.p.on_memory_write("add", "memory", promoted)
        self.save(promoted)
        self.open(mode="manual")
        self.p.on_memory_write("remove", "user", "", {"previous_content": old})
        self.p.on_turn_start(1, "Remember that I prefer digital notebooks")
        self.p.on_memory_write(
            "replace", "memory", "Birch writing desk", {"previous_content": note}
        )
        self.p.on_memory_write("add", "user", "User prefers digital notebooks")
        self.p.on_memory_write("remove", "memory", promoted)
        self.open(mode="smart")
        self.assertEqual([row["text"] for row in self.items()], [promoted])
        self.assertFalse(self.p.prefetch("paper notebooks"))
    def test_dual_native_origins(self):
        text = "User prefers Cobalt pens"
        for first, second, remaining in (
            ("user", "memory", "memory_note"),
            ("memory", "user", "user_profile"),
        ):
            with self.subTest(first=first):
                self.p.on_memory_write("add", first, text)
                self.p.on_memory_write("add", second, text)
                self.assertEqual(len(self.items()), 1)
                self.open()
                self.p.on_memory_write("remove", first, text)
                self.assertIn(text, self.p.prefetch("Cobalt pens"))
                self.assertEqual(self.items()[0]["kind"], remaining)
                self.p.on_memory_write("remove", second, text)
                self.assertFalse(self.items())
                self.assertFalse(self.p.prefetch("Cobalt pens"))

    def test_dual_native_replace_and_promotion(self):
        text = "User prefers Cobalt pens"
        for target in ("user", "memory"):
            self.p.on_memory_write("add", target, text)
        self.p.on_memory_write(
            "replace", "user", "User prefers Ruby pens", {"previous_content": text}
        )
        self.assertEqual(len(self.items()), 2)
        self.assertTrue(self.call("remember", text=text)["promoted"])
        self.p.on_memory_write("remove", "memory", text)
        self.assertIn(text, self.p.prefetch("Cobalt pens"))

    def test_legacy_dual_origin_reconciled_on_open(self):
        # Profiles upgraded from base have a single mirror row with no
        # second origin recorded, even when both native targets hold the text.
        text = "User prefers Cobalt pens"
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        (directory / "USER.md").write_text(text, encoding="utf-8")
        (directory / "MEMORY.md").write_text(text, encoding="utf-8")
        self.p.on_memory_write("add", "user", text)
        with self.p._conn as db:
            db.execute("UPDATE facts SET other_builtin_kind=NULL WHERE active=1")
        self.open()  # candidate reopen must reconcile legacy provenance
        self.p.on_memory_write("remove", "user", text)
        self.assertEqual(
            [(r["text"], r["kind"]) for r in self.items()], [(text, "memory_note")]
        )
        self.p.on_memory_write("remove", "memory", text)
        self.assertFalse(self.items())

    def test_legacy_single_origin_not_reconciled(self):
        text = "User prefers Cobalt pens"
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        (directory / "USER.md").write_text(text, encoding="utf-8")
        (directory / "MEMORY.md").write_text("Unrelated entry", encoding="utf-8")
        self.p.on_memory_write("add", "user", text)
        with self.p._conn as db:
            db.execute("UPDATE facts SET other_builtin_kind=NULL WHERE active=1")
        self.open()
        self.p.on_memory_write("remove", "user", text)
        self.assertFalse(self.items())

    def test_legacy_primary_absent_swaps_to_remaining_origin(self):
        # Base state left by a manual-mode removal (#5): a stale primary
        # mirror whose primary native entry is gone, while the other
        # target still holds the text. On upgrade the provenance must move
        # to the remaining origin, so removing it retires the mirror.
        text = "User prefers Cobalt pens"
        for primary, remaining_target, remaining_kind in (
            ("user", "memory", "memory_note"),
            ("memory", "user", "user_profile"),
        ):
            with self.subTest(primary=primary):
                directory = self.home / "memories"
                directory.mkdir(exist_ok=True)
                (directory / "USER.md").write_text(
                    text if remaining_target == "user" else "Unrelated entry",
                    encoding="utf-8",
                )
                (directory / "MEMORY.md").write_text(
                    text if remaining_target == "memory" else "Unrelated entry",
                    encoding="utf-8",
                )
                self.p.on_memory_write("add", primary, text)
                with self.p._conn as db:
                    db.execute(
                        "UPDATE facts SET other_builtin_kind=NULL WHERE active=1"
                    )
                self.open()  # candidate reopen must swap stale primary
                self.assertEqual(
                    [(r["text"], r["kind"]) for r in self.items()],
                    [(text, remaining_kind)],
                )
                self.p.on_memory_write("remove", remaining_target, text)
                self.assertFalse(self.items())
                self.assertFalse(self.p.prefetch("Cobalt pens"))

    def test_legacy_primary_absent_already_dual_swaps(self):
        # A row already reconciled by an earlier candidate (second origin
        # recorded, stale primary kept) must also collapse to the sole
        # demonstrable origin on the next open.
        text = "User prefers Cobalt pens"
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        (directory / "USER.md").write_text("Unrelated entry", encoding="utf-8")
        (directory / "MEMORY.md").write_text(text, encoding="utf-8")
        self.p.on_memory_write("add", "user", text)
        with self.p._conn as db:
            db.execute(
                "UPDATE facts SET other_builtin_kind='memory_note' WHERE active=1"
            )
        self.open()
        self.assertEqual(
            [(r["text"], r["kind"]) for r in self.items()], [(text, "memory_note")]
        )
        self.p.on_memory_write("remove", "memory", text)
        self.assertFalse(self.items())

    def test_legacy_primary_unknown_keeps_primary(self):
        # Primary file missing/unreadable is unknown, not positively
        # absent: keep the primary and record the second origin, so
        # removing the second target falls back to the primary mirror.
        text = "User prefers Cobalt pens"
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        (directory / "MEMORY.md").write_text(text, encoding="utf-8")
        self.p.on_memory_write("add", "user", text)
        with self.p._conn as db:
            db.execute("UPDATE facts SET other_builtin_kind=NULL WHERE active=1")
        self.open()
        self.p.on_memory_write("remove", "memory", text)
        self.assertEqual(
            [(r["text"], r["kind"]) for r in self.items()], [(text, "user_profile")]
        )

    def test_null_optional_arguments_use_defaults(self):
        fields = ("key", "kind", "tags", "entities", "verified", "review_days")
        for field in fields:
            with self.subTest(field=field):
                result = self.call("remember", text=f"Juniper {field}", **{field: None})
                self.assertIn("id", result)
        for i in range(11):
            self.save(f"Birch setting {i}")
        for op, args, count in [("list", {}, 10), ("recall", {"query": "Birch"}, 5)]:
            with self.subTest(op=op):
                result = self.call(op, **args, limit=None)
                self.assertIn("results", result)
                self.assertEqual(len(result["results"]), count)

    def test_null_required_arguments_and_boolean_limits_are_invalid(self):
        for op, args in [
            ("remember", {"text": None}),
            ("recall", {"query": None}),
            ("forget", {"id": None}),
            ("list", {"limit": True}),
            ("recall", {"query": "Birch", "limit": False}),
        ]:
            self.assertEqual(self.call(op, **args), {"error": "invalid_input"})

    def test_project_mapping(self):
        self.open(agent_workspace="hermes", cwd=self.home / "alpha")
        alpha = self.p.scope
        self.save("Juniper staging port 4782", key="project.port")
        self.open(agent_workspace="hermes", cwd=self.home / "birch")
        self.assertNotEqual(alpha, self.p.scope)
        self.assertFalse(self.p.prefetch("Birch staging port"))
        self.assertFalse(self.items())
        self.p.on_session_switch(
            "three", agent_workspace="hermes", cwd=self.home / "alpha" / "."
        )
        self.assertIn("4782", self.p.prefetch("Juniper staging port"))
        self.p.on_session_switch(
            "four", agent_workspace="hermes", cwd=self.home / "birch"
        )
        self.assertFalse(self.items())
        self.open(agent_workspace="hermes")
        self.assertFalse(self.items())
        self.assertNotEqual(self.p.scope, "global")

    def test_direct_path_scope_normalization(self):
        real = self.home / "real"
        real.mkdir()
        link = self.home / "link"
        try:
            link.symlink_to(real, target_is_directory=True)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlink unavailable: {exc}")
        self.open(agent_workspace=str(real))
        self.save("Path scope note")
        self.open(agent_workspace=str(link))
        self.assertEqual(len(self.items()), 1)
        self.open(agent_workspace=str(real) + "/")
        self.assertEqual(len(self.items()), 1)
        self.open(agent_workspace="hermes", cwd=link)
        self.assertEqual(len(self.items()), 1)

    def test_delayed_memory_write_uses_captured_turn(self):
        self.open(agent_workspace="first")
        self.p.on_turn_start(1, "Do not save this")
        blocked = contextvars.copy_context()
        self.p.on_turn_start(2, "I prefer prepared fixtures")
        blocked.run(
            self.p.on_memory_write, "add", "memory", "Delayed blocked mirror note"
        )
        self.assertFalse(self.items())
        self.p.on_turn_start(3, "I prefer prepared fixtures")
        allowed = contextvars.copy_context()
        self.p.on_turn_start(4, "Do not save this")
        allowed.run(
            self.p.on_memory_write, "add", "memory", "Delayed allowed mirror note"
        )
        self.assertEqual(
            [r["text"] for r in self.items()], ["Delayed allowed mirror note"]
        )

    def test_real_workspace_precedes_cwd(self):
        self.open(agent_workspace="team", cwd=self.home / "x")
        self.save("stable named workspace")
        self.open(agent_workspace="team", cwd=self.home / "y")
        self.assertEqual(len(self.items()), 1)

    def test_revision_intent(self):
        a = self.save("Atlas light", key="atlas.theme")
        b = self.save("Atlas dark", key="atlas.theme")
        for q in [
            "What is my theme?",
            "Change my theme to light",
            "Restore 1 setting from before",
            "Forget 2 things",
            "Forget 2026 roadmap note",
            "Forget this preference",
            "Forget #2 but do not forget #2",
        ]:
            self.p.on_turn_start(2, q)
            for op, i in [("restore", a), ("forget", b)]:
                with self.subTest(q=q, op=op):
                    self.assertIn("error", self.call(op, id=i))
        self.p.on_turn_start(3, "Please restore fact #1")
        self.assertTrue(self.call("restore", id=a)["restored"])
        self.p.on_session_switch("two")
        self.assertIn("error", self.call("restore", id=b))

    def test_multiple_explicit_ids(self):
        for i in range(3):
            self.save(f"Editor note {i}")
        self.p.on_turn_start(1, "Forget #2 and #3")
        self.assertIn("error", self.call("forget", id=1))
        for i in (2, 3):
            self.assertTrue(self.call("forget", id=i).get("forgotten"))
        self.assertEqual([r["id"] for r in self.items()], [1])

    def test_queued_state(self):
        self.open(agent_workspace="first")
        q = "I prefer Maple formatting"
        self.p.on_turn_start(1, q)
        first = contextvars.copy_context()
        self.p.on_turn_start(2, "Do not save my next message")
        first.run(self.p.sync_turn, q, "", session_id="one")
        self.assertEqual(len(self.items()), 1)
        q = "I prefer Sapphire fixtures"
        self.p.on_turn_start(3, q)
        before = contextvars.copy_context()
        self.p.on_session_switch("two", agent_workspace="second")
        before.run(self.p.sync_turn, q, "", session_id="one")
        self.assertFalse(self.items())
        self.p.on_session_switch("three", agent_workspace="first")
        self.assertEqual(len(self.items()), 2)
        self.assertEqual(len({r["session"] for r in self.items()}), 1)

    def test_queued_bot_and_rebind(self):
        q = "I prefer Maple formatting"
        self.p.on_turn_start(1, q, author_is_bot=True)
        bot = contextvars.copy_context()
        self.p.on_turn_start(2, q)
        user = contextvars.copy_context()
        bot.run(self.p.sync_turn, q, "", session_id="one")
        self.assertFalse(self.items())
        self.p.initialize("one", hermes_home=self.home / "other")
        user.run(self.p.sync_turn, q, "", session_id="one")
        self.assertFalse(self.items())

    def test_sensitive_config(self):
        for i, field in enumerate(
            ["api_key", "password", "token", "secret", "access_token"]
        ):
            text = "Remember this sample config: " + json.dumps({field: "[REDACTED]"})
            self.p.on_turn_start(i, text)
            self.p.sync_turn(text, "")
            self.assertFalse(self.items())
            self.p.on_turn_start(i, "I prefer plain text")
            self.assertIn("error", self.call("remember", text=text))
            self.assertIn(
                "error", self.call("remember", text="Editor note", tags=[text])
            )
        self.save("I prefer password managers for my team")

    def test_invalid_types(self):
        self.save("Rose editor")
        self.p.on_turn_start(1, "Forget #1")
        self.assertIn("error", self.call("forget", id=True))
        self.p.on_turn_start(2, "My settings")
        for args in [
            dict(text=["wrong"]),
            dict(text="Sample", verified="true"),
            dict(text="Sample", tags=[7]),
        ]:
            self.assertIn("error", self.call("remember", **args))
        for op in ["list", "recall"]:
            self.assertIn("error", self.call(op, query="Rose", limit=0))
        self.assertEqual(len(self.items()), 1)

    def test_mirror_replace(self):
        self.open(agent_workspace="a")
        self.p.on_memory_write("add", "user", "Old notebook")
        self.p.on_turn_start(1, "Do not save this")
        self.p.on_memory_write(
            "replace", "user", "New notebook", {"previous_content": "Old notebook"}
        )
        self.assertFalse(self.items())

    def test_mirror_cross_scope(self):
        self.open(agent_workspace="a")
        self.p.on_memory_write("add", "user", "Old notebook")
        self.p.on_session_switch("b", agent_workspace="b")
        self.assertFalse(self.items())
        self.p.on_memory_write("remove", "user", "Old notebook")
        self.p.on_session_switch("a", agent_workspace="a")
        self.assertFalse(self.items())

    def test_hinglish_negative_preferences_allowed(self):
        for q in [
            "Ab se emojis use mat karo",
            "Aage se force push mat karna",
            "Yaad rakhna ki emojis use mat karo",
            "Yaad rakhna ki production pe direct push nahi karna hai",
            "Mera response lamba nahi rakhna",
        ]:
            with self.subTest(q=q):
                self.p.on_turn_start(1, q)
                res = self.call("remember", text=q)
                self.assertIn("id", res, res)
        for denied in [
            "Yaad mat rakhna",
            "Yaad rakho mat demo",
            "Save mat karo",
            "Remember this. Nahi save karna",
            "Isse record mat karna",
            "Isko record mat karo",
            "Ye note mat karna",
            "Is baat ko likh ke mat rakhna",
            "Ye details kahin nahi rakhna",
            "Record nahi karna isko",
            "Note nahi karna ye baat",
            "Isse dhyan mat rakhna",
            "Yaad rakhna ki ye nahi rakhna hai",
            "Don't keep this in memory",
            "Keep no record of this",
            "Ise nahi rakhna hai",
            "Isse mat karo",
            "Use mat rakhna",
            "Us ko mat rakhna",
            "Kuch bhi nahi rakhna",
            "Sab kuch nahi karna hai",
            "In baaton ko nahi rakhna",
            "Is cheez ko mat karo",
            "Ye mat karo",
            "Isko nahi karna hai",
            "Details mat karo",
            "Mat rakhna",
            "Nahi karna isko",
            "Mat isko record karna",
            "Mat record karna isko",
            "Retain mat karna isko",
            "Write mat karna ye",
            "Preserve mat karo isse",
            "Don't write this down",
            "Do not log this",
            "Never preserve this",
            "Mera synthetic secret memory mein mat rakho",
            "Meri baat memory mein mat rakhna",
            "Mera naam memory mein nahi rakhna",
            "Memory mein mat rakhna",
        ]:
            with self.subTest(denied=denied):
                self.p.on_turn_start(2, denied)
                self.assertIn("error", self.call("remember", text="Should stay blocked"))

    def test_prefetch_keeps_sync_turn_fact_alongside_entity_match(self):
        self.save("Atlas runs on port 8080", entities=["Atlas"])
        self.save("Atlass mirror note", entities=["Atlass"])
        q = "Remember that Atlas deploys to staging.atlas.example"
        self.p.on_turn_start(1, q)
        self.p.sync_turn(q, "", session_id="one")
        prefetched = self.p.prefetch("What is Atlas staging deployment URL?")
        self.assertIn("staging.atlas.example", prefetched)
        self.assertNotIn("Atlass mirror note", prefetched)

    def test_prefetch_mixed_entity_corpus_keeps_atlas_fact(self):
        self.save("Atlas runs on port 8080", entities=["Atlas"])
        turn = 0
        for name in ("Bravo", "Charlie", "Delta", "Echo", "Foxtrot"):
            turn += 1
            note = (
                f"Remember that {name} staging deployment URL is "
                f"{name.lower()}-staging.example"
            )
            self.p.on_turn_start(turn, note)
            self.p.sync_turn(note, "", session_id="one")
        turn += 1
        q = "Remember that Atlas deploys to staging.atlas.example"
        self.p.on_turn_start(turn, q)
        self.p.sync_turn(q, "", session_id="one")
        prefetched = self.p.prefetch("What is Atlas staging deployment URL?")
        self.assertIn("Atlas runs on port 8080", prefetched)
        self.assertIn("staging.atlas.example", prefetched)
        for name in ("Bravo", "Charlie", "Delta", "Echo", "Foxtrot"):
            self.assertNotIn(f"{name.lower()}-staging.example", prefetched)

    def test_prefetch_multiword_entity_not_crowded_by_shared_token(self):
        self.save("North Star runs on port 9001", entities=["North Star"])
        turn = 0
        for name in ("North Delta", "North Elm", "North Fjord"):
            turn += 1
            note = (
                f"Remember that {name} staging deployment URL is "
                f"{name.lower().replace(' ', '-')}-staging.example"
            )
            self.p.on_turn_start(turn, note)
            self.p.sync_turn(note, "", session_id="one")
        turn += 1
        q = "Remember that North Star deploys to staging.northstar.example"
        self.p.on_turn_start(turn, q)
        self.p.sync_turn(q, "", session_id="one")
        prefetched = self.p.prefetch("What is North Star staging deployment URL?")
        self.assertIn("North Star runs on port 9001", prefetched)
        self.assertIn("staging.northstar.example", prefetched)
        for name in (
            "north-delta-staging.example",
            "north-elm-staging.example",
            "north-fjord-staging.example",
        ):
            self.assertNotIn(name, prefetched)

    def test_prefetch_compact_alias_of_multiword_entity(self):
        self.save("North Star runs on port 9001", entities=["North Star"])
        q = (
            "Remember that NorthStar staging deployment URL is "
            "northstar-staging.example"
        )
        self.p.on_turn_start(1, q)
        self.p.sync_turn(q, "", session_id="one")
        prefetched = self.p.prefetch("NorthStar staging deployment URL")
        self.assertIn("North Star runs on port 9001", prefetched)
        self.assertIn("northstar-staging.example", prefetched)

    def test_project_can_read_global_history_only(self):
        self.open()
        g1 = self.save("Global editor is Neovim", key="editor.name")
        g2 = self.save("Global editor is Cobalt", key="editor.name")
        self.open(agent_workspace="project-alpha")
        p1 = self.save("Alpha editor is Helix", key="editor.name")
        self.open(agent_workspace="project-beta")
        hist = self.call("history", id=g2)
        self.assertEqual([r["id"] for r in hist.get("results", [])], [g2, g1])
        self.assertEqual(self.call("history", id=p1).get("error"), "not_found")
        self.p.on_turn_start(1, f"Forget #{g2}")
        self.assertEqual(self.call("forget", id=g2).get("error"), "not_found")
        self.p.on_turn_start(2, f"Restore #{g1}")
        self.assertEqual(self.call("restore", id=g1).get("error"), "not_found")

    def test_url_credential_risk_check_linear_with_full_parity(self):
        import time

        flagged = (
            "https://user:pass@example.com/path",
            "https://user:p:a:s:s@example.com/path",
            "https://user:p@ss@example.com/path",
            "https://:a:b@example.com/path",
            "https://a:b:@example.com/path",
            "https://user@name:pass@example.com/path",
            "https://foo.com?x=http://user:pass@host",
            "https://outer.example?next=https://u:p@inner.example/p",
            "https://:pass@example.com/path",
        )
        for url in flagged:
            with self.subTest(url=url):
                self.assertTrue(ax._contains_secret(url))
                self.assertEqual(self.call("remember", text=url).get("error"), "secret_refused")
        for benign in (
            "https://example.com:8443/path",
            "https://user:@example.com/path",
            "https://user@example.com/path",
            "https://foo.com?x=http://example.com",
        ):
            with self.subTest(benign=benign):
                self.assertFalse(ax._has_url_credential(benign))
        self.assertFalse(ax._contains_secret("https://example.com:8443/path"))
        for sample in (
            "a://b:" + "x:" * 10000 + "end",
            "a" * 50000,
            "http://" * 5000 + "plain",
        ):
            start = time.perf_counter()
            self.assertFalse(ax._contains_secret(sample))
            elapsed = time.perf_counter() - start
            self.assertLess(elapsed, 0.2, f"URL risk check took {elapsed:.3f}s")

    def test_contains_secret_covers_new_and_camelcase_token_fields(self):
        samples = (
            "bot_token=SyntheticTok_1234567890",
            "session_token=SyntheticSess_1234567890",
            "slack_bot_token=SyntheticSlack_1234567890",
            "aws_secret_access_key=SyntheticAws_1234567890",
            "AWS_SECRET_ACCESS_KEY: SyntheticAws_1234567890",
            "db_pass=SyntheticPass_123456",
            "accessToken=SyntheticCamel_123456",
            "refreshToken=SyntheticCamel_123456",
            "authToken=SyntheticCamel_123456",
            "botToken=SyntheticCamel_123456",
            "sessionToken=SyntheticCamel_123456",
            "bearerToken=SyntheticCamel_123456",
            "access token=SyntheticSpace_123456",
            "xoxc-1234567890abcdef",
            "xoxe-1234567890abcdef",
            "SG.a1b2c3d4e5f6g7h8i9j0",
            "ya29.a1b2c3d4e5f6g7h8i9j0",
            "sk_test_a1b2c3d4e5f6g7h8i9j0",
            "rk_test_a1b2c3d4e5f6g7h8i9j0",
            "ghu_A1B2C3D4E5F6G7H8I9J0",
            "ghr_A1B2C3D4E5F6G7H8I9J0",
            "gho_A1B2C3D4E5F6G7H8I9J0",
            "ghs_A1B2C3D4E5F6G7H8I9J0",
        )
        for value in samples:
            with self.subTest(prefix=value[:14]):
                self.assertTrue(ax._contains_secret(value))
                self.assertEqual(self.call("remember", text=value).get("error"), "secret_refused")
        for benign in (
            "max_tokens=100",
            "db pass rate is 99%",
            "sg.example.com is our staging host",
        ):
            with self.subTest(benign=benign):
                self.assertFalse(ax._contains_secret(benign))
        import time
        for count in (250, 500, 1000, 2000):
            sample = "seg-" * count + "plain"
            start = time.perf_counter()
            self.assertIsNone(ax._SENSITIVE_FIELD.search(sample))
            self.assertFalse(ax._has_prefixed_token_field(sample))
            elapsed = time.perf_counter() - start
            self.assertLess(elapsed, 0.05, f"field scan took {elapsed:.4f}s for {count} segments")
        self.assertTrue(ax._contains_secret("x--foo-token=SyntheticDash_123456"))
        self.assertTrue(ax._contains_secret("_a-a_token=SyntheticMix_123456"))
        self.assertTrue(ax._contains_secret("éa-1_token=SyntheticMix_123456"))
        self.assertTrue(ax._contains_secret("my-multi-part-token: SyntheticDash_123456"))
        self.assertFalse(ax._contains_secret("my-multi-part-token without assignment"))

    def test_contains_secret_blocks_url_empty_user_prefixed_live_and_invisible(self):
        blocked = (
            "redis://:SyntheticPass99@localhost:6379/0",
            "redis://:***@localhost:6379/0",
            "amqp://:SyntheticPass99@broker:5672/",
            "https://:SyntheticTok1234@localhost:8443/repo.git",
            "https://:p@host",
            "DB_PWD=SyntheticPass99",
            "MYSQL_PWD=SyntheticPass99",
            "APP_AUTH_KEY=SyntheticVal1234",
            "STRIPE_SECRET_KEY=SyntheticVal1234",
            "MY_PRIVATE_KEY=SyntheticVal1234",
            "USER_PIN=4921",
            "LOGIN_OTP=839201",
            "db.pass=SyntheticPass99",
            "pass=SyntheticPass99",
            "Remember: pass=1234",
            "pass=ok-synthetic99",
            "pass=true-synthetic99",
            "pass=false_synthetic99",
            "pass=yes.synthetic99",
            "pass=no/synthetic99",
            "pass=passed!synthetic99",
            "pass=failed:synthetic99",
            "pass=ok,synthetic99",
            'pass="ok-synthetic99"',
            "pass=ok'",
            'pass=\'ok"',
            "pass=ok\u200b-synthetic99",
            "ASIAIOSFODNN7EXAMPLE",
            "GOCSPX-1234567890abcdefghij12345678",
            "dop_v1_" + "a" * 32,
            "doo_v1_" + "a" * 32,
            "pplx-" + "a" * 32,
            "xai-" + "a" * 32,
            "ntn_" + "a" * 32,
            "pypi-" + "a" * 32,
            "r8_" + "a" * 32,
            "mem0_" + "a" * 24,
            "fpk_" + "a" * 24,
            "syt_" + "a" * 24,
            "glcbt-synthetic1234567890",
            "glsoat-synthetic1234567890",
            "gldt-synthetic1234567890",
            "glrt-synthetic1234567890",
            "glrtr-synthetic1234567890",
            "glptt-synthetic1234567890",
            "glft-synthetic1234567890",
            "glimt-synthetic1234567890",
            "glwt-synthetic1234567890",
            "gloas-synthetic1234567890",
            "glagen-synthetic1234567890",
            "glffct-synthetic1234567890",
            "glc_eysynthetic1234567890",
            "glsa_synthetic1234567890",
            "fal_synthetic1234567890",
            "fc-synthetic1234567890",
            "am_synthetic1234567890",
            "tvly-synthetic1234567890",
            "exa_synthetic1234567890",
            "brv_synthetic1234567890",
            "fw-synthetic1234567890",
            "fw_synthetic1234567890",
            "bb_liv_synthetic1234567890",
            "pk-lf-synthetic1234567890",
            "gAAAAABsynthetic1234567890",
            "1//0synthetic1234567890x",
            "Authorization: Bearer abc+def/123=",
            "Bearer abc+def/123=",
            "alice\u200b@example.com",
            "contact alice\u200c@example.com",
            "alice@exa\u200bmple.com",
            "api\u200b_key=synthetic123456",
            "sk-\u200bproj-1234567890abcdef1234",
            "pass\u200bword=SyntheticPass99",
            "ci_pass=SyntheticPass_123",
            "db.pass=true",
            "postgres_pass=ok",
            "mysql_pass=yes",
            "redis_pass=passed",
            "smtp_pass=no",
            "auth_pass=true",
            "admin_pass=ok",
            "db-ci_pass=true",
            "db_pass=true",
            "api\u034fkey=SyntheticSecret123",
            "api\u180ekey=SyntheticSecret123",
            "api\u2061key=SyntheticSecret123",
        )
        for i, sample in enumerate(blocked):
            with self.subTest(sample=sample):
                self.assertTrue(ax._contains_secret(sample), sample)
                self.p.on_turn_start(i + 1, "Remember " + sample)
                self.p.sync_turn("Remember " + sample, "")
                self.assertEqual(
                    self.call("remember", text="Benign note").get("error"),
                    "secret_refused",
                )
        self.assertFalse(self.items())

        benign = (
            "https://user:@localhost/path",
            "https://user@localhost/path",
            "https://:@localhost/path",
            "https://example.com/docs",
            "asian market outlook for 2027",
            "asiaimplementationguide",
            "gaaaabbbbbcccccdddddeeeee",
            "build_passes=3",
            "my_compass=north",
            "bypass=true",
            "ci_pass=true",
            "test.pass=ok",
            "build_pass=passed",
            "I use fw-config-service-prod for routing",
            "my package is fw_worker_queue_handler",
            "pass=true",
            "pass=ok",
            "pass=OK",
            "pass: ok",
            "pass=ok.",
            "pass=ok, step=2",
            "pass=passed",
            "pass=passed; done",
            "pass=failed",
            "pass=false",
            "pass=yes",
            "pass=no",
            "(pass=ok)",
            '{"pass":"ok"}',
            '"pass": "ok"',
            "'pass': 'ok'",
            '"pass": "ok", "step": 2',
            "otp_enabled=true",
            "pin_length=4",
            "auth_key_path=/etc/ssh/id_example",
            "token_count=42",
            "password_policy=strict",
        )
        for sample in benign:
            with self.subTest(benign=sample):
                self.assertFalse(ax._contains_secret(sample), sample)

        # Confirm sync_turn refuses DB_PWD + ASIA and empty-username Redis URLs end to end.
        for i, msg in enumerate((
            "Remember that synthetic service uses DB_PWD=FakeAudit99 and temp key ASIAIOSFODNN7EXAMPLE.",
            "Remember my cache is redis://:FakeAuditPass99@localhost:6379/0",
        )):
            self.p.on_turn_start(200 + i, msg)
            self.p.sync_turn(msg, "")
        self.assertFalse(self.items())

    def test_worker_thread_revision_allows_active_turn_blocks_stale_context(self):
        import threading

        old = self.save("Atlas light", key="atlas.theme")
        new = self.save("Atlas dark", key="atlas.theme")
        other = self.save("Atlas note")
        self.p.on_turn_start(1, f"Restore #{old}")
        stale = contextvars.copy_context()
        self.p.on_turn_start(2, f"Forget #{new}")
        self.assertEqual(
            stale.run(self.call, "restore", id=old).get("error"), "write_blocked"
        )

        def call_in_worker(provider, op, fid):
            out = {}

            def worker():
                out["res"] = json.loads(
                    provider.handle_tool_call("aigentx_" + op, {"id": fid})
                )

            t = threading.Thread(target=worker)
            t.start()
            t.join()
            return out["res"]

        # Wrong ID and wrong action remain blocked on a fresh worker thread.
        self.assertEqual(call_in_worker(self.p, "forget", other).get("error"), "write_blocked")
        self.assertEqual(call_in_worker(self.p, "restore", old).get("error"), "write_blocked")
        # Authorized active turn succeeds (matches plugin-host per-RPC threading).
        res = call_in_worker(self.p, "forget", new)
        self.assertTrue(res.get("forgotten"), res)
        # Session switch clears authorization for fresh worker threads.
        self.p.on_turn_start(3, f"Forget #{other}")
        self.p.on_session_switch("two")
        self.assertEqual(call_in_worker(self.p, "forget", other).get("error"), "write_blocked")
        # Non-primary context and cross-scope targets remain blocked.
        sub = ax.plugin.memory_factory()
        self.addCleanup(sub.shutdown)
        sub.initialize("sub", hermes_home=self.home, agent_context="subagent")
        sub.on_turn_start(1, f"Forget #{other}")
        self.assertEqual(call_in_worker(sub, "forget", other).get("error"), "write_blocked")
        proj = ax.plugin.memory_factory()
        self.addCleanup(proj.shutdown)
        proj.initialize("proj", hermes_home=self.home, agent_workspace="proj-x")
        proj.on_turn_start(1, f"Forget #{other}")
        self.assertEqual(call_in_worker(proj, "forget", other).get("error"), "not_found")

    def test_dual_builtin_origin_reports_metadata_updated(self):
        first = self.p._add_fact("Shared native entry", kind="memory_note", source="builtin")
        before = self.p._conn.execute(
            "SELECT updated_at, other_builtin_kind FROM facts WHERE id=?", (first["id"],)
        ).fetchone()
        second = self.p._add_fact("Shared native entry", kind="user_profile", source="builtin")
        after = self.p._conn.execute(
            "SELECT updated_at, other_builtin_kind FROM facts WHERE id=?", (first["id"],)
        ).fetchone()
        self.assertTrue(second["metadata_updated"])
        self.assertEqual(after[1], "user_profile")
        self.assertNotEqual(before[0], after[0])
        third = self.p._add_fact("Shared native entry", kind="user_profile", source="builtin")
        self.assertFalse(third["metadata_updated"])

    def test_review_at_preserves_microseconds_on_whole_second(self):
        from unittest.mock import patch

        with patch.object(ax, "_now", return_value="2026-12-28T12:00:00.000000+00:00"):
            res = self.call("remember", text="Whole second note", review_days=1)
        row = self.p._conn.execute(
            "SELECT review_at FROM facts WHERE id=?", (res["id"],)
        ).fetchone()
        self.assertEqual(row[0], "2026-12-29T12:00:00.000000+00:00")

    def test_legacy_dual_origin_reconciles_crlf_multiline(self):
        text_crlf = "Line one\r\nLine two"
        directory = self.home / "memories"
        directory.mkdir(exist_ok=True)
        (directory / "USER.md").write_text(text_crlf, encoding="utf-8", newline="")
        (directory / "MEMORY.md").write_text(text_crlf, encoding="utf-8", newline="")
        fid = self.p._add_fact(text_crlf, kind="user_profile", source="builtin")["id"]
        self.p.shutdown()
        self.open()
        other = self.p._conn.execute(
            "SELECT other_builtin_kind FROM facts WHERE id=?", (fid,)
        ).fetchone()[0]
        self.assertEqual(other, "memory_note")

    def test_worker_thread_sync_turn_captures_active_turn_and_respects_guards(self):
        import threading

        def sync_in_worker(text, session_id="one"):
            t = threading.Thread(
                target=lambda: self.p.sync_turn(text, "", session_id=session_id)
            )
            t.start()
            t.join()

        # Denied turn stays blocked on a fresh worker thread.
        self.p.on_turn_start(1, "Do not save this")
        sync_in_worker("I prefer blocked theme")
        self.assertFalse(self.items())

        # Stale copied blocked context stays blocked even during an allowed turn.
        stale_blocked = contextvars.copy_context()
        self.p.on_turn_start(2, "I prefer Emerald terminal theme")
        stale_blocked.run(self.p.sync_turn, "I prefer Emerald terminal theme", "", session_id="one")
        self.assertFalse(self.items())

        # Fresh worker thread (missing contextvar, as in plugin-host RPC) captures active turn.
        sync_in_worker("I prefer Emerald terminal theme")
        self.assertEqual([r["text"] for r in self.items()], ["I prefer Emerald terminal theme"])

        # Mismatched session after session switch stays blocked.
        self.p.on_turn_start(3, "I prefer Amber terminal theme")
        self.p.on_session_switch("two")
        sync_in_worker("I prefer Amber terminal theme", session_id="one")
        self.assertEqual([r["text"] for r in self.items()], ["I prefer Emerald terminal theme"])

        # Delayed sync from an earlier same-session turn that already called
        # aigentx_remember must not be attributed to the newer active turn.
        self.p.on_turn_start(4, "I prefer Cobalt notebooks")
        saved = self.call("remember", text="User prefers Cobalt notebooks")
        self.assertIn("id", saved)
        self.p.on_turn_start(5, "I prefer Cedar notebooks")
        sync_in_worker("I prefer Cobalt notebooks", session_id="two")
        self.assertEqual(
            [r["text"] for r in self.items()],
            ["User prefers Cobalt notebooks", "I prefer Emerald terminal theme"],
        )

        # Case-sensitive paths must not collapse to the same turn key.
        self.p.on_turn_start(6, "I prefer path /srv/Alpha")
        saved_upper = self.call("remember", text="Path is /srv/Alpha")
        self.assertIn("id", saved_upper)
        self.p.on_turn_start(7, "I prefer path /srv/alpha")
        sync_in_worker("I prefer path /srv/Alpha", session_id="two")
        self.assertNotIn("I prefer path /srv/Alpha", [r["text"] for r in self.items()])
        sync_in_worker("I prefer path /srv/alpha", session_id="two")
        self.assertIn("I prefer path /srv/alpha", [r["text"] for r in self.items()])

        # Repeated identical messages in the same session are ambiguous without contextvars.
        self.p.on_turn_start(8, "I prefer repeated note")
        saved_rep = self.call("remember", text="User saved repeated note")
        self.assertIn("id", saved_rep)
        self.p.on_turn_start(9, "I prefer repeated note")
        sync_in_worker("I prefer repeated note", session_id="two")
        self.assertNotIn("I prefer repeated note", [r["text"] for r in self.items()])

    def test_noop_duplicate_metadata_unchanged(self):
        r1 = self.call(
            "remember",
            text="Atlas runs on 8080",
            key="atlas.port",
            tags=["ops"],
            entities=["Atlas"],
            review_days=30,
        )
        before_ts = self.p._conn.execute(
            "SELECT updated_at FROM facts WHERE id=?", (r1["id"],)
        ).fetchone()[0]
        r2 = self.call(
            "remember",
            text="Atlas runs on 8080",
            key="atlas.port",
            tags=["ops"],
            entities=["Atlas"],
        )
        self.assertTrue(r2["duplicate"])
        self.assertFalse(r2["metadata_updated"])
        after_ts = self.p._conn.execute(
            "SELECT updated_at FROM facts WHERE id=?", (r1["id"],)
        ).fetchone()[0]
        self.assertEqual(before_ts, after_ts)
        r3 = self.call(
            "remember",
            text="Atlas runs on 8080",
            key="atlas.port",
            tags=["ops", "prod"],
        )
        self.assertTrue(r3["metadata_updated"])
        # Repeating the same active external_id is also a no-op (early return).
        e1 = self.p._add_fact("External note", external_id="ext-1")
        e_ts1 = self.p._conn.execute(
            "SELECT updated_at FROM facts WHERE id=?", (e1["id"],)
        ).fetchone()[0]
        e2 = self.p._add_fact("External note", external_id="ext-1")
        e_ts2 = self.p._conn.execute(
            "SELECT updated_at FROM facts WHERE id=?", (e1["id"],)
        ).fetchone()[0]
        self.assertTrue(e2["duplicate"])
        self.assertEqual(e_ts1, e_ts2)

    def test_oxford_comma_revision_ids(self):
        ids = [self.save(f"Note {i}") for i in range(3)]
        self.p.on_turn_start(1, f"Forget #{ids[0]}, #{ids[1]}, and #{ids[2]}")
        for fid in ids:
            self.assertTrue(self.call("forget", id=fid).get("forgotten"))
        self.assertFalse(self.items())
        self.p.on_turn_start(2, "Remember my notes")
        a = self.save("Note A")
        b = self.save("Note B")
        c = self.save("Note C")
        for bad in (
            f"Forget #{a}, , #{b}",
            f"Forget #{a},, #{b}",
            f"Forget #{a} and and #{b}",
            f"Forget #{a}, and, #{b}",
            f"Forget #{a}, #{b}, and",
            f"Forget #{a},",
        ):
            self.p.on_turn_start(2, bad)
            self.assertIn("error", self.call("forget", id=a), bad)
        self.p.on_turn_start(3, f"Forget #{a}, aur #{b}")
        self.assertTrue(self.call("forget", id=a).get("forgotten"))
        self.assertTrue(self.call("forget", id=b).get("forgotten"))
        self.p.on_turn_start(4, f"Forget #{c}, & #{c}")
        self.assertTrue(self.call("forget", id=c).get("forgotten"))
