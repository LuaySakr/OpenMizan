import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("minimal EN/AR home, zero donation when unset, AAPL evidence, prefs isolation, ETF residual, mobile & axe", async ({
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

  // Search AAPL & inspect report + expandable evidence
  await page.getByRole("searchbox").fill("AAPL");
  await page.getByRole("button", { name: /AAPL/ }).click();
  await expect(page.getByText("Interest-Bearing Borrowing Ratio")).toBeVisible();
  await page.getByRole("button", { name: "Show evidence & formula" }).first().click();
  await expect(page.getByText("primary_activity_permissible == true")).toBeVisible();

  // Switch to Arabic RTL and confirm verdict stays unchanged
  const verdictBefore = await page
    .locator('[data-testid="verdict-badge"]')
    .getAttribute("data-status");
  await page.getByTestId("lang-switch").click();
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator('[data-testid="verdict-badge"]')).toHaveAttribute(
    "data-status",
    verdictBefore ?? "PENDING_REVIEW",
  );

  // Accessibility scan in Arabic RTL (report)
  const axeArReport = await new AxeBuilder({ page }).analyze();
  expect(
    axeArReport.violations.filter((v) => v.impact === "critical" || v.impact === "serious"),
  ).toEqual([]);

  // Personal preferences drawer never mutates base verdict
  await page.getByTestId("toggle-prefs-btn").click();
  await page.getByTestId("exclude-unknowns-checkbox").check();
  await expect(page.locator('[data-testid="verdict-badge"]')).toHaveAttribute(
    "data-status",
    verdictBefore ?? "PENDING_REVIEW",
  );

  // Back to English, verify DCF WACC <= g live validation guard
  await page.getByTestId("lang-switch").click();
  await page.getByTestId("dcf-wacc-input").fill("0.02");
  await page.getByTestId("dcf-tg-input").fill("0.03");
  await expect(page.getByTestId("dcf-error")).toBeVisible();

  // Market list -> JPM FAIL & Vanguard ETF residual
  await page.getByTestId("nav-market").click();
  await expect(page.getByText("JPM")).toBeVisible();
  await page.getByRole("button", { name: /VTI\*/ }).click();
  await expect(page.getByTestId("fund-breakdown-card")).toBeVisible();

  // Info pages render cleanly
  await page.getByTestId("nav-methodology").click();
  await expect(page.getByRole("heading", { name: /AAOIFI/i })).toBeVisible();
  await page.getByTestId("nav-limitations").click();
  await expect(page.getByText(/no fatwa/i)).toBeVisible();
  await page.getByTestId("nav-corrections").click();
  await expect(page.getByText(/pull request/i)).toBeVisible();

  // Mobile 375x812 viewport check
  await page.setViewportSize({ width: 375, height: 812 });
  await page.getByTestId("nav-home").click();
  await expect(page.getByRole("searchbox")).toBeVisible();
});
