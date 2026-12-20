"""Tests for LiveSecLookupService, CLI commands, and market data adapter edge branches."""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import pytest

from openmizan.adapters.http_client import SafeHttpClient
from openmizan.adapters.market_data import ManualPriceAdapter, RightsGatedMarketDataAdapter
from openmizan.models.evidence import RightsMetadata, SourceSnapshot
from openmizan.pipeline import cli
from openmizan.pipeline.live_service import (
    FilingSizeExceededError,
    InstrumentNotFoundError,
    LiveSecDisabledError,
    LiveSecLookupService,
)

SAMPLE_UNIVERSE = {
    "fields": ["cik", "name", "ticker", "exchange"],
    "data": [
        [789019, "MICROSOFT CORP", "MSFT", "Nasdaq"],
        [999999, "NO XBRL CORP", "NOXBRL", "Nasdaq"],
        [1067983, "BERKSHIRE HATHAWAY INC", "BRK-B", "NYSE"],
    ],
}

SAMPLE_SUB = {
    "cik": "0000789019",
    "name": "MICROSOFT CORP",
    "tickers": ["MSFT"],
    "exchanges": ["Nasdaq"],
    "sic": "7372",
    "filings": {
        "recent": {
            "form": ["10-K"],
            "accessionNumber": ["0000789019-26-000001"],
            "filingDate": ["2026-07-30"],
            "primaryDocument": ["msft.htm"],
        }
    },
}

SAMPLE_CF = {
    "cik": 789019,
    "entityName": "MICROSOFT CORP",
    "facts": {
        "us-gaap": {
            "LongTermDebt": {
                "units": {
                    "USD": [
                        {
                            "val": 40000000000,
                            "end": "2026-06-30",
                            "filed": "2026-07-30",
                            "accn": "0000789019-26-000001",
                            "form": "10-K",
                            "fy": 2026,
                            "fp": "FY",
                        }
                    ]
                }
            },
            "CommonStockSharesOutstanding": {
                "units": {
                    "shares": [
                        {
                            "val": 7400000000,
                            "end": "2026-06-30",
                            "filed": "2026-07-30",
                            "accn": "0000789019-26-000001",
                            "form": "10-K",
                            "fy": 2026,
                            "fp": "FY",
                        }
                    ]
                }
            },
        }
    },
}


class _FakeHttpClient(SafeHttpClient):
    def __init__(self, routes: dict[str, bytes | Exception]) -> None:
        super().__init__(user_agent="OpenMizanTest test@openmizan.org", requests_per_second=10.0)
        self.routes = routes
        self.calls: list[str] = []

    def fetch(self, url: str, rights: RightsMetadata) -> tuple[bytes, SourceSnapshot]:
        self.calls.append(url)
        val = self.routes.get(url)
        if isinstance(val, Exception):
            raise val
        if val is None:
            req = httpx.Request("GET", url)
            resp = httpx.Response(404, request=req)
            raise httpx.HTTPStatusError("Not found", request=req, response=resp)
        snap = SourceSnapshot(
            snapshot_id="snap-test-0001",
            url=url,
            fetched_at=datetime(2026, 12, 20, tzinfo=UTC),
            sha256="a" * 64,
            byte_length=len(val),
            rights=rights,
        )
        return val, snap


def test_live_service_search_lookup_cache_and_404_companyfacts(tmp_path: Path) -> None:
    fake = _FakeHttpClient(
        {
            "https://www.sec.gov/files/company_tickers_exchange.json": json.dumps(SAMPLE_UNIVERSE).encode(),
            "https://data.sec.gov/submissions/CIK0000789019.json": json.dumps(SAMPLE_SUB).encode(),
            "https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json": json.dumps(SAMPLE_CF).encode(),
            "https://data.sec.gov/submissions/CIK0000999999.json": json.dumps(
                {**SAMPLE_SUB, "cik": "0000999999", "name": "NO XBRL CORP", "tickers": ["NOXBRL"]}
            ).encode(),
            # NOXBRL companyfacts omitted -> simulates 404 XBRL missing gracefully
        }
    )
    svc = LiveSecLookupService(
        published_dir=Path("data/published"),
        fixtures_dir=Path("data/fixtures/sec"),
        cache_dir=tmp_path / "cache",
        client=fake,
        live_enabled=True,
    )

    res = svc.search("MSFT")
    assert res["universe_size"] == 3
    assert res["items"][0]["symbol"] == "MSFT"
    assert res["items"][0]["availability"] == "ON_DEMAND_SEC"

    # Evaluate MSFT live with manual price
    rep = svc.evaluate_symbol_or_cik(
        "MSFT",
        manual_price=Decimal("400.00"),
        manual_price_date=date(2026, 12, 18),
        effective_time=datetime(2026, 12, 19, tzinfo=UTC),
    )
    assert rep["data_origin"] == "LIVE_SEC_EDGAR_FETCH"
    assert rep["identity"]["cik"] == "0000789019"
    assert rep["local_preview_inputs"]["total_shares_outstanding"] == "7400000000"

    # Second call hits disk cache (no additional submissions/companyfacts fetch)
    before_calls = len(fake.calls)
    _ = svc.evaluate_symbol_or_cik("789019", effective_time=datetime(2026, 12, 19, tzinfo=UTC))
    assert len(fake.calls) == before_calls

    # Missing XBRL companyfacts degrades gracefully to PENDING_REVIEW
    no_xbrl = svc.evaluate_symbol_or_cik("NOXBRL", effective_time=datetime(2026, 12, 19, tzinfo=UTC))
    assert no_xbrl["verdict"] == "PENDING_REVIEW"

    with pytest.raises(InstrumentNotFoundError):
        svc.evaluate_symbol_or_cik("ZZZZZ")


def test_live_service_disabled_and_oversized_guard(tmp_path: Path) -> None:
    disabled = LiveSecLookupService(
        published_dir=Path("data/published"),
        fixtures_dir=Path("data/fixtures/sec"),
        cache_dir=tmp_path / "c1",
        live_enabled=False,
    )
    with pytest.raises(LiveSecDisabledError):
        disabled.evaluate_symbol_or_cik("MSFT")

    big_client = _FakeHttpClient(
        {
            "https://www.sec.gov/files/company_tickers_exchange.json": ValueError("exceeded max_bytes cap"),
        }
    )
    svc_big = LiveSecLookupService(
        published_dir=Path("data/published"),
        fixtures_dir=Path("data/fixtures/sec"),
        cache_dir=tmp_path / "c2",
        client=big_client,
        live_enabled=True,
    )
    with pytest.raises(FilingSizeExceededError):
        svc_big._load_universe(allow_fetch=True)


def test_cli_commands_evaluate_build_demo_and_fetch_sec(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    out_file = tmp_path / "aapl.json"
    rc = cli.main(["evaluate", "0000320193", "--manual-price", "225", "--out", str(out_file)])
    assert rc == 0
    data: dict[str, Any] = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["identity"]["cik"] == "0000320193"

    demo_dir = tmp_path / "demo"
    assert cli.main(["build-demo", "--out-dir", str(demo_dir)]) == 0
    assert len(list(demo_dir.glob("*.json"))) >= 2

    # Mock SecEdgarAdapter inside CLI fetch-sec
    def _fake_fetch(self: Any, url: str, rights: RightsMetadata) -> tuple[bytes, SourceSnapshot]:
        payload = json.dumps(SAMPLE_SUB if "submissions" in url else SAMPLE_CF).encode("utf-8")
        snap = SourceSnapshot(
            snapshot_id="snap-cli",
            url=url,
            fetched_at=datetime(2026, 12, 20, tzinfo=UTC),
            sha256="b" * 64,
            byte_length=len(payload),
            rights=rights,
        )
        return payload, snap

    monkeypatch.setattr(SafeHttpClient, "fetch", _fake_fetch)
    snap_dir = tmp_path / "snaps"
    assert (
        cli.main(
            [
                "fetch-sec",
                "789019",
                "--user-agent",
                "OpenMizanTest test@openmizan.org",
                "--out-dir",
                str(snap_dir),
            ]
        )
        == 0
    )
    assert "Fetched CIK0000789019" in capsys.readouterr().out
    assert (snap_dir / "CIK0000789019_submissions.json").exists()


def test_market_data_adapter_edge_branches() -> None:
    manual = ManualPriceAdapter()
    with pytest.raises(ValueError, match="strictly positive"):
        manual.set_price("AAPL", Decimal("0"), date(2026, 12, 18))
    manual.set_price("AAPL", Decimal("225.00"), date(2026, 12, 18))
    assert manual.get_price("AAPL", date(2026, 12, 17)) is None
    assert manual.get_price("MISSING", date(2026, 12, 18)) is None
    assert manual.get_price("AAPL", date(2026, 12, 18)) == (Decimal("225.00"), "USD", date(2026, 12, 18))

    blocked = RightsGatedMarketDataAdapter("PaidFeed", redistribution_license_verified=False)
    with pytest.raises(PermissionError, match="blocked"):
        blocked.get_price("AAPL", date(2026, 12, 18))
    allowed = RightsGatedMarketDataAdapter("PaidFeed", redistribution_license_verified=True)
    assert allowed.get_price("AAPL", date(2026, 12, 18)) is None
