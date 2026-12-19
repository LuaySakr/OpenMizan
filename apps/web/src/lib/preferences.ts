export type ExposureState = "CONFIRMED_PRESENT" | "CONFIRMED_ABSENT_IN_SCOPE" | "UNKNOWN";
export type ExposureScope = "DIRECT" | "INDIRECT" | "BOTH";

export type CountryRelationshipType =
  | "incorporation"
  | "headquarters"
  | "offices"
  | "factories"
  | "r_and_d"
  | "subsidiaries"
  | "customers"
  | "suppliers"
  | "government_contracts";

export type ActivityCategory =
  | "medical_cannabis"
  | "recreational_cannabis"
  | "weapons_defense"
  | "tobacco"
  | "alcohol"
  | "gambling"
  | "adult_entertainment"
  | "fossil_fuels"
  | "conventional_finance"
  | "pork";

export const ALL_ACTIVITIES: readonly ActivityCategory[] = [
  "medical_cannabis",
  "recreational_cannabis",
  "weapons_defense",
  "tobacco",
  "alcohol",
  "gambling",
  "adult_entertainment",
  "fossil_fuels",
  "conventional_finance",
  "pork",
];

export const ALL_COUNTRY_RELATIONSHIPS: readonly CountryRelationshipType[] = [
  "incorporation",
  "headquarters",
  "offices",
  "factories",
  "r_and_d",
  "subsidiaries",
  "customers",
  "suppliers",
  "government_contracts",
];

export interface CountryExclusionRule {
  country_code: string;
  relationships: CountryRelationshipType[];
  scope: ExposureScope;
}

export interface CountryExposureFact {
  country_code: string;
  relationship: CountryRelationshipType;
  scope: ExposureScope;
  state: ExposureState;
}

export interface ActivityExposureFact {
  category: ActivityCategory;
  scope: ExposureScope;
  state: ExposureState;
}

export interface PersonalPreferences {
  schema_version: string;
  max_debt_ratio: number | null;
  max_deposits_ratio: number | null;
  max_prohibited_income_ratio: number | null;
  excluded_activities: ActivityCategory[];
  country_rules: CountryExclusionRule[];
  exclude_unknowns: boolean;
}

export type PersonalFitStatus =
  | "MATCHES_PREFERENCES"
  | "EXCLUDED_BY_PERSONAL_RULE"
  | "EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY"
  | "UNKNOWN_EXPOSURE";

export interface PersonalFitReason {
  code: string;
  en: string;
  ar: string;
}

export interface PersonalFitResult {
  status: PersonalFitStatus;
  reasons: PersonalFitReason[];
  base_verdict_unchanged: string;
  is_religious_ruling: false;
}

export const STORAGE_KEY = "openmizan.personal_preferences.v1";

export function defaultPreferences(): PersonalPreferences {
  return {
    schema_version: "1.0.0",
    max_debt_ratio: null,
    max_deposits_ratio: null,
    max_prohibited_income_ratio: null,
    excluded_activities: [],
    country_rules: [],
    exclude_unknowns: false,
  };
}

export function loadLocalPreferences(): PersonalPreferences {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return defaultPreferences();
    return importPreferencesJson(raw);
  } catch {
    return defaultPreferences();
  }
}

export function saveLocalPreferences(prefs: PersonalPreferences): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage quota errors in restricted browsers.
  }
}

export function exportPreferencesJson(prefs: PersonalPreferences): string {
  return JSON.stringify(prefs, null, 2);
}

export function importPreferencesJson(raw: string): PersonalPreferences {
  const parsed = JSON.parse(raw) as Partial<PersonalPreferences>;
  return {
    schema_version: "1.0.0",
    max_debt_ratio:
      typeof parsed.max_debt_ratio === "number" &&
      parsed.max_debt_ratio >= 0 &&
      parsed.max_debt_ratio <= 1
        ? parsed.max_debt_ratio
        : null,
    max_deposits_ratio:
      typeof parsed.max_deposits_ratio === "number" &&
      parsed.max_deposits_ratio >= 0 &&
      parsed.max_deposits_ratio <= 1
        ? parsed.max_deposits_ratio
        : null,
    max_prohibited_income_ratio:
      typeof parsed.max_prohibited_income_ratio === "number" &&
      parsed.max_prohibited_income_ratio >= 0 &&
      parsed.max_prohibited_income_ratio <= 1
        ? parsed.max_prohibited_income_ratio
        : null,
    excluded_activities: Array.isArray(parsed.excluded_activities)
      ? parsed.excluded_activities.filter((a): a is ActivityCategory =>
          ALL_ACTIVITIES.includes(a),
        )
      : [],
    country_rules: Array.isArray(parsed.country_rules)
      ? parsed.country_rules
          .filter((r) => typeof r?.country_code === "string" && r.country_code.length === 2)
          .map((r) => ({
            country_code: r.country_code.toUpperCase(),
            relationships: Array.isArray(r.relationships)
              ? r.relationships.filter((rel): rel is CountryRelationshipType =>
                  ALL_COUNTRY_RELATIONSHIPS.includes(rel),
                )
              : [...ALL_COUNTRY_RELATIONSHIPS],
            scope: r.scope === "DIRECT" || r.scope === "INDIRECT" ? r.scope : "BOTH",
          }))
      : [],
    exclude_unknowns: Boolean(parsed.exclude_unknowns),
  };
}

function scopeMatches(ruleScope: ExposureScope, factScope: ExposureScope): boolean {
  return ruleScope === "BOTH" || factScope === "BOTH" || ruleScope === factScope;
}

export function evaluatePersonalFit(
  baseVerdict: string,
  checkRatios: Record<string, number | null>,
  prefs: PersonalPreferences,
  activityFacts: ActivityExposureFact[] = [],
  countryFacts: CountryExposureFact[] = [],
): PersonalFitResult {
  const excluded: PersonalFitReason[] = [];
  const unknown: PersonalFitReason[] = [];

  const ratioSpecs: Array<[string, number | null]> = [
    ["ss21_3_4_2_interest_bearing_debt", prefs.max_debt_ratio],
    ["ss21_3_4_3_interest_bearing_deposits", prefs.max_deposits_ratio],
    ["ss21_3_4_4_prohibited_income", prefs.max_prohibited_income_ratio],
  ];
  for (const [id, cap] of ratioSpecs) {
    if (cap === null) continue;
    const val = checkRatios[id] ?? null;
    if (val === null) {
      unknown.push({
        code: `unknown_ratio:${id}`,
        en: `Cannot verify personal ceiling for ${id} (ratio unavailable).`,
        ar: `تعذر التحقق من السقف الشخصي للفحص ${id} لغياب النسبة.`,
      });
    } else if (val > cap) {
      excluded.push({
        code: `ratio_exceeded:${id}`,
        en: `Ratio ${(val * 100).toFixed(2)}% exceeds your personal ceiling of ${(cap * 100).toFixed(2)}%.`,
        ar: `تجاوزت النسبة ${(val * 100).toFixed(2)}% سقفك الشخصي ${(cap * 100).toFixed(2)}%.`,
      });
    }
  }

  for (const cat of prefs.excluded_activities) {
    const matched = activityFacts.filter((f) => f.category === cat);
    if (matched.some((f) => f.state === "CONFIRMED_PRESENT")) {
      excluded.push({
        code: `activity_present:${cat}`,
        en: `Excluded by personal preference: ${cat} confirmed present.`,
        ar: `مستبعد بتفضيل شخصي: وجود مؤكد لنشاط ${cat}.`,
      });
    } else if (matched.length === 0 || matched.some((f) => f.state === "UNKNOWN")) {
      unknown.push({
        code: `activity_unknown:${cat}`,
        en: `Activity ${cat} is UNKNOWN (silence never proves absence).`,
        ar: `نشاط ${cat} غير معروف (السكوت لا يثبت الغياب).`,
      });
    }
  }

  for (const rule of prefs.country_rules) {
    const cc = rule.country_code.toUpperCase();
    for (const rel of rule.relationships) {
      const matched = countryFacts.filter(
        (f) =>
          f.country_code.toUpperCase() === cc &&
          f.relationship === rel &&
          scopeMatches(rule.scope, f.scope),
      );
      if (matched.some((f) => f.state === "CONFIRMED_PRESENT")) {
        excluded.push({
          code: `country_present:${cc}:${rel}`,
          en: `Excluded by personal country rule: confirmed ${rel} in ${cc}.`,
          ar: `مستبعد بقاعدة بلد شخصية: علاقة ${rel} مؤكدة في ${cc}.`,
        });
      } else if (matched.length === 0 || matched.some((f) => f.state === "UNKNOWN")) {
        unknown.push({
          code: `country_unknown:${cc}:${rel}`,
          en: `Country exposure ${cc}/${rel} is UNKNOWN (regional sales or silence never prove absence).`,
          ar: `التعرض للبلد ${cc}/${rel} غير معروف (المبيعات الإقليمية أو السكوت لا يثبتان الغياب).`,
        });
      }
    }
  }

  if (excluded.length > 0) {
    return {
      status: "EXCLUDED_BY_PERSONAL_RULE",
      reasons: [...excluded, ...unknown],
      base_verdict_unchanged: baseVerdict,
      is_religious_ruling: false,
    };
  }
  if (unknown.length > 0) {
    if (prefs.exclude_unknowns) {
      return {
        status: "EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY",
        reasons: [
          {
            code: "excluded_unknown_policy",
            en: "Excluded solely by your personal 'exclude unknowns' setting — NOT a religious compliance failure.",
            ar: "استُبعد فقط بناءً على خيارك الشخصي لاستبعاد المجهول — ولا يُعد مخالفة شرعية.",
          },
          ...unknown,
        ],
        base_verdict_unchanged: baseVerdict,
        is_religious_ruling: false,
      };
    }
    return {
      status: "UNKNOWN_EXPOSURE",
      reasons: unknown,
      base_verdict_unchanged: baseVerdict,
      is_religious_ruling: false,
    };
  }
  return {
    status: "MATCHES_PREFERENCES",
    reasons: [],
    base_verdict_unchanged: baseVerdict,
    is_religious_ruling: false,
  };
}
