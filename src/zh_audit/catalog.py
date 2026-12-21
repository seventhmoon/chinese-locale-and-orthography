"""Multi-format localization catalog and document extractors with exact line/column tracking."""

from __future__ import annotations

import csv
import io
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from typing import Any

from .models import Finding, LineIndex, TextSegment

DOUBLE_ESCAPED_ENTITY_RE = re.compile(
    r"&amp;(?:amp|lt|gt|quot|apos|nbsp|copy|reg|trade|mdash|ndash|hellip|#\d+|#x[0-9a-fA-F]+);"
)
XML_ENTITY_RE = re.compile(r"&(?:#(\d+)|#x([0-9a-fA-F]+)|(amp|lt|gt|quot|apos));")
XML_ENTITY_MAP = {
    "amp": "&",
    "lt": "<",
    "gt": ">",
    "quot": '"',
    "apos": "'",
}

PLACEHOLDER_EXTRACT_PATTERNS = (
    re.compile(r"<xliff:g\b[^>]*>.*?</xliff:g>", re.DOTALL),
    re.compile(r"%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA@]"),
    re.compile(r"\{\{[^{}\n]+\}\}"),
    re.compile(r"\{[A-Za-z0-9_]+\}"),
)


def extract_placeholders(text: str) -> list[str]:
    tokens: list[str] = []
    # Normalize <xliff:g> inner placeholder vs outer wrapper so source/target compare cleanly
    cleaned = re.sub(r"</?xliff:g\b[^>]*>", "", text)
    for pat in PLACEHOLDER_EXTRACT_PATTERNS[1:]:
        tokens.extend(pat.findall(cleaned))
    return sorted(tokens)


def _blank_preserving_newlines(span: str) -> str:
    return "".join("\n" if ch == "\n" else " " for ch in span)


def _unescape_xml_with_offsets(raw_slice: str, slice_start: int) -> tuple[str, list[int]]:
    out_chars: list[str] = []
    offsets: list[int] = []
    idx = 0
    n = len(raw_slice)
    while idx < n:
        m = XML_ENTITY_RE.match(raw_slice, idx)
        if m:
            if m.group(1):
                ch = chr(int(m.group(1), 10))
            elif m.group(2):
                ch = chr(int(m.group(2), 16))
            else:
                ch = XML_ENTITY_MAP[m.group(3)]
            out_chars.append(ch)
            offsets.append(slice_start + idx)
            idx = m.end()
        else:
            out_chars.append(raw_slice[idx])
            offsets.append(slice_start + idx)
            idx += 1
    offsets.append(slice_start + n)
    return "".join(out_chars), offsets


# ---------------------------------------------------------------------------
# Position-tracking recursive JSON tokenizer/parser (.arb, .json, .xcstrings)
# ---------------------------------------------------------------------------


class _JsonPosParser:
    """Zero-dependency recursive JSON parser preserving exact raw string offsets."""

    _WS = {" ", "\t", "\r", "\n"}
    _ESC_MAP = {
        '"': '"',
        "\\": "\\",
        "/": "/",
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
    }

    def __init__(self, text: str) -> None:
        self.text = text
        self.n = len(text)
        self.pos = 0

    def _skip_ws(self) -> None:
        while self.pos < self.n and self.text[self.pos] in self._WS:
            self.pos += 1

    def parse(self) -> Any:
        self._skip_ws()
        val = self._parse_value()
        self._skip_ws()
        return val

    def _parse_value(self) -> Any:
        self._skip_ws()
        if self.pos >= self.n:
            raise ValueError("Unexpected end of JSON")
        ch = self.text[self.pos]
        if ch == '"':
            return self._parse_string()
        if ch == "{":
            return self._parse_object()
        if ch == "[":
            return self._parse_array()
        if ch in "-0123456789":
            return self._parse_number()
        if self.text.startswith("true", self.pos):
            self.pos += 4
            return True
        if self.text.startswith("false", self.pos):
            self.pos += 5
            return False
        if self.text.startswith("null", self.pos):
            self.pos += 4
            return None
        raise ValueError(f"Invalid JSON token at offset {self.pos}")

    def _parse_string(self) -> dict[str, Any]:
        # Returns {"__json_str__": decoded, "offsets": [...], "start": content_start}
        assert self.text[self.pos] == '"'
        self.pos += 1
        content_start = self.pos
        chars: list[str] = []
        offsets: list[int] = []
        while self.pos < self.n:
            ch = self.text[self.pos]
            if ch == '"':
                end_pos = self.pos
                self.pos += 1
                offsets.append(end_pos)
                return {
                    "__json_str__": "".join(chars),
                    "offsets": offsets,
                    "start": content_start,
                }
            if ch == "\\":
                esc_start = self.pos
                self.pos += 1
                if self.pos >= self.n:
                    raise ValueError("Unterminated JSON escape")
                esc = self.text[self.pos]
                if esc in self._ESC_MAP:
                    chars.append(self._ESC_MAP[esc])
                    offsets.append(esc_start)
                    self.pos += 1
                elif esc == "u":
                    hex_part = self.text[self.pos + 1 : self.pos + 5]
                    if len(hex_part) != 4:
                        raise ValueError("Invalid \\uXXXX escape")
                    code = int(hex_part, 16)
                    self.pos += 5
                    # Surrogate pair handling
                    if 0xD800 <= code <= 0xDBFF and self.text[self.pos : self.pos + 2] == "\\u":
                        low_hex = self.text[self.pos + 2 : self.pos + 6]
                        if len(low_hex) == 4:
                            low = int(low_hex, 16)
                            if 0xDC00 <= low <= 0xDFFF:
                                code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                                self.pos += 6
                    chars.append(chr(code))
                    offsets.append(esc_start)
                else:
                    chars.append(esc)
                    offsets.append(esc_start)
                    self.pos += 1
            else:
                chars.append(ch)
                offsets.append(self.pos)
                self.pos += 1
        raise ValueError("Unterminated JSON string")

    def _parse_object(self) -> list[tuple[dict[str, Any], Any]]:
        assert self.text[self.pos] == "{"
        self.pos += 1
        items: list[tuple[dict[str, Any], Any]] = []
        self._skip_ws()
        if self.pos < self.n and self.text[self.pos] == "}":
            self.pos += 1
            return items
        while True:
            self._skip_ws()
            key_tok = self._parse_string()
            self._skip_ws()
            if self.pos >= self.n or self.text[self.pos] != ":":
                raise ValueError(f"Expected ':' at offset {self.pos}")
            self.pos += 1
            val = self._parse_value()
            items.append((key_tok, val))
            self._skip_ws()
            if self.pos < self.n and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < self.n and self.text[self.pos] == "}":
                self.pos += 1
                break
            raise ValueError(f"Expected ',' or '}}' at offset {self.pos}")
        return items

    def _parse_array(self) -> list[Any]:
        assert self.text[self.pos] == "["
        self.pos += 1
        arr: list[Any] = []
        self._skip_ws()
        if self.pos < self.n and self.text[self.pos] == "]":
            self.pos += 1
            return arr
        while True:
            arr.append(self._parse_value())
            self._skip_ws()
            if self.pos < self.n and self.text[self.pos] == ",":
                self.pos += 1
                continue
            if self.pos < self.n and self.text[self.pos] == "]":
                self.pos += 1
                break
            raise ValueError(f"Expected ',' or ']' at offset {self.pos}")
        return arr

    def _parse_number(self) -> float | int:
        m = re.match(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", self.text[self.pos :])
        if not m:
            raise ValueError(f"Invalid number at offset {self.pos}")
        self.pos += len(m.group(0))
        return float(m.group(0)) if ("." in m.group(0) or "e" in m.group(0).lower()) else int(m.group(0))


def _json_node_to_plain(node: Any) -> Any:
    if isinstance(node, dict) and "__json_str__" in node:
        return node["__json_str__"]
    if isinstance(node, list):
        if node and isinstance(node[0], tuple) and len(node[0]) == 2 and isinstance(node[0][0], dict):
            return {k["__json_str__"]: _json_node_to_plain(v) for k, v in node}
        return [_json_node_to_plain(x) for x in node]
    return node


# ---------------------------------------------------------------------------
# Multiline Gettext .po / .pot state-machine parser
# ---------------------------------------------------------------------------

_PO_KEYWORD_RE = re.compile(r'^(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+"((?:\\.|[^"\\])*)"\s*$')
_PO_CONT_RE = re.compile(r'^"((?:\\.|[^"\\])*)"\s*$')
_PO_ESC_MAP = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}


def _decode_po_literal(raw_lit: str, raw_start: int) -> tuple[str, list[int]]:
    chars: list[str] = []
    offsets: list[int] = []
    i = 0
    n = len(raw_lit)
    while i < n:
        if raw_lit[i] == "\\" and i + 1 < n:
            chars.append(_PO_ESC_MAP.get(raw_lit[i + 1], raw_lit[i + 1]))
            offsets.append(raw_start + i)
            i += 2
        else:
            chars.append(raw_lit[i])
            offsets.append(raw_start + i)
            i += 1
    return "".join(chars), offsets


def _parse_po_catalog(raw: str, file_str: str, raw_index: LineIndex) -> tuple[list[TextSegment], list[Finding]]:
    segments: list[TextSegment] = []
    findings: list[Finding] = []

    entries: list[dict[str, Any]] = []
    cur: dict[str, Any] = {"fuzzy": False, "fields": {}}
    active_field: str | None = None

    offset = 0
    for line in raw.splitlines(keepends=True):
        stripped = line.strip()
        if not stripped:
            if cur["fields"]:
                entries.append(cur)
                cur = {"fuzzy": False, "fields": {}}
            active_field = None
            offset += len(line)
            continue

        if stripped.startswith("#"):
            if stripped.startswith("#,") and "fuzzy" in stripped:
                cur["fuzzy"] = True
            offset += len(line)
            continue

        km = _PO_KEYWORD_RE.match(stripped)
        if km:
            kw = km.group(1)
            if kw == "msgid" and "msgid" in cur["fields"]:
                entries.append(cur)
                cur = {"fuzzy": False, "fields": {}}
            quote_idx = line.find('"')
            lit_start = offset + quote_idx + 1
            decoded, offs = _decode_po_literal(km.group(2), lit_start)
            cur["fields"][kw] = {"parts": [decoded], "offsets": offs, "start": lit_start}
            active_field = kw
            offset += len(line)
            continue

        cm = _PO_CONT_RE.match(stripped)
        if cm and active_field and active_field in cur["fields"]:
            quote_idx = line.find('"')
            lit_start = offset + quote_idx + 1
            decoded, offs = _decode_po_literal(cm.group(1), lit_start)
            cur["fields"][active_field]["parts"].append(decoded)
            cur["fields"][active_field]["offsets"].extend(offs)
            offset += len(line)
            continue

        offset += len(line)

    if cur["fields"]:
        entries.append(cur)

    for entry in entries:
        fields = entry["fields"]
        if "msgid" not in fields:
            continue
        msgid_str = "".join(fields["msgid"]["parts"])
        if msgid_str == "":
            # Header entry
            continue
        msgctxt_str = "".join(fields["msgctxt"]["parts"]) if "msgctxt" in fields else ""
        full_key = f"{msgctxt_str}::{msgid_str}" if msgctxt_str else msgid_str
        msgid_plural = "".join(fields["msgid_plural"]["parts"]) if "msgid_plural" in fields else ""

        for fk, fdata in fields.items():
            if not fk.startswith("msgstr"):
                continue
            msgstr = "".join(fdata["parts"])
            if not msgstr:
                continue
            offs = list(fdata["offsets"])
            if offs:
                offs.append(offs[-1] + 1)
            else:
                offs = [fdata["start"], fdata["start"] + 1]
            b_line, b_col = raw_index.line_col(offs[0])

            src_for_parity = msgid_plural if (msgid_plural and fk != "msgstr[0]" and fk != "msgstr") else msgid_str
            src_ph = extract_placeholders(src_for_parity)
            tgt_ph = extract_placeholders(msgstr)
            if src_ph != tgt_ph:
                findings.append(
                    Finding(
                        file=file_str,
                        line=b_line,
                        column=b_col,
                        rule_id="PLACEHOLDER_MISMATCH",
                        confidence="CERTAIN",
                        severity="HIGH",
                        category="catalog_integrity",
                        found=", ".join(tgt_ph) or "<none>",
                        suggestion=", ".join(src_ph) or "<none>",
                        rationale="Gettext msgstr placeholders do not match msgid placeholders.",
                    )
                )

            segments.append(
                TextSegment(
                    file=file_str,
                    text=msgstr,
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    key=full_key if fk == "msgstr" else f"{full_key}[{fk}]",
                    source_text=src_for_parity,
                    raw_offsets=offs,
                    raw_line_index=raw_index,
                )
            )

    return segments, findings


# ---------------------------------------------------------------------------
# Lightweight YAML i18n extractor (.yaml / .yml)
# ---------------------------------------------------------------------------

_YAML_KV_RE = re.compile(r"^(?P<indent>\s*)(?P<key>[A-Za-z0-9_.-]+|\"[^\"]+\"|'[^']+')\s*:\s*(?P<val>.*)$")


def _extract_yaml_segments(raw: str, file_str: str, raw_index: LineIndex) -> tuple[list[TextSegment], str]:
    segments: list[TextSegment] = []
    inferred_locale = ""
    key_stack: list[tuple[int, str]] = []
    offset = 0

    for line in raw.splitlines(keepends=True):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped == "---":
            offset += len(line)
            continue
        m = _YAML_KV_RE.match(line.rstrip("\r\n"))
        if not m:
            offset += len(line)
            continue
        indent = len(m.group("indent").expandtabs(2))
        key = m.group("key").strip("\"'")
        while key_stack and key_stack[-1][0] >= indent:
            key_stack.pop()
        key_stack.append((indent, key))
        if len(key_stack) == 1 and re.match(r"^(?:zh|yue|cmn)(?:[-_][A-Za-z]+){0,2}$", key, re.IGNORECASE):
            inferred_locale = key

        val_raw = m.group("val").strip()
        if not val_raw or val_raw in {"|", ">", "|-", ">-"} or val_raw.startswith("#"):
            offset += len(line)
            continue

        if val_raw.startswith('"') and val_raw.endswith('"') and len(val_raw) >= 2:
            val_pos_in_line = line.find('"', m.start("val")) + 1
            val_text = val_raw[1:-1].replace('\\"', '"').replace("\\n", "\n")
        elif val_raw.startswith("'") and val_raw.endswith("'") and len(val_raw) >= 2:
            val_pos_in_line = line.find("'", m.start("val")) + 1
            val_text = val_raw[1:-1].replace("''", "'")
        else:
            # Strip trailing inline comment
            val_clean = re.sub(r"\s+#.*$", "", val_raw)
            if val_clean.lower() in {"true", "false", "null", "~"} or re.match(r"^-?\d+(?:\.\d+)?$", val_clean):
                offset += len(line)
                continue
            val_pos_in_line = m.start("val")
            val_text = val_clean

        abs_val_start = offset + val_pos_in_line
        b_line, b_col = raw_index.line_col(abs_val_start)
        dotted_key = ".".join(k for _, k in key_stack)
        segments.append(
            TextSegment(
                file=file_str,
                text=val_text,
                base_line=b_line,
                base_col=b_col,
                is_catalog=True,
                key=dotted_key,
            )
        )
        offset += len(line)

    return segments, inferred_locale


# ---------------------------------------------------------------------------
# Main multi-format extractor
# ---------------------------------------------------------------------------

def extract_segments_from_text(
    raw: str,
    file_str: str,
    ext: str,
    *,
    text_col: str | None = None,
    source_col: str | None = None,
    id_col: str | None = None,
) -> tuple[list[TextSegment], str, list[Finding]]:
    """Extract line-accurate TextSegments, detected locale hint, and structural Findings."""
    ext = ext.lower()
    detected_locale = ""
    extra_findings: list[Finding] = []
    raw_index = LineIndex(raw, 1, 1)

    # 1. XML-family catalogs (.xml, .xtb, .xmb, .xliff, .xlf, .stringsdict)
    if ext in {".xml", ".xtb", ".xmb", ".xliff", ".xlf", ".stringsdict"}:
        segments: list[TextSegment] = []
        try:
            ET.fromstring(raw)
        except ET.ParseError as exc:
            patched = re.sub(
                r"<(resources|translationbundle|messagebundle|xliff)\b",
                r'<\1 xmlns:xliff="urn:oasis:names:tc:xliff:document:1.2" xmlns:tools="http://schemas.android.com/tools"',
                raw,
                count=1,
            )
            try:
                ET.fromstring(patched)
            except ET.ParseError:
                line, col = getattr(exc, "position", (1, 1))
                extra_findings.append(
                    Finding(
                        file=file_str,
                        line=line,
                        column=col,
                        rule_id="CATALOG_XML_PARSE_ERROR",
                        confidence="CERTAIN",
                        severity="HIGH",
                        category="catalog_integrity",
                        found="<malformed XML>",
                        suggestion="Fix XML well-formedness in catalog",
                        rationale=f"XML parser error: {exc}",
                    )
                )
                return segments, detected_locale, extra_findings

        # Mask XML comments <!-- ... --> preserving exact byte/char offsets & newlines
        masked_xml = re.sub(
            r"<!--.*?-->",
            lambda m: _blank_preserving_newlines(m.group(0)),
            raw,
            flags=re.DOTALL,
        )

        lang_attr = re.search(r'<(?:translationbundle|xliff|file)\b[^>]*?\b(?:target-language|lang)\s*=\s*"([^"]+)"', masked_xml)
        if lang_attr:
            detected_locale = lang_attr.group(1)

        if ext == ".stringsdict":
            pair_re = re.compile(
                r"<key>\s*(?P<k>[^<]+?)\s*</key>\s*<string>(?P<body>.*?)</string>",
                re.DOTALL,
            )
            skip_keys = {"NSStringFormatSpecTypeKey", "NSStringFormatValueTypeKey"}
            for m in pair_re.finditer(masked_xml):
                k = m.group("k").strip()
                if k in skip_keys:
                    continue
                body_raw = m.group("body")
                body_start = m.start("body")
                decoded, offs = _unescape_xml_with_offsets(body_raw, body_start)
                b_line, b_col = raw_index.line_col(body_start)
                segments.append(
                    TextSegment(
                        file=file_str,
                        text=decoded,
                        base_line=b_line,
                        base_col=b_col,
                        is_catalog=True,
                        key=k,
                        raw_offsets=offs,
                        raw_line_index=raw_index,
                    )
                )
            return segments, detected_locale, extra_findings

        is_android = "<resources" in masked_xml
        tag_re = re.compile(
            r"<(?P<tag>(?:[\w-]+:)?(?:string|item|translation|msg|target))\b(?P<attrs>[^>]*)>(?P<body>.*?)</(?P=tag)>",
            re.DOTALL,
        )
        for m in tag_re.finditer(masked_xml):
            attrs = m.group("attrs")
            if re.search(r'\btranslatable\s*=\s*"false"', attrs):
                continue
            body_raw = m.group("body")
            body_start = m.start("body")

            # Detect double-escaped entities (&amp;copy;, &amp;nbsp;, etc.) before unescaping
            for dm in DOUBLE_ESCAPED_ENTITY_RE.finditer(body_raw):
                d_line, d_col = raw_index.line_col(body_start + dm.start())
                unesc = dm.group(0).replace("&amp;", "&", 1)
                extra_findings.append(
                    Finding(
                        file=file_str,
                        line=d_line,
                        column=d_col,
                        rule_id="DOUBLE_ESCAPED_ENTITY",
                        confidence="CERTAIN",
                        severity="HIGH",
                        category="catalog_integrity",
                        found=dm.group(0),
                        suggestion=unesc,
                        rationale="Double-escaped XML/HTML entity renders literal '&...;' text in UI.",
                    )
                )

            decoded, offs = _unescape_xml_with_offsets(body_raw, body_start)
            b_line, b_col = raw_index.line_col(body_start)
            key_match = re.search(r'\b(?:name|id)\s*=\s*"([^"]+)"', attrs)
            formatted_false = bool(re.search(r'\bformatted\s*=\s*"false"', attrs))
            segments.append(
                TextSegment(
                    file=file_str,
                    text=decoded,
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    key=key_match.group(1) if key_match else "",
                    raw_offsets=offs,
                    raw_line_index=raw_index,
                    is_android_xml=(is_android and not formatted_false),
                )
            )

        if ext in {".xliff", ".xlf"}:
            unit_re = re.compile(r"<trans-unit\b(?P<uattrs>[^>]*)>(?P<unit>.*?)</trans-unit>", re.DOTALL)
            src_re = re.compile(r"<source\b[^>]*>(.*?)</source>", re.DOTALL)
            tgt_re = re.compile(r"<target\b[^>]*>(.*?)</target>", re.DOTALL)
            src_by_offset: dict[int, tuple[str, str]] = {}
            for um in unit_re.finditer(masked_xml):
                uid_m = re.search(r'\bid\s*=\s*"([^"]+)"', um.group("uattrs"))
                uid = uid_m.group(1) if uid_m else ""
                sm = src_re.search(um.group("unit"))
                tm = tgt_re.search(um.group("unit"))
                if sm and tm:
                    s_dec, _ = _unescape_xml_with_offsets(sm.group(1), 0)
                    t_dec, _ = _unescape_xml_with_offsets(tm.group(1), 0)
                    t_offset = um.start("unit") + tm.start(1)
                    src_by_offset[t_offset] = (uid, s_dec)
                    src_ph = extract_placeholders(s_dec)
                    tgt_ph = extract_placeholders(t_dec)
                    if src_ph != tgt_ph:
                        t_line, t_col = raw_index.line_col(t_offset)
                        extra_findings.append(
                            Finding(
                                file=file_str,
                                line=t_line,
                                column=t_col,
                                rule_id="PLACEHOLDER_MISMATCH",
                                confidence="CERTAIN",
                                severity="HIGH",
                                category="catalog_integrity",
                                found=", ".join(tgt_ph) or "<none>",
                                suggestion=", ".join(src_ph) or "<none>",
                                rationale="Target string placeholders do not match source string placeholders.",
                            )
                        )
            for seg in segments:
                if seg.raw_offsets and seg.raw_offsets[0] in src_by_offset:
                    uid, s_dec = src_by_offset[seg.raw_offsets[0]]
                    if uid and not seg.key:
                        seg.key = uid
                    seg.source_text = s_dec

        return segments, detected_locale, extra_findings

    # 2. JSON-family catalogs (.arb, .json, .xcstrings)
    if ext in {".arb", ".json", ".xcstrings"}:
        try:
            ast = _JsonPosParser(raw).parse()
        except ValueError as exc:
            extra_findings.append(
                Finding(
                    file=file_str,
                    line=1,
                    column=1,
                    rule_id="CATALOG_JSON_PARSE_ERROR",
                    confidence="CERTAIN",
                    severity="HIGH",
                    category="catalog_integrity",
                    found="<malformed JSON>",
                    suggestion="Fix JSON syntax in catalog",
                    rationale=str(exc),
                )
            )
            return [], detected_locale, extra_findings

        segments = []

        if ext == ".xcstrings" and isinstance(ast, list):
            top = {k["__json_str__"]: v for k, v in ast}
            strings_node = top.get("strings", [])
            if isinstance(strings_node, list):
                for key_tok, entry_node in strings_node:
                    src_key = key_tok["__json_str__"]
                    if not isinstance(entry_node, list):
                        continue
                    entry_map = {k["__json_str__"]: v for k, v in entry_node}
                    locs_node = entry_map.get("localizations", [])
                    if not isinstance(locs_node, list):
                        continue
                    for lang_tok, lang_node in locs_node:
                        lang_tag = lang_tok["__json_str__"]
                        if not re.match(r"^(?:zh|yue|cmn)\b", lang_tag, re.IGNORECASE):
                            continue
                        if not detected_locale:
                            detected_locale = lang_tag

                        def _collect_string_units(node: Any, path_suffix: str = "") -> None:
                            if isinstance(node, list) and node and isinstance(node[0], tuple):
                                m_obj = {k["__json_str__"]: v for k, v in node}
                                if "stringUnit" in m_obj and isinstance(m_obj["stringUnit"], list):
                                    su = {k["__json_str__"]: v for k, v in m_obj["stringUnit"]}
                                    val_tok = su.get("value")
                                    if isinstance(val_tok, dict) and "__json_str__" in val_tok:
                                        b_line, b_col = raw_index.line_col(val_tok["start"])
                                        segments.append(
                                            TextSegment(
                                                file=file_str,
                                                text=val_tok["__json_str__"],
                                                base_line=b_line,
                                                base_col=b_col,
                                                is_catalog=True,
                                                key=f"{src_key}{path_suffix}",
                                                source_text=src_key,
                                                raw_offsets=val_tok["offsets"],
                                                raw_line_index=raw_index,
                                            )
                                        )
                                for sub_k, sub_v in node:
                                    sk = sub_k["__json_str__"]
                                    if sk != "stringUnit":
                                        _collect_string_units(sub_v, f"{path_suffix}.{sk}")

                        _collect_string_units(lang_node)
            return segments, detected_locale, extra_findings

        # .arb or nested i18n .json
        def _walk_json(node: Any, prefix: str = "") -> None:
            nonlocal detected_locale
            if isinstance(node, list) and (not node or isinstance(node[0], tuple)):
                for key_tok, val_node in node:
                    key = key_tok["__json_str__"]
                    if key == "@@locale" and isinstance(val_node, dict) and "__json_str__" in val_node:
                        detected_locale = val_node["__json_str__"]
                        continue
                    if key.startswith("@"):
                        # Skip @meta / @@header subtrees completely
                        continue
                    full_key = f"{prefix}.{key}" if prefix else key
                    if isinstance(val_node, dict) and "__json_str__" in val_node:
                        b_line, b_col = raw_index.line_col(val_node["start"])
                        segments.append(
                            TextSegment(
                                file=file_str,
                                text=val_node["__json_str__"],
                                base_line=b_line,
                                base_col=b_col,
                                is_catalog=True,
                                key=full_key,
                                raw_offsets=val_node["offsets"],
                                raw_line_index=raw_index,
                            )
                        )
                    else:
                        _walk_json(val_node, full_key)

        _walk_json(ast)
        return segments, detected_locale, extra_findings

    # 3. Gettext .po / .pot
    if ext in {".po", ".pot"}:
        segs, po_findings = _parse_po_catalog(raw, file_str, raw_index)
        lang_hdr = re.search(r'"Language:\s*([A-Za-z0-9_-]+)\\n"', raw)
        if lang_hdr:
            detected_locale = lang_hdr.group(1)
        return segs, detected_locale, po_findings

    # 4. Apple .strings
    if ext == ".strings":
        segments = []
        cleaned = re.sub(
            r"/\*.*?\*/|//[^\n]*",
            lambda m: _blank_preserving_newlines(m.group(0)),
            raw,
            flags=re.DOTALL,
        )
        str_re = re.compile(r'"(?P<key>(?:\\.|[^"\\])*)"\s*=\s*"(?P<val>(?:\\.|[^"\\])*)"\s*;')
        for m in str_re.finditer(cleaned):
            val_start = m.start("val")
            decoded, offs = _decode_po_literal(m.group("val"), val_start)
            if offs:
                offs.append(offs[-1] + 1)
            else:
                offs = [val_start, val_start + 1]
            b_line, b_col = raw_index.line_col(val_start)
            segments.append(
                TextSegment(
                    file=file_str,
                    text=decoded,
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    key=m.group("key"),
                    raw_offsets=offs,
                    raw_line_index=raw_index,
                )
            )
        return segments, detected_locale, extra_findings

    # 5. YAML i18n bundles (.yaml / .yml)
    if ext in {".yaml", ".yml"}:
        segs, y_loc = _extract_yaml_segments(raw, file_str, raw_index)
        return segs, y_loc, extra_findings

    # 6. Delimited CSV / TSV translation tables (.csv / .tsv)
    if ext in {".csv", ".tsv"}:
        delim = "\t" if ext == ".tsv" else ","
        reader = csv.reader(io.StringIO(raw), delimiter=delim)
        rows = list(reader)
        if not rows:
            return [], detected_locale, extra_findings

        header = [h.strip() for h in rows[0]]

        def _resolve_col(spec: str | None, fallbacks: tuple[str, ...]) -> int | None:
            if spec is not None:
                if spec.isdigit():
                    idx = int(spec)
                    return idx if idx < len(header) else None
                for i, h in enumerate(header):
                    if h.lower() == spec.lower():
                        return i
                return None
            for fb in fallbacks:
                for i, h in enumerate(header):
                    if h.lower() == fb:
                        return i
            return None

        t_idx = _resolve_col(text_col, ("target", "translation", "text", "zh", "value", "msgstr"))
        s_idx = _resolve_col(source_col, ("source", "en", "english", "msgid"))
        k_idx = _resolve_col(id_col, ("id", "key", "string_id", "name"))
        start_row = 1
        if t_idx is None:
            t_idx = 1 if len(header) > 1 else 0
            start_row = 0

        segments = []
        for r_i in range(start_row, len(rows)):
            row = rows[r_i]
            if t_idx >= len(row):
                continue
            val = row[t_idx]
            if not val:
                continue
            src_val = row[s_idx] if (s_idx is not None and s_idx < len(row)) else ""
            key_val = row[k_idx] if (k_idx is not None and k_idx < len(row)) else f"row_{r_i + 1}"
            segments.append(
                TextSegment(
                    file=file_str,
                    text=val,
                    base_line=r_i + 1,
                    base_col=1,
                    is_catalog=True,
                    key=key_val,
                    source_text=src_val,
                )
            )
        return segments, detected_locale, extra_findings

    # 7. Subtitles (.srt / .vtt)
    if ext in {".srt", ".vtt"}:
        segments = []
        lines = raw.splitlines()
        in_note = False
        for idx, line in enumerate(lines, start=1):
            s = line.strip()
            if not s:
                in_note = False
                continue
            if s.startswith("WEBVTT") or s.startswith("KIND:") or s.startswith("LANGUAGE:"):
                if s.upper().startswith("LANGUAGE:"):
                    detected_locale = s.split(":", 1)[1].strip()
                continue
            if s.startswith("NOTE"):
                in_note = True
                continue
            if in_note or s.isdigit() or "-->" in s:
                continue
            segments.append(
                TextSegment(
                    file=file_str,
                    text=line,
                    base_line=idx,
                    base_col=1,
                    is_catalog=False,
                )
            )
        return segments, detected_locale, extra_findings

    # 8. HTML documents (.html / .htm)
    if ext in {".html", ".htm"}:
        lang_m = re.search(r"<html\b[^>]*?\blang\s*=\s*['\"]([^'\"]+)['\"]", raw, re.IGNORECASE)
        if lang_m:
            detected_locale = lang_m.group(1)
        masked = re.sub(
            r"<!--.*?-->|<(script|style|code|pre)\b[^>]*>.*?</\1>",
            lambda m: _blank_preserving_newlines(m.group(0)),
            raw,
            flags=re.DOTALL | re.IGNORECASE,
        )
        segments = []
        # Extract translatable attributes first (alt, title, placeholder, aria-label)
        attr_re = re.compile(r"\b(?:alt|title|placeholder|aria-label)\s*=\s*\"([^\"]+)\"", re.IGNORECASE)
        for am in attr_re.finditer(masked):
            decoded, offs = _unescape_xml_with_offsets(am.group(1), am.start(1))
            b_line, b_col = raw_index.line_col(am.start(1))
            segments.append(
                TextSegment(
                    file=file_str,
                    text=decoded,
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    raw_offsets=offs,
                    raw_line_index=raw_index,
                )
            )
        # Replace remaining tags with spaces to audit visible text in place
        visible = re.sub(r"<[^>]+>", lambda m: _blank_preserving_newlines(m.group(0)), masked)
        segments.append(
            TextSegment(
                file=file_str,
                text=visible,
                base_line=1,
                base_col=1,
                is_catalog=False,
            )
        )
        return segments, detected_locale, extra_findings

    # 9. Default: Markdown / plain prose
    return [
        TextSegment(
            file=file_str,
            text=raw,
            base_line=1,
            base_col=1,
            is_catalog=False,
        )
    ], detected_locale, extra_findings


def extract_segments_from_file(
    path: Path,
    *,
    text_col: str | None = None,
    source_col: str | None = None,
    id_col: str | None = None,
) -> tuple[list[TextSegment], str, list[Finding]]:
    raw = path.read_text(encoding="utf-8")
    return extract_segments_from_text(
        raw,
        str(path),
        path.suffix.lower(),
        text_col=text_col,
        source_col=source_col,
        id_col=id_col,
    )


def extract_keyed_catalog(
    path: Path,
    *,
    text_col: str | None = None,
    source_col: str | None = None,
    id_col: str | None = None,
) -> tuple[dict[str, TextSegment], str, list[Finding]]:
    """Return {key: TextSegment} mapping for bilingual source-to-target auditing."""
    segs, loc, extra = extract_segments_from_file(
        path, text_col=text_col, source_col=source_col, id_col=id_col
    )
    keyed: dict[str, TextSegment] = {}
    for idx, seg in enumerate(segs):
        k = seg.key or f"__item_{idx}__"
        keyed[k] = seg
    return keyed, loc, extra
