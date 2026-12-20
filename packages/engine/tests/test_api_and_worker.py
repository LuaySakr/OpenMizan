"""Tests for HTTP API v2 handler, live lookup routing, CORS, loopback server, and SQS worker."""

from __future__ import annotations

import json
import threading
import urllib.request
from pathlib import Path
from typing import Any

from openmizan.adapters.corrections import DependencyGraph
from openmizan.api.handler import MAX_BODY_BYTES, create_local_server, handle_api_event
from openmizan.api.worker import MAX_FILING_BYTES, InMemoryIdempotencyStore, handle_sqs_batch
from openmizan.pipeline.live_service import LiveSecLookupService


def _offline_service(tmp_path: Path) -> LiveSecLookupService:
    return LiveSecLookupService(
        published_dir=Path("data/published"),
        fixtures_dir=Path("data/fixtures/sec"),
        cache_dir=tmp_path / "cache",
        live_enabled=False,
    )


def test_api_endpoints_and_input_bounds(tmp_path: Path) -> None:
    svc = _offline_service(tmp_path)

    # CORS OPTIONS preflight
    opt = handle_api_event(
        {"rawPath": "/v1/search", "requestContext": {"http": {"method": "OPTIONS"}}},
        lookup_service=svc,
    )
    assert opt["statusCode"] == 204
    assert "GET" in opt["headers"]["access-control-allow-methods"]

    health = handle_api_event(
        {"rawPath": "/health", "requestContext": {"http": {"method": "GET"}}},
        lookup_service=svc,
    )
    assert health["statusCode"] == 200
    health_body = json.loads(health["body"])
    assert health_body["live_sec_enabled"] is False
    assert "app_version" in health_body

    rulesets = handle_api_event(
        {"rawPath": "/v1/rulesets", "requestContext": {"http": {"method": "GET"}}},
        lookup_service=svc,
    )
    assert rulesets["statusCode"] == 200
    rids = [r["ruleset_id"] for r in json.loads(rulesets["body"])["rulesets"]]
    assert rids == ["aaoifi-ss21", "sec-quant-ss21"]

    bad_rs = handle_api_event(
        {
            "rawPath": "/v1/lookup/NVDA",
            "queryStringParameters": {"ruleset_id": "no-such-ruleset"},
            "requestContext": {"http": {"method": "GET"}},
        },
        lookup_service=svc,
    )
    assert bad_rs["statusCode"] == 422
    assert json.loads(bad_rs["body"])["error"] == "unknown_ruleset"

    quant_nvda = handle_api_event(
        {
            "rawPath": "/v1/lookup/NVDA",
            "queryStringParameters": {
                "manual_price": "135.00",
                "manual_price_date": "2026-12-18",
                "ruleset_id": "sec-quant-ss21",
            },
            "requestContext": {"http": {"method": "GET"}},
        },
        lookup_service=svc,
    )
    assert quant_nvda["statusCode"] == 200
    q_body = json.loads(quant_nvda["body"])
    assert q_body["ruleset_id"] == "sec-quant-ss21"
    assert q_body["verdict"] == "PASS"
    assert q_body["coverage"]["verified_mandatory_checks"] == 4

    cov = handle_api_event(
        {"rawPath": "/v1/instruments/coverage", "requestContext": {"http": {"method": "GET"}}},
        lookup_service=svc,
    )
    assert cov["statusCode"] == 200
    assert len(json.loads(cov["body"])["families"]) == 17

    # Search
    sr = handle_api_event(
        {
            "rawPath": "/v1/search",
            "queryStringParameters": {"q": "aapl"},
            "requestContext": {"http": {"method": "GET"}},
        },
        lookup_service=svc,
    )
    assert sr["statusCode"] == 200
    assert len(json.loads(sr["body"])["items"]) >= 1

    # Query validation errors
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/search",
                "queryStringParameters": {"q": "a" * 101},
                "requestContext": {"http": {"method": "GET"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 400
    )
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/search",
                "queryStringParameters": {"limit": "nope"},
                "requestContext": {"http": {"method": "GET"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 400
    )

    # Universe summary
    uni = handle_api_event(
        {"rawPath": "/v1/universe/summary", "requestContext": {"http": {"method": "GET"}}},
        lookup_service=svc,
    )
    assert uni["statusCode"] == 200
    assert json.loads(uni["body"])["total_published"] >= 3

    # Report fetch + traversal protection + 404
    rep = handle_api_event(
        {
            "rawPath": "/v1/reports/us-eq_0000019617_JPM",
            "requestContext": {"http": {"method": "GET"}},
        },
        lookup_service=svc,
    )
    assert rep["statusCode"] == 200
    assert json.loads(rep["body"])["verdict"] == "FAIL"
    assert (
        handle_api_event(
            {"rawPath": "/v1/reports/../secret", "requestContext": {"http": {"method": "GET"}}},
            lookup_service=svc,
        )["statusCode"]
        == 400
    )
    assert (
        handle_api_event(
            {"rawPath": "/v1/reports/does-not-exist", "requestContext": {"http": {"method": "GET"}}},
            lookup_service=svc,
        )["statusCode"]
        == 404
    )

    # Lookup cached offline fixture + manual price (AAPL)
    lk = handle_api_event(
        {
            "rawPath": "/v1/lookup/AAPL",
            "queryStringParameters": {"manual_price": "225.00", "manual_price_date": "2026-12-18"},
            "requestContext": {"http": {"method": "GET"}},
        },
        lookup_service=svc,
    )
    assert lk["statusCode"] == 200
    lk_body = json.loads(lk["body"])
    debt = next(c for c in lk_body["checks"] if c["check_id"] == "ss21_3_4_2_interest_bearing_debt")
    assert debt["display_result"] == "2.49%"
    assert "fundamentals" in lk_body and "local_preview_inputs" in lk_body

    # Lookup invalid price / date / missing offline symbol
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/lookup/AAPL",
                "queryStringParameters": {"manual_price": "-5"},
                "requestContext": {"http": {"method": "GET"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 422
    )
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/lookup/AAPL",
                "queryStringParameters": {"manual_price_date": "bad-date"},
                "requestContext": {"http": {"method": "GET"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 422
    )
    assert (
        handle_api_event(
            {"rawPath": "/v1/lookup/UNKNW", "requestContext": {"http": {"method": "GET"}}},
            lookup_service=svc,
        )["statusCode"]
        == 503
    )

    # POST manual-price and live evaluate
    mp = handle_api_event(
        {
            "rawPath": "/v1/evaluate/manual-price",
            "body": json.dumps({"symbol_or_cik": "AAPL", "manual_price": "225.00"}),
            "requestContext": {"http": {"method": "POST"}},
        },
        lookup_service=svc,
    )
    assert mp["statusCode"] == 200
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/evaluate/manual-price",
                "body": json.dumps({"symbol_or_cik": "AAPL"}),
                "requestContext": {"http": {"method": "POST"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 422
    )
    lv = handle_api_event(
        {
            "rawPath": "/v1/evaluate/live",
            "body": json.dumps({"symbol_or_cik": "0000019617"}),
            "requestContext": {"http": {"method": "POST"}},
        },
        lookup_service=svc,
    )
    assert lv["statusCode"] == 200
    assert json.loads(lv["body"])["verdict"] == "FAIL"

    # Invalid JSON / oversized payload (413)
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/valuation/dcf",
                "body": "{bad",
                "requestContext": {"http": {"method": "POST"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 400
    )
    assert (
        handle_api_event(
            {
                "rawPath": "/v1/valuation/dcf",
                "body": "x" * (MAX_BODY_BYTES + 10),
                "requestContext": {"http": {"method": "POST"}},
            },
            lookup_service=svc,
        )["statusCode"]
        == 413
    )

    # Valid DCF + 5x5 sensitivity matrix + conditional band
    ok_dcf = handle_api_event(
        {
            "rawPath": "/v1/valuation/dcf",
            "body": json.dumps(
                {
                    "base_fcff": "100",
                    "projected_growth_rates": ["0.05", "0.05", "0.05"],
                    "wacc": "0.10",
                    "terminal_growth": "0.025",
                    "diluted_shares": "10",
                    "dated_price": "150",
                }
            ),
            "requestContext": {"http": {"method": "POST"}},
        },
        lookup_service=svc,
    )
    assert ok_dcf["statusCode"] == 200
    dcf_body: dict[str, Any] = json.loads(ok_dcf["body"])
    assert len(dcf_body["sensitivity_matrix"]) == 25
    assert dcf_body["conditional_band"] in (
        "BELOW_ESTIMATED_RANGE",
        "WITHIN_ESTIMATED_RANGE",
        "ABOVE_ESTIMATED_RANGE",
    )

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
        },
        lookup_service=svc,
    )
    assert bad_dcf["statusCode"] == 422
    assert (
        handle_api_event(
            {"rawPath": "/no-such-route", "requestContext": {"http": {"method": "GET"}}},
            lookup_service=svc,
        )["statusCode"]
        == 404
    )


def test_local_http_server_loopback_roundtrip(tmp_path: Path) -> None:
    svc = _offline_service(tmp_path)
    server = create_local_server(host="127.0.0.1", port=0, lookup_service=svc)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8"))["status"] == "ok"
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/v1/search?q=AAPL", timeout=5) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8"))["items"][0]["symbol"] == "AAPL"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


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
