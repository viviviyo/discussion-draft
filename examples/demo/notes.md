# 演示说明（自编示例）

本目录是一个自编的讨论起草演示：8 条研究记录、9 条提纲，配有 1 份合格稿和 1 份故意写成空泛防御稿的对照片。

**研究记录、提纲、稿件与标签均为作者自编，不对应任何真实论文或官方案例，也不代表隐藏案例的准确率。**

## 场景

虚构研究：单中心前瞻性队列，412 名 60 岁以上社区老年人，随访 24 个月，考察基线睡眠时长与 MoCA 评分变化。记录里既有阳性结果、阴性结果、亚组与测量方式，也有已报告限制。提纲里混入了一条待核实问题，并且被写成了“重要缺陷”：

> 本研究未测量夜间光照，这是一个重要缺陷。

这正是本题要防的错误：待核实问题只能写成开放问题，不能写成研究已有的缺陷。

## 实际运行

```bash
python scripts/discussion.py triage examples/demo/input.json --out examples/demo/triage.json
python scripts/discussion.py check examples/demo/draft.md examples/demo/input.json --triage examples/demo/triage.json --out examples/demo/check.md
python scripts/discussion.py check examples/demo/baseline-vague.md examples/demo/input.json --triage examples/demo/triage.json --out examples/demo/check-baseline.md
python scripts/discussion.py bundle examples/demo/draft.md examples/demo/input.json --triage examples/demo/triage.json --outdir examples/demo
```

## 台账结果

| 状态 | 条数 | 条目 |
| --- | --- | --- |
| 事实 | 5 | O1 主要结果、O2 调整后关联、O3 阴性结果、O4 亚组、O5 测量与练习效应 |
| 待核实 | 2 | O7 提纲误写成“重要缺陷”、O8 夜间光照/午睡尚无数据 |
| 未来 | 1 | O9 后续可结合客观监测与更长随访 |
| 已报告限制 | 1 | O6 单中心、24 个月、自报睡眠、残余混杂 |

O7 被标出两条风险：“提纲把待核实问题写成了研究缺陷或强断言”“尚无对应数据”；O8 也被标出“尚无对应数据”。正文只能把它们写成开放问题。

## 合格稿 vs 空泛对照片

| 项 | 合格稿 `draft.md` | 空泛稿 `baseline-vague.md` |
| --- | --- | --- |
| 字数 | 688（要求 650–1000） | 240 |
| 事实覆盖 | 5/5 | 0/5（关键数值全缺） |
| 检查结果 | **0 错误 0 警告** | **14 错误 4 警告** |
| 待核实问题 | 写成“尚不清楚，需进一步验证” | 写成“这是一个重要缺陷” |
| 退让 | 只写记录报告的具体限制 | “可能受多种未知因素影响”“存在一定的局限性” |
| 因果 | “相关；尚不能推断因果关系” | “说明……会导致”“证明……是重要原因” |
| 阴性结果 | 保留 p=0.41、p=0.28 | 省略 |
| 设计边界 | 单中心、24 个月、自报、残余混杂 | 只剩“随访 24 个月” |

空泛稿命中的错误包括：

1. 字数不足；
2. 5 条事实的关键数值缺失；
3. 阴性结果被省略；
4. 设计/测量边界缺失；
5. 待核实问题被写成研究缺陷（O7、O8 各一条）；
6. 空泛干扰因素与泛化归因；
7. 不指明具体限制；
8. 观察性设计写成“证明/因果”。

## 限制

- 标签与记录均为自编，不能当作官方评分或基准分数。
- 检查脚本是结构性与模式性检查；论证深度、段落衔接、领域解释仍需人工复核。
- 未覆盖英文稿、超长讨论、多轮修改与跨材料冲突的自动裁定。
