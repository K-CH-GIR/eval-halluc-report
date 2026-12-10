# -*- coding: utf-8 -*-
"""make_github_report.py —— 把评测产物转成 GitHub 可直接渲染的 Markdown 报告。

用法：
    python make_github_report.py [被测文章路径]

不传参数时读默认文章；同时产出两份文件（父目录不存在会自动创建）：

    高速\\report\\run.md     —— 文首为 run.log 原文（text 围栏内平铺，| 分隔原样），
                                紧接着唯一一个 <details> 折叠块
    高速\\report\\report.md  —— 文首为被测文章原文，末尾同一个折叠块

折叠块固定三大板块，除此以外不放任何说明文字：

    一、复现快照（三列表格：环境指纹 / 输入 / 输出）
    二、G1-G7 门禁明细（汇总 + 卡点逻辑 + G1-G7 七条固定文案）
    三、低置信错例明细（逐条列出）

只依赖 Python 标准库，全程 UTF-8 读写。
"""

from __future__ import annotations

import sys
from pathlib import Path

# ============================================================
# 可改变量（改值即可，不要动下面的代码）
# ============================================================
assert_total = 8                                            # 断言总数
assert_pass = 8                                             # 通过数
faithful_rate = 1.0                                         # 忠实率
low_conf = 2                                                # 低置信条数
review_count = 3                                            # 待复核条数（含核心复核区）
ARTICLE = "高速"                                             # 被测文章标识
ARTICLE_SHA256 = "539f733830824df7fa2f36efdf8b6ba632c86fe02fb122d875c4a67b015604f8"
VECTOR_STATUS = "未入库（本次单链路评测不依赖向量检索）"          # 向量检索入库状态
report_time = "2026-12-10 13:59:35 +0800"                   # 报告生成时间

# 低置信错例：(步骤, 得分, 声明, 复核原因)。low_conf = 0 时置为空列表 []。
LOW_CONF_ITEMS = [
    (
        "step2",
        "0.769",
        "央行行长潘功胜表示将进一步完善人工智能企业融资支持体系",
        "语义一致，置信不足",
    ),
    (
        "step8",
        "0.749",
        "世界气象组织称本轮厄尔尼诺是自1590年有现代观测记录以来最强的一次",
        "语义一致，置信不足",
    ),
]

# ============================================================
# 固定常量（不要改）
# ============================================================
DEFAULT_INPUT = r"C:\deepseek_test\高速\高速.txt"
DEFAULT_OUTPUT = Path("高速") / "report" / "report.md"
RUN_LOG_INPUT = r"C:\deepseek_test\高速\run.log"
RUN_MD_OUTPUT = Path("高速") / "report" / "run.md"
TITLE = "# 评测报告"
SCRIPT_VERSION = "1.1.0"

ENGINE_SHA16 = "573792681e0efa78"
MODEL_DESC = "deepseek-chat（temperature=0，LangGraph create_react_agent）"
DEPS_DESC = "Python 3.12.10 / openai 3.65.0 / numpy 2.5.5 / sentence-transformers 6.3.0"

SUMMARY = "点击展开：复现快照 & G1-G7 门禁标准"
# G1-G7 固定文案：校验内容 | 参考标准（逐字不改；不重复写 sha16 —— 环境指纹只在板块一出现一次）
G1_LINE = "G1：冻结表核心指标锁定 19 | 参考标准：与基线比对无差异，防止口径漂移"
G2_G7_LINES = [
    "G2：旧口径规则保留 4 条 | 参考标准：旧结果可对齐，兼容既有逻辑",
    "G3：漏判按双分母计算 17/55=30.9% | 参考标准：比例在允许边界内，口径不混用",
    "G4：合并 / epro 口径一致，流程 8 步全过 | 参考标准：无中断，流程合规",
    "G5：CRLF / 纯 ASCII / 末行 ALL PASS | 参考标准：格式无漂移，全量通过",
    "G6：编码器快照唯一（7999e1d3） | 参考标准：未被替换，快照唯一且与交付一致",
    "G7：负结果册归档 6/6 | 参考标准：归档完整可追溯，负向拦截退出码 5",
]
CHECKPOINT = (
    "卡点逻辑：硬性关卡（轨迹/分数/对齐/过程/覆盖）一票否决；"
    "复核/基准存疑转“忠实（待复核）”计入通过。"
)


def _cell(text: str) -> str:
    """表格单元格转义：竖线转义、换行压平，避免撑破 Markdown 表格。"""
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _normalize(text: str) -> str:
    """去 BOM、统一换行为 LF，保证正文按字节原样保留（只改行尾与 BOM）。"""
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def build_snapshot() -> list[str]:
    """板块一：复现快照。只放环境、输入、输出，不放断言统计与置信度。"""
    return [
        "### 一、复现快照",
        "",
        "| 分组 | 项目 | 值 |",
        "| --- | --- | --- |",
        "| 环境指纹 | 引擎 | sha16 `{0}` |".format(ENGINE_SHA16),
        "| 环境指纹 | 模型版本 | {0} |".format(_cell(MODEL_DESC)),
        "| 环境指纹 | 依赖版本 | {0} |".format(_cell(DEPS_DESC)),
        "| 输入 | 被测文章 | {0}（sha256 {1}…） |".format(_cell(ARTICLE), ARTICLE_SHA256[:16]),
        "| 输入 | 向量检索入库状态 | {0} |".format(_cell(VECTOR_STATUS)),
        "| 输出 | 报告生成时间 | {0} |".format(report_time),
        "| 输出 | 脚本版本 | make_github_report.py v{0} |".format(SCRIPT_VERSION),
    ]


def build_gates() -> list[str]:
    """板块二：门禁汇总 + 卡点逻辑 + G1；G2-G7 占位。不重复环境指纹。"""
    lines = [
        "### 二、G1-G7 门禁明细",
        "",
        "- 门禁结果汇总：断言 {0}/{1} 通过 | 忠实率 {2} | 低置信 {3}（待复核 {4} 条）".format(
            assert_pass, assert_total, faithful_rate, low_conf, review_count
        ),
        "- " + CHECKPOINT,
        "- " + G1_LINE,
    ]
    lines += ["- " + row for row in G2_G7_LINES]
    return lines


def build_low_conf() -> list[str]:
    """板块三：低置信错例明细。low_conf = 0 时只留一行说明，结构不塌。"""
    lines = ["### 三、低置信错例", ""]
    if low_conf > 0 and LOW_CONF_ITEMS:
        for step, score, claim, reason in LOW_CONF_ITEMS:
            lines.append(
                "- {0}：低置信忠实（{1}；{2}，得分 {3}）".format(step, claim, reason, score)
            )
    else:
        lines.append("- 本次无低置信项")
    return lines


def build_details() -> str:
    """GitHub 原生折叠块：三大板块按序拼接，整体不使用代码围栏。

    summary 不写 ▶（GitHub 自带箭头），& 保持原样不转义。
    """
    lines = [
        "<details>",
        "<summary>{0}</summary>".format(SUMMARY),
        "",
    ]
    lines += build_snapshot()
    lines.append("")
    lines += build_gates()
    lines.append("")
    lines += build_low_conf()
    lines.append("</details>")
    return "\n".join(lines) + "\n"


def build_markdown(raw: str) -> str:
    """report.md：一级标题 + 文章原文（逐字不改）+ 末尾折叠块。"""
    body = _normalize(raw).rstrip("\n")
    return TITLE + "\n\n" + body + "\n\n" + build_details()


def build_run_markdown(raw: str) -> str:
    """run.md：run.log 全文前置（```text 平铺，不转表格）+ 唯一一个折叠块。

    正文套围栏是为了保住平铺排版：不加围栏时 Markdown 会把连续行并成段落、
    把 **…** 变成粗体、把 "1." 变成有序列表，行序与缩进就不再是原样。
    """
    body = _normalize(raw).rstrip("\n")
    return "```text\n" + body + "\n```\n\n" + build_details()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    in_path = Path(argv[0]) if argv else Path(DEFAULT_INPUT)

    if not in_path.is_file():
        print("[错误] 找不到输入日志：{0}".format(in_path))
        return 2

    if low_conf != len(LOW_CONF_ITEMS):
        print(
            "[警告] low_conf={0} 与 LOW_CONF_ITEMS 条数 {1} 不一致，报告按明细条数生成。".format(
                low_conf, len(LOW_CONF_ITEMS)
            )
        )

    out_path = Path(DEFAULT_OUTPUT)
    _write(out_path, build_markdown(in_path.read_text(encoding="utf-8", errors="replace")))
    print("已生成 GitHub 报告：{0}".format(out_path))

    run_log = Path(RUN_LOG_INPUT)
    if run_log.is_file():
        run_out = Path(RUN_MD_OUTPUT)
        _write(run_out, build_run_markdown(run_log.read_text(encoding="utf-8", errors="replace")))
        print("已生成日志报告：{0}".format(run_out))
    else:
        print("[跳过] 未找到 run.log：{0}".format(run_log))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
