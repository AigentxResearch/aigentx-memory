from unittest.mock import patch
import sqlite3
from test_regressions import ProviderCase
from test_memory import ax


class Storage(ProviderCase):
    def test_failed_rebind_clears_stale_settings_error(self):
        (self.home / "aigentx-settings.json").write_text("[]", encoding="utf-8")
        with self.assertLogs("aigentx-memory", level="WARNING"):
            self.p.initialize("invalid", hermes_home=self.home)
        self.assertEqual(self.p.settings_error, "invalid_settings")
        with self.assertRaisesRegex(ValueError, "Profile home required"):
            self.p.initialize("missing")
        self.assertIsNone(self.p.settings_error)
        self.assertEqual(self.call("health")["error"], "initialization_failed")

    def test_blank_project_uses_no_project_fallback(self):
        settings = self.home / "aigentx-settings.json"
        settings.write_text('{"project":"   "}', encoding="utf-8")
        self.open()
        self.assertEqual(self.p.scope, "global")
        self.p.on_session_switch("two", agent_workspace="hermes")
        self.assertEqual(self.p.scope, ax._scope("hermes"))
        self.open(cwd=self.home)
        self.assertEqual(self.p.scope, ax._scope(cwd=self.home))
        # Do not silently remap existing nonblank labels or file names.
        settings.write_text('{"project":"  Cedar "}', encoding="utf-8")
        self.open()
        self.assertEqual(self.p.scope, ax._scope("  Cedar "))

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

    def test_settings_bom_and_null_project_and_non_str_turn(self):
        s = self.home / "aigentx-settings.json"
        s.write_bytes(b"\xef\xbb\xbf" + b'{"mode":"smart","project":null}')
        self.open()
        self.assertEqual(self.p.mode, "smart")
        self.assertIsNone(self.p.settings_error)
        self.p.on_turn_start(1, [{"type": "text", "text": "hello"}])
        self.assertEqual(
            self.call("remember", text="Blocked non-str turn").get("error"),
            "capture_blocked",
        )

    def test_nul_rejected_restore_secret_blocked_and_review_preserved(self):
        self.assertEqual(
            self.call("remember", text="hello\x00world").get("error"), "invalid_fact"
        )
        r1 = self.call("remember", text="Atlas port 8080", key="atlas.port", review_days=30)
        due = self.items()[0]["review_at"]
        r2 = self.call("remember", text="Atlas port 9090", key="atlas.port")
        self.assertEqual(
            self.call("history", id=r2["id"])["results"][0]["review_at"], due
        )
        with self.p._conn as db:
            db.execute("UPDATE facts SET text='api_key=sk-oldlegacy12345' WHERE id=?", (r1["id"],))
        self.p.on_turn_start(2, f"Restore #{r1['id']}")
        self.assertEqual(
            self.call("restore", id=r1["id"]).get("error"), "secret_refused"
        )
        self.assertEqual(self.items()[0]["id"], r2["id"])

    def test_project_forget_global_includes_hint(self):
        gid = self.save("Global theme is dark", key="ui.theme")
        self.open(agent_workspace="/tmp/proj-alpha")
        self.p.on_turn_start(1, f"Forget #{gid}")
        res = self.call("forget", id=gid)
        self.assertEqual(res.get("error"), "not_found")
        self.assertIn("global scope", res.get("hint", ""))
        self.assertEqual(
            self.p.purge(9999, confirm="PURGE 9999"), {"error": "not_found"}
        )
