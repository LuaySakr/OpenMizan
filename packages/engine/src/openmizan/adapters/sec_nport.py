"""Safe defusedxml parser for SEC EDGAR Form N-PORT (NPORT-P) filings."""

from __future__ import annotations

import hashlib
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Final
from xml.etree.ElementTree import Element

from defusedxml import ElementTree as DefusedET

from openmizan.models.instruments import NportBorrower, NportFilingSummary, NportHolding

NPORT_NS: Final = "http://www.sec.gov/edgar/nport"
MAX_NPORT_BYTES: Final = 25 * 1024 * 1024
DERIVATIVE_ASSET_CATS: Final = frozenset({"DE", "SW", "OP", "FU", "FW", "DER"})


def _tag(local: str) -> str:
    return f"{{{NPORT_NS}}}{local}"


def _text(parent: Element | None, path: str) -> str | None:
    if parent is None:
        return None
    parts = path.split("/")
    node: Element | None = parent
    for p in parts:
        if node is None:
            return None
        node = node.find(_tag(p))
    if node is None or node.text is None:
        return None
    val = node.text.strip()
    return val or None


def _dec(raw: str | None, default: Decimal = Decimal("0")) -> Decimal:
    if raw is None:
        return default
    try:
        return Decimal(raw)
    except InvalidOperation:
        return default


def parse_nport_xml(
    xml_bytes: bytes,
    *,
    source_url: str,
    accession: str | None = None,
    is_truncated_fixture: bool = False,
) -> NportFilingSummary:
    """Safely parse Form N-PORT XML with defusedxml and strict byte cap."""
    if len(xml_bytes) > MAX_NPORT_BYTES:
        raise ValueError(f"N-PORT XML exceeded max byte limit ({MAX_NPORT_BYTES}).")

    sha = hashlib.sha256(xml_bytes).hexdigest()
    root = DefusedET.fromstring(xml_bytes)
    form_data = root.find(_tag("formData"))
    gen_info = form_data.find(_tag("genInfo")) if form_data is not None else None
    fund_info = form_data.find(_tag("fundInfo")) if form_data is not None else None
    header = root.find(_tag("headerData"))

    reg_name = _text(gen_info, "regName") or "UNKNOWN"
    reg_cik = (_text(gen_info, "regCik") or "0000000000").zfill(10)
    series_name = _text(gen_info, "seriesName") or reg_name
    series_id = _text(gen_info, "seriesId") or "S000000000"
    rep_date_raw = _text(gen_info, "repPdDate")
    if rep_date_raw is None:
        raise ValueError("N-PORT filing missing required genInfo/repPdDate.")

    from datetime import date

    rep_date = date.fromisoformat(rep_date_raw)
    class_ids: list[str] = []
    if header is not None:
        sci = header.find(_tag("filerInfo"))
        if sci is not None:
            sc_block = sci.find(_tag("seriesClassInfo"))
            if sc_block is not None:
                for el in sc_block.findall(_tag("classId")):
                    if el.text and el.text.strip():
                        class_ids.append(el.text.strip())

    borrowing_tags = (
        "amtPayOneYrBanksBorr",
        "amtPayOneYrCtrldComp",
        "amtPayOneYrOthAffil",
        "amtPayOneYrOther",
        "amtPayAftOneYrBanksBorr",
        "amtPayAftOneYrCtrldComp",
        "amtPayAftOneYrOthAffil",
        "amtPayAftOneYrOther",
    )
    total_borrowings = sum((_dec(_text(fund_info, t)) for t in borrowing_tags), Decimal("0"))

    borrowers: list[NportBorrower] = []
    if fund_info is not None:
        b_container = fund_info.find(_tag("borrowers"))
        if b_container is not None:
            for b_el in b_container.findall(_tag("borrower")):
                borrowers.append(
                    NportBorrower(
                        name=b_el.attrib.get("name", "UNKNOWN"),
                        lei=b_el.attrib.get("lei"),
                        aggregate_value=_dec(b_el.attrib.get("aggrVal")),
                    )
                )

    aggregate_lent = sum((b.aggregate_value for b in borrowers), Decimal("0"))

    holdings: list[NportHolding] = []
    inv_container = form_data.find(_tag("invstOrSecs")) if form_data is not None else None
    if inv_container is not None:
        for inv in inv_container.findall(_tag("invstOrSec")):
            name = _text(inv, "name") or "UNKNOWN"
            title = _text(inv, "title") or name
            cusip = _text(inv, "cusip")
            lei = _text(inv, "lei")
            isin: str | None = None
            identifiers = inv.find(_tag("identifiers"))
            if identifiers is not None:
                isin_el = identifiers.find(_tag("isin"))
                if isin_el is not None:
                    isin = isin_el.attrib.get("value")
            val_usd = _dec(_text(inv, "valUSD"))
            pct_val = _dec(_text(inv, "pctVal"))
            payoff = _text(inv, "payoffProfile")
            asset_cat = _text(inv, "assetCat")
            issuer_cat = _text(inv, "issuerCat")
            is_restricted = (_text(inv, "isRestrictedSec") or "N").upper() == "Y"
            has_deriv_el = inv.find(_tag("derivativeInfo")) is not None
            is_deriv = has_deriv_el or (asset_cat is not None and asset_cat.upper() in DERIVATIVE_ASSET_CATS)
            is_short = (payoff is not None and payoff.lower() == "short") or val_usd < Decimal("0")

            sec_lend = inv.find(_tag("securityLending"))
            is_loan = (_text(sec_lend, "isLoanByFund") or "N").upper() == "Y"
            has_cash_collat = (_text(sec_lend, "isCashCollateral") or "N").upper() == "Y"
            # Check attribute variant used by SEC schema
            if sec_lend is not None:
                loan_el = sec_lend.find(_tag("loanByFundCondition"))
                if loan_el is not None and loan_el.attrib.get("isLoanByFund", "N").upper() == "Y":
                    is_loan = True
                cc_el = sec_lend.find(_tag("cashCollateralCondition"))
                if cc_el is not None and cc_el.attrib.get("isCashCollateral", "N").upper() == "Y":
                    has_cash_collat = True

            holdings.append(
                NportHolding(
                    name=name,
                    title=title,
                    cusip=cusip,
                    isin=isin,
                    lei=lei,
                    val_usd=val_usd,
                    pct_val=pct_val,
                    payoff_profile=payoff,
                    asset_cat=asset_cat,
                    issuer_cat=issuer_cat,
                    is_restricted=is_restricted,
                    is_derivative=is_deriv,
                    is_short=is_short,
                    is_loan_by_fund=is_loan,
                    has_cash_collateral=has_cash_collat,
                )
            )

    return NportFilingSummary(
        fund_id=f"us-nport:{reg_cik}:{series_id}",
        reg_name=reg_name,
        reg_cik=reg_cik,
        series_name=series_name,
        series_id=series_id,
        class_ids=tuple(class_ids),
        report_period_date=rep_date,
        total_assets=_dec(_text(fund_info, "totAssets")),
        total_liabilities=_dec(_text(fund_info, "totLiabs")),
        net_assets=_dec(_text(fund_info, "netAssets")),
        total_borrowings=total_borrowings,
        cash_not_reported_in_c_or_d=_dec(_text(fund_info, "cshNotRptdInCorD")),
        borrowers=tuple(borrowers),
        aggregate_lent_value=aggregate_lent,
        holdings=tuple(holdings),
        source_url=source_url,
        accession=accession,
        snapshot_sha256=sha,
        is_truncated_fixture=is_truncated_fixture,
    )


def load_nport_file(
    path: Path,
    *,
    source_url: str,
    accession: str | None = None,
    is_truncated_fixture: bool = False,
) -> NportFilingSummary:
    return parse_nport_xml(
        path.read_bytes(),
        source_url=source_url,
        accession=accession,
        is_truncated_fixture=is_truncated_fixture,
    )
