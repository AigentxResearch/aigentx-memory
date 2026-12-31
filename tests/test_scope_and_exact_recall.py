import json

from test_regressions import ProviderCase


class ScopeAndExactRecall(ProviderCase):
    def test_generic_host_scope_warns_and_configured_projects_are_separate(self):
        self.open(agent_workspace="hermes")
        self.assertIn("Shared Hermes", self.call("health")["scope_warning"])
        self.save("Legacy pencil")
        settings = self.home / "aigentx-settings.json"
        for project in ("Maple", "Birch"):
            settings.write_text(json.dumps({"project": project}), encoding="utf-8")
            self.open(agent_workspace="hermes")
            self.assertNotIn("scope_warning", self.call("health"))
            self.assertEqual(self.items(), [])
            self.save(f"{project} pencil")
        self.p.on_session_switch("other", agent_workspace="Maple")
        self.assertEqual([row["text"] for row in self.items()], ["Maple pencil"])

    def test_exact_prompt_does_not_surface_another_preference(self):
        query = "I prefer cycling to the office."
        self.save(query)
        other = self.save("I prefer mint tea at breakfast.")
        block = self.p.prefetch(query)
        self.assertIn(query, block)
        self.assertNotIn("mint tea", block)
        self.assertEqual(
            next(r for r in self.items() if r["id"] == other)["access_count"], 0
        )
        explicit = self.call("recall", query=query)["results"]
        self.assertEqual({r["id"] for r in explicit}, {1, other})
