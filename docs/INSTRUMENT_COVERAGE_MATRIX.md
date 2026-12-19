# Instrument Coverage Matrix

Every listed exchange-traded instrument family in OpenMizan has an explicit entry below. **A registry entry is never a completed evaluator.** Contract and structure checks always execute before issuer financial ratio screening.

| Family | Evaluator Status | Authoritative Standard / Rule | Structural / Contract Check | Missing Evidence / Methodology (if open) |
| --- | --- | --- | --- | --- |
| `COMMON_EQUITY` | `IMPLEMENTED` | AAOIFI SS 21 (`3/4/1`–`3/4/6`, `3/19`) | Share class ordinary check, then SS 21 rules | Charter (`3/4/1b`) & tradability (`3/19`) remain `PARTIAL` pending automated filing-exhibit review |
| `PREFERRED_SHARE` | `IMPLEMENTED` | AAOIFI SS 21 Clause `2/6` | Fixed dividend / liquidation preference -> structural `FAIL` | — |
| `CONVENTIONAL_BOND` | `IMPLEMENTED` | AAOIFI SS 21 Section `4` (`4/1`) | Interest-bearing debt obligation -> structural `FAIL` | — |
| `ADR` | `IMPLEMENTED` | AAOIFI SS 21 + depositary linkage | Requires linked underlying issuer, share class, depositary ratio & FX check before ratios | Live depositary fee/custody agreement parser remains manual/evidence-supplied |
| `REIT` | `IMPLEMENTED` | AAOIFI SS 21 real-estate equity rules | Property-operating primary activity + non-compliant tenant/interest income & debt/deposit ratios | Automated tenant-mix breakdown from 10-K remains `PENDING_REVIEW` |
| `ETF` | `IMPLEMENTED` | SS 21 principles + Form `NPORT-P` | Mandate, leverage, lending, derivatives, shorts, cycle detection, un-normalized residual | Prospectus mandate verification requires reviewed evidence |
| `MUTUAL_FUND` | `IMPLEMENTED` | SS 21 principles + Form `NPORT-P` | Same structural-first fund evaluator | Same |
| `CLOSED_END_FUND` | `IMPLEMENTED` | SS 21 principles + Form `NPORT-P` | Same structural-first fund evaluator (explicitly catches debt/preferred leverage) | Same |
| `LEVERAGED_INVERSE_ETF` | `IMPLEMENTED` | SS 21 / SS 20 structural check | Embedded leverage, swaps, or shorting -> structural `FAIL` | — |
| `ETN` | `IMPLEMENTED` | AAOIFI SS 21 Section `4` | Unsecured debt note obligation of issuing bank -> structural `FAIL` | — |
| `OPTION` | `IMPLEMENTED` | AAOIFI SS 20 / SS 21 | Conventional derivative contract -> structural `FAIL` | — |
| `FUTURE` | `IMPLEMENTED` | AAOIFI SS 20 / SS 21 | Conventional standardized futures contract -> structural `FAIL` | — |
| `UNIT` | `IMPLEMENTED` | Composite decomposition | Decomposes unit into equity + warrant/right components; never passes while any component fails/is unsupported | Component warrant/right rules stay open |
| `WARRANT` | `UNSUPPORTED` | Open task | Explicitly returns `UNSUPPORTED` | Requires authoritative Shariah methodology review & prospectus terms for standalone traded warrants |
| `RIGHT` | `UNSUPPORTED` | Open task | Explicitly returns `UNSUPPORTED` | Requires authoritative Shariah review of tradable subscription rights & offering document ingestion |
| `SUKUK` | `UNSUPPORTED` | AAOIFI SS 17 / SS 62 (pending) | Explicitly returns `UNSUPPORTED` | Requires Shariah board certificate, asset-backing structure, and prospectus ingestion not yet implemented |
| `OTHER_EXCHANGE_TRADED` | `UNSUPPORTED` | Open task | Explicitly returns `UNSUPPORTED` | Instrument structure not yet classified into a supported family |
