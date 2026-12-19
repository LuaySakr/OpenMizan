"""Tests for HTTP API v2 handler, strict input bounds, SQS worker idempotency, DLQ & fan-out."""

from __future__ import annotations

import json

from openmizan.adapters.corrections import DependencyGraph
from openmizan.api.handler import MAX_BODY_BYTES, handle_api_event
from openmizan.api.worker import MAX_FILING_BYTES, InMemoryIdempotencyStore, handle_sqs_batch


def test_api_endpoints_and_input_bounds() -> None:
    assert (
        handle_api_event({"rawPath": "/health", "requestContext": {"http": {"method": "GET"}}})["statusCode"]
        == 200
    )
    cov = handle_api_event(
        {"rawPath": "/v1/instruments/coverage", "requestContext": {"http": {"method": "GET"}}}
    )
    assert cov["statusCode"] == 200
    assert len(json.loads(cov["body"])["families"]) == 17

    # Search
    sr = handle_api_event(
        {
            "rawPath": "/v1/search",
            "queryStringParameters": {"q": "aapl"},
            "requestContext": {"http": {"method": "GET"}},
        }
    )
    assert sr["statusCode"] == 200
    assert len(json.loads(sr["body"])["items"]) >= 1

    # Payload too large rejected (413)
    big = handle_api_event(
        {
            "rawPath": "/v1/valuation/dcf",
            "body": "x" * (MAX_BODY_BYTES + 10),
            "requestContext": {"http": {"method": "POST"}},
        }
    )
    assert big["statusCode"] == 413

    # DCF validation error returns 422
    bad_dcf = handle_api_event(
        {
            "rawPath": "/v1/valuation/dcf",
            "body": json.dumps(
                {
                    "base_fcff": "100",
                    "projected_growth_rates": ["0.05"],
                    "wacc": "0.02",
                    "terminal_growth": "0.03",
                    "diluted_shares": "10",
                }
            ),
            "requestContext": {"http": {"method": "POST"}},
        }
    )
    assert bad_dcf["statusCode"] == 422


def test_sqs_worker_idempotency_fanout_and_oversized_dlq() -> None:
    store = InMemoryIdempotencyStore()
    graph = DependencyGraph()
    graph.register_holding("us-cik:0000320193", "us-etf:0000036405:S000002848")

    event = {
        "Records": [
            {
                "messageId": "m1",
                "body": json.dumps(
                    {"issuer_id": "us-cik:0000320193", "version": "acc-1", "filing_bytes": 1000}
                ),
            },
            {
                "messageId": "m2",  # duplicate!
                "body": json.dumps(
                    {"issuer_id": "us-cik:0000320193", "version": "acc-1", "filing_bytes": 1000}
                ),
            },
            {
                "messageId": "m3",  # oversized -> partial batch failure to DLQ!
                "body": json.dumps(
                    {
                        "issuer_id": "us-cik:0000019617",
                        "version": "acc-2",
                        "filing_bytes": MAX_FILING_BYTES + 1,
                    }
                ),
            },
        ]
    }
    res = handle_sqs_batch(event, store=store, dep_graph=graph)
    assert res["batchItemFailures"] == [{"itemIdentifier": "m3"}]
    assert res["skippedDuplicates"] == ["m2"]
    assert res["processedTargets"] == ["us-cik:0000320193", "us-etf:0000036405:S000002848"]
