import unittest
from src.knowledge import KnowledgeLayer
from src.readiness import parse_ticket, run_readiness
from src.builder import build_journey


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.kl = KnowledgeLayer()

    def test_valid_ticket_builds_draft(self):
        t = parse_ticket("examples/tickets/CAMP-101.json")
        r = run_readiness(t, self.kl)
        self.assertTrue(r.ready, [c.detail for c in r.checks if not c.passed])
        j = build_journey(t, self.kl)
        self.assertEqual(j.status, "DRAFT")
        self.assertEqual(j.nodes[0].config["audience_id"], "aud_mock_de_1001")
        self.assertTrue(any(n.config.get("double_opt_in") for n in j.nodes
                            if n.node_type == "condition"))

    def test_broken_ticket_fails_gates(self):
        t = parse_ticket("examples/tickets/CAMP-103.json")
        r = run_readiness(t, self.kl)
        self.assertFalse(r.ready)
        failed = {c.gate for c in r.checks if not c.passed}
        # unknown audience, sms blocked in pl, send inside quiet hours
        self.assertIn("audience_mapped", failed)
        self.assertIn("channels_allowed", failed)
        self.assertIn("send_window", failed)


if __name__ == "__main__":
    unittest.main()
