"""Tests for accounting normalization: YTD->discrete quarters, amendments, dedup, lower-bound guards."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from openmizan.adapters import RightsGatedMarketDataAdapter, derive_discrete_quarters
from openmizan.adapters.sec_edgar import RawXbrlPoint, extract_facts_from_companyfacts
from openmizan.models import CheckStatus, Fact, FactLocator, SecurityIdentity, VerdictStatus
from openmizan.rules import evaluate_aaoifi_ss21


def _pt(
    val: str,
    start: date | None,
    end: date,
    filed: date,
    accn: str,
    form: str = "10-Q",
    fp: str = "Q1",
) -> RawXbrlPoint:
    return RawXbrlPoint(
        taxonomy="us-gaap",
        concept="Revenues",
        unit="USD",
        val=Decimal(val),
        start=start,
        end=end,
        filed=filed,
        accn=accn,
        form=form,
        fy=2026,
        fp=fp,
        frame=None,
    )


def test_derive_discrete_quarters_from_ytd() -> None:
    pts = [
        _pt("100", date(2026, 1, 1), date(2026, 3, 31), date(2026, 5, 1), "0001-26-01", "10-Q", "Q1"),
        _pt("230", date(2026, 1, 1), date(2026, 6, 30), date(2026, 8, 1), "0001-26-02", "10-Q", "Q2"),
        _pt("390", date(2026, 1, 1), date(2026, 9, 30), date(2026, 11, 1), "0001-26-03", "10-Q", "Q3"),
        _pt("600", date(2026, 1, 1), date(2026, 12, 31), date(2027, 2, 15), "0001-27-01", "10-K", "FY"),
    ]
    discrete = derive_discrete_quarters(pts)
    assert [(p.fp, p.val) for p in discrete] == [
        ("Q1", Decimal("100")),
        ("Q2", Decimal("130")),
        ("Q3", Decimal("160")),
        ("Q4", Decimal("210")),
    ]


def test_liabilities_not_debt_and_cash_not_deposits_and_amendment_supersedes() -> None:
    sub = {
        "cik": "0000123456",
        "name": "Norm Test Inc.",
        "tickers": ["NRM"],
        "exchanges": ["NYSE"],
        "sic": "3571",
        "filings": {
            "recent": {
                "accessionNumber": ["000123456-26-000001", "000123456-26-000002"],
                "primaryDocument": ["orig10k.htm", "amend10ka.htm"],
                "form": ["10-K", "10-K/A"],
                "filingDate": ["2026-02-20", "2026-03-10"],
            }
        },
    }
    cf = {
        "cik": 123456,
        "entityName": "Norm Test Inc.",
        "facts": {
            "us-gaap": {
                "Liabilities": {
                    "units": {
                        "USD": [
                            {
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "000123456-26-000001",
                                "form": "10-K",
                                "val": 999_000_000,
                            }
                        ]
                    }
                },
                "CashAndCashEquivalentsAtCarryingValue": {
                    "units": {
                        "USD": [
                            {
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "000123456-26-000001",
                                "form": "10-K",
                                "val": 500_000_000,
                            }
                        ]
                    }
                },
                "LongTermDebtNoncurrent": {
                    "units": {
                        "USD": [
                            {
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "000123456-26-000001",
                                "form": "10-K",
                                "val": 100_000_000,
                            },
                            {
                                "end": "2025-12-31",
                                "filed": "2026-02-20",
                                "accn": "000123456-26-000001",
                                "form": "10-K",
                                "val": 100_000_000,
                            },
                            {
                                "end": "2025-12-31",
                                "filed": "2026-03-10",
                                "accn": "000123456-26-000002",
                                "form": "10-K/A",
                                "val": 120_000_000,
                            },
                        ]
                    }
                },
            }
        },
    }
    # Before amendment: sees 100M debt; no deposits; no prohibited_income
    facts_before = extract_facts_from_companyfacts(sub, cf, "a" * 64, datetime(2026, 3, 1, tzinfo=UTC))
    by_key_before = {f.fact_key: f for f in facts_before}
    assert by_key_before["interest_bearing_debt"].value == Decimal("100000000")
    assert "interest_bearing_deposits" not in by_key_before
    assert "prohibited_income" not in by_key_before

    # After amendment: supersedes to 120M debt (never 999M total liabilities!)
    facts_after = extract_facts_from_companyfacts(sub, cf, "a" * 64, datetime(2026, 3, 15, tzinfo=UTC))
    by_key_after = {f.fact_key: f for f in facts_after}
    assert by_key_after["interest_bearing_debt"].value == Decimal("120000000")
    assert by_key_after["total_liabilities"].value == Decimal("999000000")


def test_lower_bound_partial_numerator_fails_when_exceeding_cap_and_is_insufficient_when_under() -> None:
    ident = SecurityIdentity(
        issuer_id="us-cik:0000123456",
        instrument_id="us-eq:0000123456:LB",
        listing_id="us-lst:XNYS:LB",
        cik="0000123456",
        name_en="Lower Bound Co",
        mic="XNYS",
        exchange_name="NYSE",
        currency="USD",
        timezone="America/New_York",
    )
    loc = FactLocator(document_url="https://example.invalid/10k.htm")
    eff = datetime(2026, 6, 15, tzinfo=UTC)

    def _f(key: str, val: Decimal, verified: bool) -> Fact:
        return Fact(
            fact_key=key,
            value=val,
            currency="USD",
            period_end=date(2026, 3, 31),
            filed_date=date(2026, 5, 1),
            known_at=eff,
            parser_version="1.0.0",
            locator=loc,
            snapshot_sha256="f" * 64,
            is_verified=verified,
        )

    # Lower bound > 30% -> mathematically proven FAIL
    r_fail = evaluate_aaoifi_ss21(
        ident,
        [_f("interest_bearing_deposits", Decimal("350"), False), _f("market_cap", Decimal("1000"), True)],
        eff,
    )
    dep_fail = next(c for c in r_fail.checks if c.check_id == "ss21_3_4_3_interest_bearing_deposits")
    assert dep_fail.status == CheckStatus.FAIL
    assert dep_fail.reason_codes == ("lower_bound_threshold_exceeded",)
    assert r_fail.verdict == VerdictStatus.FAIL

    # Lower bound <= 30% -> cannot PASS because unobserved bank cash split could push it over
    r_unk = evaluate_aaoifi_ss21(
        ident,
        [_f("interest_bearing_deposits", Decimal("100"), False), _f("market_cap", Decimal("1000"), True)],
        eff,
    )
    dep_unk = next(c for c in r_unk.checks if c.check_id == "ss21_3_4_3_interest_bearing_deposits")
    assert dep_unk.status == CheckStatus.INSUFFICIENT_DATA
    assert dep_unk.reason_codes == ("unverified_partial_numerator",)


def test_rights_gated_market_data_adapter_blocks_unlicensed_fetch() -> None:
    adapter = RightsGatedMarketDataAdapter("ExamplePaidVendor", redistribution_license_verified=False)
    with pytest.raises(PermissionError, match="redistribution license not verified"):
        adapter.get_price("us-eq:0000320193:AAPL", date(2026, 12, 19))


def test_freshest_period_beats_retired_higher_priority_concept_and_skips_negative_interest_expense() -> None:
    sub = {
        "cik": "0001045810",
        "name": "Freshness Test Corp",
        "tickers": ["FRSH"],
        "exchanges": ["NASDAQ"],
        "sic": "3674",
        "filings": {
            "recent": {
                "accessionNumber": ["0001045810-26-000001"],
                "primaryDocument": ["frsh-10k.htm"],
                "form": ["10-K"],
                "filingDate": ["2026-02-25"],
            }
        },
    }
    cf = {
        "cik": 1045810,
        "entityName": "Freshness Test Corp",
        "facts": {
            "us-gaap": {
                # Higher-priority concept retired in FY2022
                "RevenueFromContractWithCustomerExcludingAssessedTax": {
                    "units": {
                        "USD": [
                            {
                                "start": "2021-01-25",
                                "end": "2022-01-30",
                                "filed": "2022-03-18",
                                "accn": "0001045810-22-000001",
                                "form": "10-K",
                                "val": 26_914_000_000,
                            }
                        ]
                    }
                },
                # Lower-priority concept active in FY2026
                "Revenues": {
                    "units": {
                        "USD": [
                            {
                                "start": "2025-01-27",
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": 215_938_000_000,
                            }
                        ]
                    }
                },
                # Negative net interest expense must NEVER emit prohibited_income <= 0
                "InterestIncomeExpenseNet": {
                    "units": {
                        "USD": [
                            {
                                "start": "2025-01-27",
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": -500_000_000,
                            }
                        ]
                    }
                },
                # Combined cash + ST investments must not double-count current marketable securities
                "CashCashEquivalentsAndShortTermInvestments": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": 40_000_000_000,
                            }
                        ]
                    }
                },
                "MarketableSecuritiesCurrent": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": 30_000_000_000,
                            }
                        ]
                    }
                },
                "MarketableSecuritiesNoncurrent": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": 5_000_000_000,
                            }
                        ]
                    }
                },
                "Assets": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": 100_000_000_000,
                            }
                        ]
                    }
                },
                "AccountsReceivableNetCurrent": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-01-25",
                                "filed": "2026-02-25",
                                "accn": "0001045810-26-000001",
                                "form": "10-K",
                                "val": 20_000_000_000,
                            }
                        ]
                    }
                },
            }
        },
    }
    facts = extract_facts_from_companyfacts(sub, cf, "c" * 64, datetime(2026, 6, 1, tzinfo=UTC))
    by_key = {f.fact_key: f for f in facts}
    assert by_key["total_income"].value == Decimal("215938000000")
    assert by_key["total_income"].locator.xbrl_concept == "us-gaap:Revenues"
    assert by_key["interest_income"].value == Decimal("-500000000")
    assert "prohibited_income" not in by_key
    # 40B combined + 5B noncurrent = 45B (30B current NOT double-counted!)
    assert by_key["interest_bearing_deposits_upper_bound"].value == Decimal("45000000000")
    assert by_key["interest_bearing_deposits_upper_bound"].is_verified is True
    # Clause 3/19 context: monetary = 40B + 5B + 20B = 65B, non-monetary = 35B (35% >= 30%), still unverified
    trad = by_key["tangible_asset_tradability_verified"]
    assert trad.value is True
    assert trad.is_verified is False
    assert "35.00%" in (trad.original_value or "")
    # SIC 3674 semiconductor cue emitted as unverified
    assert by_key["primary_activity_permissible"].value is True
    assert by_key["primary_activity_permissible"].is_verified is False


def test_debt_securities_current_beats_stale_marketable_securities_and_sic_ignores_form_4() -> None:
    sub = {
        "cik": "0001045810",
        "name": "Securities Shift Corp",
        "tickers": ["SHFT"],
        "exchanges": ["NASDAQ"],
        "sic": "3674",
        "filings": {
            "recent": {
                "accessionNumber": ["0001045810-26-000099", "0001045810-26-000010"],
                "primaryDocument": ["form4.xml", "shft-10q.htm"],
                "form": ["4", "10-Q"],
                "filingDate": ["2026-12-17", "2026-12-09"],
            }
        },
    }
    cf = {
        "cik": 1045810,
        "entityName": "Securities Shift Corp",
        "facts": {
            "us-gaap": {
                "CashAndCashEquivalentsAtCarryingValue": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-10-25",
                                "filed": "2026-12-09",
                                "accn": "0001045810-26-000010",
                                "form": "10-Q",
                                "val": 29_089_000_000,
                            }
                        ]
                    }
                },
                # Retired prior-year concept must lose to fresher DebtSecuritiesCurrent
                "MarketableSecuritiesCurrent": {
                    "units": {
                        "USD": [
                            {
                                "end": "2025-10-26",
                                "filed": "2025-11-19",
                                "accn": "0001045810-25-000005",
                                "form": "10-Q",
                                "val": 49_122_000_000,
                            }
                        ]
                    }
                },
                "DebtSecuritiesCurrent": {
                    "units": {
                        "USD": [
                            {
                                "end": "2026-10-25",
                                "filed": "2026-12-09",
                                "accn": "0001045810-26-000010",
                                "form": "10-Q",
                                "val": 24_423_000_000,
                            }
                        ]
                    }
                },
            }
        },
    }
    facts = extract_facts_from_companyfacts(sub, cf, "d" * 64, datetime(2026, 12, 20, tzinfo=UTC))
    by_key = {f.fact_key: f for f in facts}
    assert by_key["interest_bearing_deposits_confirmed"].value == Decimal("24423000000")
    assert by_key["interest_bearing_deposits_confirmed"].period_end == date(2026, 10, 25)
    assert by_key["interest_bearing_deposits_upper_bound"].value == Decimal("53512000000")
    assert by_key["interest_bearing_deposits_upper_bound"].is_verified is True
    sic_fact = by_key["primary_activity_permissible"]
    assert sic_fact.locator.filing_form == "10-Q"
    assert sic_fact.filed_date == date(2026, 12, 9)
