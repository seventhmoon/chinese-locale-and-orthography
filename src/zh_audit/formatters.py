"""Output formatters: human-readable text, JSON, GitHub Actions annotations, and SARIF 2.1.0."""

from __future__ import annotations

from dataclasses import asdict
import json
from typing import Any

from . import __version__
from .models import Finding
from .shards import Shards

REPO_URL = "https://github.com/seventhmoon/chinese-locale-and-orthography"


def _build_sarif_rules(findings: list[Finding], shards: Shards | None) -> list[dict[str, Any]]:
    authorities = shards.sources.get("authorities", {}) if shards is not None else {}
    seen: dict[str, dict[str, Any]] = {}
    for f in findings:
        if f.rule_id in seen:
            continue
        auth_meta = authorities.get(f.authority, {})
        help_uri = auth_meta.get("url") or REPO_URL
        auth_title = auth_meta.get("name", "")
        desc = f"{f.rationale}"
        if auth_title:
            desc = f"{desc} [Authority: {auth_title}]"
        seen[f.rule_id] = {
            "id": f.rule_id,
            "shortDescription": {"text": f"[{f.category}] {f.rule_id}"},
            "fullDescription": {"text": desc},
            "helpUri": help_uri,
            "defaultConfiguration": {
                "level": "error" if f.confidence == "CERTAIN" else "warning"
            },
            "properties": {
                "tags": [t for t in ("i18n", "l10n", "chinese", f.category, f.authority) if t],
                "precision": "very-high" if f.confidence == "CERTAIN" else "medium",
            },
        }
    return list(seen.values())


def format_findings(findings: list[Finding], fmt: str, shards: Shards | None = None) -> str:
    if fmt == "json":
        certain = [asdict(f) for f in findings if f.confidence == "CERTAIN"]
        advisory = [asdict(f) for f in findings if f.confidence != "CERTAIN"]
        return json.dumps(
            {
                "summary": {
                    "total": len(findings),
                    "certain": len(certain),
                    "context_dependent": len(advisory),
                },
                "certain_defects": certain,
                "context_dependent_advisories": advisory,
            },
            ensure_ascii=False,
            indent=2,
        )

    if fmt == "github":
        lines: list[str] = []
        for f in findings:
            level = "error" if f.confidence == "CERTAIN" else "warning"
            msg = f"[{f.rule_id}] {f.found} -> {f.suggestion} ({f.rationale})"
            lines.append(
                f"::{level} file={f.file},line={f.line},col={f.column},"
                f"endLine={f.end_line},endColumn={f.end_column}::{msg}"
            )
        return "\n".join(lines)

    if fmt == "sarif":
        sarif = {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "zh-audit",
                            "version": __version__,
                            "informationUri": REPO_URL,
                            "rules": _build_sarif_rules(findings, shards),
                        }
                    },
                    "results": [
                        {
                            "ruleId": f.rule_id,
                            "level": "error" if f.confidence == "CERTAIN" else "warning",
                            "message": {
                                "text": f"{f.found} -> {f.suggestion}: {f.rationale}"
                            },
                            "locations": [
                                {
                                    "physicalLocation": {
                                        "artifactLocation": {"uri": f.file},
                                        "region": {
                                            "startLine": f.line,
                                            "startColumn": f.column,
                                            "endLine": f.end_line,
                                            "endColumn": f.end_column,
                                        },
                                    }
                                }
                            ],
                        }
                        for f in findings
                    ],
                }
            ],
        }
        return json.dumps(sarif, ensure_ascii=False, indent=2)

    if not findings:
        return "No Chinese locale or orthography issues found."

    lines = []
    certain = [f for f in findings if f.confidence == "CERTAIN"]
    advisory = [f for f in findings if f.confidence != "CERTAIN"]
    if certain:
        lines.append(f"=== CERTAIN DEFECTS ({len(certain)}) ===")
        for f in certain:
            loc = f"{f.file}:{f.line}:{f.column}"
            prof_tag = f" [{f.profile}/{f.standard}]" if f.profile else ""
            lines.append(f"- {loc}{prof_tag} [{f.rule_id}] {f.found!r} -> {f.suggestion!r}: {f.rationale}")
    if advisory:
        if lines:
            lines.append("")
        lines.append(f"=== CONTEXT_DEPENDENT ADVISORIES ({len(advisory)}) ===")
        for f in advisory:
            loc = f"{f.file}:{f.line}:{f.column}"
            prof_tag = f" [{f.profile}/{f.standard}]" if f.profile else ""
            lines.append(f"- {loc}{prof_tag} [{f.rule_id}] {f.found!r} -> {f.suggestion!r}: {f.rationale}")
    return "\n".join(lines)
