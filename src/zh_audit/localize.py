"""Cross-profile Chinese & Cantonese localization with carve-out and glyph standard fidelity."""

from __future__ import annotations

import re
from typing import Any

from .shards import Shards, is_guarded_by_compound, normalize_standard
from .text_engine import (
    CODE_FENCE_PATTERNS,
    PLACEHOLDER_PATTERNS,
    _MD_LINK_TARGET_URL_RE,
    _MD_REF_DEF_URL_RE,
    iter_hugo_shortcode_spans,
    iter_yaml_frontmatter_excluded_spans,
    normalize_kangxi_or_compat_char,
)

_KANGXI_COMPAT_RE = re.compile(
    r"[\u2e80-\u2ef3\u2f00-\u2fd5\uf900-\ufaff\U0002f800-\U0002fa1f]"
)

_HK_SHARED_WITH_HANS = {"温", "脱", "税", "悦", "着", "線", "匯", "峰", "群", "啟", "研", "污", "才"}


def _lookup_with_fallback(target_map: dict[str, str], prof_id: str, shards: Shards) -> str | None:
    if prof_id in target_map:
        return target_map[prof_id]
    prof = shards.profiles_and_code["profiles"].get(prof_id, {})
    for fb in prof.get("fallback_chain", ()):
        if fb in target_map:
            return target_map[fb]
    return None


def convert_script_only(text: str, target_script: str, glyph_std: str, shards: Shards, standard: str = "ui") -> str:
    strict_t2s = shards.orthography["strict_hant_to_hans"]
    strict_s2t = shards.orthography["strict_hans_to_hant"]

    if target_script == "Hans":
        return "".join(strict_t2s.get(ch, ch) for ch in text)

    out: list[str] = []
    for idx, ch in enumerate(text):
        if glyph_std == "HK_EDB" and ch in _HK_SHARED_WITH_HANS:
            out.append(ch)
        elif ch == "并" and text[idx : idx + 2] != "并州":
            out.append("並")
        else:
            out.append(strict_s2t.get(ch, ch))
    res = "".join(out)

    # Apply glyph_variants deterministically
    for gv in shards.orthography["glyph_variants"]:
        if gv["CN_TGH"] in {"里", "台", "面"}:
            # Context-bound characters handled at word level below
            for word in gv.get("hant_context_words", ()):
                if glyph_std == "HK_EDB":
                    exp = (
                        gv.get("HK_EDB_official")
                        if standard == "official" and "HK_EDB_official" in gv
                        else gv.get("HK_EDB_ui", gv.get("HK_EDB"))
                    )
                    src_alt = word.replace(exp, gv["TW_MOE"])
                else:
                    exp = gv["TW_MOE"]
                    hk_c = gv.get("HK_EDB_official", gv.get("HK_EDB"))
                    src_alt = word.replace(exp, hk_c)
                target_word = word.replace(gv["TW_MOE"], exp).replace(
                    gv.get("HK_EDB_official", gv.get("HK_EDB")), exp
                )
                if src_alt != target_word:
                    res = res.replace(src_alt, target_word)
            continue

        if glyph_std == "HK_EDB":
            exp = (
                gv.get("HK_EDB_official")
                if standard == "official" and "HK_EDB_official" in gv
                else gv.get("HK_EDB_ui", gv.get("HK_EDB"))
            )
            for other in (gv["TW_MOE"], gv.get("HK_EDB_official"), gv.get("HK_EDB_ui"), gv.get("HK_EDB")):
                if other and exp and other != exp:
                    res = res.replace(other, exp)
        elif glyph_std == "TW_MOE":
            exp = gv["TW_MOE"]
            for other in (gv.get("HK_EDB"), gv.get("HK_EDB_official"), gv.get("HK_EDB_ui")):
                if other and exp and other != exp:
                    res = res.replace(other, exp)

    return res


def _apply_regional_word_forms(stage: str, prof_id: str, standard: str, shards: Shards) -> str:
    """Apply standard_sensitive_hk_tw_forms (賬戶/帳戶, 身分/身份, 着/著, 計畫/計劃)."""
    for rule in shards.orthography["standard_sensitive_hk_tw_forms"]:
        if prof_id not in rule["profiles"]:
            continue
        for pair in rule.get("always_flag", ()):
            if not pair.get("noop"):
                stage = stage.replace(pair["wrong"], pair["right"])
        for pair in rule.get("literary_zhu_must_keep", ()):
            stage = stage.replace(pair["wrong"], pair["right"])
        if "always_flag_regex" in rule:
            pat = re.compile(rule["always_flag_regex"])
            tmpl = rule["replacement_template"]
            stage = pat.sub(lambda m: tmpl.replace("{1}", m.group(1)), stage)

        if standard == "official":
            if "flag_in_official" in rule:
                pair = rule["flag_in_official"]
                stage = stage.replace(pair["wrong"], pair["right"])
            for pair in rule.get("flag_in_official_words", ()):
                stage = stage.replace(pair["wrong"], pair["right"])
            if "flag_in_official_regex" in rule:
                pat = re.compile(rule["flag_in_official_regex"])
                tmpl = rule["official_replacement_template"]
                stage = pat.sub(lambda m: tmpl.replace("{1}", m.group(1)), stage)
    return stage


def _opencc_convert(
    text: str, glyph_std: str, *, opencc_phrases: bool = False
) -> tuple[str, str | None]:
    """Run optional OpenCC conversion with graceful phrase-config fallback."""
    try:
        import opencc  # type: ignore
    except ImportError:
        return text, None
    candidates = {
        "HK_EDB": ("s2hkp", "s2hk") if opencc_phrases else ("s2hk",),
        "TW_MOE": ("s2twp", "s2tw") if opencc_phrases else ("s2tw",),
        "CN_TGH": ("hk2sp", "t2s") if opencc_phrases else ("t2s",),
    }[glyph_std]
    for cfg in candidates:
        try:
            return opencc.OpenCC(cfg).convert(text), cfg
        except (OSError, ValueError, FileNotFoundError):
            continue
    return text, None


def localize_text(
    source_text: str,
    target_profiles: list[str],
    standard_arg: str,
    shards: Shards,
    use_opencc: bool = False,
    opencc_phrases: bool = False,
) -> dict[str, Any]:
    standard = normalize_standard(standard_arg, is_catalog=(standard_arg.lower() in {"ui", "commercial", "platform"}))
    if standard_arg.lower() == "auto":
        standard = "ui"

    protected: list[dict[str, str]] = []
    working = source_text

    def protect_span(span_str: str, span_type: str, hant_hk: str, hant_tw: str, hans_form: str) -> None:
        nonlocal working
        if not span_str or span_str not in working:
            return
        token = f"__ZH_CARVEOUT_{len(protected)}__"
        working = working.replace(span_str, token)
        protected.append(
            {
                "token": token,
                "original": span_str,
                "type": span_type,
                "hant_hk": hant_hk,
                "hant_tw": hant_tw,
                "hans": hans_form,
            }
        )

    # 1a-0. YAML frontmatter machine metadata, code fences, Hugo shortcodes & delimited IRIs
    for s_idx, e_idx in reversed(sorted(iter_yaml_frontmatter_excluded_spans(working))):
        lit = working[s_idx:e_idx]
        if lit:
            token = f"__ZH_CARVEOUT_{len(protected)}__"
            working = working[:s_idx] + token + working[e_idx:]
            protected.append(
                {"token": token, "original": lit, "type": "placeholder", "hant_hk": lit, "hant_tw": lit, "hans": lit}
            )
    for pat in CODE_FENCE_PATTERNS:
        for m in list(pat.finditer(working)):
            lit = m.group(0)
            protect_span(lit, "placeholder", lit, lit, lit)
    for s_idx, e_idx in reversed(sorted(iter_hugo_shortcode_spans(working))):
        lit = working[s_idx:e_idx]
        if lit:
            token = f"__ZH_CARVEOUT_{len(protected)}__"
            working = working[:s_idx] + token + working[e_idx:]
            protected.append(
                {"token": token, "original": lit, "type": "placeholder", "hant_hk": lit, "hant_tw": lit, "hans": lit}
            )
    for pat in (_MD_LINK_TARGET_URL_RE, _MD_REF_DEF_URL_RE):
        for m in list(pat.finditer(working)):
            lit = m.group("url")
            protect_span(lit, "placeholder", lit, lit, lit)

    # 1a. Placeholders first
    for pat in PLACEHOLDER_PATTERNS:
        for m in list(pat.finditer(working)):
            lit = m.group(0)
            protect_span(lit, "placeholder", lit, lit, lit)

    # Normalize Kangxi radicals & CJK Radicals Supplement (U+2E80-U+2EF3)
    working = _KANGXI_COMPAT_RE.sub(
        lambda m: normalize_kangxi_or_compat_char(m.group(0)), working
    )

    # 1b. Book / statute / game titles 《…》: convert script only, preserve root wording
    for m in list(re.finditer(r"《[^》]+》", working)):
        lit = m.group(0)
        protect_span(
            lit,
            "work_or_statute_title",
            convert_script_only(lit, "Hant", "HK_EDB", shards, standard),
            convert_script_only(lit, "Hant", "TW_MOE", shards, standard),
            convert_script_only(lit, "Hans", "CN_TGH", shards, standard),
        )

    # 1c. Explicit named-entity & homograph carve-outs
    for item in sorted(
        shards.official["preserved_carveouts"],
        key=lambda x: max(len(x["span_hant"]), len(x["span_hans"])),
        reverse=True,
    ):
        for cand in (item["span_hant"], item["span_hans"]):
            if cand in working:
                protect_span(cand, item["type"], item["span_hant"], item["span_hant"], item["span_hans"])

    # 1d. Dynamic culinary/geographic homograph guards (e.g., 新鮮雪梨派, 燉雪梨)
    for entry in shards.official["terms"]:
        guard_re_str = entry.get("homograph_guard_regex")
        if guard_re_str:
            for m in list(re.finditer(guard_re_str, working)):
                lit = m.group(0)
                protect_span(
                    lit,
                    "homograph_guard",
                    convert_script_only(lit, "Hant", "HK_EDB", shards, standard),
                    convert_script_only(lit, "Hant", "TW_MOE", shards, standard),
                    convert_script_only(lit, "Hans", "CN_TGH", shards, standard),
                )

    # 2. Build phrase tables from official_translations & regional_lexicon
    phrase_rules: list[tuple[str, dict[str, str], tuple[str, ...]]] = []
    for entry in shards.official["terms"]:
        trans = dict(entry["translations"])
        if standard == "ui":
            trans.update(entry.get("ui_overrides", {}))
        ctx_sensitive = set(entry.get("context_sensitive_sources", ()))
        guards = tuple(entry.get("ignore_if_part_of", ()))
        all_forms = set(entry["translations"].values()) | set(entry.get("ui_overrides", {}).values())
        for forb_vals in entry.get("forbidden_by_profile", {}).values():
            all_forms.update(forb_vals)
        for src_form in all_forms:
            if src_form in ctx_sensitive:
                # Only rewrite context-sensitive exonyms (e.g. '雪梨' -> '悉尼') when paired with
                # explicit geographic context markers (飛往/前往/澳洲/澳大利亞/機場/航班/辦事處/領事館).
                for geo_pat in (
                    rf"(?:飛往|飞往|前往|抵達|抵达|澳洲|澳大利亞|澳大利亚){re.escape(src_form)}",
                    rf"{re.escape(src_form)}(?:機場|机场|航班|歌劇院|歌剧院|大橋|大桥|辦事處|办事处|領事館|领事馆|大學|大学)",
                ):
                    for gm in re.finditer(geo_pat, working):
                        full_geo = gm.group(0)
                        geo_map = {
                            k: convert_script_only(full_geo.replace(src_form, v), "Hant" if "Hant" in k else "Hans", "TW_MOE" if "TW" in k else ("HK_EDB" if "Hant" in k else "CN_TGH"), shards, standard)
                            for k, v in trans.items()
                        }
                        phrase_rules.append((full_geo, geo_map, ()))
                continue
            if len(src_form) >= 2:
                phrase_rules.append((src_form, trans, guards))

    for entry in shards.lexicon["entries"]:
        if not entry.get("auto_localize", True):
            continue
        trans = dict(entry["variants"])
        guards = tuple(entry.get("ignore_if_part_of", ()))
        all_forms = set(trans.values())
        for forb_vals in entry.get("forbidden_by_profile", {}).values():
            all_forms.update(forb_vals)
        for src_form in all_forms:
            if len(src_form) >= 2:
                phrase_rules.append((src_form, trans, guards))

    disambig_common = [
        ("头发", {"Hant": "頭髮", "Hans": "头发"}),
        ("理发", {"Hant": "理髮", "Hans": "理发"}),
        ("出发", {"Hant": "出發", "Hans": "出发"}),
        ("发送", {"Hant": "發送", "Hans": "发送"}),
        ("发现", {"Hant": "發現", "Hans": "发现"}),
        ("发生", {"Hant": "發生", "Hans": "发生"}),
        ("发布", {"Hant": "發佈", "Hans": "发布"}),
        ("以后", {"Hant": "以後", "Hans": "以后"}),
        ("之后", {"Hant": "之後", "Hans": "之后"}),
        ("最后", {"Hant": "最後", "Hans": "最后"}),
        ("稍后", {"Hant": "稍後", "Hans": "稍后"}),
        ("后台", {"Hant": "後台", "Hans": "后台"}),
        ("请稍候", {"Hant": "請稍候", "Hans": "请稍候"}),
        ("复杂", {"Hant": "複雜", "Hans": "复杂"}),
        ("复制", {"Hant": "複製", "Hans": "复制"}),
        ("重复", {"Hant": "重複", "Hans": "重复"}),
        ("恢复", {"Hant": "恢復", "Hans": "恢复"}),
        ("日历", {"Hant": "日曆", "Hans": "日历"}),
        ("历史", {"Hant": "歷史", "Hans": "历史"}),
        ("范围", {"Hant": "範圍", "Hans": "范围"}),
        ("规范", {"Hant": "規範", "Hans": "规范"}),
        ("联系", {"Hant": "聯繫", "Hans": "联系"}),
        ("关系", {"Hant": "關係", "Hans": "关系"}),
        ("系统", {"Hant": "系統", "Hans": "系统"}),
        ("准备", {"Hant": "準備", "Hans": "准备"}),
        ("标准", {"Hant": "標準", "Hans": "标准"}),
        ("准确", {"Hant": "準確", "Hans": "准确"}),
        ("注册", {"Hant": "註冊", "Hans": "注册"}),
        ("标签", {"Hant": "標籤", "Hans": "标签"}),
        ("书签", {"Hant": "書籤", "Hans": "书签"}),
        ("制造", {"Hant": "製造", "Hans": "制造"}),
        ("制作", {"Hant": "製作", "Hans": "制作"}),
        ("并且", {"Hant": "並且", "Hans": "并且"}),
        ("合并", {"Hant": "合併", "Hans": "合并"}),
        ("查看", {"Hant": "查看", "Hans": "查看"}),
        ("了解", {"Hant": "了解", "Hans": "了解"}),
    ]

    phrase_rules.sort(key=lambda item: len(item[0]), reverse=True)

    jp_cp_map = {
        c["kanji"]: (c["hant"], c["hans"])
        for c in shards.orthography["japanese_kanji_bleed"]["codepoints"]
    }
    outputs: dict[str, str] = {}
    for prof_id in target_profiles:
        prof = shards.profiles_and_code["profiles"][prof_id]
        script = prof["script"]
        glyph_std = prof["glyph_standard"]

        # Step A: protect matched lexical/statutory phrases using fallback_chain
        stage = working
        phrase_tokens: list[tuple[str, str]] = []
        for src_phrase, target_map, guards in phrase_rules:
            if src_phrase not in stage:
                continue
            resolved_val = _lookup_with_fallback(target_map, prof_id, shards)
            if resolved_val is None:
                continue
            if not guards:
                ptok = f"__ZH_PHRASE_{len(phrase_tokens)}__"
                stage = stage.replace(src_phrase, ptok)
                phrase_tokens.append((ptok, resolved_val))
            else:
                out_parts: list[str] = []
                cursor = 0
                replaced_any = False
                ptok = f"__ZH_PHRASE_{len(phrase_tokens)}__"
                while True:
                    idx = stage.find(src_phrase, cursor)
                    if idx == -1:
                        out_parts.append(stage[cursor:])
                        break
                    out_parts.append(stage[cursor:idx])
                    if is_guarded_by_compound(stage, idx, idx + len(src_phrase), guards):
                        out_parts.append(src_phrase)
                    else:
                        out_parts.append(ptok)
                        replaced_any = True
                    cursor = idx + len(src_phrase)
                if replaced_any:
                    stage = "".join(out_parts)
                    phrase_tokens.append((ptok, resolved_val))

        for src_phrase, script_map in disambig_common:
            if src_phrase in stage:
                ptok = f"__ZH_PHRASE_{len(phrase_tokens)}__"
                stage = stage.replace(src_phrase, ptok)
                phrase_tokens.append((ptok, script_map[script]))

        # Normalize any Japanese Shinjitai characters (e.g. from U+2EEF ⻯ -> 竜)
        stage = "".join(
            (jp_cp_map[ch][0] if script == "Hant" else jp_cp_map[ch][1])
            if ch in jp_cp_map
            else ch
            for ch in stage
        )

        # Step B: script & glyph character conversion
        if use_opencc or opencc_phrases:
            converted, used_cfg = _opencc_convert(
                stage, glyph_std, opencc_phrases=opencc_phrases
            )
            if used_cfg is not None:
                stage = converted
            else:
                stage = convert_script_only(stage, script, glyph_std, shards, standard)
        else:
            stage = convert_script_only(stage, script, glyph_std, shards, standard)

        # Step C: restore phrase tokens
        for ptok, replacement in phrase_tokens:
            stage = stage.replace(ptok, replacement)

        # Step D: apply shard-driven glyph & standard-sensitive regional word forms on full string
        if script == "Hant":
            stage = convert_script_only(stage, script, glyph_std, shards, standard)
        stage = _apply_regional_word_forms(stage, prof_id, standard, shards)

        # Step E: surface ellipsis & quotes
        if standard == "ui":
            stage = stage.replace("……", "…")
        else:
            stage = re.sub(r"(?<!…)…(?!…)", "……", stage)

        if script == "Hant":
            stage = stage.replace("“", "「").replace("”", "」")
        else:
            stage = stage.replace("「", "“").replace("」", "”")

        # Step F: restore carve-out spans (LIFO so nested sentinels unwind cleanly)
        for item in reversed(protected):
            if item["type"] == "placeholder":
                val = item["original"]
            elif script == "Hans":
                val = item["hans"]
            elif glyph_std == "TW_MOE":
                val = item["hant_tw"]
            else:
                val = item["hant_hk"]
            stage = stage.replace(item["token"], val)

        outputs[prof_id] = stage

    return {
        "source": source_text,
        "standard": standard,
        "preserved_carveouts": [
            {"span": p["original"], "type": p["type"]}
            for p in protected
            if p["type"] != "placeholder"
        ],
        "localizations": outputs,
    }


def translate_terms(queries: list[str], standard_arg: str, shards: Shards) -> list[dict[str, Any]]:
    standard = "ui" if standard_arg.lower() in {"ui", "commercial", "platform"} else "official"
    results: list[dict[str, Any]] = []

    for q in queries:
        q_norm = q.strip().lower()
        matched: dict[str, Any] | None = None

        for entry in shards.official["terms"]:
            names = [entry["english"].lower(), entry["id"].lower()] + [
                a.lower() for a in entry.get("aliases", ())
            ] + [v.lower() for v in entry["translations"].values()]
            if q_norm in names:
                trans = dict(entry["translations"])
                if standard == "ui":
                    trans.update(entry.get("ui_overrides", {}))
                matched = {
                    "query": q,
                    "matched_id": entry["id"],
                    "english": entry["english"],
                    "category": entry["category"],
                    "standard": standard,
                    "translations": trans,
                    "alternates": entry.get("alternates", {}),
                    "notes": entry.get("notes", ""),
                }
                break

        if matched is None:
            for entry in shards.lexicon["entries"]:
                names = [entry["english"].lower(), entry["id"].lower()] + [
                    v.lower() for v in entry["variants"].values()
                ]
                if q_norm in names:
                    matched = {
                        "query": q,
                        "matched_id": entry["id"],
                        "english": entry["english"],
                        "category": entry["category"],
                        "standard": standard,
                        "translations": dict(entry["variants"]),
                        "notes": entry.get("notes", ""),
                    }
                    break

        if matched is None:
            matched = {
                "query": q,
                "matched_id": None,
                "error": f"No exact glossary or statutory entry found for {q!r}.",
            }
        results.append(matched)

    return results
