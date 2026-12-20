import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("full bilingual EN/AR flows, manual price, DCF 5x5 matrix, prefs persistence, market filters, deep link & axe", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByRole("searchbox")).toBeVisible();
  await expect(page.getByTestId("donation-link")).toHaveCount(0);
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");

  // Accessibility scan in English LTR (home)
  const axeEnHome = await new AxeBuilder({ page }).analyze();
  expect(
    axeEnHome.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
  ).toEqual([]);

  // Search AAPL & inspect report + issuer profile metadata + stock-data strip + expandable matching panel
  await page.getByRole("searchbox").fill("AAPL");
  await page.getByRole("button", { name: /AAPL/ }).click();
  await expect(page.getByText("Interest-Bearing Borrowing Ratio")).toBeVisible();
  await expect(page.getByTestId("issuer-profile-meta")).toContainText("3571");
  await expect(page.getByTestId("issuer-profile-meta")).toContainText("Electronic Computers");
  await expect(
    page.getByTestId("issuer-profile-meta").getByRole("link", { name: /SEC EDGAR Filings/ }),
  ).toBeVisible();
  await expect(page.getByTestId("check-stock-summary").first()).toContainText("SIC 3571");
  await page.getByRole("button", { name: "Show evidence & formula" }).first().click();
  await expect(page.getByText("primary_activity_permissible == true")).toBeVisible();
  await expect(page.getByTestId("evidence-match-list").first()).toContainText("Stock Data");
  await expect(page.getByTestId("evidence-match-list").first()).toContainText("Primary Reference");

  // Verdict breakdown banner explains blocking checks transparently
  await expect(page.getByTestId("verdict-breakdown")).toBeVisible();
  await expect(page.getByTestId("verdict-breakdown")).toContainText("3/4/2");
  await expect(page.getByTestId("verdict-breakdown")).toContainText("needs dated share price");

  // Dated manual price preview calculates exact ratios (2.49% debt, 3.08% lower bound, 4.19% upper bound)
  await page.getByTestId("manual-price-input").fill("225.00");
  await page.getByTestId("apply-price-btn").click();
  await expect(page.getByTestId("preview-metrics")).toContainText("2.49%");
  await expect(page.getByTestId("preview-metrics")).toContainText("3.08%");
  await expect(page.getByTestId("preview-metrics")).toContainText("4.19%");

  // Switch to Arabic RTL and confirm verdict & breakdown stay consistent
  const verdictBefore = await page
    .locator('[data-testid="verdict-badge"]')
    .getAttribute("data-status");
  await page.getByTestId("lang-switch").click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.getByTestId("verdict-breakdown")).toContainText("تفصيل النتيجة الإجمالية");
  await expect(page.locator('[data-testid="verdict-badge"]')).toHaveAttribute(
    "data-status",
    verdictBefore ?? "PENDING_REVIEW",
  );

  // Accessibility scan in Arabic RTL (report)
  const axeArReport = await new AxeBuilder({ page }).analyze();
  expect(
    axeArReport.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
  ).toEqual([]);

  // Personal preferences: toggle, export/import, persist across reload, base verdict unchanged
  await page.getByTestId("toggle-prefs-btn").click();
  await page.getByTestId("exclude-unknowns-checkbox").check();
  await expect(page.locator('[data-testid="verdict-badge"]')).toHaveAttribute(
    "data-status",
    verdictBefore ?? "PENDING_REVIEW",
  );
  await page.getByRole("button", { name: "تصدير JSON" }).click();
  const exported = await page.getByLabel("JSON التفضيلات").inputValue();
  expect(exported).toContain('"exclude_unknowns": true');

  // Deep-link reload preserves AAPL report AND localStorage preferences
  await page.reload();
  await expect(page.locator('[data-testid="verdict-badge"]')).toBeVisible();
  await page.getByTestId("toggle-prefs-btn").click();
  await expect(page.getByTestId("exclude-unknowns-checkbox")).toBeChecked();
  await page.getByRole("button", { name: "Reset Preferences" }).click();
  await expect(page.getByTestId("exclude-unknowns-checkbox")).not.toBeChecked();

  // Interactive DCF: invalid WACC <= g shows error; valid DCF shows 5x5 sensitivity matrix
  await page.getByTestId("dcf-wacc-input").fill("0.02");
  await page.getByTestId("dcf-tg-input").fill("0.03");
  await expect(page.getByTestId("dcf-error")).toBeVisible();

  await page.getByTestId("dcf-fcff-input").fill("100000000000");
  await page.getByTestId("dcf-shares-input").fill("15000000000");
  await page.getByTestId("dcf-wacc-input").fill("0.10");
  await page.getByTestId("dcf-tg-input").fill("0.025");
  await page.getByTestId("dcf-compute-btn").click();
  await expect(page.getByTestId("dcf-sensitivity-table")).toBeVisible();

  // Market list filters -> XNYS / FAIL -> open JPM detail report (15.36% FAIL)
  await page.getByTestId("nav-market").click();
  await page.getByTestId("market-mic-filter").selectOption("XNYS");
  await page.getByTestId("market-verdict-filter").selectOption("FAIL");
  await expect(page.getByRole("button", { name: /JPM/ })).toBeVisible();
  await page.getByRole("button", { name: /JPM/ }).click();
  await expect(page.locator('[data-testid="verdict-badge"]')).toHaveAttribute("data-status", "FAIL");
  await expect(page.getByTestId("verdict-breakdown")).toContainText("15.36%");
  await expect(page.getByText(/15\.36%/).nth(1)).toBeVisible();

  // Market list filters -> XNAS -> inspect real NVDA report (zero PENDING_REVIEW with 4 audited corrections)
  await page.getByTestId("nav-market").click();
  await page.getByTestId("market-mic-filter").selectOption("XNAS");
  await page.getByTestId("market-verdict-filter").selectOption("ALL");
  await expect(page.getByRole("button", { name: /NVDA/ })).toBeVisible();
  await page.getByRole("button", { name: /NVDA/ }).click();
  await expect(page.getByText("NVIDIA CORP")).toBeVisible();
  await expect(page.getByTestId("issuer-profile-meta")).toContainText("3674");
  await expect(page.getByTestId("issuer-profile-meta")).toContainText("Semiconductors & Related Devices");
  await expect(page.getByTestId("check-stock-summary")).toHaveCount(6);
  await expect(page.getByTestId("verdict-breakdown")).toContainText("3/4/2");
  // Expand all 6 checks to match stock data with primary filings and PR corrections, then collapse all
  await page.getByTestId("toggle-all-evidence-btn").click();
  await expect(page.getByTestId("evidence-match-list")).toHaveCount(6);
  await expect(page.getByTestId("evidence-match-list").nth(1)).toContainText("Article III");
  await expect(page.getByTestId("evidence-match-list").nth(1).getByRole("link", { name: /View reviewed PR/ })).toBeVisible();
  await expect(page.getByTestId("evidence-match-list").nth(0).getByRole("link", { name: /Open primary filing/ })).toBeVisible();
  const axeEnNvda = await new AxeBuilder({ page }).analyze();
  expect(
    axeEnNvda.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
  ).toEqual([]);
  await page.getByTestId("toggle-all-evidence-btn").click();
  await expect(page.getByTestId("evidence-match-list")).toHaveCount(0);

  // Vanguard ETF residual card (reset MIC and verdict filters back to ALL)
  await page.getByTestId("nav-market").click();
  await page.getByTestId("market-mic-filter").selectOption("ALL");
  await page.getByTestId("market-verdict-filter").selectOption("ALL");
  await page.getByRole("button", { name: /VTI\*/ }).click();
  await expect(page.getByTestId("fund-breakdown-card")).toBeVisible();

  // Info pages incl. 17-family coverage matrix on Methodology
  await page.getByTestId("nav-methodology").click();
  await expect(page.getByRole("heading", { name: /AAOIFI/i })).toBeVisible();
  await expect(page.getByTestId("coverage-matrix-table").locator("tbody tr")).toHaveCount(17);
  await page.getByTestId("nav-limitations").click();
  await expect(page.getByText(/no fatwa/i)).toBeVisible();
  await page.getByTestId("nav-corrections").click();
  await expect(page.getByText(/pull request/i)).toBeVisible();

  // Mobile 375x812 viewport check
  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByTestId("nav-home").click();
  await expect(page.getByRole("searchbox")).toBeVisible();
});

test("live on-demand stock check fetches a brand-new ticker (MSFT) via API", async ({ page }) => {
  await page.route("**/health", (route) =>
    route.fulfill({ json: { status: "ok", service: "openmizan", live_sec_enabled: true } }),
  );
  await page.route("**/v1/instruments/coverage", (route) => route.fulfill({ json: { families: [] } }));
  await page.route("**/v1/search*", (route) =>
    route.fulfill({
      json: {
        universe_size: 10042,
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
      },
    }),
  );
  const sampleReport = await page.request.get("/data/reports/us-eq_0000320193_AAPL.json");
  const base = await sampleReport.json();
  const msftReport = {
    ...base,
    data_origin: "LIVE_SEC_EDGAR_FETCH",
    identity: {
      ...base.identity,
      cik: "0000789019",
      instrument_id: "us-eq:0000789019:MSFT",
      name_en: "MICROSOFT CORP",
      symbols: [{ symbol: "MSFT", mic: "XNAS", effective_from: "2024-01-01" }],
    },
  };
  const msftQuantPass = {
    ...msftReport,
    ruleset_id: "sec-quant-ss21",
    verdict: "PASS",
    verdict_reasons: ["all_mandatory_checks_passed"],
    coverage: {
      ...msftReport.coverage,
      verified_mandatory_checks: 4,
      total_mandatory_checks: 4,
      applicable_checks: 4,
      unresolved_checks: 0,
      pending_review_checks: 0,
      price_dependent_checks_resolved: true,
    },
    checks: msftReport.checks.slice(0, 4).map((c: Record<string, unknown>) => ({
      ...c,
      status: "PASS",
      unresolved_facts: [],
    })),
  };
  await page.route("**/v1/lookup/*", (route) => {
    const url = route.request().url();
    if (url.includes("ruleset_id=sec-quant-ss21")) {
      return route.fulfill({ json: msftQuantPass });
    }
    return route.fulfill({ json: msftReport });
  });

  await page.goto("/");
  await expect(page.getByTestId("api-mode-badge")).toContainText("Live US SEC EDGAR");
  await page.getByRole("searchbox").fill("MSFT");
  await expect(page.getByTestId("direct-lookup-btn")).toBeVisible();
  await page.getByTestId("direct-lookup-btn").click();
  await expect(page.getByText("MICROSOFT CORP")).toBeVisible();
  await expect(page.getByTestId("report-origin")).toContainText("Live fetched");

  // Switch ruleset selector to sec-quant-ss21 -> renders PASS with notice & 0 axe violations
  await page.getByTestId("ruleset-selector").selectOption("sec-quant-ss21");
  await expect(page.getByTestId("quant-ruleset-notice")).toBeVisible();
  await expect(page.locator('[data-testid="verdict-badge"]')).toHaveAttribute("data-status", "PASS");
  const axeQuant = await new AxeBuilder({ page }).analyze();
  expect(
    axeQuant.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
  ).toEqual([]);
});
