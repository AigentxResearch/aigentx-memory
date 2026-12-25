from unittest.mock import patch
import sqlite3
from test_regressions import ProviderCase
from test_memory import ax


class Storage(ProviderCase):
    def test_keyed_case_change_supersedes_previous_value(self):
        key = "sample.filename"
        old = "Sample file name is Config.yml"
        new = "Sample file name is config.yml"
        first = self.save(old, key=key)
        result = self.call("remember", text=new, key=key)
        self.assertEqual(result.get("supersedes"), first)
        self.assertEqual([row["text"] for row in self.items()], [new])
        history = self.call("history", id=result["id"])["results"]
        self.assertEqual(
            [(r["text"], r["active"]) for r in history], [(new, True), (old, False)]
        )
        self.assertEqual(self.save(new, key=key), result["id"])
        self.assertEqual(self.save(old), self.save(new))
        self.assertEqual(
            self.save("Café  mode", key=key), self.save("Cafe\u0301 mode", key=key)
        )

    def test_reviews(self):
        opts = dict(key="atlas.theme")
        self.save("Theme blue", kind="preference", **opts)
        r = self.call(
            "remember", text="Theme blue", kind="decision", review_days=7, **opts
        )
        due = self.items()[0]["review_at"]
        self.assertIsNotNone(due)
        self.assertEqual(r["kind"], "preference")
        self.save("Theme blue", verified=True, **opts)
        self.assertEqual(self.items()[0]["review_at"], due)
        self.save("Theme blue", review_days=30, **opts)
        self.assertGreater(self.items()[0]["review_at"], due)

    def test_external_identity(self):
        self.p._add_fact("Note A", external_id="synthetic")
        self.p.on_turn_start(1, "Forget #1")
        self.call("forget", id=1)
        self.p.on_turn_start(2, "Remember this")
        self.save("Note B")
        self.p._add_fact("Note B", external_id="synthetic")
        self.assertEqual(
            self.p._conn.execute("select external_id from facts where id=2").fetchone()[
                0
            ],
            "synthetic",
        )

    def test_merged_cap(self):
        self.save("A note", tags=[str(i) for i in range(30)])
        self.assertIn(
            "error",
            self.call("remember", text="A note", entities=["red", "blue", "black"]),
        )
        self.assertEqual(self.items()[0]["entities"], [])

    def test_future_untouched(self):
        self.p.shutdown()
        h = self.home / "future"
        h.mkdir()
        db = h / "aigentx_memory.db"
        con = sqlite3.connect(db)
        con.execute("pragma user_version=99")
        con.close()
        before = db.read_bytes()
        mode = db.stat().st_mode
        with self.assertRaisesRegex(ValueError, "Newer"):
            self.p.initialize("future", hermes_home=h)
        self.assertEqual(db.read_bytes(), before)
        self.assertEqual(db.stat().st_mode, mode)

    def test_backfill(self):
        self.save("Moonrise violet theme")
        self.save("Another note")
        with self.p._conn as db:
            db.execute("drop table facts_fts")
        self.p.shutdown()
        self.open()
        self.assertIn("Moonrise", self.p.prefetch("Moonrise violet"))
        with self.p._conn as db:
            db.execute("delete from facts_fts where rowid=1")
        self.p.shutdown()
        self.open()
        self.assertIn("Moonrise", self.p.prefetch("Moonrise violet"))

    def test_history(self):
        for i in range(35):
            self.save(f"Tint {i}", key="editor.tint")
        self.p.on_turn_start(1, "Restore #1")
        self.assertTrue(self.call("restore", id=1)["restored"])
        r = self.call("history", id=1)
        self.assertTrue(r["results"][0]["active"])
        self.assertTrue(r["truncated"])

    def test_order(self):
        with patch.object(ax, "_now", return_value=ax._now()):
            for i in range(4):
                self.save(f"Color {i}")
        self.assertEqual(self.items()[0]["id"], 4)

    def test_unicode_whitespace(self):
        self.save("Éclair   editor")
        self.save("e\u0301clair editor")
        self.assertEqual(len(self.items()), 1)
        self.assertEqual(self.items()[0]["text"], "Éclair   editor")

    def test_settings(self):
        s = self.home / "aigentx-settings.json"
        for raw in ["[]", "{broken", '{"mode":"wrong"}']:
            s.write_text(raw)
            with self.assertLogs(ax.logger, level="WARNING"):
                self.open()
            self.assertEqual(self.p.mode, "private")
            self.assertIn("error", self.p.health())
            self.assertFalse(self.p.prefetch("Moonrise"))
        s.write_text('{"mode":" SMART "}')
        self.open()
        self.assertEqual(self.p.mode, "smart")
        self.p.shutdown()
        self.assertIn("error", self.p.health())

    def test_legacy_metadata(self):
        self.save("Legacy synthetic note")
        with self.p._conn as db:
            db.execute(
                "UPDATE facts SET setting=? WHERE id=1", ("password:" + "[REDACTED]",)
            )
        self.assertTrue(self.items()[0].get("protected"))
        self.assertFalse(self.p.prefetch("Legacy synthetic note"))
