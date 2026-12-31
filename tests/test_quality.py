from test_regressions import ProviderCase
from test_memory import ax


class Quality(ProviderCase):
    def test_sensitive_formats(self):
        samples = (
            "My phone is (202) 555-0100",
            "My phone number is 2025-01-01 +1 555 123 4567",
            "Mobile: 2025-01-01 (202) 555-0100",
            "Authorization: " + "Token " + "SyntheticValue1234",
            "my key is sk-1234567...abcd",
            *("AKIA" + "1" * n + "...XY" for n in (11, 15)),
            *(prefix + "x" * 19 + "...XY" for prefix in ("ghp_", "github_pat_")),
            *(f'"{field}": "Synthetic1234"' for field in (
                "secret_key", "aws_secret_key", "access_key_id", "postgres_pass",
                "master_key", "encryption_key", "ssh_key", "service-db-pass", "secretKey",
            )),
        )
        for i, sample in enumerate(samples):
            with self.subTest(case=i):
                self.p.on_turn_start(i, "Remember my note")
                self.assertEqual(self.call("remember", text=sample).get("error"), "secret_refused")
                self.p.on_turn_start(i, sample)
                self.assertEqual(self.call("remember", text="Summary").get("error"), "secret_refused")
        self.assertFalse(self.items())
        for text in ("Last contact 2025-01-01", "Contact: 2025-01-01 at noon",
                     "SSH key rotation", "The master key is kept offline", "build_passes=3"):
            self.assertFalse(ax._contains_secret(text), text)

    def test_key_prefix_inside_technical_words(self):
        for term in ("flask-sqlalchemy", "risk-management", "task-oriented", "task-scheduler",
                     "disk-buffered", "mask-sensitive", "desk-arrangement", "ask-questions-first",
                     "foo-aiza1234567890"):
            with self.subTest(term=term):
                self.p.on_turn_start(1, f"I use {term} for work")
                self.assertIn("id", self.call("remember", text=f"User uses {term} for work"))
        for token in ("sk-" + "x" * 8, "sk-proj-" + "x" * 24, "AIza" + "x" * 10,
                      "aiza" + "1" * 10, "foo-AIza" + "x" * 35, "密钥sk-" + "1" * 12):
            with self.subTest(prefix=token[:4]):
                self.assertTrue(ax._contains_secret("value=" + token))

    def test_key_prefix_short_hsk_and_masks(self):
        for size in (2, 7, 8, 19):
            prefix = "hsk-" + ("12345678" if size == 8 else "x" * size)
            with self.subTest(size=size, masked=True):
                self.assertTrue(ax._contains_secret(prefix + "...abcd"))
            if size >= 8:
                with self.subTest(size=size, masked=False):
                    self.assertTrue(ax._contains_secret(prefix))

    def test_private_key_header_scan(self):
        import time

        for kind in ("", "RSA ", "encrypted ", "OPENSSH ", "LONG " * 30):
            self.assertTrue(ax._contains_secret(f"-----BEGIN {kind}PRIVATE KEY-----"))
        self.assertTrue(ax._contains_secret("BEGIN OTHER\nBEGIN EC PRIVATE KEY"))
        for suffix in ("x", "1 private key"):
            sample = "begin " * 5000 + suffix
            start = time.process_time()
            self.assertFalse(ax._contains_secret(sample))
            self.assertLess(time.process_time() - start, 0.5)

    def test_stop_schedule(self):
        text = "Orbital stop after deploy"
        self.save(text, entities=["Orbital"])
        query = "Orbital stop kab karta hai?"
        self.assertTrue(self.call("recall", query=query)["results"])
        self.assertIn(text, self.p.prefetch(query))

    def test_schedule_gate_includes_shutdown_and_band_phrases(self):
        for name, text, query in (
            ("Atlas", "Atlas shutdown is manual", "What is Atlas schedule?"),
            ("Beacon", "Beacon is band hai on weekends", "Beacon kab band hai?"),
            ("Beacon", "Beacon band hoga 10 baje", "Beacon band hoga kab?"),
            ("Beacon", "Beacon Sunday band hoga", "Beacon kab band hoga?"),
            ("Cedar", "Cedar deployment ke baad band hoga", "What is Cedar schedule?"),
        ):
            with self.subTest(name=name):
                self.save(text, entities=[name])
                self.assertTrue(self.call("recall", query=query)["results"])
                self.assertIn(text, self.p.prefetch(query))
        self.save("Delta uses blue icons", entities=["Delta"])
        self.assertFalse(self.p.prefetch("What is Delta schedule?"))

    def test_irrelevant(self):
        self.save(
            "User prefers the Nimbus editor for Python projects and uses it as their default editor.",
            entities=["Nimbus", "Python"],
        )
        self.assertFalse(
            self.p.prefetch(
                "Only for today, please use Marigold as the sample color. It is not a long-term preference."
            )
        )
        self.assertIn("Nimbus", self.p.prefetch("Which editor do I prefer for Python?"))

    def test_topics_exact(self):
        for name, txt, q in [
            ("Atlas", "Atlas chalta hai Monday to Friday", "Atlas kab chalta hai?"),
            (
                "Atlas",
                "Atlas chalu 9 baje aur band 6 baje",
                "Atlas chalu kab hota hai?",
            ),
            ("Cobalt", "Cobalt dark mode", "What is Cobalt's theme?"),
            (
                "Nebula",
                "Nebula uses a weekly cron job at 09:00",
                "Nebula ka schedule kya hai?",
            ),
        ]:
            with self.subTest(txt=txt):
                self.save(txt, entities=[name])
                self.assertIn(txt, self.p.prefetch(q))

    def test_long(self):
        text = "AuroraConfig " + ('"abc\\' * 390)
        self.save(text, entities=["AuroraConfig"])
        block = self.p.prefetch("AuroraConfig")
        self.assertIn("AuroraConfig", block)
        self.assertIn("excerpt", block)
        self.assertLessEqual(len(block), 1500)
        self.assertEqual(
            self.call("recall", query="AuroraConfig")["results"][0]["text"], text
        )

    def test_tail(self):
        self.save("ZephyrPort is indigo", entities=["ZephyrPort"])
        for q in ["the " * 60 + "ZephyrPort", "filler " * 500 + "ZephyrPort"]:
            self.assertIn("indigo", self.p.prefetch(q))
            self.assertTrue(self.call("recall", query=q)["results"])

    def test_manual(self):
        self.open(mode="manual")
        for i, q in enumerate(
            [
                "Please, remember I like Vim",
                "Hey remember my theme is dark",
                "Save my preference for dark theme",
                "Can you remember I use Arch?",
                "Mera preference yaad rakho",
                "Meri theme dark hai, yaad rakhna",
            ]
        ):
            self.p.on_turn_start(i, q)
            self.assertIn("id", self.call("remember", text=f"Explicit note {i}"))
        for q in [
            "I prefer Vim",
            "Please do not save this",
            "Can you remember not to save this?",
            "Do you remember my editor?",
            "Save nothing",
            "Meri theme dark hai, yaad rakhna?",
            "Meri theme dark hai, mat yaad rakhna",
        ]:
            self.p.on_turn_start(1, q)
            self.assertIn("error", self.call("remember", text="Should be denied"))

    def test_filler_payloads(self):
        for text in ["Note kar lo bhai", "Yaad rakho ye", "I prefer the"]:
            with self.subTest(text=text):
                self.p.on_turn_start(1, text)
                self.p.sync_turn(text, "")
                self.assertNotIn(text, [row["text"] for row in self.items()])
        for text in ["I prefer the dark theme", "My name is Ye"]:
            self.p.on_turn_start(2, text)
            self.p.sync_turn(text, "")
            self.assertIn(text, [row["text"] for row in self.items()])

    def test_empty_triggers(self):
        for q in ["My name is", "Yaad rakh lo", "I prefer this.", "Remember that it"]:
            self.p.on_turn_start(1, q)
            self.p.sync_turn(q, "")
        self.assertFalse(self.items())
        self.p.on_turn_start(2, "I prefer Vim")
        self.p.sync_turn("I prefer Vim", "")
        self.assertEqual(len(self.items()), 1)

    def test_operational_notes(self):
        for text in [
            "Build started at Unix ms 1766647963000",
            "timestamp: 1766647963000",
            "My API key is stored in 1Password vault",
            "My API key is stored safely",
            "My token is expired",
            "The secret is discipline",
            "Remember: the secret is consistency",
            "My API key is rotated on Mondays",
            "The token is valid for 24 hours",
            "Password is required for staging login",
        ]:
            with self.subTest(text=text):
                self.p.on_turn_start(1, text)
                blocked = self.p._turn.blocked
                self.p.on_turn_start(2, "Remember this")
                result = self.call("remember", text=text)
                self.assertEqual((blocked, result.get("error")), (False, None))
                self.assertIn("id", result)

    def test_operational_notes_do_not_hide_sensitive_values(self):
        for text in [
            "1766647963000",
            "timestamp: 1766647963000123",
            "timestamp: 1766647963000-123",
            "timestamp: 1766647963003",
            "My token is expired123",
            "My token is expired with a value",
            "token=expired",
            "My API key is stored safely: example",
            "My API key is stored in unknown vault",
            "The secret is discipline123",
            "Remember: the secret is consistency and more",
            "password=example; My token is expired",
            "token=example; Unix ms 1766647963000",
            "My API key is rotated on Mondays123",
            "My API key is rotated on Mondays with value abcdef12",
            "The token is valid for 24 hours123",
            "The token is valid for 24 hours with code abc12345",
            "Password is required for staging login123",
            "Password is required for staging login with value hunter2xyz99",
            "Password is required for hunter2xyz99 login",
        ]:
            with self.subTest(text=text):
                self.p.on_turn_start(1, text)
                self.assertTrue(self.p._turn.blocked)
                self.p.on_turn_start(2, "Remember this")
                self.assertEqual(self.call("remember", text=text).get("error"), "secret_refused")

    def test_benign(self):
        for q in [
            "Remember my editor is Neovim, nahi to slow lagta hai",
            "Remember I work on Alpha.\n\nAaj mood nahi hai.",
            "The Unix timestamp is 1766647963000",
            "My API key is stored in a vault",
            "My token is refreshed every hour",
            "The secret is consistency",
        ]:
            with self.subTest(q=q):
                self.p.on_turn_start(1, q)
                self.assertIn("id", self.call("remember", text=q))
        for q in [
            "Yaad mat rakhna",
            "Remember this save nhi karo",
            "My plan is A.\nSave mat karo",
            "Never save this",
            "Contact example@example.invalid",
            "Do not save this: mango",
            "Remember this. Nahi save karna",
        ]:
            self.p.on_turn_start(2, q)
            self.assertIn("error", self.call("remember", text="Dozens of grapes"))

    def test_noise(self):
        for text in [
            "Favorite rock band is Pink Floyd",
            "Budget is 500r",
            "Log duration 01:234",
        ]:
            self.assertFalse(ax._topics(text))
        self.assertEqual(ax._topics("Restore my editor theme"), {"theme"})
        self.save("Network tuning for routers", entities=["router"])
        self.assertFalse(self.p.prefetch("route config"))

    def test_counter(self):
        self.save("Dark theme")
        self.assertEqual(
            self.call("recall", query="Dark theme")["results"][0]["access_count"], 1
        )

    def test_email_check_is_linear_and_allows_package_versions(self):
        import time

        for benign in (
            "We use react@18.2.0 for the frontend",
            "Upgrade typescript@5.3.3 and vite@5.0.0",
            "Our server runs python@3.14.10 on Linux",
            "Install lodash@4.17.21 as a dependency",
            "Last contact 2026-12-29 with the vendor",
            "Check https://example.com?note=foo:bar@baz for details",
            "API key is missing in staging",
            "My password is stored in Bitwarden",
            "My password is rotated weekly",
            "OTP is required for login",
            "PIN is enabled on my phone",
            "The token is stored in the vault, and password is required for login.",
            "Remember: my api key is rotated weekly. Also my token is expired.",
            "Basic python314tutorial",
        ):
            with self.subTest(benign=benign):
                self.assertFalse(ax._contains_secret(benign))
                # URL query strings are checked separately by _uncertain_capture.
                turn_msg = "Remember this note" if "?" in benign else benign
                self.p.on_turn_start(1, turn_msg)
                self.assertIn("id", self.call("remember", text=benign))

        for secret in (
            "Contact alice@example.com",
            "Contact alice@example.com.",
            "Contact josé@example.com",
            "Email müller@bücher.de",
            "Reach 用户@例子.测试",
            "Mail имя@пример.рф",
            "Reach राम@उदाहरण.भारत",
            "User café.noir@example.org",
            "Reach jose\u0301@example.com",
            "Contact user@example.xn--p1ai",
            "Reach contact@xn--80akhbyknj4f.xn--p1ai",
            "Email help@example.xn--h2brj9c",
            "Mail info@example.xn--fiqs8s",
            "Admin ops@example.XN--VERMGENSBERATUNG-PWB",
            "Bearer: abcdef1234567890",
            "signing_key=SuperSecret99!",
            "Authorization: Basic dXNlcjpwYXNz",
            "Basic dXNlcjpwYXNzMTIzNDU2Nzg=",
            "Cookie: session=abcdef1234567890",
            "set-cookie: sid=abcdef1234567890",
            "webhook_url=https://hooks.slack.com/services/T00000000/B00000000/XXXXXXXXXXXXXXXXXXXX",
            "Discord token MTk4NjIyNDgzNDcxOTI1MjQ4.Cl2FMQ.ZnCjm1XVW7vRze4b7Cq4se7kKWs",
            "my secret word is xyz987654",
            "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFakeSyntheticKeyDataHere",
            "https://foo.com?x=http://user:pass@host",
        ):
            with self.subTest(secret=secret):
                self.assertTrue(ax._contains_secret(secret))
                self.p.on_turn_start(2, secret)
                self.assertEqual(
                    self.call("remember", text="benign note").get("error"),
                    "secret_refused",
                )

        for sample in (
            "a" + ".b" * 10000,
            "a.b" * 33000,
            "a.b" * 33000 + " bearer key ... :",
            "a@" * 20000,
            "é" + ".é" * 10000,
        ):
            t0 = time.perf_counter()
            self.assertFalse(ax._contains_secret(sample))
            self.assertLess(time.perf_counter() - t0, 0.5)

        for value, expected in (
            ("foo-AIza1234567890", True),
            ("foo-aiza1234567890", False),
            ("AIza1234567890", True),
            ("aiza1234567890", True),
            ("Basic dXNlcjpwYXNzMTIzNDU2Nzg=", True),
            ("basic dXNlcjpwYXNzMTIzNDU2Nzg=", False),
            ("SG.abcdefghijklm", True),
            ("sg.abcdefghijklm", False),
            ("ya29.abcdefghijklm", True),
            ("YA29.abcdefghijklm", False),
        ):
            with self.subTest(value=value):
                self.assertEqual(ax._contains_secret(value), expected)
