import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";

const MOCK_INDEX = {
  schema_version: "1.0.0",
  generated_at: "2026-12-19T00:00:00+00:00",
  items: [
    {
      slug: "us-eq_0000320193_AAPL",
      instrument_id: "us-eq:0000320193:AAPL",
      permanent_report_id: "us-eq:0000320193:AAPL-2026-12-19-abcdef123456",
      permanent_url_path: "/reports/1.0.0/aaoifi-ss21-2026.1/us-eq:0000320193:AAPL/2026-12-19/abcdef123456",
      symbol: "AAPL",
      name_en: "Apple Inc.",
      name_ar: null,
      mic: "XNAS",
      exchange_name: "Nasdaq",
      is_otc: false,
      instrument_family: "COMMON_EQUITY",
      verdict: "PENDING_REVIEW",
      data_origin: "REAL_SEC_EDGAR_SNAPSHOT",
      effective_time: "2026-12-19T00:00:00+00:00",
      price_dependent_checks_resolved: false,
      verified_mandatory_checks: 0,
      total_mandatory_checks: 6,
    },
  ],
};

const MOCK_REPORT = {
  permanent_report_id: "us-eq:0000320193:AAPL-2026-12-19-abcdef123456",
  permanent_url_path: "/reports/1.0.0/aaoifi-ss21-2026.1/us-eq:0000320193:AAPL/2026-12-19/abcdef123456",
  data_origin: "REAL_SEC_EDGAR_SNAPSHOT",
  schema_version: "1.0.0",
  rule_version: "aaoifi-ss21-2026.1",
  data_version: "2026.12",
  parser_version: "1.0.0",
  app_version: "0.1.0-dev",
  ruleset_id: "aaoifi-ss21",
  standard_name: { en: "AAOIFI SS 21", ar: "المعيار الشرعي ٢١" },
  standard_source_url: "https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds",
  disclaimer: { en: "Not a fatwa.", ar: "ليس فتوى." },
  effective_time: "2026-12-19T00:00:00+00:00",
  identity: {
    issuer_id: "us-cik:0000320193",
    instrument_id: "us-eq:0000320193:AAPL",
    listing_id: "us-lst:XNAS:AAPL",
    cik: "0000320193",
    name_en: "Apple Inc.",
    mic: "XNAS",
    exchange_name: "Nasdaq",
    is_otc: false,
    currency: "USD",
    instrument_family: "COMMON_EQUITY",
    sic_code: "3571",
    sic_description: "Electronic Computers",
    country_of_incorporation: "CA",
    fiscal_year_end: "09-25",
    sec_filings_url: "https://www.sec.gov/edgar/browse/?CIK=0000320193",
    latest_annual_filing_url: "https://www.sec.gov/Archives/edgar/data/320193/test/aapl-10k.htm",
    latest_annual_filing_date: "2026-11-03",
    symbols: [{ symbol: "AAPL", mic: "XNAS", effective_from: "2024-01-01" }],
  },
  verdict: "PENDING_REVIEW",
  verdict_reasons: ["missing_required_fact"],
  coverage: {
    verified_mandatory_checks: 0,
    total_mandatory_checks: 6,
    applicable_checks: 6,
    not_applicable_checks: 0,
    unresolved_checks: 3,
    stale_checks: 0,
    pending_review_checks: 3,
    unsupported_checks: 0,
    price_dependent_checks_resolved: false,
  },
  checks: [
    {
      check_id: "ss21_3_4_2_interest_bearing_debt",
      clause_id: "3/4/2",
      title: { en: "Interest-Bearing Borrowing Ratio", ar: "نسبة الاقتراض بالفائدة" },
      status: "INSUFFICIENT_DATA",
      mandatory: true,
      implementation_status: "IMPLEMENTED",
      plain_rationale: { en: "Missing market cap.", ar: "القيمة السوقية مفقودة." },
      actual_inputs: { interest_bearing_debt: "81567000000 USD" },
      symbolic_formula: "interest_bearing_debt / market_cap <= 0.30",
      substituted_formula: "missing(market_cap)",
      operator: "RATIO_LTE",
      threshold_display: "30.00%",
      standard_name: { en: "AAOIFI SS 21", ar: "المعيار الشرعي ٢١" },
      clause_url: "https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds",
      evidence_links: [
        {
          fact_key: "interest_bearing_debt",
          display_value: "81567000000",
          currency: "USD",
          period_end: "2026-09-26",
          filed_date: "2026-11-03",
          locator: {
            document_url: "https://www.sec.gov/Archives/edgar/data/320193/test/aapl.htm",
            accession: "0000320193-26-000100",
            filing_form: "10-K",
            section: "Consolidated Balance Sheets",
            xbrl_concept: "us-gaap:LongTermDebtNoncurrent",
            xbrl_context: "CY2026Q3I",
          },
          detail_note: {
            en: "Explicit interest-bearing debt components excluding total liabilities.",
            ar: "مكونات الدين الصريح بالفائدة باستثناء إجمالي الالتزامات.",
          },
          is_verified: true,
          snapshot_sha256: "a".repeat(64),
          source_is_live: false,
        },
      ],
      effective_time: "2026-12-19T00:00:00+00:00",
      assumptions: { en: "No rolling average.", ar: "دون متوسط متحرك." },
      unresolved_facts: ["market_cap"],
      reason_codes: ["missing_required_fact"],
    },
  ],
  local_preview_inputs: {
    total_shares_outstanding: "14532182000",
    interest_bearing_debt: "81567000000",
    interest_bearing_deposits_lower_bound: "100630000000",
    total_liabilities_context: "292455000000",
    cash_unverified_split_context: "36305000000",
    total_income: "478834000000",
    currency: "USD",
  },
};

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url.includes("index.json")) {
        return { ok: true, json: async () => MOCK_INDEX };
      }
      return { ok: true, json: async () => MOCK_REPORT };
    }),
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("OpenMizan App", () => {
  it("hides donation link when unset and renders minimal search home", async () => {
    render(<App donationUrl="" />);
    await waitFor(() => expect(screen.getByText("AAPL")).toBeInTheDocument());
    expect(screen.queryByTestId("donation-link")).not.toBeInTheDocument();
    expect(screen.getByRole("searchbox")).toBeInTheDocument();
  });

  it("shows discreet donation link when configured", async () => {
    render(<App donationUrl="https://example.org/donate" />);
    await waitFor(() => expect(screen.getByTestId("donation-link")).toBeInTheDocument());
  });

  it("switches to Arabic RTL without altering verdict and expands evidence", async () => {
    const user = userEvent.setup();
    render(<App />);
    await waitFor(() => expect(screen.getByText("AAPL")).toBeInTheDocument());
    await user.click(screen.getByText("AAPL"));
    await waitFor(() => expect(screen.getByText("Interest-Bearing Borrowing Ratio")).toBeInTheDocument());
    expect(screen.getByTestId("issuer-profile-meta")).toHaveTextContent("3571");
    expect(screen.getByTestId("issuer-profile-meta")).toHaveTextContent("Electronic Computers");
    expect(screen.getByTestId("check-stock-summary")).toHaveTextContent("81.57B USD");
    await user.click(screen.getByTestId("toggle-all-evidence-btn"));
    expect(screen.getByTestId("evidence-match-list")).toHaveTextContent("us-gaap:LongTermDebtNoncurrent");
    expect(screen.getByTestId("evidence-match-list")).toHaveTextContent("Consolidated Balance Sheets");
    expect(screen.getByTestId("evidence-match-list")).toHaveTextContent(
      "Explicit interest-bearing debt components excluding total liabilities.",
    );
    expect(screen.getByText("interest_bearing_debt / market_cap <= 0.30")).toBeInTheDocument();
    expect(screen.getByText("0000320193-26-000100")).toBeInTheDocument();

    // Switch to Arabic RTL — verify verdict attribute stays strictly identical
    await user.click(screen.getByTestId("lang-switch"));
    expect(document.documentElement.dir).toBe("rtl");
    expect(screen.getByText("نسبة الاقتراض بالفائدة")).toBeInTheDocument();
    expect(screen.getByTestId("evidence-match-list")).toHaveTextContent(
      "مكونات الدين الصريح بالفائدة باستثناء إجمالي الالتزامات.",
    );
    const badges = screen.getAllByText("بانتظار المراجعة");
    expect(badges.length).toBeGreaterThan(0);
    expect(badges[0].parentElement).toHaveAttribute("data-status", "PENDING_REVIEW");
  });

  it("supports live on-demand US stock search and lookup when API is online", async () => {
    window.history.pushState({}, "", "/");
    const liveMsftReport = {
      ...MOCK_REPORT,
      data_origin: "LIVE_SEC_EDGAR_FETCH",
      identity: {
        ...MOCK_REPORT.identity,
        cik: "0000789019",
        instrument_id: "us-eq:0000789019:MSFT",
        name_en: "MICROSOFT CORP",
        symbols: [{ symbol: "MSFT", mic: "XNAS", effective_from: "2024-01-01" }],
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        if (url.includes("/health")) {
          return { ok: true, json: async () => ({ status: "ok", live_sec_enabled: true }) };
        }
        if (url.includes("/v1/instruments/coverage")) {
          return { ok: true, json: async () => ({ families: [] }) };
        }
        if (url.includes("/v1/search")) {
          return {
            ok: true,
            json: async () => ({
              universe_size: 10000,
              live_sec_enabled: true,
              items: [
                {
                  slug: null,
                  instrument_id: "us-eq:0000789019:MSFT",
                  cik: "0000789019",
                  symbol: "MSFT",
                  name_en: "MICROSOFT CORP",
                  mic: "XNAS",
                  exchange_name: "Nasdaq",
                  is_otc: false,
                  instrument_family: "COMMON_EQUITY",
                  verdict: null,
                  data_origin: "SEC_EDGAR_ON_DEMAND",
                  availability: "ON_DEMAND_SEC",
                },
              ],
            }),
          };
        }
        if (url.includes("/v1/lookup/MSFT")) {
          return { ok: true, json: async () => liveMsftReport };
        }
        if (url.includes("index.json")) {
          return { ok: true, json: async () => MOCK_INDEX };
        }
        return { ok: true, json: async () => MOCK_REPORT };
      }),
    );

    const user = userEvent.setup();
    render(<App />);
    await waitFor(() => expect(screen.getByTestId("api-mode-badge")).toHaveTextContent(/Live US SEC EDGAR/i));
    await user.type(screen.getByRole("searchbox"), "MSFT");
    await waitFor(() => expect(screen.getByText("MSFT")).toBeInTheDocument());
    await user.click(screen.getByText("MSFT"));
    await waitFor(() => expect(screen.getByText("MICROSOFT CORP")).toBeInTheDocument());
    expect(screen.getByTestId("report-origin")).toHaveTextContent(/Live fetched/i);
  });
});
