"""Bilingual source-to-target localization catalog QA (bilingual-audit)."""

from __future__ import annotations

import dataclasses
from pathlib import Path
import re
from typing import Any

from .catalog import extract_keyed_catalog, extract_placeholders, extract_segments_from_file
from .models import Finding, LineIndex, StyleOverlay, TextSegment, sort_findings
from .shards import Shards
from .text_engine import CJK_CHAR_RE, audit_segment

_ICU_HEADER_RE = re.compile(r"\{\s*([A-Za-z0-9_]+)\s*,\s*(plural|select|selectordinal)\s*,")
_ICU_BRANCH_RE = re.compile(r"\b(zero|one|two|few|many|other|=\d+)\s*\{")
_ASCII_WORDS_RE = re.compile(r"[A-Za-z]{3,}(?:\s+[A-Za-z]{2,})+")
_STANDALONE_COUNTRY_RE = re.compile(r"(?i)^\s*(?:select\s+country|country)\s*:?\s*$")


def _check_balanced_icu_braces(text: str) -> bool:
    depth = 0
    in_quote = False
    for ch in text:
        if ch == "'":
            in_quote = not in_quote
            continue
        if in_quote:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


def _extract_icu_headers(text: str) -> list[tuple[str, str]]:
    return sorted(_ICU_HEADER_RE.findall(text))


def audit_bilingual_pair(
    source_seg: TextSegment | None,
    target_seg: TextSegment,
    profile_id: str,
    register: str,
    standard: str,
    style_mode: str,
    cantonese_mode: str,
    char_limit: int | None,
    shards: Shards,
    style_overlay: StyleOverlay | None = None,
) -> list[Finding]:
    findings: list[Finding] = []
    src_text = source_seg.text if source_seg is not None else target_seg.source_text
    tgt_text = target_seg.text

    # 1. Placeholder parity across any paired format
    if src_text:
        src_ph = extract_placeholders(src_text)
        tgt_ph = extract_placeholders(tgt_text)
        if src_ph != tgt_ph:
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="PLACEHOLDER_MISMATCH",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="catalog_integrity",
                    found=", ".join(tgt_ph) or "<none>",
                    suggestion=", ".join(src_ph) or "<none>",
                    rationale=f"Target placeholders for key '{target_seg.key}' do not match source placeholders.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )

        # 2. ICU MessageFormat plural / select syntax & brace balance
        if not _check_balanced_icu_braces(tgt_text):
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="ICU_UNBALANCED_BRACES",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="catalog_integrity",
                    found=tgt_text[:40],
                    suggestion="Balance '{' and '}' in ICU message",
                    rationale=f"Unbalanced ICU braces in key '{target_seg.key}' cause runtime MessageFormat parse failures.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )
        src_icu = _extract_icu_headers(src_text)
        tgt_icu = _extract_icu_headers(tgt_text)
        if src_icu and src_icu != tgt_icu:
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="ICU_SELECT_PLURAL_MISMATCH",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="catalog_integrity",
                    found=str(tgt_icu) if tgt_icu else "<missing ICU header>",
                    suggestion=str(src_icu),
                    rationale="Target ICU plural/select argument or selector type does not match source.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )
        if src_icu and "other" not in {m.group(1) for m in _ICU_BRANCH_RE.finditer(tgt_text)}:
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="ICU_MISSING_OTHER_BRANCH",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="catalog_integrity",
                    found=tgt_text[:40],
                    suggestion="Include mandatory 'other {...}' branch in ICU plural/select",
                    rationale="ICU plural and select expressions require an 'other {...}' fallback clause in Chinese.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )

        # 3. Untranslated English prose detection
        if (
            tgt_text.strip() == src_text.strip()
            and _ASCII_WORDS_RE.search(src_text)
            and not CJK_CHAR_RE.search(tgt_text)
        ):
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="UNTRANSLATED_SOURCE_STRING",
                    confidence="CONTEXT_DEPENDENT",
                    severity="MEDIUM",
                    category="bilingual_qa",
                    found=tgt_text,
                    suggestion=f"Translate into {profile_id}",
                    rationale=f"Target string for key '{target_seg.key}' is identical to multi-word English source.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )

        # 4. Geopolitical standalone 'Country' source check
        if _STANDALONE_COUNTRY_RE.match(src_text) and tgt_text.strip() in {"國家", "国家"}:
            exp_cr = "国家/地区" if profile_id.startswith("zh-Hans") else "國家/地區"
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="BILINGUAL_STANDALONE_COUNTRY",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="geopolitical_ui",
                    found=tgt_text.strip(),
                    suggestion=exp_cr,
                    rationale="Standalone 'Country' picker label should be localized as '國家/地區' / '国家/地区' when listing HK/MO/TW.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )

        # 5. Source-English disambiguated homograph rules (e.g. profile vs PII, uninstall vs offload)
        seg_idx = LineIndex(tgt_text, target_seg.base_line, target_seg.base_col)
        for h_rule, s_pat in shards.compiled_bilingual_homographs:
            if profile_id not in h_rule["profiles"]:
                continue
            if s_pat.search(src_text) and h_rule["wrong_target"] in tgt_text:
                pos = tgt_text.find(h_rule["wrong_target"])
                l_no, c_no = seg_idx.line_col(pos)
                findings.append(
                    Finding(
                        file=target_seg.file,
                        line=l_no,
                        column=c_no,
                        rule_id=h_rule["id"],
                        confidence="CERTAIN",
                        severity="HIGH",
                        category="bilingual_qa",
                        found=h_rule["wrong_target"],
                        suggestion=h_rule["suggestion"],
                        rationale=h_rule["rationale"],
                        profile=profile_id,
                        register=register,
                        standard=standard,
                    )
                )

    # 6. Character length limit check
    if char_limit is not None and char_limit > 0:
        visible_no_tags = re.sub(r"<[^>]+>", "", tgt_text)
        if len(visible_no_tags) > char_limit:
            findings.append(
                Finding(
                    file=target_seg.file,
                    line=target_seg.base_line,
                    column=target_seg.base_col,
                    rule_id="CHAR_LIMIT_EXCEEDED",
                    confidence="CERTAIN",
                    severity="MEDIUM",
                    category="bilingual_qa",
                    found=f"{len(visible_no_tags)} chars",
                    suggestion=f"<= {char_limit} chars",
                    rationale=f"Target string for key '{target_seg.key}' exceeds --char-limit={char_limit}.",
                    profile=profile_id,
                    register=register,
                    standard=standard,
                )
            )

    # 7. Standard target Chinese orthography & lexicon checks
    findings.extend(
        audit_segment(
            target_seg,
            profile_id,
            register,
            standard,
            style_mode,
            cantonese_mode,
            include_code_fences=False,
            use_opencc=False,
            shards=shards,
            style_overlay=style_overlay,
        )
    )
    return findings


def run_bilingual_audit(
    source_path: Path | None,
    target_path: Path,
    profile_id: str,
    register: str,
    standard: str,
    style_mode: str,
    cantonese_mode: str,
    char_limit: int | None,
    shards: Shards,
    style_overlay: StyleOverlay | None = None,
    *,
    text_col: str | None = None,
    source_col: str | None = None,
    id_col: str | None = None,
) -> list[Finding]:
    all_findings: list[Finding] = []
    if source_path is not None:
        src_map, _, s_extra = extract_keyed_catalog(
            source_path, text_col=source_col or text_col, id_col=id_col
        )
        tgt_map, _, t_extra = extract_keyed_catalog(
            target_path, text_col=text_col, source_col=source_col, id_col=id_col
        )
        all_findings.extend(s_extra)
        all_findings.extend(t_extra)
        for key, t_seg in tgt_map.items():
            s_seg = src_map.get(key)
            all_findings.extend(
                audit_bilingual_pair(
                    s_seg,
                    t_seg,
                    profile_id,
                    register,
                    standard,
                    style_mode,
                    cantonese_mode,
                    char_limit,
                    shards,
                    style_overlay,
                )
            )
    else:
        # Self-contained bilingual format (.xliff, .po, .xcstrings, .csv/.tsv with source+target cols)
        segs, _, extra = extract_segments_from_file(
            target_path, text_col=text_col, source_col=source_col, id_col=id_col
        )
        all_findings.extend(extra)
        for t_seg in segs:
            all_findings.extend(
                audit_bilingual_pair(
                    None,
                    t_seg,
                    profile_id,
                    register,
                    standard,
                    style_mode,
                    cantonese_mode,
                    char_limit,
                    shards,
                    style_overlay,
                )
            )

    return sort_findings(all_findings)


_S2T_FENCED_BLOCK_RE = re.compile(
    r"(?m)^[ \t]*(`{3,}|~{3,})[^\n]*\n[\s\S]*?^[ \t]*\1+[ \t]*(?:\n|$)"
)
_S2T_HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
_S2T_SCRIPT_STYLE_RE = re.compile(
    r"<script(?:\s[^>]*)?>[\s\S]*?</script\s*>|<style(?:\s[^>]*)?>[\s\S]*?</style\s*>",
    re.IGNORECASE,
)
_S2T_HTML_TAG_RE = re.compile(r"<(?:[A-Za-z/]|!)[^>\n]*>")
_S2T_CJK_SENTENCE_PUNCT = r"，。！？；：、（）【】《》「」『』“”"
_S2T_MD_LINK_TARGET_RE = re.compile(
    r"(?<=\])\(\s*(?:https?://[^()\s\n]+(?:\([^()\s\n]*\)[^()\s\n]*)*"
    rf"|(?:(?:/|(?:\.\.?/))[^()\s\n{_S2T_CJK_SENTENCE_PUNCT}]+"
    rf"(?:\([^()\s\n{_S2T_CJK_SENTENCE_PUNCT}]*\)"
    rf"[^()\s\n{_S2T_CJK_SENTENCE_PUNCT}]*)*))"
    r"(?=[ \t]*\)|[ \t]+[\"'(\n])"
)
_S2T_MD_REF_DEF_URL_RE = re.compile(
    r"(?m)^[ \t]*\[[^\]\n]{1,120}\]:[ \t]*"
    rf"<?https?://[^\s>\n{_S2T_CJK_SENTENCE_PUNCT}]+>?"
    r"(?=[ \t]*(?:$|[\"'(\r\n]))"
)
_S2T_URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]+")
_S2T_CJK_CHAR_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
_S2T_MIN_CJK_PER_LINE = 6
_S2T_EXTRA_HANT_TO_HANS: dict[str, str] = {
    "啟": "启",
    "啓": "启",
    "爲": "为",
    "著": "着",
    "後": "后",
    "乾": "干",
    "麪": "面",
    "闆": "板",
    "湧": "涌",
    "綫": "线",
    "衆": "众",
    "鷄": "鸡",
    "硏": "研",
    "粧": "妆",
    "菓": "果",
    "峯": "峰",
    "汙": "污",
    "衹": "只",
    "祇": "只",
    "麼": "么",
    "麽": "么",
    "牠": "它",
    "妳": "你",
    "囉": "啰",
}


@dataclasses.dataclass(frozen=True)
class MechanicalS2tResult:
    """Similarity metrics for detecting mechanical S2T Traditional conversions."""

    compared_lines: int
    exact_match_lines: int
    line_exact_pct: float
    trigram_jaccard: float
    threshold: float
    is_mechanical_s2t: bool
    sample_matches: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "compared_lines": self.compared_lines,
            "exact_match_lines": self.exact_match_lines,
            "line_exact_pct": round(self.line_exact_pct, 4),
            "trigram_jaccard": round(self.trigram_jaccard, 4),
            "threshold": self.threshold,
            "is_mechanical_s2t": self.is_mechanical_s2t,
            "sample_matches": list(self.sample_matches),
        }


def _normalize_prose_for_s2t(text: str, t2s_table: dict[int, str]) -> tuple[tuple[str, ...], str]:
    stripped = _S2T_FENCED_BLOCK_RE.sub("", text)
    stripped = _S2T_SCRIPT_STYLE_RE.sub("", stripped)
    stripped = _S2T_HTML_COMMENT_RE.sub("", stripped)
    stripped = _S2T_HTML_TAG_RE.sub("", stripped)
    stripped = _S2T_MD_LINK_TARGET_RE.sub("(", stripped)
    stripped = _S2T_MD_REF_DEF_URL_RE.sub("", stripped)
    stripped = _S2T_URL_RE.sub("", stripped)
    lines: list[str] = []
    cjk_chars: list[str] = []
    for raw_line in stripped.splitlines():
        line_cjk = "".join(_S2T_CJK_CHAR_RE.findall(raw_line)).translate(t2s_table)
        if line_cjk:
            cjk_chars.append(line_cjk)
            if len(line_cjk) >= _S2T_MIN_CJK_PER_LINE:
                lines.append(line_cjk)
    return tuple(lines), "".join(cjk_chars)


def _char_trigrams(stream: str) -> frozenset[str]:
    if len(stream) < 3:
        return frozenset({stream}) if stream else frozenset()
    return frozenset(stream[idx : idx + 3] for idx in range(len(stream) - 2))


def detect_mechanical_s2t(
    hans_text: str,
    hant_text: str,
    shards: Shards | None = None,
    *,
    line_exact_threshold: float = 0.50,
) -> MechanicalS2tResult:
    """Detect whether a Traditional document is a mechanical S2T mirror of a Simplified doc."""
    if isinstance(line_exact_threshold, bool) or not 0.0 < line_exact_threshold <= 1.0:
        raise ValueError(f"line_exact_threshold must be in (0.0, 1.0], got {line_exact_threshold!r}.")
    loaded = shards if shards is not None else Shards()
    merged_t2s = dict(loaded.orthography.get("strict_hant_to_hans", {}))
    for src_ch, dst_ch in _S2T_EXTRA_HANT_TO_HANS.items():
        merged_t2s.setdefault(src_ch, dst_ch)
    t2s_table = str.maketrans(merged_t2s)
    hans_lines, hans_cjk = _normalize_prose_for_s2t(hans_text, t2s_table)
    hant_lines, hant_cjk = _normalize_prose_for_s2t(hant_text, t2s_table)
    hans_set = set(hans_lines)
    matches = [ln for ln in hant_lines if ln in hans_set]
    compared = len(hant_lines)
    exact_pct = (len(matches) / compared) if compared else 0.0
    tri_hans = _char_trigrams(hans_cjk)
    tri_hant = _char_trigrams(hant_cjk)
    union_len = len(tri_hans | tri_hant)
    jaccard = (len(tri_hans & tri_hant) / union_len) if union_len else 0.0
    return MechanicalS2tResult(
        compared_lines=compared,
        exact_match_lines=len(matches),
        line_exact_pct=exact_pct,
        trigram_jaccard=jaccard,
        threshold=line_exact_threshold,
        is_mechanical_s2t=(compared > 0 and exact_pct >= line_exact_threshold),
        sample_matches=tuple(dict.fromkeys(matches))[:5],
    )
