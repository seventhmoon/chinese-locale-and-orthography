"""Core Chinese & Cantonese prose and UI catalog auditing engine."""

from __future__ import annotations

import re
import unicodedata

from .catalog import DOUBLE_ESCAPED_ENTITY_RE
from .models import Finding, LineIndex, StyleOverlay, TextSegment, segment_span_location
from .shards import Shards, is_guarded_by_compound

PLACEHOLDER_PATTERNS = (
    re.compile(r"<xliff:g\b[^>]*>.*?</xliff:g>", re.DOTALL),
    re.compile(r"<ph\b[^>]*>.*?</ph>", re.DOTALL),
    re.compile(r"<[^>]+>"),
    re.compile(r"%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA@%]"),
    re.compile(r"\{\{[^{}\n]+\}\}"),
    re.compile(r"\{[A-Za-z0-9_., :#/-]+\}"),
    re.compile(r"https?://\S+"),
    re.compile(r"\\[nrt\"'\\]"),
)

CODE_FENCE_PATTERNS = (
    re.compile(r"```.*?```", re.DOTALL),
    re.compile(r"`[^`\n]+`"),
)

# Excludes Hiragana の (U+306E) and Katakana middle dot ・ (U+30FB) so:
#   1) unquoted 'の' in Chinese prose reaches JAPANESE_NO_PARTICLE, and
#   2) transliterated names like '約翰・史密斯' never mask adjacent Chinese clauses.
_KANA_NON_NO_NON_DOT = r"[\u3041-\u306d\u306f-\u30fa\u30fc-\u30ff\uac00-\ud7af]"

KANA_HANGUL_SPAN_PATTERNS = (
    re.compile(rf"\[[^\]]*{_KANA_NON_NO_NON_DOT}[^\]]*\]"),
    re.compile(rf"「[^」]*{_KANA_NON_NO_NON_DOT}[^」]*」"),
    re.compile(rf"『[^』]*{_KANA_NON_NO_NON_DOT}[^』]*』"),
    re.compile(
        rf"(?:[\u4e00-\u9fff]{{0,3}}{_KANA_NON_NO_NON_DOT}+[\u4e00-\u9fff]{{0,3}})+"
    ),
)

QUOTED_SPEECH_PATTERNS = (
    re.compile(r"「[^」]*」"),
    re.compile(r"『[^』]*』"),
    re.compile(r"“[^”]*”"),
)

CJK_CHAR_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ceaf]")
JAPANESE_NO_RE = re.compile(r"(?<=[\u4e00-\u9fff])の(?=[\u4e00-\u9fff])")
ELLIPSIS_UI_RE = re.compile(r"……|(?<=[\u4e00-\u9fff])\.\.\.")
ELLIPSIS_CLREQ_RE = re.compile(r"(?<!…)…(?!…)|(?<=[\u4e00-\u9fff])\.\.\.")
CURLY_QUOTES_RE = re.compile(r"[“”]")
CORNER_QUOTES_RE = re.compile(r"[「」]")
HALFWIDTH_PUNCT_RE = re.compile(r"(?<=[\u4e00-\u9fff])([,;?!:])(?=[\u4e00-\u9fff])")
FULLWIDTH_PRINTF_RE = re.compile(r"％(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA@]")
ANDROID_VALID_FMT_RE = re.compile(r"%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA]")
ANDROID_BARE_PERCENT_RE = re.compile(r"(?<!%)%(?!(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA%])")

HALFWIDTH_MAP = {",": "，", ";": "；", ":": "：", "?": "？", "!": "！"}


def mask_spans(text: str, patterns: tuple[re.Pattern[str], ...] | list[re.Pattern[str]]) -> str:
    chars = list(text)
    for pat in patterns:
        for m in pat.finditer(text):
            for idx in range(m.start(), m.end()):
                if chars[idx] != "\n":
                    chars[idx] = "\x00"
    return "".join(chars)


def mask_literals(text: str, literals: list[str] | set[str] | tuple[str, ...]) -> str:
    chars = list(text)
    for lit in sorted(set(literals), key=len, reverse=True):
        if not lit:
            continue
        start = 0
        while True:
            idx = text.find(lit, start)
            if idx == -1:
                break
            for pos in range(idx, idx + len(lit)):
                if chars[pos] != "\n":
                    chars[pos] = "\x00"
            start = idx + len(lit)
    return "".join(chars)


def _is_kangxi_or_cjk_compat(cp: int) -> bool:
    return (
        (0x2E80 <= cp <= 0x2FD5)
        or (0xF900 <= cp <= 0xFAFF)
        or (0x2F800 <= cp <= 0x2FA1F)
    )


def audit_segment(
    seg: TextSegment,
    profile_id: str,
    register: str,
    standard: str,
    style_mode: str,
    cantonese_mode: str,
    include_code_fences: bool,
    use_opencc: bool,
    shards: Shards,
    style_overlay: StyleOverlay | None = None,
) -> list[Finding]:
    overlay = style_overlay or StyleOverlay()
    profile = shards.profiles_and_code["profiles"][profile_id]
    script = profile["script"]  # "Hant" | "Hans"
    glyph_std = profile["glyph_standard"]  # "HK_EDB" | "TW_MOE" | "CN_TGH"

    seg_index = LineIndex(seg.text, seg.base_line, seg.base_col)

    work = seg.text
    if not seg.is_catalog and not include_code_fences:
        work = mask_spans(work, CODE_FENCE_PATTERNS)

    # Pre-placeholder corruption checks (fullwidth ％s, U+FFFD, double-escaped entities, Android bare %)
    claimed: list[bool] = [False] * len(seg.text)
    findings: list[Finding] = []

    def claim_and_record(
        start: int,
        end: int,
        rule_id: str,
        confidence: str,
        severity: str,
        category: str,
        found: str,
        suggestion: str,
        rationale: str,
        authority: str = "",
        ignore_compounds: list[str] | tuple[str, ...] = (),
    ) -> None:
        if rule_id in overlay.disabled_rules:
            return
        if start < 0 or end > len(seg.text) or start >= end:
            return
        if any(claimed[start:end]):
            return
        if ignore_compounds and is_guarded_by_compound(seg.text, start, end, ignore_compounds):
            return

        # Apply --style-config category override if configured
        style_group = shards.category_to_style_group.get(category, "")
        ov_conf = overlay.category_overrides.get(category) or overlay.category_overrides.get(style_group)
        if ov_conf in {"OFF", "IGNORE", "NONE", "DISABLED"}:
            return
        if ov_conf in {"CERTAIN", "CONTEXT_DEPENDENT"}:
            confidence = ov_conf

        for i in range(start, end):
            claimed[i] = True

        s_line, s_col, e_line, e_col = segment_span_location(seg, start, end, seg_index)
        auth = authority or shards.category_default_authority.get(category, "")
        findings.append(
            Finding(
                file=seg.file,
                line=s_line,
                column=s_col,
                end_line=e_line,
                end_column=e_col,
                rule_id=rule_id,
                confidence=confidence,
                severity=severity,
                category=category,
                found=found,
                suggestion=suggestion,
                rationale=rationale,
                profile=profile_id,
                register=register,
                standard=standard,
                authority=auth,
            )
        )

    def scan_literal(
        buf: str,
        wrong: str,
        right: str,
        rule_id: str,
        confidence: str,
        severity: str,
        category: str,
        rationale: str,
        authority: str = "",
        ignore_compounds: list[str] | tuple[str, ...] = (),
    ) -> None:
        if not wrong or wrong == right:
            return
        pos = 0
        while True:
            idx = buf.find(wrong, pos)
            if idx == -1:
                break
            claim_and_record(
                idx,
                idx + len(wrong),
                rule_id,
                confidence,
                severity,
                category,
                seg.text[idx : idx + len(wrong)],
                right,
                rationale,
                authority=authority,
                ignore_compounds=ignore_compounds,
            )
            pos = idx + len(wrong)

    # 0. Catalog & Unicode encoding corruption checks (F1)
    for idx, ch in enumerate(work):
        if ch == "\ufffd":
            claim_and_record(
                idx,
                idx + 1,
                "UNICODE_REPLACEMENT_CHAR",
                "CERTAIN",
                "HIGH",
                "catalog_integrity",
                "\ufffd",
                "<restore original UTF-8 character>",
                "Unicode replacement character U+FFFD indicates mojibake or truncated UTF-8 decoding.",
                authority="UNICODE_UAX15",
            )

    for fm in FULLWIDTH_PRINTF_RE.finditer(work):
        ascii_spec = "%" + unicodedata.normalize("NFKC", fm.group(0)[1:])
        claim_and_record(
            fm.start(),
            fm.end(),
            "FULLWIDTH_FORMAT_SPECIFIER",
            "CERTAIN",
            "HIGH",
            "catalog_integrity",
            fm.group(0),
            ascii_spec,
            "Fullwidth '％' broke printf placeholder syntax; use ASCII '%' in format specifiers.",
            authority="UNICODE_UAX15",
        )

    if seg.raw_offsets is None:
        for dm in DOUBLE_ESCAPED_ENTITY_RE.finditer(work):
            claim_and_record(
                dm.start(),
                dm.end(),
                "DOUBLE_ESCAPED_ENTITY",
                "CERTAIN",
                "HIGH",
                "catalog_integrity",
                dm.group(0),
                dm.group(0).replace("&amp;", "&", 1),
                "Double-escaped XML/HTML entity renders literal '&...;' text.",
            )

    if seg.is_android_xml and ANDROID_VALID_FMT_RE.search(work):
        for pm in ANDROID_BARE_PERCENT_RE.finditer(work):
            claim_and_record(
                pm.start(),
                pm.end(),
                "ANDROID_UNESCAPED_PERCENT",
                "CERTAIN",
                "HIGH",
                "catalog_integrity",
                "%",
                "%%",
                "Formatted Android string mixes format specifiers with an unescaped '%', throwing UnknownFormatConversionException at runtime.",
            )

    # Mask placeholders & genuine Japanese/Korean exemplar spans
    work = mask_spans(work, PLACEHOLDER_PATTERNS)
    work = mask_spans(work, KANA_HANGUL_SPAN_PATTERNS)

    # Mask named-entity & homograph carve-outs
    carveout_literals: list[str] = []
    for item in shards.official["preserved_carveouts"]:
        carveout_literals.append(item["span_hant"])
        carveout_literals.append(item["span_hans"])
    carveout_literals.extend(shards.orthography["japanese_kanji_bleed"]["carveouts"])
    work_carved = mask_literals(work, carveout_literals)
    work_no_titles = mask_spans(work_carved, (re.compile(r"《[^》]+》"),))

    # 0b. Custom --style-config house forbidden terms
    for c_rule in overlay.custom_forbidden:
        profs = c_rule.get("profiles")
        if profs and profile_id not in profs:
            continue
        scan_literal(
            work_no_titles,
            c_rule["wrong"],
            c_rule["right"],
            c_rule.get("id", "CUSTOM_STYLE_RULE"),
            c_rule.get("confidence", "CERTAIN").upper(),
            c_rule.get("severity", "HIGH").upper(),
            "regional_lexicon",
            c_rule.get("rationale", "House style glossary rule."),
            ignore_compounds=c_rule.get("ignore_if_part_of", ()),
        )

    # 0c. Unicode Kangxi Radicals, CJK Compatibility Ideographs & iteration mark 々 (F1)
    strict_s2t = shards.orthography["strict_hans_to_hant"]
    strict_t2s = shards.orthography["strict_hant_to_hans"]
    for idx, ch in enumerate(work_carved):
        if ch == "\x00":
            continue
        cp = ord(ch)
        if _is_kangxi_or_cjk_compat(cp):
            norm = unicodedata.normalize("NFKC", ch)
            if script == "Hans":
                norm = "".join(strict_t2s.get(c, c) for c in norm)
            else:
                norm = "".join(strict_s2t.get(c, c) for c in norm)
            block_label = "Kangxi Radical" if 0x2E80 <= cp <= 0x2FD5 else "CJK Compatibility Ideograph"
            claim_and_record(
                idx,
                idx + 1,
                "UNICODE_COMPAT_OR_KANGXI_RADICAL",
                "CERTAIN",
                "HIGH",
                "unicode_normalization",
                ch,
                norm,
                f"{block_label} U+{cp:04X} breaks string matching, search, and font rendering; normalize via NFKC to '{norm}' (U+{ord(norm[0]):04X}).",
                authority="UNICODE_UAX15",
            )
        elif ch == "々":
            prev_ch = seg.text[idx - 1] if idx > 0 and CJK_CHAR_RE.match(seg.text[idx - 1]) else "（重複前字）"
            claim_and_record(
                idx,
                idx + 1,
                "JAPANESE_ITERATION_MARK",
                "CERTAIN",
                "HIGH",
                "unicode_normalization",
                "々",
                prev_ch,
                "Japanese ideographic iteration mark '々' (U+3005) is non-normative in modern Chinese prose; repeat the character explicitly.",
                authority="UNICODE_UAX15",
            )

    # 1. Japanese Kanji / Shinjitai / Kokuji compounds & codepoints
    kanji_cfg = shards.orthography["japanese_kanji_bleed"]
    for comp in kanji_cfg["compounds"]:
        if comp.get("hant_only") and script != "Hant":
            continue
        target = comp["hant"] if script == "Hant" else comp["hans"]
        scan_literal(
            work_carved,
            comp["wrong"],
            target,
            "JAPANESE_KANJI_COMPOUND",
            "CERTAIN",
            "HIGH",
            "kanji_bleed",
            comp["rationale"],
            ignore_compounds=comp.get("ignore_if_part_of", ()),
        )

    for cp_rule in kanji_cfg["codepoints"]:
        target = cp_rule["hant"] if script == "Hant" else cp_rule["hans"]
        scan_literal(
            work_carved,
            cp_rule["kanji"],
            target,
            "JAPANESE_KANJI_CODEPOINT",
            "CERTAIN",
            "HIGH",
            "kanji_bleed",
            cp_rule["rationale"],
        )

    # Unquoted Japanese possessive の between Han characters
    for m in JAPANESE_NO_RE.finditer(work_carved):
        sug = "嘅" if register == "colloquial_yue" else "的"
        claim_and_record(
            m.start(),
            m.end(),
            "JAPANESE_NO_PARTICLE",
            "CERTAIN",
            "HIGH",
            "kanji_bleed",
            "の",
            sug,
            f"Unassimilated Japanese particle 'の' in Chinese prose; use '{sug}'.",
        )

    # 2. One-to-many Hans -> Hant conversion traps (on Hant profiles)
    if script == "Hant":
        for rule, pat in shards.compiled_mergers:
            guards = rule.get("ignore_if_part_of", ())
            if pat is not None:
                for m in pat.finditer(work_carved):
                    claim_and_record(
                        m.start(),
                        m.end(),
                        "HANT_ONE_TO_MANY_MERGER",
                        "CERTAIN",
                        "HIGH",
                        "one_to_many_merger",
                        seg.text[m.start() : m.end()],
                        rule["right"],
                        rule["rationale"],
                        ignore_compounds=guards,
                    )
            else:
                scan_literal(
                    work_carved,
                    rule["wrong"],
                    rule["right"],
                    "HANT_ONE_TO_MANY_MERGER",
                    "CERTAIN",
                    "HIGH",
                    "one_to_many_merger",
                    rule["rationale"],
                    ignore_compounds=guards,
                )

        # Non-standard Traditional variants (衆, 鷄, 硏, 粧, 菓)
        for v_rule in shards.orthography.get("nonstandard_traditional_variants", []):
            v_profs = v_rule.get("profiles")
            if v_profs and profile_id not in v_profs:
                continue
            scan_literal(
                work_carved,
                v_rule["wrong"],
                v_rule["right"],
                "NONSTANDARD_TRADITIONAL_VARIANT",
                "CERTAIN",
                "MEDIUM",
                "nonstandard_variant",
                v_rule["rationale"],
                ignore_compounds=v_rule.get("ignore_if_part_of", ()),
            )

    # 3. Collocation, typo, grammar/numeral, formality & loanword rules
    for rule, pat in shards.compiled_collocations:
        guards = rule.get("ignore_if_part_of", ())
        if pat is not None:
            tmpl = rule["hant_template"] if script == "Hant" else rule["hans_template"]
            for m in pat.finditer(work_carved):
                sug = tmpl
                for gi, gval in enumerate(m.groups(), start=1):
                    sug = sug.replace(f"{{{gi}}}", gval or "")
                claim_and_record(
                    m.start(),
                    m.end(),
                    "COLLOCATION_OR_TYPO",
                    "CERTAIN",
                    "HIGH",
                    "collocation",
                    seg.text[m.start() : m.end()],
                    sug,
                    rule["rationale"],
                    authority="POLYU_CLC",
                    ignore_compounds=guards,
                )
        else:
            target = rule["hant"] if script == "Hant" else rule["hans"]
            scan_literal(
                work_carved,
                rule["wrong"],
                target,
                "COLLOCATION_OR_TYPO",
                "CERTAIN",
                "HIGH",
                "collocation",
                rule["rationale"],
                authority="POLYU_CLC",
                ignore_compounds=guards,
            )

    for g_rule, g_pat in shards.compiled_grammar_rules:
        for m in g_pat.finditer(work_carved):
            found_span = seg.text[m.start() : m.end()]
            if g_rule.get("strip_dunhao"):
                sug = found_span.replace("、", "")
            else:
                tmpl = g_rule["hant_suggestion"] if script == "Hant" else g_rule["hans_suggestion"]
                sug = tmpl
                for gi, gval in enumerate(m.groups(), start=1):
                    sug = sug.replace(f"{{{gi}}}", gval or "")
            claim_and_record(
                m.start(),
                m.end(),
                g_rule["id"],
                g_rule.get("confidence", "CERTAIN"),
                g_rule.get("severity", "HIGH"),
                "grammar_numerals",
                found_span,
                sug,
                g_rule["rationale"],
                authority=g_rule.get("authority", ""),
            )

    # Mixed 你 and 您 in the same unquoted flow
    unquoted = mask_spans(work_carved, QUOTED_SPEECH_PATTERNS)
    if "你" in unquoted and "您" in unquoted:
        idx = unquoted.find("您")
        claim_and_record(
            idx,
            idx + 1,
            "MIXED_PRONOUN_FORMALITY",
            "CONTEXT_DEPENDENT",
            "MEDIUM",
            "formality",
            "您",
            "你 (or consistently 您)",
            "Avoid mixing casual '你' and honorific '您' within the same UI string or prose flow.",
        )

    # Loanword plural -s adjacent to CJK characters
    for lw, pat in shards.compiled_loanwords:
        for m in pat.finditer(work_carved):
            claim_and_record(
                m.start(),
                m.end(),
                "LOANWORD_PLURAL_S",
                "CERTAIN",
                "MEDIUM",
                "loanword_style",
                seg.text[m.start() : m.end()],
                lw,
                f"Strip English plural '-s' on loanword '{lw}' in Chinese sentences.",
            )

    # 4. Standard-sensitive HK/TW/CN word forms & glyph variants
    for rule, always_pat, off_pat in shards.compiled_std_forms:
        if profile_id not in rule["profiles"]:
            continue
        rule_buf = mask_literals(work_carved, rule.get("carveouts", ()))

        for pair in rule.get("always_flag", ()):
            if pair.get("noop"):
                continue
            scan_literal(
                rule_buf,
                pair["wrong"],
                pair["right"],
                rule["id"],
                "CERTAIN",
                "HIGH",
                "regional_orthography",
                rule["rationale"],
            )

        for pair in rule.get("literary_zhu_must_keep", ()):
            scan_literal(
                rule_buf,
                pair["wrong"],
                pair["right"],
                rule["id"],
                "CERTAIN",
                "HIGH",
                "regional_orthography",
                rule["rationale"],
            )

        if always_pat is not None:
            for m in always_pat.finditer(rule_buf):
                sug = rule["replacement_template"].replace("{1}", m.group(1))
                claim_and_record(
                    m.start(),
                    m.end(),
                    rule["id"],
                    "CERTAIN",
                    "HIGH",
                    "regional_orthography",
                    seg.text[m.start() : m.end()],
                    sug,
                    rule["rationale"],
                )

        if standard == "official":
            if "flag_in_official" in rule:
                pair = rule["flag_in_official"]
                scan_literal(
                    rule_buf,
                    pair["wrong"],
                    pair["right"],
                    rule["id"],
                    "CERTAIN",
                    "HIGH",
                    "regional_orthography",
                    rule["rationale"],
                )
            if off_pat is not None:
                for m in off_pat.finditer(rule_buf):
                    sug = rule["official_replacement_template"].replace("{1}", m.group(1))
                    claim_and_record(
                        m.start(),
                        m.end(),
                        rule["id"],
                        "CERTAIN",
                        "HIGH",
                        "regional_orthography",
                        seg.text[m.start() : m.end()],
                        sug,
                        rule["rationale"],
                    )
            for pair in rule.get("flag_in_official_words", ()):
                scan_literal(
                    rule_buf,
                    pair["wrong"],
                    pair["right"],
                    rule["id"],
                    "CERTAIN",
                    "HIGH",
                    "regional_orthography",
                    rule["rationale"],
                )
            for pair in rule.get("flag_in_official_advisory", ()):
                scan_literal(
                    rule_buf,
                    pair["wrong"],
                    pair["right"],
                    rule["id"],
                    "CONTEXT_DEPENDENT",
                    "LOW",
                    "regional_orthography",
                    rule["rationale"],
                )

    # Character-level HK_EDB vs TW_MOE glyph checks
    if script == "Hant":
        for gv in shards.orthography["glyph_variants"]:
            gv_buf = mask_literals(work_carved, gv.get("carveouts", ()))
            auth = gv.get("authority", "")
            if glyph_std == "HK_EDB":
                expected = (
                    gv.get("HK_EDB_official")
                    if standard == "official" and "HK_EDB_official" in gv
                    else gv.get("HK_EDB_ui", gv.get("HK_EDB"))
                )
                accepted_ui = set(gv.get("HK_EDB_accept_in_ui", ()))
                tw_char = gv["TW_MOE"]
                hk_off_char = gv.get("HK_EDB_official", gv.get("HK_EDB"))
                if (
                    standard == "ui"
                    and hk_off_char
                    and expected
                    and hk_off_char != expected
                    and hk_off_char not in accepted_ui
                ):
                    scan_literal(
                        gv_buf,
                        hk_off_char,
                        expected,
                        "GLYPH_VARIANT_HK_UI",
                        "CONTEXT_DEPENDENT",
                        "MEDIUM",
                        "glyph_standard",
                        gv["rationale"],
                        authority=auth,
                    )
                if tw_char != expected and not (standard == "ui" and tw_char in accepted_ui):
                    scan_literal(
                        gv_buf,
                        tw_char,
                        expected,
                        "GLYPH_VARIANT_HK_EDB",
                        "CERTAIN",
                        "HIGH",
                        "glyph_standard",
                        gv["rationale"],
                        authority="HK_EDB",
                    )
                if gv["CN_TGH"] == "里":
                    for word in gv.get("hant_context_words", ()):
                        hans_word = word.replace("裏", "里").replace("裡", "里")
                        if hans_word != word:
                            scan_literal(
                                gv_buf,
                                hans_word,
                                word.replace("裡", expected).replace("裏", expected),
                                "HANT_LOCATIVE_LI",
                                "CERTAIN",
                                "HIGH",
                                "glyph_standard",
                                gv["rationale"],
                                authority="HK_EDB",
                            )
            elif glyph_std == "TW_MOE":
                expected = gv["TW_MOE"]
                for other_key in ("HK_EDB", "HK_EDB_official", "HK_EDB_ui"):
                    other = gv.get(other_key)
                    if other and other != expected:
                        scan_literal(
                            gv_buf,
                            other,
                            expected,
                            "GLYPH_VARIANT_TW_MOE",
                            "CERTAIN",
                            "HIGH",
                            "glyph_standard",
                            gv["rationale"],
                            authority="TW_MOE",
                        )
                if gv["CN_TGH"] == "里":
                    for word in gv.get("hant_context_words", ()):
                        hans_word = word.replace("裏", "里").replace("裡", "里")
                        if hans_word != word:
                            scan_literal(
                                gv_buf,
                                hans_word,
                                word.replace("裏", expected).replace("裡", expected),
                                "HANT_LOCATIVE_LI",
                                "CERTAIN",
                                "HIGH",
                                "glyph_standard",
                                gv["rationale"],
                                authority="TW_MOE",
                            )

    # 5. Regional lexicon & official statutory mismatches
    for entry in shards.official["terms"]:
        forbid_list = entry.get("forbidden_by_profile", {}).get(profile_id, ())
        expected = entry["translations"].get(profile_id, "")
        if standard == "ui" and profile_id in entry.get("ui_overrides", {}):
            expected = entry["ui_overrides"][profile_id]
        guards = entry.get("ignore_if_part_of", ())
        for wrong in forbid_list:
            scan_literal(
                work_no_titles,
                wrong,
                expected,
                f"OFFICIAL_TERM_{entry['id'].upper()}",
                "CERTAIN",
                "HIGH",
                "official_terminology",
                f"Regional statutory/official term mismatch for '{entry['english']}' in {profile_id}. {entry.get('notes', '')}".strip(),
                authority=entry.get("authority", ""),
                ignore_compounds=guards,
            )

    for entry in shards.lexicon["entries"]:
        forbid_list = entry.get("forbidden_by_profile", {}).get(profile_id, ())
        expected = entry["variants"].get(profile_id, "")
        guards = entry.get("ignore_if_part_of", ())
        for wrong in forbid_list:
            scan_literal(
                work_no_titles,
                wrong,
                expected,
                f"REGIONAL_LEXICON_{entry['id'].upper()}",
                "CERTAIN",
                "HIGH",
                "regional_lexicon",
                f"Regional vocabulary mismatch for '{entry['english']}': {profile_id} uses '{expected}' rather than '{wrong}'.",
                ignore_compounds=guards,
            )

    # 6. Register & Cantonese orthography rules
    yue_cfg = shards.cantonese
    if register == "formal_swc":
        unquoted_swc = mask_spans(work_no_titles, QUOTED_SPEECH_PATTERNS)
        for item in yue_cfg["formal_swc_cantonese_leaks"]["b2c_hk_consumer_relaxations"]:
            conf = "CONTEXT_DEPENDENT" if (standard == "ui" and profile["region"] in {"HK", "MO"}) else "CERTAIN"
            sev = "LOW" if conf == "CONTEXT_DEPENDENT" else "HIGH"
            scan_literal(
                unquoted_swc,
                item["token"],
                item["formal_replacement"],
                "CANTONESE_B2C_RELAXATION" if conf == "CONTEXT_DEPENDENT" else "CANTONESE_IN_FORMAL_SWC",
                conf,
                sev,
                "register",
                item["rationale"],
                ignore_compounds=item.get("ignore_if_part_of", ()),
            )

        for item in yue_cfg["formal_swc_cantonese_leaks"]["strict_tokens"]:
            sug = item["suggestion_hant"] if script == "Hant" else item["suggestion_hans"]
            scan_literal(
                unquoted_swc,
                item["token"],
                sug,
                "CANTONESE_IN_FORMAL_SWC",
                "CERTAIN",
                "HIGH",
                "register",
                item["rationale"],
                ignore_compounds=item.get("ignore_if_part_of", ()),
            )

        for calque, c_pat in shards.compiled_calques:
            for m in c_pat.finditer(unquoted_swc):
                sug = calque["suggestion_template"]
                for gi, gval in enumerate(m.groups(), start=1):
                    sug = sug.replace(f"{{{gi}}}", gval or "")
                claim_and_record(
                    m.start(),
                    m.end(),
                    calque["id"],
                    "CERTAIN",
                    "HIGH",
                    "register_calque",
                    seg.text[m.start() : m.end()],
                    sug,
                    calque["rationale"],
                )
    elif register == "colloquial_yue":
        for rule in yue_cfg["colloquial_yue_orthography"]["universal_rules"]:
            scan_literal(
                work_carved,
                rule["wrong"],
                rule["right"],
                "CANTONESE_ORTHOGRAPHY",
                "CERTAIN",
                "HIGH",
                "cantonese_orthography",
                f"{rule['rationale']} (Jyutping: {rule['jyutping']})",
                authority="CUHK_LEXI",
                ignore_compounds=rule.get("ignore_if_part_of", ()),
            )
        if cantonese_mode == "lshk":
            for rule, pat in shards.compiled_lshk_rules:
                rule_buf = mask_literals(work_carved, rule.get("carveouts", ()))
                guards = rule.get("ignore_if_part_of", ())
                if pat is not None:
                    for m in pat.finditer(rule_buf):
                        sug = rule["right_template"].replace("{1}", m.group(1))
                        claim_and_record(
                            m.start(),
                            m.end(),
                            "CANTONESE_LSHK_ORTHOGRAPHY",
                            "CERTAIN",
                            "HIGH",
                            "cantonese_orthography",
                            seg.text[m.start() : m.end()],
                            sug,
                            f"{rule['rationale']} (Jyutping: {rule['jyutping']})",
                            authority="LSHK_JYUTPING",
                            ignore_compounds=guards,
                        )
                else:
                    scan_literal(
                        rule_buf,
                        rule["wrong"],
                        rule["right"],
                        "CANTONESE_LSHK_ORTHOGRAPHY",
                        "CERTAIN",
                        "HIGH",
                        "cantonese_orthography",
                        f"{rule['rationale']} (Jyutping: {rule['jyutping']})",
                        authority="LSHK_JYUTPING",
                        ignore_compounds=guards,
                    )

    # 7. Script character bleed (verified 2,226 Hans->Hant and 3,367 Hant->Hans maps)
    if script == "Hant":
        hans_carved = mask_literals(work_carved, shards.orthography.get("hans_char_carveouts", ()))
        for idx, ch in enumerate(hans_carved):
            if claimed[idx] or ch == "\x00":
                continue
            if ch == "卫" and glyph_std == "HK_EDB" and standard == "official":
                sug = "衞"
            elif ch in strict_s2t:
                sug = strict_s2t[ch]
            else:
                continue
            claim_and_record(
                idx,
                idx + 1,
                "SIMPLIFIED_CHAR_IN_HANT",
                "CERTAIN",
                "HIGH",
                "script_mismatch",
                ch,
                sug,
                f"Simplified character '{ch}' found in {profile_id} (Traditional); use '{sug}'.",
            )
    else:
        hant_carved = mask_literals(work_carved, shards.orthography.get("hant_in_hans_carveouts", ()))
        for idx, ch in enumerate(hant_carved):
            if claimed[idx] or ch == "\x00":
                continue
            if ch in strict_t2s:
                sug = strict_t2s[ch]
                if sug != ch:
                    claim_and_record(
                        idx,
                        idx + 1,
                        "TRADITIONAL_CHAR_IN_HANS",
                        "CERTAIN",
                        "HIGH",
                        "script_mismatch",
                        ch,
                        sug,
                        f"Traditional character '{ch}' found in {profile_id} (Simplified); use '{sug}'.",
                        authority="CN_TGH",
                    )

    # Optional OpenCC pass when explicitly requested and installed
    if use_opencc:
        try:
            import opencc  # type: ignore

            cfg = {"HK_EDB": "s2hk", "TW_MOE": "s2tw", "CN_TGH": "t2s"}[glyph_std]
            converter = opencc.OpenCC(cfg)
            converted = converter.convert(work_carved)
            if len(converted) == len(work_carved):
                for idx, (orig_ch, conv_ch) in enumerate(zip(work_carved, converted)):
                    if orig_ch != "\x00" and orig_ch != conv_ch and not claimed[idx]:
                        claim_and_record(
                            idx,
                            idx + 1,
                            "OPENCC_VARIANT_DRIFT",
                            "CONTEXT_DEPENDENT",
                            "MEDIUM",
                            "opencc",
                            orig_ch,
                            conv_ch,
                            f"OpenCC ({cfg}) suggests '{conv_ch}' for '{orig_ch}' in {profile_id}.",
                        )
        except ImportError:
            pass

    # 8. Surface punctuation: ellipsis, quotes, and halfwidth CJK punctuation
    if style_mode == "ui":
        for m in ELLIPSIS_UI_RE.finditer(work_carved):
            claim_and_record(
                m.start(),
                m.end(),
                "ELLIPSIS_STYLE_UI",
                "CERTAIN",
                "MEDIUM",
                "punctuation",
                seg.text[m.start() : m.end()],
                "…",
                "Commercial UI style (--standard ui) uses a single horizontal ellipsis '…' (U+2026) rather than '……' or '...'.",
            )
    elif style_mode == "clreq":
        if CJK_CHAR_RE.search(work_carved):
            for m in ELLIPSIS_CLREQ_RE.finditer(work_carved):
                claim_and_record(
                    m.start(),
                    m.end(),
                    "ELLIPSIS_STYLE_CLREQ",
                    "CERTAIN",
                    "MEDIUM",
                    "punctuation",
                    seg.text[m.start() : m.end()],
                    "……",
                    "Official / W3C clreq Chinese prose (--standard official) prescribes the two-character ellipsis '……' (U+2026 U+2026).",
                    authority="W3C_CLREQ",
                )

    if CJK_CHAR_RE.search(work_carved):
        if script == "Hant":
            for m in CURLY_QUOTES_RE.finditer(work_carved):
                sug = "「" if m.group(0) == "“" else "」"
                claim_and_record(
                    m.start(),
                    m.end(),
                    "QUOTE_STYLE_HANT",
                    "CONTEXT_DEPENDENT",
                    "MEDIUM",
                    "punctuation",
                    m.group(0),
                    sug,
                    f"Traditional Chinese ({profile_id}) uses corner brackets '「…」' rather than curly quotes.",
                    authority="W3C_CLREQ",
                )
        else:
            for m in CORNER_QUOTES_RE.finditer(work_carved):
                sug = "“" if m.group(0) == "「" else "”"
                claim_and_record(
                    m.start(),
                    m.end(),
                    "QUOTE_STYLE_HANS",
                    "CONTEXT_DEPENDENT",
                    "MEDIUM",
                    "punctuation",
                    m.group(0),
                    sug,
                    f"Simplified Chinese ({profile_id}) uses double curly quotes '“…”' rather than corner brackets.",
                    authority="W3C_CLREQ",
                )

    for m in HALFWIDTH_PUNCT_RE.finditer(work_carved):
        ch = m.group(1)
        claim_and_record(
            m.start(),
            m.end(),
            "HALFWIDTH_CJK_PUNCTUATION",
            "CERTAIN",
            "MEDIUM",
            "punctuation",
            ch,
            HALFWIDTH_MAP[ch],
            f"Use fullwidth Chinese punctuation '{HALFWIDTH_MAP[ch]}' between CJK characters.",
            authority="W3C_CLREQ",
        )

    return findings
