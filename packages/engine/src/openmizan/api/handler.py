"""AWS Lambda HTTP API v2 handler + local stdlib HTTP dev server (runs without AWS)."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from openmizan.fundamentals.valuation import compute_fcff_dcf
from openmizan.instruments.registry import INSTRUMENT_COVERAGE_REGISTRY
from openmizan.models.fundamentals import DcfAssumptions
from openmizan.pipeline import evaluate_sec_snapshot, load_sec_fixture_pair

MAX_BODY_BYTES = 64 * 1024  # 64 KiB strict input bound


def _response(status: int, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json; charset=utf-8",
            "x-content-type-options": "nosniff",
            "access-control-allow-origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        },
        "body": json.dumps(payload, sort_keys=True, ensure_ascii=False),
    }


def _published_dir() -> Path:
    return Path(os.environ.get("PUBLISHED_DATA_DIR", "data/published"))


def _sec_fixtures_dir() -> Path:
    return Path(os.environ.get("SEC_FIXTURES_DIR", "data/fixtures/sec"))


def handle_api_event(event: dict[str, Any], _context: Any = None) -> dict[str, Any]:
    """Handle AWS HTTP API Gateway v2 event deterministically."""
    http = event.get("requestContext", {}).get("http", {})
    method = str(http.get("method", event.get("httpMethod", "GET"))).upper()
    raw_path = str(event.get("rawPath", event.get("path", "/health")))
    query = event.get("queryStringParameters") or {}

    if method == "GET" and raw_path == "/health":
        return _response(200, {"status": "ok", "service": "openmizan"})

    if method == "GET" and raw_path == "/v1/instruments/coverage":
        return _response(
            200,
            {"families": [entry.model_dump(mode="json") for entry in INSTRUMENT_COVERAGE_REGISTRY.values()]},
        )

    if method == "GET" and raw_path == "/v1/search":
        q = str(query.get("q", "")).strip().lower()
        if len(q) > 100:
            return _response(400, {"error": "query_too_long"})
        idx_path = _published_dir() / "index.json"
        if not idx_path.exists():
            return _response(200, {"items": []})
        data = json.loads(idx_path.read_text(encoding="utf-8"))
        items = data.get("items", [])
        if q:
            items = [
                it
                for it in items
                if q in str(it.get("symbol", "")).lower()
                or q in str(it.get("name_en", "")).lower()
                or q in str(it.get("name_ar", "")).lower()
            ]
        return _response(200, {"items": items})

    if method == "GET" and raw_path == "/v1/universe/summary":
        idx_path = _published_dir() / "index.json"
        items = json.loads(idx_path.read_text(encoding="utf-8")).get("items", []) if idx_path.exists() else []
        by_mic: dict[str, int] = {}
        for it in items:
            m = str(it.get("mic", "UNKNOWN"))
            by_mic[m] = by_mic.get(m, 0) + 1
        return _response(200, {"total_published": len(items), "by_mic": by_mic})

    if method == "GET" and raw_path.startswith("/v1/reports/"):
        slug = raw_path.removeprefix("/v1/reports/").strip()
        if not slug or "/" in slug or ".." in slug or len(slug) > 120:
            return _response(400, {"error": "invalid_report_id"})
        report_path = _published_dir() / "reports" / f"{slug}.json"
        if not report_path.exists():
            return _response(404, {"error": "report_not_found"})
        return _response(200, json.loads(report_path.read_text(encoding="utf-8")))

    if method in ("POST",) and raw_path in ("/v1/evaluate/manual-price", "/v1/valuation/dcf"):
        raw_body = str(event.get("body") or "")
        if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
            return _response(413, {"error": "payload_too_large"})
        try:
            body = json.loads(raw_body)
        except json.JSONDecodeError:
            return _response(400, {"error": "invalid_json"})

        if raw_path == "/v1/evaluate/manual-price":
            cik = str(body.get("cik", "")).zfill(10)
            price_raw = body.get("manual_price")
            try:
                price = Decimal(str(price_raw))
            except (InvalidOperation, ValueError):
                return _response(422, {"error": "invalid_manual_price"})
            if price <= Decimal("0"):
                return _response(422, {"error": "manual_price_must_be_positive"})
            try:
                sub, cf, sha = load_sec_fixture_pair(_sec_fixtures_dir(), cik)
            except FileNotFoundError:
                return _response(404, {"error": "cik_snapshot_not_found"})
            report, _ = evaluate_sec_snapshot(
                sub,
                cf,
                sha,
                datetime(2026, 12, 19, tzinfo=UTC),
                manual_price=price,
            )
            return _response(200, json.loads(report.model_dump_json()))

        # /v1/valuation/dcf
        try:
            assumptions = DcfAssumptions(
                scenario_name=str(body.get("scenario_name", "custom")),
                currency=str(body.get("currency", "USD")),
                base_fcff=Decimal(str(body["base_fcff"])),
                projected_growth_rates=tuple(Decimal(str(g)) for g in body["projected_growth_rates"]),
                wacc=Decimal(str(body["wacc"])),
                terminal_growth=Decimal(str(body["terminal_growth"])),
                total_debt=Decimal(str(body.get("total_debt", "0"))),
                preferred_stock=Decimal(str(body.get("preferred_stock", "0"))),
                minority_interest=Decimal(str(body.get("minority_interest", "0"))),
                cash_and_equivalents=Decimal(str(body.get("cash_and_equivalents", "0"))),
                diluted_shares=Decimal(str(body["diluted_shares"])),
            )
            res = compute_fcff_dcf(assumptions)
            return _response(200, json.loads(res.model_dump_json()))
        except (KeyError, ValueError, InvalidOperation) as exc:
            return _response(422, {"error": str(exc)})

    return _response(404, {"error": "not_found"})


def serve_local(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run local HTTP server mirroring AWS HTTP API v2 contract without AWS credentials."""

    class _Handler(BaseHTTPRequestHandler):
        def _dispatch(self, method: str) -> None:
            parsed = urlparse(self.path)
            qs = {k: v[0] for k, v in parse_qs(parsed.query).items()}
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(min(length, MAX_BODY_BYTES + 1)).decode("utf-8") if length > 0 else ""
            resp = handle_api_event(
                {
                    "rawPath": parsed.path,
                    "queryStringParameters": qs,
                    "body": body,
                    "requestContext": {"http": {"method": method}},
                }
            )
            self.send_response(int(resp["statusCode"]))
            for hk, hv in resp["headers"].items():
                self.send_header(hk, hv)
            encoded = str(resp["body"]).encode("utf-8")
            self.send_header("content-length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = ThreadingHTTPServer((host, port), _Handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
