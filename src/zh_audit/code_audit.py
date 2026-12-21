"""Source code, markup, CSS, English string catalog, and unified diff auditor."""

from __future__ import annotations

import re

from .models import Finding, LineIndex, sort_findings
from .shards import Shards

_BARE_VALUES_ZH_RE = re.compile(r"(?:^|/)res/values-zh(?:/|$)")
_HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
_JA_SELECTOR_RE = re.compile(
    r"(?i)(?::lang\(\s*['\"]?ja(?:-[A-Za-z0-9]+)*['\"]?\s*\)"
    r"|\[\s*(?:xml:)?lang\s*[|^~*]?=\s*['\"]?ja(?:-[A-Za-z0-9]+)*['\"]?\s*\])"
)


def _mask_css_japanese_lang_scopes(text: str) -> str:
    """Blank brace-delimited CSS rule bodies whose selector explicitly targets :lang(ja) / [lang='ja']."""
    chars = list(text)
    n = len(text)
    i = 0
    sel_start = 0

    while i < n:
        ch = text[i]
        if ch == "{":
            selector = text[sel_start:i]
            depth = 1
            block_start = i
            i += 1
            while i < n and depth > 0:
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                i += 1
            block_end = i
            if _JA_SELECTOR_RE.search(selector):
                for pos in range(block_start, block_end):
                    if chars[pos] != "\n":
                        chars[pos] = " "
            sel_start = i
        elif ch in {";", "}"}:
            i += 1
            sel_start = i
        else:
            i += 1
    return "".join(chars)


def _scan_code_buffer(
    file_str: str,
    text: str,
    shards: Shards,
    line_map: dict[int, int] | None = None,
) -> list[Finding]:
    """Scan a code/CSS/markup buffer using pre-compiled single-line and multiline rules."""
    findings: list[Finding] = []
    idx_table = LineIndex(text, 1, 1)
    css_masked = _mask_css_japanese_lang_scopes(text)

    for rule, pat in shards.compiled_code_rules:
        buf = css_masked if rule.get("css_skip_ja_lang_scope") else text
        if rule.get("multiline"):
            for m in pat.finditer(buf):
                s_line, s_col = idx_table.line_col(m.start())
                e_line, e_col = idx_table.line_col(m.end())
                mapped_s = line_map.get(s_line, s_line) if line_map else s_line
                mapped_e = line_map.get(e_line, mapped_s) if line_map else e_line
                raw_found = m.group(rule.get("found_group", 0)).strip()
                compact_found = re.sub(r"\s+", " ", raw_found)
                findings.append(
                    Finding(
                        file=file_str,
                        line=mapped_s,
                        column=s_col,
                        end_line=mapped_e,
                        end_column=e_col,
                        rule_id=rule["id"],
                        confidence=rule["confidence"],
                        severity=rule["severity"],
                        category=rule["category"],
                        found=compact_found,
                        suggestion=rule["suggestion"],
                        rationale=rule["rationale"],
                        authority=rule.get("authority", ""),
                    )
                )
        else:
            for line_idx, line_content in enumerate(buf.splitlines(), start=1):
                real_line = line_map.get(line_idx, line_idx) if line_map else line_idx
                for m in pat.finditer(line_content):
                    found_str = m.group(rule.get("found_group", 0))
                    findings.append(
                        Finding(
                            file=file_str,
                            line=real_line,
                            column=m.start() + 1,
                            end_line=real_line,
                            end_column=m.end() + 1,
                            rule_id=rule["id"],
                            confidence=rule["confidence"],
                            severity=rule["severity"],
                            category=rule["category"],
                            found=found_str,
                            suggestion=rule["suggestion"],
                            rationale=rule["rationale"],
                            authority=rule.get("authority", ""),
                        )
                    )
    return findings


def audit_code_text(file_str: str, text: str, shards: Shards, is_diff: bool = False) -> list[Finding]:
    findings: list[Finding] = []

    def check_file_path(target_file: str, line_no: int = 1) -> None:
        if _BARE_VALUES_ZH_RE.search(target_file):
            findings.append(
                Finding(
                    file=target_file,
                    line=line_no,
                    column=1,
                    rule_id="ANDROID_BARE_VALUES_ZH",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="resource_packaging",
                    found=target_file,
                    suggestion="values-zh-rCN / values-zh-rTW / values-zh-rHK / values-b+zh+Hans+SG",
                    rationale="Bare res/values-zh/ directory is ambiguous across Simplified and Traditional Chinese.",
                    authority="UNICODE_CLDR",
                )
            )
        if is_diff and target_file.endswith(".xtb"):
            findings.append(
                Finding(
                    file=target_file,
                    line=line_no,
                    column=1,
                    rule_id="GENERATED_XTB_DIRECT_EDIT",
                    confidence="CONTEXT_DEPENDENT",
                    severity="MEDIUM",
                    category="l10n_workflow",
                    found=target_file,
                    suggestion="Update source .xmb catalog or submit a target fix through your TMS",
                    rationale="Generated .xtb translation bundles are overwritten by TMS exports and should not be hand-edited in commits.",
                )
            )

    if is_diff:
        current_file = file_str
        current_line = 0
        checked_files: set[str] = set()
        hunk_lines: list[str] = []
        hunk_line_map: dict[int, int] = {}

        def flush_hunk() -> None:
            nonlocal hunk_lines, hunk_line_map
            if hunk_lines and current_file != "/dev/null":
                joined = "\n".join(hunk_lines)
                findings.extend(_scan_code_buffer(current_file, joined, shards, line_map=hunk_line_map))
            hunk_lines = []
            hunk_line_map = {}

        for raw_line in text.splitlines():
            if raw_line.startswith("+++ "):
                flush_hunk()
                path_part = raw_line[4:].strip()
                if path_part.startswith("b/"):
                    path_part = path_part[2:]
                current_file = path_part
                if current_file not in checked_files and current_file != "/dev/null":
                    checked_files.add(current_file)
                    check_file_path(current_file, 1)
                continue
            hm = _HUNK_HEADER_RE.match(raw_line)
            if hm:
                flush_hunk()
                current_line = int(hm.group(1)) - 1
                continue
            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                current_line += 1
                hunk_lines.append(raw_line[1:])
                hunk_line_map[len(hunk_lines)] = current_line
            elif not raw_line.startswith("-"):
                flush_hunk()
                current_line += 1
        flush_hunk()
        return sort_findings(findings)

    check_file_path(file_str, 1)
    findings.extend(_scan_code_buffer(file_str, text, shards))
    return sort_findings(findings)
