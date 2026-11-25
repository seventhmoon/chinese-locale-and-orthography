---
name: chinese-locale-and-orthography
description: Audits, repairs, and localizes Chinese and Cantonese prose, UI string catalogs, software UI localization style-guide compliance, UX writing message descriptions, official statutory and proper-noun translations, and BCP-47 locale code across written scripts (Hans, Hant), spoken varieties (Mandarin cmn, Cantonese yue), regional standards (Hong Kong, Macau, Taiwan, Mainland China, Singapore, Malaysia), and registers. Use when checking Chinese or Written Cantonese text, Markdown docs, or UI catalogs (.xtb, .xmb, .xml, .xliff, .arb, .strings, .po) for misused characters, Japanese Kanji / Shinjitai / Kokuji bleed, conversion traps, regional or UI style-guide mismatches, formality drift, or placeholder defects, when localizing copy or looking up official/glossary translations, when triaging source-code vs. TMS catalog defects, or when reviewing code and diffs for Chinese BCP-47 and CJK font-stack anti-patterns. Don't use for non-Chinese locales or audio acoustic pronunciation scoring.
---

# Chinese & Cantonese Locale, Orthography & UI Localization

Chinese in software is not a binary switch between `zh-CN` and `zh-TW`. Accurate
Chinese engineering, UX writing, and localization require resolving **four
independent linguistic axes** plus **commercial UI vs. print/official surface
conventions**:

1.  **Spoken Variety (`ISO 639-3`)**: Mandarin (`cmn`) vs. Cantonese (`yue`,
    mandatory for Hong Kong and Macau TTS / ASR spoken surfaces; `zh-*` in UI
    locale tags denotes written Chinese and often defaults to Mandarin on
    unmapped speech engines).
2.  **Written Script, Glyph & Normative Standard (`--standard ui` vs.
    `official`/`educational`)**: Simplified (`Hans`, PRC `通用規範漢字表` +
    `GF 1001-2001`) vs. Traditional (`Hant`), where **HK EDB** (`裏/温/衞/枱/麪/羣`,
    aspect `着` vs. literary `著`, `計劃`, `賬戶`, `身分`) and **TW MoE**
    (`裡/溫/衛/檯/麵/群`, all-`著`, statutory noun `計畫`, `帳戶`, `澈底`) prescribe
    textbook/statutory forms (`--standard official`), while **commercial UI
    style guides** (`--standard ui` / `commercial`) require single `…`
    (`U+2026`) over `clreq` `……` and accept HK commercial `群` (`群組`), `帳戶`,
    `身份驗證`, and conventional `yue-Hant-HK` `俾`/`哂`.
3.  **Regional Lexicon, Glossary & Statutory Translations (`ISO 3166-1`)**:
    Everyday vocabulary, product glossaries, legal/IP terms, and exonyms diverge
    within the same script — e.g., `私隱政策` (`HK`/`MO`) vs. `隱私權政策` (`TW`) vs.
    `隐私政策` (`CN`/`SG`/`MY`), `個人資料` (`HK`/`MO`/`TW`/`SG`/`MY`) vs. `个人信息`
    (`CN`), `東盟` (`HK`/`MO`/`CN`) vs. `東協` (`TW`/`MY`) vs. `亚细安` (`SG`), and
    `軟件` (`HK`/`MO`) vs. `軟體` (`TW`).
4.  **Register, Formality & Orthography (`語體` & `正字`)**: Formal Standard Written
    Chinese (`formal_swc`, 書面語) vs. Written Cantonese (`colloquial_yue`, 粵文),
    consumer UI (`你`, `使用者`, plus B2C HK consumer `下次先`/`打開`/`多買多慳` relaxation)
    vs. enterprise/billing/legal (`您`, `zh-Hant-HK` `用戶`; never `您們`/`您们`),
    collocation pairs (`迫`/`逼`, `截止`/`截至`, `必須`/`必需`), and LSHK Jyutping (`lshk`)
    vs. conventional commercial `yue-Hant-HK` (`ui-yue`) orthography.

## Modular Reference & Rule Shards

Load only the guide or domain shard needed for the task:

-   **Guides**:
    -   [UI Localization Style Guides, UX Writing & Defect Routing Playbook][ui-l10n]
        *(read whenever working on UI strings, `.xtb`/`.xmb`/`strings.xml`/`.arb`,
        Help/Marketing copy, English string descriptions, or L10n bug triage)*
    -   [4-Axis BCP-47 & Code Review Matrix][matrix]
    -   [Orthography, Register & Contributor Schema Guide][guide]
-   **Domain JSON Shards** (loaded automatically by `scripts/zh_audit_cli.py`):
    -   [Profiles, Aliases & Code Anti-Patterns][shard-prof]
        (`profiles_and_code.json`)
    -   [Glyphs, Regional Word Forms & Typos][shard-ortho]
        (`orthography_and_glyphs.json`)
    -   [Written Cantonese & Register Rules][shard-yue] (`cantonese.json`)
    -   [Everyday & Technical Regional Lexicon][shard-lex]
        (`regional_lexicon.json`)
    -   [Official Legal, Org & Toponym Translations][shard-off]
        (`official_translations.json`)

[ui-l10n]: references/ui_l10n_and_uxw_playbook.md
[matrix]: references/chinese_locale_matrix.md
[guide]: references/orthography_and_terminology_guide.md
[shard-prof]: references/profiles_and_code.json
[shard-ortho]: references/orthography_and_glyphs.json
[shard-yue]: references/cantonese.json
[shard-lex]: references/regional_lexicon.json
[shard-off]: references/official_translations.json

## Normative Standard Parameter (`standard`)

Accept `standard` from user prompts
(`standard=ui` / `standard=commercial` or `standard=official` /
`standard=educational`, *"prefer UI / commercial standard"*, or *"prefer
official / educational standard"*) and pass `--standard` to `zh_audit_cli.py`
(`text-audit`, `localize`, and `translate-term`):

| Parameter Value | Authority & Best Fit | Key Rules Selected |
| :--- | :--- | :--- |
| **`ui`** (alias `commercial`) | **Commercial Software & Platform UI Style Guides** (`zh-Hant-HK`, `yue-Hant-HK`, `zh-Hant-TW`, `zh-Hans-CN`) | Single ellipsis `…` (`U+2026`); conventional `yue-Hant-HK` `俾`/`哂`/`試吓`/`宜家`; HK commercial `群` (`群組`), `帳戶`, and `身份驗證`; unmixed `你`/`您` + consumer (`你`/`使用者` + B2C `下次先`) vs. enterprise/billing (`您`/`用戶`) + UI brackets (`[設定]`/`「設定」`/`“设置”`). |
| **`official`** (alias `educational`) | **Government, Educational & Academic Authorities** (HK EDB, TW MoE, PRC TGH/GB/T, LSHK, W3C `clreq`) | Two-char ellipsis `……` (W3C `clreq`); strict LSHK Jyutping `正字` (`畀錢`, `唔該晒`, `諗下`, `而家`, `噉樣`); HK EDB textbook `羣`, financial `賬` (`賬戶`), school `身分`, aspect `着` vs. literary `著`, and strict `formal_swc` without B2C Cantonese relaxation. |
| **`auto`** *(default)* | Surface-aware automatic selection | Resolves to **`ui`** on structured UI catalogs (`.xtb`, `.xmb`, `.xml`, `.xliff`, `.arb`, `.po`, `.strings`) and **`official`** on standalone general/educational prose. |

## Stateless CLI Invocation (`{skill_dir}`)

Substitute `{skill_dir}` with this skill's directory and run `zh_audit_cli.py`
before applying contextual judgment:

```bash
# 1. List supported 4-axis BCP-47 profiles
python3 {skill_dir}/scripts/zh_audit_cli.py profiles --json

# 2. Audit prose or UI catalogs (.md, .xml, .xliff, .xtb, .xmb, .arb, .json, .po, .strings)
#    --standard defaults to 'auto' ('ui' on catalogs, 'official' on standalone prose)
python3 {skill_dir}/scripts/zh_audit_cli.py text-audit \
  res/values-zh-rTW/strings.xml l10n/app_zh_HK.arb --json
python3 {skill_dir}/scripts/zh_audit_cli.py text-audit \
  --text "歡迎俾啲意見我哋，唔該哂！載入中……" \
  --profile yue-Hant-HK --standard ui --json
python3 {skill_dir}/scripts/zh_audit_cli.py text-audit \
  --text "請在系統帳戶群組完成身份驗證，載入中…" \
  --profile zh-Hant-HK --standard educational --json

# 3. Audit source code, English string catalogs, markup, or unified diffs
python3 {skill_dir}/scripts/zh_audit_cli.py code-audit path/to/change.diff \
  --diff-only --json

# 4. Localize copy across regional profiles (--standard ui vs official/educational)
python3 {skill_dir}/scripts/zh_audit_cli.py localize \
  --text "请在默认设置中清理内存缓存" --standard ui \
  --to zh-Hant-HK,zh-Hant-TW,zh-Hans-CN,zh-Hans-SG,zh-Hans-MY --json

# 5. Look up official statutory, org, toponym, and technical translations
python3 {skill_dir}/scripts/zh_audit_cli.py translate-term \
  "Privacy Policy" "ASEAN" "Saudi Arabia" --json
```

-   **`--profile`** (`auto` | `<bcp47>`): Auto-infers profile from locale paths
    (`values-zh-rHK`, `values-b+zh+Hant+TW`, `zh-Hant-HK.lproj`,
    `app_zh_SG.arb`) or `.arb` `@@locale`, falling back to `zh-Hant-HK`.
-   **`--register`** (`auto` | `formal_swc` | `colloquial_yue`): Overrides the
    profile's default written register.
-   **`--standard`** (`auto` | `ui` | `commercial` | `official` | `educational`):
    Unified normative standard selector (`commercial` aliases `ui`;
    `educational` aliases `official`).
-   **`--style-mode`** (`auto` | `ui` | `clreq`) & **`--cantonese-mode`**
    (`auto` | `lshk` | `ui-yue`): Optional fine-grained overrides on
    `text-audit` when mixing punctuation and Cantonese rules independently of
    `--standard`.
-   **`--format`** (`text` | `json` | `github` | `sarif`) & **`--check`**: Emits
    CI annotations or SARIF `2.1.0` reports and exits `1` on `CERTAIN` defects.
-   **`--include-code-fences`** / **`--use-opencc`**: Audits fenced code blocks
    or runs an optional `opencc` character pass when installed.

## Hybrid Audit & Localization Workflow

```mermaid
flowchart TD
  S0["1. Resolve 4-Axis Profile, Register & Surface"] --> S1["2. Run Deterministic CLI Scan"]
  S1 --> S2["3. Disambiguate Context, Style Guide & Carve-Outs"]
  S2 --> S3["4. Emit Fixes or Route to PR / TMS / Glossary"]
```

### Step 1: Anchor Target Profile, Register & Surface

| Profile | Script & Glyph | Default Register | Speech Tag | Primary Scope |
| :--- | :--- | :--- | :--- | :--- |
| `zh-Hant-HK` | `Hant` (`HK_EDB`) | `formal_swc` | `yue-Hant-HK` | HK UI (`[設定]`), Help, enterprise/billing, press |
| `yue-Hant-HK` | `Hant` (`HK_EDB`) | `colloquial_yue` | `yue-Hant-HK` | HK TTS/ASR, voice assistants, Written Cantonese copy |
| `zh-Hant-MO` | `Hant` (`HK_EDB`) | `formal_swc` | `yue-Hant-MO` | Macau formal Traditional UI & docs |
| `zh-Hant-TW` | `Hant` (`TW_MOE`) | `formal_swc` | `cmn-Hant-TW` | Taiwan UI (`「設定」`), Help & docs |
| `zh-Hans-CN` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-CN` | Mainland UI (`“设置”`), Help & docs |
| `zh-Hans-SG` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-SG` | Singapore Simplified (`華語`) |
| `zh-Hans-MY` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-MY` | Malaysia Simplified (`華語`) |

Infer unspecified profiles from locale paths (`values-zh-rHK`, `zh_TW`, `yue`,
`lang`) or ask whether a Hong Kong draft intends `formal_swc` (`zh-Hant-HK`) or
`colloquial_yue` (`yue-Hant-HK`).

### Step 2: Contextual Disambiguation Rules

Always run `zh_audit_cli.py` first (LLM tokenizers frequently blur `裏`/`裡`,
`温`/`溫`, `卻`/`却`, and `値`/`值`), then verify findings against these seven
invariants:

1.  **Official Exonyms & Glossary vs. Domestic Proper Nouns (`官方譯名` vs.
    `名從主人`)**: Adapt generic statutory concepts and foreign exonyms via
    `localize` / `translate-term`, but keep every span in `preserved_carveouts`
    — domestic agency titles (`香港個人資料（私隱）專員公署`, `經濟部智慧財產局`), local
    streets (`中環荷里活道` — never `好莱坞道`), US state `喬治亞州`, culinary
    homographs (`冰糖燉雪梨` — never `冰糖炖悉尼`), book/game/statute titles
    (`《…》`), and direct quotes — converting `Hant`↔`Hans` script characters
    only without rewriting root wording.
2.  **Collocation, Formality & Loanword Rules**: Use `迫` (`迫不及待`) vs. `逼`
    (`逼真`); `截至` + time point vs. `截止` deadline; `必需` + noun vs. `必須` + verb;
    `藉` (`藉此`) vs. `籍` (`國籍`); UI sign-in `登入` (`Hant`) / `登录` (`Hans`) rather
    than `登陸`/`登陆`; never write `您們`/`您们`, never mix `你` and `您` in one flow,
    strip plural `-s` on loanwords (`Cookie`, `API`, not `Cookies`/`APIs`), and
    localize standalone `"country"` as `國家/地區` / `國家或地區` / `国家/地区`.
3.  **Regional Word Forms, Classifiers & Surface Punctuation**: Enforce `HK`
    aspect `着` (`看着`) vs. literary `著` (`名著`) vs. `TW` all-`著`; `HK`/`TW` `身分`
    (preserving statutory `香港身份證`) vs. `CN` `身份`; `HK` financial `賬` (`賬戶`) vs.
    `TW` `帳` (`帳戶`) vs. `CN` `账`; `HK`/`CN` phone classifier `部` (`這部手機`) vs.
    `TW` `支`/`台` (`這支手機`); `HK`/`TW` `相關資訊` vs. `CN` `相关信息` and `TW` `郵遞區號` vs.
    `HK`/`CN` `郵政編碼` (keeping postal code optional in `HK`); `「…」` (`Hant`) vs.
    `“…”` (`Hans`) prose quotes; UI element brackets (`[設定]` in `zh-Hant-HK`,
    `「設定」` in `zh-Hant-TW`, unbolded `“设置”` in `zh-Hans-CN`); single `…`
    (`U+2026`) in commercial UI vs. `……` in `clreq` prose; and fullwidth CJK
    punctuation (`，；：？！`) between Chinese characters.
4.  **Register, B2C Tone & Catalog Boundary (`formal_swc` vs.
    `colloquial_yue`)**: Flag unquoted Cantonese tokens (`佢`, `冇`, `喺`, `緊要`)
    and syntactic calques (`我們走先` → `我們先走`, `好過預期` → `比預期好`, `給一份報告我` →
    `給我一份報告`) in `formal_swc` while skipping `@meta` keys,
    `translatable="false"`, `<xliff:g>`/`%1$s`/`{var}` placeholders, and
    intentional B2C HK consumer voice (`下次先`, `多買多慳`, `搵工`) under
    `--standard ui`; in `colloquial_yue`, enforce Jyutping `正字` (`山卡罅`, `畀錢`,
    `瞓覺`, `返工`, `食晒` vs. `防曬`, `嘥時間`, `諗下`, `搵工`, `呃錢`, `早唞`, `𠝹刀`, `撳掣`,
    `揀嘢`, `亂噏`, `噉樣`, `㗎`/`啩`/`囉`/`喎`/`啫`).
5.  **One-to-Many `Hans → Hant` Mergers & Japanese Kanji (`日本漢字`) Bleed**:
    Inspect `Hant` copy for 1-to-many conversion splits (`發`/`髮`, `後`/`后`,
    `乾`/`幹`/`干`, `裏`/`裡`/`里`, `復`/`複`, `歷`/`曆`, `範`/`范`, `藉`/`借`, `係`/`系`/`繫`,
    `表`/`錶`, `制`/`製`, `只`/`隻`, `准`/`準`, `征`/`徵`, `註`/`注`, `籤`/`簽`, `彙`/`匯`, and
    standalone `請稍候` vs. `稍後再試`), and replace disunified Japanese *Shinjitai*,
    1-stroke lookalike codepoints (`値` `U+5024`→`值`, `歩` `U+6B69`→`步`, `毎`
    `U+6BCE`→`每`, `黒` `U+9ED2`→`黑`, `撃`→`擊`/`击`, `広`→`廣`/`广`, `図`→`圖`/`图`),
    *Kokuji* (`労働`→`勞動`/`劳动`, `税込`→`含稅`/`含税`, `読込`→`載入`/`加载`), unassimilated
    compounds (`無料`→`免費`, `割引`→`折扣`, `注文確認`→`訂單確認`), and unquoted `の` (`的`/`嘅`)
    while preserving standalone Chinese `芸` (`芸芸眾生`), HK EDB `脱`/`税`/`悦`, Hong
    Kong `公証行`, JIS `「変換/無変換」`, and Kana/Hangul/`日本語` spans (`[秋葉原ラジオ会館]`).
6.  **Code, Resource, Description & Font Anti-Patterns**: Flag
    `split("-")`/`split("_")`, language-only subtag getters
    (`getLanguageSubtag()`, `language_subtag()`, `Locale.getLanguage()` without
    `getScript()`, iOS `NSLocaleLanguageCode` instead of
    `NSBundle.mainBundle.preferredLocalizations.firstObject`,
    `new Intl.Locale(tag).language`), binary `zh-CN`/`zh-TW` switches,
    `zh-HK`/`zh-MO` → `zh-CN` fallbacks, geo/TLD (`gl`/`country`/`.cn`)
    overriding explicit `zh-TW`/`zh-HK`/`zh-Hant` UI language, coercing source
    `zh-TW`/`zh-HK` → `zh-CN` (corrupting reverse glosses and merging
    `乾`/`幹`/`干`), bare Android `res/values-zh/`, `Locale.SIMPLIFIED_CHINESE`
    `.equals()`, unmapped speech `zh-HK` tags, bare `lang="zh"`, bare
    `Intl.Collator("zh")`, Japanese-first CSS `font-family` stacks
    (`Hiragino Sans`/`Yu Gothic`/`Meiryo` ahead of Chinese `HK`/`TC`/`SC`
    fonts), `"DO NOT TRANSLATE"` prose in message descriptions, and hardcoded
    `1K`/`5M` compact number suffixes.
7.  **Generated Catalog vs. TMS vs. Engineering Plumbing Routing**: Never edit
    generated target translation bundles (`.xtb` exports or compiled locale
    artifacts) directly in commits. Inspect the target catalog first: route
    genuine target-string errors to your Translation Management System (TMS) and
    cross-product term updates to the terminology glossary; when the catalog is
    already correct or text comes from a dynamic API, probe locale vs. geo
    parameters (`?hl=zh-HK&gl=HK` vs. `&gl=US`) and file an **engineering bug**
    against locale routing (see [UI L10n Playbook][ui-l10n]).

### Step 3: Non-Destructive Output

Group review findings by confidence (`CERTAIN` defects first,
`CONTEXT_DEPENDENT` advisories second) with `line:column`, `found → suggestion`,
and rationale. Do not overwrite files in place unless explicitly requested.
