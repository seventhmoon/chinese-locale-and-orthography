# Contributing to `chinese-locale-and-orthography`

Thank you for helping improve open-source Chinese and Cantonese localization tooling!

## Principles

1. **Public Standards Only:** Every rule, character mapping, statutory term, and rationale must rest on verifiable public authorities (recorded in [`references/sources.json`](references/sources.json): Unicode/Unihan, CLDR, W3C `clreq`, HK EDB/DoJ/CSB/PCPD, Macau PDPA, TW MoE/MOJ/NDC, PRC TGH / GB/T, LSHK Jyutping, CUHK, PolyU CLC, Words.hk, SG NTC, and MY 語範). Never introduce proprietary or internal corporate links, paths, or issue IDs.
2. **Zero Required Runtime Dependencies:** `src/zh_audit/` must run on stock Python 3.10+ using the standard library alone (`opencc` remains strictly optional behind `--use-opencc`).
3. **False-Positive Discipline (`ignore_if_part_of` & Carve-Outs):** Whenever adding a multi-character substring rule (`wrong` → `right`) to `orthography_and_glyphs.json`, `cantonese.json`, `regional_lexicon.json`, or `official_translations.json`, consider cross-morpheme compound collisions (e.g., `頭發` inside `鏡頭發生`, `視頻` inside `電視頻道`, `尋日` inside `搜尋日期`, `緊要` inside `無關緊要`) and populate `"ignore_if_part_of": [...]`.

## Repository Architecture

- `src/zh_audit/` — Modular Python package:
  - `models.py`: Core dataclasses (`Finding`, `TextSegment`), `O(log L)` `LineIndex`, and `--style-config` `StyleOverlay`.
  - `shards.py`: JSON shard loader with pre-compiled regular expressions and `is_guarded_by_compound`.
  - `catalog.py`: Line/column-accurate extractors for `.xml`, `.xtb`, `.xmb`, `.xliff`, `.stringsdict`, `.arb`, `.json`, `.xcstrings`, `.po`, `.strings`, `.yaml`, `.csv`/`.tsv`, `.srt`/`.vtt`, `.html`, and `.md`.
  - `text_engine.py`: Orthography, Unicode NFKC compatibility normalization, Kanji bleed, 1-to-many merger, lexicon, and register auditor.
  - `code_audit.py`: BCP-47, TTS/ASR, brace-scoped CSS `:lang(ja)` CJK font stack, and unified diff auditor.
  - `localize.py`: Cross-profile localization and `translate-term` lookup with `fallback_chain` and homograph guards.
  - `bilingual.py`: Source-to-target bilingual catalog QA (`bilingual-audit`).
  - `romanize.py`: LSHK Jyutping and GB/T 16159-2012 Hanyu Pinyin validator (`romanize-audit`).
  - `formatters.py` & `cli.py`: Output formatters (`text`, `json`, `github`, `sarif` `2.1.0`) and CLI entrypoint.
- `references/*.json` — Declarative domain rule shards.
- `tests/golden_corpus.json` — Declarative true-positive and false-positive regression corpus.

## Validation Before Opening a Pull Request

Run the full test suite (including shard invariant checks, golden corpus regressions, and wheel installation check):

```bash
python3 -m unittest discover -s tests -v
```

Verify that every new rule has:
1. At least one positive test case and one cross-morpheme / carve-out negative test case in `tests/golden_corpus.json` or `tests/`.
2. Valid regex syntax, non-overlapping keys, and a clear public-standard rationale.
