"""AWS Lambda HTTP API v2 handler + local stdlib HTTP dev server (runs without AWS)."""

from __future__ import annotations

import json
import os
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from openmizan.fundamentals.valuation import build_sensitivity_matrix, compute_fcff_dcf
from openmizan.instruments.registry import INSTRUMENT_COVERAGE_REGISTRY
from openmizan.models.fundamentals import ConditionalRangeBand, DcfAssumptions
from openmizan.pipeline.live_service import (
    FilingSizeExceededError,
    InstrumentNotFoundError,
    LiveSecDisabledError,
    LiveSecLookupService,
    UpstreamSecError,
)
from openmizan.rules.loader import list_available_rulesets
from openmizan.versions import APP_VERSION

MAX_BODY_BYTES = 64 * 1024  # 64 KiB strict input bound


def _cors_headers() -> dict[str, str]:
    return {
        "access-control-allow-origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        "access-control-allow-methods": "GET, POST, OPTIONS",
        "access-control-allow-headers": "content-type",
    }


def _response(status: int, payload: dict[str, Any] | None) -> dict[str, Any]:
    headers = {
        "content-type": "application/json; charset=utf-8",
        "x-content-type-options": "nosniff",
        **_cors_headers(),
    }
    return {
        "statusCode": status,
        "headers": headers,
        "body": "" if payload is None else json.dumps(payload, sort_keys=True, ensure_ascii=False),
    }


def _published_dir() -> Path:
    return Path(os.environ.get("PUBLISHED_DATA_DIR", "data/published"))


def _build_lookup_service(service: LiveSecLookupService | None = None) -> LiveSecLookupService:
    return service if service is not None else LiveSecLookupService()


def _parse_optional_price(raw_price: Any) -> tuple[Decimal | None, str | None]:
    if raw_price is None or str(raw_price).strip() == "":
        return None, None
    try:
        price = Decimal(str(raw_price))
    except (InvalidOperation, ValueError):
        return None, "invalid_manual_price"
    if not price.is_finite() or price <= Decimal("0"):
        return None, "manual_price_must_be_positive"
    return price, None


def _parse_optional_date(raw_date: Any) -> tuple[date | None, str | None]:
    if raw_date is None or str(raw_date).strip() == "":
        return None, None
    try:
        return date.fromisoformat(str(raw_date).strip()), None
    except ValueError:
        return None, "invalid_manual_price_date"


def _handle_lookup(
    svc: LiveSecLookupService,
    symbol_or_cik: str,
    raw_price: Any,
    raw_price_date: Any,
    effective_time: datetime | None = None,
    ruleset_id: str | None = None,
) -> dict[str, Any]:
    price, price_err = _parse_optional_price(raw_price)
    if price_err:
        return _response(422, {"error": price_err})
    pdate, date_err = _parse_optional_date(raw_price_date)
    if date_err:
        return _response(422, {"error": date_err})
    try:
        payload = svc.evaluate_symbol_or_cik(
            symbol_or_cik,
            manual_price=price,
            manual_price_date=pdate,
            effective_time=effective_time,
            ruleset_id=ruleset_id,
        )
        return _response(200, payload)
    except ValueError as exc:
        return _response(422, {"error": "unknown_ruleset", "detail": str(exc)})
    except InstrumentNotFoundError as exc:
        return _response(404, {"error": "instrument_not_found", "detail": str(exc)})
    except LiveSecDisabledError as exc:
        return _response(503, {"error": "live_sec_disabled", "detail": str(exc)})
    except FilingSizeExceededError as exc:
        return _response(413, {"error": "filing_too_large", "detail": str(exc)})
    except UpstreamSecError as exc:
        return _response(502, {"error": "upstream_sec_error", "detail": str(exc)})


def handle_api_event(
    event: dict[str, Any],
    _context: Any = None,
    *,
    lookup_service: LiveSecLookupService | None = None,
) -> dict[str, Any]:
    """Handle AWS HTTP API Gateway v2 event deterministically."""
    http = event.get("requestContext", {}).get("http", {})
    method = str(http.get("method", event.get("httpMethod", "GET"))).upper()
    raw_path = str(event.get("rawPath", event.get("path", "/health")))
    query = event.get("queryStringParameters") or {}

    if method == "OPTIONS":
        return _response(204, None)

    svc = _build_lookup_service(lookup_service)

    if method == "GET" and raw_path == "/health":
        return _response(
            200,
            {
                "status": "ok",
                "service": "openmizan",
                "app_version": APP_VERSION,
                "live_sec_enabled": svc.live_enabled,
            },
        )

    if method == "GET" and raw_path == "/v1/rulesets":
        return _response(200, {"rulesets": list_available_rulesets()})

    if method == "GET" and raw_path == "/v1/instruments/coverage":
        return _response(
            200,
            {"families": [entry.model_dump(mode="json") for entry in INSTRUMENT_COVERAGE_REGISTRY.values()]},
        )

    if method == "GET" and raw_path == "/v1/search":
        q = str(query.get("q", "")).strip()
        if len(q) > 100:
            return _response(400, {"error": "query_too_long"})
        mic = str(query.get("mic", "")).strip() or None
        raw_limit = query.get("limit", "25")
        try:
            limit = int(str(raw_limit))
        except ValueError:
            return _response(400, {"error": "invalid_limit"})
        return _response(200, svc.search(q, mic=mic, limit=limit))

    if method == "GET" and raw_path == "/v1/universe/summary":
        idx_path = _published_dir() / "index.json"
        items = json.loads(idx_path.read_text(encoding="utf-8")).get("items", []) if idx_path.exists() else []
        by_mic: dict[str, int] = {}
        for it in items:
            m = str(it.get("mic", "UNKNOWN"))
            by_mic[m] = by_mic.get(m, 0) + 1
        return _response(200, {"total_published": len(items), "by_mic": by_mic})

    if method == "GET" and raw_path.startswith("/v1/reports/"):
        slug = unquote(raw_path.removeprefix("/v1/reports/").strip())
        if not slug or "/" in slug or ".." in slug or len(slug) > 120:
            return _response(400, {"error": "invalid_report_id"})
        report_path = _published_dir() / "reports" / f"{slug}.json"
        if not report_path.exists():
            return _response(404, {"error": "report_not_found"})
        return _response(200, json.loads(report_path.read_text(encoding="utf-8")))

    if method == "GET" and raw_path.startswith("/v1/lookup/"):
        symbol_or_cik = unquote(raw_path.removeprefix("/v1/lookup/").strip())
        if not symbol_or_cik or "/" in symbol_or_cik or ".." in symbol_or_cik or len(symbol_or_cik) > 20:
            return _response(400, {"error": "invalid_symbol_or_cik"})
        eff_raw = query.get("effective_time")
        eff = datetime.fromisoformat(str(eff_raw)) if eff_raw else None
        return _handle_lookup(
            svc,
            symbol_or_cik,
            query.get("manual_price"),
            query.get("manual_price_date"),
            effective_time=eff,
            ruleset_id=str(query["ruleset_id"]).strip() if query.get("ruleset_id") else None,
        )

    if method == "POST" and raw_path in (
        "/v1/evaluate/manual-price",
        "/v1/evaluate/live",
        "/v1/valuation/dcf",
    ):
        raw_body = str(event.get("body") or "")
        if len(raw_body.encode("utf-8")) > MAX_BODY_BYTES:
            return _response(413, {"error": "payload_too_large"})
        try:
            body = json.loads(raw_body)
        except json.JSONDecodeError:
            return _response(400, {"error": "invalid_json"})
        if not isinstance(body, dict):
            return _response(400, {"error": "invalid_json_object"})

        if raw_path in ("/v1/evaluate/manual-price", "/v1/evaluate/live"):
            target = str(body.get("symbol_or_cik") or body.get("cik") or "").strip()
            if not target:
                return _response(422, {"error": "missing_symbol_or_cik"})
            if raw_path == "/v1/evaluate/manual-price" and body.get("manual_price") is None:
                return _response(422, {"error": "invalid_manual_price"})
            eff_override: datetime | None = None
            if body.get("effective_time"):
                try:
                    eff_override = datetime.fromisoformat(str(body["effective_time"]))
                    if eff_override.tzinfo is None:
                        eff_override = eff_override.replace(tzinfo=UTC)
                except ValueError:
                    return _response(422, {"error": "invalid_effective_time"})
            return _handle_lookup(
                svc,
                target,
                body.get("manual_price"),
                body.get("manual_price_date"),
                effective_time=eff_override,
                ruleset_id=str(body["ruleset_id"]).strip() if body.get("ruleset_id") else None,
            )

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
            matrix = build_sensitivity_matrix(assumptions)
            band = ConditionalRangeBand.NO_PRICE_SUPPLIED
            raw_dp = body.get("dated_price")
            if raw_dp is not None and str(raw_dp).strip() != "":
                dp = Decimal(str(raw_dp))
                valid_vals = [c.value_per_share for c in matrix if c.value_per_share is not None]
                if valid_vals and dp > Decimal("0"):
                    lo, hi = min(valid_vals), max(valid_vals)
                    if dp < lo:
                        band = ConditionalRangeBand.BELOW_ESTIMATED_RANGE
                    elif dp > hi:
                        band = ConditionalRangeBand.ABOVE_ESTIMATED_RANGE
                    else:
                        band = ConditionalRangeBand.WITHIN_ESTIMATED_RANGE
            payload = json.loads(res.model_dump_json())
            payload["scenario"] = json.loads(res.model_dump_json())
            payload["sensitivity_matrix"] = [json.loads(c.model_dump_json()) for c in matrix]
            payload["conditional_band"] = band.value
            return _response(200, payload)
        except (KeyError, ValueError, InvalidOperation) as exc:
            return _response(422, {"error": str(exc)})

    return _response(404, {"error": "not_found"})


def create_local_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    *,
    lookup_service: LiveSecLookupService | None = None,
) -> ThreadingHTTPServer:
    """Create local HTTP server mirroring AWS HTTP API v2 contract without AWS credentials."""
    svc = _build_lookup_service(lookup_service)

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
                },
                lookup_service=svc,
            )
            self.send_response(int(resp["statusCode"]))
            for hk, hv in resp["headers"].items():
                self.send_header(hk, hv)
            encoded = str(resp["body"]).encode("utf-8")
            self.send_header("content-length", str(len(encoded)))
            self.end_headers()
            if encoded:
                self.wfile.write(encoded)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def do_OPTIONS(self) -> None:
            self._dispatch("OPTIONS")

        def log_message(self, format: str, *args: Any) -> None:
            return

    return ThreadingHTTPServer((host, port), _Handler)


def serve_local(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run local HTTP server mirroring AWS HTTP API v2 contract without AWS credentials."""
    server = create_local_server(host=host, port=port)
    try:
        server.serve_forever()
    finally:
        server.server_close()
