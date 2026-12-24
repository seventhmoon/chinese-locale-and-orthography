# Prose Grammar, Style & Tone Proofing Guide

Use this checklist alongside deterministic `zh-audit text-audit` output when performing model-assisted editorial review of Chinese (`formal_swc`) or Written Cantonese (`colloquial_yue`) prose, release notes, help articles, and UI microcopy.

---

## 1. Register Guard First: `formal_swc` vs. `colloquial_yue`

Before applying any grammatical or stylistic edit, verify the active `register`:

- **`formal_swc` (`書面語`)**: Apply Standard Written Chinese grammar rules below (`的`/`地`/`得` structural particles, Mandarin-compatible classifiers, ban on unquoted Cantonese particles `嘅`/`咁`/`咗`/`喺`/`冇` and syntactic calques `走先`/`好過`/`給一份報告我`). Defer `formal_swc` register boundaries to `zh-audit`: reserve prose colloquialism flags for unmistakable informal slang or sentence-final particles (`搞定`, `蠻好`, `超讚`, `啦`/`喔`/`耶`), and never manually re-flag CLI-exempt compounds or standard pan-Chinese written words (such as everyday time nouns `今年`, `今日`, `夜晚`, `禮拜`) as Cantonese or colloquial drift.
- **`colloquial_yue` (`粵文`, e.g., `yue-Hant-HK`)**: **Do NOT apply Standard Written Chinese `的`/`地`/`得` or Mandarin syntactic rules.** Written Cantonese legitimately uses:
  - Possessive/attributive `嘅` (`我哋嘅設定`, never `我哋既設定`), manner `咁` (`慢慢咁行`), degree `咁` (`咁好`) vs. demonstrative `噉` (`噉樣`), and resultative `得` (`做得好`).
  - Post-verbal adverbs (`行先`, `試下先`), comparative `Adj + 過 + NP` (`快過以前`), and double-object `畀 + DO + IO` (`畀份報告我`).
  - Cantonese classifiers (`架車`, `部手機`, `間屋`, `嚿石頭`/`一嚿水`, `條片`, `張相`).

---

## 2. Grammar & Structural Checklist (`formal_swc`)

1. **Structural Particles (`的` / `地` / `得`)**:
   - `的` (`白勺的`) modifies **nouns / noun phrases** (`清晰的畫面`, `系統的預設值`).
   - `地` (`土也地`) turns **adjectives/phrases into adverbials before verbs** (`仔細地檢查`, `迅速地回應`, `持續地更新`).
   - `得` (`雙人得`) follows **verbs/adjectives to introduce degree or result complements** (`載入得很快`, `解釋得十分清楚`).
2. **Quantifier & Multiple Fallacies (`倍數` & `概數`)**:
   - **Never express decreases or reductions using multiples (`減少／降低／下跌／縮短 + N倍`)**: Mathematically, "reducing by 3 times" is ill-defined; rewrite as fractions or percentages (`減少三分之二`, `降低 75%`, or `縮短為原來的三分之一`).
   - **Approximate Adjacent Numerals (`GB/T 15835-2011`)**: Do not insert an enumeration comma (`、`) between adjacent integers expressing an approximation (`三五天`, `七八十歲`, `兩三個檔案` — not `三、五天` or `七、八十歲`). Keep `、`/`/` when referring to exact discrete items (`第三、五天` = "Days 3 and 5").
3. **Classifier (`量詞`) Precision & Regional Fit**:
   - Match classifiers to both the noun and regional norm: `這部手機` (`HK`/`MO`/`CN`) vs. `這支手機`/`這台手機` (`TW`); `一封電郵` (`HK`) / `一封電子郵件` (`TW`/`CN`); `一則通知`/`一條通知`; `一項設定`.
   - Avoid translationese overuse of `一個` (`作為一個開發者` → `身為開發者` / `作為開發人員`).
4. **Faulty Sentence Constructions (`常見語病`)**:
   - **Missing subject from prepositional lead-in**: `"透過這次更新，使系統更加穩定"` drops the subject; delete either `透過` or `使` (`"這次更新使系統更加穩定"` or `"透過這次更新，系統更加穩定"`).
   - **Two-sided vs. one-sided mismatch (`兩面對一面`)**: `"能否成功登入，取決於網路連線正常"` → `"能否成功登入，取決於網路連線是否正常"`.
   - **Double negation accidents**: `"切忌不要關閉電源"` (literally "avoid not turning off") → `"切勿關閉電源"` or `"請勿關閉電源"`.

---

## 3. Style & Readability Checklist

1. **Trim Nominalization & Translationese (`去歐化冗詞`)**:
   - Replace `進行 + V-noun` padding (`進行下載` → `下載`, `進行編輯` → `編輯`, `作出調整` → `調整`, `加以改善` → `改善`).
   - Replace passive `被` calques where Chinese prefers active or topic-comment voice (`檔案已經被刪除` → `檔案已刪除`; `你的要求已被送出` → `已送出你的要求`).
2. **Break Run-On Comma Chains (`一逗到底`)**:
   - Chinese prose frequently chains four or five independent clauses with `，`. Split distinct actions or causal breaks with `。` or `；`, keeping UI banner/toast strings to 1–2 crisp clauses.
3. **Parallelism in Lists & Menus**:
   - Keep menu items and bullet leads grammatically parallel (all verb-object `新增帳戶` / `管理權限` / `匯出報表`, or all noun phrases `帳戶設定` / `權限管理` / `報表匯出`).

---

## 4. Tone, Audience & Customization (`--style-config`)

Always state the **detected tone and audience** before proposing stylistic rewrites:

| Surface / Audience | Pronouns & Address | Lexical & Punctuation Expectations |
| :--- | :--- | :--- |
| **Consumer App / Mobile UI** | Unmixed `你`; `使用者` (`TW`/`HK` UI) or `用户` (`CN`) | Direct active verbs (`立即更新`, `稍後再試`), single ellipsis `…`, region-appropriate UI brackets (`[設定]` / `「設定」` / `“设置”`). |
| **Enterprise / Cloud / Fintech / Legal** | Unmixed `您` (never `您們`); `用戶`/`客戶` | Formal `formal_swc`, zero colloquial particles or B2C Cantonese relaxations, statutory precision (`私隱政策` vs. `隱私權政策` vs. `隐私政策`). |
| **Educational / Editorial / Print** | Context-dependent (`你` or third-person) | `--standard official` glyphs (`HK_EDB` `裏/温/衞/枱/麪/羣/着`, `TW_MOE` `裡/溫/衛/檯/麵/群/著/計畫`, `LSHK` `畀/晒/試下/而家/噉樣`), two-char ellipsis `……` (`clreq`). |

### Supplying Organization House-Style Overlays (`--style-config`)

Teams with house-style preferences can pass `--style-config path/to/style.json` to `zh-audit text-audit` without fork-editing shards:

```json
{
  "category_overrides": {
    "ui_punctuation": "CONTEXT_DEPENDENT",
    "pronoun_register": "CERTAIN",
    "glyph_pick": "CONTEXT_DEPENDENT",
    "glossary": "CERTAIN",
    "variant_pick": "CERTAIN"
  },
  "disabled_rules": ["QUOTE_STYLE_HANT"],
  "custom_forbidden": [
    {
      "profiles": ["zh-Hant-TW"],
      "wrong": "用戶體驗",
      "right": "使用者體驗",
      "confidence": "CERTAIN",
      "rationale": "House glossary standardizes UX as '使用者體驗' in Taiwan."
    }
  ]
}
```
