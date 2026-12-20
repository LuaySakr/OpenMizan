import type { Lang } from "../types";

export const MESSAGES: Record<Lang, Record<string, string>> = {
  en: {
    appName: "OpenMizan",
    tagline:
      "Research exchange-traded instruments using reproducible, dated primary evidence — no account, no subscription, and no AI in evaluation.",
    searchPlaceholder: "Search symbol or issuer name (e.g., AAPL)",
    searchLabel: "Search instrument by symbol or name",
    langSwitch: "العربية",
    marketList: "Market List",
    methodology: "Methodology",
    backHome: "Back to Search",
    identityHeading: "Instrument Identity",
    screeningHeading: "Shariah Methodology Result",
    personalFitHeading: "Personal Exclusions (Separate)",
    personalFitNote: "Personal preferences run locally and never modify the base methodology verdict.",
    financialHeading: "Financial Health & Valuation (Separate)",
    financialNote: "Independent economic view — no effect on religious screening or personal fit.",
    evidenceCoverage: "Evidence Coverage",
    verifiedChecks: "Verified mandatory checks",
    priceChecks: "Price-dependent checks resolved",
    yes: "Yes",
    no: "No",
    downloadJson: "Download Evidence JSON",
    permanentUrl: "Permanent Report Path",
    manualPriceTitle: "Local Dated Share Price (Optional)",
    manualPriceWarning:
      "User-supplied local dated price — NOT a live market feed. Computed strictly in your browser.",
    manualPricePlaceholder: "e.g., 225.00",
    manualPriceDate: "Price date",
    applyPrice: "Preview Ratios Locally",
    clearPrice: "Clear Local Price",
    computedDebtRatio: "Preview Debt / Market Cap (<= 30%)",
    computedDepositLowerBound: "Observable Securities / Market Cap (lower bound, split unverified)",
    computedDepositUpperBound: "Conservative Deposits Upper Bound (cash + securities / Market Cap, <= 30%)",
    breakdownHeading: "Verdict Breakdown",
    breakdownPassed: "Passed mandatory checks",
    breakdownFailed: "Failed mandatory checks",
    breakdownPending: "Awaiting resolution",
    breakdownNeedsPrice: "needs dated share price",
    breakdownNeedsReview: "needs PR-reviewed filing verification",
    breakdownStale: "stale evidence",
    breakdownUnsupported: "unsupported check",
    breakdownAllPassed: "All mandatory checks passed with verified evidence.",
    showEvidence: "Show evidence & formula",
    hideEvidence: "Hide evidence",
    clause: "Clause",
    formula: "Symbolic formula",
    substituted: "Substituted calculation",
    threshold: "Threshold",
    assumptions: "Assumptions & implementation notes",
    sourceLinks: "Primary source links",
    unresolvedFacts: "Unresolved facts",
    purificationHeading: "Purification Disclosure (Clause 3/4/6)",
    donationLink: "Optional Support / Donation",
    noResults: "No matching instruments found.",
    loading: "Loading report…",
    errorLoad: "Could not load instrument data.",
    originSnapshot: "Cached real public-domain SEC EDGAR snapshot (not a live quote)",
    originLiveFetch: "Live fetched public-domain SEC EDGAR filings (not a live quote)",
    originFixture: "Offline test fixture",
    originDemoFixture: "Offline demonstration fixture ONLY (fictional 6/6 PASS example — NOT a real issuer)",
    checkOnSec: "Check on SEC EDGAR",
    fetchingLive: "Fetching primary SEC EDGAR filings…",
    liveModeBadge: "Live US SEC EDGAR Lookup Active",
    offlineModeBadge: "Offline Static Demo Mode (run `make dev` for all US stocks)",
    availabilityPublished: "CACHED",
    availabilityOnDemand: "SEC ON-DEMAND",
    availabilityDemoFixture: "DEMO FIXTURE",
    auditedCorrection: "Audited PR correction",
    reviewerLabel: "reviewer",
    dcfComputeBtn: "Compute DCF & 5×5 Matrix",
    coverageHeading: "Instrument Coverage Matrix (17 Families)",
    status_PASS: "PASS",
    status_FAIL: "FAIL",
    status_INSUFFICIENT_DATA: "INSUFFICIENT DATA",
    status_PENDING_REVIEW: "PENDING REVIEW",
    status_STALE: "STALE",
    status_UNSUPPORTED: "UNSUPPORTED",
    status_NOT_APPLICABLE: "NOT APPLICABLE",
  },
  ar: {
    appName: "ميزان المفتوح",
    tagline:
      "ابحث في الأدوات المالية المتداولة عبر أدلة أولية مؤرَّخة وقابلة لإعادة الإنتاج — دون حساب أو اشتراك أو ذكاء اصطناعي في التقييم.",
    searchPlaceholder: "ابحث بالرمز أو اسم الشركة (مثال: AAPL)",
    searchLabel: "ابحث عن أداة مالية بالرمز أو الاسم",
    langSwitch: "EN",
    marketList: "قائمة السوق",
    methodology: "المنهجية",
    backHome: "العودة للبحث",
    identityHeading: "هوية الأداة المالية",
    screeningHeading: "نتيجة المنهجية الشرعية",
    personalFitHeading: "التفضيلات الشخصية (منفصلة)",
    personalFitNote: "تعمل التفضيلات الشخصية محلياً فقط ولا تغيّر النتيجة الأساسية للمنهجية مطلقاً.",
    financialHeading: "السلامة المالية والتقييم (منفصل)",
    financialNote: "تحليل اقتصادي مستقل لا يؤثر على الفحص الشرعي أو التفضيلات الشخصية.",
    evidenceCoverage: "تغطية الأدلة",
    verifiedChecks: "الفحوص الإلزامية المُحقَّقة",
    priceChecks: "اكتمال الفحوص المعتمدة على السعر",
    yes: "نعم",
    no: "لا",
    downloadJson: "تنزيل ملف الأدلة JSON",
    permanentUrl: "المسار الدائم للتقرير",
    manualPriceTitle: "سعر سهم محلي مؤرَّخ (اختياري)",
    manualPriceWarning:
      "سعر محلي مؤرَّخ أدخله المستخدم — ليس تغذية سوقية حيّة. يُحتسب داخل متصفحك فقط.",
    manualPricePlaceholder: "مثال: 225.00",
    manualPriceDate: "تاريخ السعر",
    applyPrice: "معاينة النسب محلياً",
    clearPrice: "مسح السعر المحلي",
    computedDebtRatio: "معاينة الدين / القيمة السوقية (<= 30%)",
    computedDepositLowerBound: "الأوراق المالية المرصودة / القيمة السوقية (حد أدنى، التقسيم غير موثق)",
    computedDepositUpperBound: "الحد الأعلى المتحفظ للودائع (النقد + الأوراق / القيمة السوقية، <= 30%)",
    breakdownHeading: "تفصيل النتيجة الإجمالية",
    breakdownPassed: "الفحوص الإلزامية المجتازة",
    breakdownFailed: "الفحوص الإلزامية غير المجتازة",
    breakdownPending: "بانتظار الاستكمال",
    breakdownNeedsPrice: "يتطلب سعر سهم مؤرَّخ",
    breakdownNeedsReview: "يتطلب تحققاً موثَّقاً من الإفصاحات",
    breakdownStale: "بيانات قديمة",
    breakdownUnsupported: "فحص غير مدعوم",
    breakdownAllPassed: "اجتازت جميع الفحوص الإلزامية بأدلة موثَّقة.",
    showEvidence: "عرض الأدلة والمعادلة",
    hideEvidence: "إخفاء الأدلة",
    clause: "البند",
    formula: "المعادلة الرمزية",
    substituted: "التعويض الرقمي",
    threshold: "الحد الأقصى",
    assumptions: "الافتراضات وملاحظات التنفيذ",
    sourceLinks: "روابط المصادر الأولية",
    unresolvedFacts: "بيانات غير محسومة",
    purificationHeading: "بيان التطهير (البند 3/4/6)",
    donationLink: "دعم وتبرع اختياري",
    noResults: "لم يتم العثور على أدوات مطابقة.",
    loading: "جارٍ تحميل التقرير…",
    errorLoad: "تعذّر تحميل بيانات الأداة.",
    originSnapshot: "لقطة حقيقية محفوظة من نطاق عام SEC EDGAR (ليست أسعاراً حيّة)",
    originLiveFetch: "إفصاحات حقيقية جُلبت مباشرة من SEC EDGAR (ليست أسعاراً حيّة)",
    originFixture: "بيانات اختبار محلية",
    originDemoFixture: "مثال تجريبي محلي فقط (شركة افتراضية مجتازة 6/6 — ليست شركة حقيقية)",
    checkOnSec: "فحص عبر SEC EDGAR",
    fetchingLive: "جارٍ جلب إفصاحات SEC EDGAR الأولية…",
    liveModeBadge: "البحث المباشر عبر SEC EDGAR مفعّل",
    offlineModeBadge: "وضع العرض الثابت دون اتصال (شغّل `make dev` لفحص أي سهم أمريكي)",
    availabilityPublished: "محفوظ",
    availabilityOnDemand: "فحص مباشر",
    availabilityDemoFixture: "مثال تجريبي",
    auditedCorrection: "تصحيح مراجَع عبر طلب سحب",
    reviewerLabel: "المراجع",
    dcfComputeBtn: "حساب DCF ومصفوفة 5×5",
    coverageHeading: "مصفوفة تغطية الأدوات المالية (17 فئة)",
    status_PASS: "مجتاز",
    status_FAIL: "غير مجتاز",
    status_INSUFFICIENT_DATA: "بيانات غير كافية",
    status_PENDING_REVIEW: "بانتظار المراجعة",
    status_STALE: "بيانات قديمة",
    status_UNSUPPORTED: "غير مدعوم",
    status_NOT_APPLICABLE: "غير منطبق",
  },
};

export function t(lang: Lang, key: string): string {
  return MESSAGES[lang][key] ?? MESSAGES.en[key] ?? key;
}

export function statusLabel(lang: Lang, status: string): string {
  return t(lang, `status_${status}`);
}

export function statusIcon(status: string): string {
  switch (status) {
    case "PASS":
      return "✓";
    case "FAIL":
      return "✕";
    case "PENDING_REVIEW":
      return "◔";
    case "STALE":
      return "◷";
    case "UNSUPPORTED":
      return "⊘";
    case "NOT_APPLICABLE":
      return "—";
    default:
      return "?";
  }
}
