"""Command-line interface for zh-audit / scripts/zh_audit_cli.py."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .bilingual import detect_mechanical_s2t, run_bilingual_audit
from .catalog import extract_segments_from_file, extract_segments_from_text
from .code_audit import audit_code_text
from .formatters import format_findings
from .localize import localize_text, translate_terms
from .models import Finding, StyleOverlay, TextSegment, sort_findings
from .romanize import validate_jyutping_text, validate_pinyin_text
from .shards import CATALOG_EXTENSIONS, Shards, normalize_standard, resolve_profile
from .text_engine import audit_segment


def _resolve_style_mode(raw: str, std: str) -> str:
    val = raw.strip().lower()
    if val == "auto":
        return "ui" if std == "ui" else "clreq"
    if val in {"ui", "commercial", "platform-ui"}:
        return "ui"
    if val == "clreq":
        return "clreq"
    raise ValueError(f"Unsupported --style-mode value: {raw!r}")


def _resolve_cantonese_mode(raw: str, std: str) -> str:
    val = raw.strip().lower()
    if val == "auto":
        return "ui-yue" if std == "ui" else "lshk"
    if val in {"ui-yue", "commercial-yue", "conventional"}:
        return "ui-yue"
    if val == "lshk":
        return "lshk"
    raise ValueError(f"Unsupported --cantonese-mode value: {raw!r}")


def _has_piped_stdin() -> bool:
    try:
        return not sys.stdin.isatty()
    except Exception:
        return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zh-audit",
        description="Chinese & Cantonese 4-axis locale, orthography, and UI localization toolkit.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. profiles
    p_prof = sub.add_parser("profiles", help="List supported 4-axis BCP-47 profiles and aliases.")
    p_prof.add_argument("--json", action="store_true", help="Emit JSON output.")

    # 2. text-audit
    p_text = sub.add_parser("text-audit", help="Audit Chinese/Cantonese prose or UI string catalogs.")
    p_text.add_argument(
        "paths",
        nargs="*",
        help="Files to audit (.md, .xml, .xliff, .xtb, .xmb, .arb, .json, .xcstrings, .po, .strings, .stringsdict, .yaml, .csv, .tsv, .srt, .vtt, .html), or '-' for stdin.",
    )
    p_text.add_argument("--text", help="Inline text snippet to audit.")
    p_text.add_argument("--stdin-ext", default=".txt", help="Virtual extension when reading '-' / stdin (default: .txt).")
    p_text.add_argument("--profile", default="auto", help="Target BCP-47 profile or 'auto' (default: auto).")
    p_text.add_argument(
        "--register",
        default="auto",
        choices=["auto", "formal_swc", "colloquial_yue"],
        help="Written register override (default: auto from profile).",
    )
    p_text.add_argument(
        "--standard",
        default="auto",
        metavar="{auto,ui,commercial,official,educational}",
        help="Normative standard ('ui'/'commercial' vs. 'official'/'educational', default: auto).",
    )
    p_text.add_argument(
        "--style-mode",
        default="auto",
        metavar="{auto,ui,clreq}",
        help="Optional punctuation/ellipsis override independent of --standard.",
    )
    p_text.add_argument(
        "--cantonese-mode",
        default="auto",
        metavar="{auto,lshk,ui-yue}",
        help="Optional Cantonese orthography mode override independent of --standard.",
    )
    p_text.add_argument("--style-config", help="Optional JSON house-style overlay overriding category confidence or adding custom terms.")
    p_text.add_argument("--text-col", help="Target text column name or 0-based index for .csv/.tsv catalogs.")
    p_text.add_argument("--source-col", help="Source English column name or 0-based index for .csv/.tsv catalogs.")
    p_text.add_argument("--id-col", help="Key/ID column name or 0-based index for .csv/.tsv catalogs.")
    p_text.add_argument("--format", default="text", choices=["text", "json", "github", "sarif"])
    p_text.add_argument("--json", action="store_true", help="Shorthand for --format json.")
    p_text.add_argument("--check", action="store_true", help="Exit 1 when CERTAIN defects are found.")
    p_text.add_argument("--include-code-fences", action="store_true", help="Audit inside Markdown fenced code blocks.")
    p_text.add_argument("--use-opencc", action="store_true", help="Run optional OpenCC character check if installed.")

    # 3. code-audit
    p_code = sub.add_parser("code-audit", help="Audit source code, markup, CSS, English catalogs, or unified diffs.")
    p_code.add_argument("paths", nargs="*", help="Source files, unified .diff/.patch files, or '-' for stdin.")
    p_code.add_argument("--text", help="Inline code or diff snippet.")
    p_code.add_argument("--diff-only", action="store_true", help="Parse inputs as unified diffs and scan added '+' lines only.")
    p_code.add_argument("--format", default="text", choices=["text", "json", "github", "sarif"])
    p_code.add_argument("--json", action="store_true", help="Shorthand for --format json.")
    p_code.add_argument("--check", action="store_true", help="Exit 1 when CERTAIN defects are found.")

    # 4. localize
    p_loc = sub.add_parser("localize", help="Localize Chinese copy across regional BCP-47 profiles.")
    p_loc.add_argument("paths", nargs="*", help="Optional input text file(s) or '-' for stdin if --text is omitted.")
    p_loc.add_argument("--text", help="Source Chinese text to localize.")
    p_loc.add_argument("--to", required=True, help="Comma-separated target BCP-47 profiles.")
    p_loc.add_argument(
        "--standard",
        default="auto",
        metavar="{auto,ui,commercial,official,educational}",
        help="Normative standard ('ui'/'commercial' vs. 'official'/'educational').",
    )
    p_loc.add_argument("--use-opencc", action="store_true", help="Use OpenCC character pass when installed.")
    p_loc.add_argument(
        "--opencc-phrases",
        action="store_true",
        help="Prefer OpenCC regional phrase configs (s2hkp/s2twp/hk2sp) with automatic fallback to character configs.",
    )
    p_loc.add_argument("--json", action="store_true", help="Emit JSON output.")

    # 5. translate-term
    p_term = sub.add_parser("translate-term", help="Look up official statutory, org, toponym, and technical terms.")
    p_term.add_argument("terms", nargs="+", help="One or more English or Chinese terms to look up.")
    p_term.add_argument(
        "--standard",
        default="official",
        metavar="{ui,commercial,official,educational}",
        help="Normative standard for standard-sensitive variants.",
    )
    p_term.add_argument("--json", action="store_true", help="Emit JSON output.")

    # 6. bilingual-audit
    p_bi = sub.add_parser(
        "bilingual-audit",
        help="Audit paired source (English) and target (Chinese/Cantonese) localization catalogs.",
    )
    p_bi.add_argument("--source", help="Source catalog path (optional for self-contained .xliff/.po/.xcstrings/.csv).")
    p_bi.add_argument("--target", required=True, help="Target Chinese/Cantonese catalog path.")
    p_bi.add_argument("--profile", default="auto", help="Target BCP-47 profile or 'auto' (default: auto).")
    p_bi.add_argument("--register", default="auto", choices=["auto", "formal_swc", "colloquial_yue"])
    p_bi.add_argument(
        "--standard",
        default="ui",
        metavar="{auto,ui,commercial,official,educational}",
        help="Normative standard (default: ui).",
    )
    p_bi.add_argument("--style-mode", default="auto", metavar="{auto,ui,clreq}")
    p_bi.add_argument("--cantonese-mode", default="auto", metavar="{auto,lshk,ui-yue}")
    p_bi.add_argument("--style-config", help="Optional JSON house-style overlay.")
    p_bi.add_argument("--char-limit", type=int, help="Optional maximum visible character length for target strings.")
    p_bi.add_argument("--text-col", help="Target text column name or 0-based index for .csv/.tsv.")
    p_bi.add_argument("--source-col", help="Source text column name or 0-based index for .csv/.tsv.")
    p_bi.add_argument("--id-col", help="Key/ID column name or 0-based index for .csv/.tsv.")
    p_bi.add_argument("--format", default="text", choices=["text", "json", "github", "sarif"])
    p_bi.add_argument("--json", action="store_true", help="Shorthand for --format json.")
    p_bi.add_argument("--check", action="store_true", help="Exit 1 when CERTAIN defects are found.")

    # 7. romanize-audit
    p_rom = sub.add_parser(
        "romanize-audit",
        help="Validate LSHK Jyutping or GB/T 16159-2012 Hanyu Pinyin romanization.",
    )
    p_rom.add_argument("paths", nargs="*", help="Files containing romanized text, or '-' for stdin.")
    p_rom.add_argument("--text", help="Inline romanization string to validate.")
    p_rom.add_argument(
        "--system",
        required=True,
        choices=["jyutping", "pinyin"],
        help="Romanization scheme to validate ('jyutping' = LSHK, 'pinyin' = GB/T 16159-2012).",
    )
    p_rom.add_argument("--format", default="text", choices=["text", "json", "github", "sarif"])
    p_rom.add_argument("--json", action="store_true", help="Shorthand for --format json.")
    p_rom.add_argument("--check", action="store_true", help="Exit 1 when CERTAIN defects are found.")

    # 8. s2t-check
    p_s2t = sub.add_parser(
        "s2t-check",
        help="Detect whether a Traditional Chinese document is a mechanical S2T conversion of a Simplified document.",
    )
    p_s2t.add_argument("hans_file", help="Reference Simplified Chinese file.")
    p_s2t.add_argument("hant_file", help="Candidate Traditional Chinese file.")
    p_s2t.add_argument(
        "--threshold",
        type=float,
        default=0.50,
        help="Exact T2S line-overlap threshold in (0.0, 1.0] (default: 0.50).",
    )
    p_s2t.add_argument("--json", action="store_true", help="Emit JSON output.")
    p_s2t.add_argument("--check", action="store_true", help="Exit 1 when mechanical S2T mirror is detected.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    shards = Shards()

    if args.command == "profiles":
        data = {
            "profiles": shards.profiles_and_code["profiles"],
            "aliases": shards.profiles_and_code["aliases"],
        }
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            for pid, p in data["profiles"].items():
                print(
                    f"{pid:12s} | script={p['script']} ({p['glyph_standard']}) | "
                    f"register={p['default_register']:14s} | speech={p['speech_tag']:12s} | {p['primary_scope']}"
                )
        return 0

    if args.command == "text-audit":
        fmt = "json" if args.json else args.format
        overlay = StyleOverlay.from_path(args.style_config)
        all_findings: list[Finding] = []

        use_stdin = ("-" in args.paths) or (args.text is None and not args.paths and _has_piped_stdin())

        if args.text is not None:
            prof_id = resolve_profile(args.profile, shards)
            prof = shards.profiles_and_code["profiles"][prof_id]
            reg = prof["default_register"] if args.register == "auto" else args.register
            std = normalize_standard(args.standard, is_catalog=False)
            smode = _resolve_style_mode(args.style_mode, std)
            cmode = _resolve_cantonese_mode(args.cantonese_mode, std)
            seg = TextSegment(file="<inline>", text=args.text, base_line=1, base_col=1, is_catalog=False)
            all_findings.extend(
                audit_segment(
                    seg, prof_id, reg, std, smode, cmode, args.include_code_fences, args.use_opencc, shards, overlay
                )
            )

        if use_stdin:
            stdin_raw = sys.stdin.read()
            ext = args.stdin_ext if args.stdin_ext.startswith(".") else f".{args.stdin_ext}"
            segments, det_loc, extra = extract_segments_from_text(
                stdin_raw,
                "<stdin>",
                ext,
                text_col=args.text_col,
                source_col=args.source_col,
                id_col=args.id_col,
            )
            all_findings.extend(extra)
            is_cat = ext.lower() in CATALOG_EXTENSIONS or bool(det_loc)
            prof_id = resolve_profile(args.profile, shards, arb_locale=det_loc)
            prof = shards.profiles_and_code["profiles"][prof_id]
            reg = prof["default_register"] if args.register == "auto" else args.register
            std = normalize_standard(args.standard, is_catalog=is_cat)
            smode = _resolve_style_mode(args.style_mode, std)
            cmode = _resolve_cantonese_mode(args.cantonese_mode, std)
            for seg in segments:
                all_findings.extend(
                    audit_segment(
                        seg, prof_id, reg, std, smode, cmode, args.include_code_fences, args.use_opencc, shards, overlay
                    )
                )

        for p_str in args.paths:
            if p_str == "-":
                continue
            path = Path(p_str)
            segments, det_loc, extra = extract_segments_from_file(
                path,
                text_col=args.text_col,
                source_col=args.source_col,
                id_col=args.id_col,
            )
            all_findings.extend(extra)
            is_cat = path.suffix.lower() in CATALOG_EXTENSIONS or bool(det_loc)
            prof_id = resolve_profile(args.profile, shards, file_path=p_str, arb_locale=det_loc)
            prof = shards.profiles_and_code["profiles"][prof_id]
            reg = prof["default_register"] if args.register == "auto" else args.register
            std = normalize_standard(args.standard, is_catalog=is_cat)
            smode = _resolve_style_mode(args.style_mode, std)
            cmode = _resolve_cantonese_mode(args.cantonese_mode, std)
            for seg in segments:
                all_findings.extend(
                    audit_segment(
                        seg, prof_id, reg, std, smode, cmode, args.include_code_fences, args.use_opencc, shards, overlay
                    )
                )

        sorted_f = sort_findings(all_findings)
        print(format_findings(sorted_f, fmt, shards))
        if args.check and any(f.confidence == "CERTAIN" for f in sorted_f):
            return 1
        return 0

    if args.command == "code-audit":
        fmt = "json" if args.json else args.format
        all_findings = []
        use_stdin = ("-" in args.paths) or (args.text is None and not args.paths and _has_piped_stdin())

        if args.text is not None:
            all_findings.extend(audit_code_text("<inline>", args.text, shards, is_diff=args.diff_only))
        if use_stdin:
            stdin_raw = sys.stdin.read()
            is_diff = args.diff_only or stdin_raw.lstrip().startswith(("diff --git ", "--- ", "+++ "))
            all_findings.extend(audit_code_text("<stdin>", stdin_raw, shards, is_diff=is_diff))
        for p_str in args.paths:
            if p_str == "-":
                continue
            path = Path(p_str)
            raw = path.read_text(encoding="utf-8")
            is_diff = args.diff_only or path.suffix.lower() in {".diff", ".patch"}
            all_findings.extend(audit_code_text(p_str, raw, shards, is_diff=is_diff))

        sorted_f = sort_findings(all_findings)
        print(format_findings(sorted_f, fmt, shards))
        if args.check and any(f.confidence == "CERTAIN" for f in sorted_f):
            return 1
        return 0

    if args.command == "localize":
        targets = [resolve_profile(t.strip(), shards) for t in args.to.split(",") if t.strip()]
        src_text = args.text
        if src_text is None:
            if args.paths and args.paths[0] != "-":
                src_text = Path(args.paths[0]).read_text(encoding="utf-8")
            elif ("-" in args.paths) or _has_piped_stdin():
                src_text = sys.stdin.read()
            else:
                parser.error("Provide --text, a file path, or piped stdin to localize.")
        result = localize_text(
            src_text,
            targets,
            args.standard,
            shards,
            use_opencc=args.use_opencc,
            opencc_phrases=args.opencc_phrases,
        )
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            for pid, val in result["localizations"].items():
                print(f"[{pid}] {val}")
        return 0

    if args.command == "translate-term":
        results = translate_terms(args.terms, args.standard, shards)
        if args.json:
            print(json.dumps({"results": results}, ensure_ascii=False, indent=2))
        else:
            for item in results:
                if item.get("error"):
                    print(f"{item['query']}: {item['error']}")
                    continue
                print(f"=== {item['english']} ({item['category']}) ===")
                for pid, val in item["translations"].items():
                    print(f"  {pid:12s}: {val}")
                if item.get("notes"):
                    print(f"  Note: {item['notes']}")
        return 0

    if args.command == "bilingual-audit":
        fmt = "json" if args.json else args.format
        overlay = StyleOverlay.from_path(args.style_config)
        tgt_path = Path(args.target)
        src_path = Path(args.source) if args.source else None
        _, det_loc, _ = extract_segments_from_file(
            tgt_path, text_col=args.text_col, source_col=args.source_col, id_col=args.id_col
        )
        prof_id = resolve_profile(args.profile, shards, file_path=args.target, arb_locale=det_loc)
        prof = shards.profiles_and_code["profiles"][prof_id]
        reg = prof["default_register"] if args.register == "auto" else args.register
        std = normalize_standard(args.standard, is_catalog=True)
        smode = _resolve_style_mode(args.style_mode, std)
        cmode = _resolve_cantonese_mode(args.cantonese_mode, std)
        sorted_f = run_bilingual_audit(
            src_path,
            tgt_path,
            prof_id,
            reg,
            std,
            smode,
            cmode,
            args.char_limit,
            shards,
            overlay,
            text_col=args.text_col,
            source_col=args.source_col,
            id_col=args.id_col,
        )
        print(format_findings(sorted_f, fmt, shards))
        if args.check and any(f.confidence == "CERTAIN" for f in sorted_f):
            return 1
        return 0

    if args.command == "romanize-audit":
        fmt = "json" if args.json else args.format
        all_findings = []
        use_stdin = ("-" in args.paths) or (args.text is None and not args.paths and _has_piped_stdin())

        def _run_rom(f_name: str, buf: str) -> list[Finding]:
            if args.system == "jyutping":
                return validate_jyutping_text(f_name, buf, shards)
            return validate_pinyin_text(f_name, buf)

        if args.text is not None:
            all_findings.extend(_run_rom("<inline>", args.text))
        if use_stdin:
            all_findings.extend(_run_rom("<stdin>", sys.stdin.read()))
        for p_str in args.paths:
            if p_str == "-":
                continue
            all_findings.extend(_run_rom(p_str, Path(p_str).read_text(encoding="utf-8")))

        sorted_f = sort_findings(all_findings)
        print(format_findings(sorted_f, fmt, shards))
        if args.check and any(f.confidence == "CERTAIN" for f in sorted_f):
            return 1
        return 0

    if args.command == "s2t-check":
        hans_text = Path(args.hans_file).read_text(encoding="utf-8")
        hant_text = Path(args.hant_file).read_text(encoding="utf-8")
        res = detect_mechanical_s2t(
            hans_text, hant_text, shards=shards, line_exact_threshold=args.threshold
        )
        if args.json:
            print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))
        else:
            verdict = "MECHANICAL_S2T" if res.is_mechanical_s2t else "IDIOMATIC"
            print(
                f"{verdict}: {res.exact_match_lines}/{res.compared_lines} lines "
                f"({res.line_exact_pct * 100:.1f}% exact, trigram_jaccard={res.trigram_jaccard:.4f}, "
                f"threshold={res.threshold:.2f})"
            )
        if args.check and res.is_mechanical_s2t:
            return 1
        return 0

    return 0


def cli_entrypoint() -> None:
    sys.exit(main())
