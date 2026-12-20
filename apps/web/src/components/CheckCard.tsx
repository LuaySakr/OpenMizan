import { useEffect, useState } from "react";
import type { CheckExplanation, EvidenceLink, Lang } from "../types";
import { t } from "../i18n/messages";
import { Bdi } from "./Bdi";
import { StatusBadge } from "./StatusBadge";

interface CheckCardProps {
  lang: Lang;
  check: CheckExplanation;
  forceOpen?: boolean | null;
  toggleVersion?: number;
}

function groupExactDecimal(raw: string): string {
  const neg = raw.startsWith("-");
  const body = neg ? raw.slice(1) : raw;
  const [intPart, fracPart] = body.split(".");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  const rebuilt = fracPart !== undefined ? `${grouped}.${fracPart}` : grouped;
  return neg ? `-${rebuilt}` : rebuilt;
}

function factLabel(lang: Lang, key: string): string {
  const msgKey = `fact_${key}`;
  const translated = t(lang, msgKey);
  return translated === msgKey ? key : translated;
}

function formatPrimaryValue(
  lang: Lang,
  ev: EvidenceLink,
): { compact: string; exact: string | null } {
  if (ev.display_value === "True" || ev.display_value === "False") {
    const orig = ev.original_value?.trim();
    if (orig && !/^(true|false)$/i.test(orig)) {
      return { compact: orig, exact: null };
    }
    if (ev.is_verified === false) {
      return { compact: t(lang, "unverifiedCuePill"), exact: null };
    }
    return {
      compact: t(lang, ev.display_value === "True" ? "boolPassLabel" : "boolFailLabel"),
      exact: null,
    };
  }
  const ccy = ev.currency ? ` ${ev.currency}` : "";
  if (/^-?\d+(\.\d+)?$/.test(ev.display_value)) {
    const num = Number(ev.display_value);
    const exact = `${groupExactDecimal(ev.display_value)}${ccy}`;
    if (Number.isFinite(num)) {
      const abs = Math.abs(num);
      if (abs >= 1_000_000_000) {
        return { compact: `${(num / 1_000_000_000).toFixed(2)}B${ccy}`, exact };
      }
      if (abs >= 1_000_000) {
        return { compact: `${(num / 1_000_000).toFixed(2)}M${ccy}`, exact };
      }
    }
    return { compact: exact, exact: null };
  }
  return { compact: `${ev.display_value}${ccy}`, exact: null };
}

function formatCheckDisplayResult(lang: Lang, raw: string | null | undefined): string | null {
  if (!raw) return null;
  if (raw === "True") return t(lang, "boolPassLabel");
  if (raw === "False") return t(lang, "boolFailLabel");
  return raw;
}

function stripExcerpt(text: string, maxLen = 150): string {
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen).trimEnd()}…`;
}

export function CheckCard({ lang, check, forceOpen = null, toggleVersion = 0 }: CheckCardProps) {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (forceOpen !== null) {
      setOpen(forceOpen);
    }
  }, [forceOpen, toggleVersion]);

  const headerResult = formatCheckDisplayResult(lang, check.display_result);

  return (
    <article className="check-card" data-testid={`check-card-${check.check_id}`}>
      <div className="check-header">
        <div>
          <h3>{check.title[lang]}</h3>
          <p className="muted">
            {t(lang, "clause")} <Bdi>{check.clause_id}</Bdi>
            {headerResult ? (
              <>
                {" · "}
                <Bdi>{headerResult}</Bdi>
              </>
            ) : null}
          </p>
        </div>
        <StatusBadge lang={lang} status={check.status} />
      </div>

      <p>{check.plain_rationale[lang]}</p>

      {check.evidence_links.length > 0 ? (
        <div className="stock-data-strip" data-testid="check-stock-summary">
          {check.evidence_links.map((ev) => {
            const valInfo = formatPrimaryValue(lang, ev);
            const noteText = ev.detail_note?.[lang] ?? null;
            const formBadge =
              ev.locator.filing_form === "AUDITED_CORRECTION"
                ? lang === "ar"
                  ? "إفصاح مراجَع"
                  : "Reviewed Filing"
                : ev.locator.filing_form === "MANUAL_PRICE"
                  ? lang === "ar"
                    ? "سعر محلي"
                    : "Manual Price"
                  : ev.locator.filing_form ?? (lang === "ar" ? "مرجع" : "Ref");
            return (
              <div
                key={`strip-${ev.fact_key}-${ev.period_end}-${ev.correction_id ?? ev.locator.accession ?? ""}`}
                className="stock-strip-row"
              >
                <div className="stock-strip-main">
                  <strong>{factLabel(lang, ev.fact_key)}:</strong>{" "}
                  <Bdi>{valInfo.compact}</Bdi>
                  {noteText ? <p className="stock-strip-note">{stripExcerpt(noteText)}</p> : null}
                </div>
                {ev.locator.document_url.startsWith("http") ? (
                  <a
                    className="ref-chip"
                    href={ev.locator.document_url}
                    target="_blank"
                    rel="noreferrer"
                  >
                    <Bdi>{`${formBadge} · ${ev.period_end}`}</Bdi> ↗
                  </a>
                ) : (
                  <span className="ref-chip">
                    <Bdi>{`${formBadge} · ${ev.period_end}`}</Bdi>
                  </span>
                )}
              </div>
            );
          })}
        </div>
      ) : null}

      <button
        type="button"
        className="btn-link"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? t(lang, "hideEvidence") : t(lang, "showEvidence")}
      </button>

      {open ? (
        <div className="evidence-panel">
          <dl className="evidence-dl">
            <dt>{t(lang, "formula")}</dt>
            <dd>
              <Bdi>{check.symbolic_formula}</Bdi>
            </dd>
            <dt>{t(lang, "substituted")}</dt>
            <dd>
              <Bdi>{check.substituted_formula}</Bdi>
            </dd>
            {check.threshold_display ? (
              <>
                <dt>{t(lang, "threshold")}</dt>
                <dd>
                  <Bdi>{check.threshold_display}</Bdi>
                </dd>
              </>
            ) : null}
            <dt>{t(lang, "assumptions")}</dt>
            <dd>{check.assumptions[lang]}</dd>
            <dt>{t(lang, "clause")}</dt>
            <dd>
              <a href={check.clause_url} target="_blank" rel="noreferrer">
                <Bdi>{check.clause_url}</Bdi>
              </a>
            </dd>
          </dl>

          {check.unresolved_facts.length > 0 ? (
            <p className="muted">
              <strong>{t(lang, "unresolvedFacts")}:</strong>{" "}
              <Bdi>{check.unresolved_facts.join(", ")}</Bdi>
            </p>
          ) : null}

          {check.evidence_links.length > 0 ? (
            <div className="evidence-match-section">
              <strong>{t(lang, "sourceLinks")}</strong>
              <div className="evidence-match-list" data-testid="evidence-match-list">
                {check.evidence_links.map((ev) => {
                  const valInfo = formatPrimaryValue(lang, ev);
                  const isVerified = ev.is_verified !== false;
                  const periodRange = ev.period_start
                    ? `${ev.period_start}..${ev.period_end}`
                    : ev.period_end;
                  const showOrig =
                    Boolean(ev.original_value) &&
                    ev.original_value !== ev.display_value &&
                    ev.original_value !== valInfo.compact &&
                    !/^-?\d+(\.\d+)?$/.test(ev.original_value ?? "");
                  return (
                    <div
                      key={`${ev.fact_key}-${ev.period_end}-${ev.correction_id ?? ev.locator.accession ?? ""}`}
                      className="evidence-item-card"
                    >
                      <div className="evidence-match-grid">
                        <div className="evidence-col">
                          <div className="evidence-col-heading">
                            <span>{t(lang, "stockDataHeading")}</span>
                            <span
                              className={`verify-pill ${isVerified ? "verify-pill-verified" : "verify-pill-cue"}`}
                            >
                              {isVerified ? t(lang, "verifiedPill") : t(lang, "unverifiedCuePill")}
                            </span>
                          </div>
                          <div>
                            <strong>{factLabel(lang, ev.fact_key)}</strong>
                          </div>
                          <div className="evidence-code">
                            <Bdi>{ev.fact_key}</Bdi>
                          </div>
                          <p className="evidence-value-strong">
                            <Bdi>{valInfo.compact}</Bdi>
                          </p>
                          {valInfo.exact ? (
                            <p className="muted small">
                              {t(lang, "exactFilingValue")}: <Bdi>{valInfo.exact}</Bdi>
                            </p>
                          ) : null}
                          {showOrig ? (
                            <p className="muted small">
                              <Bdi>{ev.original_value}</Bdi>
                            </p>
                          ) : null}
                          {ev.detail_note?.[lang] ? (
                            <p className="evidence-note-text">{ev.detail_note[lang]}</p>
                          ) : null}
                        </div>

                        <div className="evidence-col">
                          <div className="evidence-col-heading">
                            <span>{t(lang, "primaryReferenceHeading")}</span>
                          </div>
                          <dl className="ref-meta-dl">
                            {ev.locator.filing_form ? (
                              <>
                                <dt>{t(lang, "filingFormLabel")}</dt>
                                <dd>
                                  <Bdi>{ev.locator.filing_form}</Bdi>
                                </dd>
                              </>
                            ) : null}
                            <dt>{t(lang, "periodLabel")}</dt>
                            <dd>
                              <Bdi>{periodRange}</Bdi>
                            </dd>
                            <dt>{t(lang, "filedDateLabel")}</dt>
                            <dd>
                              <Bdi>{ev.filed_date}</Bdi>
                            </dd>
                            {ev.locator.section ? (
                              <>
                                <dt>{t(lang, "sectionLocatorLabel")}</dt>
                                <dd>
                                  <Bdi>{ev.locator.section}</Bdi>
                                </dd>
                              </>
                            ) : null}
                            {ev.locator.xbrl_concept ? (
                              <>
                                <dt>{t(lang, "xbrlTagLabel")}</dt>
                                <dd className="evidence-code">
                                  <Bdi>{ev.locator.xbrl_concept}</Bdi>
                                  {ev.locator.xbrl_context ? (
                                    <>
                                      {" "}
                                      (<Bdi>{ev.locator.xbrl_context}</Bdi>)
                                    </>
                                  ) : null}
                                </dd>
                              </>
                            ) : null}
                            {ev.locator.accession ? (
                              <>
                                <dt>{t(lang, "accessionLabel")}</dt>
                                <dd>
                                  <Bdi>{ev.locator.accession}</Bdi>
                                </dd>
                              </>
                            ) : null}
                            {ev.correction_id ? (
                              <>
                                <dt>{t(lang, "auditedCorrection")}</dt>
                                <dd>
                                  <Bdi>{ev.correction_id}</Bdi>
                                  {ev.correction_reviewer ? (
                                    <>
                                      {" · "}
                                      {t(lang, "reviewerLabel")}:{" "}
                                      <Bdi>{ev.correction_reviewer}</Bdi>
                                    </>
                                  ) : null}
                                </dd>
                              </>
                            ) : null}
                            <dt>{t(lang, "snapshotHashLabel")}</dt>
                            <dd>
                              <span className="evidence-code" title={ev.snapshot_sha256}>
                                <Bdi>{ev.snapshot_sha256.slice(0, 12)}…</Bdi>
                              </span>
                            </dd>
                          </dl>
                          <div className="ref-actions">
                            {ev.locator.document_url.startsWith("http") ? (
                              <a
                                className="ref-chip"
                                href={ev.locator.document_url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                {t(lang, "openPrimaryFiling")} ↗
                              </a>
                            ) : (
                              <span className="evidence-code">
                                <Bdi>{ev.locator.document_url}</Bdi>
                              </span>
                            )}
                            {ev.correction_pr_url?.startsWith("http") ? (
                              <a
                                className="ref-chip"
                                href={ev.correction_pr_url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                {t(lang, "viewCorrectionPr")} ↗
                              </a>
                            ) : null}
                          </div>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
