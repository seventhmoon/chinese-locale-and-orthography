# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.1] - 2026-12-24

### Fixed
- **RAM Lexicon Guard Precision (`memory_ram`):** Replaced the overly broad `"內存取"` exclusion in `references/regional_lexicon.json` with explicit locative `X內+存取` compounds (`站內存取`, `國內存取`, `境內存取`, `館內存取`, etc.) so genuine RAM fetches (`從內存取資料`, `CPU從內存取指令`, `內存取決於`, `內存取證`, `內存取樣`) are accurately flagged and localized to `記憶體` in `zh-Hant-HK` and `zh-Hant-TW`.
- **Prose Proofing Register Boundary Guard:** Clarified in `SKILL.md` and `references/grammar_style_and_tone_guide.md` that `formal_swc` register checks defer to `zh-audit`, preventing agents from manually flagging established shared written terms (such as everyday time nouns `今年`, `今日`, `夜晚`, `禮拜`) or CLI-exempt compounds as colloquialisms.

## [1.2.0] - 2026-12-24

### Added
- **Mechanical S2T Mirror Detection (`s2t-check`):** Added `detect_mechanical_s2t` and the `zh-audit s2t-check <hans> <hant> [--threshold 0.50] [--check] [--json]` CLI subcommand to separate mechanical character-only Simplified-to-Traditional mirrors from idiomatic Traditional translations using exact T2S-normalized prose-line overlap and CJK trigram Jaccard similarity (excluding fenced code blocks, HTML tags, and both inline and reference-definition Unicode IRIs).
- **OpenCC Regional Phrase Conversion (`--opencc-phrases`):** Added `--opencc-phrases` to `localize`, selecting OpenCC regional phrase configs (`s2hkp`, `s2twp`, `hk2sp`) with automatic graceful fallback to character/variant configs (`s2hk`, `s2tw`, `t2s`) when an older installed `opencc` package lacks phrase configs.
- **Unicode UAX #44 CJK Radicals Supplement Normalization (`U+2E80`–`U+2EF3`):** Added a 42-entry `Equivalent_Unified_Ideograph` fallback table shared by `text-audit` and `localize` so standalone CJK Radicals Supplement code points without NFKC decomposition (such as `⻅` `U+2EC5` → `见`/`見` and `⻯` `U+2EEF` → `竜` → `龍`/`龙`) normalize cleanly instead of self-suggesting or being missed.
- **Prose-Only Grammar & Redundancy Rules:** Added `GRAMMAR_DOUBLED_DE` (`的的`), `GRAMMAR_DOUBLED_BEI` (`被被` with quilt, vegetation, legal, and passive patient-noun guards), and `STYLE_ZHENGZAI_ZHONG` (flagging redundant `正在…中` while exempting locative `正在…的…中` clauses).
- **Expanded Linguistic Shards & Domain Guards:**
  - Expanded verified `strict_hant_to_hans` (3,374 pairs), `strict_hans_to_hant` (2,259 pairs), disunified Japanese Shinjitai/Kokuji codepoints (224 entries, with `公証行`/`芸芸眾生` carve-outs), Hong Kong `名從主人` proper-noun glyph carve-outs (+55 entries across streets, transit lines, and brands), and Traditional-in-Simplified citation exemptions (+21 entries).
  - Added `cursor`, `source_file`, and `api_call` (`auto_localize: false`) entries to `regional_lexicon.json` plus hardened domain guards across `sign_in` (Windows Registry compounds), `default` (implicit-consent compounds), `byte` (proper nouns), `source_file` (`來源檔案`/`資源檔案`/`能源檔案`), `cursor` (SQL/IndexedDB cursors), and `api_call` (telecom/VoIP calls).

### Fixed
- **Unicode IRI & Bare URL Masking:** Replaced greedy `https?://\S+` masking with RFC-3986 ASCII bare-URL spans (stopping cleanly before trailing CJK prose) plus delimited Markdown inline link target and reference-definition Unicode IRI masking, eliminating false Traditional-in-Simplified bleed warnings on Wikipedia/MDN CJK URLs without swallowing bracketed prose.
- **Markdown YAML Frontmatter & Linear Hugo Shortcode Masking:** Masked machine-metadata YAML frontmatter keys (`keywords`, `tags`, `slug`, `l10n`, etc.) while still auditing and localizing `title`/`description`/`summary` prose (carving outer YAML quotes and preserving `---` horizontal rules), and added O(N) linear Hugo non-prose shortcode pairing (`mermaid`, `highlight`, `code`, `rawhtml`) that skips code fences, inline backticks, and self-closing `file=` tags.
- **Loanword Plural `-s` Identifier Boundaries:** Exempted identifier-glued tokens (`SIG-Apps`, `SIG Apps`, `Google Apps`, `Apps/v1`, `config.IDs`) while preserving detection of prose loanword plurals (`下載Apps`, `管理多个 Apps.`, `Apps/页面`).
- **Guarded Localization & `auto_localize: false`:** Enforced `ignore_if_part_of` compound guards and `auto_localize: false` during `localize` so guarded compounds (`來源檔案`, `Windows 登錄檔`) and polysemous context-dependent terms (`呼叫`/`調用`) are never accidentally rewritten.

## [1.1.0] - 2026-12-20

### Added
- **Modular `zh_audit` Python Package & Console Entrypoint:** Refactored the monolithic CLI into `src/zh_audit/` (`models`, `shards`, `catalog`, `text_engine`, `code_audit`, `localize`, `bilingual`, `romanize`, `formatters`, `cli`) with an installable `zh-audit` script (`pip install .` / `pipx install .`) bundling `references/*.json` shards while keeping `scripts/zh_audit_cli.py` 100% backwards-compatible.
- **Unicode Normalization & Corruption Detection (`F1`):** Flag Kangxi Radicals (`U+2E80`–`U+2FD5`), CJK Compatibility Ideographs (`U+F900`–`U+FAFF`, `U+2F800`–`U+2FA1F`) via `NFKC`, unassimilated Japanese iteration mark `々` (`U+3005`, preserving `代々木`/`佐々木`), `U+FFFD` replacement characters, fullwidth format specifiers (`％1$s`), double-escaped XML/HTML entities (`&amp;copy;`), and unescaped `%` in formatted Android strings.
- **Bilingual Source-to-Target QA (`bilingual-audit`, `F2`):** Paired source/target catalog auditing for placeholder parity, ICU `plural`/`select` brace and keyword parity, untranslated English strings, `--char-limit` enforcement, standalone `"Country"` labels, and English-disambiguated homographs (`profile` vs. `personal information`, `uninstall` vs. `offload`).
- **Cantonese & Mandarin Romanization Validator (`romanize-audit`, `F3`):** Zero-dependency validators for LSHK Jyutping (`--system jyutping`, checking onset/final/tone `1`–`6`, entering-tone `-p/-t/-k` harmony, and Yale spelling leaks) and GB/T 16159-2012 Hanyu Pinyin (`--system pinyin`, checking joined multi-syllable words, tone-mark placement, `ü`/`v` orthography, `j/q/x` umlaut stripping, and apostrophe disambiguation).
- **Expanded Linguistic Shards (`F4`):**
  - Expanded verified 1-to-1 `Hans`→`Hant` (2,226 pairs) and `Hant`→`Hans` (3,367 pairs) character tables with explicit `ambiguous_hans_chars` exclusions.
  - Expanded disunified Japanese Shinjitai & Kokuji table from 24 to 194 codepoints plus compounds.
  - Added PolyU CLC / CUHK high-frequency typo pairs, decrease-by-multiples (`減少 N 倍`) grammar check, `GB/T 15835-2011` approximate numeral dunhao check (`三、五天` → `三五天`), non-standard Traditional variants (`衆`, `鷄`, `硏`, `粧`, `菓`), TW official judicial/statutory distinctions (`聲請`, `雇主`), Macau (`zh-Hant-MO`) statutory carve-outs, 60+ regional lexicon concepts, CLDR country exonyms, and CUHK/Words.hk Cantonese rules (`山旮旯`, `我哋既`→`我哋嘅`, `吾該`→`唔該`, `一舊水`→`一嚿水`, `甘多`→`咁多`).
- **Prose Proofing Guide, Public Authority Registry & `--style-config` (`F5`):** Added `references/grammar_style_and_tone_guide.md`, `references/sources.json`, and `--style-config` JSON house-style overlays.
- **Additional Catalog Formats & `stdin` Piping (`F6`, `B8`):** Added `.xcstrings`, `.stringsdict`, `.yaml`/`.yml`, `.csv`/`.tsv` (`--text-col`, `--source-col`, `--id-col`), `.srt`/`.vtt`, `.html`, and `-` / piped `stdin` support across `text-audit`, `code-audit`, `localize`, and `romanize-audit`.
- **CI & Developer Ecosystem (`E1`–`E3`):** Added reusable GitHub Action (`action.yml`), `.pre-commit-hooks.yaml`, full SARIF `2.1.0` `tool.driver.rules` + `endColumn` metadata, `tests/golden_corpus.json`, shard invariant tests, and `CONTRIBUTING.md`.

### Fixed
- **B1:** Excluded `の` (`U+306E`) and `・` (`U+30FB`) from Kana trigger span masking so `JAPANESE_NO_PARTICLE` fires reliably and transliterated names (`約翰・史密斯`) never mask neighboring Chinese text.
- **B2:** Removed false `什→甚` and `周→週` 1-to-1 mappings, removed dead multi-char entries, enforced TW MoE `脱→脫` / `税→稅` / `悦→悅`, and enforced `Hans` `幹→干` / `乾→干` (with `乾坤`/`乾隆` carve-outs).
- **B3:** Added `ignore_if_part_of` cross-morpheme compound guards across all shards (`鏡頭發生`, `處理發票`, `電影後續`, `電視頻道`, `搜尋日期`, `無關緊要`, etc.).
- **B4:** Fixed `localize` to walk `profile["fallback_chain"]` (supporting `yue-Hant-HK`), apply `--standard official` HK/TW glyph & regional forms (`人羣`, `麪包`, `書枱`, `衞生`, `身分證明`, `帳號`), convert conjunction `并→並`, and guard culinary `雪梨` (`新鮮雪梨派`) from rewriting to `悉尼`.
- **B5:** Masked XML comments (`<!-- ... -->`) and unescaped XML entities before auditing; replaced indentation-fragile `.arb` regex with a recursive position-tracking JSON parser; replaced single-line `.po` regex with a multiline state-machine gettext parser.
- **B6:** Exempted brace-scoped `:lang(ja)` / `[lang="ja"]` CSS blocks from `CSS_CJK_FONT_ORDER`, added multiline code/CSS scanning, and expanded `JAVA_LOCALE_EQUALS_CONSTANT` and `BCP47_STRING_SPLIT` for Kotlin `==` / `when`, `toLanguageTag().split("-")`, and `substringBefore("-")`.
- **B7 & B8:** Fixed `pyproject.toml` wheel/script packaging, pre-compiled all shard regexes once at load time, and replaced linear newline counting with `bisect`-backed `LineIndex`.

## [1.0.0] - 2026-11-25

### Added
- Initial release of `chinese-locale-and-orthography` skill, 5 modular JSON shards, 3 reference guides, CLI (`profiles`, `text-audit`, `code-audit`, `localize`, `translate-term`), unit tests, and GitHub Actions CI.
