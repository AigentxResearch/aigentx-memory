import json
import subprocess
import sys
from test_memory import ROOT
from test_regressions import ProviderCase


class Console(ProviderCase):
    def cli(self, *args, data="", ok=True, isolated=False):
        proc = subprocess.run(
            [
                sys.executable,
                *(["-I", "-S"] if isolated else []),
                "-B",
                ROOT / "dashboard.py",
                "--home",
                self.home,
                *args,
            ],
            capture_output=True,
            input=data,
            text=True,
            timeout=15,
        )
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(proc.returncode == 0, ok, proc.stderr or proc.stdout)
        return json.loads(proc.stdout) if ok else proc.stderr

    def test_usage(self):
        for i in range(4):
            self.save(f"Console note {i}")
        self.assertEqual(len(self.cli("list", "3")["results"]), 3)
        self.cli("health", "999", ok=False)
        self.cli("list", "0", ok=False)
        self.assertIn("Hermes", self.cli("health", isolated=True, ok=False))

    def test_console_explains_legacy_cli_workspace(self):
        self.open(agent_workspace="hermes")
        self.save("Juniper uses rust")
        self.assertEqual(self.cli("--workspace", str(self.home), "health")["active"], 0)
        self.assertIn("--workspace hermes", self.cli("health")["hint"])
        self.assertEqual(self.cli("--workspace", "hermes", "health")["active"], 1)

    def test_scope_selection(self):
        self.open(agent_workspace="hermes", cwd=self.home / "demo")
        self.save("Local note")
        self.assertIn(self.p.scope, self.cli("scopes")["by_scope"])
        self.assertIn("hint", self.cli("list"))
        self.assertEqual(
            self.cli("--workspace", str(self.home / "demo" / ".." / "demo"), "list")[
                "results"
            ][0]["text"],
            "Local note",
        )
        self.assertFalse(self.cli("--global", "list")["results"])

    def test_edit_scope_hint(self):
        fid = self.save("Citrus blue", key="citrus.theme")
        error = self.cli("--workspace", str(self.home / "demo"), "edit", str(fid), ok=False)
        self.assertIn("Select the owning scope with --workspace or --global.", error)
        self.assertNotIn("Citrus", error)

    def test_edit_purge(self):
        self.save("Citrus blue", key="citrus.theme", review_days=5, verified=True)
        due = self.items()[0]["review_at"]
        self.assertTrue(self.cli("edit", "1", data="Citrus violet\n")["stored"])
        self.assertEqual(self.items()[0]["review_at"], due)
        self.assertFalse(self.items()[0]["verified_at"])
        self.cli("edit", "2", "--verified", "--review-days", "10", data="Citrus cyan\n")
        self.assertTrue(self.items()[0]["verified_at"])
        self.assertGreater(self.items()[0]["review_at"], due)
        self.cli("purge", "3", data="PURGE 2\n", ok=False)
        self.assertTrue(self.items())
        self.assertEqual(self.cli("purge", "3", data="PURGE 3\n")["purged"], 3)
        self.assertFalse(self.items())

    def test_link(self):
        sub = self.home / "alias"
        sub.mkdir()
        (sub / "aigentx_memory.db").symlink_to(self.home / "aigentx_memory.db")
        self.assertIn("linked", self.cli("--home", sub, "health", ok=False))

    def test_stale_edit(self):
        old = self.save("Console blue", key="console.theme")
        self.save("Console orange", key="console.theme")
        result = self.p._add_fact(
            "Console violet", key="console.theme", expected_id=old
        )
        self.assertEqual(result.get("error"), "setting_changed")
        self.assertEqual(self.items()[0]["text"], "Console orange")

    def test_edit_unkeyed_active_fact_reports_keyed_error(self):
        fid = self.save("Unkeyed active note")
        for selector in (("--global",), ("--workspace", "proj-other")):
            with self.subTest(selector=selector):
                error = self.cli(*selector, "edit", str(fid), ok=False)
                self.assertIn("Editing requires an active keyed setting", error)
                self.assertNotIn("Select the owning scope", error)

    def test_edit_noop_does_not_mark_metadata_updated(self):
        fid = self.save(
            "Citrus blue",
            key="citrus.theme",
            tags=["ui"],
            entities=["Citrus"],
            review_days=5,
        )
        before_ts = self.p._conn.execute(
            "SELECT updated_at FROM facts WHERE id=?", (fid,)
        ).fetchone()[0]
        res = self.cli("edit", str(fid), data="Citrus blue\n")
        self.assertTrue(res["duplicate"])
        self.assertFalse(res["metadata_updated"])
        after_ts = self.p._conn.execute(
            "SELECT updated_at FROM facts WHERE id=?", (fid,)
        ).fetchone()[0]
        self.assertEqual(before_ts, after_ts)

    def test_missing_id_reports_not_found_instead_of_scope_hint(self):
        err = self.cli("edit", "9999", ok=False)
        self.assertIn("Fact ID not found.", err)
        self.assertNotIn("Select the owning scope", err)
        proc = subprocess.run(
            [sys.executable, "-B", ROOT / "dashboard.py", "--home", self.home, "forget", "9999"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(json.loads(proc.stdout)["hint"], "Fact ID not found.")
