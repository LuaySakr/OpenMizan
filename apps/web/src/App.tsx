import { useEffect, useMemo, useState } from "react";
import type { CoverageFamilyEntry, DemoIndex, EvaluationReport, IndexItem, Lang } from "./types";
import { t } from "./i18n/messages";
import {
  FALLBACK_COVERAGE_FAMILIES,
  checkApiHealth,
  fetchCoverageRegistry,
  loadReportBySlug,
  loadStaticIndex,
  lookupStockLive,
  searchInstrumentsApi,
} from "./lib/api";
import { Bdi } from "./components/Bdi";
import { ReportView } from "./components/ReportView";
import { StatusBadge } from "./components/StatusBadge";

type Page = "home" | "market" | "methodology" | "limitations" | "corrections" | "donation";

interface AppProps {
  donationUrl?: string;
}

interface ParsedRoute {
  page: Page;
  slug: string | null;
  stock: string | null;
}

function parseRoute(pathname: string): ParsedRoute {
  const clean = pathname.replace(/\/+$/, "") || "/";
  if (clean === "/market") return { page: "market", slug: null, stock: null };
  if (clean === "/methodology") return { page: "methodology", slug: null, stock: null };
  if (clean === "/limitations") return { page: "limitations", slug: null, stock: null };
  if (clean === "/corrections") return { page: "corrections", slug: null, stock: null };
  if (clean === "/donation") return { page: "donation", slug: null, stock: null };
  if (clean.startsWith("/report/")) {
    return { page: "home", slug: decodeURIComponent(clean.slice("/report/".length)), stock: null };
  }
  if (clean.startsWith("/stock/")) {
    return { page: "home", slug: null, stock: decodeURIComponent(clean.slice("/stock/".length)) };
  }
  return { page: "home", slug: null, stock: null };
}

function pushPath(path: string) {
  if (typeof window !== "undefined" && window.location.pathname !== path) {
    window.history.pushState({}, "", path);
  }
}

export function App({ donationUrl }: AppProps) {
  const initialRoute =
    typeof window !== "undefined" ? parseRoute(window.location.pathname) : { page: "home" as Page, slug: null, stock: null };

  const [lang, setLang] = useState<Lang>("en");
  const [page, setPage] = useState<Page>(initialRoute.page);
  const [query, setQuery] = useState("");
  const [micFilter, setMicFilter] = useState("ALL");
  const [verdictFilter, setVerdictFilter] = useState("ALL");
  const [index, setIndex] = useState<DemoIndex | null>(null);
  const [apiAvailable, setApiAvailable] = useState(false);
  const [liveSecEnabled, setLiveSecEnabled] = useState(false);
  const [liveResults, setLiveResults] = useState<IndexItem[] | null>(null);
  const [universeSize, setUniverseSize] = useState(0);
  const [coverageFamilies, setCoverageFamilies] = useState<CoverageFamilyEntry[]>(FALLBACK_COVERAGE_FAMILIES);
  const [selectedSlug, setSelectedSlug] = useState<string | null>(initialRoute.slug);
  const [selectedStock, setSelectedStock] = useState<string | null>(initialRoute.stock);
  const [report, setReport] = useState<EvaluationReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const effectiveDonationUrl = (donationUrl ?? import.meta.env.VITE_DONATION_URL ?? "").trim();

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  }, [lang]);

  useEffect(() => {
    const onPop = () => {
      const r = parseRoute(window.location.pathname);
      setPage(r.page);
      setSelectedSlug(r.slug);
      setSelectedStock(r.stock);
      setError(null);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  useEffect(() => {
    let active = true;
    loadStaticIndex()
      .then((data) => {
        if (active) setIndex(data);
      })
      .catch(() => {
        if (active) setError(t(lang, "errorLoad"));
      });
    checkApiHealth().then((health) => {
      if (!active) return;
      setApiAvailable(health.apiAvailable);
      setLiveSecEnabled(health.liveSecEnabled);
      if (health.apiAvailable) {
        fetchCoverageRegistry(true).then((fams) => {
          if (active) setCoverageFamilies(fams);
        });
      }
    });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!apiAvailable || !query.trim()) {
      setLiveResults(null);
      return;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      searchInstrumentsApi(query, micFilter, 25)
        .then((res) => {
          if (!active) return;
          setLiveResults(res.items);
          setUniverseSize(res.universeSize);
          setLiveSecEnabled(res.liveSecEnabled);
        })
        .catch(() => {
          if (active) setLiveResults(null);
        });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [apiAvailable, query, micFilter]);

  useEffect(() => {
    if (!selectedSlug) return;
    let active = true;
    setLoading(true);
    setError(null);
    loadReportBySlug(selectedSlug, apiAvailable)
      .then((data) => {
        if (active) setReport(data);
      })
      .catch(() => {
        if (active) setError("Could not load instrument data.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedSlug, apiAvailable]);

  useEffect(() => {
    if (!selectedStock) return;
    let active = true;
    setLoading(true);
    setError(null);
    setReport(null);
    lookupStockLive(selectedStock)
      .then((data) => {
        if (active) setReport(data);
      })
      .catch((err: unknown) => {
        if (active) {
          const msg = err instanceof Error ? err.message : "Could not load instrument data.";
          setError(msg);
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedStock]);

  const staticFilteredItems: IndexItem[] = useMemo(() => {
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

  const displayedHomeItems: IndexItem[] = useMemo(() => {
    if (apiAvailable && query.trim() && liveResults !== null) {
      return liveResults;
    }
    return staticFilteredItems;
  }, [apiAvailable, query, liveResults, staticFilteredItems]);

  const uniqueMics = useMemo(
    () => Array.from(new Set((index?.items ?? []).map((i) => i.mic))).sort(),
    [index],
  );

  const openReport = (item: IndexItem) => {
    setError(null);
    if (item.slug && item.availability !== "ON_DEMAND_SEC") {
      setSelectedStock(null);
      setSelectedSlug(item.slug);
      setPage("home");
      pushPath(`/report/${encodeURIComponent(item.slug)}`);
    } else {
      setSelectedSlug(null);
      const target = item.symbol || item.cik || "";
      setSelectedStock(target);
      setPage("home");
      pushPath(`/stock/${encodeURIComponent(target)}`);
    }
  };

  const triggerDirectLookup = (raw: string) => {
    const target = raw.trim();
    if (!target) return;
    setError(null);
    setSelectedSlug(null);
    setSelectedStock(target.toUpperCase());
    setPage("home");
    pushPath(`/stock/${encodeURIComponent(target.toUpperCase())}`);
  };

  const clearSelection = (targetPage: Page, path: string, resetQuery = false) => {
    setSelectedSlug(null);
    setSelectedStock(null);
    setReport(null);
    setError(null);
    if (resetQuery) setQuery("");
    setPage(targetPage);
    pushPath(path);
  };

  const showingReport = Boolean((selectedSlug || selectedStock) && report);
  const directCandidate = query.trim().toUpperCase();

  return (
    <div className="app-shell" dir={lang === "ar" ? "rtl" : "ltr"}>
      <header className="site-header">
        <button
          type="button"
          className="brand-btn"
          data-testid="nav-home"
          onClick={() => clearSelection("home", "/", true)}
        >
          {t(lang, "appName")}
        </button>

        <nav className="top-nav" aria-label={lang === "ar" ? "التنقل الرئيسي" : "Main navigation"}>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-market"
            onClick={() => clearSelection("market", "/market", true)}
          >
            {t(lang, "marketList")}
          </button>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-methodology"
            onClick={() => clearSelection("methodology", "/methodology")}
          >
            {t(lang, "methodology")}
          </button>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-limitations"
            onClick={() => clearSelection("limitations", "/limitations")}
          >
            {lang === "ar" ? "القيود" : "Limitations"}
          </button>
          <button
            type="button"
            className="btn-link"
            data-testid="nav-corrections"
            onClick={() => clearSelection("corrections", "/corrections")}
          >
            {lang === "ar" ? "التصحيحات" : "Corrections"}
          </button>
          {effectiveDonationUrl ? (
            <button
              type="button"
              className="btn-link"
              onClick={() => clearSelection("donation", "/donation")}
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
        {(selectedSlug || selectedStock) && loading ? (
          <p className="muted" data-testid="loading-indicator">
            {selectedStock ? t(lang, "fetchingLive") : t(lang, "loading")}
          </p>
        ) : null}
        {error ? (
          <div className="card error-box" role="alert">
            {error}
          </div>
        ) : null}

        {showingReport && report ? (
          <ReportView
            key={report.identity.instrument_id}
            lang={lang}
            report={report}
            apiAvailable={apiAvailable}
            onReportUpdated={(next) => setReport(next)}
            onBack={() => clearSelection("home", "/")}
          />
        ) : page === "market" ? (
          <section className="card">
            <h1>{t(lang, "marketList")}</h1>
            <div className="manual-price-controls">
              <select
                value={micFilter}
                onChange={(e) => setMicFilter(e.target.value)}
                aria-label={lang === "ar" ? "تصفية حسب السوق" : "Filter by exchange MIC"}
                data-testid="market-mic-filter"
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
                data-testid="market-verdict-filter"
              >
                <option value="ALL">{lang === "ar" ? "كل النتائج" : "All Verdicts"}</option>
                <option value="PASS">PASS</option>
                <option value="FAIL">FAIL</option>
                <option value="PENDING_REVIEW">PENDING_REVIEW</option>
                <option value="INSUFFICIENT_DATA">INSUFFICIENT_DATA</option>
                <option value="UNSUPPORTED">UNSUPPORTED</option>
              </select>
            </div>
            <div className="results-list" style={{ maxWidth: "100%", marginTop: "0.9rem" }}>
              {staticFilteredItems.map((item) => (
                <button
                  key={item.slug ?? item.instrument_id}
                  type="button"
                  className="result-row"
                  onClick={() => openReport(item)}
                >
                  <div>
                    <strong>
                      <Bdi>{item.symbol}</Bdi>
                    </strong>{" "}
                    — {lang === "ar" && item.name_ar ? item.name_ar : item.name_en}
                    <div className="muted small">
                      <Bdi>{item.mic}</Bdi> · <Bdi>{item.instrument_family}</Bdi>
                      {item.data_origin === "DEMONSTRATION_FIXTURE_ONLY" ? (
                        <>
                          {" · "}
                          <span>{t(lang, "availabilityDemoFixture")}</span>
                        </>
                      ) : null}
                    </div>
                  </div>
                  {item.verdict ? <StatusBadge lang={lang} status={item.verdict} /> : null}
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
            <h2>{t(lang, "coverageHeading")}</h2>
            <div className="table-scroll">
              <table className="data-table" data-testid="coverage-matrix-table">
                <thead>
                  <tr>
                    <th>{lang === "ar" ? "الفئة" : "Family"}</th>
                    <th>{lang === "ar" ? "الحالة" : "Status"}</th>
                    <th>{lang === "ar" ? "المعيار" : "Standard"}</th>
                  </tr>
                </thead>
                <tbody>
                  {coverageFamilies.map((f) => (
                    <tr key={f.family}>
                      <td>
                        <Bdi>{f.family}</Bdi>
                      </td>
                      <td>
                        <Bdi>{f.evaluator_status}</Bdi>
                      </td>
                      <td>{f.authoritative_standard}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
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
            <p className="muted small" data-testid="api-mode-badge">
              {apiAvailable && liveSecEnabled
                ? `${t(lang, "liveModeBadge")}${universeSize > 0 ? ` (${universeSize.toLocaleString()} SEC issuers)` : ""}`
                : t(lang, "offlineModeBadge")}
            </p>

            <form
              className="search-form"
              onSubmit={(e) => {
                e.preventDefault();
                if (apiAvailable && liveSecEnabled && directCandidate) {
                  triggerDirectLookup(directCandidate);
                } else if (displayedHomeItems.length === 1) {
                  openReport(displayedHomeItems[0]);
                }
              }}
            >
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
              {apiAvailable && liveSecEnabled && directCandidate ? (
                <button
                  type="button"
                  className="btn-primary"
                  data-testid="direct-lookup-btn"
                  onClick={() => triggerDirectLookup(directCandidate)}
                >
                  {t(lang, "checkOnSec")}: <Bdi>{directCandidate}</Bdi>
                </button>
              ) : null}
            </form>

            <div className="results-list" aria-live="polite">
              {displayedHomeItems.length === 0 && index !== null ? (
                <p className="muted">{t(lang, "noResults")}</p>
              ) : (
                displayedHomeItems.map((item) => (
                  <button
                    key={item.slug ?? `${item.cik ?? item.instrument_id}-${item.symbol}`}
                    type="button"
                    className="result-row"
                    onClick={() => openReport(item)}
                  >
                    <div>
                      <strong>
                        <Bdi>{item.symbol}</Bdi>
                      </strong>{" "}
                      — {lang === "ar" && item.name_ar ? item.name_ar : item.name_en}
                      <div className="muted small">
                        <Bdi>{item.mic}</Bdi> · <Bdi>{item.instrument_family}</Bdi> ·{" "}
                        <span>
                          {item.data_origin === "DEMONSTRATION_FIXTURE_ONLY"
                            ? t(lang, "availabilityDemoFixture")
                            : item.availability === "ON_DEMAND_SEC"
                              ? t(lang, "availabilityOnDemand")
                              : t(lang, "availabilityPublished")}
                        </span>
                      </div>
                    </div>
                    {item.verdict ? (
                      <StatusBadge lang={lang} status={item.verdict} />
                    ) : (
                      <span className="badge badge-insufficient_data">
                        {t(lang, "checkOnSec")}
                      </span>
                    )}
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
