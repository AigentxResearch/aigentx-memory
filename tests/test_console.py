import json
import subprocess
import sys
from test_memory import ROOT
from test_regressions import ProviderCase


class Console(ProviderCase):
    def make_link(self, link, target):
        try:
            link.symlink_to(target)
        except NotImplementedError as exc:
            self.skipTest(str(exc))
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1314:
                raise
            self.skipTest(str(exc))

    def test_settings_swap_during_open(self):
        settings = self.home / "aigentx-settings.json"
        settings.write_text('{"mode":"private"}', encoding="utf-8")
        target = self.home / "other.json"
        target.write_text('{}', encoding="utf-8")
        self.make_link(self.home / "link.json", target)
        # Swap after the last path check, including on systems without O_NOFOLLOW.
        probe = """
import os, sys, dashboard
from pathlib import Path
settings = Path(sys.argv[2]) / 'aigentx-settings.json'
link = settings.with_name('link.json')
def swap(event, args):
    if event == 'open' and args[0] == str(settings) and link.is_symlink():
        link.replace(settings)
os.O_NOFOLLOW = 0
sys.addaudithook(swap)
dashboard.main()
"""
        proc = subprocess.run(
            [sys.executable, "-B", "-c", probe, "--home", self.home, "health"],
            cwd=ROOT, capture_output=True, text=True, timeout=15,
        )
        self.assertTrue(settings.is_symlink(), proc.stderr)
        self.assertEqual(proc.returncode, 2, proc.stderr or proc.stdout)
        self.assertIn("linked settings", proc.stderr)

    def test_linked_settings_rejected(self):
        settings = self.home / "aigentx-settings.json"
        target = self.home / "other.json"
        target.write_text('{"mode":"manual"}', encoding="utf-8")
        self.make_link(settings, target)
        self.assertIn("linked settings", self.cli("health", ok=False))
        self.open()  # Ordinary provider callers still follow the link.
        self.assertEqual(self.p.mode, "manual")
        target.unlink()
        self.assertIn("linked settings", self.cli("health", ok=False))

    def test_regular_settings(self):
        settings = self.home / "aigentx-settings.json"
        settings.write_text('{"mode":"manual"}', encoding="utf-8-sig")
        self.assertEqual(self.cli("health")["mode"], "manual")

    def test_scopes_rejects_scope_selectors(self):
        for flags in (("--global",), ("--workspace", "Cedar")):
            with self.subTest(flags=flags):
                self.assertIn("all scopes", self.cli(*flags, "scopes", ok=False))

    def test_link_missing_privilege(self):
        from pathlib import Path
        from unittest.mock import patch

        error = OSError("Symlink privilege required")
        error.winerror = 1314
        with patch.object(Path, "symlink_to", side_effect=error):
            result = Console("test_link").run()
        self.assertEqual(len(result.skipped), 1, result.errors)

    def test_global_revision_hint(self):
        fid = self.save("Citrus blue", key="citrus.theme")
        for action in ("forget", "restore"):
            with self.subTest(action=action):
                proc = subprocess.run(
                    [sys.executable, "-B", ROOT / "dashboard.py", "--home", self.home,
                     "--workspace", "proj-alpha", action, str(fid)],
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertEqual(json.loads(proc.stdout), {
                    "error": "not_found",
                    "hint": "Global facts can only be changed from global scope.",
                })
                self.assertEqual(self.items()[0]["id"], fid)

    def test_edit_utf8_pipe(self):
        import os

        value = "Café favorite is Matcha 東京"
        for valid, data in ((False, b"bad-\xff\n"), (True, (value + "\r\n").encode("utf-8-sig"))):
            with self.subTest(valid=valid):
                fid = self.save("Cafe favorite is latte", key="cafe.drink")
                proc = subprocess.run(
                    [sys.executable, "-B", ROOT / "dashboard.py", "--home", self.home,
                     "--global", "edit", str(fid)],
                    input=data, capture_output=True, timeout=15,
                    env=dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="cp1252:surrogateescape"),
                )
                if not valid:
                    self.assertEqual(proc.returncode, 2)
                    self.assertIn(b"UTF-8", proc.stderr)
                    self.assertNotIn(b"bad-", proc.stderr)
                    self.assertEqual(self.items()[0]["id"], fid)
                else:
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(self.items()[0]["text"], value)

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
        self.make_link(sub / "aigentx_memory.db", self.home / "aigentx_memory.db")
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
