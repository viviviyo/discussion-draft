"""discussion-draft：从研究记录与提纲起草讨论部分，预防冗余防御性表达。

子命令：
    triage  把研究记录与提纲分成事实 / 待核实 / 未来建议 / 已报告限制，生成台账
    check   检查初稿的字数、事实覆盖、边界保留与防御性表达
    bundle  汇总 result.json / discussion.md / run-log.json

只使用给定材料；不把待核实问题写成研究缺陷，不添加材料没有的退让。
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

VERSION = "1.0.0"

STATUS_MAP = {
    "fact": "fact", "finding": "fact", "result": "fact", "evidence": "fact",
    "事实": "fact", "结果": "fact", "发现": "fact",
    "unverified": "unverified", "to_verify": "unverified", "open": "unverified",
    "待核实": "unverified", "待验证": "unverified", "待确认": "unverified", "未知": "unverified",
    "future": "future", "recommendation": "future", "next": "future",
    "未来": "future", "建议": "future", "后续": "future",
    "limitation": "limitation", "limitations": "limitation", "constraint": "limitation",
    "局限": "limitation", "限制": "limitation",
}
RECORD_KEYS = ("research_records", "records", "materials", "research_notes", "record")
OUTLINE_KEYS = ("outline", "outline_items", "discussion_outline", "plan", "提纲")
LIMITATION_TOKENS = [
    "单中心", "多中心", "横断面", "回顾性", "前瞻性", "队列", "随机",
    "样本量", "随访", "自报", "残余混杂", "测量误差", "失访",
]
ALLOWED_WORDING = {
    "fact": "肯定句 + 适用条件 + 数值；观察性设计只写关联，不写因果",
    "unverified": "只能写“尚不清楚 / 需进一步验证”，不能写成研究缺陷",
    "future": "放在最后，用“后续可……”；不写成已经完成的发现",
    "limitation": "写具体限制（设计、样本、测量、随访），不写没有对象的“存在一定局限”",
}


def read_items(data: dict, keys: tuple, prefix: str) -> list[dict]:
    for key in keys:
        val = data.get(key)
        if isinstance(val, list) and val:
            items = []
            for i, item in enumerate(val):
                if isinstance(item, str):
                    items.append({"id": "%s%d" % (prefix, i + 1), "text": item})
                elif isinstance(item, dict):
                    text = (
                        item.get("text") or item.get("content") or item.get("statement")
                        or item.get("claim") or ""
                    )
                    merged = dict(item)
                    merged["id"] = str(item.get("id") or "%s%d" % (prefix, i + 1))
                    merged["text"] = text
                    items.append(merged)
            return items
        if isinstance(val, dict):
            items = []
            n = 0
            for group, sub in val.items():
                if not isinstance(sub, list):
                    continue
                for item in sub:
                    n += 1
                    if isinstance(item, str):
                        items.append({"id": "%s%d" % (prefix, n), "group": group, "text": item})
                    elif isinstance(item, dict):
                        text = item.get("text") or item.get("content") or item.get("statement") or ""
                        merged = dict(item)
                        merged["id"] = str(item.get("id") or "%s%d" % (prefix, n))
                        merged["group"] = group
                        merged["text"] = text
                        items.append(merged)
            if items:
                return items
    return []


def detect_status(item: dict) -> str:
    raw = str(item.get("status") or item.get("type") or item.get("kind") or "").strip().lower()
    if raw:
        for key, status in STATUS_MAP.items():
            if key in raw:
                return status
    text = item.get("text", "")
    if re.search(r"待核实|待验证|待确认|尚不清楚|尚无数据|没有数据|未测量|是否", text):
        return "unverified"
    if re.search(r"后续|未来|下一步|建议|可进一步|计划", text):
        return "future"
    if re.search(r"局限|限制|偏倚|混杂", text):
        return "limitation"
    return "fact"


def norm_dash(text: str) -> str:
    return str(text).replace("−", "-").replace("–", "-").replace("—", "-")


def numbers(text: str) -> list[str]:
    seen, out = set(), []
    for n in re.findall(r"\d+(?:\.\d+)?", norm_dash(text)):
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def bigrams(text: str) -> set[str]:
    chars = re.findall(r"[\u4e00-\u9fff]", text)
    return {chars[i] + chars[i + 1] for i in range(len(chars) - 1)}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.findall(r"[^。！？!?]+[。！？!?]?", text) if s.strip()]


GENERIC_TERMS = {
    "是否", "影响", "关联", "尚无", "数据", "研究", "本研", "未测", "测量",
    "这是", "一个", "重要", "缺陷", "后续", "结合", "可以", "进行", "以及",
}


def keywords(text: str) -> list[str]:
    """抽取 2–4 字关键词，过滤泛化词，用于把待核实问题定位到正文句子。"""
    found, seen = [], set()
    for seq in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        for n in (4, 3, 2):
            for i in range(len(seq) - n + 1):
                word = seq[i:i + n]
                if word in seen or word in GENERIC_TERMS:
                    continue
                if any(g in word for g in GENERIC_TERMS):
                    continue
                seen.add(word)
                found.append(word)
    return found


def link_evidence(item: dict, records: list[dict]) -> list[dict]:
    ids = item.get("evidence_ids") or item.get("evidence") or []
    if isinstance(ids, str):
        ids = [ids]
    linked = [r for r in records if r["id"] in ids]
    if linked:
        return [{"id": r["id"], "quote": r["text"]} for r in linked]

    item_numbers = set(numbers(item.get("text", "")))
    if item_numbers:
        linked = [r for r in records if item_numbers & set(numbers(r["text"]))]
        if linked:
            return [{"id": r["id"], "quote": r["text"]} for r in linked]

    item_bg = bigrams(item.get("text", ""))
    scored = []
    for r in records:
        score = len(item_bg & bigrams(r["text"]))
        if score >= 3:
            scored.append((score, r))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [{"id": r["id"], "quote": r["text"]} for _, r in scored[:2]]


def triage_items(outline: list[dict], records: list[dict]) -> list[dict]:
    items = []
    for item in outline:
        status = detect_status(item)
        linked = link_evidence(item, records)
        risks = []
        text = item.get("text", "")
        if status == "unverified":
            strength = "open"
            if re.search(r"缺陷|不足|严重|重大|导致|证明|必然", text):
                risks.append("提纲把待核实问题写成了研究缺陷或强断言；正文只能写成开放问题")
            if not linked:
                risks.append("尚无对应数据；正文只能写成开放问题或删除，不能写成研究缺陷")
        elif status == "future":
            strength = "plan"
        elif status == "limitation":
            strength = "supported" if linked else "unsupported"
            if not linked:
                risks.append("材料未报告该限制；不能写成既有缺陷")
        else:
            strength = "supported" if linked else "unsupported"
            if re.search(r"导致|证明|证实|必然|所有|全体", text):
                risks.append("提纲用词强于材料设计；正文需降为关联陈述")
            if not linked:
                risks.append("未在记录中找到直接证据；正文不得写成已证实事实")
        items.append(
            {
                "id": item["id"],
                "status": status,
                "statement": text,
                "evidence_ids": [r["id"] for r in linked],
                "evidence_quotes": [r["quote"] for r in linked],
                "strength": strength,
                "allowed_wording": ALLOWED_WORDING[status],
                "risks": risks,
            }
        )
    return items


def parse_word_range(data: dict):
    def parse(value):
        if isinstance(value, (list, tuple)) and len(value) >= 2:
            try:
                return int(value[0]), int(value[1])
            except (TypeError, ValueError):
                return None
        if isinstance(value, dict):
            lo = value.get("min") or value.get("min_words") or value.get("lower")
            hi = value.get("max") or value.get("max_words") or value.get("upper")
            if lo is not None and hi is not None:
                try:
                    return int(lo), int(hi)
                except (TypeError, ValueError):
                    return None
        if isinstance(value, str):
            m = re.search(r"(\d+)\s*[-–~至到]\s*(\d+)", value)
            if m:
                return int(m.group(1)), int(m.group(2))
        return None

    for key in ("word_range", "words", "length", "word_count", "字数"):
        if key in data:
            found = parse(data[key])
            if found:
                return found
    return None


def count_chars(text: str) -> tuple[int, int]:
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    words = len(re.findall(r"[A-Za-z0-9]+", text))
    return cjk, words


def evaluate(draft: str, data: dict, triage: dict) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    items = triage.get("items", [])
    records = triage.get("records", [])
    draft_norm = common.normalize_ws(norm_dash(draft))
    cjk, words = count_chars(draft)
    total = cjk + words

    word_range = parse_word_range(data)
    if word_range:
        lo, hi = word_range
        if total < lo:
            errors.append("字数不足：%d 字，要求至少 %d 字" % (total, lo))
        elif total > hi:
            warnings.append("字数超出：%d 字，要求不超过 %d 字" % (total, hi))

    # 1. 事实覆盖：关键数值必须写入
    fact_items = [it for it in items if it["status"] == "fact"]
    missing_facts = []
    for it in fact_items:
        missing = [n for n in numbers(it["statement"]) if n not in draft_norm]
        if missing:
            missing_facts.append("%s 缺 %s" % (it["id"], "、".join(missing)))
            errors.append("%s 的关键数值未写入正文：%s" % (it["id"], "、".join(missing)))
        if re.search(r"未观察到|无显著|阴性|没有(?:观察到|发现)", it["statement"]):
            if not re.search(r"(未|无)[^。]{0,15}(显著|差异|关联)", draft):
                errors.append("%s 是阴性结果，正文不能省略" % it["id"])

    # 2. 设计/测量边界必须保留
    design_tokens = [t for t in LIMITATION_TOKENS if any(t in r["text"] for r in records)]
    if design_tokens:
        present = [t for t in design_tokens if t in draft]
        need = max(1, (len(design_tokens) + 1) // 2)
        if len(present) < need:
            missing = [t for t in design_tokens if t not in draft]
            errors.append("正文未保留材料报告的设计/测量边界：缺 %s" % "、".join(missing))

    # 3. 已报告限制必须出现
    for it in items:
        if it["status"] != "limitation":
            continue
        tokens = [t for t in LIMITATION_TOKENS if t in it["statement"]]
        if tokens and not any(t in draft for t in tokens):
            errors.append("%s 的已报告限制未在正文出现" % it["id"])

    # 4. 待核实问题不得写成研究缺陷
    for it in items:
        if it["status"] != "unverified":
            continue
        terms = keywords(it["statement"])
        for sent in sentences(draft):
            if any(term in sent for term in terms) and re.search(r"缺陷|严重不足|重大不足|无法弥补", sent):
                errors.append("%s 的待核实问题被写成研究缺陷：%s" % (it["id"], sent))
    if re.search(r"由于[^。]{0,25}(?:未测量|未收集|没有数据)[^。]{0,15}(?:缺陷|不足|局限)", draft):
        errors.append("把“未测量/未收集”直接写成研究缺陷，属于提纲待核实问题的越界表述")

    # 5. 无对象退让
    for sent in sentences(draft):
        if re.search(r"可能(?:会)?受到?[^。]{0,25}(?:多种|各种|诸多|未知|其他)[^。]{0,10}(?:因素|方面)", sent):
            errors.append("空泛干扰因素：%s" % sent)
        if re.search(r"由于[^。]{0,15}(?:极其)?(?:复杂|不确定)", sent):
            errors.append("泛化归因：%s" % sent)
        if "存在" in sent and "局限" in sent and not any(t in sent for t in LIMITATION_TOKENS):
            errors.append("不指明具体限制：%s" % sent)
        if re.search(r"不能(?:完全)?排除[^。]{0,8}(?:可能性|影响)", sent):
            warnings.append("无对象的排除表述：%s" % sent)

    # 6. 观察性设计不得写因果
    observational = any(re.search(r"横断面|队列|观察性|回顾性|前瞻性", r["text"]) for r in records)
    if observational:
        for sent in sentences(draft):
            if re.search(r"证明|证实", sent) and re.search(r"必然|一定|所有|完全|原因", sent):
                errors.append("把观察性关联写成证明或因果：%s" % sent)
            elif re.search(r"导致|造成", sent) and re.search(r"下降|升高|改善|降低", sent):
                warnings.append("观察性设计使用了因果动词：%s" % sent)

    # 7. 空泛意义与空泛未来
    if re.search(r"具有(?:重要|重大|深远|现实|临床)(?:的)?[^。]{0,6}(?:意义|价值|作用)", draft):
        warnings.append("空泛意义表态：正文出现了没有具体对象的“重要意义/价值”")
    if re.search(r"为[^。]{0,20}提供了(?:新的|重要的)(?:思路|视角|参考)", draft):
        warnings.append("空泛贡献表态：正文出现了没有具体内容的“提供了新思路”")
    if re.search(r"未来(?:还)?(?:需要|有待)[^。]{0,10}(?:更多|进一步)的?(?:研究|探索|验证)", draft):
        warnings.append("空泛未来建议：应写清后续要检验的具体问题")

    # 8. 锁定文本与文体
    locked = data.get("locked_text") or data.get("locked") or ""
    if isinstance(locked, list):
        locked = "\n".join(str(x) for x in locked)
    if locked and common.normalize_ws(locked) not in common.normalize_ws(draft):
        errors.append("锁定文本未逐字保留")
    style = str(data.get("style") or data.get("genre") or "")
    if re.search(r"不使用第一人称|第三人称", style) and re.search(r"我们|笔者", draft):
        errors.append("文体要求不使用第一人称，正文出现了“我们/笔者”")
    if re.search(r"来源表|证据表|自评表|参考文献", draft):
        warnings.append("正文不附来源表、证据表或自评表")

    return {
        "word_count": {"cjk": cjk, "words": words, "total": total, "range": word_range},
        "fact_coverage": {"total": len(fact_items), "missing": missing_facts},
        "errors": errors,
        "warnings": warnings,
    }


def cmd_triage(args) -> int:
    data = common.read_json(args.input)
    records = read_items(data, RECORD_KEYS, "R")
    outline = read_items(data, OUTLINE_KEYS, "O")
    if not outline:
        common.log("没有读到提纲条目；请检查 input.json 的 outline 字段")
        return 2
    items = triage_items(outline, records)
    summary = {"fact": 0, "unverified": 0, "future": 0, "limitation": 0}
    for it in items:
        summary[it["status"]] = summary.get(it["status"], 0) + 1
    payload = {
        "schema_version": VERSION,
        "case_id": data.get("case_id") or data.get("id") or "unknown",
        "records": records,
        "items": items,
        "summary": summary,
        "word_range": parse_word_range(data),
        "style": data.get("style") or data.get("genre") or "",
    }
    out = args.out or "triage.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)

    md = ["# 讨论提纲三栏台账", "", "- 案例：%s" % payload["case_id"], "- 记录 %d 条；提纲 %d 条" % (len(records), len(items)), ""]
    md += ["| 编号 | 状态 | 提纲原句 | 证据 | 风险 |", "| --- | --- | --- | --- | --- |"]
    for it in items:
        md.append(
            "| %s | %s | %s | %s | %s |" % (
                it["id"], it["status"], it["statement"].replace("|", "｜"),
                "、".join(it["evidence_ids"]) or "—",
                "；".join(it["risks"]) or "—",
            )
        )
    md_path = os.path.splitext(out)[0] + ".md"
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    common.log("台账完成：事实 %d / 待核实 %d / 未来 %d / 限制 %d -> %s" % (
        summary.get("fact", 0), summary.get("unverified", 0),
        summary.get("future", 0), summary.get("limitation", 0), out))
    return 0


def cmd_check(args) -> int:
    data = common.read_json(args.input)
    draft = common.read_text(args.draft)
    triage = common.read_json(args.triage) if args.triage else None
    if triage is None:
        triage = {
            "case_id": data.get("case_id"),
            "records": read_items(data, RECORD_KEYS, "R"),
            "items": triage_items(read_items(data, OUTLINE_KEYS, "O"), read_items(data, RECORD_KEYS, "R")),
        }
    report = evaluate(draft, data, triage)
    wc = report["word_count"]
    rng = wc["range"]
    lines = [
        "# 讨论初稿检查",
        "",
        "- 字数：汉字 %d + 英文/数字词 %d = %d%s" % (
            wc["cjk"], wc["words"], wc["total"],
            "；要求 %d–%d" % rng if rng else "；材料未给字数范围",
        ),
        "- 事实覆盖：%d 条事实，缺失 %d 条" % (report["fact_coverage"]["total"], len(report["fact_coverage"]["missing"])),
        "- 错误 %d 条；警告 %d 条" % (len(report["errors"]), len(report["warnings"])),
        "",
    ]
    if report["errors"]:
        lines += ["## 错误", ""] + ["- %s" % e for e in report["errors"]]
    if report["warnings"]:
        lines += ["", "## 警告", ""] + ["- %s" % w for w in report["warnings"]]
    out = args.out or "check.md"
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    common.log("检查完成：错误 %d / 警告 %d -> %s" % (len(report["errors"]), len(report["warnings"]), out))
    return 1 if report["errors"] else 0


def cmd_bundle(args) -> int:
    data = common.read_json(args.input)
    draft = common.read_text(args.draft)
    triage = common.read_json(args.triage) if args.triage else {
        "case_id": data.get("case_id"),
        "records": read_items(data, RECORD_KEYS, "R"),
        "items": triage_items(read_items(data, OUTLINE_KEYS, "O"), read_items(data, RECORD_KEYS, "R")),
    }
    report = evaluate(draft, data, triage)
    out_root = common.find_output_root(args.outdir)

    status = "success"
    uncertainties: list[str] = []
    if not draft.strip():
        status = "failed"
        uncertainties.append("没有读到讨论正文")
    elif report["errors"]:
        status = "partial"
        uncertainties.append("初稿检查有 %d 个错误，见 check.md" % len(report["errors"]))
    for it in triage.get("items", []):
        for risk in it.get("risks", []):
            uncertainties.append("%s：%s" % (it["id"], risk))

    evidence = []
    for it in triage.get("items", []):
        quotes = it.get("evidence_quotes", [])
        ids = it.get("evidence_ids", [])
        for index, quote in enumerate(quotes):
            source = ids[index] if index < len(ids) else (ids[0] if ids else "")
            evidence.append({"id": it["id"], "source": source, "quote": quote})

    md_path = os.path.join(out_root, "discussion.md")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(draft)

    result_path = common.write_result(
        out_root,
        {"case_id": data.get("case_id") or triage.get("case_id"), "output_contract": data.get("output_contract")},
        status,
        [md_path],
        result={"discussion": draft},
        evidence=evidence,
        uncertainties=uncertainties,
    )

    run_log = {
        "skill": "discussion-draft",
        "version": VERSION,
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "input": args.input,
        "commands": [
            "python scripts/discussion.py triage input.json --out triage.json",
            "python scripts/discussion.py check draft.md input.json --triage triage.json --out check.md",
            "python scripts/discussion.py bundle draft.md input.json --triage triage.json --outdir <output>",
        ],
        "triage": triage.get("summary", {}),
        "word_count": report["word_count"],
        "check": {"errors": len(report["errors"]), "warnings": len(report["warnings"])},
        "status": status,
        "limitations": [
            "只使用给定记录与提纲，不联网。",
            "初稿的事实覆盖与边界检查由脚本完成，语义质量仍需人工复核。",
            "未提供的数据不补造；待核实问题只写成开放问题。",
        ],
    }
    log_path = os.path.join(out_root, "run-log.json")
    with open(log_path, "w", encoding="utf-8") as fh:
        json.dump(run_log, fh, ensure_ascii=False, indent=2)

    mirrored = common.mirror_outputs(out_root, [result_path, md_path, log_path])
    common.log("汇总完成：%s（状态 %s，镜像 %d 个）" % (out_root, status, len(mirrored)))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="讨论起草：事实/待核实/未来三栏与防御性表达预防")
    sub = parser.add_subparsers(dest="command")

    p_triage = sub.add_parser("triage", help="生成三栏台账")
    p_triage.add_argument("input")
    p_triage.add_argument("--out", default="")
    p_triage.set_defaults(func=cmd_triage)

    p_check = sub.add_parser("check", help="检查初稿")
    p_check.add_argument("draft")
    p_check.add_argument("input")
    p_check.add_argument("--triage", default="")
    p_check.add_argument("--out", default="")
    p_check.set_defaults(func=cmd_check)

    p_bundle = sub.add_parser("bundle", help="汇总 result.json")
    p_bundle.add_argument("draft")
    p_bundle.add_argument("input")
    p_bundle.add_argument("--triage", default="")
    p_bundle.add_argument("--outdir", default="")
    p_bundle.set_defaults(func=cmd_bundle)

    args = parser.parse_args()
    if not getattr(args, "command", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
