#!/usr/bin/env python3
"""Stateless CLI for Chinese & Cantonese locale, orthography, and UI L10n auditing.

Subcommands:
  profiles        List supported 4-axis BCP-47 profiles and aliases.
  text-audit      Audit prose or UI string catalogs (.md, .xml, .xliff, .xtb, .xmb, .arb, .json, .po, .strings).
  code-audit      Audit source code, English catalogs, markup, CSS, or unified diffs for Chinese i18n anti-patterns.
  localize        Adapt Chinese copy across regional BCP-47 profiles while preserving named-entity carve-outs.
  translate-term  Look up official statutory, organization, toponym, and technical translations across profiles.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
from typing import Any, Iterable

SKILL_ROOT = Path(__file__).resolve().parent.parent
REFERENCES_DIR = SKILL_ROOT / "references"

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
}

# Unambiguous 1-to-1 character pairs (Simplified <-> Traditional) used for
# script-bleed checks and zero-dependency localization. Polysemous 1-to-many
# characters (发/發/髮, 后/後, 干/乾/幹, 里/裏/裡, 复/復/複, 历/歷/曆, 系/係/繫,
# 制/製, 准/準, 注/註, 签/籤, 表/錶, 只/隻, 征/徵, 范/範, 借/藉) are handled via
# phrase-level lexicon & disambiguation rules rather than blind reverse mapping.
ONE_TO_ONE_HANS_HANT: tuple[tuple[str, str], ...] = (
    ("请", "請"), ("在", "在"), ("默", "默"), ("认", "認"), ("设", "設"), ("置", "置"),
    ("清", "清"), ("理", "理"), ("内", "內"), ("存", "存"), ("缓", "緩"), ("记", "記"),
    ("忆", "憶"), ("体", "體"), ("快", "快"), ("取", "取"), ("预", "預"), ("定", "定"),
    ("欢", "歡"), ("迎", "迎"), ("意", "意"), ("见", "見"), ("我", "我"), ("们", "們"),
    ("你", "你"), ("您", "您"), ("他", "他"), ("她", "她"), ("它", "它"), ("这", "這"),
    ("那", "那"), ("哪", "哪"), ("谁", "誰"), ("什", "甚"), ("么", "麼"), ("为", "為"),
    ("与", "與"), ("及", "及"), ("或", "或"), ("并", "並"), ("从", "從"), ("对", "對"),
    ("关于", "關於"), ("关", "關"), ("联", "聯"), ("网", "網"), ("络", "絡"), ("路", "路"),
    ("软", "軟"), ("硬", "硬"), ("件", "件"), ("固", "固"), ("韧", "韌"), ("资", "資"),
    ("讯", "訊"), ("息", "息"), ("数", "數"), ("据", "據"), ("库", "庫"), ("服", "服"),
    ("务", "務"), ("器", "器"), ("档", "檔"), ("案", "案"), ("文", "文"), ("夹", "夾"),
    ("视", "視"), ("频", "頻"), ("影", "影"), ("音", "音"), ("载", "載"), ("入", "入"),
    ("加", "加"), ("上", "上"), ("传", "傳"), ("下", "下"), ("链", "鏈"), ("连", "連"),
    ("结", "結"), ("点", "點"), ("击", "擊"), ("轻", "輕"), ("触", "觸"), ("选", "選"),
    ("择", "擇"), ("贴", "貼"), ("粘", "粘"), ("剪", "剪"), ("刷", "刷"), ("重", "重"),
    ("新", "新"), ("整", "整"), ("登", "登"), ("录", "錄"), ("陆", "陸"), ("退", "退"),
    ("出", "出"), ("账", "賬"), ("帐", "帳"), ("户", "戶"), ("号", "號"), ("用", "用"),
    ("使", "使"), ("者", "者"), ("验", "驗"), ("证", "證"), ("双", "雙"), ("完", "完"),
    ("成", "成"), ("组", "組"), ("隐", "隱"), ("私", "私"), ("权", "權"), ("政", "政"),
    ("策", "策"), ("个", "個"), ("人", "人"), ("护", "護"), ("条", "條"), ("款", "款的"[0]),
    ("例", "例"), ("法", "法"), ("规", "規"), ("则", "則"), ("知", "知"), ("识", "識"),
    ("产", "產"), ("智", "智"), ("慧", "慧"), ("财", "財"), ("版", "版"), ("专", "專"),
    ("利", "利"), ("商", "商"), ("标", "標"), ("东", "東"), ("盟", "盟"), ("协", "協"),
    ("亚", "亞"), ("细", "細"), ("安", "安"), ("国", "國"), ("家", "家"), ("地", "地"),
    ("区", "區"), ("联", "聯"), ("合", "合"), ("世", "世"), ("界", "界"), ("生", "生"),
    ("组", "組"), ("织", "織"), ("欧", "歐"), ("洲", "洲"), ("太", "太"), ("经", "經"),
    ("济", "濟"), ("会", "會"), ("议", "議"), ("沙", "沙"), ("特", "特"), ("乌", "烏"),
    ("阿", "阿"), ("拉", "拉"), ("伯", "伯"), ("西", "西"), ("兰", "蘭"), ("纽", "紐"),
    ("澳", "澳"), ("大", "大"), ("悉", "悉"), ("尼", "尼"), ("雪", "雪"), ("梨", "梨"),
    ("义", "義"), ("卡", "卡"), ("塔", "塔"), ("尔", "爾"), ("达", "達"), ("酋", "酋"),
    ("长", "長"), ("格", "格"), ("鲁", "魯"), ("吉", "吉"), ("乔", "喬"), ("治", "治"),
    ("州", "州"), ("马", "馬"), ("代", "代"), ("夫", "夫"), ("哥", "哥"), ("斯", "斯"),
    ("黎", "黎"), ("好", "好"), ("莱", "萊"), ("坞", "塢"), ("环", "環"), ("道", "道"),
    ("广", "廣"), ("场", "場"), ("炖", "燉"), ("川", "川"), ("贝", "貝"), ("众", "眾"),
    ("邮", "郵"), ("递", "遞"), ("编", "編"), ("码", "碼"), ("手", "手"), ("机", "機"),
    ("电", "電"), ("话", "話"), ("脑", "腦"), ("计", "計"), ("程", "程"), ("车", "車"),
    ("租", "租"), ("德", "德"), ("士", "士"), ("巴", "巴"), ("铁", "鐵"), ("捷", "捷"),
    ("运", "運"), ("滑", "滑"), ("鼠", "鼠"), ("印", "印"), ("刷", "刷"), ("显", "顯"),
    ("示", "示"), ("屏", "屏"), ("幕", "幕"), ("荧", "熒"), ("莹", "瑩"), ("萤", "螢"),
    ("错", "錯"), ("误", "誤"), ("警", "警"), ("告", "告"), ("提", "提"), ("确", "確"),
    ("认", "認"), ("取", "取"), ("消", "消"), ("保", "保"), ("储", "儲"), ("删", "刪"),
    ("除", "除"), ("编", "編"), ("辑", "輯"), ("搜", "搜"), ("索", "索"), ("寻", "尋"),
    ("查", "查"), ("找", "找"), ("阅", "閱"), ("读", "讀"), ("写", "寫"), ("输", "輸"),
    ("密", "密"), ("钥", "鑰"), ("权", "權"), ("限", "限"), ("管", "管"), ("员", "員"),
    ("设", "設"), ("备", "備"), ("装", "裝"), ("更", "更"), ("升", "升"), ("级", "級"),
    ("版", "版"), ("本", "本"), ("语", "語"), ("言", "言"), ("简", "簡"), ("繁", "繁"),
    ("传", "傳"), ("统", "統"), ("粤", "粵"), ("华", "華"), ("汉", "漢"), ("字", "字"),
    ("词", "詞"), ("汇", "匯"), ("无", "無"), ("没", "沒"), ("有", "有"), ("是", "是"),
    ("个", "個"), ("们", "們"), ("吗", "嗎"), ("呢", "呢"), ("吧", "吧"), ("啊", "啊"),
    ("让", "讓"), ("给", "給"), ("把", "把"), ("被", "被"), ("将", "將"), ("已", "已"),
    ("经", "經"), ("正", "正"), ("现", "現"), ("时", "時"), ("间", "間"), ("日", "日"),
    ("期", "期"), ("年", "年"), ("月", "月"), ("周", "週"), ("星", "星"), ("今", "今"),
    ("明", "明"), ("昨", "昨"), ("刚", "剛"), ("才", "才"), ("还", "還"), ("再", "再"),
    ("试", "試"), ("请", "請"), ("稍", "稍"), ("候", "候"), ("等", "等"), ("待", "待"),
    ("开", "開"), ("启", "啟"), ("闭", "閉"), ("停", "停"), ("止", "止"), ("暂", "暫"),
    ("继", "繼"), ("续", "續"), ("返", "返"), ("回", "回"), ("页", "頁"), ("面", "面"),
    ("网", "網"), ("站", "站"), ("浏", "瀏"), ("览", "覽"), ("器", "器"), ("应", "應"),
    ("序", "序"), ("安", "安"), ("装", "裝"), ("卸", "卸"), ("购", "購"), ("买", "買"),
    ("卖", "賣"), ("订", "訂"), ("单", "單"), ("付", "付"), ("费", "費"), ("免", "免"),
    ("折", "折"), ("扣", "扣"), ("优", "優"), ("惠", "惠"), ("税", "稅"), ("含", "含"),
    ("价", "價"), ("格", "格"), ("金", "金"), ("额", "額"), ("银", "銀"), ("行", "行"),
    ("信", "信"), ("贷", "貸"), ("转", "轉"), ("结", "結"), ("对", "對"), ("收", "收"),
    ("发", "發"), ("送", "送"), ("接", "接"), ("通", "通"), ("知", "知"), ("消", "消"),
    ("邮", "郵"), ("箱", "箱"), ("电", "電"), ("子", "子"), ("附", "附"), ("图", "圖"),
    ("片", "片"), ("相", "相"), ("册", "冊"), ("拍", "拍"), ("摄", "攝"), ("录", "錄"),
    ("放", "放"), ("播", "播"), ("静", "靜"), ("音", "音"), ("声", "聲"), ("量", "量"),
    ("调", "調"), ("节", "節"), ("亮", "亮"), ("度", "度"), ("颜", "顏"), ("色", "色"),
    ("深", "深"), ("浅", "淺"), ("模", "模"), ("式", "式"), ("自", "自"), ("动", "動"),
    ("手", "手"), ("同", "同"), ("步", "步"), ("备", "備"), ("份", "份"), ("还", "還"),
    ("原", "原"), ("导", "導"), ("汇", "匯"), ("共", "共"), ("享", "享"), ("分", "分"),
    ("权", "權"), ("允", "允"), ("许", "許"), ("拒", "拒"), ("绝", "絕"), ("必", "必"),
    ("须", "須"), ("需", "需"), ("迫", "迫"), ("逼", "逼"), ("截", "截"), ("至", "至"),
    ("籍", "籍"), ("书", "書"), ("狼", "狼"), ("劳", "勞"), ("艺", "藝"), ("术", "術"),
    ("认", "認"), ("检", "檢"), ("观", "觀"), ("译", "譯"), ("晒", "曬"), ("揾", "搵"),
    ("𠝹", "𠝹"), ("揿", "撳"), ("拣", "揀"), ("嘢", "嘢"), ("噏", "噏"), ("乱", "亂"),
    ("瞓", "瞓"), ("觉", "覺"), ("唞", "唞"), ("嘥", "嘥"), ("呃", "呃"), ("钱", "錢"),
    ("嚟", "嚟"), ("咗", "咗"), ("喺", "喺"), ("冇", "冇"), ("唔", "唔"), ("该", "該"),
    ("啲", "啲"), ("哋", "哋"), ("㗎", "㗎"), ("啩", "啩"), ("啰", "囉"), ("喎", "喎"),
)

HANS_TO_HANT_MAP: dict[str, str] = {
    s: t for s, t in ONE_TO_ONE_HANS_HANT if len(s) == 1 and len(t) == 1 and s != t
}
HANT_TO_HANS_MAP: dict[str, str] = {
    t: s for s, t in ONE_TO_ONE_HANS_HANT if len(s) == 1 and len(t) == 1 and s != t
}
# Additional Traditional -> Simplified mappings where HK/TW variants merge in Hans:
HANT_TO_HANS_MAP.update(
    {
        "裏": "里",
        "裡": "里",
        "溫": "温",
        "衞": "卫",
        "衛": "卫",
        "枱": "台",
        "檯": "台",
        "臺": "台",
        "麪": "面",
        "麵": "面",
        "羣": "群",
        "賬": "账",
        "帳": "帐",
        "着": "着",
        "著": "著",
        "計劃": "计划"[0],
        "畫": "画",
        "劃": "划",
        "澈": "彻",
        "徹": "彻",
        "脫": "脱",
        "悅": "悦",
        "髮": "发",
        "後": "后",
        "乾": "干",
        "幹": "干",
        "複": "复",
        "復": "复",
        "曆": "历",
        "歷": "历",
        "範": "范",
        "藉": "借",
        "係": "系",
        "繫": "系",
        "錶": "表",
        "製": "制",
        "隻": "只",
        "準": "准",
        "徵": "征",
        "註": "注",
        "籤": "签",
        "彙": "汇",
        "麼": "么",
        "甚": "什",
    }
)

# Characters that are valid HK EDB Traditional glyphs even though identical to CN_TGH.
HK_EDB_SHARED_WITH_HANS = {"温", "脱", "税", "悦", "着", "線", "匯", "峰", "群", "啟", "研", "污", "才"}

PLACEHOLDER_PATTERNS = [
    re.compile(r"<xliff:g\b[^>]*>.*?</xliff:g>", re.DOTALL),
    re.compile(r"<ph\b[^>]*>.*?</ph>", re.DOTALL),
    re.compile(r"<[^>]+>"),
    re.compile(r"%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA%]"),
    re.compile(r"\{\{[^{}\n]+\}\}"),
    re.compile(r"\{[A-Za-z0-9_., :#/-]+\}"),
    re.compile(r"https?://\S+"),
    re.compile(r"\\[nrt\"'\\]"),
]

KANA_HANGUL_SPAN_PATTERNS = [
    re.compile(r"\[[^\]]*[\u3040-\u30ff\uac00-\ud7af][^\]]*\]"),
    re.compile(r"「[^」]*[\u3040-\u30ff\uac00-\ud7af][^」]*」"),
    re.compile(r"『[^』]*[\u3040-\u30ff\uac00-\ud7af][^』]*』"),
    re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]*[\u3040-\u30ff\uac00-\ud7af][\u3040-\u30ff\uac00-\ud7af\u4e00-\u9fff]*"),
]

CJK_CHAR_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\U00020000-\U0002ceaf]")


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


@dataclass
class TextSegment:
    file: str
    text: str
    base_line: int
    base_col: int
    is_catalog: bool
    key: str = ""
    source_text: str = ""


class Shards:
    """Lazy loader for the five modular JSON reference shards."""

    def __init__(self, ref_dir: Path = REFERENCES_DIR) -> None:
        self.ref_dir = ref_dir
        self.profiles_and_code = self._load("profiles_and_code.json")
        self.orthography = self._load("orthography_and_glyphs.json")
        self.cantonese = self._load("cantonese.json")
        self.lexicon = self._load("regional_lexicon.json")
        self.official = self._load("official_translations.json")

    def _load(self, filename: str) -> dict[str, Any]:
        path = self.ref_dir / filename
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)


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
            f"Unknown BCP-47 profile {raw!r}. Run 'zh_audit_cli.py profiles' to inspect supported tags."
        )

    if arb_locale:
        key = arb_locale.strip().lower()
        if key in aliases:
            return aliases[key]
        if arb_locale in profiles:
            return arb_locale

    if file_path:
        for item in shards.profiles_and_code["path_inference"]:
            if re.search(item["pattern"], file_path):
                return item["profile"]

    return "zh-Hant-HK"


def mask_spans(text: str, patterns: Iterable[re.Pattern[str]]) -> str:
    chars = list(text)
    for pat in patterns:
        for m in pat.finditer(text):
            for idx in range(m.start(), m.end()):
                if chars[idx] != "\n":
                    chars[idx] = "\x00"
    return "".join(chars)


def mask_literals(text: str, literals: Iterable[str]) -> str:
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


def offset_to_line_col(text: str, offset: int, base_line: int = 1, base_col: int = 1) -> tuple[int, int]:
    prefix = text[:offset]
    newlines = prefix.count("\n")
    if newlines == 0:
        return base_line, base_col + offset
    last_nl = prefix.rfind("\n")
    return base_line + newlines, (offset - last_nl)


def extract_placeholders(text: str) -> list[str]:
    tokens: list[str] = []
    for pat in (
        re.compile(r"%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[sdifFeEgGxXoOcpaA]"),
        re.compile(r"\{\{[^{}\n]+\}\}"),
        re.compile(r"\{[A-Za-z0-9_]+\}"),
    ):
        tokens.extend(pat.findall(text))
    return sorted(tokens)


def extract_segments_from_file(path: Path) -> tuple[list[TextSegment], str, list[Finding]]:
    """Parse structured catalogs or prose files into line-accurate segments."""
    raw = path.read_text(encoding="utf-8")
    ext = path.suffix.lower()
    file_str = str(path)
    arb_locale = ""
    extra_findings: list[Finding] = []

    if ext in {".xml", ".xtb", ".xmb", ".xliff", ".xlf"}:
        segments: list[TextSegment] = []
        # Validate well-formedness first; tolerate omitted xmlns:xliff / xmlns:tools in snippets.
        try:
            ET.fromstring(raw)
        except ET.ParseError as exc:
            patched = re.sub(
                r"<(resources|translationbundle|messagebundle)\b",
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
                return segments, arb_locale, extra_findings

        tag_re = re.compile(
            r"<(?P<tag>(?:[\w-]+:)?(?:string|item|translation|msg|target))\b(?P<attrs>[^>]*)>(?P<body>.*?)</(?P=tag)>",
            re.DOTALL,
        )
        for m in tag_re.finditer(raw):
            attrs = m.group("attrs")
            if re.search(r'\btranslatable\s*=\s*"false"', attrs):
                continue
            body_start = m.start("body")
            b_line, b_col = offset_to_line_col(raw, body_start, 1, 1)
            key_match = re.search(r'\b(?:name|id)\s*=\s*"([^"]+)"', attrs)
            segments.append(
                TextSegment(
                    file=file_str,
                    text=m.group("body"),
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    key=key_match.group(1) if key_match else "",
                )
            )

        if ext in {".xliff", ".xlf"}:
            unit_re = re.compile(r"<trans-unit\b[^>]*>(?P<unit>.*?)</trans-unit>", re.DOTALL)
            src_re = re.compile(r"<source\b[^>]*>(.*?)</source>", re.DOTALL)
            tgt_re = re.compile(r"<target\b[^>]*>(.*?)</target>", re.DOTALL)
            for um in unit_re.finditer(raw):
                sm = src_re.search(um.group("unit"))
                tm = tgt_re.search(um.group("unit"))
                if sm and tm:
                    src_ph = extract_placeholders(sm.group(1))
                    tgt_ph = extract_placeholders(tm.group(1))
                    if src_ph != tgt_ph:
                        t_offset = um.start("unit") + tm.start(1)
                        t_line, t_col = offset_to_line_col(raw, t_offset, 1, 1)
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
        return segments, arb_locale, extra_findings

    if ext in {".arb", ".json"}:
        data = json.loads(raw)
        if isinstance(data, dict) and isinstance(data.get("@@locale"), str):
            arb_locale = data["@@locale"]
        segments = []
        # Line-accurate scan of top-level JSON key-value string pairs
        kv_re = re.compile(r'"(?P<key>(?:\\.|[^"\\])*)"\s*:\s*"(?P<val>(?:\\.|[^"\\])*)"')
        for m in kv_re.finditer(raw):
            key = m.group("key")
            if key.startswith("@"):
                continue
            # Skip nested metadata keys such as "description" or "example" inside @meta blocks
            prefix_line = raw[raw.rfind("\n", 0, m.start()) + 1 : m.start()]
            if len(prefix_line) - len(prefix_line.lstrip(" ")) > 2 and ext == ".arb":
                continue
            val_start = m.start("val")
            b_line, b_col = offset_to_line_col(raw, val_start, 1, 1)
            segments.append(
                TextSegment(
                    file=file_str,
                    text=m.group("val"),
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    key=key,
                )
            )
        return segments, arb_locale, extra_findings

    if ext in {".po", ".pot"}:
        segments = []
        entry_re = re.compile(
            r'msgid\s+"(?P<msgid>(?:\\.|[^"\\])*)"\s+msgstr(?:\[\d+\])?\s+"(?P<msgstr>(?:\\.|[^"\\])*)"'
        )
        for m in entry_re.finditer(raw):
            msgid = m.group("msgid")
            msgstr = m.group("msgstr")
            if not msgid or not msgstr:
                continue
            val_start = m.start("msgstr")
            b_line, b_col = offset_to_line_col(raw, val_start, 1, 1)
            src_ph = extract_placeholders(msgid)
            tgt_ph = extract_placeholders(msgstr)
            if src_ph != tgt_ph:
                extra_findings.append(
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
                    key=msgid,
                    source_text=msgid,
                )
            )
        return segments, arb_locale, extra_findings

    if ext == ".strings":
        segments = []
        cleaned = re.sub(
            r"/\*.*?\*/|//[^\n]*",
            lambda m: "".join("\n" if c == "\n" else " " for c in m.group(0)),
            raw,
            flags=re.DOTALL,
        )
        str_re = re.compile(r'"(?P<key>(?:\\.|[^"\\])*)"\s*=\s*"(?P<val>(?:\\.|[^"\\])*)"\s*;')
        for m in str_re.finditer(cleaned):
            val_start = m.start("val")
            b_line, b_col = offset_to_line_col(cleaned, val_start, 1, 1)
            segments.append(
                TextSegment(
                    file=file_str,
                    text=m.group("val"),
                    base_line=b_line,
                    base_col=b_col,
                    is_catalog=True,
                    key=m.group("key"),
                )
            )
        return segments, arb_locale, extra_findings

    return [
        TextSegment(
            file=file_str,
            text=raw,
            base_line=1,
            base_col=1,
            is_catalog=False,
        )
    ], arb_locale, extra_findings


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
) -> list[Finding]:
    profile = shards.profiles_and_code["profiles"][profile_id]
    script = profile["script"]  # "Hant" | "Hans"
    glyph_std = profile["glyph_standard"]  # "HK_EDB" | "TW_MOE" | "CN_TGH"

    work = seg.text
    if not seg.is_catalog and not include_code_fences:
        work = mask_spans(work, [re.compile(r"```.*?```", re.DOTALL), re.compile(r"`[^`\n]+`")])
    work = mask_spans(work, PLACEHOLDER_PATTERNS)
    work = mask_spans(work, KANA_HANGUL_SPAN_PATTERNS)

    # Carve-out spans preserved across orthography/lexicon checks
    carveout_literals: list[str] = []
    for item in shards.official["preserved_carveouts"]:
        carveout_literals.append(item["span_hant"])
        carveout_literals.append(item["span_hans"])
    carveout_literals.extend(shards.orthography["japanese_kanji_bleed"]["carveouts"])
    work_carved = mask_literals(work, carveout_literals)
    # Also mask book/ordinance titles 《…》 for lexical/regional term checks (still checked for Kanji bleed)
    work_no_titles = mask_spans(work_carved, [re.compile(r"《[^》]+》")])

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
    ) -> None:
        if start < 0 or end > len(seg.text) or start >= end:
            return
        if any(claimed[start:end]):
            return
        for i in range(start, end):
            claimed[i] = True
        line, col = offset_to_line_col(seg.text, start, seg.base_line, seg.base_col)
        findings.append(
            Finding(
                file=seg.file,
                line=line,
                column=col,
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
            )
            pos = idx + len(wrong)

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
        )

    for cp in kanji_cfg["codepoints"]:
        target = cp["hant"] if script == "Hant" else cp["hans"]
        scan_literal(
            work_carved,
            cp["kanji"],
            target,
            "JAPANESE_KANJI_CODEPOINT",
            "CERTAIN",
            "HIGH",
            "kanji_bleed",
            cp["rationale"],
        )

    # Unquoted Japanese possessive の between Han characters
    for m in re.finditer(r"(?<=[\u4e00-\u9fff])の(?=[\u4e00-\u9fff])", work_carved):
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
        for rule in shards.orthography["hant_one_to_many_mergers"]:
            if "wrong_regex" in rule:
                for m in re.finditer(rule["wrong_regex"], work_carved):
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
                )

    # 3. Collocation, formality & loanword rules
    for rule in shards.orthography["collocation_and_typo_rules"]:
        if "wrong_regex" in rule:
            tmpl = rule["hant_template"] if script == "Hant" else rule["hans_template"]
            for m in re.finditer(rule["wrong_regex"], work_carved):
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
            )

    # Mixed 你 and 您 in the same unquoted flow
    unquoted = mask_spans(work_carved, [re.compile(r"「[^」]*」"), re.compile(r"“[^”]*”")])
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
    for lw in shards.orthography["loanword_plural_strip"]:
        pat = re.compile(
            rf"(?:(?<=[\u4e00-\u9fff\s]){re.escape(lw)}s(?=[\u4e00-\u9fff\s，。！？、；：])|(?<=[\u4e00-\u9fff]){re.escape(lw)}s\b|\b{re.escape(lw)}s(?=[\u4e00-\u9fff]))"
        )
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
    for rule in shards.orthography["standard_sensitive_hk_tw_forms"]:
        if profile_id not in rule["profiles"]:
            continue
        rule_buf = mask_literals(work_carved, rule.get("carveouts", []))

        for pair in rule.get("always_flag", []):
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

        for pair in rule.get("literary_zhu_must_keep", []):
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

        if "always_flag_regex" in rule:
            for m in re.finditer(rule["always_flag_regex"], rule_buf):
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
            if "flag_in_official_regex" in rule:
                for m in re.finditer(rule["flag_in_official_regex"], rule_buf):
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
            for pair in rule.get("flag_in_official_words", []):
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
            for pair in rule.get("flag_in_official_advisory", []):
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
            gv_buf = mask_literals(work_carved, gv.get("carveouts", []))
            if glyph_std == "HK_EDB":
                expected = (
                    gv.get("HK_EDB_official")
                    if standard == "official" and "HK_EDB_official" in gv
                    else gv.get("HK_EDB_ui", gv.get("HK_EDB"))
                )
                accepted_ui = set(gv.get("HK_EDB_accept_in_ui", []))
                tw_char = gv["TW_MOE"]
                hk_off_char = gv.get("HK_EDB_official", gv.get("HK_EDB"))
                # In UI mode, e.g. 羣 -> 群, while 衛/衞 and 麵/麪 are both accepted.
                if standard == "ui" and hk_off_char and expected and hk_off_char != expected and hk_off_char not in accepted_ui:
                    scan_literal(
                        gv_buf,
                        hk_off_char,
                        expected,
                        "GLYPH_VARIANT_HK_UI",
                        "CONTEXT_DEPENDENT",
                        "MEDIUM",
                        "glyph_standard",
                        gv["rationale"],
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
                    )
                # Locative 裏/裡 vs 里 in Hant
                if gv["CN_TGH"] == "里":
                    for word in gv.get("hant_context_words", []):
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
                        )
                if gv["CN_TGH"] == "里":
                    for word in gv.get("hant_context_words", []):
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
                            )

    # 5. Regional lexicon & official statutory mismatches
    for entry in shards.official["terms"]:
        forbid_list = entry.get("forbidden_by_profile", {}).get(profile_id, [])
        expected = entry["translations"].get(profile_id, "")
        if standard == "ui" and profile_id in entry.get("ui_overrides", {}):
            expected = entry["ui_overrides"][profile_id]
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
            )

    for entry in shards.lexicon["entries"]:
        forbid_list = entry.get("forbidden_by_profile", {}).get(profile_id, [])
        expected = entry["variants"].get(profile_id, "")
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
            )

    # 6. Register & Cantonese orthography rules
    yue_cfg = shards.cantonese
    if register == "formal_swc":
        unquoted_swc = mask_spans(
            work_no_titles,
            [re.compile(r"「[^」]*」"), re.compile(r"『[^』]*』"), re.compile(r"“[^”]*”")],
        )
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
            )

        for calque in yue_cfg["formal_swc_cantonese_leaks"]["syntactic_calques"]:
            for m in re.finditer(calque["regex"], unquoted_swc):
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
            )
        if cantonese_mode == "lshk":
            for rule in yue_cfg["colloquial_yue_orthography"]["lshk_strict_rules"]:
                rule_buf = mask_literals(work_carved, rule.get("carveouts", []))
                if "wrong_regex" in rule:
                    for m in re.finditer(rule["wrong_regex"], rule_buf):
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
                    )

    # 7. Script character bleed (Simplified char in Hant or Traditional char in Hans)
    if script == "Hant":
        for idx, ch in enumerate(work_carved):
            if claimed[idx] or ch == "\x00":
                continue
            if glyph_std == "HK_EDB" and ch in HK_EDB_SHARED_WITH_HANS:
                continue
            if register == "colloquial_yue" and ch == "晒":
                continue
            if ch in HANS_TO_HANT_MAP:
                sug = HANS_TO_HANT_MAP[ch]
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
        for idx, ch in enumerate(work_carved):
            if claimed[idx] or ch == "\x00":
                continue
            if ch in HANT_TO_HANS_MAP and ch not in {"着", "著", "乾", "幹"}:
                sug = HANT_TO_HANS_MAP[ch]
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
        for m in re.finditer(r"……|(?<=[\u4e00-\u9fff])\.\.\.", work_carved):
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
        for m in re.finditer(r"(?<!…)…(?!…)|(?<=[\u4e00-\u9fff])\.\.\.", work_carved):
            if CJK_CHAR_RE.search(work_carved):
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
                )

    if script == "Hant":
        for m in re.finditer(r"[“”]", work_carved):
            if CJK_CHAR_RE.search(work_carved):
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
                )
    else:
        for m in re.finditer(r"[「」]", work_carved):
            if CJK_CHAR_RE.search(work_carved):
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
                )

    halfwidth_map = {",": "，", ";": "；", ":": "：", "?": "？", "!": "！"}
    for m in re.finditer(r"(?<=[\u4e00-\u9fff])([,;?!:])(?=[\u4e00-\u9fff])", work_carved):
        ch = m.group(1)
        claim_and_record(
            m.start(),
            m.end(),
            "HALFWIDTH_CJK_PUNCTUATION",
            "CERTAIN",
            "MEDIUM",
            "punctuation",
            ch,
            halfwidth_map[ch],
            f"Use fullwidth Chinese punctuation '{halfwidth_map[ch]}' between CJK characters.",
        )

    return findings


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


def audit_code_text(file_str: str, text: str, shards: Shards, is_diff: bool = False) -> list[Finding]:
    findings: list[Finding] = []
    rules = shards.profiles_and_code["code_antipatterns"]

    def check_file_path(target_file: str, line_no: int = 1) -> None:
        if re.search(r"(?:^|/)res/values-zh(?:/|$)", target_file):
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
        hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
        for raw_line in text.splitlines():
            if raw_line.startswith("+++ "):
                path_part = raw_line[4:].strip()
                if path_part.startswith("b/"):
                    path_part = path_part[2:]
                current_file = path_part
                if current_file not in checked_files and current_file != "/dev/null":
                    checked_files.add(current_file)
                    check_file_path(current_file, 1)
                continue
            hm = hunk_re.match(raw_line)
            if hm:
                current_line = int(hm.group(1)) - 1
                continue
            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                current_line += 1
                content = raw_line[1:]
                for rule in rules:
                    for m in re.finditer(rule["regex"], content):
                        findings.append(
                            Finding(
                                file=current_file,
                                line=current_line,
                                column=m.start() + 1,
                                rule_id=rule["id"],
                                confidence=rule["confidence"],
                                severity=rule["severity"],
                                category=rule["category"],
                                found=m.group(rule.get("found_group", 0)),
                                suggestion=rule["suggestion"],
                                rationale=rule["rationale"],
                            )
                        )
            elif not raw_line.startswith("-"):
                current_line += 1
        return sort_findings(findings)

    check_file_path(file_str, 1)
    for line_idx, content in enumerate(text.splitlines(), start=1):
        for rule in rules:
            for m in re.finditer(rule["regex"], content):
                findings.append(
                    Finding(
                        file=file_str,
                        line=line_idx,
                        column=m.start() + 1,
                        rule_id=rule["id"],
                        confidence=rule["confidence"],
                        severity=rule["severity"],
                        category=rule["category"],
                        found=m.group(rule.get("found_group", 0)),
                        suggestion=rule["suggestion"],
                        rationale=rule["rationale"],
                    )
                )
    return sort_findings(findings)


def convert_script_only(text: str, target_script: str, glyph_std: str) -> str:
    if target_script == "Hans":
        return "".join(HANT_TO_HANS_MAP.get(ch, ch) for ch in text)
    out: list[str] = []
    for ch in text:
        mapped = HANS_TO_HANT_MAP.get(ch, ch)
        if glyph_std == "HK_EDB" and ch in HK_EDB_SHARED_WITH_HANS:
            mapped = ch
        out.append(mapped)
    res = "".join(out)
    if glyph_std == "HK_EDB":
        res = res.replace("裡", "裏").replace("溫", "温")
    elif glyph_std == "TW_MOE":
        res = res.replace("裏", "裡").replace("温", "溫").replace("衞", "衛").replace("羣", "群")
    return res


def localize_text(
    source_text: str,
    target_profiles: list[str],
    standard_arg: str,
    shards: Shards,
    use_opencc: bool = False,
) -> dict[str, Any]:
    standard = normalize_standard(standard_arg, is_catalog=(standard_arg.lower() in {"ui", "commercial", "platform"}))
    if standard_arg.lower() == "auto":
        standard = "ui"

    # 1. Identify and protect carve-outs (placeholders, 《…》 titles, domestic agencies, streets, homographs)
    protected: list[dict[str, str]] = []
    working = source_text

    def protect_span(span_str: str, span_type: str, hant_form: str, hans_form: str) -> None:
        nonlocal working
        if span_str not in working:
            return
        token = f"__ZH_CARVEOUT_{len(protected)}__"
        working = working.replace(span_str, token)
        protected.append(
            {
                "token": token,
                "original": span_str,
                "type": span_type,
                "hant": hant_form,
                "hans": hans_form,
            }
        )

    # Placeholders first
    for pat in PLACEHOLDER_PATTERNS:
        for m in list(pat.finditer(working)):
            lit = m.group(0)
            protect_span(lit, "placeholder", lit, lit)

    # Book / statute / game titles 《…》: convert script only, preserve root wording
    for m in list(re.finditer(r"《[^》]+》", working)):
        lit = m.group(0)
        protect_span(
            lit,
            "work_or_statute_title",
            convert_script_only(lit, "Hant", "HK_EDB"),
            convert_script_only(lit, "Hans", "CN_TGH"),
        )

    # Explicit named-entity & homograph carve-outs
    for item in sorted(
        shards.official["preserved_carveouts"],
        key=lambda x: max(len(x["span_hant"]), len(x["span_hans"])),
        reverse=True,
    ):
        for cand in (item["span_hant"], item["span_hans"]):
            if cand in working:
                protect_span(cand, item["type"], item["span_hant"], item["span_hans"])

    # Build multi-source -> profile phrase table from official_translations & regional_lexicon
    phrase_rules: list[tuple[str, dict[str, str]]] = []
    for entry in shards.official["terms"]:
        trans = dict(entry["translations"])
        if standard == "ui":
            trans.update(entry.get("ui_overrides", {}))
        all_forms = set(entry["translations"].values()) | set(entry.get("ui_overrides", {}).values())
        for forb_vals in entry.get("forbidden_by_profile", {}).values():
            all_forms.update(forb_vals)
        for src_form in all_forms:
            if len(src_form) >= 2:
                phrase_rules.append((src_form, trans))

    for entry in shards.lexicon["entries"]:
        trans = dict(entry["variants"])
        all_forms = set(trans.values())
        for forb_vals in entry.get("forbidden_by_profile", {}).values():
            all_forms.update(forb_vals)
        for src_form in all_forms:
            if len(src_form) >= 2:
                phrase_rules.append((src_form, trans))

    # Common multi-char Hans -> Hant disambiguations
    disambig_common = [
        ("头发", {"Hant": "頭髮", "Hans": "头发"}),
        ("理发", {"Hant": "理髮", "Hans": "理发"}),
        ("以后", {"Hant": "以後", "Hans": "以后"}),
        ("之后", {"Hant": "之後", "Hans": "之后"}),
        ("最后", {"Hant": "最後", "Hans": "最后"}),
        ("稍后", {"Hant": "稍後", "Hans": "稍后"}),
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
        ("了解", {"Hant": "了解", "Hans": "了解"}),
    ]

    phrase_rules.sort(key=lambda item: len(item[0]), reverse=True)

    outputs: dict[str, str] = {}
    for prof_id in target_profiles:
        prof = shards.profiles_and_code["profiles"][prof_id]
        script = prof["script"]
        glyph_std = prof["glyph_standard"]

        # Step A: protect matched lexical/statutory phrases with target-specific tokens
        stage = working
        phrase_tokens: list[tuple[str, str]] = []
        for src_phrase, target_map in phrase_rules:
            if src_phrase in stage and prof_id in target_map:
                ptok = f"__ZH_PHRASE_{len(phrase_tokens)}__"
                stage = stage.replace(src_phrase, ptok)
                phrase_tokens.append((ptok, target_map[prof_id]))

        for src_phrase, script_map in disambig_common:
            if src_phrase in stage:
                ptok = f"__ZH_PHRASE_{len(phrase_tokens)}__"
                stage = stage.replace(src_phrase, ptok)
                phrase_tokens.append((ptok, script_map[script]))

        # Step B: script & glyph character conversion on remaining text
        if use_opencc:
            try:
                import opencc  # type: ignore

                cfg = {"HK_EDB": "s2hk", "TW_MOE": "s2tw", "CN_TGH": "t2s"}[glyph_std]
                stage = opencc.OpenCC(cfg).convert(stage)
            except ImportError:
                stage = convert_script_only(stage, script, glyph_std)
        else:
            stage = convert_script_only(stage, script, glyph_std)

        # Step C: restore phrase tokens
        for ptok, replacement in phrase_tokens:
            stage = stage.replace(ptok, replacement)

        # Step D: standard-specific adjustments (ui vs official)
        if prof_id in {"zh-Hant-HK", "zh-Hant-MO", "yue-Hant-HK"}:
            if standard == "official":
                stage = stage.replace("帳戶", "賬戶").replace("群組", "羣組").replace("身份驗證", "身分驗證")
            else:
                stage = stage.replace("羣組", "群組")
        elif prof_id == "zh-Hant-TW":
            stage = stage.replace("賬戶", "帳戶").replace("身份驗證", "身分驗證")

        # Quotes & ellipsis
        if standard == "ui":
            stage = stage.replace("……", "…")
        else:
            stage = re.sub(r"(?<!…)…(?!…)", "……", stage)

        if script == "Hant":
            stage = stage.replace("“", "「").replace("”", "」")
        else:
            stage = stage.replace("「", "“").replace("」", "”")

        # Step E: restore carve-out spans (script-adapted only where appropriate)
        for item in protected:
            if item["type"] == "placeholder":
                val = item["original"]
            elif item["type"] == "work_or_statute_title":
                val = convert_script_only(item["original"], script, glyph_std)
            else:
                val = item["hant"] if script == "Hant" else item["hans"]
                if glyph_std == "TW_MOE" and item["type"] == "us_state_homograph":
                    val = "喬治亞州"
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
                a.lower() for a in entry.get("aliases", [])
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


def format_findings(findings: list[Finding], fmt: str) -> str:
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
            lines.append(f"::{level} file={f.file},line={f.line},col={f.column}::{msg}")
        return "\n".join(lines)

    if fmt == "sarif":
        sarif = {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "zh-audit-cli",
                            "version": "1.0.0",
                            "informationUri": "https://github.com/seventhmoon/chinese-locale-and-orthography",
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

    # Human-readable grouped text output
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zh_audit_cli.py",
        description="Chinese & Cantonese 4-axis locale, orthography, and UI localization toolkit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. profiles
    p_prof = sub.add_parser("profiles", help="List supported 4-axis BCP-47 profiles and aliases.")
    p_prof.add_argument("--json", action="store_true", help="Emit JSON output.")

    # 2. text-audit
    p_text = sub.add_parser("text-audit", help="Audit Chinese/Cantonese prose or UI string catalogs.")
    p_text.add_argument("paths", nargs="*", help="Files to audit (.md, .xml, .xliff, .xtb, .xmb, .arb, .json, .po, .strings).")
    p_text.add_argument("--text", help="Inline text snippet to audit.")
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
    p_text.add_argument("--format", default="text", choices=["text", "json", "github", "sarif"])
    p_text.add_argument("--json", action="store_true", help="Shorthand for --format json.")
    p_text.add_argument("--check", action="store_true", help="Exit 1 when CERTAIN defects are found.")
    p_text.add_argument("--include-code-fences", action="store_true", help="Audit inside Markdown fenced code blocks.")
    p_text.add_argument("--use-opencc", action="store_true", help="Run optional OpenCC character check if installed.")

    # 3. code-audit
    p_code = sub.add_parser("code-audit", help="Audit source code, markup, English catalogs, or unified diffs.")
    p_code.add_argument("paths", nargs="*", help="Source files or unified .diff/.patch files.")
    p_code.add_argument("--text", help="Inline code or diff snippet.")
    p_code.add_argument("--diff-only", action="store_true", help="Parse inputs as unified diffs and scan added '+' lines only.")
    p_code.add_argument("--format", default="text", choices=["text", "json", "github", "sarif"])
    p_code.add_argument("--json", action="store_true", help="Shorthand for --format json.")
    p_code.add_argument("--check", action="store_true", help="Exit 1 when CERTAIN defects are found.")

    # 4. localize
    p_loc = sub.add_parser("localize", help="Localize Chinese copy across regional BCP-47 profiles.")
    p_loc.add_argument("paths", nargs="*", help="Optional input text file(s) if --text is omitted.")
    p_loc.add_argument("--text", help="Source Chinese text to localize.")
    p_loc.add_argument("--to", required=True, help="Comma-separated target BCP-47 profiles.")
    p_loc.add_argument(
        "--standard",
        default="auto",
        metavar="{auto,ui,commercial,official,educational}",
        help="Normative standard ('ui'/'commercial' vs. 'official'/'educational').",
    )
    p_loc.add_argument("--use-opencc", action="store_true", help="Use OpenCC character pass when installed.")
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

    return parser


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
        all_findings: list[Finding] = []

        if args.text is not None:
            prof_id = resolve_profile(args.profile, shards)
            prof = shards.profiles_and_code["profiles"][prof_id]
            reg = prof["default_register"] if args.register == "auto" else args.register
            std = normalize_standard(args.standard, is_catalog=False)
            smode = _resolve_style_mode(args.style_mode, std)
            cmode = _resolve_cantonese_mode(args.cantonese_mode, std)
            seg = TextSegment(file="<inline>", text=args.text, base_line=1, base_col=1, is_catalog=False)
            all_findings.extend(
                audit_segment(seg, prof_id, reg, std, smode, cmode, args.include_code_fences, args.use_opencc, shards)
            )

        for p_str in args.paths:
            path = Path(p_str)
            segments, arb_locale, extra = extract_segments_from_file(path)
            all_findings.extend(extra)
            is_cat = path.suffix.lower() in CATALOG_EXTENSIONS or bool(arb_locale)
            prof_id = resolve_profile(args.profile, shards, file_path=p_str, arb_locale=arb_locale)
            prof = shards.profiles_and_code["profiles"][prof_id]
            reg = prof["default_register"] if args.register == "auto" else args.register
            std = normalize_standard(args.standard, is_catalog=is_cat)
            smode = _resolve_style_mode(args.style_mode, std)
            cmode = _resolve_cantonese_mode(args.cantonese_mode, std)
            for seg in segments:
                all_findings.extend(
                    audit_segment(
                        seg, prof_id, reg, std, smode, cmode, args.include_code_fences, args.use_opencc, shards
                    )
                )

        sorted_f = sort_findings(all_findings)
        print(format_findings(sorted_f, fmt))
        if args.check and any(f.confidence == "CERTAIN" for f in sorted_f):
            return 1
        return 0

    if args.command == "code-audit":
        fmt = "json" if args.json else args.format
        all_findings = []
        if args.text is not None:
            all_findings.extend(audit_code_text("<inline>", args.text, shards, is_diff=args.diff_only))
        for p_str in args.paths:
            path = Path(p_str)
            raw = path.read_text(encoding="utf-8")
            is_diff = args.diff_only or path.suffix.lower() in {".diff", ".patch"}
            all_findings.extend(audit_code_text(p_str, raw, shards, is_diff=is_diff))
        sorted_f = sort_findings(all_findings)
        print(format_findings(sorted_f, fmt))
        if args.check and any(f.confidence == "CERTAIN" for f in sorted_f):
            return 1
        return 0

    if args.command == "localize":
        targets = [resolve_profile(t.strip(), shards) for t in args.to.split(",") if t.strip()]
        src_text = args.text
        if src_text is None:
            if not args.paths:
                parser.error("Provide --text or at least one file path to localize.")
            src_text = Path(args.paths[0]).read_text(encoding="utf-8")
        result = localize_text(src_text, targets, args.standard, shards, use_opencc=args.use_opencc)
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

    return 0


if __name__ == "__main__":
    sys.exit(main())
