export type Lang = "en" | "ar";

export interface BilingualText {
  en: string;
  ar: string;
}

export interface FactLocator {
  document_url: string;
  accession?: string | null;
  filing_form?: string | null;
  section?: string | null;
  xbrl_concept?: string | null;
  xbrl_context?: string | null;
  unit?: string | null;
}

export interface EvidenceLink {
  fact_key: string;
  display_value: string;
  original_value?: string | null;
  currency?: string | null;
  period_start?: string | null;
  period_end: string;
  filed_date: string;
  locator: FactLocator;
  snapshot_sha256: string;
  is_verified?: boolean;
  source_is_live: boolean;
  detail_note?: BilingualText | null;
  correction_id?: string | null;
  correction_reviewer?: string | null;
  correction_pr_url?: string | null;
}

export interface CheckExplanation {
  check_id: string;
  clause_id: string;
  title: BilingualText;
  status: string;
  mandatory: boolean;
  implementation_status: string;
  plain_rationale: BilingualText;
  actual_inputs: Record<string, string>;
  symbolic_formula: string;
  substituted_formula: string;
  raw_result?: string | null;
  display_result?: string | null;
  operator: string;
  threshold_display?: string | null;
  standard_name: BilingualText;
  clause_url: string;
  evidence_links: EvidenceLink[];
  effective_time: string;
  data_as_of?: string | null;
  assumptions: BilingualText;
  unresolved_facts: string[];
  reason_codes: string[];
}

export interface EvidenceCoverage {
  verified_mandatory_checks: number;
  total_mandatory_checks: number;
  applicable_checks: number;
  not_applicable_checks: number;
  unresolved_checks: number;
  stale_checks: number;
  pending_review_checks: number;
  unsupported_checks: number;
  price_dependent_checks_resolved: boolean;
}

export interface PurificationDisclosure {
  clause_id: string;
  applicable: boolean;
  per_share_display?: string | null;
  formula: string;
  note: BilingualText;
}

export interface LocalPreviewInputs {
  total_shares_outstanding: string | null;
  interest_bearing_debt: string | null;
  interest_bearing_deposits_lower_bound: string | null;
  interest_bearing_deposits_upper_bound?: string | null;
  total_liabilities_context: string | null;
  cash_unverified_split_context: string | null;
  total_income: string | null;
  currency: string;
}

export interface FundHoldingsBreakdown {
  fund_id: string;
  as_of_date: string;
  denominator: string;
  denominator_value: string;
  pass_weight: string;
  fail_weight: string;
  unknown_weight: string;
  unreported_residual_weight: string;
  short_exposure_weight: string;
  gross_leverage_ratio: string;
  securities_lending_ratio: string;
  derivatives_weight: string;
  circular_references_detected: string[];
  holding_count_evaluated: number;
}

export interface FundamentalMetricSummary {
  metric_key: string;
  label: BilingualText;
  value: string | null;
  unit: string;
  limitation: BilingualText;
  not_meaningful_reason?: BilingualText | null;
}

export interface FundamentalsPayload {
  instrument_id: string;
  currency: string;
  as_of: string;
  is_loss_making: boolean;
  is_pre_revenue: boolean;
  has_negative_equity: boolean;
  has_high_dilution: boolean;
  metrics: FundamentalMetricSummary[];
  disclaimer: BilingualText;
}

export interface EvaluationReport {
  permanent_report_id: string;
  permanent_url_path: string;
  data_origin: string;
  schema_version: string;
  rule_version: string;
  data_version: string;
  parser_version: string;
  app_version: string;
  ruleset_id: string;
  standard_name: BilingualText;
  standard_source_url: string;
  disclaimer: BilingualText;
  effective_time: string;
  identity: {
    issuer_id: string;
    instrument_id: string;
    listing_id: string;
    cik?: string | null;
    name_en: string;
    name_ar?: string | null;
    mic: string;
    exchange_name: string;
    is_otc: boolean;
    currency: string;
    instrument_family: string;
    sic_code?: string | null;
    sic_description?: string | null;
    country_of_incorporation?: string | null;
    fiscal_year_end?: string | null;
    entity_type?: string | null;
    sec_filings_url?: string | null;
    latest_annual_filing_url?: string | null;
    latest_annual_filing_date?: string | null;
    symbols: { symbol: string; mic: string; effective_from: string; effective_to?: string | null }[];
  };
  verdict: string;
  verdict_reasons: string[];
  coverage: EvidenceCoverage;
  checks: CheckExplanation[];
  purification?: PurificationDisclosure | null;
  local_preview_inputs?: LocalPreviewInputs;
  fund_breakdown?: FundHoldingsBreakdown;
  fundamentals?: FundamentalsPayload;
}

export interface IndexItem {
  slug: string | null;
  instrument_id: string;
  cik?: string;
  permanent_report_id?: string;
  permanent_url_path?: string;
  symbol: string;
  name_en: string;
  name_ar?: string | null;
  mic: string;
  exchange_name: string;
  is_otc: boolean;
  instrument_family: string;
  verdict: string | null;
  data_origin: string;
  availability?: "PUBLISHED" | "ON_DEMAND_SEC";
  effective_time?: string;
  price_dependent_checks_resolved?: boolean;
  verified_mandatory_checks?: number;
  total_mandatory_checks?: number;
}

export interface DemoIndex {
  schema_version: string;
  generated_at: string;
  items: IndexItem[];
}

export interface DcfSensitivityCell {
  wacc: string;
  terminal_growth: string;
  value_per_share: string | null;
  invalid_reason?: string | null;
}

export interface DcfComputationResponse {
  scenario_name: string;
  currency: string;
  enterprise_value: string;
  equity_value: string;
  diluted_shares: string;
  value_per_share: string;
  sensitivity_matrix: DcfSensitivityCell[];
  conditional_band: string;
}

export interface CoverageFamilyEntry {
  family: string;
  evaluator_status: string;
  authoritative_standard: string;
  summary: BilingualText;
  missing_evidence_or_methodology?: BilingualText | null;
}
