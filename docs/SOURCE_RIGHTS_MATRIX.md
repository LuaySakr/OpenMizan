# Source Rights Matrix

Every external provider and dataset used or planned in OpenMizan is cataloged below before adapter implementation. Public visibility alone does **not** grant redistribution rights.

| Provider | Dataset / Fields | Legal Basis / License | Delay | Attribution Required | Retention Permitted | Public Redistribution Allowed | Operational Policy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| U.S. SEC EDGAR | `data.sec.gov/submissions/CIK*.json` | U.S. Government Work (17 U.S.C. § 105, Public Domain) | Filing publication | Recommended (SEC EDGAR link + accession) | Yes (immutable snapshots) | Yes | Descriptive `User-Agent`, global rate limit (`<= 5 req/s`, SEC ceiling 10 req/s), SHA-256 hash |
| U.S. SEC EDGAR | `data.sec.gov/api/xbrl/companyfacts/CIK*.json` | U.S. Government Work (Public Domain) | Filing publication | Recommended (deep link + XBRL concept/context) | Yes | Yes | Same fair-access limits |
| U.S. SEC EDGAR | `www.sec.gov/files/company_tickers_exchange.json` & `company_tickers_mf.json` | U.S. Government Work (Public Domain) | Periodic SEC refresh | Recommended | Yes | Yes | Primary public universe baseline |
| U.S. SEC EDGAR | Form `NPORT-P` XML & 10-K/10-Q/8-K/20-F/6-K filings | U.S. Government Work (Public Domain) | Regulatory filing lag | Recommended (deep link + accession) | Yes | Yes | Safe XML (`defusedxml`) / HTML parsing with byte cap |
| Federal Reserve Board | H.10 Foreign Exchange Rates | U.S. Government Work (Public Domain) | Weekly/daily H.10 release | Customary citation | Yes | Yes | Official USD FX reference source |
| European Central Bank (ECB) | `eurofxref` daily/historical XML/CSV | ESCB Policy of Free Access and Free Reuse | Daily ~16:00 CET | **Mandatory**: `"Source: ECB statistics"` | Yes | Yes (must remain unmodified) | Informational only; do not alter raw published rates |
| Nasdaq Trader | `nasdaqlisted.txt`, `otherlisted.txt` | Proprietary Nasdaq Symbol Directory terms | Daily | N/A | Internal cache only | **No** (without Nasdaq license) | `INTERNAL_RECONCILIATION_ONLY` — never republish raw file or fields without license |
| Exchange-listed Market Prices (US EOD) | Closing price, OHLCV, splits | Exchange/vendor proprietary redistribution terms | EOD / delayed | Vendor-specific | License-dependent | **No free public-redistribution feed verified** | Use `ManualPriceAdapter` (visibly labeled local dated input) and `RightsGatedMarketDataAdapter` pending commercial license (e.g., Tiingo, Polygon.io, EODHD) |
| User Local Input | Dated manual share price | User-supplied locally | User-specified date | Mandatory label: `"User-supplied local dated price"` | Local browser/CLI session only | N/A (not republished as live) | Never labeled as live market data |
| AAOIFI | Shariah Standard No. 21 (`estandards.aaoifi.com`) | Copyrighted standard publication | Edition release | Mandatory standard/clause reference | Reference links & original summaries only | **Do not redistribute verbatim standard text** | Maintain original clause-to-code-to-test matrix and link to primary AAOIFI page |
| UK LSE / IFRS (Demo Fixture) | Synthetic/fixture GBP issuer contract test | Project-authored test fixture | N/A | Marked `DEMONSTRATION_FIXTURE_ONLY` | Yes | Yes | Demonstrates non-US adapter extensibility; no live UK coverage claimed |

## Verification Dates

- SEC EDGAR Fair Access & APIs verified via `sec.gov` documentation on `2026-12-19`.
- Nasdaq Trader directory redistribution restriction verified on `2026-12-19`.
- Federal Reserve H.10 and ECB `eurofxref` reuse terms verified on `2026-12-19`.
- Free redistributable US EOD price feed gap verified on `2026-12-19`.
