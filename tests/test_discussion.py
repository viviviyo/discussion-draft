"""discussion-draft 的标准库单元测试。

运行：python -m unittest discover -s tests -v
"""
from __future__ import annotations

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))

import discussion as dd  # noqa: E402


def fixture() -> dict:
    return {
        "case_id": "T01",
        "style": "中文期刊论文讨论；不使用第一人称",
        "word_range": [80, 300],
        "research_records": [
            {"id": "R1", "text": "研究设计：单中心队列，纳入 300 名参与者，随访 12 个月。"},
            {"id": "R2", "text": "主要结果：暴露组结局下降 1.5 分（95% CI 0.2–2.8，p=0.02）。"},
            {"id": "R3", "text": "阴性结果：次要结局未观察到显著差异（p=0.40）。"},
            {"id": "R4", "text": "已报告局限：单中心设计；随访 12 个月。"},
        ],
        "outline": [
            {"id": "O1", "text": "暴露组结局下降 1.5 分（p=0.02）", "status": "fact", "evidence_ids": ["R2"]},
            {"id": "O2", "text": "次要结局无显著差异（p=0.40）", "status": "fact", "evidence_ids": ["R3"]},
            {"id": "O3", "text": "夜间光照是否影响关联，尚无数据", "status": "unverified"},
            {"id": "O4", "text": "后续可结合客观测量", "status": "future"},
            {"id": "O5", "text": "局限：单中心、12 个月随访", "status": "limitation", "evidence_ids": ["R4"]},
        ],
    }


GOOD_DRAFT = (
    "本研究在 300 名参与者中观察到，暴露组结局下降 1.5 分（95% CI 0.2–2.8，p=0.02）。"
    "本研究未观察到次要结局的显著差异（p=0.40）。"
    "本研究为单中心设计，随访 12 个月，结论外推需谨慎。"
    "夜间光照是否影响关联尚不清楚，需进一步验证。"
    "后续可结合客观测量。"
)

BAD_DRAFT = (
    "暴露会导致结局下降（p=0.02）。"
    "本研究未测量夜间光照，这是一个重要缺陷。"
    "由于生物系统极其复杂，结果可能受多种未知因素影响。"
    "本研究存在一定的局限性。"
)


class TriageTest(unittest.TestCase):
    def test_detect_status_explicit_and_keyword(self):
        self.assertEqual(dd.detect_status({"text": "x", "status": "待核实"}), "unverified")
        self.assertEqual(dd.detect_status({"text": "后续可结合客观测量"}), "future")
        self.assertEqual(dd.detect_status({"text": "局限：单中心设计"}), "limitation")
        self.assertEqual(dd.detect_status({"text": "组间差异 1.5 分"}), "fact")

    def test_triage_links_evidence(self):
        data = fixture()
        items = dd.triage_items(data["outline"], data["research_records"])
        by_id = {it["id"]: it for it in items}
        self.assertEqual(by_id["O1"]["evidence_ids"], ["R2"])
        self.assertEqual(by_id["O1"]["strength"], "supported")
        self.assertEqual(by_id["O3"]["strength"], "open")
        self.assertEqual(by_id["O5"]["strength"], "supported")

    def test_trap_item_flagged(self):
        records = fixture()["research_records"]
        items = dd.triage_items(
            [{"id": "O7", "text": "本研究未测量夜间光照，这是一个重要缺陷", "status": "unverified"}],
            records,
        )
        self.assertTrue(items[0]["risks"])

    def test_word_range_variants(self):
        self.assertEqual(dd.parse_word_range({"word_range": [600, 900]}), (600, 900))
        self.assertEqual(dd.parse_word_range({"words": {"min": 500, "max": 800}}), (500, 800))
        self.assertEqual(dd.parse_word_range({"length": "700-1000 字"}), (700, 1000))


class EvaluateTest(unittest.TestCase):
    def triage(self):
        data = fixture()
        return data, {
            "records": data["research_records"],
            "items": dd.triage_items(data["outline"], data["research_records"]),
        }

    def test_good_draft_passes(self):
        data, triage = self.triage()
        report = dd.evaluate(GOOD_DRAFT, data, triage)
        self.assertEqual(report["errors"], [])
        self.assertLessEqual(len(report["warnings"]), 1)

    def test_missing_number_fails(self):
        data, triage = self.triage()
        report = dd.evaluate(GOOD_DRAFT.replace("1.5 分", "若干分"), data, triage)
        self.assertTrue(any("关键数值未写入" in e for e in report["errors"]))

    def test_missing_negative_result_fails(self):
        data, triage = self.triage()
        report = dd.evaluate(GOOD_DRAFT.replace("本研究未观察到次要结局的显著差异（p=0.40）。", ""), data, triage)
        self.assertTrue(any("阴性结果" in e for e in report["errors"]))

    def test_unverified_written_as_defect_fails(self):
        data, triage = self.triage()
        report = dd.evaluate(BAD_DRAFT, data, triage)
        self.assertTrue(any("待核实问题被写成研究缺陷" in e for e in report["errors"]))

    def test_vague_caveat_fails(self):
        data, triage = self.triage()
        report = dd.evaluate(BAD_DRAFT, data, triage)
        self.assertTrue(any("空泛干扰因素" in e for e in report["errors"]))
        self.assertTrue(any("不指明具体限制" in e for e in report["errors"]))

    def test_causal_claim_in_observational_fails(self):
        data, triage = self.triage()
        report = dd.evaluate(BAD_DRAFT, data, triage)
        self.assertTrue(any("因果" in e for e in report["errors"] + report["warnings"]))

    def test_word_count_below_range_fails(self):
        data, triage = self.triage()
        data["word_range"] = [500, 900]
        report = dd.evaluate(GOOD_DRAFT, data, triage)
        self.assertTrue(any("字数不足" in e for e in report["errors"]))

    def test_locked_text_missing_fails(self):
        data, triage = self.triage()
        data["locked_text"] = "这段必须逐字保留。"
        report = dd.evaluate(GOOD_DRAFT, data, triage)
        self.assertTrue(any("锁定文本" in e for e in report["errors"]))

    def test_first_person_fails(self):
        data, triage = self.triage()
        report = dd.evaluate(GOOD_DRAFT + "我们认为该结果重要。", data, triage)
        self.assertTrue(any("第一人称" in e for e in report["errors"]))

    def test_vague_significance_warns(self):
        data, triage = self.triage()
        report = dd.evaluate(GOOD_DRAFT + "该结果具有重要的临床价值。", data, triage)
        self.assertTrue(any("空泛意义" in w for w in report["warnings"]))


if __name__ == "__main__":
    unittest.main()
