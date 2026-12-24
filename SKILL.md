---
name: chinese-locale-and-orthography
description: Audits, repairs, and localizes Chinese and Cantonese prose, UI string catalogs, software UI localization style-guide compliance, UX writing message descriptions, bilingual source-to-target catalog parity, LSHK Jyutping and Hanyu Pinyin romanization, official statutory and proper-noun translations, and BCP-47 locale code across written scripts (Hans, Hant), spoken varieties (Mandarin cmn, Cantonese yue), regional standards (Hong Kong, Macau, Taiwan, Mainland China, Singapore, Malaysia), and registers. Use when checking Chinese or Written Cantonese text, Markdown/HTML/subtitles, or UI catalogs (.xtb, .xmb, .xml, .xliff, .arb, .xcstrings, .strings, .stringsdict, .po, .yaml, .csv, .tsv) for misused characters, Unicode compatibility/Kangxi radical leaks, Japanese Kanji / Shinjitai / Kokuji bleed, conversion traps, regional or UI style-guide mismatches, formality drift, romanization errors, or placeholder/ICU defects, when localizing copy or looking up official/glossary translations, when triaging source-code vs. TMS catalog defects, or when reviewing code and diffs for Chinese BCP-47 and CJK font-stack anti-patterns. Don't use for non-Chinese locales or audio acoustic pronunciation scoring.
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
    `GF 1001-2001`) vs. Traditional (`Hant`), where **HK EDB** (`裏/温/衞/枱/麪/羣/牀/鈎`,
    `脱/税/悦`, aspect `着` vs. literary `著`, `計劃`, `賬戶`, `身分`) and **TW MoE**
    (`裡/溫/衛/檯/麵/群/床/鉤`, `脫/稅/悅`, all-`著`, statutory noun `計畫`, `聲請`/`雇主`,
    `帳戶`, `澈底`) prescribe textbook/statutory forms (`--standard official`),
    while **commercial UI style guides** (`--standard ui` / `commercial`)
    require single `…` (`U+2026`) over `clreq` `……` and accept HK commercial
    `群` (`群組`), `帳戶`, `身份驗證`, and conventional `yue-Hant-HK` `俾`/`哂`.
3.  **Regional Lexicon, Glossary & Statutory Translations (`ISO 3166-1`)**:
    Everyday vocabulary, product glossaries, legal/IP terms, and exonyms diverge
    within the same script — e.g., `私隱政策` (`HK`/`MO`) vs. `隱私權政策` (`TW`) vs.
    `隐私政策` (`CN`/`SG`/`MY`), `個人資料` (`HK`/`MO`/`TW`/`SG`/`MY`) vs. `个人信息`
    (`CN`), `東盟` (`HK`/`MO`/`CN`) vs. `東協` (`TW`/`MY`) vs. `亚细安` (`SG`), and
    `軟件` (`HK`/`MO`) vs. `軟體` (`TW`).
4.  **Register, Formality & Orthography (`語體` & `正字`)**: Formal Standard Written
    Chinese (`formal_swc`, 書面語) vs. Written Cantonese (`colloquial_yue`, 粵文),
    consumer UI (`你`, `使用者`, plus B2C HK consumer `下次先`/`多買多慳`/`搵工` relaxation)
    vs. enterprise/billing/legal (`您`, `zh-Hant-HK` `用戶`; never `您們`/`您们`),
    collocation pairs (`迫`/`逼`, `截止`/`截至`, `必須`/`必需`, `部署`), and LSHK Jyutping
    (`lshk`) vs. conventional commercial `yue-Hant-HK` (`ui-yue`) orthography.

## Modular Reference & Rule Shards

Load only the guide or domain shard needed for the task:

-   **Guides**:
    -   [UI Localization Style Guides, UX Writing & Defect Routing Playbook][ui-l10n]
        *(read whenever working on UI strings, `.xtb`/`.xmb`/`strings.xml`/`.arb`/`.xcstrings`,
        Help/Marketing copy, English string descriptions, or L10n bug triage)*
    -   [4-Axis BCP-47 & Code Review Matrix][matrix]
    -   [Orthography, Register & Contributor Schema Guide][guide]
    -   [Prose Grammar, Style & Tone Proofing Guide][grammar-guide]
-   **Domain JSON Shards** (loaded automatically by `scripts/zh_audit_cli.py` / `zh-audit`):
    -   [Profiles, Aliases & Code Anti-Patterns][shard-prof] (`profiles_and_code.json`)
    -   [Glyphs, Verified Character Maps, Shinjitai & Typos][shard-ortho] (`orthography_and_glyphs.json`)
    -   [Written Cantonese, SWC Guards & Jyutping Inventory][shard-yue] (`cantonese.json`)
    -   [Everyday & Technical Regional Lexicon][shard-lex] (`regional_lexicon.json`)
    -   [Official Legal, Org & Toponym Translations][shard-off] (`official_translations.json`)
    -   [Public Standards Authority Registry & Style Categories][shard-src] (`sources.json`)

[ui-l10n]: references/ui_l10n_and_uxw_playbook.md
[matrix]: references/chinese_locale_matrix.md
[guide]: references/orthography_and_terminology_guide.md
[grammar-guide]: references/grammar_style_and_tone_guide.md
[shard-prof]: references/profiles_and_code.json
[shard-ortho]: references/orthography_and_glyphs.json
[shard-yue]: references/cantonese.json
[shard-lex]: references/regional_lexicon.json
[shard-off]: references/official_translations.json
[shard-src]: references/sources.json

## Normative Standard Parameter (`standard`)

Accept `standard` from user prompts
(`standard=ui` / `standard=commercial` or `standard=official` /
`standard=educational`, *"prefer UI / commercial standard"*, or *"prefer
official / educational standard"*) and pass `--standard` to `zh_audit_cli.py`
(`text-audit`, `bilingual-audit`, `localize`, and `translate-term`):

| Parameter Value | Authority & Best Fit | Key Rules Selected |
| :--- | :--- | :--- |
| **`ui`** (alias `commercial`) | **Commercial Software & Platform UI Style Guides** (`zh-Hant-HK`, `yue-Hant-HK`, `zh-Hant-TW`, `zh-Hans-CN`) | Single ellipsis `…` (`U+2026`); conventional `yue-Hant-HK` `俾`/`哂`/`試吓`/`宜家`; HK commercial `群` (`群組`), `帳戶`, and `身份驗證`; unmixed `你`/`您` + consumer (`你`/`使用者` + B2C `下次先`) vs. enterprise/billing (`您`/`用戶`) + UI brackets (`[設定]`/`「設定」`/`“设置”`). |
| **`official`** (alias `educational`) | **Government, Educational & Academic Authorities** (HK EDB, TW MoE, PRC TGH/GB/T, LSHK, W3C `clreq`) | Two-char ellipsis `……` (W3C `clreq`); strict LSHK Jyutping `正字` (`畀錢`, `唔該晒`, `諗下`, `而家`, `噉樣`); HK EDB textbook `羣`/`牀`/`鈎`, financial `賬` (`賬戶`), school `身分`, aspect `着` vs. literary `著`, TW `計畫`/`聲請`/`雇主`, and strict `formal_swc`. |
| **`auto`** *(default)* | Surface-aware automatic selection | Resolves to **`ui`** on structured UI catalogs (`.xtb`, `.xmb`, `.xml`, `.xliff`, `.arb`, `.xcstrings`, `.po`, `.strings`, `.stringsdict`, `.yaml`, `.csv`, `.tsv`) and **`official`** on standalone general/educational prose. |

## Stateless CLI Invocation (`{skill_dir}`)

Substitute `{skill_dir}` with this skill's directory and run `zh_audit_cli.py`
(or `zh-audit` if installed via `pip`/`pipx`) before applying contextual judgment:

```bash
# 1. List supported 4-axis BCP-47 profiles
python3 {skill_dir}/scripts/zh_audit_cli.py profiles --json

# 2. Audit prose, subtitles, HTML, or UI catalogs (.md, .html, .srt, .vtt, .xml, .xliff, .xtb, .xmb, .arb, .json, .xcstrings, .po, .strings, .stringsdict, .yaml, .csv, .tsv)
python3 {skill_dir}/scripts/zh_audit_cli.py text-audit \
  res/values-zh-rTW/strings.xml l10n/app_zh_HK.arb Localizable.xcstrings --json
python3 {skill_dir}/scripts/zh_audit_cli.py text-audit \
  --text "歡迎俾啲意見我哋，唔該哂！載入中……" \
  --profile yue-Hant-HK --standard ui --json
python3 {skill_dir}/scripts/zh_audit_cli.py text-audit \
  --text "請在系統帳戶群組完成身份驗證，載入中…" \
  --profile zh-Hant-HK --standard educational --json

# 3. Bilingual source-to-target QA (placeholder parity, ICU plural/select, untranslated strings, homographs)
python3 {skill_dir}/scripts/zh_audit_cli.py bilingual-audit \
  --source l10n/app_en.arb --target l10n/app_zh_TW.arb --char-limit 80 --json

# 4. Audit source code, CSS, English string catalogs, markup, or piped unified diffs
git diff | python3 {skill_dir}/scripts/zh_audit_cli.py code-audit --diff-only - --json

# 5. Validate LSHK Jyutping or GB/T 16159-2012 Hanyu Pinyin romanization
python3 {skill_dir}/scripts/zh_audit_cli.py romanize-audit \
  --system jyutping --text "ngo5 dei6 jyut6 jyu5" --json
python3 {skill_dir}/scripts/zh_audit_cli.py romanize-audit \
  --system pinyin --text "Zhōngguó Xī'ān nü3'ér" --json

# 6. Localize copy across regional profiles (--standard ui vs official/educational; optional --opencc-phrases)
python3 {skill_dir}/scripts/zh_audit_cli.py localize \
  --text "请在默认设置中查看隐私政策并清理内存缓存" --standard ui \
  --to yue-Hant-HK,zh-Hant-HK,zh-Hant-TW,zh-Hans-CN,zh-Hans-SG,zh-Hans-MY --json

# 7. Detect mechanical S2T Traditional mirrors against a Simplified source document
python3 {skill_dir}/scripts/zh_audit_cli.py s2t-check \
  README_zh-CN.md README_zh-TW.md --threshold 0.50 --check --json

# 8. Look up official statutory, org, toponym, and technical translations
python3 {skill_dir}/scripts/zh_audit_cli.py translate-term \
  "Privacy Policy" "ASEAN" "Saudi Arabia" --json
```

-   **`--profile`** (`auto` | `<bcp47>`): Auto-infers profile from locale paths,
    `.arb` `@@locale`, `.xcstrings` language keys, `.xliff`/`html` `lang`, or
    YAML root keys, falling back to `zh-Hant-HK`.
-   **`--register`** (`auto` | `formal_swc` | `colloquial_yue`): Overrides the
    profile's default written register.
-   **`--standard`** (`auto` | `ui` | `commercial` | `official` | `educational`):
    Unified normative standard selector (`commercial` aliases `ui`;
    `educational` aliases `official`).
-   **`--style-config <json>`**: Optional house-style JSON overlay overriding
    category confidence (`glossary`, `ui_punctuation`, `pronoun_register`,
    `glyph_pick`, `variant_pick`) or adding custom glossary checks.
-   **`--format`** (`text` | `json` | `github` | `sarif`) & **`--check`**: Emits
    CI annotations or SARIF `2.1.0` reports (with `rules` metadata and exact
    `endColumn` spans) and exits `1` on `CERTAIN` defects.
-   **`-` / piped `stdin`**: Supported across `text-audit`, `code-audit`,
    `localize`, and `romanize-audit`.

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
| `zh-Hant-MO` | `Hant` (`HK_EDB`) | `formal_swc` | `yue-Hant-MO` | Macau formal Traditional UI & statutory docs |
| `zh-Hant-TW` | `Hant` (`TW_MOE`) | `formal_swc` | `cmn-Hant-TW` | Taiwan UI (`「設定」`), Help & docs |
| `zh-Hans-CN` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-CN` | Mainland UI (`“设置”`), Help & docs |
| `zh-Hans-SG` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-SG` | Singapore Simplified (`華語`) |
| `zh-Hans-MY` | `Hans` (`CN_TGH`) | `formal_swc` | `cmn-Hans-MY` | Malaysia Simplified (`華語`) |

### Step 2: Contextual Disambiguation Rules

Always run `zh_audit_cli.py` first (LLM tokenizers blur `裏`/`裡`, `温`/`溫`,
`脱`/`脫`, `値`/`值`, and Kangxi/Compatibility ideographs `車`/`車`), then verify
findings against these seven invariants:

1.  **Official Exonyms & Glossary vs. Domestic Proper Nouns (`官方譯名` vs.
    `名從主人`)**: Adapt generic statutory concepts and foreign exonyms via
    `localize` / `translate-term`, keeping every span in `preserved_carveouts` —
    domestic agencies (`香港個人資料（私隱）專員公署`, `澳門衛生局`, `身份證明局`,
    `經濟部智慧財產局`), local streets (`中環荷里活道` — never `好莱坞道`), US state
    `喬治亞州`, culinary homographs (`新鮮雪梨派`, `冰糖燉雪梨` — never `悉尼`),
    work/statute titles (`《…》`), and direct quotes.
2.  **Collocation, Numerals, Formality & Loanword Rules**: Use `迫` (`迫不及待`) vs.
    `逼` (`逼真`); `部署` (not `佈署`/`布署`); `輻射` (not `幅射`); `截至` + time point vs.
    `截止` deadline; `必需` + noun vs. `必須` + verb; `藉` (`藉此`) vs. `籍` (`國籍`, `籍貫`);
    never express decreases in multiples (`減少 N 倍` → percentages/fractions);
    omit `、`/`，` in approximate adjacent numerals (`三五天`, `七八十`); use UI
    sign-in `登入` / `登录` (not `登陸`/`登陆`); never write `您們`/`您们`, never mix `你`
    and `您`, strip plural `-s` on loanwords (`Cookie`, `API`), and localize
    standalone `"Country"` as `國家/地區` / `国家/地区`.
3.  **Regional Word Forms, Classifiers & Surface Punctuation**: Enforce `HK`
    aspect `着` (`看着`) vs. literary `著` (`名著`) vs. `TW` all-`著`; `HK`/`TW` `身分`
    (preserving statutory `香港身份證` and `澳門居民身份證`) vs. `CN` `身份`; `HK`
    financial `賬` (`賬戶`) vs. `TW` `帳` (`帳戶`) vs. `CN` `账`; `HK`/`CN` phone
    classifier `部` (`這部手機`) vs. `TW` `支`/`台` (`這支手機`); `「…」` (`Hant`) vs.
    `“…”` (`Hans`) prose quotes; single `…` (`U+2026`) in commercial UI vs. `……`
    in `clreq` prose; and fullwidth CJK punctuation (`，；：？！`) between Han chars.
4.  **Register, B2C Tone & Catalog Boundary (`formal_swc` vs.
    `colloquial_yue`)**: Flag unquoted Cantonese tokens (`佢`, `冇`, `喺`, `緊要` —
    guarding cross-morpheme compounds like `無關緊要`, `搜尋日期`) and syntactic
    calques (`我們走先` → `我們先走`, `好過預期` → `比預期好`, `給一份報告我` → `給我一份報告`)
    in `formal_swc` while skipping XML comments, `@meta` keys,
    `translatable="false"`, placeholders, and B2C HK consumer CTAs (`下次先`,
    `多買多慳`, `搵工`) under `--standard ui`; defer `formal_swc` register boundaries
    to the CLI so shared written words (such as common time/calendar nouns
    `今年`/`今日`/`夜晚`/`禮拜`) and CLI-guarded compounds are not manually flagged as
    colloquialisms during prose proofing; in `colloquial_yue`, enforce CUHK /
    Words.hk / LSHK `正字` (`山旮旯`/`山卡罅`, `我哋嘅`, `唔該`, `一嚿水`, `咁多`, `畀錢`, `瞓覺`,
    `返工`, `食晒` vs. `防曬`, `嘥時間`, `諗下`, `搵工`, `呃錢`, `早唞`, `𠝹刀`, `撳掣`, `揀嘢`,
    `亂噏`, `噉樣`) without applying Mandarin `的`/`地`/`得` rules (see
    [Prose Proofing Guide][grammar-guide]).
5.  **Unicode Normalization, `Hans → Hant` Mergers & Japanese Kanji Bleed**:
    Normalize Kangxi radicals and CJK Radicals Supplement (`U+2E80`–`U+2FD5`)
    and CJK compatibility ideographs (`U+F900`–`U+FAFF`, `U+2F800`–`U+2FA1F`) via
    `NFKC` + UAX #44 `Equivalent_Unified_Ideograph`; inspect
    `Hant` copy for 1-to-many conversion splits (respecting cross-morpheme
    guards like `鏡頭發生`, `處理發票`, `電影後續`, `電視頻道`) and replace disunified
    Japanese *Shinjitai*, *Kokuji*, `々` (`U+3005`, preserving `代々木`/`佐々木`), and
    unquoted `の` (`的`/`嘅`) while preserving `芸芸眾生`, HK EDB `脱`/`税`/`悦`,
    `公証行`, `「変換/無変換」`, Western `・` names (`約翰・史密斯`), and genuine Kana
    spans (`[秋葉原ラジオ会館]`).
6.  **Code, Resource, Description & Font Anti-Patterns**: Flag
    `split("-")`/`split("_")`/`substringBefore("-")`, language-only subtag
    getters, binary `zh-CN`/`zh-TW` switches, `zh-HK`/`zh-MO` → `zh-CN`
    fallbacks, geo/TLD overriding explicit UI locale, coercing `Hant` source to
    `zh-CN`, bare Android `res/values-zh/`, Java/Kotlin `Locale.SIMPLIFIED_CHINESE`
    `.equals()` / `==`, unmapped speech `zh-HK` tags, bare `lang="zh"`, bare
    `Intl.Collator("zh")`, Japanese-first CSS `font-family` stacks outside
    `:lang(ja)` scopes, `"DO NOT TRANSLATE"` prose in descriptions, and
    hardcoded `1K`/`5M` suffixes.
7.  **Generated Catalog vs. TMS vs. Engineering Plumbing Routing**: Never edit
    generated target translation bundles (`.xtb` exports or compiled locale
    artifacts) directly in commits. Route genuine target-string errors to your
    TMS and glossary updates to terminology governance; when catalogs are
    already correct or text is dynamic, probe locale vs. geo parameters and file
    an engineering bug against locale routing (see [UI L10n Playbook][ui-l10n]).

### Step 3: Non-Destructive Output

Group review findings by confidence (`CERTAIN` defects first,
`CONTEXT_DEPENDENT` advisories second) with `line:column`, `found → suggestion`,
and rationale. Do not overwrite files in place unless explicitly requested.
