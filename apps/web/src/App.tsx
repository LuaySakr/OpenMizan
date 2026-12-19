import { useEffect, useMemo, useState } from "react";
import type { DemoIndex, EvaluationReport, IndexItem, Lang } from "./types";
import { t } from "./i18n/messages";
import { Bdi } from "./components/Bdi";
import { ReportView } from "./components/ReportView";
import { StatusBadge } from "./components/StatusBadge";

type Page = "home" | "market" | "methodology" | "limitations" | "corrections" | "donation";

interface AppProps {
  donationUrl?: string;
}

export function App({ donationUrl }: AppProps) {
  const [lang, setLang] = useState<Lang>("en");
  const [page, setPage] = useState<Page>("home");
  const [query, setQuery] = useState("");
  const [micFilter, setMicFilter] = useState("ALL");
  const [verdictFilter, setVerdictFilter] = useState("ALL");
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
    return items.filter((item) => {
      const matchesQ =
        !q ||
        item.symbol.toLowerCase().includes(q) ||
        item.name_en.toLowerCase().includes(q) ||
        (item.name_ar ?? "").toLowerCase().includes(q);
      const matchesMic = micFilter === "ALL" || item.mic === micFilter;
      const matchesVerdict = verdictFilter === "ALL" || item.verdict === verdictFilter;
      return matchesQ && matchesMic && matchesVerdict;
    });
  }, [index, query, micFilter, verdictFilter]);

  const uniqueMics = useMemo(
    () => Array.from(new Set((index?.items ?? []).map((i) => i.mic))).sort(),
    [index],
  );

  const openReport = (slug: string) => {
    setSelectedSlug(slug);
    setPage("home");
  };

  return (
    <div className="app-shell" dir={lang === "ar" ? "rtl" : "ltr"}>
      <header className="site-header">
        <button
          type="button"
          className="brand-btn"
          data-testid="nav-home"
          onClick={() => {
            setSelectedSlug(null);
            setQuery("");
            setPage("home");
          }}
        >
          {t(lang, "appName")}
        </button>

        <nav className="top-nav" aria-label={lang === "ar" ? "التنقل الرئيسي" : "Main navigation"}>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-market"
            onClick={() => {
              setSelectedSlug(null);
              setQuery("");
              setPage("market");
            }}
          >
            {t(lang, "marketList")}
          </button>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-methodology"
            onClick={() => {
              setSelectedSlug(null);
              setPage("methodology");
            }}
          >
            {t(lang, "methodology")}
          </button>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-limitations"
            onClick={() => {
              setSelectedSlug(null);
              setPage("limitations");
            }}
          >
            {lang === "ar" ? "القيود" : "Limitations"}
          </button>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-corrections"
            onClick={() => {
              setSelectedSlug(null);
              setPage("corrections");
            }}
          >
            {lang === "ar" ? "التصحيحات" : "Corrections"}
          </button>
          {effectiveDonationUrl ? (
            <button
              type="button"
              className="btn-link"
              onClick={() => {
                setSelectedSlug(null);
                setPage("donation");
              }}
            >
              {t(lang, "donationLink")}
            </button>
          ) : null}
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setLang((prev) => (prev === "en" ? "ar" : "en"))}
            data-testid="lang-switch"
          >
            {t(lang, "langSwitch")}
          </button>
        </nav>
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
        ) : page === "market" ? (
          <section className="card">
            <h1>{t(lang, "marketList")}</h1>
            <div className="manual-price-controls">
              <select
                value={micFilter}
                onChange={(e) => setMicFilter(e.target.value)}
                aria-label={lang === "ar" ? "تصفية حسب السوق" : "Filter by exchange MIC"}
              >
                <option value="ALL">{lang === "ar" ? "كل الأسواق" : "All Venues"}</option>
                {uniqueMics.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
              <select
                value={verdictFilter}
                onChange={(e) => setVerdictFilter(e.target.value)}
                aria-label={lang === "ar" ? "تصفية حسب النتيجة" : "Filter by verdict"}
              >
                <option value="ALL">{lang === "ar" ? "كل النتائج" : "All Verdicts"}</option>
                <option value="FAIL">FAIL</option>
                <option value="PENDING_REVIEW">PENDING_REVIEW</option>
                <option value="INSUFFICIENT_DATA">INSUFFICIENT_DATA</option>
                <option value="UNSUPPORTED">UNSUPPORTED</option>
              </select>
            </div>
            <div className="results-list" style={{ maxWidth: "100%", marginTop: "0.9rem" }}>
              {filteredItems.map((item) => (
                <button
                  key={item.slug}
                  type="button"
                  className="result-row"
                  onClick={() => openReport(item.slug)}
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
              ))}
            </div>
          </section>
        ) : page === "methodology" ? (
          <section className="card">
            <h1>
              {lang === "ar"
                ? "المنهجية — المعيار الشرعي رقم 21 (AAOIFI)"
                : "Methodology — AAOIFI Shariah Standard No. 21"}
            </h1>
            <p>
              {lang === "ar"
                ? "يطبق ميزان المفتوح قواعد تصريحية حتمية دون أي ذكاء اصطناعي: سقف الدين بالفائدة 30%، سقف الودائع الربوية 30% بشكل مستقل، وسقف الدخل المحرم 5% بمقارنة عشرية دقيقة قبل التقريب."
                : "OpenMizan executes deterministic declarative rules with zero AI: separate 30% caps for interest-bearing debt and interest-bearing deposits, and a 5% prohibited income cap compared with exact Decimal arithmetic before display rounding."}
            </p>
            <p className="muted">
              <Bdi>https://estandards.aaoifi.com/aaoifi-standards/ss-21-financial-paper-shares-and-bonds</Bdi>
            </p>
          </section>
        ) : page === "limitations" ? (
          <section className="card">
            <h1>{lang === "ar" ? "القيود والإفصاحات" : "Limitations & Disclosures"}</h1>
            <p>
              {lang === "ar"
                ? "لا يقدم ميزان المفتوح فتوى شرعية أو شهادة اعتماد أو نصيحة استثمارية. كما أن البيانات المفقودة تبقى غير محسومة ولا تُعد اجتيازاً أبداً."
                : "OpenMizan issues no fatwa, Shariah certification, or investment advice. Missing evidence stays unresolved and never produces a PASS."}
            </p>
          </section>
        ) : page === "corrections" ? (
          <section className="card">
            <h1>{lang === "ar" ? "آلية التصحيح الموثقة" : "Auditable Corrections Process"}</h1>
            <p>
              {lang === "ar"
                ? "لا توجد تعديلات صامتة. تمر كل عملية تصحيح عبر ملف دليل مراجَع في طلب سحب (pull request) مع مراجع مستقل ومصدر موثق."
                : "No silent overrides are permitted. Every evidence correction requires a validated JSON file submitted and independently reviewed via pull request with verifiable primary provenance."}
            </p>
          </section>
        ) : page === "donation" && effectiveDonationUrl ? (
          <section className="card">
            <h1>{t(lang, "donationLink")}</h1>
            <p>
              <a href={effectiveDonationUrl} target="_blank" rel="noreferrer">
                <Bdi>{effectiveDonationUrl}</Bdi>
              </a>
            </p>
          </section>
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
                    onClick={() => openReport(item.slug)}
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
