"""Comprehensive regression tests for B1-B8, F1-F6, E1-E2, shard invariants, and pip packaging."""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = REPO_ROOT / "scripts" / "zh_audit_cli.py"
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from zh_audit.shards import Shards  # noqa: E402


def run_cli(*args: str, stdin_text: str | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(CLI), *args],
        cwd=str(REPO_ROOT),
        input=stdin_text,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


class ShardsAndFeaturesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.shards = Shards()

    def test_golden_corpus(self) -> None:
        corpus_path = REPO_ROOT / "tests" / "golden_corpus.json"
        corpus = json.loads(corpus_path.read_text(encoding="utf-8"))
        for case in corpus["text_audit_cases"]:
            with self.subTest(case_id=case["id"]):
                rc, out, err = run_cli(
                    "text-audit",
                    "--text",
                    case["text"],
                    "--profile",
                    case["profile"],
                    "--standard",
                    case["standard"],
                    "--json",
                )
                self.assertEqual(rc, 0, err)
                res = json.loads(out)
                defects = res["certain_defects"]
                if case.get("expect_zero_certain"):
                    self.assertEqual(len(defects), 0, f"Unexpected defects in {case['id']}: {defects}")
                if "expect_certain_count" in case:
                    self.assertEqual(len(defects), case["expect_certain_count"], defects)
                if "expect_certain_founds" in case:
                    got_map = {d["found"]: d["suggestion"] for d in defects}
                    for k, v in case["expect_certain_founds"].items():
                        self.assertEqual(got_map.get(k), v, f"Case {case['id']} mismatch on {k!r}: {got_map}")
                if "expect_certain_rules" in case:
                    got_rules = {d["rule_id"] for d in defects}
                    for r in case["expect_certain_rules"]:
                        self.assertIn(r, got_rules, f"Missing rule {r} in {case['id']}: {got_rules}")

    def test_shard_invariants(self) -> None:
        ortho = self.shards.orthography
        ambig = set(ortho["ambiguous_hans_chars"])
        s2t = ortho["strict_hans_to_hant"]
        t2s = ortho["strict_hant_to_hans"]

        # 1. Size & cleanliness invariants (B2, F4, E1)
        self.assertGreaterEqual(len(s2t), 1500)
        self.assertGreaterEqual(len(t2s), 2000)
        self.assertGreaterEqual(len(ortho["japanese_kanji_bleed"]["codepoints"]), 180)

        for ch in ("周", "什", "发", "后", "干", "里", "复", "历", "系", "制", "准", "注", "签", "表", "只", "征", "范", "借", "于", "恒", "并"):
            self.assertIn(ch, ambig)
            self.assertNotIn(ch, s2t, f"Ambiguous char {ch!r} must not appear in strict_hans_to_hant")

        for k, v in s2t.items():
            self.assertEqual(len(k), 1)
            self.assertEqual(len(v), 1)
            self.assertNotEqual(k, v)

        for k, v in t2s.items():
            self.assertEqual(len(k), 1)
            self.assertEqual(len(v), 1)
            self.assertNotEqual(k, v)

        # 2. Verify every ignore_if_part_of guard actually contains its target substring (no dead guards!)
        for rule in ortho["hant_one_to_many_mergers"]:
            wrong = rule.get("wrong", "")
            for guard in rule.get("ignore_if_part_of", []):
                self.assertIn(wrong, guard, f"Dead guard {guard!r} does not contain {wrong!r}")
                self.assertGreater(len(guard), len(wrong))

        for item in self.shards.cantonese["formal_swc_cantonese_leaks"]["strict_tokens"]:
            tok = item["token"]
            for guard in item.get("ignore_if_part_of", []):
                if tok in guard:
                    self.assertGreater(len(guard), len(tok))

        # 3. Verify all code_antipatterns regexes compile cleanly and authorities exist in sources.json
        known_auths = set(self.shards.sources["authorities"].keys())
        for rule in self.shards.profiles_and_code["code_antipatterns"]:
            re.compile(rule["regex"])
            if rule.get("authority"):
                self.assertIn(rule["authority"], known_auths)

    def test_b4_localize_yue_official_glyphs_and_sydney_guard(self) -> None:
        # 1. yue-Hant-HK fallback chain parity with zh-Hant-HK
        rc, out, err = run_cli(
            "localize",
            "--text",
            "请在默认设置中查看隐私政策并清理内存缓存",
            "--to",
            "yue-Hant-HK,zh-Hant-HK",
            "--standard",
            "ui",
            "--json",
        )
        self.assertEqual(rc, 0, err)
        locs = json.loads(out)["localizations"]
        self.assertEqual(locs["yue-Hant-HK"], "請在預設設定中查看私隱政策並清理記憶體快取")
        self.assertEqual(locs["zh-Hant-HK"], "請在預設設定中查看私隱政策並清理記憶體快取")

        # 2. --standard official HK EDB vs TW MoE glyphs & forms
        rc2, out2, err2 = run_cli(
            "localize",
            "--text",
            "請在人群中買麵包和書檯，並檢查衛生與身份證明及賬號",
            "--to",
            "zh-Hant-HK,zh-Hant-TW",
            "--standard",
            "official",
            "--json",
        )
        self.assertEqual(rc2, 0, err2)
        locs2 = json.loads(out2)["localizations"]
        self.assertEqual(locs2["zh-Hant-HK"], "請在人羣中買麪包和書枱，並檢查衞生與身分證明及賬號")
        self.assertEqual(locs2["zh-Hant-TW"], "請在人群中買麵包和書檯，並檢查衛生與身分證明及帳號")

        # 3. Culinary 雪梨派 preserved while geographic 雪梨機場 adapts to 悉尼机场
        rc3, out3, err3 = run_cli(
            "localize",
            "--text",
            "這款新鮮雪梨派很好吃，我們明天飛往雪梨機場。",
            "--to",
            "zh-Hans-CN",
            "--standard",
            "ui",
            "--json",
        )
        self.assertEqual(rc3, 0, err3)
        cn_out = json.loads(out3)["localizations"]["zh-Hans-CN"]
        self.assertIn("这款新鲜雪梨派很好吃", cn_out)
        self.assertNotIn("悉尼派", cn_out)
        self.assertIn("飞往悉尼机场", cn_out)

    def test_b5_and_f6_catalog_parsers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            # 1. XML comment masking + double-escaped entity + unescaped Android %
            xml_dir = tdir / "values-zh-rTW"
            xml_dir.mkdir()
            xml_p = xml_dir / "strings.xml"
            xml_p.write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                "<resources>\n"
                '  <!-- <string name="commented_out">軟件與緩存</string> -->\n'
                '  <string name="promo">已下載 %1$s（進度 50%）&amp;nbsp;請清理緩存</string>\n'
                "</resources>\n",
                encoding="utf-8",
            )
            rc_x, out_x, _ = run_cli("text-audit", str(xml_p), "--json")
            self.assertEqual(rc_x, 0)
            res_x = json.loads(out_x)
            x_rules = {d["rule_id"] for d in res_x["certain_defects"]}
            x_founds = {d["found"] for d in res_x["certain_defects"]}
            self.assertNotIn("軟件", x_founds, "Commented-out XML string must be ignored")
            self.assertIn("緩存", x_founds)
            self.assertIn("DOUBLE_ESCAPED_ENTITY", x_rules)
            self.assertIn("ANDROID_UNESCAPED_PERCENT", x_rules)

            # 2. 4-space indented .arb with \uXXXX escapes + nested i18n .json
            arb_p = tdir / "app_zh_HK.arb"
            arb_raw = (
                '{\n'
                '    "@@locale": "zh_HK",\n'
                '    "msg": "清理\\u8edf\\u9ad4緩存",\n'
                '    "@msg": {\n'
                '        "description": "4-space indented metadata"\n'
                '    }\n'
                '}\n'
            )
            arb_p.write_text(arb_raw, encoding="utf-8")
            rc_a, out_a, _ = run_cli("text-audit", str(arb_p), "--json")
            self.assertEqual(rc_a, 0)
            res_a = json.loads(out_a)
            a_founds = {d["found"]: d["suggestion"] for d in res_a["certain_defects"]}
            self.assertEqual(a_founds.get("軟體"), "軟件")
            self.assertEqual(a_founds.get("緩存"), "快取")

            # 3. Multiline Gettext .po
            po_p = tdir / "zh_TW.po"
            po_p.write_text(
                'msgid ""\n'
                'msgstr "Language: zh_TW\\n"\n\n'
                'msgid ""\n'
                '"Clear software cache"\n'
                'msgstr ""\n'
                '"清理軟件與"\n'
                '"緩存"\n',
                encoding="utf-8",
            )
            rc_p, out_p, _ = run_cli("text-audit", str(po_p), "--json")
            self.assertEqual(rc_p, 0)
            p_founds = {d["found"]: d["suggestion"] for d in json.loads(out_p)["certain_defects"]}
            self.assertEqual(p_founds.get("軟件"), "軟體")
            self.assertEqual(p_founds.get("緩存"), "快取")

            # 4. Apple .xcstrings, YAML .yml, CSV .csv, and SRT .srt (F6)
            xc_p = tdir / "Localizable.xcstrings"
            xc_p.write_text(
                json.dumps(
                    {
                        "sourceLanguage": "en",
                        "strings": {
                            "Clear cache": {
                                "localizations": {
                                    "zh-Hant-TW": {
                                        "stringUnit": {"state": "translated", "value": "清理軟件緩存"}
                                    }
                                }
                            }
                        },
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            rc_xc, out_xc, _ = run_cli("text-audit", str(xc_p), "--json")
            self.assertEqual(rc_xc, 0)
            xc_founds = {d["found"] for d in json.loads(out_xc)["certain_defects"]}
            self.assertIn("軟件", xc_founds)
            self.assertIn("緩存", xc_founds)

            yml_p = tdir / "zh_TW.yml"
            yml_p.write_text('zh-TW:\n  home:\n    cta: "請清理軟件緩存"\n', encoding="utf-8")
            _, out_y, _ = run_cli("text-audit", str(yml_p), "--json")
            self.assertIn("軟件", {d["found"] for d in json.loads(out_y)["certain_defects"]})

            csv_p = tdir / "strings.csv"
            csv_p.write_text("id,en,zh\nbtn_clear,Clear cache,清理軟件緩存\n", encoding="utf-8")
            _, out_c, _ = run_cli("text-audit", str(csv_p), "--profile", "zh-Hant-TW", "--text-col", "zh", "--json")
            self.assertIn("軟件", {d["found"] for d in json.loads(out_c)["certain_defects"]})

            srt_p = tdir / "sub_zh_TW.srt"
            srt_p.write_text("1\n00:00:01,000 --> 00:00:03,000\n歡迎使用這款軟件\n", encoding="utf-8")
            _, out_srt, _ = run_cli("text-audit", str(srt_p), "--json")
            self.assertIn("軟件", {d["found"] for d in json.loads(out_srt)["certain_defects"]})

    def test_b6_code_audit_css_ja_scope_kotlin_and_multiline(self) -> None:
        snippet = (
            ":lang(ja) {\n"
            "  font-family:\n"
            "    'Hiragino Sans',\n"
            "    'Noto Sans CJK TC',\n"
            "    sans-serif;\n"
            "}\n"
            ".app-root {\n"
            "  font-family:\n"
            "    'Hiragino Sans',\n"
            "    'PingFang HK',\n"
            "    sans-serif;\n"
            "}\n"
            "fun isCn(locale: Locale): Boolean {\n"
            "  val primary = locale.toLanguageTag().substringBefore('-')\n"
            "  return locale == Locale.SIMPLIFIED_CHINESE\n"
            "}\n"
        )
        rc, out, err = run_cli("code-audit", "-", "--json", stdin_text=snippet)
        self.assertEqual(rc, 0, err)
        res = json.loads(out)
        defects = res["certain_defects"]
        css_hits = [d for d in defects if d["rule_id"] == "CSS_CJK_FONT_ORDER"]
        self.assertEqual(len(css_hits), 1, f"Expected only .app-root CSS hit, got: {css_hits}")
        self.assertEqual(css_hits[0]["line"], 8)
        rule_ids = {d["rule_id"] for d in defects}
        self.assertIn("BCP47_STRING_SPLIT", rule_ids)
        self.assertIn("JAVA_LOCALE_EQUALS_CONSTANT", rule_ids)

    def test_f2_bilingual_audit_and_f5_style_config(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            en_arb = tdir / "app_en.arb"
            cn_arb = tdir / "app_zh_CN.arb"
            en_arb.write_text(
                json.dumps(
                    {
                        "@@locale": "en",
                        "profileTitle": "User Profile",
                        "countMsg": "{count, plural, =0{No files} other{{count} files}}",
                        "countryPicker": "Country",
                        "untranslatedKey": "Manage advanced security settings",
                    }
                ),
                encoding="utf-8",
            )
            cn_arb.write_text(
                json.dumps(
                    {
                        "@@locale": "zh_CN",
                        "profileTitle": "个人信息",
                        "countMsg": "{count, plural, =0{没有文件}",
                        "countryPicker": "国家",
                        "untranslatedKey": "Manage advanced security settings",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            rc, out, err = run_cli(
                "bilingual-audit",
                "--source",
                str(en_arb),
                "--target",
                str(cn_arb),
                "--char-limit",
                "10",
                "--json",
            )
            self.assertEqual(rc, 0, err)
            res = json.loads(out)
            certain_ids = {d["rule_id"] for d in res["certain_defects"]}
            advisory_ids = {d["rule_id"] for d in res["context_dependent_advisories"]}
            self.assertIn("BILINGUAL_PROFILE_VS_PII", certain_ids)
            self.assertIn("ICU_UNBALANCED_BRACES", certain_ids)
            self.assertIn("ICU_MISSING_OTHER_BRANCH", certain_ids)
            self.assertIn("BILINGUAL_STANDALONE_COUNTRY", certain_ids)
            self.assertIn("CHAR_LIMIT_EXCEEDED", certain_ids)
            self.assertIn("UNTRANSLATED_SOURCE_STRING", advisory_ids)

            # Test --style-config overlay
            cfg_p = tdir / "house_style.json"
            cfg_p.write_text(
                json.dumps(
                    {
                        "category_overrides": {"ui_punctuation": "CONTEXT_DEPENDENT"},
                        "custom_forbidden": [
                            {
                                "profiles": ["zh-Hant-TW"],
                                "wrong": "用戶體驗",
                                "right": "使用者體驗",
                                "confidence": "CERTAIN",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            rc_s, out_s, _ = run_cli(
                "text-audit",
                "--text",
                "提升用戶體驗……",
                "--profile",
                "zh-Hant-TW",
                "--standard",
                "ui",
                "--style-config",
                str(cfg_p),
                "--json",
            )
            self.assertEqual(rc_s, 0)
            res_s = json.loads(out_s)
            self.assertEqual([d["found"] for d in res_s["certain_defects"]], ["用戶體驗"])
            self.assertIn("……", {d["found"] for d in res_s["context_dependent_advisories"]})

    def test_f3_romanize_audit_jyutping_and_pinyin(self) -> None:
        # Clean Jyutping & Pinyin pass with 0 defects
        _, out_j_ok, _ = run_cli("romanize-audit", "--system", "jyutping", "--text", "ngo5 dei6 jyut6 jyu5 m4 goi1", "--json")
        self.assertEqual(json.loads(out_j_ok)["summary"]["total"], 0)

        _, out_p_ok, _ = run_cli("romanize-audit", "--system", "pinyin", "--text", "Zhōngguó Běijīng Xī'ān nǚ'ér", "--json")
        self.assertEqual(json.loads(out_p_ok)["summary"]["total"], 0)

        # Invalid Jyutping & Pinyin caught
        rc_j, out_j, _ = run_cli("romanize-audit", "--system", "jyutping", "--text", "cha1 yuht6 sik2 jyut", "--json", "--check")
        self.assertEqual(rc_j, 1)
        j_ids = {d["rule_id"] for d in json.loads(out_j)["certain_defects"]}
        self.assertIn("JYUTPING_YALE_ONSET_LEAK", j_ids)
        self.assertIn("JYUTPING_YALE_JYU_LEAK", j_ids)
        self.assertIn("JYUTPING_ENTERING_TONE_MISMATCH", j_ids)
        self.assertIn("JYUTPING_MISSING_TONE", j_ids)

        rc_p, out_p, _ = run_cli("romanize-audit", "--system", "pinyin", "--text", "fangan lv4 jü1 hùi", "--json", "--check")
        self.assertEqual(rc_p, 1)
        p_ids = {d["rule_id"] for d in json.loads(out_p)["certain_defects"]}
        self.assertIn("PINYIN_MISSING_APOSTROPHE", p_ids)
        self.assertIn("PINYIN_V_FOR_UMLAUT_U", p_ids)
        self.assertIn("PINYIN_JQX_REDUNDANT_UMLAUT", p_ids)
        self.assertIn("PINYIN_MISPLACED_TONE_MARK", p_ids)

    def test_e2_sarif_rules_and_end_column(self) -> None:
        rc, out, err = run_cli("text-audit", "--text", "您們好", "--profile", "zh-Hant-TW", "--format", "sarif")
        self.assertEqual(rc, 0, err)
        sarif = json.loads(out)
        driver = sarif["runs"][0]["tool"]["driver"]
        self.assertTrue(len(driver["rules"]) >= 1)
        region = sarif["runs"][0]["results"][0]["locations"][0]["physicalLocation"]["region"]
        self.assertEqual(region["startLine"], 1)
        self.assertEqual(region["startColumn"], 1)
        self.assertEqual(region["endColumn"], 3)

    def test_v120_radicals_iris_yaml_hugo_s2t_opencc_and_guards(self) -> None:
        from unittest import mock

        from zh_audit.bilingual import detect_mechanical_s2t
        from zh_audit.localize import localize_text

        # 1. CJK Radicals Supplement (U+2E80-U+2EF3) without NFKC decomposition
        rc, out, err = run_cli(
            "text-audit", "--text", "常⻅问题、⻯图腾与⻗⺜", "--profile", "zh-Hans-CN", "--json"
        )
        self.assertEqual(rc, 0, err)
        rad_map = {
            d["found"]: d["suggestion"]
            for d in json.loads(out)["certain_defects"]
            if d["rule_id"] == "UNICODE_COMPAT_OR_KANGXI_RADICAL"
        }
        self.assertEqual(rad_map, {"⻅": "见", "⻯": "龙", "⻗": "雨", "⺜": "日"})
        loc_rad = localize_text("常⻅问题与⻯图腾", ["zh-Hans-CN", "zh-Hant-TW"], "official", self.shards)
        self.assertEqual(loc_rad["localizations"]["zh-Hans-CN"], "常见问题与龙图腾")
        self.assertEqual(loc_rad["localizations"]["zh-Hant-TW"], "常見問題與龍圖騰")

        # 2. Delimited Unicode IRI masking vs bare URL trailing CJK prose
        md_iri = (
            "请参考[数字签名](https://zh.wikipedia.org/wiki/數位簽章)和"
            "[C语言](https://zh.wikipedia.org/wiki/C_(程式語言))以及"
            "[指南](/zh-TW/docs/網頁開發)。\n"
            "[ref]: https://zh.wikipedia.org/wiki/作業系統"
        )
        _, out_iri, _ = run_cli("text-audit", "--text", md_iri, "--profile", "zh-Hans-CN", "--json")
        self.assertEqual(json.loads(out_iri)["certain_defects"], [])
        _, out_bare, _ = run_cli(
            "text-audit", "--text", "看https://example.com網路[註](這裡有軟體)", "--profile", "zh-Hans-CN", "--json"
        )
        bare_founds = {d["found"] for d in json.loads(out_bare)["certain_defects"]}
        self.assertLessEqual({"網", "軟", "體"}, bare_founds)

        # 3. YAML frontmatter machine-key masking & quoted title prose auditing
        fm_doc = (
            "---\n"
            'title: "Flutter 軟體教學"\n'
            "description: 探索網路與熱重載。\n"
            "keywords: 调试,热重载,Flutter\n"
            "tags:\n"
            "- 调试,测试\n"
            "---\n"
            "正文内容。\n"
        )
        _, out_fm, _ = run_cli("text-audit", "--text", fm_doc, "--profile", "zh-Hans-CN", "--json")
        fm_res = json.loads(out_fm)
        self.assertNotIn("HALFWIDTH_CJK_PUNCTUATION", {d["rule_id"] for d in fm_res["certain_defects"]})
        self.assertLessEqual({"軟", "體", "網"}, {d["found"] for d in fm_res["certain_defects"]})
        loc_fm = localize_text(fm_doc, ["zh-Hans-CN"], "official", self.shards)["localizations"]["zh-Hans-CN"]
        self.assertIn("keywords: 调试,热重载,Flutter", loc_fm)
        self.assertIn("软件教学", loc_fm)

        # Horizontal rules `---` must not blind normal prose
        hr_doc = "---\n\nNote: 這裡有軟體問題。\n\n普通正文。\n---\n"
        _, out_hr, _ = run_cli("text-audit", "--text", hr_doc, "--profile", "zh-Hans-CN", "--json")
        self.assertIn("軟", {d["found"] for d in json.loads(out_hr)["certain_defects"]})

        # 4. Hugo mermaid/code shortcodes masked linearly outside backticks
        hugo_doc = (
            "{{< mermaid >}}\nsequenceDiagram\n  张三 ->> 李四: 你好,世界\n{{</ mermaid >}}\n"
            '{{< code file="a.yaml" >}}\n这里提到網路。\n'
            "使用 `{{< highlight go >}}` 开始：這裡有軟體。用 `{{< /highlight >}}` 结束。\n"
        )
        _, out_hg, _ = run_cli("text-audit", "--text", hugo_doc, "--profile", "zh-Hans-CN", "--json")
        hg_defects = json.loads(out_hg)["certain_defects"]
        self.assertNotIn("HALFWIDTH_CJK_PUNCTUATION", {d["rule_id"] for d in hg_defects})
        self.assertLessEqual({"網", "軟", "體"}, {d["found"] for d in hg_defects})

        # 5. Prose grammar rules: GRAMMAR_DOUBLED_DE, GRAMMAR_DOUBLED_BEI, STYLE_ZHENGZAI_ZHONG
        gram_txt = (
            "这里的的示例被被拒绝；棉被被洗净，地表植被被破坏，该参数会被被调用函数修改。"
            "将数据卷投射到正在运行的容器中，该功能目前正在开发中。"
        )
        _, out_gr, _ = run_cli("text-audit", "--text", gram_txt, "--profile", "zh-Hans-CN", "--json")
        adv = json.loads(out_gr)["context_dependent_advisories"]
        adv_rules = [d["rule_id"] for d in adv]
        self.assertEqual(adv_rules.count("GRAMMAR_DOUBLED_DE"), 1)
        self.assertEqual(adv_rules.count("GRAMMAR_DOUBLED_BEI"), 1)
        self.assertEqual(adv_rules.count("STYLE_ZHENGZAI_ZHONG"), 1)

        # 6. Loanword plural -s boundaries (SIG Apps / Google Apps / Apps/v1 exempt)
        _, out_lw_ok, _ = run_cli(
            "text-audit",
            "--text",
            "联系SIG Apps与使用Google Apps社区，启用 Apps/v1 并检查 config.IDs。",
            "--profile",
            "zh-Hans-CN",
            "--json",
        )
        self.assertNotIn("LOANWORD_PLURAL_S", {d["rule_id"] for d in json.loads(out_lw_ok)["certain_defects"]})
        _, out_lw_bad, _ = run_cli(
            "text-audit", "--text", "管理多个 Apps 和 Cookies，以及 Apps/页面。", "--profile", "zh-Hans-CN", "--json"
        )
        lw_hits = [d["found"] for d in json.loads(out_lw_bad)["certain_defects"] if d["rule_id"] == "LOANWORD_PLURAL_S"]
        self.assertEqual(lw_hits, ["Apps", "Cookies", "Apps"])

        # 7. s2t-check CLI & API (Unicode IRIs stripped)
        with tempfile.TemporaryDirectory() as tmp:
            p_cn = Path(tmp) / "README_zh-CN.md"
            p_tw = Path(tmp) / "README_zh-TW.md"
            p_cn.write_text("这是一个用于测试机械简繁转换检测器的示例文档段落。\n第二行内容同样包含足够的中文字符用于比对。\n", encoding="utf-8")
            p_tw.write_text("這是一個用於測試機械簡繁轉換檢測器的示例文檔段落。\n第二行內容同樣包含足夠的中文字符用於比對。\n", encoding="utf-8")
            rc_s2t, out_s2t, _ = run_cli("s2t-check", str(p_cn), str(p_tw), "--check", "--json")
            self.assertEqual(rc_s2t, 1)
            self.assertTrue(json.loads(out_s2t)["is_mechanical_s2t"])
        s2t_iri = detect_mechanical_s2t(
            "[数字](https://zh.wikipedia.org/wiki/數位簽章演算法標準)\n[ref]: https://zh.wikipedia.org/wiki/作業系統核心架構",
            "[數位](https://zh.wikipedia.org/wiki/數位簽章演算法標準)\n[ref]: https://zh.wikipedia.org/wiki/作業系統核心架構",
            shards=self.shards,
        )
        self.assertEqual(s2t_iri.compared_lines, 0)
        self.assertFalse(s2t_iri.is_mechanical_s2t)

        # 8. --opencc-phrases fallback (s2hkp -> s2hk) & lexicon auto_localize=False safety
        tried: list[str] = []

        class _FakeOpenCC:
            def OpenCC(self, cfg: str):
                tried.append(cfg)
                if cfg == "s2hkp":
                    raise ValueError("missing s2hkp")

                class _Conv:
                    def convert(self, s: str) -> str:
                        return s.replace("书", "書")

                return _Conv()

        with mock.patch.dict(sys.modules, {"opencc": _FakeOpenCC()}):
            res_occ = localize_text("书本", ["zh-Hant-HK"], "official", self.shards, opencc_phrases=True)
        self.assertEqual(tried, ["s2hkp", "s2hk"])
        self.assertEqual(res_occ["localizations"]["zh-Hant-HK"], "書本")

        # Guarded localize: Windows 登錄檔, 來源檔案, and auto_localize=False api_call stay intact
        loc_safe = localize_text(
            "正在呼叫客服，編輯 Windows 登錄檔，讀取來源檔案。",
            ["zh-Hans-CN", "zh-Hant-TW"],
            "ui",
            self.shards,
        )
        self.assertIn("正在呼叫客服", loc_safe["localizations"]["zh-Hans-CN"])
        self.assertIn("Windows 登錄檔", loc_safe["localizations"]["zh-Hant-TW"])
        self.assertIn("來源檔案", loc_safe["localizations"]["zh-Hant-TW"])

        # 9. v1.2.1 memory_ram fetch vs locative X內+存取 guard precision
        rc_mem, out_mem, _ = run_cli(
            "text-audit",
            "--profile",
            "zh-Hant-TW",
            "--text",
            "CPU從內存取指令，從內存取資料，內存取決於硬體設定；站內存取與國內存取維持不變。",
            "--json",
        )
        self.assertEqual(rc_mem, 0)
        parsed_mem = json.loads(out_mem)
        mem_hits = [
            d
            for d in (
                parsed_mem.get("certain_defects", [])
                + parsed_mem.get("context_dependent", [])
            )
            if d.get("found") == "內存"
        ]
        self.assertEqual(len(mem_hits), 3)


if __name__ == "__main__":
    unittest.main()
