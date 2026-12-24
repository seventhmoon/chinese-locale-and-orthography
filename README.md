# Chinese & Cantonese Locale, Orthography & UI Localization Skill

[![CI](https://github.com/seventhmoon/chinese-locale-and-orthography/actions/workflows/ci.yml/badge.svg)](https://github.com/seventhmoon/chinese-locale-and-orthography/actions/workflows/ci.yml)

An Agent Skill and zero-dependency Python 3 package (`zh-audit` / `scripts/zh_audit_cli.py`) for auditing, repairing, and localizing **Chinese (`zh-*`, `cmn-*`)** and **Written/Spoken Cantonese (`yue-*`)** prose, UI string catalogs, bilingual localization parity, Jyutping & Pinyin romanization, statutory terminology, and BCP-47 locale plumbing.

## Why 4-Axis Chinese Localization?

Chinese in software is not a boolean toggle between `zh-CN` and `zh-TW`. Every user-facing text, voice, collation, and font surface resolves across **four independent axes** plus **UI vs. official/educational surface standards**:

1. **Spoken Variety (`ISO 639-3`)**: Mandarin (`cmn`) vs. Cantonese (`yue`).
2. **Written Script & Glyph Standard (`ISO 15924`)**: Simplified (`Hans` / `CN_TGH`) vs. Traditional (`Hant`: Hong Kong `HK_EDB` `裏/温/衞/枱/麪/羣/牀/鈎/脱/税/悦/着/賬戶` vs. Taiwan `TW_MOE` `裡/溫/衛/檯/麵/群/床/鉤/脫/稅/悅/著/帳戶`).
3. **Regional Lexicon & Statutory Jurisdiction (`ISO 3166-1`)**: Hong Kong (`HK`), Macau (`MO`), Taiwan (`TW`), Mainland China (`CN`), Singapore (`SG`), and Malaysia (`MY`).
4. **Register (`語體`)**: Formal Standard Written Chinese (`formal_swc`, 書面語) vs. Written Cantonese (`colloquial_yue`, 粵文 — LSHK/CUHK/Words.hk `正字` vs. commercial UI conventions).

## Installation

### 1. As an Agent Skill (Claude Code, Cursor, Codex, Antigravity, Windsurf)

```bash
npx skills add seventhmoon/chinese-locale-and-orthography
```

### 2. As a Standalone Python CLI (`pip` / `pipx` / `uvx`)

```bash
pipx install git+https://github.com/seventhmoon/chinese-locale-and-orthography.git
zh-audit --version
```

## CLI Quickstart

`zh-audit` (and `python3 scripts/zh_audit_cli.py`) requires **Python 3.10+** with **zero third-party runtime dependencies**.

```bash
# 1. Inspect supported 4-axis BCP-47 profiles and legacy aliases
zh-audit profiles

# 2. Audit Written Cantonese UI copy (--standard ui vs. --standard official)
zh-audit text-audit \
  --text "歡迎俾啲意見我哋，唔該哂！載入中……" \
  --profile yue-Hant-HK --standard ui

# 3. Audit Hong Kong Traditional against strict HK EDB / clreq norms
zh-audit text-audit \
  --text "請在系統帳戶群組完成身份驗證，載入中…" \
  --profile zh-Hant-HK --standard educational

# 4. Audit structured UI catalogs (.xml, .xtb, .xmb, .xliff, .arb, .xcstrings, .po, .strings, .stringsdict, .yaml, .csv, .tsv, .srt, .vtt, .html)
zh-audit text-audit \
  res/values-zh-rTW/strings.xml l10n/app_zh_HK.arb Localizable.xcstrings \
  --format sarif --check

# 5. Bilingual source-to-target QA (placeholder parity, ICU plural/select, untranslated strings, homographs)
zh-audit bilingual-audit \
  --source l10n/app_en.arb --target l10n/app_zh_TW.arb --char-limit 80

# 6. Validate LSHK Jyutping and GB/T 16159-2012 Hanyu Pinyin
zh-audit romanize-audit --system jyutping --text "ngo5 dei6 jyut6 jyu5"
zh-audit romanize-audit --system pinyin --text "Zhōngguó Xī'ān"

# 7. Audit source code or piped git diffs for BCP-47 & CJK font anti-patterns
git diff | zh-audit code-audit --diff-only -

# 8. Localize copy across regional profiles while protecting named-entity & homograph carve-outs
zh-audit localize \
  --text "请在默认设置中查看隐私政策并清理内存缓存" --standard ui \
  --to yue-Hant-HK,zh-Hant-HK,zh-Hant-TW,zh-Hans-CN,zh-Hans-SG,zh-Hans-MY --json

# 9. Detect mechanical S2T Traditional mirrors against a Simplified source document
zh-audit s2t-check README_zh-CN.md README_zh-TW.md --threshold 0.50 --check --json

# 10. Look up statutory, organization, and toponym translations across jurisdictions
zh-audit translate-term "Privacy Policy" "ASEAN" "Saudi Arabia" --json
```

## GitHub Action & Pre-Commit Integration

### GitHub Actions (`action.yml`)

```yaml
- uses: seventhmoon/chinese-locale-and-orthography@main
  with:
    command: text-audit
    paths: "res/values-zh-rTW/strings.xml l10n/app_zh_HK.arb"
    sarif-file: zh-audit.sarif
    fail-on-certain: "true"
```

### Pre-Commit (`.pre-commit-config.yaml`)

```yaml
repos:
  - repo: https://github.com/seventhmoon/chinese-locale-and-orthography
    rev: v1.2.0
    hooks:
      - id: zh-text-audit
      - id: zh-code-audit
```

## Repository Layout

```text
chinese-locale-and-orthography/
├── SKILL.md                                        # Agent Skill entrypoint & workflow instructions
├── action.yml                                      # Reusable GitHub Action (annotations + SARIF 2.1.0)
├── .pre-commit-hooks.yaml                          # Pre-commit hook definitions
├── pyproject.toml / setup.py                       # Zero-dependency Python package & zh-audit CLI
├── src/zh_audit/                                   # Modular audit, catalog, romanization & L10n package
├── scripts/
│   └── zh_audit_cli.py                             # Backwards-compatible standalone script wrapper
├── references/
│   ├── ui_l10n_and_uxw_playbook.md                 # UI style guides, UX descriptions & triage guide
│   ├── chinese_locale_matrix.md                    # 4-axis BCP-47, fallback, TTS/ASR & CSS font guide
│   ├── orthography_and_terminology_guide.md        # HK_EDB vs TW_MOE, mergers, Kanji & Cantonese guide
│   ├── grammar_style_and_tone_guide.md             # Prose proofing checklist & --style-config overlays
│   ├── profiles_and_code.json                      # BCP-47 profiles, aliases & code-audit regex shard
│   ├── orthography_and_glyphs.json                 # Glyphs, verified 1:1 maps, 224 Shinjitai & typos
│   ├── cantonese.json                              # Written Cantonese, SWC guards & Jyutping shard
│   ├── regional_lexicon.json                       # 70+ software & everyday regional vocabulary entries
│   ├── official_translations.json                  # Statutory, Macau, CLDR exonym & carve-out shard
│   └── sources.json                                # Public authority registry & style category map
└── tests/
    ├── golden_corpus.json                          # Declarative TP/FP & cross-morpheme regression corpus
    ├── test_zh_audit_cli.py                        # Core CLI & integration test suite
    └── test_shards_and_features.py                 # B1-B8, F1-F6, shard invariant & packaging tests
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
