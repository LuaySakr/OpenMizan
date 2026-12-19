import { describe, expect, it } from "vitest";
import {
  defaultPreferences,
  evaluatePersonalFit,
  exportPreferencesJson,
  importPreferencesJson,
} from "./preferences";

describe("local personal preferences", () => {
  it("separates medical vs recreational cannabis and leaves base verdict unchanged", () => {
    const acts = [
      { category: "medical_cannabis" as const, scope: "DIRECT" as const, state: "CONFIRMED_PRESENT" as const },
      {
        category: "recreational_cannabis" as const,
        scope: "DIRECT" as const,
        state: "CONFIRMED_ABSENT_IN_SCOPE" as const,
      },
    ];
    const recRes = evaluatePersonalFit(
      "PENDING_REVIEW",
      {},
      { ...defaultPreferences(), excluded_activities: ["recreational_cannabis"] },
      acts,
    );
    expect(recRes.status).toBe("MATCHES_PREFERENCES");
    expect(recRes.base_verdict_unchanged).toBe("PENDING_REVIEW");

    const medRes = evaluatePersonalFit(
      "PENDING_REVIEW",
      {},
      { ...defaultPreferences(), excluded_activities: ["medical_cannabis"] },
      acts,
    );
    expect(medRes.status).toBe("EXCLUDED_BY_PERSONAL_RULE");
    expect(medRes.is_religious_ruling).toBe(false);
  });

  it("labels excluded unknowns as personal policy, never religious failure, and round-trips JSON", () => {
    const prefs = {
      ...defaultPreferences(),
      country_rules: [
        { country_code: "ZZ", relationships: ["suppliers" as const], scope: "DIRECT" as const },
      ],
      exclude_unknowns: true,
    };
    const roundtrip = importPreferencesJson(exportPreferencesJson(prefs));
    expect(roundtrip).toEqual(prefs);

    const res = evaluatePersonalFit("PASS", {}, roundtrip, [], []);
    expect(res.status).toBe("EXCLUDED_BY_PERSONAL_UNKNOWN_POLICY");
    expect(res.reasons[0].en).toContain("NOT a religious compliance failure");
    expect(res.base_verdict_unchanged).toBe("PASS");
  });
});
