import { useState } from "react";
import type { Lang } from "../types";
import {
  ALL_ACTIVITIES,
  ALL_COUNTRY_RELATIONSHIPS,
  defaultPreferences,
  exportPreferencesJson,
  importPreferencesJson,
  type ActivityCategory,
  type CountryRelationshipType,
  type PersonalPreferences,
} from "../lib/preferences";

interface PreferencesDrawerProps {
  lang: Lang;
  prefs: PersonalPreferences;
  onChange: (next: PersonalPreferences) => void;
}

export function PreferencesDrawer({ lang, prefs, onChange }: PreferencesDrawerProps) {
  const [open, setOpen] = useState(false);
  const [countryInput, setCountryInput] = useState("");
  const [countryRel, setCountryRel] = useState<CountryRelationshipType>("suppliers");
  const [importText, setImportText] = useState("");
  const [importError, setImportError] = useState<string | null>(null);

  const toggleActivity = (cat: ActivityCategory) => {
    const exists = prefs.excluded_activities.includes(cat);
    const next = exists
      ? prefs.excluded_activities.filter((a) => a !== cat)
      : [...prefs.excluded_activities, cat];
    onChange({ ...prefs, excluded_activities: next });
  };

  const addCountryRule = () => {
    const cc = countryInput.trim().toUpperCase();
    if (cc.length !== 2) return;
    onChange({
      ...prefs,
      country_rules: [
        ...prefs.country_rules,
        { country_code: cc, relationships: [countryRel], scope: "BOTH" },
      ],
    });
    setCountryInput("");
  };

  return (
    <div className="prefs-drawer">
      <button
        type="button"
        className="btn-secondary"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        data-testid="toggle-prefs-btn"
      >
        {lang === "ar"
          ? open
            ? "إغلاق التفضيلات الشخصية"
            : "تعديل التفضيلات الشخصية"
          : open
            ? "Close Personal Preferences"
            : "Edit Personal Preferences"}
      </button>

      {open ? (
        <div className="prefs-panel" data-testid="prefs-panel">
          <div className="prefs-grid">
            <label>
              {lang === "ar" ? "أقصى نسبة دين شخصي (0–1)" : "Stricter max debt ratio (0–1)"}
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={prefs.max_debt_ratio ?? ""}
                onChange={(e) => {
                  const raw = e.target.value;
                  onChange({
                    ...prefs,
                    max_debt_ratio: raw === "" ? null : Number(raw),
                  });
                }}
              />
            </label>
            <label>
              {lang === "ar" ? "أقصى نسبة دخل محرم (0–1)" : "Stricter max prohibited income (0–1)"}
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={prefs.max_prohibited_income_ratio ?? ""}
                onChange={(e) => {
                  const raw = e.target.value;
                  onChange({
                    ...prefs,
                    max_prohibited_income_ratio: raw === "" ? null : Number(raw),
                  });
                }}
              />
            </label>
          </div>

          <fieldset className="prefs-fieldset">
            <legend>
              {lang === "ar" ? "أنشطة مستبعدة شخصياً" : "Personally excluded activities"}
            </legend>
            <div className="checkbox-grid">
              {ALL_ACTIVITIES.map((cat) => (
                <label key={cat} className="checkbox-item">
                  <input
                    type="checkbox"
                    checked={prefs.excluded_activities.includes(cat)}
                    onChange={() => toggleActivity(cat)}
                  />
                  <span>{cat.replaceAll("_", " ")}</span>
                </label>
              ))}
            </div>
          </fieldset>

          <div className="manual-price-controls">
            <input
              type="text"
              maxLength={2}
              value={countryInput}
              onChange={(e) => setCountryInput(e.target.value)}
              placeholder={lang === "ar" ? "رمز البلد (مثال ZZ)" : "ISO-2 (e.g. ZZ)"}
              aria-label={lang === "ar" ? "رمز البلد" : "Country code"}
            />
            <select
              value={countryRel}
              onChange={(e) => setCountryRel(e.target.value as CountryRelationshipType)}
              aria-label={lang === "ar" ? "نوع العلاقة" : "Relationship type"}
            >
              {ALL_COUNTRY_RELATIONSHIPS.map((rel) => (
                <option key={rel} value={rel}>
                  {rel.replaceAll("_", " ")}
                </option>
              ))}
            </select>
            <button type="button" className="btn-secondary" onClick={addCountryRule}>
              {lang === "ar" ? "إضافة قاعدة بلد" : "Add Country Rule"}
            </button>
          </div>

          {prefs.country_rules.length > 0 ? (
            <ul className="evidence-list">
              {prefs.country_rules.map((r, idx) => (
                <li key={`${r.country_code}-${idx}`}>
                  {r.country_code} ({r.relationships.join(", ")})
                </li>
              ))}
            </ul>
          ) : null}

          <label className="checkbox-item">
            <input
              type="checkbox"
              checked={prefs.exclude_unknowns}
              onChange={(e) => onChange({ ...prefs, exclude_unknowns: e.target.checked })}
              data-testid="exclude-unknowns-checkbox"
            />
            <span>
              {lang === "ar"
                ? "استبعاد البيانات المجهولة شخصياً (لا تُعد مخالفة شرعية)"
                : "Exclude unknowns (personal filter only — NOT a religious failure)"}
            </span>
          </label>

          <div className="manual-price-controls">
            <button
              type="button"
              className="btn-link"
              onClick={() => onChange(defaultPreferences())}
            >
              {lang === "ar" ? "إعادة الضبط" : "Reset Preferences"}
            </button>
            <button
              type="button"
              className="btn-link"
              onClick={() => setImportText(exportPreferencesJson(prefs))}
            >
              {lang === "ar" ? "تصدير JSON" : "Export JSON"}
            </button>
          </div>

          <textarea
            rows={3}
            className="prefs-textarea"
            value={importText}
            onChange={(e) => {
              setImportText(e.target.value);
              setImportError(null);
            }}
            placeholder={lang === "ar" ? "الصق JSON للاستيراد" : "Exported JSON / paste to import"}
            aria-label={lang === "ar" ? "JSON التفضيلات" : "Preferences JSON"}
          />
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              try {
                onChange(importPreferencesJson(importText));
                setImportError(null);
              } catch {
                setImportError(lang === "ar" ? "ملف JSON غير صالح" : "Invalid preferences JSON.");
              }
            }}
          >
            {lang === "ar" ? "استيراد JSON" : "Import JSON"}
          </button>
          {importError ? <p className="warning-text">{importError}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
