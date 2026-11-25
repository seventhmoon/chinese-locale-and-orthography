from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
CLI = REPO_ROOT / "scripts" / "zh_audit_cli.py"


def run_cli(*args: str) -> tuple[int, str, str]:
    proc = subprocess.run(
        [sys.executable, str(CLI), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


class ZhAuditCliTest(unittest.TestCase):
    def test_profiles_subcommand(self) -> None:
        rc, out, err = run_cli("profiles", "--json")
        self.assertEqual(rc, 0, err)
        data = json.loads(out)
        self.assertEqual(
            set(data["profiles"].keys()),
            {
                "zh-Hant-HK",
                "yue-Hant-HK",
                "zh-Hant-MO",
                "zh-Hant-TW",
                "zh-Hans-CN",
                "zh-Hans-SG",
                "zh-Hans-MY",
            },
        )
        self.assertEqual(data["profiles"]["zh-Hant-HK"]["speech_tag"], "yue-Hant-HK")
        self.assertEqual(data["profiles"]["zh-Hant-TW"]["speech_tag"], "cmn-Hant-TW")

    def test_cantonese_ui_vs_official_standard(self) -> None:
        sample = "歡迎俾啲意見我哋，唔該哂！載入中……"
        # In --standard ui: 俾 and 哂 are accepted; …… is flagged as ELLIPSIS_STYLE_UI
        rc_ui, out_ui, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "yue-Hant-HK", "--standard", "ui", "--json"
        )
        self.assertEqual(rc_ui, 0)
        res_ui = json.loads(out_ui)
        ui_ids = {d["rule_id"] for d in res_ui["certain_defects"]}
        self.assertEqual(ui_ids, {"ELLIPSIS_STYLE_UI"})

        # In --standard official: 俾 -> 畀 and 哂 -> 晒 are flagged; …… is accepted
        rc_off, out_off, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "yue-Hant-HK", "--standard", "official", "--json"
        )
        self.assertEqual(rc_off, 0)
        res_off = json.loads(out_off)
        off_founds = {d["found"]: d["suggestion"] for d in res_off["certain_defects"]}
        self.assertEqual(off_founds.get("俾"), "畀")
        self.assertEqual(off_founds.get("哂"), "晒")
        self.assertNotIn("……", off_founds)

    def test_hk_educational_vs_ui_standard(self) -> None:
        sample = "請在系統帳戶群組完成身份驗證，載入中…"
        # Official / educational flags 帳戶->賬戶, 群->羣, 身份->身分, …->……
        rc, out, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "zh-Hant-HK", "--standard", "educational", "--json"
        )
        self.assertEqual(rc, 0)
        res = json.loads(out)
        founds = {d["found"]: d["suggestion"] for d in res["certain_defects"]}
        self.assertEqual(founds["帳戶"], "賬戶")
        self.assertEqual(founds["群"], "羣")
        self.assertEqual(founds["身份"], "身分")
        self.assertEqual(founds["…"], "……")

        # UI standard accepts 帳戶, 群組, 身份驗證, and single …
        rc_ui, out_ui, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "zh-Hant-HK", "--standard", "ui", "--json"
        )
        self.assertEqual(rc_ui, 0)
        res_ui = json.loads(out_ui)
        self.assertEqual(res_ui["summary"]["certain"], 0)

    def test_hk_statutory_id_carveout(self) -> None:
        sample = "請出示香港身份證以核實身分。"
        rc, out, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "zh-Hant-HK", "--standard", "official", "--json"
        )
        self.assertEqual(rc, 0)
        res = json.loads(out)
        self.assertEqual(res["summary"]["certain"], 0)

    def test_kanji_bleed_and_carveouts(self) -> None:
        dirty = "請確認注文確認及税込価格，點擊読込並檢查数値與黒色歩數。"
        rc, out, _ = run_cli(
            "text-audit", "--text", dirty, "--profile", "zh-Hant-TW", "--standard", "ui", "--json", "--check"
        )
        self.assertEqual(rc, 1)
        res = json.loads(out)
        founds = {d["found"]: d["suggestion"] for d in res["certain_defects"]}
        self.assertEqual(founds["注文確認"], "訂單確認")
        self.assertEqual(founds["税込"], "含稅")
        self.assertEqual(founds["読込"], "載入")
        self.assertEqual(founds["値"], "值")
        self.assertEqual(founds["黒"], "黑")
        self.assertEqual(founds["歩"], "步")

        # Carve-outs: 芸芸眾生, 公証行, 変換/無変換, HK EDB 脱/税/悦, Kana span [秋葉原ラジオ会館]
        clean = "芸芸眾生在公証行按「変換/無変換」鍵，前往[秋葉原ラジオ会館]辦理退税與喜悦分享。"
        rc_clean, out_clean, _ = run_cli(
            "text-audit", "--text", clean, "--profile", "zh-Hant-HK", "--standard", "ui", "--json"
        )
        self.assertEqual(rc_clean, 0)
        res_clean = json.loads(out_clean)
        self.assertEqual(res_clean["summary"]["certain"], 0)

    def test_one_to_many_mergers_and_collocations(self) -> None:
        sample = "皇后在日歷標簽寫下：截止今日必需完成注冊，請稍後！"
        rc, out, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "zh-Hant-TW", "--standard", "ui", "--json"
        )
        self.assertEqual(rc, 0)
        res = json.loads(out)
        founds = {d["found"]: d["suggestion"] for d in res["certain_defects"]}
        self.assertEqual(founds["日歷"], "日曆")
        self.assertEqual(founds["標簽"], "標籤")
        self.assertEqual(founds["截止今日"], "截至今日")
        self.assertEqual(founds["必需完成"], "必須完成")
        self.assertEqual(founds["注冊"], "註冊")
        self.assertEqual(founds["請稍後"], "請稍候")
        self.assertNotIn("皇后", founds)

    def test_formal_swc_cantonese_calques_and_tokens(self) -> None:
        sample = "我哋走先，這次表現好過預期，請給一份報告我。"
        rc, out, _ = run_cli(
            "text-audit", "--text", sample, "--profile", "zh-Hant-HK", "--standard", "official", "--json"
        )
        self.assertEqual(rc, 0)
        res = json.loads(out)
        founds = {d["found"]: d["suggestion"] for d in res["certain_defects"]}
        self.assertEqual(founds["我哋"], "我們")
        self.assertEqual(founds["好過預期"], "比預期好")
        self.assertEqual(founds["給一份報告我"], "給我一份報告")

    def test_structured_catalogs_xml_and_arb(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tw_dir = Path(tmp) / "res" / "values-zh-rTW"
            tw_dir.mkdir(parents=True)
            xml_path = tw_dir / "strings.xml"
            xml_path.write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n'
                "<resources>\n"
                '  <string name="internal_id" translatable="false">软件默认设置</string>\n'
                '  <string name="msg">請在<xliff:g id="app">%1$s</xliff:g>軟件清理緩存</string>\n'
                "</resources>\n",
                encoding="utf-8",
            )
            arb_path = Path(tmp) / "app_zh_HK.arb"
            arb_path.write_text(
                json.dumps(
                    {
                        "@@locale": "zh_HK",
                        "greeting": "歡迎使用{userName}的軟體與計程車服務",
                        "@greeting": {"description": "Greeting shown on home screen"},
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            rc, out, err = run_cli("text-audit", str(xml_path), str(arb_path), "--json")
            self.assertEqual(rc, 0, err)
            res = json.loads(out)
            founds = {(d["file"], d["found"]): d["suggestion"] for d in res["certain_defects"]}
            self.assertEqual(founds[(str(xml_path), "軟件")], "軟體")
            self.assertEqual(founds[(str(xml_path), "緩存")], "快取")
            self.assertEqual(founds[(str(arb_path), "軟體")], "軟件")
            self.assertEqual(founds[(str(arb_path), "計程車")], "的士")
            # Ensure translatable="false" string was skipped
            self.assertNotIn((str(xml_path), "默认"), founds)

    def test_code_audit_unified_diff(self) -> None:
        diff = (
            "diff --git a/res/values-zh/strings.xml b/res/values-zh/strings.xml\n"
            "new file mode 100644\n"
            "--- /dev/null\n"
            "+++ b/res/values-zh/strings.xml\n"
            "@@ -0,0 +1,2 @@\n"
            '+<string name="country" description="DO NOT TRANSLATE brand">Country</string>\n'
            "diff --git a/src/i18n.ts b/src/i18n.ts\n"
            "--- a/src/i18n.ts\n"
            "+++ b/src/i18n.ts\n"
            "@@ -10,2 +10,5 @@\n"
            "+const region = localeTag.split('-')[1];\n"
            "+const target = isSimplified ? 'zh-CN' : 'zh-TW';\n"
            "+const utter = new SpeechSynthesisUtterance(text); utter.voiceLocale = 'zh-HK';\n"
            "+body { font-family: 'Hiragino Sans', 'Yu Gothic', 'PingFang HK', sans-serif; }\n"
        )
        rc, out, err = run_cli("code-audit", "--diff-only", "--text", diff, "--json", "--check")
        self.assertEqual(rc, 1, err)
        res = json.loads(out)
        rule_ids = {d["rule_id"] for d in res["certain_defects"]}
        self.assertIn("ANDROID_BARE_VALUES_ZH", rule_ids)
        self.assertIn("DESC_DNT_PROSE", rule_ids)
        self.assertIn("BCP47_STRING_SPLIT", rule_ids)
        self.assertIn("BINARY_ZH_SWITCH", rule_ids)
        self.assertIn("SPEECH_UNMAPPED_ZH_HK", rule_ids)
        self.assertIn("CSS_CJK_FONT_ORDER", rule_ids)

    def test_localize_and_carveout_preservation(self) -> None:
        rc, out, err = run_cli(
            "localize",
            "--text",
            "请在默认设置中清理内存缓存",
            "--standard",
            "ui",
            "--to",
            "zh-Hant-HK,zh-Hant-TW,zh-Hans-CN,zh-Hans-SG,zh-Hans-MY",
            "--json",
        )
        self.assertEqual(rc, 0, err)
        res = json.loads(out)
        self.assertEqual(res["localizations"]["zh-Hant-HK"], "請在預設設定中清理記憶體快取")
        self.assertEqual(res["localizations"]["zh-Hant-TW"], "請在預設設定中清理記憶體快取")
        self.assertEqual(res["localizations"]["zh-Hans-CN"], "请在默认设置中清理内存缓存")

        # Carve-out test: street, domestic agency, statute title, culinary homograph
        complex_src = (
            "請閱讀我們的私隱政策及個人資料收集聲明，或親臨香港中環荷里活道聯絡"
            "香港個人資料（私隱）專員公署，查閱《個人資料（私隱）條例》並品嚐冰糖燉雪梨。"
        )
        rc2, out2, err2 = run_cli(
            "localize",
            "--text",
            complex_src,
            "--standard",
            "ui",
            "--to",
            "zh-Hant-TW,zh-Hans-CN,zh-Hans-SG",
            "--json",
        )
        self.assertEqual(rc2, 0, err2)
        res2 = json.loads(out2)
        tw = res2["localizations"]["zh-Hant-TW"]
        cn = res2["localizations"]["zh-Hans-CN"]
        sg = res2["localizations"]["zh-Hans-SG"]
        self.assertIn("隱私權政策", tw)
        self.assertIn("中環荷里活道", tw)
        self.assertIn("香港個人資料（私隱）專員公署", tw)
        self.assertIn("冰糖燉雪梨", tw)
        self.assertIn("隐私政策", cn)
        self.assertIn("个人信息", cn)
        self.assertIn("中环荷里活道", cn)
        self.assertNotIn("好莱坞道", cn)
        self.assertIn("冰糖炖雪梨", cn)
        self.assertNotIn("悉尼", cn)
        self.assertIn("个人资料", sg)

    def test_translate_term_and_sarif_output(self) -> None:
        rc, out, err = run_cli("translate-term", "Privacy Policy", "ASEAN", "Saudi Arabia", "--json")
        self.assertEqual(rc, 0, err)
        res = json.loads(out)["results"]
        self.assertEqual(res[0]["translations"]["zh-Hant-HK"], "私隱政策")
        self.assertEqual(res[0]["translations"]["zh-Hant-TW"], "隱私權政策")
        self.assertEqual(res[1]["translations"]["zh-Hans-SG"], "亚细安")
        self.assertEqual(res[2]["translations"]["zh-Hant-TW"], "沙烏地阿拉伯")
        self.assertEqual(res[2]["translations"]["zh-Hans-MY"], "沙地阿拉伯")

        rc_s, out_s, _ = run_cli(
            "text-audit", "--text", "您們好", "--profile", "zh-Hant-TW", "--format", "sarif"
        )
        self.assertEqual(rc_s, 0)
        sarif = json.loads(out_s)
        self.assertEqual(sarif["version"], "2.1.0")
        self.assertEqual(len(sarif["runs"][0]["results"]), 1)


if __name__ == "__main__":
    unittest.main()
