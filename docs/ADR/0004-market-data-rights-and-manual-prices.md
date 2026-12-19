# ADR 0004: Market Data Rights and Dated Manual Price Support

- **Status**: Accepted
- **Date**: 2026-12-19

## Context

Publicly visible web data does not grant redistribution rights. OpenMizan must never violate exchange or vendor redistribution terms while remaining free to visitors with no required API keys or accounts.

## Decision

1. Use verified public-domain or explicitly free-reuse official sources first:
   - SEC EDGAR APIs & filings (U.S. Government work, 17 U.S.C. § 105, fair access `User-Agent`, rate limited `<= 5 req/s`).
   - Federal Reserve H.10 FX rates (U.S. Government work).
   - ECB `eurofxref` FX rates (ESCB Free Access & Free Reuse, unmodified, with mandatory attribution `"Source: ECB statistics"`).
2. Classify Nasdaq Trader symbol directories (`nasdaqlisted.txt`, `otherlisted.txt`) as `INTERNAL_RECONCILIATION_ONLY` because Nasdaq terms restrict external/commercial redistribution without a license.
3. Because no free US EOD equity price feed with public redistribution rights has been verified:
   - Ship `ManualPriceAdapter` allowing visitors and local runs to supply a dated local price, visibly labeled `"User-supplied local dated price — not a live market feed"`.
   - Ship `RightsGatedMarketDataAdapter` preventing live fetches from commercial feeds unless an explicit redistribution license flag is confirmed.
   - Track price-dependent coverage separately from filing coverage.
   - Never present fixture/sample prices as live prices.

## Consequences

- Zero redistribution-rights violations.
- Full screening, fundamentals, and valuation verification remain usable locally and in CI while awaiting an owner-licensed market data feed.
