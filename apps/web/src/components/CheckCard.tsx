import { useState } from "react";
import type { CheckExplanation, Lang } from "../types";
import { t } from "../i18n/messages";
import { Bdi } from "./Bdi";
import { StatusBadge } from "./StatusBadge";

interface CheckCardProps {
  lang: Lang;
  check: CheckExplanation;
}

export function CheckCard({ lang, check }: CheckCardProps) {
  const [open, setOpen] = useState(false);

  return (
    <article className="check-card">
      <div className="check-header">
        <div>
          <h3>{check.title[lang]}</h3>
          <p className="muted">
            {t(lang, "clause")} <Bdi>{check.clause_id}</Bdi>
            {check.display_result ? (
              <>
                {" · "}
                <Bdi>{check.display_result}</Bdi>
              </>
            ) : null}
          </p>
        </div>
        <StatusBadge lang={lang} status={check.status} />
      </div>

      <p>{check.plain_rationale[lang]}</p>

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
            <div>
              <strong>{t(lang, "sourceLinks")}</strong>
              <ul className="evidence-list">
                {check.evidence_links.map((ev) => (
                  <li key={`${ev.fact_key}-${ev.period_end}`}>
                    <Bdi>{ev.fact_key}</Bdi>: <Bdi>{ev.display_value}</Bdi>{" "}
                    {ev.currency ? <Bdi>{ev.currency}</Bdi> : null} (
                    <Bdi>{ev.period_end}</Bdi>) —{" "}
                    {ev.locator.document_url.startsWith("http") ? (
                      <a href={ev.locator.document_url} target="_blank" rel="noreferrer">
                        <Bdi>{ev.locator.accession ?? ev.locator.document_url}</Bdi>
                      </a>
                    ) : (
                      <Bdi>{ev.locator.document_url}</Bdi>
                    )}
                    {ev.correction_id ? (
                      <>
                        {" ("}
                        {t(lang, "auditedCorrection")}: <Bdi>{ev.correction_id}</Bdi>
                        {ev.correction_reviewer ? (
                          <>
                            , {t(lang, "reviewerLabel")}: <Bdi>{ev.correction_reviewer}</Bdi>
                          </>
                        ) : null}
                        {")"}
                      </>
                    ) : null}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}
    </article>
  );
}
