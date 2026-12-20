"""SEC EDGAR adapter, deterministic accounting/period normalizer, and safe HTML cue locator."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from openmizan.adapters.http_client import SafeHttpClient
from openmizan.models.evidence import Fact, FactLocator, RightsMetadata, SourceSnapshot
from openmizan.models.identity import EffectiveDatedSymbol, InstrumentFamily, SecurityIdentity
from openmizan.versions import PARSER_VERSION

SEC_PUBLIC_DOMAIN_RIGHTS = RightsMetadata(
    provider="U.S. Securities and Exchange Commission (EDGAR)",
    license="U.S. Government Work (17 U.S.C. § 105, Public Domain)",
    delay_seconds=0,
    attribution="Source: U.S. SEC EDGAR",
    retention_permitted=True,
    public_redistribution_allowed=True,
    is_live=True,
    fixture_only=False,
)

DEFAULT_US_GAAP_MAPPING_PATH = (
    Path(__file__).resolve().parents[5] / "data" / "mappings" / "us_gaap_aaoifi_v1.json"
)
DEFAULT_ACTIVITY_DICT_PATH = (
    Path(__file__).resolve().parents[5] / "data" / "mappings" / "business_activity_v1.json"
)

SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik10}.json"
SEC_COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json"

ALLOWED_FORMS = ("10-K", "10-K/A", "10-Q", "10-Q/A", "20-F", "20-F/A", "6-K", "8-K")
PERIODIC_FORMS = ("10-K", "10-K/A", "10-Q", "10-Q/A", "20-F", "20-F/A", "6-K")


def normalize_cik(cik: str) -> str:
    digits = "".join(ch for ch in cik if ch.isdigit())
    if not digits:
        raise ValueError(f"Invalid CIK: {cik!r}")
    return digits.zfill(10)


def build_edgar_filing_url(cik: str, accession: str, primary_document: str | None = None) -> str:
    int_cik = str(int(normalize_cik(cik)))
    acc_nodash = accession.replace("-", "")
    if primary_document:
        return f"https://www.sec.gov/Archives/edgar/data/{int_cik}/{acc_nodash}/{primary_document}"
    return f"https://www.sec.gov/Archives/edgar/data/{int_cik}/{acc_nodash}/{accession}-index.htm"


@dataclass(frozen=True)
class RawXbrlPoint:
    taxonomy: str
    concept: str
    unit: str
    val: Decimal
    start: date | None
    end: date
    filed: date
    accn: str
    form: str
    fy: int | None
    fp: str | None
    frame: str | None


def _parse_iso_date(val: str | None) -> date | None:
    if not val:
        return None
    return date.fromisoformat(val)


def _duration_days(point: RawXbrlPoint) -> int | None:
    if point.start is None:
        return None
    return (point.end - point.start).days


def _classify_duration(days: int | None) -> str:
    if days is None:
        return "instant"
    if 70 <= days <= 110:
        return "Q"
    if 160 <= days <= 200:
        return "6M"
    if 250 <= days <= 290:
        return "9M"
    if 340 <= days <= 390:
        return "FY"
    return "OTHER"


def load_mapping(path: Path | None = None) -> dict[str, Any]:
    target = path or DEFAULT_US_GAAP_MAPPING_PATH
    data: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    return data


def load_activity_dictionary(path: Path | None = None) -> dict[str, Any]:
    target = path or DEFAULT_ACTIVITY_DICT_PATH
    data: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    return data


class _SafeTextExtractor(HTMLParser):
    """Stdlib HTML text extractor ignoring script/style tags (safe on untrusted filings)."""

    def __init__(self, max_chars: int = 200_000) -> None:
        super().__init__(convert_charrefs=True)
        self._skip = False
        self._chunks: list[str] = []
        self._total = 0
        self._max_chars = max_chars

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in ("script", "style"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if self._skip or self._total >= self._max_chars:
            return
        remaining = self._max_chars - self._total
        piece = data[:remaining]
        self._chunks.append(piece)
        self._total += len(piece)

    def get_text(self) -> str:
        return " ".join(self._chunks)


def locate_keyword_cues(html_content: str, dictionary: dict[str, Any] | None = None) -> dict[str, list[str]]:
    """Deterministically locate keyword hits in untrusted HTML. Cues NEVER prove compliance."""
    dic = dictionary or load_activity_dictionary()
    parser = _SafeTextExtractor()
    parser.feed(html_content)
    text_lower = parser.get_text().lower()
    hits: dict[str, list[str]] = {}
    for category, terms in dic.get("keyword_locators", {}).items():
        matched = sorted({t for t in terms if t.lower() in text_lower})
        if matched:
            hits[category] = matched
    return hits


def parse_submissions_identity(
    submissions: dict[str, Any],
    *,
    mic_override: str | None = None,
    exchange_override: str | None = None,
) -> SecurityIdentity:
    cik10 = normalize_cik(str(submissions["cik"]))
    tickers: list[str] = submissions.get("tickers", []) or []
    exchanges: list[str] = submissions.get("exchanges", []) or []
    primary_ticker = tickers[0] if tickers else f"CIK{cik10}"
    raw_exchange = exchange_override or (exchanges[0] if exchanges else "UNKNOWN")
    mic_map = {
        "NASDAQ": "XNAS",
        "NYSE": "XNYS",
        "NYSE AMERICAN": "XASE",
        "NYSE ARCA": "ARCX",
        "CBOE": "BATS",
        "BATS": "BATS",
        "OTC": "OTCM",
    }
    mic = mic_override or mic_map.get(raw_exchange.upper(), "OTCM")
    is_otc = mic == "OTCM"
    filing_dates = submissions.get("filings", {}).get("recent", {}).get("filingDate", [])
    earliest_date = date.fromisoformat(min(filing_dates)) if filing_dates else date(2000, 1, 1)
    symbol_entry = EffectiveDatedSymbol(
        symbol=primary_ticker,
        mic=mic,
        effective_from=earliest_date,
    )
    sic_raw = submissions.get("sic")
    sic_code = str(sic_raw).zfill(4) if sic_raw else None

    return SecurityIdentity(
        issuer_id=f"us-cik:{cik10}",
        instrument_id=f"us-eq:{cik10}:{primary_ticker}",
        share_class_id=f"us-cls:{cik10}:common",
        listing_id=f"us-lst:{mic}:{primary_ticker}",
        cik=cik10,
        name_en=str(submissions.get("name", primary_ticker)),
        mic=mic,
        exchange_name=raw_exchange,
        is_otc=is_otc,
        currency="USD",
        timezone="America/New_York",
        instrument_family=InstrumentFamily.COMMON_EQUITY,
        symbols=(symbol_entry,),
        sic_code=sic_code,
        country_of_incorporation=str(submissions.get("stateOfIncorporation") or "US")[:2].upper(),
    )


def _extract_primary_docs(submissions: dict[str, Any]) -> dict[str, str]:
    recent = submissions.get("filings", {}).get("recent", {})
    accns: list[str] = recent.get("accessionNumber", []) or []
    docs: list[str] = recent.get("primaryDocument", []) or []
    return {a: d for a, d in zip(accns, docs, strict=False) if a and d}


def _collect_points(
    companyfacts: dict[str, Any],
    taxonomy: str,
    concept: str,
    effective_date: date,
    preferred_units: tuple[str, ...] = ("USD", "shares", "USD/shares"),
) -> list[RawXbrlPoint]:
    node = companyfacts.get("facts", {}).get(taxonomy, {}).get(concept)
    if not node:
        return []
    units_dict: dict[str, list[dict[str, Any]]] = node.get("units", {})
    chosen_unit: str | None = None
    for u in preferred_units:
        if units_dict.get(u):
            chosen_unit = u
            break
    if chosen_unit is None:
        return []

    seen_keys: set[tuple[str, date | None, date, date]] = set()
    points: list[RawXbrlPoint] = []
    for item in units_dict[chosen_unit]:
        form = str(item.get("form", ""))
        if form not in ALLOWED_FORMS:
            continue
        filed = _parse_iso_date(item.get("filed"))
        end = _parse_iso_date(item.get("end"))
        if filed is None or end is None or filed > effective_date:
            continue
        start = _parse_iso_date(item.get("start"))
        accn = str(item.get("accn", ""))
        # Deduplicate duplicate facts repeated across identical filing/period entries
        dedup_key = (accn, start, end, filed)
        if dedup_key in seen_keys:
            continue
        seen_keys.add(dedup_key)
        raw_val = item.get("val")
        if raw_val is None or isinstance(raw_val, bool):
            continue
        points.append(
            RawXbrlPoint(
                taxonomy=taxonomy,
                concept=concept,
                unit=chosen_unit,
                val=Decimal(str(raw_val)),
                start=start,
                end=end,
                filed=filed,
                accn=accn,
                form=form,
                fy=int(item["fy"]) if isinstance(item.get("fy"), int) else None,
                fp=str(item["fp"]) if item.get("fp") is not None else None,
                frame=str(item["frame"]) if item.get("frame") is not None else None,
            )
        )
    return points


def select_latest_instant(points: list[RawXbrlPoint]) -> RawXbrlPoint | None:
    """Resolve amendments and duplicates by latest period_end, then latest filed date, then accession."""
    instants = [p for p in points if p.start is None]
    if not instants:
        return None
    instants.sort(key=lambda p: (p.end, p.filed, 1 if p.form.endswith("/A") else 0, p.accn))
    return instants[-1]


def select_latest_annual_duration(points: list[RawXbrlPoint]) -> RawXbrlPoint | None:
    annuals = [p for p in points if _classify_duration(_duration_days(p)) == "FY"]
    if not annuals:
        return None
    annuals.sort(key=lambda p: (p.end, p.filed, 1 if p.form.endswith("/A") else 0, p.accn))
    return annuals[-1]


def derive_discrete_quarters(points: list[RawXbrlPoint]) -> list[RawXbrlPoint]:
    """Derive discrete Q2/Q3/Q4 from YTD_n - YTD_{n-1} when matching same fiscal year and unit."""
    by_period: dict[tuple[date | None, date], RawXbrlPoint] = {}
    for p in sorted(points, key=lambda x: (x.filed, 1 if x.form.endswith("/A") else 0, x.accn)):
        by_period[(p.start, p.end)] = p

    deduped = list(by_period.values())
    discrete: dict[date, RawXbrlPoint] = {}
    by_start: dict[date, dict[str, RawXbrlPoint]] = {}

    for p in deduped:
        kind = _classify_duration(_duration_days(p))
        if kind == "Q":
            prev = discrete.get(p.end)
            if prev is None or (p.filed, p.accn) >= (prev.filed, prev.accn):
                discrete[p.end] = p
        elif kind in ("6M", "9M", "FY") and p.start is not None:
            by_start.setdefault(p.start, {})[kind] = p

    for start_dt, group in by_start.items():
        q1_candidates = [p for p in discrete.values() if p.start == start_dt]
        q1 = max(q1_candidates, key=lambda x: (x.filed, x.accn)) if q1_candidates else None
        ordered_pairs: list[tuple[RawXbrlPoint | None, str, str]] = [
            (q1, "6M", "Q2"),
            (group.get("6M"), "9M", "Q3"),
            (group.get("9M"), "FY", "Q4"),
        ]
        for prior, target_kind, label in ordered_pairs:
            curr = group.get(target_kind)
            if prior is None or curr is None:
                continue
            if prior.unit != curr.unit or curr.end in discrete:
                continue
            discrete[curr.end] = RawXbrlPoint(
                taxonomy=curr.taxonomy,
                concept=curr.concept,
                unit=curr.unit,
                val=curr.val - prior.val,
                start=prior.end,
                end=curr.end,
                filed=max(prior.filed, curr.filed),
                accn=curr.accn,
                form=curr.form,
                fy=curr.fy,
                fp=label,
                frame=None,
            )

    return sorted(discrete.values(), key=lambda p: p.end)


def _point_to_fact(
    fact_key: str,
    point: RawXbrlPoint,
    cik10: str,
    primary_docs: dict[str, str],
    snapshot_sha256: str,
    *,
    normalization_note: str | None = None,
    is_live: bool = False,
) -> Fact:
    url = build_edgar_filing_url(cik10, point.accn, primary_docs.get(point.accn))
    currency = "USD" if point.unit in ("USD", "USD/shares") else None
    return Fact(
        fact_key=fact_key,
        value=point.val,
        original_value=str(point.val),
        currency=currency,
        unit=point.unit,
        period_start=point.start,
        period_end=point.end,
        filed_date=point.filed,
        known_at=datetime(point.filed.year, point.filed.month, point.filed.day, 21, 0, tzinfo=UTC),
        consolidated=True,
        normalization_note=normalization_note,
        parser_version=PARSER_VERSION,
        locator=FactLocator(
            document_url=url,
            accession=point.accn,
            filing_form=point.form,
            xbrl_concept=f"{point.taxonomy}:{point.concept}",
            xbrl_context=point.frame or f"{point.start or 'instant'}..{point.end}",
            unit=point.unit,
            scale="1",
        ),
        snapshot_sha256=snapshot_sha256,
        is_verified=True,
        source_is_live=is_live,
    )


def _select_freshest_priority(candidates: list[tuple[int, RawXbrlPoint]]) -> RawXbrlPoint | None:
    """Prefer latest period_end first; break ties by mapping priority, filed date, amendment, accession."""
    if not candidates:
        return None
    return max(
        candidates,
        key=lambda pair: (
            pair[1].end,
            -pair[0],
            pair[1].filed,
            1 if pair[1].form.endswith("/A") else 0,
            pair[1].accn,
        ),
    )[1]


def _extract_debt_sum(
    companyfacts: dict[str, Any],
    cik10: str,
    primary_docs: dict[str, str],
    snapshot_sha256: str,
    effective_date: date,
    *,
    is_live: bool,
) -> list[Fact]:
    """Sum non-overlapping explicit interest-bearing debt components (never total liabilities!)."""
    out: list[Fact] = []
    short_term_concepts = (
        "CommercialPaper",
        "ShortTermBorrowings",
        "LongTermDebtCurrent",
        "DebtCurrent",
        "FinanceLeaseLiabilityCurrent",
    )
    long_term_concepts = (
        "LongTermDebtNoncurrent",
        "LongTermDebt",
        "FinanceLeaseLiabilityNoncurrent",
    )

    chosen_st: dict[str, RawXbrlPoint] = {}
    for c in short_term_concepts:
        pts = _collect_points(companyfacts, "us-gaap", c, effective_date, ("USD",))
        latest = select_latest_instant(pts)
        if latest is not None:
            chosen_st[c] = latest

    # Avoid double-counting DebtCurrent when CommercialPaper + LongTermDebtCurrent are separately reported
    if "DebtCurrent" in chosen_st and ("CommercialPaper" in chosen_st or "LongTermDebtCurrent" in chosen_st):
        del chosen_st["DebtCurrent"]

    lt_candidates: list[tuple[int, RawXbrlPoint]] = []
    for idx, c in enumerate(long_term_concepts):
        pts = _collect_points(companyfacts, "us-gaap", c, effective_date, ("USD",))
        latest = select_latest_instant(pts)
        if latest is not None:
            lt_candidates.append((idx, latest))
    chosen_lt = _select_freshest_priority(lt_candidates)

    components: list[RawXbrlPoint] = list(chosen_st.values())
    if chosen_lt is not None:
        components.append(chosen_lt)

    if not components:
        return out

    # Align components to the latest common balance-sheet date available across them
    target_end = max(p.end for p in components)
    aligned = [p for p in components if p.end == target_end]
    # Include FinanceLeaseLiabilityNoncurrent if present at target_end and not already chosen
    if chosen_lt is not None and chosen_lt.concept != "FinanceLeaseLiabilityNoncurrent":
        fl_pts = _collect_points(
            companyfacts, "us-gaap", "FinanceLeaseLiabilityNoncurrent", effective_date, ("USD",)
        )
        fl_latest = select_latest_instant(fl_pts)
        if fl_latest is not None and fl_latest.end == target_end:
            aligned.append(fl_latest)

    total_debt = sum((p.val for p in aligned), Decimal("0"))
    anchor = max(aligned, key=lambda p: (p.filed, p.accn))
    component_desc = ", ".join(f"{p.concept}={p.val}" for p in aligned)
    debt_point = RawXbrlPoint(
        taxonomy="us-gaap",
        concept="+".join(p.concept for p in aligned),
        unit="USD",
        val=total_debt,
        start=None,
        end=target_end,
        filed=anchor.filed,
        accn=anchor.accn,
        form=anchor.form,
        fy=anchor.fy,
        fp=anchor.fp,
        frame=anchor.frame,
    )
    out.append(
        _point_to_fact(
            "interest_bearing_debt",
            debt_point,
            cik10,
            primary_docs,
            snapshot_sha256,
            normalization_note=(
                f"Sum of explicit interest-bearing debt components at {target_end.isoformat()}: "
                f"{component_desc}. Total liabilities excluded."
            ),
            is_live=is_live,
        )
    )
    return out


def _extract_marketable_securities_sum(
    companyfacts: dict[str, Any],
    cik10: str,
    primary_docs: dict[str, str],
    snapshot_sha256: str,
    effective_date: date,
    *,
    is_live: bool,
) -> tuple[list[Fact], RawXbrlPoint | None]:
    """Extract observable marketable securities lower bound (never equating total cash with deposits)."""
    out: list[Fact] = []
    current_candidates = (
        "MarketableSecuritiesCurrent",
        "ShortTermInvestments",
        "DebtSecuritiesCurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
        "HeldToMaturitySecuritiesCurrent",
    )
    noncurrent_candidates = (
        "MarketableSecuritiesNoncurrent",
        "DebtSecuritiesNoncurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesNoncurrent",
        "HeldToMaturitySecuritiesNoncurrent",
    )
    curr_list: list[tuple[int, RawXbrlPoint]] = []
    for idx, c in enumerate(current_candidates):
        pts = _collect_points(companyfacts, "us-gaap", c, effective_date, ("USD",))
        cand = select_latest_instant(pts)
        if cand is not None:
            curr_list.append((idx, cand))
    curr_pt = _select_freshest_priority(curr_list)

    nc_list: list[tuple[int, RawXbrlPoint]] = []
    for idx, c in enumerate(noncurrent_candidates):
        pts = _collect_points(companyfacts, "us-gaap", c, effective_date, ("USD",))
        cand = select_latest_instant(pts)
        if cand is not None:
            nc_list.append((idx, cand))
    nc_pt = _select_freshest_priority(nc_list)

    selected = [p for p in (curr_pt, nc_pt) if p is not None]
    if not selected:
        return out, nc_pt

    target_end = max(p.end for p in selected)
    aligned = [p for p in selected if p.end == target_end]
    total_val = sum((p.val for p in aligned), Decimal("0"))
    anchor = max(aligned, key=lambda p: (p.filed, p.accn))
    comp_str = ", ".join(f"{p.concept}={p.val}" for p in aligned)
    combined = RawXbrlPoint(
        taxonomy="us-gaap",
        concept="+".join(p.concept for p in aligned),
        unit="USD",
        val=total_val,
        start=None,
        end=target_end,
        filed=anchor.filed,
        accn=anchor.accn,
        form=anchor.form,
        fy=anchor.fy,
        fp=anchor.fp,
        frame=anchor.frame,
    )
    note_confirmed = (
        f"Observable marketable securities at {target_end.isoformat()}: {comp_str}. "
        "Cash deposit interest split requires note verification."
    )
    out.append(
        _point_to_fact(
            "interest_bearing_deposits_confirmed",
            combined,
            cik10,
            primary_docs,
            snapshot_sha256,
            normalization_note=note_confirmed,
            is_live=is_live,
        )
    )
    partial_deposit_fact = _point_to_fact(
        "interest_bearing_deposits",
        combined,
        cik10,
        primary_docs,
        snapshot_sha256,
        normalization_note=(
            f"Observable marketable securities lower bound ONLY ({comp_str}); "
            "bank-cash interest-bearing split remains unverified."
        ),
        is_live=is_live,
    ).model_copy(update={"is_verified": False})
    out.append(partial_deposit_fact)
    return out, nc_pt


def _derive_deposit_upper_bound_and_tradability(
    facts: list[Fact],
    nc_pt: RawXbrlPoint | None,
    snapshot_sha256: str,
    *,
    is_live: bool,
) -> list[Fact]:
    """Derive conservative 100%-cash deposit upper bound and Clause 3/19 balance-sheet context."""
    derived: list[Fact] = []
    by_key = {f.fact_key: f for f in facts}
    cash_fact = by_key.get("cash_and_equivalents_unverified_split")
    confirmed_fact = by_key.get("interest_bearing_deposits_confirmed")
    ta_fact = by_key.get("total_assets")
    ar_fact = by_key.get("accounts_receivable")

    nc_ccy = ("USD" if nc_pt.unit in ("USD", "USD/shares") else None) if nc_pt is not None else None

    if cash_fact is not None and isinstance(cash_fact.value, Decimal):
        cash_concept = (cash_fact.locator.xbrl_concept or "").split(":")[-1]
        if cash_concept == "CashCashEquivalentsAndShortTermInvestments":
            add_nc = (
                nc_pt.val
                if nc_pt is not None and nc_pt.end == cash_fact.period_end and nc_ccy == cash_fact.currency
                else Decimal("0")
            )
            upper_val = cash_fact.value + add_nc
            note = (
                f"Conservative upper bound assuming 100% of {cash_concept}={cash_fact.value}"
                + (
                    f" plus noncurrent securities ({nc_pt.concept}={add_nc})"
                    if add_nc > Decimal("0") and nc_pt is not None
                    else ""
                )
                + f" at {cash_fact.period_end.isoformat()} is interest-bearing (no double-counting)."
            )
            derived.append(
                cash_fact.model_copy(
                    update={
                        "fact_key": "interest_bearing_deposits_upper_bound",
                        "value": upper_val,
                        "original_value": str(upper_val),
                        "normalization_note": note,
                        "is_verified": True,
                        "source_is_live": is_live,
                    }
                )
            )
        elif (
            confirmed_fact is not None
            and isinstance(confirmed_fact.value, Decimal)
            and confirmed_fact.period_end == cash_fact.period_end
            and confirmed_fact.currency == cash_fact.currency
        ):
            upper_val = cash_fact.value + confirmed_fact.value
            anchor = max(
                (cash_fact, confirmed_fact),
                key=lambda f: (f.filed_date, f.locator.accession or ""),
            )
            note = (
                f"Conservative upper bound assuming 100% of {cash_concept}={cash_fact.value} "
                f"plus observable marketable securities={confirmed_fact.value} "
                f"at {cash_fact.period_end.isoformat()} is interest-bearing."
            )
            derived.append(
                anchor.model_copy(
                    update={
                        "fact_key": "interest_bearing_deposits_upper_bound",
                        "value": upper_val,
                        "original_value": str(upper_val),
                        "period_end": cash_fact.period_end,
                        "normalization_note": note,
                        "is_verified": True,
                        "source_is_live": is_live,
                    }
                )
            )
        elif confirmed_fact is None:
            note = (
                f"Conservative upper bound assuming 100% of {cash_concept}={cash_fact.value} "
                f"at {cash_fact.period_end.isoformat()} is interest-bearing "
                "(no separate marketable securities disclosed)."
            )
            derived.append(
                cash_fact.model_copy(
                    update={
                        "fact_key": "interest_bearing_deposits_upper_bound",
                        "value": cash_fact.value,
                        "original_value": str(cash_fact.value),
                        "normalization_note": note,
                        "is_verified": True,
                        "source_is_live": is_live,
                    }
                )
            )

    if ta_fact is not None and isinstance(ta_fact.value, Decimal) and ta_fact.value > Decimal("0"):
        ta_end = ta_fact.period_end
        ta_ccy = ta_fact.currency
        cash_aligned = (
            cash_fact
            if cash_fact is not None
            and isinstance(cash_fact.value, Decimal)
            and cash_fact.period_end == ta_end
            and cash_fact.currency == ta_ccy
            else None
        )
        ar_aligned = (
            ar_fact
            if ar_fact is not None
            and isinstance(ar_fact.value, Decimal)
            and ar_fact.period_end == ta_end
            and ar_fact.currency == ta_ccy
            else None
        )
        if cash_aligned is not None or ar_aligned is not None:
            cash_val = (
                cash_aligned.value
                if cash_aligned is not None and isinstance(cash_aligned.value, Decimal)
                else Decimal("0")
            )
            cash_concept = (
                (cash_aligned.locator.xbrl_concept or "").split(":")[-1] if cash_aligned is not None else ""
            )
            if cash_concept == "CashCashEquivalentsAndShortTermInvestments":
                sec_val = (
                    nc_pt.val
                    if nc_pt is not None and nc_pt.end == ta_end and nc_ccy == ta_ccy
                    else Decimal("0")
                )
            elif (
                confirmed_fact is not None
                and isinstance(confirmed_fact.value, Decimal)
                and confirmed_fact.period_end == ta_end
                and confirmed_fact.currency == ta_ccy
            ):
                sec_val = confirmed_fact.value
            else:
                sec_val = Decimal("0")
            ar_val = (
                ar_aligned.value
                if ar_aligned is not None and isinstance(ar_aligned.value, Decimal)
                else Decimal("0")
            )
            monetary = cash_val + sec_val + ar_val
            non_monetary = max(Decimal("0"), ta_fact.value - monetary)
            ratio = non_monetary / ta_fact.value
            pct = (ratio * Decimal("100")).quantize(Decimal("0.01"))
            ar_note = f"receivables={ar_val}" if ar_aligned is not None else "receivables=absent"
            derived.append(
                Fact(
                    fact_key="tangible_asset_tradability_verified",
                    value=(ratio >= Decimal("0.30")),
                    original_value=(
                        f"non_monetary_ratio={pct}% "
                        f"(non_monetary={non_monetary}, monetary={monetary}, total_assets={ta_fact.value})"
                    ),
                    currency=None,
                    period_end=ta_end,
                    filed_date=ta_fact.filed_date,
                    known_at=ta_fact.known_at,
                    consolidated=True,
                    normalization_note=(
                        f"Balance-sheet context at {ta_end.isoformat()}: "
                        f"cash={cash_val}, securities={sec_val}, {ar_note}, "
                        f"monetary={monetary}, non_monetary={non_monetary}, "
                        f"total_assets={ta_fact.value} ({pct}% non-monetary). "
                        "Context cue ONLY — filing-note verification required for Clause 3/19."
                    ),
                    parser_version=PARSER_VERSION,
                    locator=ta_fact.locator,
                    snapshot_sha256=snapshot_sha256,
                    is_verified=False,
                    source_is_live=is_live,
                )
            )
    return derived


def extract_facts_from_companyfacts(
    submissions: dict[str, Any],
    companyfacts: dict[str, Any],
    snapshot_sha256: str,
    effective_time: datetime,
    *,
    is_live: bool = False,
) -> list[Fact]:
    """Deterministically normalize SEC Company Facts into typed OpenMizan Facts."""
    cik10 = normalize_cik(str(submissions["cik"]))
    primary_docs = _extract_primary_docs(submissions)
    eff_date = effective_time.date()
    mapping = load_mapping()
    groups: dict[str, dict[str, Any]] = mapping["fact_groups"]
    facts: list[Fact] = []

    facts.extend(
        _extract_debt_sum(
            companyfacts,
            cik10,
            primary_docs,
            snapshot_sha256,
            eff_date,
            is_live=is_live,
        )
    )
    sec_facts, nc_pt = _extract_marketable_securities_sum(
        companyfacts,
        cik10,
        primary_docs,
        snapshot_sha256,
        eff_date,
        is_live=is_live,
    )
    facts.extend(sec_facts)

    for fact_key, spec in groups.items():
        if fact_key in (
            "short_term_debt_components",
            "long_term_debt_components",
            "interest_bearing_deposits_confirmed",
        ):
            continue
        concepts: list[str] = spec["concepts"]
        period_type: str = spec["period_type"]
        overrides: dict[str, str] = spec.get("taxonomy_override", {})
        note: str | None = spec.get("note")

        concept_candidates: list[tuple[int, RawXbrlPoint]] = []
        for idx, concept in enumerate(concepts):
            tax = overrides.get(concept, "us-gaap")
            units = ("shares", "USD") if "shares" in fact_key else ("USD", "USD/shares", "shares")
            pts = _collect_points(companyfacts, tax, concept, eff_date, units)
            if not pts:
                continue
            if period_type == "instant":
                cand = select_latest_instant(pts)
            elif period_type == "duration":
                cand = select_latest_annual_duration(pts)
            else:
                cand = select_latest_instant(pts) or select_latest_annual_duration(pts)
            if cand is not None:
                concept_candidates.append((idx, cand))

        selected = _select_freshest_priority(concept_candidates)
        if selected is None:
            continue

        facts.append(
            _point_to_fact(
                fact_key,
                selected,
                cik10,
                primary_docs,
                snapshot_sha256,
                normalization_note=note,
                is_live=is_live,
            )
        )

        # Surface positive observable interest_income as unverified lower bound (NEVER zero or negative!)
        if fact_key == "interest_income" and selected.val > Decimal("0"):
            partial_proh = _point_to_fact(
                "prohibited_income",
                selected,
                cik10,
                primary_docs,
                snapshot_sha256,
                normalization_note=(
                    f"Observable interest income lower bound ONLY ({selected.concept}={selected.val}); "
                    "non-interest prohibited revenue requires filing-note verification."
                ),
                is_live=is_live,
            ).model_copy(update={"is_verified": False})
            facts.append(partial_proh)

    facts.extend(
        _derive_deposit_upper_bound_and_tradability(
            facts,
            nc_pt,
            snapshot_sha256,
            is_live=is_live,
        )
    )

    # Populate SIC activity cue (NEVER proves compliance alone -> is_verified=False)
    sic_raw = submissions.get("sic")
    if sic_raw:
        sic_code = str(sic_raw).zfill(4)
        sic_dict = load_activity_dictionary().get("sic_cues", {})
        cue = sic_dict.get(sic_code)
        recent = submissions.get("filings", {}).get("recent", {})
        forms: list[str] = recent.get("form", []) or []
        accns: list[str] = recent.get("accessionNumber", []) or []
        dates: list[str] = recent.get("filingDate", []) or []
        periodic_hits: list[tuple[date, str, str]] = []
        allowed_hits: list[tuple[date, str, str]] = []
        fallback_hits: list[tuple[date, str, str]] = []
        for form_v, accn_v, date_v in zip(forms, accns, dates, strict=False):
            if not date_v:
                continue
            parsed_dt = date.fromisoformat(date_v)
            if parsed_dt > eff_date:
                continue
            entry = (parsed_dt, accn_v, form_v)
            if form_v in PERIODIC_FORMS:
                periodic_hits.append(entry)
            elif form_v in ALLOWED_FORMS:
                allowed_hits.append(entry)
            else:
                fallback_hits.append(entry)
        chosen_pool = periodic_hits or allowed_hits or fallback_hits
        if chosen_pool:
            cue_date, cue_accn, cue_form = max(chosen_pool, key=lambda item: (item[0], item[1]))
        else:
            cue_date, cue_accn, cue_form = eff_date, "", "SUBMISSIONS"
        if cue and cue_date <= eff_date:
            facts.append(
                Fact(
                    fact_key="primary_activity_permissible",
                    value=(not bool(cue["prohibited_candidate"])),
                    original_value=f"SIC:{sic_code} ({cue['label_en']})",
                    period_end=cue_date,
                    filed_date=cue_date,
                    known_at=datetime(cue_date.year, cue_date.month, cue_date.day, 21, 0, tzinfo=UTC),
                    normalization_note=(
                        f"Deterministic SIC {sic_code} cue ({cue['label_en']}). "
                        "SIC code alone is NOT proof; human/filing verification required."
                    ),
                    parser_version=PARSER_VERSION,
                    locator=FactLocator(
                        document_url=build_edgar_filing_url(cik10, cue_accn, primary_docs.get(cue_accn))
                        if cue_accn
                        else SEC_SUBMISSIONS_URL.format(cik10=cik10),
                        accession=cue_accn or None,
                        filing_form=cue_form,
                        section=f"SIC {sic_code}",
                    ),
                    snapshot_sha256=snapshot_sha256,
                    is_verified=False,
                    source_is_live=is_live,
                )
            )

    return facts


class SecEdgarAdapter:
    """RegulatorAdapter implementation for U.S. SEC EDGAR."""

    jurisdiction = "US"
    rights = SEC_PUBLIC_DOMAIN_RIGHTS

    def __init__(self, client: SafeHttpClient) -> None:
        self.client = client

    def fetch_submissions(self, entity_id: str) -> tuple[dict[str, Any], SourceSnapshot]:
        cik10 = normalize_cik(entity_id)
        url = SEC_SUBMISSIONS_URL.format(cik10=cik10)
        body, snap = self.client.fetch(url, self.rights)
        return json.loads(body.decode("utf-8")), snap

    def fetch_companyfacts(self, entity_id: str) -> tuple[dict[str, Any], SourceSnapshot]:
        cik10 = normalize_cik(entity_id)
        url = SEC_COMPANYFACTS_URL.format(cik10=cik10)
        body, snap = self.client.fetch(url, self.rights)
        return json.loads(body.decode("utf-8")), snap
