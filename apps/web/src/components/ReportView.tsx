import { useState } from "react";
import type { DcfComputationResponse, EvaluationReport, Lang } from "../types";
import { t } from "../i18n/messages";
import { computeDcfApi, evaluateManualPriceApi, lookupStockLive } from "../lib/api";
import {
  evaluatePersonalFit,
  loadLocalPreferences,
  saveLocalPreferences,
  type PersonalPreferences,
} from "../lib/preferences";
import { Bdi } from "./Bdi";
import { CheckCard } from "./CheckCard";
import { PreferencesDrawer } from "./PreferencesDrawer";
import { StatusBadge } from "./StatusBadge";

interface ReportViewProps {
  lang: Lang;
  report: EvaluationReport;
  apiAvailable?: boolean;
  onReportUpdated?: (next: EvaluationReport) => void;
  onBack: () => void;
}

function downloadJson(filename: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function metricNumber(report: EvaluationReport, key: string): string {
  const found = report.fundamentals?.metrics.find((m) => m.metric_key === key);
  if (found && found.value !== null && Number.isFinite(Number(found.value))) {
    return found.value;
  }
  return "";
}

function formatMetricDisplay(raw: string, unit: string): string {
  const num = Number(raw);
  if (!Number.isFinite(num)) return `${raw} ${unit}`.trim();
  const abs = Math.abs(num);
  if (unit === "ratio") {
    return `${(num * 100).toFixed(2)}%`;
  }
  if (unit === "x") {
    return `${num.toFixed(2)}x`;
  }
  if (abs >= 1_000_000_000) {
    return `${(num / 1_000_000_000).toFixed(2)}B ${unit}`.trim();
  }
  if (abs >= 1_000_000) {
    return `${(num / 1_000_000).toFixed(2)}M ${unit}`.trim();
  }
  return `${num.toLocaleString(undefined, { maximumFractionDigits: 2 })} ${unit}`.trim();
}

export function ReportView({
  lang,
  report,
  apiAvailable = false,
  onReportUpdated,
  onBack,
}: ReportViewProps) {
  const [manualPrice, setManualPrice] = useState("");
  const [priceDate, setPriceDate] = useState("2026-12-18");
  const [appliedPrice, setAppliedPrice] = useState<number | null>(null);
  const [priceBusy, setPriceBusy] = useState(false);
  const [priceError, setPriceError] = useState<string | null>(null);
  const [rulesetBusy, setRulesetBusy] = useState(false);
  const [rulesetError, setRulesetError] = useState<string | null>(null);
  const [allEvidenceOpen, setAllEvidenceOpen] = useState<boolean | null>(null);
  const [allEvidenceVersion, setAllEvidenceVersion] = useState(0);
  const [prefs, setPrefs] = useState<PersonalPreferences>(() => loadLocalPreferences());

  const [dcfWacc, setDcfWacc] = useState("0.10");
  const [dcfTg, setDcfTg] = useState("0.025");
  const [dcfGrowth, setDcfGrowth] = useState("0.05");
  const [dcfBaseFcff, setDcfBaseFcff] = useState(() => {
    const fcf = metricNumber(report, "free_cash_flow");
    return fcf && Number(fcf) > 0 ? fcf : "";
  });
  const [dcfShares, setDcfShares] = useState(
    () => report.local_preview_inputs?.total_shares_outstanding ?? "",
  );
  const [dcfResult, setDcfResult] = useState<DcfComputationResponse | null>(null);
  const [dcfApiError, setDcfApiError] = useState<string | null>(null);

  const waccNum = Number(dcfWacc);
  const tgNum = Number(dcfTg);
  const gNum = Number(dcfGrowth);
  const dcfInvalid =
    !Number.isFinite(waccNum) ||
    !Number.isFinite(tgNum) ||
    waccNum <= 0 ||
    waccNum <= tgNum;

  const updatePrefs = (next: PersonalPreferences) => {
    setPrefs(next);
    saveLocalPreferences(next);
  };

  const ratiosMap: Record<string, number | null> = {};
  for (const c of report.checks) {
    ratiosMap[c.check_id] = c.raw_result ? Number(c.raw_result) : null;
  }
  const personalFit = evaluatePersonalFit(report.verdict, ratiosMap, prefs);

  const preview = report.local_preview_inputs;
  const shares = preview?.total_shares_outstanding ? Number(preview.total_shares_outstanding) : null;
  const debt = preview?.interest_bearing_debt ? Number(preview.interest_bearing_debt) : null;
  const deps = preview?.interest_bearing_deposits_lower_bound
    ? Number(preview.interest_bearing_deposits_lower_bound)
    : null;
  const depUpper = preview?.interest_bearing_deposits_upper_bound
    ? Number(preview.interest_bearing_deposits_upper_bound)
    : null;
  const mcap = appliedPrice !== null && shares !== null && shares > 0 ? appliedPrice * shares : null;
  const debtPct = mcap && debt !== null ? ((debt / mcap) * 100).toFixed(2) : null;
  const depPct = mcap && deps !== null ? ((deps / mcap) * 100).toFixed(2) : null;
  const depUpperPct = mcap && depUpper !== null ? ((depUpper / mcap) * 100).toFixed(2) : null;
  const symbol = report.identity.symbols[0]?.symbol ?? report.identity.cik ?? "";

  const mandatoryChecks = report.checks.filter(
    (c) => c.mandatory && c.status !== "NOT_APPLICABLE",
  );
  const passedChecks = mandatoryChecks.filter((c) => c.status === "PASS");
  const failedChecks = mandatoryChecks.filter((c) => c.status === "FAIL");
  const blockingChecks = mandatoryChecks.filter(
    (c) => c.status !== "PASS" && c.status !== "FAIL",
  );
  const blockerHint = (check: (typeof mandatoryChecks)[number]): string => {
    if (check.status === "STALE") {
      return t(lang, "breakdownStale");
    }
    if (check.status === "UNSUPPORTED") {
      return t(lang, "breakdownUnsupported");
    }
    if (check.unresolved_facts.includes("market_cap")) {
      return t(lang, "breakdownNeedsPrice");
    }
    return t(lang, "breakdownNeedsReview");
  };

  const originText =
    report.data_origin === "LIVE_SEC_EDGAR_FETCH"
      ? t(lang, "originLiveFetch")
      : report.data_origin === "REAL_SEC_EDGAR_SNAPSHOT"
        ? t(lang, "originSnapshot")
        : report.data_origin === "DEMONSTRATION_FIXTURE_ONLY"
          ? t(lang, "originDemoFixture")
          : t(lang, "originFixture");

  const handleApplyPrice = async () => {
    const parsed = Number(manualPrice);
    if (!Number.isFinite(parsed) || parsed <= 0) {
      setAppliedPrice(null);
      return;
    }
    setAppliedPrice(parsed);
    setPriceError(null);
    if (apiAvailable && onReportUpdated && (report.identity.cik || symbol)) {
      setPriceBusy(true);
      try {
        const updated = await evaluateManualPriceApi(
          report.identity.cik ?? symbol,
          manualPrice,
          priceDate,
          report.ruleset_id,
        );
        onReportUpdated(updated);
      } catch {
        setPriceError(
          lang === "ar"
            ? "تم العرض محلياً فقط (تعذّر التحديث من الخادم)."
            : "Displayed as local preview only (server recalculation unavailable).",
        );
      } finally {
        setPriceBusy(false);
      }
    }
  };

  const isEquityRulesetEligible = ["COMMON_EQUITY", "ADR", "REIT", "UNIT"].includes(
    report.identity.instrument_family,
  );

  const handleRulesetChange = async (nextRuleset: string) => {
    setRulesetError(null);
    if (!apiAvailable || !onReportUpdated || !(report.identity.cik || symbol)) {
      setRulesetError(t(lang, "rulesetOfflineNote"));
      return;
    }
    setRulesetBusy(true);
    try {
      const updated = await lookupStockLive(
        report.identity.cik ?? symbol,
        appliedPrice !== null ? String(appliedPrice) : undefined,
        appliedPrice !== null ? priceDate : undefined,
        nextRuleset,
      );
      onReportUpdated(updated);
    } catch {
      setRulesetError(
        lang === "ar"
          ? "تعذّر تبديل منهجية الفحص حالياً."
          : "Could not switch screening ruleset right now.",
      );
    } finally {
      setRulesetBusy(false);
    }
  };

  const handleComputeDcf = async () => {
    setDcfApiError(null);
    if (dcfInvalid) {
      setDcfResult(null);
      return;
    }
    const baseFcffNum = Number(dcfBaseFcff);
    const sharesNum = Number(dcfShares);
    if (!Number.isFinite(baseFcffNum) || baseFcffNum <= 0 || !Number.isFinite(sharesNum) || sharesNum <= 0) {
      setDcfResult(null);
      setDcfApiError(
        lang === "ar"
          ? "أدخل تدفقاً نقدياً حراً موجباً وعدد أسهم مخففة موجباً لحساب القيمة."
          : "Enter positive base FCFF and diluted share count to compute the valuation range.",
      );
      return;
    }
    try {
      const res = await computeDcfApi(
        {
          currency: report.identity.currency,
          baseFcff: baseFcffNum,
          growthRate: gNum,
          wacc: waccNum,
          terminalGrowth: tgNum,
          dilutedShares: sharesNum,
          totalDebt: Number(preview?.interest_bearing_debt ?? "0") || 0,
          cash: Number(preview?.cash_unverified_split_context ?? "0") || 0,
          datedPrice: appliedPrice,
        },
        apiAvailable,
      );
      setDcfResult(res);
    } catch {
      setDcfResult(null);
      setDcfApiError(
        lang === "ar"
          ? "تعذّر حساب نموذج DCF بالمدخلات الحالية."
          : "Could not compute DCF scenario with the supplied inputs.",
      );
    }
  };

  const uniqueWaccs = dcfResult
    ? Array.from(new Set(dcfResult.sensitivity_matrix.map((c) => c.wacc)))
    : [];
  const uniqueTgs = dcfResult
    ? Array.from(new Set(dcfResult.sensitivity_matrix.map((c) => c.terminal_growth)))
    : [];

  return (
    <section className="report-page">
      <button type="button" className="btn-link" onClick={onBack}>
        ← {t(lang, "backHome")}
      </button>

      <div className="card">
        <h2>{t(lang, "identityHeading")}</h2>
        <div className="identity-row">
          <div>
            <h3>
              {lang === "ar" && report.identity.name_ar
                ? report.identity.name_ar
                : report.identity.name_en}
            </h3>
            <p className="muted">
              <Bdi>{symbol}</Bdi> · <Bdi>{report.identity.mic}</Bdi> (
              {report.identity.exchange_name}) · <Bdi>{report.identity.instrument_family}</Bdi>
              {report.identity.cik ? (
                <>
                  {" "}
                  · CIK <Bdi>{report.identity.cik}</Bdi>
                </>
              ) : null}
            </p>
            <p className="muted" data-testid="report-origin">
              {originText}
            </p>
            <p className="muted">
              {t(lang, "permanentUrl")}: <Bdi>{report.permanent_url_path}</Bdi>
            </p>
          </div>
          <button
            type="button"
            className="btn-secondary"
            onClick={() => downloadJson(`${report.permanent_report_id}.json`, report)}
          >
            {t(lang, "downloadJson")}
          </button>
        </div>
        {report.identity.sic_code ||
        report.identity.country_of_incorporation ||
        report.identity.fiscal_year_end ||
        report.identity.sec_filings_url ||
        report.identity.latest_annual_filing_url ? (
          <div className="profile-meta-row" data-testid="issuer-profile-meta">
            {report.identity.sic_code ? (
              <span className="profile-meta-item">
                <strong>{t(lang, "sicLabel")}:</strong>{" "}
                <Bdi>
                  {report.identity.sic_code}
                  {report.identity.sic_description ? ` — ${report.identity.sic_description}` : ""}
                </Bdi>
              </span>
            ) : null}
            {report.identity.country_of_incorporation ? (
              <span className="profile-meta-item">
                <strong>{t(lang, "incorporationLabel")}:</strong>{" "}
                <Bdi>{report.identity.country_of_incorporation}</Bdi>
              </span>
            ) : null}
            {report.identity.fiscal_year_end ? (
              <span className="profile-meta-item">
                <strong>{t(lang, "fiscalYearEndLabel")}:</strong>{" "}
                <Bdi>{report.identity.fiscal_year_end}</Bdi>
              </span>
            ) : null}
            {report.identity.sec_filings_url?.startsWith("http") ? (
              <a
                className="profile-ref-link"
                href={report.identity.sec_filings_url}
                target="_blank"
                rel="noreferrer"
              >
                {t(lang, "secFilingsLink")} ↗
              </a>
            ) : null}
            {report.identity.latest_annual_filing_url?.startsWith("http") ? (
              <a
                className="profile-ref-link"
                href={report.identity.latest_annual_filing_url}
                target="_blank"
                rel="noreferrer"
              >
                {t(lang, "latestAnnualFilingLink")}
                {report.identity.latest_annual_filing_date ? (
                  <>
                    {" "}
                    (<Bdi>{report.identity.latest_annual_filing_date}</Bdi>)
                  </>
                ) : null}{" "}
                ↗
              </a>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="card">
        <div className="check-header">
          <div>
            <h2>{t(lang, "screeningHeading")}</h2>
            <p className="muted">{report.standard_name[lang]}</p>
          </div>
          <StatusBadge lang={lang} status={report.verdict} testId="verdict-badge" />
        </div>
        <p className="muted">{report.disclaimer[lang]}</p>

        {isEquityRulesetEligible ? (
          <div className="manual-price-controls" style={{ marginTop: "0.75rem" }}>
            <label className="small" htmlFor="ruleset-selector">
              <strong>{t(lang, "methodologyLabel")}:</strong>{" "}
              <select
                id="ruleset-selector"
                value={report.ruleset_id}
                disabled={rulesetBusy || !apiAvailable}
                onChange={(e) => void handleRulesetChange(e.target.value)}
                data-testid="ruleset-selector"
              >
                <option value="aaoifi-ss21">{t(lang, "rulesetStrictLabel")}</option>
                <option value="sec-quant-ss21">{t(lang, "rulesetQuantLabel")}</option>
              </select>
            </label>
            {rulesetBusy ? <span className="muted small">{t(lang, "loading")}</span> : null}
          </div>
        ) : null}
        {report.ruleset_id === "sec-quant-ss21" ? (
          <p className="warning-text" data-testid="quant-ruleset-notice">
            {t(lang, "rulesetQuantNotice")}
          </p>
        ) : null}
        {rulesetError ? <p className="warning-text">{rulesetError}</p> : null}

        <div className="coverage-box">
          <strong>{t(lang, "evidenceCoverage")}:</strong>{" "}
          {t(lang, "verifiedChecks")}:{" "}
          <Bdi>
            {report.coverage.verified_mandatory_checks}/{report.coverage.total_mandatory_checks}
          </Bdi>{" "}
          · {t(lang, "priceChecks")}:{" "}
          {report.coverage.price_dependent_checks_resolved ? t(lang, "yes") : t(lang, "no")}
        </div>

        <div className="breakdown-box" data-testid="verdict-breakdown">
          <h3>{t(lang, "breakdownHeading")}</h3>
          {mandatoryChecks.length > 0 && blockingChecks.length === 0 && failedChecks.length === 0 ? (
            <p className="small">{t(lang, "breakdownAllPassed")}</p>
          ) : (
            <ul className="breakdown-list small">
              {passedChecks.length > 0 ? (
                <li>
                  <strong>{t(lang, "breakdownPassed")}:</strong>{" "}
                  {passedChecks.map((c, idx) => (
                    <span key={c.check_id}>
                      {idx > 0 ? ", " : ""}
                      <Bdi>{c.clause_id}</Bdi>
                      {c.display_result &&
                      c.display_result !== "True" &&
                      c.display_result !== "False" ? (
                        <>
                          {" "}
                          (<Bdi>{c.display_result}</Bdi>)
                        </>
                      ) : null}
                    </span>
                  ))}
                </li>
              ) : null}
              {failedChecks.length > 0 ? (
                <li className="breakdown-fail">
                  <strong>{t(lang, "breakdownFailed")}:</strong>{" "}
                  {failedChecks.map((c, idx) => (
                    <span key={c.check_id}>
                      {idx > 0 ? ", " : ""}
                      <Bdi>{c.clause_id}</Bdi>
                      {c.display_result &&
                      c.display_result !== "True" &&
                      c.display_result !== "False" ? (
                        <>
                          {" "}
                          (<Bdi>{c.display_result}</Bdi>)
                        </>
                      ) : null}
                    </span>
                  ))}
                </li>
              ) : null}
              {blockingChecks.length > 0 ? (
                <li>
                  <strong>{t(lang, "breakdownPending")}:</strong>{" "}
                  {blockingChecks.map((c, idx) => (
                    <span key={c.check_id}>
                      {idx > 0 ? " · " : ""}
                      <Bdi>{c.clause_id}</Bdi> ({blockerHint(c)})
                    </span>
                  ))}
                </li>
              ) : null}
            </ul>
          )}
        </div>

        <div className="manual-price-box">
          <h3>{t(lang, "manualPriceTitle")}</h3>
          <p className="warning-text">{t(lang, "manualPriceWarning")}</p>
          <div className="manual-price-controls">
            <input
              type="number"
              min="0.0001"
              step="0.01"
              value={manualPrice}
              onChange={(e) => setManualPrice(e.target.value)}
              placeholder={t(lang, "manualPricePlaceholder")}
              aria-label={t(lang, "manualPriceTitle")}
              data-testid="manual-price-input"
            />
            <input
              type="date"
              value={priceDate}
              onChange={(e) => setPriceDate(e.target.value)}
              aria-label={t(lang, "manualPriceDate")}
              data-testid="manual-price-date"
            />
            <button
              type="button"
              className="btn-primary"
              disabled={priceBusy}
              onClick={() => void handleApplyPrice()}
              data-testid="apply-price-btn"
            >
              {priceBusy ? t(lang, "loading") : t(lang, "applyPrice")}
            </button>
            {appliedPrice !== null ? (
              <button
                type="button"
                className="btn-link"
                onClick={() => {
                  setAppliedPrice(null);
                  setManualPrice("");
                  setPriceError(null);
                }}
              >
                {t(lang, "clearPrice")}
              </button>
            ) : null}
          </div>
          {priceError ? <p className="warning-text">{priceError}</p> : null}
          {appliedPrice !== null && mcap !== null ? (
            <div className="preview-metrics" data-testid="preview-metrics">
              {debtPct !== null ? (
                <p>
                  {t(lang, "computedDebtRatio")}: <Bdi>{debtPct}%</Bdi> (
                  <Bdi>{priceDate}</Bdi>)
                </p>
              ) : null}
              {depPct !== null ? (
                <p>
                  {t(lang, "computedDepositLowerBound")}: <Bdi>{depPct}%</Bdi> (
                  <Bdi>{priceDate}</Bdi>)
                </p>
              ) : null}
              {depUpperPct !== null ? (
                <p>
                  {t(lang, "computedDepositUpperBound")}: <Bdi>{depUpperPct}%</Bdi> (
                  <Bdi>{priceDate}</Bdi>)
                </p>
              ) : null}
            </div>
          ) : null}
        </div>

        <div className="checks-toolbar">
          <button
            type="button"
            className="btn-secondary"
            data-testid="toggle-all-evidence-btn"
            onClick={() => {
              setAllEvidenceOpen((prev) => !(prev === true));
              setAllEvidenceVersion((v) => v + 1);
            }}
          >
            {allEvidenceOpen ? t(lang, "collapseAllEvidence") : t(lang, "expandAllEvidence")}
          </button>
        </div>

        <div className="checks-stack">
          {report.checks.map((check) => (
            <CheckCard
              key={check.check_id}
              lang={lang}
              check={check}
              forceOpen={allEvidenceOpen}
              toggleVersion={allEvidenceVersion}
            />
          ))}
        </div>

        {report.purification ? (
          <div className="coverage-box">
            <strong>{t(lang, "purificationHeading")}:</strong>{" "}
            {report.purification.note[lang]}{" "}
            {report.purification.per_share_display ? (
              <Bdi>{report.purification.per_share_display}</Bdi>
            ) : null}
          </div>
        ) : null}
      </div>

      <div className="card">
        <div className="check-header">
          <div>
            <h2>{t(lang, "personalFitHeading")}</h2>
            <p className="muted">{t(lang, "personalFitNote")}</p>
          </div>
          <span className="badge badge-insufficient_data" data-testid="personal-fit-status">
            {personalFit.status}
          </span>
        </div>
        {personalFit.reasons.length > 0 ? (
          <ul className="evidence-list">
            {personalFit.reasons.map((r) => (
              <li key={r.code}>{r[lang]}</li>
            ))}
          </ul>
        ) : null}
        <PreferencesDrawer lang={lang} prefs={prefs} onChange={updatePrefs} />
      </div>

      {report.fund_breakdown ? (
        <div className="card" data-testid="fund-breakdown-card">
          <h2>
            {lang === "ar"
              ? "تفصيل مقتنيات الصندوق والوزن غير المعلن"
              : "Fund Holdings Breakdown & Unreported Residual"}
          </h2>
          <p className="muted">
            {lang === "ar"
              ? "لا يُعاد تطبيع الأوزان المجهولة أو غير المعلنة أبداً."
              : "Unknown and unreported residual weights are never normalized away."}
          </p>
          <dl className="evidence-dl">
            <dt>{lang === "ar" ? "تاريخ البيانات" : "As-of Date"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.as_of_date}</Bdi>
            </dd>
            <dt>{lang === "ar" ? "المقام" : "Denominator"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.denominator}</Bdi>
            </dd>
            <dt>{lang === "ar" ? "وزن مجتاز" : "Pass weight"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.pass_weight}%</Bdi>
            </dd>
            <dt>{lang === "ar" ? "وزن غير مجتاز" : "Fail weight"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.fail_weight}%</Bdi>
            </dd>
            <dt>{lang === "ar" ? "وزن مجهول" : "Unknown weight"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.unknown_weight}%</Bdi>
            </dd>
            <dt>{lang === "ar" ? "وزن غير معلن (متبقٍ)" : "Unreported residual"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.unreported_residual_weight}%</Bdi>
            </dd>
            <dt>{lang === "ar" ? "الرافعة الإجمالية" : "Gross leverage"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.gross_leverage_ratio}x</Bdi>
            </dd>
            <dt>{lang === "ar" ? "إقراض الأوراق" : "Securities lending"}</dt>
            <dd>
              <Bdi>{report.fund_breakdown.securities_lending_ratio}%</Bdi>
            </dd>
          </dl>
        </div>
      ) : null}

      <div className="card">
        <h2>{t(lang, "financialHeading")}</h2>
        <p className="muted">{t(lang, "financialNote")}</p>
        {report.fundamentals ? (
          <ul className="evidence-list">
            {report.fundamentals.metrics
              .filter((m) => m.value !== null || m.not_meaningful_reason)
              .slice(0, 8)
              .map((m) => (
                <li key={m.metric_key}>
                  <strong>{m.label[lang]}:</strong>{" "}
                  {m.value !== null ? (
                    <Bdi>{formatMetricDisplay(m.value, m.unit)}</Bdi>
                  ) : (
                    m.not_meaningful_reason?.[lang]
                  )}
                </li>
              ))}
          </ul>
        ) : null}
        {report.identity.instrument_family === "COMMON_EQUITY" ? (
          <div className="manual-price-box">
            <h3>
              {lang === "ar"
                ? "سيناريو DCF تفاعلي (افتراضات المستخدم فقط)"
                : "Interactive FCFF DCF Check (User Assumptions Only)"}
            </h3>
            <div className="manual-price-controls">
              <label className="small">
                {lang === "ar" ? "التدفق النقدي الحر" : "Base FCFF"}{" "}
                <input
                  type="number"
                  step="1"
                  value={dcfBaseFcff}
                  onChange={(e) => setDcfBaseFcff(e.target.value)}
                  data-testid="dcf-fcff-input"
                />
              </label>
              <label className="small">
                {lang === "ar" ? "الأسهم المخففة" : "Diluted shares"}{" "}
                <input
                  type="number"
                  step="1"
                  value={dcfShares}
                  onChange={(e) => setDcfShares(e.target.value)}
                  data-testid="dcf-shares-input"
                />
              </label>
              <label className="small">
                WACC{" "}
                <input
                  type="number"
                  step="0.005"
                  value={dcfWacc}
                  onChange={(e) => setDcfWacc(e.target.value)}
                  data-testid="dcf-wacc-input"
                />
              </label>
              <label className="small">
                {lang === "ar" ? "نمو نهائي" : "Terminal g"}{" "}
                <input
                  type="number"
                  step="0.005"
                  value={dcfTg}
                  onChange={(e) => setDcfTg(e.target.value)}
                  data-testid="dcf-tg-input"
                />
              </label>
              <label className="small">
                {lang === "ar" ? "نمو 5 سنوات" : "5y growth"}{" "}
                <input
                  type="number"
                  step="0.01"
                  value={dcfGrowth}
                  onChange={(e) => setDcfGrowth(e.target.value)}
                />
              </label>
              <button
                type="button"
                className="btn-primary"
                onClick={() => void handleComputeDcf()}
                data-testid="dcf-compute-btn"
              >
                {t(lang, "dcfComputeBtn")}
              </button>
            </div>
            {dcfInvalid ? (
              <p className="warning-text" role="alert" data-testid="dcf-error">
                {lang === "ar"
                  ? "يجب أن يكون معدل الخصم (WACC) أكبر تماماً من معدل النمو النهائي وموجباً."
                  : "Discount rate (WACC) must be strictly positive and greater than terminal growth."}
              </p>
            ) : (
              <p className="muted small">
                {lang === "ar"
                  ? "المعادلة صالحة (WACC > g). لا توقعات نمو افتراضية مخفية ولا توصيات بيع أو شراء."
                  : `Valid spread (WACC - g = ${(waccNum - tgNum).toFixed(3)}, growth = ${(gNum * 100).toFixed(1)}%). Conditional only; no buy/sell signals.`}
              </p>
            )}
            {dcfApiError ? (
              <p className="warning-text" role="alert">
                {dcfApiError}
              </p>
            ) : null}
            {dcfResult ? (
              <div className="dcf-results" data-testid="dcf-results">
                <p className="small">
                  <strong>{lang === "ar" ? "قيمة المنشأة" : "Enterprise Value"}:</strong>{" "}
                  <Bdi>
                    {Number(dcfResult.enterprise_value).toLocaleString()} {dcfResult.currency}
                  </Bdi>{" "}
                  · <strong>{lang === "ar" ? "قيمة حقوق الملكية" : "Equity Value"}:</strong>{" "}
                  <Bdi>
                    {Number(dcfResult.equity_value).toLocaleString()} {dcfResult.currency}
                  </Bdi>{" "}
                  · <strong>{lang === "ar" ? "القيمة الضمنية للسهم" : "Implied / Share"}:</strong>{" "}
                  <Bdi>
                    {Number(dcfResult.value_per_share).toFixed(2)} {dcfResult.currency}
                  </Bdi>{" "}
                  (<Bdi>{dcfResult.conditional_band}</Bdi>)
                </p>
                <div className="table-scroll">
                  <table className="data-table" data-testid="dcf-sensitivity-table">
                    <thead>
                      <tr>
                        <th>WACC \ g</th>
                        {uniqueTgs.map((tg) => (
                          <th key={tg}>
                            <Bdi>{(Number(tg) * 100).toFixed(1)}%</Bdi>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {uniqueWaccs.map((w) => (
                        <tr key={w}>
                          <th>
                            <Bdi>{(Number(w) * 100).toFixed(1)}%</Bdi>
                          </th>
                          {uniqueTgs.map((tg) => {
                            const cell = dcfResult.sensitivity_matrix.find(
                              (c) => c.wacc === w && c.terminal_growth === tg,
                            );
                            return (
                              <td key={`${w}-${tg}`}>
                                <Bdi>
                                  {cell?.value_per_share !== null && cell?.value_per_share !== undefined
                                    ? Number(cell.value_per_share).toFixed(2)
                                    : "—"}
                                </Bdi>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </section>
  );
}
