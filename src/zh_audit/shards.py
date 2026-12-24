"""Shard loader with pre-compiled regexes, profile/standard resolution, and compound guards."""

from __future__ import annotations

import importlib.resources
import json
from pathlib import Path
import re
from typing import Any

CATALOG_EXTENSIONS = {
    ".xtb",
    ".xmb",
    ".xml",
    ".xliff",
    ".xlf",
    ".arb",
    ".po",
    ".pot",
    ".strings",
    ".stringsdict",
    ".xcstrings",
    ".yaml",
    ".yml",
    ".csv",
    ".tsv",
}


def _discover_references_dir() -> Path | None:
    # 1. Running inside repo checkout: src/zh_audit/shards.py -> ../../references
    repo_candidate = Path(__file__).resolve().parent.parent.parent / "references"
    if (repo_candidate / "profiles_and_code.json").is_file():
        return repo_candidate
    return None


class Shards:
    """Loads all JSON shards once and pre-compiles every regular expression."""

    def __init__(self, ref_dir: Path | None = None) -> None:
        self.ref_dir = ref_dir or _discover_references_dir()
        self.profiles_and_code = self._load("profiles_and_code.json")
        self.orthography = self._load("orthography_and_glyphs.json")
        self.cantonese = self._load("cantonese.json")
        self.lexicon = self._load("regional_lexicon.json")
        self.official = self._load("official_translations.json")
        self.sources = self._load("sources.json")

        # Pre-compiled path inference patterns
        self.compiled_path_inference: list[tuple[re.Pattern[str], str]] = [
            (re.compile(item["pattern"]), item["profile"])
            for item in self.profiles_and_code["path_inference"]
        ]

        # Pre-compiled code-audit rules
        self.compiled_code_rules: list[tuple[dict[str, Any], re.Pattern[str]]] = [
            (rule, re.compile(rule["regex"]))
            for rule in self.profiles_and_code["code_antipatterns"]
        ]

        # Pre-compiled loanword plural patterns (treat ./- as identifier glue
        # only when adjacent to ASCII identifier chars so SIG-Apps / Apps/v1 /
        # config.IDs are exempt while '管理多个 Apps.' and 'Apps/页面' still fire).
        wb_before = r"(?<![A-Za-z0-9_])(?<![A-Za-z0-9_][./-])"
        wb_after = r"(?![A-Za-z0-9_]|[./-][A-Za-z0-9_])"
        self.compiled_loanwords: list[tuple[str, re.Pattern[str]]] = [
            (
                lw,
                re.compile(
                    rf"(?:(?<=[\u4e00-\u9fff])[ \t]*{wb_before}(?P<w1>{re.escape(lw)}s){wb_after}"
                    rf"|{wb_before}(?P<w2>{re.escape(lw)}s){wb_after}[ \t]*(?=[\u4e00-\u9fff]))"
                ),
            )
            for lw in self.orthography["loanword_plural_strip"]
        ]

        # Pre-compiled regexes inside orthography & cantonese rules
        self.compiled_mergers: list[tuple[dict[str, Any], re.Pattern[str] | None]] = [
            (r, re.compile(r["wrong_regex"]) if "wrong_regex" in r else None)
            for r in self.orthography["hant_one_to_many_mergers"]
        ]
        self.compiled_collocations: list[tuple[dict[str, Any], re.Pattern[str] | None]] = [
            (r, re.compile(r["wrong_regex"]) if "wrong_regex" in r else None)
            for r in self.orthography["collocation_and_typo_rules"]
        ]
        self.compiled_grammar_rules: list[tuple[dict[str, Any], re.Pattern[str]]] = [
            (r, re.compile(r["regex"]))
            for r in self.orthography.get("grammar_and_numeral_rules", [])
        ]
        self.compiled_std_forms: list[
            tuple[dict[str, Any], re.Pattern[str] | None, re.Pattern[str] | None]
        ] = [
            (
                r,
                re.compile(r["always_flag_regex"]) if "always_flag_regex" in r else None,
                re.compile(r["flag_in_official_regex"]) if "flag_in_official_regex" in r else None,
            )
            for r in self.orthography["standard_sensitive_hk_tw_forms"]
        ]
        self.compiled_calques: list[tuple[dict[str, Any], re.Pattern[str]]] = [
            (c, re.compile(c["regex"]))
            for c in self.cantonese["formal_swc_cantonese_leaks"]["syntactic_calques"]
        ]
        self.compiled_lshk_rules: list[tuple[dict[str, Any], re.Pattern[str] | None]] = [
            (r, re.compile(r["wrong_regex"]) if "wrong_regex" in r else None)
            for r in self.cantonese["colloquial_yue_orthography"]["lshk_strict_rules"]
        ]
        self.compiled_bilingual_homographs: list[tuple[dict[str, Any], re.Pattern[str]]] = [
            (r, re.compile(r["source_regex"]))
            for r in self.lexicon.get("bilingual_homographs", [])
        ]

        # Map engine category -> style_category name & default authority
        self.category_to_style_group: dict[str, str] = {}
        self.category_default_authority: dict[str, str] = {}
        for s_cat, meta in self.sources.get("style_categories", {}).items():
            auths = meta.get("default_authorities", [])
            default_auth = auths[0] if auths else ""
            for engine_cat in meta.get("maps_from", []):
                self.category_to_style_group[engine_cat] = s_cat
                if default_auth:
                    self.category_default_authority[engine_cat] = default_auth

    def _load(self, filename: str) -> dict[str, Any]:
        if self.ref_dir is not None:
            path = self.ref_dir / filename
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        pkg_files = importlib.resources.files("zh_audit._data")
        content = (pkg_files / filename).read_text(encoding="utf-8")
        return json.loads(content)


def normalize_standard(raw: str, is_catalog: bool) -> str:
    val = raw.strip().lower()
    if val in {"ui", "commercial", "platform"}:
        return "ui"
    if val in {"official", "educational", "academic", "edb", "moe"}:
        return "official"
    if val == "auto":
        return "ui" if is_catalog else "official"
    raise ValueError(f"Unsupported --standard value: {raw!r}")


def resolve_profile(raw: str, shards: Shards, file_path: str = "", arb_locale: str = "") -> str:
    profiles = shards.profiles_and_code["profiles"]
    aliases = shards.profiles_and_code["aliases"]

    if raw and raw.lower() != "auto":
        if raw in profiles:
            return raw
        key = raw.strip().lower().replace("_", "-")
        if key in aliases:
            return aliases[key]
        key_us = raw.strip().lower()
        if key_us in aliases:
            return aliases[key_us]
        for canonical in profiles:
            if canonical.lower() == key:
                return canonical
        raise ValueError(
            f"Unknown BCP-47 profile {raw!r}. Run 'zh-audit profiles' to inspect supported tags."
        )

    if arb_locale:
        key = arb_locale.strip().lower().replace("_", "-")
        if key in aliases:
            return aliases[key]
        key_us = arb_locale.strip().lower()
        if key_us in aliases:
            return aliases[key_us]
        if arb_locale in profiles:
            return arb_locale

    if file_path:
        for pat, prof in shards.compiled_path_inference:
            if pat.search(file_path):
                return prof

    return "zh-Hant-HK"


def is_guarded_by_compound(
    full_text: str,
    start: int,
    end: int,
    ignore_compounds: list[str] | tuple[str, ...],
) -> bool:
    """Return True if [start, end) in full_text falls inside any ignore_if_part_of superstring."""
    if not ignore_compounds:
        return False
    for comp in ignore_compounds:
        c_len = len(comp)
        if c_len <= (end - start):
            continue
        win_start = max(0, end - c_len)
        win_end = min(len(full_text), start + c_len)
        window = full_text[win_start:win_end]
        pos = 0
        while True:
            idx = window.find(comp, pos)
            if idx == -1:
                break
            abs_start = win_start + idx
            abs_end = abs_start + c_len
            if abs_start <= start and end <= abs_end:
                return True
            pos = idx + 1
    return False
