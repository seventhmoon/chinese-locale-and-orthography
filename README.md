# Chinese & Cantonese Locale, Orthography & UI Localization Skill

[![CI](https://github.com/seventhmoon/chinese-locale-and-orthography/actions/workflows/ci.yml/badge.svg)](https://github.com/seventhmoon/chinese-locale-and-orthography/actions/workflows/ci.yml)

An Agent Skill and zero-dependency Python 3 CLI (`scripts/zh_audit_cli.py`) for auditing, repairing, and localizing **Chinese (`zh-*`, `cmn-*`)** and **Written/Spoken Cantonese (`yue-*`)** prose, UI string catalogs, statutory terminology, and BCP-47 locale plumbing.

## Why 4-Axis Chinese Localization?

Chinese in software is not a boolean toggle between `zh-CN` and `zh-TW`. Every user-facing text, voice, collation, and font surface resolves across **four independent axes** plus **UI vs. official/educational surface standards**:

1. **Spoken Variety (`ISO 639-3`)**: Mandarin (`cmn`) vs. Cantonese (`yue`).
2. **Written Script & Glyph Standard (`ISO 15924`)**: Simplified (`Hans` / `CN_TGH`) vs. Traditional (`Hant`: Hong Kong `HK_EDB` `裏/温/衞/枱/麪/羣/着/賬戶` vs. Taiwan `TW_MOE` `裡/溫/衛/檯/麵/群/著/帳戶`).
3. **Regional Lexicon & Statutory Jurisdiction (`ISO 3166-1`)**: Hong Kong (`HK`), Macau (`MO`), Taiwan (`TW`), Mainland China (`CN`), Singapore (`SG`), and Malaysia (`MY`).
4. **Register (`語體`)**: Formal Standard Written Chinese (`formal_swc`, 書面語) vs. Written Cantonese (`colloquial_yue`, 粵文 — LSHK Jyutping `正字` vs. commercial UI conventions).

## Installation as an Agent Skill

### Via `skills` CLI (Claude Code, Cursor, Codex, Antigravity, Windsurf)

```bash
npx skills add seventhmoon/chinese-locale-and-orthography
```

### Manual Clone

```bash
# Workspace-scoped skill
git clone https://github.com/seventhmoon/chinese-locale-and-orthography.git \
  .agents/skills/chinese-locale-and-orthography
```

## Standalone CLI Quickstart

`scripts/zh_audit_cli.py` requires **Python 3.10+** with **zero third-party dependencies** (optional `opencc` pass supported via `--use-opencc`).

```bash
# 1. Inspect supported 4-axis BCP-47 profiles and legacy aliases
python3 scripts/zh_audit_cli.py profiles

# 2. Audit Written Cantonese UI copy (--standard ui vs. --standard official)
python3 scripts/zh_audit_cli.py text-audit \
  --text "歡迎俾啲意見我哋，唔該哂！載入中……" \
  --profile yue-Hant-HK --standard ui

# 3. Audit Hong Kong Traditional against strict HK EDB / clreq norms
python3 scripts/zh_audit_cli.py text-audit \
  --text "請在系統帳戶群組完成身份驗證，載入中…" \
  --profile zh-Hant-HK --standard educational

# 4. Audit structured UI catalogs (.xml, .xtb, .xmb, .xliff, .arb, .po, .strings)
python3 scripts/zh_audit_cli.py text-audit \
  res/values-zh-rTW/strings.xml l10n/app_zh_HK.arb --format github --check

# 5. Audit source code or unified git diffs for BCP-47 & CJK font anti-patterns
git diff | python3 scripts/zh_audit_cli.py code-audit --diff-only --text "$(cat)"

# 6. Localize copy across regional profiles while protecting named-entity carve-outs
python3 scripts/zh_audit_cli.py localize \
  --text "请在默认设置中清理内存缓存" --standard ui \
  --to zh-Hant-HK,zh-Hant-TW,zh-Hans-CN,zh-Hans-SG,zh-Hans-MY --json

# 7. Look up statutory, organization, and toponym translations across jurisdictions
python3 scripts/zh_audit_cli.py translate-term \
  "Privacy Policy" "ASEAN" "Saudi Arabia" --json
```

## Repository Layout

```text
chinese-locale-and-orthography/
├── SKILL.md                                        # Agent Skill entrypoint & workflow instructions
├── scripts/
│   └── zh_audit_cli.py                             # Stateless audit, localization & glossary CLI
├── references/
│   ├── ui_l10n_and_uxw_playbook.md                 # UI style guides, UX descriptions & triage guide
│   ├── chinese_locale_matrix.md                    # 4-axis BCP-47, fallback, TTS/ASR & CSS font guide
│   ├── orthography_and_terminology_guide.md        # HK_EDB vs TW_MOE, mergers, Kanji & Cantonese guide
│   ├── profiles_and_code.json                      # BCP-47 profiles, aliases & code-audit regex shard
│   ├── orthography_and_glyphs.json                 # Glyphs, 1-to-many mergers, Kanji & collocation shard
│   ├── cantonese.json                              # Written Cantonese (LSHK / UI) & SWC calque shard
│   ├── regional_lexicon.json                       # Software & everyday regional vocabulary shard
│   └── official_translations.json                  # Statutory, org, toponym & carve-out shard
└── tests/
    └── test_zh_audit_cli.py                        # Unit & integration test suite
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

[MIT](LICENSE)
