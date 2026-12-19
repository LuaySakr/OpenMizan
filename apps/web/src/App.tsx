import { useEffect, useMemo, useState } from "react";
import type { DemoIndex, EvaluationReport, IndexItem, Lang } from "./types";
import { t } from "./i18n/messages";
import { Bdi } from "./components/Bdi";
import { ReportView } from "./components/ReportView";
import { StatusBadge } from "./components/StatusBadge";

interface AppProps {
  donationUrl?: string;
}

export function App({ donationUrl }: AppProps) {
  const [lang, setLang] = useState<Lang>("en");
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState<DemoIndex | null>(null);
  const [selectedSlug, setSelectedSlug] = useState<string | null>(null);
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const effectiveDonationUrl = (donationUrl ?? import.meta.env.VITE_DONATION_URL ?? "").trim();

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  }, [lang]);

  useEffect(() => {
    fetch("/data/index.json")
      .then((res) => {
        if (!res.ok) throw new Error("index fetch failed");
        return res.json() as Promise<DemoIndex>;
      })
      .then((data) => setIndex(data))
      .catch(() => setError(t(lang, "errorLoad")));
  }, [lang]);

  useEffect(() => {
    if (!selectedSlug) {
      setReport(null);
      return;
    }
    setLoading(true);
    setError(null);
    fetch(`/data/reports/${selectedSlug}.json`)
      .then((res) => {
        if (!res.ok) throw new Error("report fetch failed");
        return res.json() as Promise<EvaluationReport>;
      })
      .then((data) => setReport(data))
      .catch(() => setError(t(lang, "errorLoad")))
      .finally(() => setLoading(false));
  }, [selectedSlug, lang]);

  const filteredItems: IndexItem[] = useMemo(() => {
    const items = index?.items ?? [];
    const q = query.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (item) =>
        item.symbol.toLowerCase().includes(q) ||
        item.name_en.toLowerCase().includes(q) ||
        (item.name_ar ?? "").toLowerCase().includes(q),
    );
  }, [index, query]);

  return (
    <div className="app-shell" dir={lang === "ar" ? "rtl" : "ltr"}>
      <header className="site-header">
        <button
          type="button"
          className="brand-btn"
          onClick={() => setSelectedSlug(null)}
        >
          {t(lang, "appName")}
        </button>
        <div className="header-actions">
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setLang((prev) => (prev === "en" ? "ar" : "en"))}
            data-testid="lang-switch"
          >
            {t(lang, "langSwitch")}
          </button>
        </div>
      </header>

      <main className="main-container">
        {selectedSlug && loading ? <p className="muted">{t(lang, "loading")}</p> : null}
        {error ? (
          <div className="card error-box" role="alert">
            {error}
          </div>
        ) : null}

        {selectedSlug && report ? (
          <ReportView lang={lang} report={report} onBack={() => setSelectedSlug(null)} />
        ) : (
          <section className="home-hero">
            <h1>{t(lang, "appName")}</h1>
            <p className="tagline">{t(lang, "tagline")}</p>

            <label htmlFor="instrument-search" className="sr-only">
              {t(lang, "searchLabel")}
            </label>
            <input
              id="instrument-search"
              type="search"
              className="search-input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t(lang, "searchPlaceholder")}
            />

            <div className="results-list" aria-live="polite">
              {filteredItems.length === 0 && index !== null ? (
                <p className="muted">{t(lang, "noResults")}</p>
              ) : (
                filteredItems.map((item) => (
                  <button
                    key={item.slug}
                    type="button"
                    className="result-row"
                    onClick={() => setSelectedSlug(item.slug)}
                  >
                    <div>
                      <strong>
                        <Bdi>{item.symbol}</Bdi>
                      </strong>{" "}
                      — {lang === "ar" && item.name_ar ? item.name_ar : item.name_en}
                      <div className="muted small">
                        <Bdi>{item.mic}</Bdi> · <Bdi>{item.instrument_family}</Bdi>
                      </div>
                    </div>
                    <StatusBadge lang={lang} status={item.verdict} />
                  </button>
                ))
              )}
            </div>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <span className="muted small">
          {t(lang, "appName")} · Deterministic, zero-AI evaluation
        </span>
        {effectiveDonationUrl ? (
          <a
            href={effectiveDonationUrl}
            target="_blank"
            rel="noreferrer"
            className="donation-link"
            data-testid="donation-link"
          >
            {t(lang, "donationLink")}
          </a>
        ) : null}
      </footer>
    </div>
  );
}
