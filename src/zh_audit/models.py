"""Core data models, O(log N) line index, interval claimer, and style-config overlay."""

from __future__ import annotations

import bisect
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any


@dataclass
class Finding:
    file: str
    line: int
    column: int
    rule_id: str
    confidence: str  # "CERTAIN" | "CONTEXT_DEPENDENT"
    severity: str    # "HIGH" | "MEDIUM" | "LOW"
    category: str
    found: str
    suggestion: str
    rationale: str
    profile: str = ""
    register: str = ""
    standard: str = ""
    end_line: int = 0
    end_column: int = 0
    authority: str = ""

    def __post_init__(self) -> None:
        if self.end_line <= 0:
            self.end_line = self.line
        if self.end_column <= 0:
            self.end_column = self.column + max(len(self.found), 1)


@dataclass
class TextSegment:
    file: str
    text: str
    base_line: int
    base_col: int
    is_catalog: bool
    key: str = ""
    source_text: str = ""
    # Optional character-offset mapping from decoded `text` index -> raw file offset,
    # coupled with a raw-file LineIndex for exact line:column after unescaping XML/JSON.
    raw_offsets: list[int] | None = None
    raw_line_index: LineIndex | None = None
    is_android_xml: bool = False


class LineIndex:
    """Precomputed newline offset table supporting O(log L) offset -> (line, col)."""

    def __init__(self, text: str, base_line: int = 1, base_col: int = 1) -> None:
        self.base_line = base_line
        self.base_col = base_col
        self._nl_positions: list[int] = [
            idx for idx, ch in enumerate(text) if ch == "\n"
        ]
        self._text_len = len(text)

    def line_col(self, offset: int) -> tuple[int, int]:
        if offset < 0:
            offset = 0
        elif offset > self._text_len:
            offset = self._text_len
        line_delta = bisect.bisect_right(self._nl_positions, offset - 1) if offset > 0 else 0
        if line_delta == 0:
            return self.base_line, self.base_col + offset
        prev_nl = self._nl_positions[line_delta - 1]
        return self.base_line + line_delta, offset - prev_nl


def segment_span_location(seg: TextSegment, start: int, end: int, seg_index: LineIndex) -> tuple[int, int, int, int]:
    """Compute (start_line, start_col, end_line, end_col) for [start, end) in a segment."""
    if seg.raw_offsets is not None and seg.raw_line_index is not None and seg.raw_offsets:
        max_i = len(seg.raw_offsets) - 1
        raw_start = seg.raw_offsets[min(max(start, 0), max_i)]
        if end <= 0:
            raw_end = raw_start + 1
        elif end <= max_i:
            raw_end = seg.raw_offsets[end]
        else:
            raw_end = seg.raw_offsets[max_i] + (end - max_i)
        s_line, s_col = seg.raw_line_index.line_col(raw_start)
        e_line, e_col = seg.raw_line_index.line_col(raw_end)
        return s_line, s_col, e_line, e_col

    s_line, s_col = seg_index.line_col(start)
    e_line, e_col = seg_index.line_col(end)
    return s_line, s_col, e_line, e_col


@dataclass
class StyleOverlay:
    """User-supplied --style-config overlay overriding confidence/disabling rules."""

    category_overrides: dict[str, str] = field(default_factory=dict)
    disabled_rules: set[str] = field(default_factory=set)
    custom_forbidden: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_path(cls, path: str | Path | None) -> StyleOverlay:
        if not path:
            return cls()
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        cat_ov = {
            str(k): str(v).upper()
            for k, v in raw.get("category_overrides", {}).items()
        }
        disabled = {str(r) for r in raw.get("disabled_rules", [])}
        custom = list(raw.get("custom_forbidden", []))
        return cls(
            category_overrides=cat_ov,
            disabled_rules=disabled,
            custom_forbidden=custom,
        )


def sort_findings(findings: list[Finding]) -> list[Finding]:
    conf_rank = {"CERTAIN": 0, "CONTEXT_DEPENDENT": 1}
    sev_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    return sorted(
        findings,
        key=lambda f: (
            conf_rank.get(f.confidence, 9),
            sev_rank.get(f.severity, 9),
            f.file,
            f.line,
            f.column,
        ),
    )
