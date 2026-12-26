from unittest.mock import patch
from test_regressions import ProviderCase


class Index(ProviderCase):
    def test_unicode_recall_preserves_display_text(self):
        for scope, stored in [("first", "Éclair"), ("second", "E\u0301clair")]:
            self.open(agent_workspace=scope)
            text = f"{stored} editor setting"
            fid = self.save(text, entities=[stored])
            for query in ("éclair", "e\u0301clair"):
                with self.subTest(stored=stored, query=query):
                    hits = self.call("recall", query=query)["results"]
                    self.assertEqual([r["id"] for r in hits], [fid])
                    self.assertEqual(hits[0]["text"], text)
                with self.subTest(stored=stored, automatic=query):
                    hits = self.p._search(query, automatic=True)
                    self.assertEqual([r["id"] for r in hits], [fid])

        indic = "प्रोजेक्ट"
        self.save("Amber console", entities=[indic])
        self.assertIn("Amber console", self.p.prefetch(indic))

    def test_unicode_recall_existing_index(self):
        # Unlike Latin accents, decomposed Hangul is distinct in FTS5.
        decomposed = "\u1112\u1161\u11ab\u1100\u1173\u11af"
        text = f"{decomposed} keyboard"
        fid = self.save(text)
        with self.p._conn as db:
            db.execute("UPDATE facts_fts SET body=? WHERE rowid=?", (text, fid))
            db.execute("PRAGMA user_version=2")
        self.p.shutdown()
        self.open()
        for spelling in ("한글", decomposed):
            hits = self.call("recall", query=spelling)["results"]
            self.assertEqual([(r["id"], r["text"]) for r in hits], [(fid, text)])

    def test_candidate_bounds(self):
        for i in range(280):
            self.save(f"Adapter status sample {i}", entities=[f"node{i:05d}"])
        with patch.object(self.p, "_fact_dict", wraps=self.p._fact_dict) as decode:
            self.assertFalse(self.p.prefetch("quartz nebular recipes"))
            self.assertEqual(decode.call_count, 0)
            self.assertIn("sample 15", self.p.prefetch("node00015"))
            self.assertLess(decode.call_count, 5)
            self.assertTrue(self.p._search("adapter sample"))
            self.assertLess(decode.call_count, 200)

    def test_fuzzy_updates(self):
        fid = self.save("Blue console", entities=["Opal-Bot"], key="console.color")
        for i in range(165):
            self.save(f"Status report {i}")
        self.assertIn("Blue console", self.p.prefetch("opalbt status"))
        self.save("Orange console", entities=["Sunbird"], key="console.color")
        self.assertFalse(self.p.prefetch("opalbt status"))
        self.p.on_turn_start(2, "Restore #1")
        self.assertTrue(self.call("restore", id=fid)["restored"])
        self.assertIn("Blue console", self.p.prefetch("opalbt status"))
        self.assertEqual(self.p.purge(fid, confirm="PURGE 1")["purged"], 2)
        self.assertFalse(self.p.prefetch("opalbt status"))

    def test_visible_candidates(self):
        self.open(agent_workspace="first")
        self.save("Amber console", entities=["OpalBot"])
        self.open(agent_workspace="other")
        for i in range(175):
            self.save(f"OpalBot console {i}", entities=["OpalBot"])
        self.assertNotIn("Amber", self.p.prefetch("OpalBot"))
        self.open(agent_workspace="first")
        self.assertIn("Amber", self.p.prefetch("OpalBot"))
        self.assertIn("Amber", self.p.prefetch("opalbt status"))
