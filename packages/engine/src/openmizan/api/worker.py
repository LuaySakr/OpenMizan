"""SQS worker Lambda handler: idempotency, conditional writes, DLQ batchItemFailures & oversized cap."""

from __future__ import annotations

import json
from typing import Any

from openmizan.adapters.corrections import DependencyGraph

MAX_FILING_BYTES = 25 * 1024 * 1024


class InMemoryIdempotencyStore:
    """Reference store mirroring DynamoDB conditional-write (`attribute_not_exists`) semantics."""

    def __init__(self) -> None:
        self._processed: dict[str, str] = {}

    def claim(self, idempotency_key: str, version: str) -> bool:
        prev = self._processed.get(idempotency_key)
        if prev == version:
            return False
        self._processed[idempotency_key] = version
        return True


def handle_sqs_batch(
    event: dict[str, Any],
    *,
    store: InMemoryIdempotencyStore | None = None,
    dep_graph: DependencyGraph | None = None,
) -> dict[str, Any]:
    """Process SQS records returning partial `batchItemFailures` for DLQ replay on transient errors."""
    idem = store or InMemoryIdempotencyStore()
    graph = dep_graph or DependencyGraph()
    failures: list[dict[str, str]] = []
    processed_targets: list[str] = []
    skipped_duplicates: list[str] = []

    for record in event.get("Records", []):
        msg_id = str(record.get("messageId", "unknown"))
        try:
            payload = json.loads(str(record["body"]))
            issuer_id = str(payload["issuer_id"])
            version = str(payload["version"])
            byte_size = int(payload.get("filing_bytes", 0))
            if byte_size > MAX_FILING_BYTES:
                raise ValueError(f"Oversized filing ({byte_size} B > {MAX_FILING_BYTES} B) routed to DLQ.")

            key = f"{issuer_id}#{payload.get('event_type', 'filing')}"
            if not idem.claim(key, version):
                skipped_duplicates.append(msg_id)
                continue

            targets = graph.impacted_targets({issuer_id})
            processed_targets.extend(targets)
        except Exception:
            failures.append({"itemIdentifier": msg_id})

    return {
        "batchItemFailures": failures,
        "processedTargets": sorted(set(processed_targets)),
        "skippedDuplicates": skipped_duplicates,
    }
