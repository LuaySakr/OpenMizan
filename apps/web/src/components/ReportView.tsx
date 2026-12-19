import { useState } from "react";
import type { EvaluationReport, Lang } from "../types";
import { t } from "../i18n/messages";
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

export function ReportView({ lang, report, onBack }: ReportViewProps) {
  const [manualPrice, setManualPrice] = useState("");
  const [priceDate, setPriceDate] = useState("2026-12-18");
  const [appliedPrice, setAppliedPrice] = useState<number | null>(null);
  const [prefs, setPrefs] = useState<PersonalPreferences>(() => loadLocalPreferences());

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
  const mcap = appliedPrice !== null && shares !== null && shares > 0 ? appliedPrice * shares : null;
  const debtPct = mcap && debt !== null ? ((debt / mcap) * 100).toFixed(2) : null;
  const depPct = mcap && deps !== null ? ((deps / mcap) * 100).toFixed(2) : null;
  const symbol = report.identity.symbols[0]?.symbol ?? report.identity.cik ?? "";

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
            </p>
            <p className="muted">
              {report.data_origin === "REAL_SEC_EDGAR_SNAPSHOT"
                ? t(lang, "originSnapshot")
                : t(lang, "originFixture")}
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
      </div>

      <div className="card">
        <div className="check-header">
          <div>
            <h2>{t(lang, "screeningHeading")}</h2>
            <p className="muted">{report.standard_name[lang]}</p>
          </div>
          <StatusBadge lang={lang} status={report.verdict} />
        </div>
        <p className="muted">{report.disclaimer[lang]}</p>

        <div className="coverage-box">
          <strong>{t(lang, "evidenceCoverage")}:</strong>{" "}
          {t(lang, "verifiedChecks")}:{" "}
          <Bdi>
            {report.coverage.verified_mandatory_checks}/{report.coverage.total_mandatory_checks}
          </Bdi>{" "}
          · {t(lang, "priceChecks")}:{" "}
          {report.coverage.price_dependent_checks_resolved ? t(lang, "yes") : t(lang, "no")}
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
            />
            <input
              type="date"
              value={priceDate}
              onChange={(e) => setPriceDate(e.target.value)}
              aria-label={t(lang, "manualPriceDate")}
            />
            <button
              type="button"
              className="btn-primary"
              onClick={() => {
                const parsed = Number(manualPrice);
                setAppliedPrice(Number.isFinite(parsed) && parsed > 0 ? parsed : null);
              }}
            >
              {t(lang, "applyPrice")}
            </button>
            {appliedPrice !== null ? (
              <button
                type="button"
                className="btn-link"
                onClick={() => {
                  setAppliedPrice(null);
                  setManualPrice("");
                }}
              >
                {t(lang, "clearPrice")}
              </button>
            ) : null}
          </div>
          {appliedPrice !== null && mcap !== null ? (
            <div className="preview-metrics">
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
            </div>
          ) : null}
        </div>

        <div className="checks-stack">
          {report.checks.map((check) => (
            <CheckCard key={check.check_id} lang={lang} check={check} />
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

      <div className="card">
        <h2>{t(lang, "financialHeading")}</h2>
        <p className="muted">{t(lang, "financialNote")}</p>
      </div>
    </section>
  );
}
