# discussion-draft

从研究记录与提纲起草科研论文讨论部分的 Skill：先把材料分成研究事实、待核实问题、未来建议与已报告限制，再按证据力度写正文。

**v2：正文优先——交付物只有一份完整讨论正文；台账、检查表、来源表不写进正文。**

**事实用肯定句带条件；待核实问题只写“尚不清楚/需进一步验证”；不把提纲疑问写成研究缺陷，不添加材料没有的退让。**

## 快速开始

```bash
# 1. 三栏台账
python scripts/discussion.py triage input.json --out triage.json

# 2. 初稿检查
python scripts/discussion.py check draft.md input.json --triage triage.json --out check.md

# 3. 汇总
python scripts/discussion.py bundle draft.md input.json --triage triage.json --outdir <输出目录>
```

自编演示：

```bash
python scripts/discussion.py triage examples/demo/input.json --out examples/demo/triage.json
python scripts/discussion.py check examples/demo/draft.md examples/demo/input.json --triage examples/demo/triage.json --out examples/demo/check.md
python scripts/discussion.py check examples/demo/baseline-vague.md examples/demo/input.json --triage examples/demo/triage.json --out examples/demo/check-baseline.md
python scripts/discussion.py bundle examples/demo/draft.md examples/demo/input.json --triage examples/demo/triage.json --outdir examples/demo
```

演示结果：

- 合格稿：688 字，事实覆盖 5/5，**0 错误 0 警告**；
- 空泛稿（对照片）：240 字，**14 错误 4 警告**，覆盖了“待核实写成缺陷、空泛干扰因素、不指明限制、观察性写因果、阴性结果缺失、关键数值缺失”等失败模式。

详见 `examples/demo/notes.md`。

## 文件

| 路径 | 作用 |
| --- | --- |
| `SKILL.md` | 入口：平台契约、四栏台账、正文结构、句子模板、硬禁止、失败处理 |
| `assets/triage-template.json` | 台账字段模板 |
| `assets/drafting-checklist.md` | 写作顺序、句子模板与硬禁止清单 |
| `assets/rubric-checklist.md` | 按 R1—R4 / S1—S4 的交付前自查 |
| `scripts/discussion.py` | triage / check / bundle 三个子命令 |
| `scripts/common.py` | 路径探测、容错读文件、result.json 写出 |
| `examples/demo/` | 自编研究记录 + 提纲 + 合格稿 + 空泛对照片 + 检查报告 |
| `tests/test_discussion.py` | 标准库 unittest（14 项） |

## 输入字段

`input.json` 支持：

- `research_records` / `records` / `materials`：研究记录列表，每条含 `id`、`text`；
- `outline` / `outline_items` / `plan`：提纲列表，每条含 `id`、`text`、可选 `status`（fact/unverified/future/limitation）与 `evidence_ids`；
- `word_range` / `words` / `length`：字数范围；
- `style` / `genre`：文体要求；
- `locked_text`：必须逐字保留的文本。

## 依赖

仅 Python 标准库（3.9+），无需第三方包，不联网。
