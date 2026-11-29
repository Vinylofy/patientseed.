"""Retry previously blocked public sources without advancing the main queue."""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from collector.contracts import assert_credential_free_environment
from collector.manual_run import load_queue, queue_digest
from collector.recon import probe
from collector.transport import Transport

MAX_ATTEMPTS = 3


def latest_records(state: dict) -> dict[int, dict]:
    records = {item["row"]: item for item in state.get("history", [])}
    records.update({item["row"]: item for item in state.get("rechecks", [])})
    return records


def candidates(queue: list[dict], state: dict, limit: int, *, max_attempts: int = MAX_ATTEMPTS) -> list[dict]:
    if not 1 <= limit:
        raise ValueError("candidate limit must be positive")
    records = latest_records(state)
    attempts = {}
    for item in state.get("rechecks", []):
        attempts[item["row"]] = attempts.get(item["row"], 0) + 1
    selected = []
    for item in queue:
        prior = records.get(item["row"], {})
        if prior.get("status") != "SOURCE_BLOCKED" or attempts.get(item["row"], 0) >= max_attempts:
            continue
        selected.append(item)
    return selected[:limit]


def run(queue: list[dict], state: dict, *, candidate_limit: int, transport_factory=Transport) -> dict:
    assert_credential_free_environment()
    selected = candidates(queue, state, candidate_limit)

    def one(item: dict) -> dict:
        try:
            return probe(item, transport_factory)
        except Exception as exc:
            return {"row": item["row"], "name": item["name"], "domain": item["domain"],
                    "status": "SOURCE_REVIEW", "gate": "identity", "reason": type(exc).__name__}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(one, selected))
    return {"schema_version": 1, "queue_sha256": queue_digest(queue), "complete": True,
            "candidate_limit": candidate_limit, "max_attempts": MAX_ATTEMPTS,
            "processed": len(results), "results": results}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--progress", type=Path, required=True)
    parser.add_argument("--candidate-limit", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.candidate_limit <= 100:
        parser.error("candidate-limit must be 1 through 100")
    result = run(load_queue(args.queue), json.loads(args.progress.read_text(encoding="utf-8")),
                 candidate_limit=args.candidate_limit)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Retried {result['processed']} blocked sources")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
