from unittest.mock import patch
from test_regressions import ProviderCase


class Index(ProviderCase):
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
