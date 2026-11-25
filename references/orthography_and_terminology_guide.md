# Orthography, Register & Contributor Schema Guide

This guide documents the linguistic principles behind `scripts/zh_audit_cli.py` and the JSON schema for extending the five rule shards under `references/`.

## 1. Traditional Glyph Divergence: `HK_EDB` vs. `TW_MOE`

Hong Kong Education Bureau (`香港教育局《常用字字形表》`, `HK_EDB`) and Taiwan Ministry of Education (`教育部《國字標準字體》`, `TW_MOE`) prescribe distinct codepoints or word forms within `Hant`:

| Concept | `HK_EDB` (`--standard official`) | `HK` Commercial UI (`--standard ui`) | `TW_MOE` (`zh-Hant-TW`) | `CN_TGH` (`zh-Hans-*`) | Notes & Carve-Outs |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Inside / lining | `裏` (`U+88CF`) | `裏` (accepts `裡` in legacy fonts, prefers `裏`) | `裡` (`U+88E1`) | `里` (`U+91CC`) | Never convert unit/proper `里` (`公里`, `鄰里`, `阿里巴巴`, `荷里活`). |
| Warm / temp | `温` (`U+6E29`) | `温` | `溫` (`U+6EAB`) | `温` (`U+6E29`) | `日` vs. `囚` top component. |
| Guard / health | `衞` (`U+885E`) | `衛` / `衞` | `衛` (`U+885B`) | `卫` (`U+536B`) | e.g., `世界衞生組織` (`HK` official) vs. `世界衛生組織` (`TW` / `HK` UI). |
| Desk / counter | `枱` (`U+67B1`) | `枱` / `檯` | `檯` (`U+6AA3`) | `台` (`U+53F0`) | Preserve stage/toponym `台`/`臺` (`舞台`, `台灣`/`臺灣`, `天文台`). |
| Noodles / flour | `麪` (`U+9EBA`) | `麵` / `麪` | `麵` (`U+9EB5`) | `面` (`U+9762`) | `麪包` (`HK` official) vs. `麵包` (`TW`). |
| Group / crowd | `羣` (`U+7FA3`) | `群` (`U+7FA4`) | `群` (`U+7FA4`) | `群` (`U+7FA4`) | `羣組` in HK EDB vs. `群組` in commercial UI & TW. |
| Account / bill | `賬戶` / `結賬` | `帳戶` / `結帳` (accepts `賬`) | `帳戶` / `結帳` | `账户` / `结账` | TW MoE rejects `賬`; HK EDB distinguishes financial `賬` from `帳篷`. |
| Identity | `身分` | `身份` / `身分` | `身分` | `身份` | Always preserve statutory `香港身份證` in HK and `國民身分證` in TW. |
| Aspect vs. literary | Aspect `着` (`看着`) / literary `著` (`名著`) | `着` / `著` | All `著` (`看著`, `名著`) | Aspect `着` / literary `著` | `着` (`U+7740`) is always flagged in `zh-Hant-TW`. |
| Plan (noun/verb) | `計劃` (both) | `計劃` | Noun `計畫` / verb `計劃` | `计划` | Taiwan statutory/official style uses `專案計畫` (noun) vs. `計劃前往` (verb). |

Note that HK EDB also shares `脱` (`U+8131`), `税` (`U+7A0E`), and `悦` (`U+60A6`) with `CN_TGH`, whereas `TW_MOE` uses `脫` (`U+812B`), `稅` (`U+7A05`), and `悅` (`U+6085`). Never misclassify HK EDB `脱`/`税`/`悦` as Japanese Kanji bleed.

## 2. One-to-Many `Hans → Hant` Conversion Traps

Naive character-by-character conversion from Simplified to Traditional frequently picks the wrong polysemous glyph:

- **`發` / `髮`**: `出發`, `發送` (`發`) vs. `頭髮`, `理髮`, `千鈞一髮`, `令人髮指` (`髮`).
- **`後` / `后` & `候` / `後`**: `以後`, `最後`, `後台` (`後`) vs. `皇后`, `太后`, `天后`, `影后` (`后`); standalone verb `請稍候` ("Please wait") vs. adverbial `稍後再試` ("Try again later").
- **`乾` / `幹` / `干`**: `餅乾`, `乾淨`, `乾燥`, `乾杯` (`乾`) vs. `才幹`, `骨幹`, `幹活` (`幹`) vs. `干擾`, `干涉`, `干預`, `不相干` (`干`).
- **`復` / `複`**: `恢復`, `康復`, `復興` (`復`) vs. `複雜`, `複製`, `重複` (`複`).
- **`歷` / `曆`**: `歷史`, `經歷`, `履歷` (`歷`) vs. `日曆`, `農曆`, `行事曆` (`曆`).
- **`係` / `系` / `繫`**: `關係`, `沒關係` (`係`) vs. `系統`, `系列`, `學系` (`系`) vs. `聯繫`, `維繫` (`繫`).
- **`制` / `製`**: `制度`, `限制`, `控制`, `機制` (`制`) vs. `製造`, `製作`, `複製`, `定製`, `錄製` (`製`).
- **`准` / `準`**: `批准`, `准許`, `不准` (`准`) vs. `準備`, `標準`, `準確`, `精準` (`準`).
- **`註` / `注` & `籤` / `簽`**: `註冊`, `註銷`, `備註` (`註`) vs. `注意`, `關注` (`注`); `書籤`, `標籤`, `頁籤`, `抽籤` (`籤`) vs. `簽名`, `簽證`, `簽署` (`簽`).

## 3. Disunified Japanese Kanji (`新字体` / `国字`) Bleed

Fonts, OCR, and multilingual LLM tokenizers often leak Japanese codepoints into Chinese copy:

- **1-Stroke Disunified Lookalikes**: `値` (`U+5024` → `值` `U+503C`), `歩` (`U+6B69` → `步` `U+6B65`), `毎` (`U+6BCE` → `每` `U+6BCF`), `黒` (`U+9ED2` → `黑` `U+9ED1`).
- **Shinjitai Codepoints**: `撃`→`擊`/`击`, `広`→`廣`/`广`, `図`→`圖`/`图`, `発`→`發`/`发`, `変`→`變`/`变`, `売`→`賣`/`卖`, `続`→`續`/`续`, `読`→`讀`/`读`, `訳`→`譯`/`译`, `択`→`擇`/`择`, `検`→`檢`/`检`, `権`→`權`/`权`, `観`→`觀`/`观`, `録`→`錄`/`录`, `転`→`轉`/`转`, `伝`→`傳`/`传`, `価`→`價`/`价`.
- **Kokuji & Unassimilated Japanese UI Compounds**: `労働`→`勞動`/`劳动`, `税込`→`含稅`/`含税`, `読込`→`載入`/`加载`, `無料`→`免費`/`免费`, `割引`→`折扣`, `注文確認`→`訂單確認`/`订单确认`, and unquoted possessive `の` between Han characters (`的` in `formal_swc`, `嘅` in `colloquial_yue`).
- **Mandatory Carve-Outs**: Preserve classical Chinese `芸芸眾生`/`芸香` (flagging `芸術`→`藝術`), Hong Kong trade term `公証行` (flagging `認証`→`認證`), JIS keyboard label `「変換/無変換」`, and genuine Japanese proper nouns/spans containing Kana (`[秋葉原ラジオ会館]`).

## 4. Register Discipline: `formal_swc` vs. `colloquial_yue`

- **In `formal_swc` (`書面語`)**: Flag unquoted Cantonese function words (`佢`, `冇`, `喺`, `係咪`, `唔該`, `點解`, `邊度`, `嘢`, `㗎`, `囉`, `喎`) and syntactic calques (`我們走先` → `我們先走`, `好過預期` → `比預期好`, `給一份報告我` → `給我一份報告`). Under `--standard ui`, B2C HK consumer CTAs (`下次先`, `多買多慳`, `搵工`) emit `CONTEXT_DEPENDENT` advisories rather than blocking `CERTAIN` errors.
- **In `colloquial_yue` (`粵文`)**: Enforce LSHK Jyutping `正字` (`山卡罅`, `瞓覺`, `返工`, `食晒` vs. `防曬`, `嘥時間`, `搵工`, `呃錢`, `早唞`, `𠝹刀`, `撳掣`, `揀嘢`, `亂噏`), applying `lshk` (`畀`/`晒`/`試下`/`而家`/`噉樣`) under `--standard official` and relaxing conventional `俾`/`哂`/`試吓`/`宜家`/`咁樣` under `--standard ui` (`--cantonese-mode ui-yue`).

## 5. Extending JSON Shards (`references/*.json`)

All five shards are UTF-8 JSON files with a top-level `"schema_version": "1.0.0"` loaded statelessly by `scripts/zh_audit_cli.py`:

1. `profiles_and_code.json`: Add BCP-47 aliases under `"aliases"` (lowercase keys) and regex rules under `"code_antipatterns"` (`id`, `confidence`, `severity`, `category`, `regex`, `suggestion`, `rationale`).
2. `orthography_and_glyphs.json`: Add character triples under `"glyph_variants"`, `Hans → Hant` splits under `"hant_one_to_many_mergers"`, Kanji rules under `"japanese_kanji_bleed"`, and collocations under `"collocation_and_typo_rules"`.
3. `cantonese.json`: Add SWC leak markers under `"formal_swc_cantonese_leaks"` and `粵文` typos under `"colloquial_yue_orthography"`.
4. `regional_lexicon.json`: Add software/everyday vocabulary under `"entries"` with `"variants"` per BCP-47 profile and optional `"forbidden_by_profile"`.
5. `official_translations.json`: Add statutory/org/toponym mappings under `"terms"` and protected named entities/homographs under `"preserved_carveouts"`.

Run `python3 -m unittest discover -s tests` after editing any shard to verify zero regressions and carve-out safety.
