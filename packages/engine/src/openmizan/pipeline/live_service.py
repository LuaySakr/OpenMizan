"""Live US SEC EDGAR universe search and on-demand stock evaluation service."""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

from openmizan.adapters.corrections import load_corrections_dir
from openmizan.adapters.http_client import SafeHttpClient
from openmizan.adapters.sec_edgar import SecEdgarAdapter, normalize_cik
from openmizan.adapters.us_universe import SEC_UNIVERSE_RIGHTS, resolve_mic
from openmizan.pipeline.orchestrator import (
    build_enriched_report_payload,
    evaluate_sec_snapshot,
    load_sec_fixture_pair,
)

SEC_TICKERS_EXCHANGE_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
DEFAULT_USER_AGENT = "OpenMizan contact@openmizan.org"
DEFAULT_LIVE_MAX_BYTES = 50 * 1024 * 1024  # 50 MiB cap handles large SEC companyfacts JSON safely
UNIVERSE_TTL_SECONDS = 24 * 3600


class LiveLookupError(Exception):
    """Base error for live lookup failures."""


class InstrumentNotFoundError(LiveLookupError):
    """Ticker or CIK was not found in published reports, fixtures, or SEC EDGAR."""


class LiveSecDisabledError(LiveLookupError):
    """Outbound live SEC EDGAR requests are disabled (OPENMIZAN_LIVE_SEC=0)."""


class FilingSizeExceededError(LiveLookupError):
    """Upstream SEC EDGAR filing exceeded configured byte safety cap."""


class UpstreamSecError(LiveLookupError):
    """Upstream SEC EDGAR request failed unexpectedly."""


@dataclass(frozen=True)
class UniverseEntry:
    cik: str
    symbol: str
    name_en: str
    mic: str
    exchange_name: str
    is_otc: bool


def _is_live_sec_enabled() -> bool:
    raw = os.environ.get("OPENMIZAN_LIVE_SEC", "1").strip().lower()
    return raw not in ("0", "false", "no", "off")


def _default_user_agent() -> str:
    return os.environ.get("OPENMIZAN_USER_AGENT", DEFAULT_USER_AGENT).strip() or DEFAULT_USER_AGENT


def _default_cache_dir() -> Path:
    return Path(os.environ.get("OPENMIZAN_CACHE_DIR", "data/snapshots"))


def _default_published_dir() -> Path:
    return Path(os.environ.get("PUBLISHED_DATA_DIR", "data/published"))


def _default_fixtures_dir() -> Path:
    return Path(os.environ.get("SEC_FIXTURES_DIR", "data/fixtures/sec"))


def _default_corrections_dir() -> Path:
    return Path(os.environ.get("OPENMIZAN_CORRECTIONS_DIR", "data/corrections"))


def _normalize_symbol(raw: str) -> str:
    return raw.strip().upper().replace(".", "-")


def parse_universe_rows(payload: dict[str, Any]) -> list[UniverseEntry]:
    fields: list[str] = list(payload.get("fields", []))
    rows: list[list[Any]] = list(payload.get("data", []))
    if not fields or not rows:
        return []
    idx_cik = fields.index("cik")
    idx_name = fields.index("name")
    idx_ticker = fields.index("ticker")
    idx_exchange = fields.index("exchange")

    entries: list[UniverseEntry] = []
    for row in rows:
        raw_cik = str(row[idx_cik]).strip()
        raw_ticker = str(row[idx_ticker]).strip().upper()
        if not raw_cik or not raw_ticker:
            continue
        cik10 = raw_cik.zfill(10)
        name_en = str(row[idx_name]).strip() or raw_ticker
        raw_exch = row[idx_exchange]
        mic, exch_name, is_otc = resolve_mic(str(raw_exch) if raw_exch is not None else None)
        entries.append(
            UniverseEntry(
                cik=cik10,
                symbol=raw_ticker,
                name_en=name_en,
                mic=mic,
                exchange_name=exch_name,
                is_otc=is_otc,
            )
        )
    return entries


class LiveSecLookupService:
    """Searches published + full SEC universe and evaluates any US issuer on demand."""

    def __init__(
        self,
        *,
        published_dir: Path | None = None,
        fixtures_dir: Path | None = None,
        cache_dir: Path | None = None,
        corrections_dir: Path | None = None,
        client: SafeHttpClient | None = None,
        live_enabled: bool | None = None,
        max_bytes: int = DEFAULT_LIVE_MAX_BYTES,
    ) -> None:
        self.published_dir = published_dir if published_dir is not None else _default_published_dir()
        self.fixtures_dir = fixtures_dir if fixtures_dir is not None else _default_fixtures_dir()
        self.cache_dir = cache_dir if cache_dir is not None else _default_cache_dir()
        self.corrections_dir = corrections_dir if corrections_dir is not None else _default_corrections_dir()
        self.live_enabled = _is_live_sec_enabled() if live_enabled is None else live_enabled
        self.client = client or SafeHttpClient(
            user_agent=_default_user_agent(),
            cache_dir=self.cache_dir,
            requests_per_second=5.0,
            max_bytes=max_bytes,
        )
        self._lock = threading.Lock()
        self._universe_cache: list[UniverseEntry] | None = None
        self._universe_loaded_at = 0.0

    def _load_published_items(self) -> list[dict[str, Any]]:
        idx_path = self.published_dir / "index.json"
        if not idx_path.exists():
            return []
        data = json.loads(idx_path.read_text(encoding="utf-8"))
        items = data.get("items", [])
        return [dict(it) for it in items]

    def _load_universe(self, *, allow_fetch: bool = True) -> list[UniverseEntry]:
        with self._lock:
            now = time.monotonic()
            if self._universe_cache is not None and (now - self._universe_loaded_at) < UNIVERSE_TTL_SECONDS:
                return self._universe_cache

        universe_path = self.cache_dir / "company_tickers_exchange.json"
        if universe_path.exists():
            age = time.time() - universe_path.stat().st_mtime
            if age < UNIVERSE_TTL_SECONDS or not allow_fetch or not self.live_enabled:
                raw = json.loads(universe_path.read_text(encoding="utf-8"))
                entries = parse_universe_rows(raw)
                with self._lock:
                    self._universe_cache = entries
                    self._universe_loaded_at = time.monotonic()
                return entries

        if not allow_fetch or not self.live_enabled:
            return []

        try:
            body, _ = self.client.fetch(SEC_TICKERS_EXCHANGE_URL, SEC_UNIVERSE_RIGHTS)
        except ValueError as exc:
            raise FilingSizeExceededError(str(exc)) from exc
        except httpx.HTTPError as exc:
            raise UpstreamSecError(f"Failed to fetch SEC ticker universe: {exc}") from exc

        raw = json.loads(body.decode("utf-8"))
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        universe_path.write_text(json.dumps(raw, separators=(",", ":")), encoding="utf-8")
        entries = parse_universe_rows(raw)
        with self._lock:
            self._universe_cache = entries
            self._universe_loaded_at = time.monotonic()
        return entries

    def search(
        self,
        query: str,
        *,
        mic: str | None = None,
        limit: int = 25,
    ) -> dict[str, Any]:
        """Search published reports merged with full SEC EDGAR US equity universe."""
        q_raw = query.strip()
        q_low = q_raw.lower()
        q_sym = _normalize_symbol(q_raw)
        mic_filter = mic.strip().upper() if mic and mic.strip().upper() != "ALL" else None
        capped_limit = max(1, min(limit, 100))

        published = self._load_published_items()
        universe_size = 0
        universe_error: str | None = None
        universe: list[UniverseEntry] = []
        try:
            universe = self._load_universe(allow_fetch=bool(q_raw))
            universe_size = len(universe)
        except LiveLookupError as exc:
            universe_error = str(exc)

        ranked: list[tuple[tuple[int, int, str], dict[str, Any]]] = []
        seen: set[tuple[str, str]] = set()

        for it in published:
            sym = str(it.get("symbol", "")).upper()
            name_en = str(it.get("name_en", ""))
            name_ar = str(it.get("name_ar") or "")
            item_mic = str(it.get("mic", ""))
            if mic_filter and item_mic.upper() != mic_filter:
                continue
            if (
                q_low
                and q_low not in sym.lower()
                and q_low not in name_en.lower()
                and q_low not in name_ar.lower()
                and q_low not in str(it.get("instrument_id", "")).lower()
            ):
                continue
            enriched = dict(it)
            enriched.setdefault("availability", "PUBLISHED")
            inst_id = str(it.get("instrument_id", ""))
            parts = inst_id.split(":")
            cik_guess = parts[1].zfill(10) if len(parts) >= 2 and parts[1].isdigit() else ""
            if cik_guess:
                enriched.setdefault("cik", cik_guess)
            seen.add((cik_guess, _normalize_symbol(sym)))
            exact = 0 if _normalize_symbol(sym) == q_sym and q_sym else 1
            prefix = 0 if sym.startswith(q_sym) and q_sym else 1
            ranked.append(((exact, prefix, sym), enriched))

        if q_low:
            for entry in universe:
                if mic_filter and entry.mic.upper() != mic_filter:
                    continue
                norm_sym = _normalize_symbol(entry.symbol)
                key = (entry.cik, norm_sym)
                if key in seen:
                    continue
                matches_sym = q_sym in norm_sym or q_low in entry.symbol.lower()
                matches_name = q_low in entry.name_en.lower()
                matches_cik = q_raw.isdigit() and entry.cik.endswith(q_raw.zfill(len(q_raw)))
                if not (matches_sym or matches_name or matches_cik):
                    continue
                seen.add(key)
                if norm_sym == q_sym:
                    rank_bucket = 0
                elif norm_sym.startswith(q_sym):
                    rank_bucket = 1
                elif matches_sym:
                    rank_bucket = 2
                else:
                    rank_bucket = 3
                ranked.append(
                    (
                        (rank_bucket, 1, entry.symbol),
                        {
                            "slug": None,
                            "instrument_id": f"us-eq:{entry.cik}:{entry.symbol}",
                            "cik": entry.cik,
                            "symbol": entry.symbol,
                            "name_en": entry.name_en,
                            "name_ar": None,
                            "mic": entry.mic,
                            "exchange_name": entry.exchange_name,
                            "is_otc": entry.is_otc,
                            "instrument_family": "COMMON_EQUITY",
                            "verdict": None,
                            "data_origin": "SEC_EDGAR_ON_DEMAND",
                            "availability": "ON_DEMAND_SEC",
                        },
                    )
                )

        ranked.sort(key=lambda pair: pair[0])
        items = [pair[1] for pair in ranked[:capped_limit]]
        result: dict[str, Any] = {
            "items": items,
            "live_sec_enabled": self.live_enabled,
            "universe_size": universe_size,
        }
        if universe_error:
            result["universe_warning"] = universe_error
        return result

    def _resolve_cik(self, symbol_or_cik: str) -> str:
        cleaned = symbol_or_cik.strip()
        if not cleaned:
            raise InstrumentNotFoundError("Symbol or CIK must not be empty.")
        if cleaned.isdigit():
            return normalize_cik(cleaned)

        target_norm = _normalize_symbol(cleaned)
        # Check published index first (works offline without downloading universe).
        for it in self._load_published_items():
            sym = _normalize_symbol(str(it.get("symbol", "")))
            if sym == target_norm:
                parts = str(it.get("instrument_id", "")).split(":")
                if len(parts) >= 2 and parts[1].isdigit():
                    return normalize_cik(parts[1])

        universe = self._load_universe(allow_fetch=True)
        for entry in universe:
            if _normalize_symbol(entry.symbol) == target_norm:
                return entry.cik

        if not self.live_enabled:
            raise LiveSecDisabledError(
                f"Ticker '{cleaned}' is not cached locally and live SEC EDGAR fetching is disabled."
            )
        raise InstrumentNotFoundError(f"Ticker or CIK '{cleaned}' was not found in SEC EDGAR universe.")

    def _load_or_fetch_sec_pair(self, cik10: str) -> tuple[dict[str, Any], dict[str, Any], str, bool]:
        # 1. Committed offline SEC fixtures (instant, zero network).
        fixture_sub = self.fixtures_dir / f"CIK{cik10}_submissions.json"
        fixture_cf = self.fixtures_dir / f"CIK{cik10}_companyfacts_subset.json"
        if fixture_sub.exists() and fixture_cf.exists():
            sub, cf, sha = load_sec_fixture_pair(self.fixtures_dir, cik10)
            return sub, cf, sha, False

        # 2. Local live snapshot cache.
        live_sub_path = self.cache_dir / f"CIK{cik10}_submissions.json"
        live_cf_path = self.cache_dir / f"CIK{cik10}_companyfacts.json"
        if live_sub_path.exists() and live_cf_path.exists():
            sub = json.loads(live_sub_path.read_text(encoding="utf-8"))
            cf = json.loads(live_cf_path.read_text(encoding="utf-8"))
            sha = hashlib.sha256(live_sub_path.read_bytes() + live_cf_path.read_bytes()).hexdigest()
            return sub, cf, sha, True

        if not self.live_enabled:
            raise LiveSecDisabledError(
                f"CIK {cik10} is not cached locally and live SEC EDGAR fetching is disabled."
            )

        # 3. Fetch live from public-domain SEC EDGAR via polite SafeHttpClient.
        adapter = SecEdgarAdapter(self.client)
        try:
            sub, _sub_snap = adapter.fetch_submissions(cik10)
        except ValueError as exc:
            raise FilingSizeExceededError(str(exc)) from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise InstrumentNotFoundError(f"CIK {cik10} was not found on SEC EDGAR.") from exc
            raise UpstreamSecError(f"SEC EDGAR submissions error HTTP {exc.response.status_code}") from exc
        except httpx.HTTPError as exc:
            raise UpstreamSecError(f"SEC EDGAR submissions request failed: {exc}") from exc

        try:
            cf, _cf_snap = adapter.fetch_companyfacts(cik10)
        except ValueError as exc:
            raise FilingSizeExceededError(str(exc)) from exc
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                # Some foreign issuers/ETFs/new IPOs have submissions but no XBRL companyfacts yet.
                cf = {"cik": int(cik10), "entityName": sub.get("name", cik10), "facts": {}}
            else:
                raise UpstreamSecError(
                    f"SEC EDGAR companyfacts error HTTP {exc.response.status_code}"
                ) from exc
        except httpx.HTTPError as exc:
            raise UpstreamSecError(f"SEC EDGAR companyfacts request failed: {exc}") from exc

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        sub_bytes = json.dumps(sub, sort_keys=True).encode("utf-8")
        cf_bytes = json.dumps(cf, sort_keys=True).encode("utf-8")
        live_sub_path.write_bytes(sub_bytes)
        live_cf_path.write_bytes(cf_bytes)
        sha = hashlib.sha256(sub_bytes + cf_bytes).hexdigest()
        return sub, cf, sha, True

    def evaluate_symbol_or_cik(
        self,
        symbol_or_cik: str,
        *,
        manual_price: Decimal | None = None,
        manual_price_date: date | None = None,
        effective_time: datetime | None = None,
        ruleset_id: str | None = None,
    ) -> dict[str, Any]:
        """Resolve any US ticker or CIK, fetch SEC EDGAR filings if needed, and return enriched report."""
        eff = effective_time or datetime.now(UTC)
        cik10 = self._resolve_cik(symbol_or_cik)
        sub, cf, sha, fetched_live = self._load_or_fetch_sec_pair(cik10)
        corrections = load_corrections_dir(self.corrections_dir)
        report, facts = evaluate_sec_snapshot(
            sub,
            cf,
            sha,
            eff,
            manual_price=manual_price,
            manual_price_date=manual_price_date,
            corrections=corrections,
            ruleset_id=ruleset_id,
            data_origin="LIVE_SEC_EDGAR_FETCH" if fetched_live else "REAL_SEC_EDGAR_SNAPSHOT",
            is_live=fetched_live,
        )
        return build_enriched_report_payload(report, facts, eff)
