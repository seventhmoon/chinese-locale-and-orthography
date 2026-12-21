"""Deterministic LSHK Jyutping and GB/T 16159-2012 Hanyu Pinyin validators (romanize-audit)."""

from __future__ import annotations

import re
import unicodedata

from .models import Finding, LineIndex, sort_findings
from .shards import Shards

_TOKEN_RE = re.compile(r"[A-Za-z\u00C0-\u024F\u1E00-\u1EFFüÜāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ'’:]+(?:\d)?")

# Pinyin tone-marked vowel -> (base_vowel, tone_num)
_PINYIN_DIACRITIC_MAP: dict[str, tuple[str, int]] = {
    "ā": ("a", 1), "á": ("a", 2), "ǎ": ("a", 3), "à": ("a", 4),
    "ē": ("e", 1), "é": ("e", 2), "ě": ("e", 3), "è": ("e", 4),
    "ī": ("i", 1), "í": ("i", 2), "ǐ": ("i", 3), "ì": ("i", 4),
    "ō": ("o", 1), "ó": ("o", 2), "ǒ": ("o", 3), "ò": ("o", 4),
    "ū": ("u", 1), "ú": ("u", 2), "ǔ": ("u", 3), "ù": ("u", 4),
    "ǖ": ("ü", 1), "ǘ": ("ü", 2), "ǚ": ("ü", 3), "ǜ": ("ü", 4),
}

_PINYIN_INITIALS = (
    "zh", "ch", "sh",
    "b", "p", "m", "f", "d", "t", "n", "l",
    "g", "k", "h", "j", "q", "x", "r", "z", "c", "s", "y", "w", "",
)

_PINYIN_FINALS = {
    "a", "o", "e", "ai", "ei", "ao", "ou", "an", "en", "ang", "eng", "ong", "er",
    "i", "ia", "iao", "ie", "iu", "ian", "in", "iang", "ing", "iong",
    "u", "ua", "uo", "uai", "ui", "uan", "un", "uang", "ueng",
    "ü", "üe", "üan", "ün",
}

# Known multi-syllable words that require an apostrophe (隔音符號) before a/o/e under GB/T 16159-2012
_PINYIN_APOSTROPHE_TRAPS: dict[str, str] = {
    "xian": "Xi'an (if 西安; 'xian' is 鮮/先/縣)",
    "fangan": "fang'an (方案)",
    "dangan": "dang'an (檔案)",
    "jine": "jin'e (金額)",
    "chaoe": "chao'e (超額)",
    "minge": "ming'e (名額)",
    "yuer": "yu'er (餘額/育兒)",
    "tiananmen": "Tian'anmen (天安門)",
    "piao": "pi'ao (if 皮襖; 'piao' is 票/飄)",
    "dier": "di'er (第二)",
    "disan": "",  # valid without apostrophe
    "haian": "hai'an (海岸)",
    "kaolv": "kaolü (考慮)",
    "nver": "nü'er (女兒)",
}


def _expected_pinyin_tone_vowel_index(base_syllable: str) -> int:
    """Return index of vowel in base_syllable that must carry the tone mark (a > o/e > second of iu/ui)."""
    low = base_syllable.lower()
    for target in ("a", "o", "e"):
        idx = low.find(target)
        if idx != -1:
            return idx
    if "iu" in low:
        return low.find("iu") + 1
    if "ui" in low:
        return low.find("ui") + 1
    for idx, ch in enumerate(low):
        if ch in {"i", "u", "ü"}:
            return idx
    return -1


def validate_jyutping_text(file_str: str, text: str, shards: Shards) -> list[Finding]:
    findings: list[Finding] = []
    inv = shards.cantonese["jyutping_inventory"]
    onsets = sorted(inv["onsets"], key=len, reverse=True)
    finals = set(inv["finals"])
    syllabic_nasals = set(inv["syllabic_nasals"])
    entering_codas = tuple(inv["entering_codas"])
    idx_table = LineIndex(text, 1, 1)

    for m in _TOKEN_RE.finditer(text):
        raw_tok = m.group(0)
        tok = raw_tok.lower().strip("'’")
        if not tok:
            continue
        s_line, s_col = idx_table.line_col(m.start())
        e_line, e_col = idx_table.line_col(m.end())

        # 1. Missing or invalid tone digit
        if not tok[-1].isdigit():
            # Check common Yale leaks without digit or with 'h' tone marker
            sug_hint = f"{tok}1..6"
            if tok.startswith(("ch", "sh")):
                fixed_onset = ("c" if tok.startswith("ch") else "s") + tok[2:]
                sug_hint = f"{fixed_onset}<1-6> (LSHK uses 'c'/'s', not Yale/English 'ch'/'sh')"
            elif "yuh" in tok or tok.endswith(("aah", "oih", "auh", "eih", "ouh")):
                cleaned = tok.replace("yuh", "jyu").rstrip("h")
                sug_hint = f"{cleaned}<4-6> (remove Yale low-tone 'h' and append LSHK tone 1-6)"
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_MISSING_TONE",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion=sug_hint,
                    rationale="LSHK Jyutping syllables must end with an explicit tone digit 1–6.",
                    authority="LSHK_JYUTPING",
                )
            )
            continue

        tone = tok[-1]
        body = tok[:-1]
        if tone not in {"1", "2", "3", "4", "5", "6"}:
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_INVALID_TONE",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion=f"{body}<1-6>",
                    rationale=f"Jyutping tone '{tone}' is out of range; LSHK defines 6 tones (1–6).",
                    authority="LSHK_JYUTPING",
                )
            )
            continue

        # 2. Detect Yale romanization spelling leaks with tone digits (ch/sh, y+vowel, -h-)
        if body.startswith(("ch", "sh")):
            rep_onset = "c" if body.startswith("ch") else "s"
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_YALE_ONSET_LEAK",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion=f"{rep_onset}{body[2:]}{tone}",
                    rationale="LSHK Jyutping represents aspirated/fricative alveolo-palatals with 'c' and 's', not 'ch'/'sh'.",
                    authority="LSHK_JYUTPING",
                )
            )
            continue

        if body.startswith("y") and not body.startswith("yu"):
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_YALE_J_ONSET_LEAK",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion=f"j{body[1:]}{tone}",
                    rationale="LSHK Jyutping spells palatal glide /j/ with 'j' ('jat1', 'jyut6'), not Yale 'y'.",
                    authority="LSHK_JYUTPING",
                )
            )
            continue

        if body.startswith("yu"):
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_YALE_JYU_LEAK",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion=f"j{body.replace('yuh', 'yu')}{tone}",
                    rationale="Zero-initial rounded front vowel /y/ in LSHK Jyutping requires onset 'j' ('jyu', 'jyun', 'jyut').",
                    authority="LSHK_JYUTPING",
                )
            )
            continue

        # 3. Syllabic nasals m / ng (also hm / hng)
        if body in syllabic_nasals or body in {"hm", "hng"}:
            continue

        # 4. Decompose onset + final
        matched_pair: tuple[str, str] | None = None
        for onset in onsets:
            if body.startswith(onset):
                rem = body[len(onset) :]
                if rem in finals:
                    matched_pair = (onset, rem)
                    break

        if matched_pair is None:
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_INVALID_SYLLABLE",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion="Verify onset + nucleus + coda against LSHK Jyutping table",
                    rationale=f"'{body}' is not a valid LSHK Jyutping onset + final combination.",
                    authority="LSHK_JYUTPING",
                )
            )
            continue

        _, final = matched_pair
        if final.endswith(entering_codas) and tone not in {"1", "3", "6"}:
            findings.append(
                Finding(
                    file=file_str,
                    line=s_line,
                    column=s_col,
                    end_line=e_line,
                    end_column=e_col,
                    rule_id="JYUTPING_ENTERING_TONE_MISMATCH",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="cantonese_romanization",
                    found=raw_tok,
                    suggestion=f"{body}1 / {body}3 / {body}6",
                    rationale=f"Checked entering-tone syllables ending in -p/-t/-k only occur with Jyutping tones 1, 3, or 6 (found tone {tone}).",
                    authority="LSHK_JYUTPING",
                )
            )

    return sort_findings(findings)


def _validate_single_pinyin_syllable(raw_syl: str) -> tuple[bool, str, str, str]:
    """Return (is_valid, rule_id, suggestion, rationale) for one Pinyin syllable."""
    syl = unicodedata.normalize("NFC", raw_syl.strip())
    low = syl.lower()

    # Check 'v' substitute for 'ü' (e.g. lv4, nv3, lve)
    if "v" in low:
        fixed = low.replace("v", "ü")
        return (
            False,
            "PINYIN_V_FOR_UMLAUT_U",
            fixed,
            "GB/T 16159-2012 requires 'ü' (e.g. 'lü', 'nü') rather than keyboard substitute 'v'.",
        )
    if "u:" in low:
        fixed = low.replace("u:", "ü")
        return (
            False,
            "PINYIN_COLON_UMLAUT",
            fixed,
            "Replace ASCII 'u:' with 'ü' in Hanyu Pinyin orthography.",
        )

    # Strip optional trailing tone digit 1-5
    tone_digit = ""
    if low[-1].isdigit():
        tone_digit = low[-1]
        if tone_digit not in {"1", "2", "3", "4", "5"}:
            return (
                False,
                "PINYIN_INVALID_TONE",
                f"{low[:-1]}<1-5>",
                f"Hanyu Pinyin tone '{tone_digit}' is invalid; tones must be 1–4 (or 5 for neutral tone).",
            )
        low = low[:-1]

    # Inspect diacritics & verify tone placement rule
    marked_indices: list[int] = []
    base_chars: list[str] = []
    detected_tone = 0
    for idx, ch in enumerate(low):
        if ch in _PINYIN_DIACRITIC_MAP:
            b_ch, t_no = _PINYIN_DIACRITIC_MAP[ch]
            base_chars.append(b_ch)
            marked_indices.append(idx)
            detected_tone = t_no
        else:
            base_chars.append(ch)
    base = "".join(base_chars)

    if len(marked_indices) > 1:
        return (
            False,
            "PINYIN_MULTIPLE_TONE_MARKS",
            base,
            "A single Hanyu Pinyin syllable cannot carry multiple tone diacritics (did you omit an apostrophe or space?).",
        )

    if marked_indices:
        exp_idx = _expected_pinyin_tone_vowel_index(base)
        if exp_idx != -1 and marked_indices[0] != exp_idx:
            return (
                False,
                "PINYIN_MISPLACED_TONE_MARK",
                f"Place tone {detected_tone} on '{base[exp_idx]}' in '{base}'",
                "GB/T 16159-2012 places tone marks by priority 'a > o/e > second vowel of iu/ui'.",
            )

    # Check j/q/x/y + ü orthography rule (must drop umlaut dots -> ju/qu/xu/yu)
    if base.startswith(("jü", "qü", "xü", "yü")):
        fixed_base = base[0] + base[1:].replace("ü", "u") + tone_digit
        return (
            False,
            "PINYIN_JQX_REDUNDANT_UMLAUT",
            fixed_base,
            "After 'j', 'q', 'x', and 'y', 'ü' is written as 'u' without diaeresis ('ju', 'qu', 'xu', 'yu') under GB/T 16159-2012.",
        )

    # Allow erhua trailing 'r' (e.g., yidianr -> yidian + r)
    candidates = [base]
    if base.endswith("r") and base != "er" and len(base) > 2:
        candidates.append(base[:-1])

    for cand in candidates:
        if cand in {"m", "n", "ng", "hm", "hng"}:
            return True, "", "", ""
        for init in _PINYIN_INITIALS:
            if cand.startswith(init):
                fin = cand[len(init) :]
                if init in {"y", "w"}:
                    # y/w orthographic syllables: yi, ya, yao, ye, you, yan, yin, yang, ying, yong, yu, yue, yuan, yun;
                    # wu, wa, wo, wai, wei, wan, wen, wang, weng
                    yw_valid = {
                        "yi", "ya", "yao", "ye", "you", "yan", "yin", "yang", "ying", "yong",
                        "yu", "yue", "yuan", "yun",
                        "wu", "wa", "wo", "wai", "wei", "wan", "wen", "wang", "weng",
                    }
                    if cand in yw_valid:
                        return True, "", "", ""
                    continue
                if init in {"j", "q", "x"} and fin in {"u", "ue", "uan", "un"}:
                    return True, "", "", ""
                if init in {"b", "p", "m", "f"} and fin == "eng":
                    return True, "", "", ""
                if init == "" and fin and fin[0] in {"i", "u", "ü"}:
                    continue
                if fin in _PINYIN_FINALS:
                    # ü with non-n/l initials is invalid (already handled j/q/x above)
                    if fin.startswith("ü") and init not in {"n", "l"}:
                        continue
                    return True, "", "", ""

    return (
        False,
        "PINYIN_INVALID_SYLLABLE",
        "Check Hanyu Pinyin spelling or insert apostrophe (') before a/o/e",
        f"'{raw_syl}' is not a valid GB/T 16159-2012 Hanyu Pinyin syllable.",
    )


def _segment_joined_pinyin(word: str) -> list[str] | None:
    """Segment a GB/T 16159-2012 joined Pinyin word (e.g. 'zhōngguó', 'Běijīng') into valid syllables.

    Non-initial syllables starting with a/o/e without an apostrophe are rejected so
    missing-apostrophe errors (e.g. 'fāngàn' instead of 'fāng'àn') are still caught.
    """
    n = len(word)
    memo: dict[int, list[str] | None] = {}

    def _dfs(pos: int) -> list[str] | None:
        if pos == n:
            return []
        if pos in memo:
            return memo[pos]
        max_end = min(n, pos + 8)
        for end in range(max_end, pos, -1):
            cand = word[pos:end]
            if pos > 0:
                first_base = _PINYIN_DIACRITIC_MAP.get(cand[0].lower(), (cand[0].lower(), 0))[0]
                if first_base in {"a", "o", "e"}:
                    continue
            ok, _, _, _ = _validate_single_pinyin_syllable(cand)
            if ok:
                rest = _dfs(end)
                if rest is not None:
                    memo[pos] = [cand] + rest
                    return memo[pos]
        memo[pos] = None
        return None

    return _dfs(0)


def validate_pinyin_text(file_str: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    idx_table = LineIndex(text, 1, 1)

    for m in _TOKEN_RE.finditer(text):
        raw_word = m.group(0)
        s_line, s_col = idx_table.line_col(m.start())
        e_line, e_col = idx_table.line_col(m.end())

        norm_plain = "".join(
            _PINYIN_DIACRITIC_MAP.get(ch, (ch, 0))[0]
            for ch in unicodedata.normalize("NFC", raw_word.lower())
        )
        # Check apostrophe disambiguation traps on un-apostrophized multi-syllable compounds
        if "'" not in raw_word and "’" not in raw_word:
            no_digits = re.sub(r"\d", "", norm_plain)
            if no_digits in _PINYIN_APOSTROPHE_TRAPS and _PINYIN_APOSTROPHE_TRAPS[no_digits]:
                sug = _PINYIN_APOSTROPHE_TRAPS[no_digits]
                conf = "CONTEXT_DEPENDENT" if no_digits in {"xian", "piao"} else "CERTAIN"
                findings.append(
                    Finding(
                        file=file_str,
                        line=s_line,
                        column=s_col,
                        end_line=e_line,
                        end_column=e_col,
                        rule_id="PINYIN_MISSING_APOSTROPHE",
                        confidence=conf,
                        severity="MEDIUM" if conf == "CONTEXT_DEPENDENT" else "HIGH",
                        category="romanization",
                        found=raw_word,
                        suggestion=sug,
                        rationale="GB/T 16159-2012 requires an apostrophe (') before a/o/e-initial non-first syllables ('Xi'an', 'fang'an', 'jin'e').",
                        authority="CN_GBT_16159",
                    )
                )
                if conf == "CERTAIN":
                    continue

        # Split by apostrophe or internal tone digits (e.g. "zhong1guo2" -> ["zhong1", "guo2"])
        parts = re.split(r"['’]", raw_word)
        for part in parts:
            if not part:
                continue
            sub_syls = [s for s in re.findall(r"[^\d]+\d?", part) if s]
            for sub in sub_syls:
                ok, r_id, sug, rat = _validate_single_pinyin_syllable(sub)
                if ok:
                    continue
                # Try GB/T 16159-2012 word-joined multi-syllable segmentation (e.g. 'zhōngguó')
                if not any(ch in sub.lower() for ch in ("v", ":")) and _segment_joined_pinyin(sub) is not None:
                    continue
                findings.append(
                    Finding(
                        file=file_str,
                        line=s_line,
                        column=s_col,
                        end_line=e_line,
                        end_column=e_col,
                        rule_id=r_id,
                        confidence="CERTAIN",
                        severity="HIGH",
                        category="romanization",
                        found=sub,
                        suggestion=sug,
                        rationale=rat,
                        authority="CN_GBT_16159",
                    )
                )

    return sort_findings(findings)
