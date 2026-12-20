import type {
  CoverageFamilyEntry,
  DcfComputationResponse,
  DcfSensitivityCell,
  DemoIndex,
  EvaluationReport,
  IndexItem,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");

export const FALLBACK_COVERAGE_FAMILIES: CoverageFamilyEntry[] = [
  {
    family: "COMMON_EQUITY",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 21 (3/4/1-6, 3/19)",
    summary: {
      en: "Ordinary equity evaluated under declarative AAOIFI SS 21 rules.",
      ar: "أسهم عادية تُقيّم وفق قواعد المعيار الشرعي ٢١ التصريحية.",
    },
  },
  {
    family: "PREFERRED_SHARE",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 21 (2/6)",
    summary: {
      en: "Fixed dividend / liquidation preference fails structurally.",
      ar: "الأسهم الممتازة ذات الأرباح المضمونة تفشل هيكلياً.",
    },
  },
  {
    family: "ADR",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 21 + Depositary",
    summary: {
      en: "Checks underlying issuer, share class, ratio & currency.",
      ar: "يتحقق من المُصدِر الأساسي وفئة السهم والنسبة والعملة.",
    },
  },
  {
    family: "REIT",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 21 Real Estate",
    summary: {
      en: "Property-operating activity plus tenant/interest screening.",
      ar: "يتحقق من النشاط العقاري وإيرادات الإيجار والفوائد.",
    },
  },
  {
    family: "ETF",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "SS 21 Principles + NPORT-P",
    summary: {
      en: "Structural mandate/leverage/lending checks + un-normalized look-through.",
      ar: "فحوص هيكلية وتحليل مقتنيات دون تطبيع المجهول.",
    },
  },
  {
    family: "MUTUAL_FUND",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "SS 21 Principles + NPORT-P",
    summary: {
      en: "Structural fund checks + holdings look-through.",
      ar: "فحوص هيكلية للصندوق المشترك وتحليل المقتنيات.",
    },
  },
  {
    family: "CLOSED_END_FUND",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "SS 21 Principles + NPORT-P",
    summary: {
      en: "Structural checks including debt/preferred leverage.",
      ar: "فحوص هيكلية تشمل الرافعة والاقتراض.",
    },
  },
  {
    family: "CONVENTIONAL_BOND",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 21 (Section 4)",
    summary: {
      en: "Interest-bearing debt obligation fails structurally.",
      ar: "السندات التقليدية ذات الفائدة تفشل هيكلياً.",
    },
  },
  {
    family: "LEVERAGED_INVERSE_ETF",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 20 / SS 21",
    summary: {
      en: "Embedded leverage/swaps/shorting fail structurally.",
      ar: "صناديق الرافعة والعكسية تفشل هيكلياً.",
    },
  },
  {
    family: "ETN",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 21 (Section 4)",
    summary: {
      en: "Unsecured debt note obligation fails structurally.",
      ar: "السندات المتداولة غير المضمونة تفشل هيكلياً.",
    },
  },
  {
    family: "OPTION",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 20 / SS 21",
    summary: {
      en: "Conventional options fail structurally.",
      ar: "عقود الخيارات التقليدية تفشل هيكلياً.",
    },
  },
  {
    family: "FUTURE",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "AAOIFI SS 20 / SS 21",
    summary: {
      en: "Conventional futures fail structurally.",
      ar: "عقود المستقبلية التقليدية تفشل هيكلياً.",
    },
  },
  {
    family: "UNIT",
    evaluator_status: "IMPLEMENTED",
    authoritative_standard: "Composite Decomposition",
    summary: {
      en: "Decomposes into equity + attached warrant/right.",
      ar: "يفكك الوحدة إلى سهم ومكون مرفق.",
    },
  },
  {
    family: "WARRANT",
    evaluator_status: "UNSUPPORTED",
    authoritative_standard: "Open task",
    summary: { en: "Standalone warrants remain unsupported.", ar: "شهادات الضمان غير مدعومة حالياً." },
  },
  {
    family: "RIGHT",
    evaluator_status: "UNSUPPORTED",
    authoritative_standard: "Open task",
    summary: { en: "Subscription rights remain unsupported.", ar: "حقوق الاكتتاب غير مدعومة حالياً." },
  },
  {
    family: "SUKUK",
    evaluator_status: "UNSUPPORTED",
    authoritative_standard: "AAOIFI SS 17 / SS 62 (pending)",
    summary: {
      en: "Awaiting Shariah certificate & trust-deed ingestion.",
      ar: "بانتظار استخلاص الشهادة الشرعية وعقد الأمانة.",
    },
  },
  {
    family: "OTHER_EXCHANGE_TRADED",
    evaluator_status: "UNSUPPORTED",
    authoritative_standard: "Open task",
    summary: { en: "Unclassified exchange-traded structure.", ar: "هيكلة أداة غير مصنفة بعد." },
  },
];

export interface HealthResult {
  apiAvailable: boolean;
  liveSecEnabled: boolean;
}

export async function checkApiHealth(): Promise<HealthResult> {
  try {
    const res = await fetch(`${API_BASE}/health`);
    if (!res.ok) return { apiAvailable: false, liveSecEnabled: false };
    const data = (await res.json()) as { status?: string; live_sec_enabled?: boolean };
    return {
      apiAvailable: data.status === "ok",
      liveSecEnabled: Boolean(data.live_sec_enabled),
    };
  } catch {
    return { apiAvailable: false, liveSecEnabled: false };
  }
}

export async function loadStaticIndex(): Promise<DemoIndex> {
  const res = await fetch("/data/index.json");
  if (!res.ok) throw new Error("index fetch failed");
  return (await res.json()) as DemoIndex;
}

export async function searchInstrumentsApi(
  query: string,
  mic: string,
  limit = 25,
): Promise<{ items: IndexItem[]; universeSize: number; liveSecEnabled: boolean }> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("q", query.trim());
  if (mic && mic !== "ALL") params.set("mic", mic);
  params.set("limit", String(limit));
  const res = await fetch(`${API_BASE}/v1/search?${params.toString()}`);
  if (!res.ok) throw new Error(`search_failed_${res.status}`);
  const data = (await res.json()) as {
    items: IndexItem[];
    universe_size?: number;
    live_sec_enabled?: boolean;
  };
  return {
    items: data.items ?? [],
    universeSize: data.universe_size ?? 0,
    liveSecEnabled: Boolean(data.live_sec_enabled),
  };
}

export async function loadReportBySlug(slug: string, apiAvailable: boolean): Promise<EvaluationReport> {
  if (apiAvailable) {
    try {
      const apiRes = await fetch(`${API_BASE}/v1/reports/${encodeURIComponent(slug)}`);
      if (apiRes.ok) return (await apiRes.json()) as EvaluationReport;
    } catch {
      // fall through to static bundle
    }
  }
  const res = await fetch(`/data/reports/${encodeURIComponent(slug)}.json`);
  if (!res.ok) throw new Error("report fetch failed");
  return (await res.json()) as EvaluationReport;
}

export interface RulesetOption {
  ruleset_id: string;
  rule_version: string;
  standard_name: { en: string; ar: string };
  disclaimer: { en: string; ar: string };
  mandatory_check_count: number;
  is_default: boolean;
}

export const FALLBACK_RULESETS: RulesetOption[] = [
  {
    ruleset_id: "aaoifi-ss21",
    rule_version: "aaoifi-ss21-2026.1",
    standard_name: {
      en: "Strict AAOIFI SS 21 (6 Checks)",
      ar: "المعيار الشرعي ٢١ الصارم (6 فحوص)",
    },
    disclaimer: {
      en: "Full AAOIFI SS 21 checks; unverified charter, activity, footnote revenue, or tradability stay PENDING_REVIEW.",
      ar: "فحوص المعيار ٢١ الكاملة؛ تبقى الشروط غير الموثقة بانتظار المراجعة.",
    },
    mandatory_check_count: 6,
    is_default: true,
  },
  {
    ruleset_id: "sec-quant-ss21",
    rule_version: "sec-quant-ss21-2026.1",
    standard_name: {
      en: "SEC Quantitative-Only (4 Checks)",
      ar: "الفحص الكمي من إفصاحات SEC (4 فحوص)",
    },
    disclaimer: {
      en: "Evaluates machine-readable SEC XBRL ratios and SIC cue only; excludes charter, footnote non-interest revenue, and legal tradability.",
      ar: "يقيّم نسب XBRL ورمز القطاع من SEC فقط دون عقد التأسيس أو الإيضاحات أو قابلية التداول.",
    },
    mandatory_check_count: 4,
    is_default: false,
  },
];

export async function fetchRulesetsApi(apiAvailable: boolean): Promise<RulesetOption[]> {
  if (!apiAvailable) return FALLBACK_RULESETS;
  try {
    const res = await fetch(`${API_BASE}/v1/rulesets`);
    if (!res.ok) return FALLBACK_RULESETS;
    const data = (await res.json()) as { rulesets?: RulesetOption[] };
    return data.rulesets && data.rulesets.length > 0 ? data.rulesets : FALLBACK_RULESETS;
  } catch {
    return FALLBACK_RULESETS;
  }
}

export async function lookupStockLive(
  symbolOrCik: string,
  manualPrice?: string,
  manualPriceDate?: string,
  rulesetId?: string,
): Promise<EvaluationReport> {
  const params = new URLSearchParams();
  if (manualPrice && manualPrice.trim()) params.set("manual_price", manualPrice.trim());
  if (manualPriceDate && manualPriceDate.trim()) params.set("manual_price_date", manualPriceDate.trim());
  if (rulesetId && rulesetId.trim()) params.set("ruleset_id", rulesetId.trim());
  const qs = params.toString();
  const res = await fetch(
    `${API_BASE}/v1/lookup/${encodeURIComponent(symbolOrCik.trim())}${qs ? `?${qs}` : ""}`,
  );
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = (await res.json()) as { detail?: string; error?: string };
      detail = errBody.detail ?? errBody.error ?? detail;
    } catch {
      // ignore body parse failure
    }
    throw new Error(detail);
  }
  return (await res.json()) as EvaluationReport;
}

export async function evaluateManualPriceApi(
  symbolOrCik: string,
  manualPrice: string,
  manualPriceDate: string,
  rulesetId?: string,
): Promise<EvaluationReport> {
  const res = await fetch(`${API_BASE}/v1/evaluate/manual-price`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      symbol_or_cik: symbolOrCik,
      manual_price: manualPrice,
      manual_price_date: manualPriceDate,
      ...(rulesetId ? { ruleset_id: rulesetId } : {}),
    }),
  });
  if (!res.ok) throw new Error(`manual_price_failed_${res.status}`);
  return (await res.json()) as EvaluationReport;
}

export interface DcfRequestInput {
  currency: string;
  baseFcff: number;
  growthRate: number;
  wacc: number;
  terminalGrowth: number;
  dilutedShares: number;
  totalDebt: number;
  cash: number;
  datedPrice?: number | null;
}

export function computeClientDcfFallback(input: DcfRequestInput): DcfComputationResponse {
  const { currency, baseFcff, growthRate, wacc, terminalGrowth, dilutedShares, totalDebt, cash } = input;
  const calc = (w: number, tg: number): { ev: number; eq: number; vps: number } | null => {
    if (w <= 0 || w <= tg || dilutedShares <= 0 || baseFcff <= 0) return null;
    let pvSum = 0;
    let fcff = baseFcff;
    for (let t = 1; t <= 5; t++) {
      fcff *= 1 + growthRate;
      pvSum += fcff / Math.pow(1 + w, t);
    }
    const tv = (fcff * (1 + tg)) / (w - tg);
    const pvTv = tv / Math.pow(1 + w, 5);
    const ev = pvSum + pvTv;
    const eq = ev - totalDebt + cash;
    return { ev, eq, vps: eq / dilutedShares };
  };

  const base = calc(wacc, terminalGrowth);
  if (!base) {
    throw new Error("Invalid DCF assumptions: require WACC > terminal growth > -1, positive FCFF & shares.");
  }
  const wDeltas = [-0.02, -0.01, 0, 0.01, 0.02];
  const gDeltas = [-0.01, -0.005, 0, 0.005, 0.01];
  const cells: DcfSensitivityCell[] = [];
  const validVps: number[] = [];
  for (const dw of wDeltas) {
    for (const dg of gDeltas) {
      const cw = Number((wacc + dw).toFixed(4));
      const cg = Number((terminalGrowth + dg).toFixed(4));
      const res = calc(cw, cg);
      if (!res) {
        cells.push({
          wacc: cw.toFixed(4),
          terminal_growth: cg.toFixed(4),
          value_per_share: null,
          invalid_reason: "WACC <= g or non-positive",
        });
      } else {
        validVps.push(res.vps);
        cells.push({
          wacc: cw.toFixed(4),
          terminal_growth: cg.toFixed(4),
          value_per_share: res.vps.toFixed(2),
        });
      }
    }
  }
  let band = "NO_PRICE_SUPPLIED";
  if (input.datedPrice && input.datedPrice > 0 && validVps.length > 0) {
    const lo = Math.min(...validVps);
    const hi = Math.max(...validVps);
    if (input.datedPrice < lo) band = "BELOW_ESTIMATED_RANGE";
    else if (input.datedPrice > hi) band = "ABOVE_ESTIMATED_RANGE";
    else band = "WITHIN_ESTIMATED_RANGE";
  }
  return {
    scenario_name: "browser-preview",
    currency,
    enterprise_value: base.ev.toFixed(2),
    equity_value: base.eq.toFixed(2),
    diluted_shares: String(dilutedShares),
    value_per_share: base.vps.toFixed(2),
    sensitivity_matrix: cells,
    conditional_band: band,
  };
}

export async function computeDcfApi(
  input: DcfRequestInput,
  apiAvailable: boolean,
): Promise<DcfComputationResponse> {
  if (apiAvailable) {
    try {
      const res = await fetch(`${API_BASE}/v1/valuation/dcf`, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          scenario_name: "user-interactive",
          currency: input.currency,
          base_fcff: String(input.baseFcff),
          projected_growth_rates: Array(5).fill(String(input.growthRate)),
          wacc: String(input.wacc),
          terminal_growth: String(input.terminalGrowth),
          total_debt: String(input.totalDebt),
          cash_and_equivalents: String(input.cash),
          diluted_shares: String(input.dilutedShares),
          dated_price: input.datedPrice ? String(input.datedPrice) : null,
        }),
      });
      if (res.ok) {
        const data = (await res.json()) as Partial<DcfComputationResponse>;
        if (Array.isArray(data.sensitivity_matrix) && data.sensitivity_matrix.length > 0) {
          return data as DcfComputationResponse;
        }
      }
    } catch {
      // fall through to exact browser fallback
    }
  }
  return computeClientDcfFallback(input);
}

export async function fetchCoverageRegistry(apiAvailable: boolean): Promise<CoverageFamilyEntry[]> {
  if (!apiAvailable) return FALLBACK_COVERAGE_FAMILIES;
  try {
    const res = await fetch(`${API_BASE}/v1/instruments/coverage`);
    if (!res.ok) return FALLBACK_COVERAGE_FAMILIES;
    const data = (await res.json()) as { families?: CoverageFamilyEntry[] };
    return data.families && data.families.length > 0 ? data.families : FALLBACK_COVERAGE_FAMILIES;
  } catch {
    return FALLBACK_COVERAGE_FAMILIES;
  }
}
