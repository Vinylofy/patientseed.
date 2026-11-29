import json
import tempfile
import unittest
from pathlib import Path

from collector.lifecycle import update


class LifecycleTests(unittest.TestCase):
    def result(self, status="ROUTE_REVIEW", reason="route not proven"):
        return {"schema_version": 1, "complete": True, "results": [{
            "row": 1, "domain": "shop.example", "status": status, "reason": reason,
        }]}

    def test_attempts_are_immutable_and_duplicate_strategy_does_not_consume_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = root / "result.json"
            state = root / "state.json"
            frozen = root / "frozen"
            result.write_text(json.dumps(self.result()))
            update(result, state, frozen, strategy_id="collector-default")
            update(result, state, frozen, strategy_id="collector-default")
            value = json.loads(state.read_text())
            self.assertEqual(value["shops"]["shop.example"]["attempts"], 1)
            self.assertEqual(value["shops"]["shop.example"]["strategy_ids"], ["collector-default"])
            self.assertEqual(len(value["shops"]["shop.example"]["attempt_log"]), 1)

    def test_three_distinct_failures_end_in_stalled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = root / "result.json"
            state = root / "state.json"
            frozen = root / "frozen"
            for strategy in ("collector-default", "route-expansion", "detail-recheck"):
                result.write_text(json.dumps(self.result()))
                update(result, state, frozen, strategy_id=strategy)
            value = json.loads(state.read_text())
            shop = value["shops"]["shop.example"]
            self.assertEqual(shop["status"], "STALLED")
            self.assertEqual(shop["final_status"], "STALLED")
            self.assertEqual(shop["attempts"], 3)
            self.assertTrue((frozen / "shop_example" / "status.json").exists())

    def test_success_is_terminal_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = root / "result.json"
            state = root / "state.json"
            result.write_text(json.dumps(self.result("SCRAPER_BUILT_TESTED", "wrapper")))
            update(result, state, root / "frozen", strategy_id="collector-default")
            shop = json.loads(state.read_text())["shops"]["shop.example"]
            self.assertEqual(shop["final_status"], "READY")


if __name__ == "__main__":
    unittest.main()
