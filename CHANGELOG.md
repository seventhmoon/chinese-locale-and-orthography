# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
