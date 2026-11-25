# 4-Axis BCP-47 Chinese Locale & Code Review Matrix

Chinese localization cannot be modeled as a boolean `zh-CN` vs. `zh-TW` switch. Every user-facing text, speech, collation, and font surface resolves across **four independent axes**:

1. **Spoken Variety (`ISO 639-3`)**: Mandarin (`cmn`, often written as umbrella `zh` in UI locale tags) vs. Cantonese (`yue`).
2. **Written Script & Glyph Standard (`ISO 15924` + Regional Orthography)**: Simplified (`Hans` / `CN_TGH`) vs. Traditional (`Hant`, split between Hong Kong `HK_EDB` and Taiwan `TW_MOE`).
3. **Regional Lexicon & Statutory Jurisdiction (`ISO 3166-1`)**: `HK`, `MO`, `TW`, `CN`, `SG`, `MY`.
4. **Written Register (`語體`)**: Formal Standard Written Chinese (`formal_swc`, 書面語) vs. Written Cantonese (`colloquial_yue`, 粵文).

## 1. Canonical 4-Axis Profile Matrix

| Canonical BCP-47 | Legacy / Platform Aliases | Script & Glyph | Default Register | Speech / TTS Tag | Safe Fallback Chain |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `zh-Hant-HK` | `zh-HK`, `zh_HK`, `values-zh-rHK`, `values-b+zh+Hant+HK` | `Hant` (`HK_EDB`) | `formal_swc` | `yue-Hant-HK` | `zh-Hant-HK` → `zh-Hant-MO` → `zh-Hant-TW` → `zh-Hant` |
| `yue-Hant-HK` | `yue`, `yue-HK`, `yue_HK`, `values-b+yue+Hant+HK` | `Hant` (`HK_EDB`) | `colloquial_yue` | `yue-Hant-HK` | `yue-Hant-HK` → `zh-Hant-HK` → `zh-Hant` |
| `zh-Hant-MO` | `zh-MO`, `zh_MO`, `values-zh-rMO`, `values-b+zh+Hant+MO` | `Hant` (`HK_EDB`) | `formal_swc` | `yue-Hant-MO` | `zh-Hant-MO` → `zh-Hant-HK` → `zh-Hant-TW` → `zh-Hant` |
| `zh-Hant-TW` | `zh-TW`, `zh_TW`, `zh-Hant`, `values-zh-rTW` | `Hant` (`TW_MOE`) | `formal_swc` | `cmn-Hant-TW` | `zh-Hant-TW` → `zh-Hant` |
| `zh-Hans-CN` | `zh-CN`, `zh_CN`, `zh-Hans`, `values-zh-rCN` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-CN` | `zh-Hans-CN` → `zh-Hans` |
| `zh-Hans-SG` | `zh-SG`, `zh_SG`, `values-zh-rSG`, `values-b+zh+Hans+SG` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-SG` | `zh-Hans-SG` → `zh-Hans-MY` → `zh-Hans-CN` → `zh-Hans` |
| `zh-Hans-MY` | `zh-MY`, `zh_MY`, `values-zh-rMY`, `values-b+zh+Hans+MY` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-MY` | `zh-Hans-MY` → `zh-Hans-SG` → `zh-Hans-CN` → `zh-Hans` |

> [!IMPORTANT]
> **Never fall back across script boundaries.** `zh-Hant-HK` and `zh-Hant-MO` must fall back to `zh-Hant-TW` / `zh-Hant` — never to `zh-Hans-CN` or root English before checking another `Hant` bundle. Likewise, `zh-Hans-SG` and `zh-Hans-MY` fall back to `zh-Hans-CN` / `zh-Hans`, never to `zh-Hant-TW`.

## 2. Platform-Specific BCP-47 Resolution Patterns

### JavaScript / TypeScript (`Intl.Locale`)

```ts
// BAD: string splitting or language-only extraction
const region = localeTag.split("-")[1]; // "Hant" for "zh-Hant-HK"!
const lang = new Intl.Locale(localeTag).language; // collapses all Chinese to "zh"

// GOOD: maximize likely subtags via CLDR
function resolveChineseProfile(tag: string): string {
  const loc = new Intl.Locale(tag).maximize();
  if (loc.language === "yue") return "yue-Hant-HK";
  if (loc.language !== "zh") return tag;
  const script = loc.script ?? (loc.region === "TW" || loc.region === "HK" || loc.region === "MO" ? "Hant" : "Hans");
  const region = loc.region ?? (script === "Hant" ? "TW" : "CN");
  return `zh-${script}-${region}`;
}
```

### Android & JVM (`ULocale` / `LocaleListCompat`)

- Never ship a bare `res/values-zh/` directory. Provide `values-zh-rCN`, `values-zh-rTW`, `values-zh-rHK`, and (when supporting SG/MY/Cantonese) `values-b+zh+Hans+SG`, `values-b+zh+Hans+MY`, `values-b+yue+Hant+HK`.
- Avoid `Locale.SIMPLIFIED_CHINESE.equals(locale)` (`false` for `Locale.forLanguageTag("zh-Hans-CN")` and `zh-Hans-SG`). Use `ULocale.addLikelySubtags(ULocale.forLocale(locale))` and inspect `getScript()` + `getCountry()`.

### Apple iOS / macOS (`Foundation`)

- Never read `NSLocaleLanguageCode` / `Locale.current.language.languageCode` alone. Resolve negotiated bundle localization via `Bundle.main.preferredLocalizations.first` or inspect `Locale.Language(identifier:).script` and `.region`.

### Speech Synthesis & Recognition (TTS / ASR)

- `zh-HK` and `zh-Hant-HK` identify **written** Hong Kong Traditional Chinese (`formal_swc`), whose spoken counterpart in Hong Kong is **Cantonese (`yue-Hant-HK`)**, not Mandarin.
- Always map Hong Kong and Macau spoken TTS/ASR requests to `yue-Hant-HK` / `yue-Hant-MO` (or engine-specific `yue-HK`) unless the user explicitly selects a Putonghua (`cmn-Hant-HK` / `cmn-Hans-CN`) voice.

## 3. HTML `lang`, Collation & CSS CJK Font Stacks

1. **HTML `lang` Attribute**:
   - Always emit full `<html lang="zh-Hant-HK">`, `<html lang="zh-Hant-TW">`, or `<html lang="zh-Hans-CN">` — never bare `<html lang="zh">`. Browsers select OpenType `locl` glyph tables (`骨`, `直`, `門`, `角`, `曜`) from `lang`.
2. **CJK CSS `font-family` Ordering**:
   - Never list Japanese fonts (`Hiragino Sans`, `Hiragino Kaku Gothic ProN`, `Yu Gothic`, `Meiryo`, `MS PGothic`, `Noto Sans JP`) ahead of Chinese fonts on Chinese pages.
   - Recommended per-script stacks:
     - `zh-Hant-HK` / `yue-Hant-HK`: `"PingFang HK", "Noto Sans CJK HK", "Noto Sans HK", "Microsoft JhengHei", sans-serif`
     - `zh-Hant-TW`: `"PingFang TC", "Noto Sans CJK TC", "Noto Sans TC", "Microsoft JhengHei", sans-serif`
     - `zh-Hans-CN` / `SG` / `MY`: `"PingFang SC", "Noto Sans CJK SC", "Noto Sans SC", "Microsoft YaHei", sans-serif`
3. **Collation (`Intl.Collator`)**:
   - Bare `new Intl.Collator("zh")` sorts by Mainland Pinyin. Use explicit collation tags when sorting Traditional lists (`zh-Hant-TW-u-co-zhuyin` or `zh-Hant-HK-u-co-stroke`).
