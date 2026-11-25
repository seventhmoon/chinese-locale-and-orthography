# UI Localization Style Guides, UX Writing & Defect Routing Playbook

Software UI strings and product documentation follow conventions that intentionally diverge from print publishing (`clreq`) and school textbook standards. Load this guide whenever auditing or authoring UI string catalogs (`.xtb`, `.xmb`, `strings.xml`, `.arb`, `.xliff`, `.po`, `.strings`), help-center or marketing copy, source message descriptions, or localization bug triage.

## 1. Commercial UI (`--standard ui`) vs. Official / Educational (`--standard official`)

| Dimension | `--standard ui` (Commercial Software & Platform UI) | `--standard official` / `educational` (HK EDB, TW MoE, PRC TGH, LSHK, W3C `clreq`) |
| :--- | :--- | :--- |
| **Ellipsis** | Single horizontal ellipsis `…` (`U+2026`, e.g., `載入中…`, `正在加载…`) | Two-character Chinese ellipsis `……` (`U+2026 U+2026`, e.g., `載入中……`) |
| **UI Element Citation** | `zh-Hant-HK`: `[設定]`<br>`zh-Hant-TW`: `「設定」`<br>`zh-Hans-CN`: unbolded `“设置”` | Prose quotation marks (`「…」` in `Hant`, `“…”` in `Hans`) |
| **HK Commercial Word Forms** | Accepts `群` (`群組`), `帳戶` (`帳戶設定`), `身份驗證` | Prescribes HK EDB `羣` (`羣組`), financial `賬` (`賬戶`), `身分` (`身分驗證`, keeping statutory `香港身份證`) |
| **Written Cantonese (`yue-Hant-HK`)** | Accepts conventional `俾` (`俾啲意見`), `哂` (`唔該哂`), `試吓`, `宜家`, `咁樣` | Enforces strict LSHK Jyutping `正字`: `畀` (`畀錢`), `晒` (`唔該晒`), `試下`/`諗下`, `而家`, `噉樣` |
| **HK Consumer vs. Enterprise Tone** | Consumer B2C (`你`, `使用者`, plus intentional HK consumer CTAs like `下次先`, `打開`, `多買多慳`, `搵工`); Enterprise / Billing / Legal (`您`, `用戶`) | Strict `formal_swc` (`書面語`) without colloquial Cantonese CTAs |

## 2. Formality, Pronouns & Geopolitical Labels

1. **Unmixed Second-Person Pronouns (`你` vs. `您`)**:
   - Consumer apps, media players, and developer tools typically address the user as `你` (`zh-Hant-TW` / consumer `zh-Hant-HK`: `使用者`).
   - Enterprise cloud consoles, billing/payment flows, banking, and legal notices use polite `您` (`zh-Hant-HK` enterprise: `用戶`; `zh-Hans-CN`: `您` / `用户`).
   - **Never mix `你` and `您` within the same screen or flow**, and **never write `您們` / `您们`** (`您` is inherently singular/collective polite; pluralize as `你們`/`你们`, `各位`, or `大家`).
2. **Loanword Casing & Pluralization**:
   - Preserve canonical Latin casing (`Cookie`, `API`, `SDK`, `Wi-Fi`, `Bluetooth`, `YouTube`, `iPhone`).
   - Strip English plural `-s` when embedded in Chinese sentences (`管理 Cookie` and `呼叫 API`, never `管理 Cookies` or `呼叫 APIs`).
3. **Standalone `"Country"` Labels**:
   - Never expose a standalone `"Country"` (`國家` / `国家`) label on pickers that include non-sovereign ISO 3166-1 territories such as Hong Kong (`HK`), Macau (`MO`), or Taiwan (`TW`).
   - Source strings must read `"Country/Region"` or `"Country or region"`, localized as `國家/地區` (`HK`/`MO`/`TW`), `國家或地區` (`TW` prose), and `国家/地区` (`CN`/`SG`/`MY`).
4. **Hong Kong Address Forms**:
   - Hong Kong does not use domestic postal codes. Localize `"Postal code"` as `郵政編碼` in `zh-Hant-HK` (`郵遞區號` in `zh-Hant-TW`, `邮政编码` in `zh-Hans-CN`), and ensure validation keeps the postal code field **optional** when `region == "HK"` or `"MO"`.

## 3. Writing High-Signal English Message Descriptions

Translators and neural MT pipelines translate one string at a time without seeing runtime layout. Every UI catalog entry (`.xmb`, `strings.xml`, `.arb` `@key.description`, `.xliff` `<note>`) should state:

- **UI Surface & Grammar**: Clarify noun vs. verb homographs (e.g., `"Pin"` → verb `"釘選"`/`"置頂"` vs. noun `"PIN 碼"`; `"Post"` → verb `"發佈"`/`"發貼"` vs. noun `"貼文"`/`"帖子"`; `"Close"` → verb `"關閉"` vs. adjective `"接近"`).
- **Placeholder Semantics & Examples**: Always supply concrete examples inside `<xliff:g id="count" example="3">%1$d</xliff:g>` or ICU `@key.placeholders` so translators choose the right Chinese classifier (`3 個檔案`, `3 部裝置`, `3 支手機`, `3 封電郵`).
- **Structural Non-Translatables (No Raw `"DO NOT TRANSLATE"` Prose)**:
  - Never rely on free-text `"DO NOT TRANSLATE 'Foo'"` inside a description field; automated QA and MT frequently ignore prose instructions.
  - Mark whole non-translatable strings with `translatable="false"` (Android) or exclude them from extraction, and wrap inline invariant tokens in `<xliff:g>` / `<ph>` placeholders.
- **Locale-Aware Plurals & Compact Numbers**:
  - Use full ICU `plural` messages rather than concatenating `count + " items"`, and format compact counts via `Intl.NumberFormat(locale, { notation: "compact" })` / `CompactDecimalFormat` (`1.2萬` / `1.2万`, never hardcoded `"12K"`).

## 4. Defect Triage: Generated Catalogs vs. TMS vs. Engineering Plumbing

1. **Never Hand-Edit Generated Translation Bundles**:
   - Generated target catalogs (such as `.xtb` translation bundles, compiled locale data, or continuous-localization build artifacts) are overwritten on the next sync from the Translation Management System (TMS).
   - Commit changes to **source** catalogs (`.xmb`, default `values/strings.xml`, template `app_en.arb`) when fixing English wording, placeholders, or descriptions.
2. **Separating Translation Defects from Engineering Plumbing Bugs**:
   - **Check the target catalog first**: Inspect the `zh-Hant-HK`, `zh-Hant-TW`, or `zh-Hans-CN` target string in the repository or TMS.
   - **Genuine string or terminology error in target catalog**: File a localization defect in your TMS workflow (or submit a glossary update when a cross-product term is inconsistent).
   - **Target catalog is already correct, or text comes from a dynamic API**: Test locale vs. geo parameter interactions (e.g., `?hl=zh-HK&gl=HK` vs. `?hl=zh-HK&gl=US` or `Accept-Language: zh-Hant-HK` from a `CN`/`TW` IP). If geo/IP/TLD overrides `hl`, if `zh-Hant-HK` falls back to `zh-Hans-CN`, or if a backend strips script subtags (`zh-Hant-HK` → `zh`), file an **engineering bug** against locale routing rather than requesting retranslation.
