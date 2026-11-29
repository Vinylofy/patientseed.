import unittest

from collector.source_recheck import candidates


class SourceRecoveryTests(unittest.TestCase):
    def test_only_blocked_sources_are_selected_and_attempts_are_bounded(self):
        queue = [
            {"row": 1, "name": "Blocked", "domain": "blocked.example", "source_status": "READY"},
            {"row": 2, "name": "Route", "domain": "route.example", "source_status": "READY"},
            {"row": 3, "name": "Blocked again", "domain": "again.example", "source_status": "READY"},
        ]
        state = {
            "history": [
                {"row": 1, "status": "SOURCE_BLOCKED"},
                {"row": 2, "status": "ROUTE_REVIEW"},
                {"row": 3, "status": "SOURCE_BLOCKED"},
            ],
            "rechecks": [{"row": 3, "status": "SOURCE_BLOCKED"}] * 3,
        }
        self.assertEqual([item["row"] for item in candidates(queue, state, 100)], [1])

    def test_candidate_limit_is_applied_in_queue_order(self):
        queue = [{"row": i, "name": str(i), "domain": f"{i}.example", "source_status": "READY"}
                 for i in range(1, 4)]
        state = {"history": [{"row": i, "status": "SOURCE_BLOCKED"} for i in range(1, 4)]}
        self.assertEqual([item["row"] for item in candidates(queue, state, 2)], [1, 2])


if __name__ == "__main__":
    unittest.main()
