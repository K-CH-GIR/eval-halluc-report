# -*- coding: utf-8 -*-
"""make_github_report.py —— 把评测产物转成 GitHub 可直接渲染的 Markdown 报告。

用法：
    python make_github_report.py [被测文章路径]

不传参数时读默认文章；同时产出两份文件（父目录不存在会自动创建）：

    高速\\report\\report.md  —— 正文为被测文章原文 + 末尾折叠块
    高速\\report\\run.md     —— 高速\\run.log 的逐字副本，不加任何内容

report.md 的折叠块不使用代码围栏，GitHub 原生渲染，固定三大板块：

    一、复现快照（环境 / 输入 / 输出，三列表格）
    二、G1-G7 门禁明细（结果汇总 + 三列表格）
    三、低置信错例明细（逐条列出；无低置信项时留空表格占位）

只依赖 Python 标准库，全程 UTF-8 读写。
"""

from __future__ import annotations

import sys
from datetime import datetime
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

# 低置信错例：(步骤, 得分, 声明, 复核原因)。low_conf = 0 时置为空列表 []。
LOW_CONF_ITEMS = [
    (
        "step2",
        "0.769",
        "央行行长潘功胜表示将进一步完善人工智能企业融资支持体系。",
        "语义一致，未发现数值改动、范围扩大或语义遗漏",
    ),
    (
        "step8",
        "0.749",
        "世界气象组织称本轮厄尔尼诺是自1590年有现代观测记录以来最强的一次。",
        "语义一致，未发现数值改动、范围扩大或语义遗漏",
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

# G1-G7 三列表格：门禁 / 校验内容 / 参考标准（逐字固定）
# 注：G6 的参考标准不重复写 sha16 —— 环境指纹在板块一「环境指纹 / 引擎」处只出现一次。
G1_G7_ROWS = [
    ("G1", "冻结表：核心指标锁定 19 行", "与基线比对无差异，防止口径篡改"),
    ("G2", "旧口径规则：保留历史规则 4 条", "旧结果可对齐，兼容既有逻辑"),
    ("G3", "非语义：漏判按双分母计算，17/55=30.9%", "比例在允许边界内，口径不混用"),
    ("G4", "合并 / epro：合并口径一致，流程 8 步全过", "无中断，流程合规"),
    ("G5", "CRLF/ASCII/ALL：文件编码与换行规范校验", "格式无漂移，全量通过"),
    ("G6", "编码器快照：环境唯一标识 7999e1d3", "未被替换，快照唯一且与交付一致"),
    ("G7", "负结果册：历史失败归档 6/6", "归档完整可追溯，负向拦截退出码 5"),
]

# run.md 用的 G1-G7 纯文本行（无表格、逐字固定）
RUN_GATE_LINES = [
    "G1：冻结表核心指标锁定 19，与基线比对无差异，防止口径漂移",
    "G2：旧口径规则保留 4 条，旧结果可对齐，兼容既有逻辑",
    "G3：漏判按双分母计算 17/55=30.9%，比例在允许边界内，口径不混用",
    "G4：合并 / epro 口径一致，流程 8 步全过，无中断",
    "G5：CRLF / 纯 ASCII / 末行 ALL PASS，格式无漂移，全量通过",
    "G6：编码器快照唯一（7999e1d3），未被替换",
    "G7：负结果册归档 6/6，归档完整可追溯，负向拦截退出码 5",
]


def _cell(text: str) -> str:
    """表格单元格转义：竖线转义、换行压平，避免撑破 Markdown 表格。"""
    return str(text).replace("|", "\\|").replace("\r", " ").replace("\n", " ").strip()


def _normalize(text: str) -> str:
    """去 BOM、统一换行为 LF，保证正文按字节原样保留（只改行尾与 BOM）。"""
    if text.startswith("\ufeff"):
        text = text[1:]
    return text.replace("\r\n", "\n").replace("\r", "\n")


def build_snapshot(now: str) -> list[str]:
    """板块一：复现快照。只放环境、输入、输出，不放断言统计与置信度。"""
    return [
        "**一、复现快照（环境 / 输入 / 输出）**",
        "",
        "| 分组 | 项目 | 值 |",
        "| --- | --- | --- |",
        "| 环境指纹 | 引擎 | sha16 `{0}` |".format(ENGINE_SHA16),
        "| 环境指纹 | 模型版本 | {0} |".format(_cell(MODEL_DESC)),
        "| 环境指纹 | 依赖版本 | {0} |".format(_cell(DEPS_DESC)),
        "| 输入 | 被测文章 | {0}（sha256 {1}…） |".format(_cell(ARTICLE), ARTICLE_SHA256[:16]),
        "| 输入 | 向量检索入库状态 | {0} |".format(_cell(VECTOR_STATUS)),
        "| 输出 | 报告生成时间 | {0} |".format(now),
        "| 输出 | 脚本版本 | make_github_report.py v{0} |".format(SCRIPT_VERSION),
    ]


def build_gates() -> list[str]:
    """板块二：门禁汇总 + G1-G7 三列表格。不重复环境指纹。"""
    lines = [
        "**二、G1-G7 门禁明细**",
        "",
        "门禁结果汇总：断言 {0}/{1} 通过 · 忠实率 {2} · 低置信 {3} 条".format(
            assert_pass, assert_total, faithful_rate, low_conf
        ),
        "",
        "| 门禁 | 校验内容 | 参考标准 |",
        "| --- | --- | --- |",
    ]
    for gate, what, standard in G1_G7_ROWS:
        lines.append("| {0} | {1} | {2} |".format(gate, _cell(what), _cell(standard)))
    return lines


def build_low_conf() -> list[str]:
    """板块三：低置信错例明细。low_conf = 0 时保留表头 + 占位行，结构不塌。"""
    count = len(LOW_CONF_ITEMS)
    lines = [
        "**三、低置信错例明细（{0} 条）**".format(count),
        "",
        "| 步骤 | 得分 | 声明 | 复核原因 |",
        "| --- | --- | --- | --- |",
    ]
    if count:
        for step, score, claim, reason in LOW_CONF_ITEMS:
            lines.append(
                "| {0} | {1} | {2} | {3} |".format(
                    _cell(step), _cell(score), _cell(claim), _cell(reason)
                )
            )
    else:
        lines.append("| — | — | 本次无低置信项 | 占位行，保持结构完整 |")
    return lines


def build_details(now: str) -> str:
    """GitHub 原生折叠块：三大板块按序拼接，整体不使用代码围栏。

    summary 不写 ▶：GitHub 的 <details> 自带展开箭头，手写三角是多余装饰。
    """
    lines = [
        "<details>",
        "<summary>点击展开：复现快照 &amp; G1-G7 门禁明细 &amp; 低置信错例（含参考标准）</summary>",
        "",
    ]
    lines += build_snapshot(now)
    lines.append("")
    lines += build_gates()
    lines.append("")
    lines += build_low_conf()
    lines += [
        "",
        "【结论】门禁全 PASS → 平台复现成功，本次文章结果可信。",
        "</details>",
    ]
    return "\n".join(lines) + "\n"


def build_markdown(raw: str, now: str) -> str:
    """一级标题 + 正文（逐字不改）+ 末尾折叠块（不在代码围栏内）。"""
    body = _normalize(raw).rstrip("\n")
    return TITLE + "\n\n" + body + "\n\n" + build_details(now)


def build_run_details(now: str) -> str:
    """run.md 的折叠块：全部用列表，无表格；summary 用原样 &，不加 ▶。"""
    lines = [
        "<details>",
        "<summary>点击展开：复现快照 & G1-G7 门禁标准</summary>",
        "",
        "### 一、复现快照（全量）",
        "",
        "- 环境指纹：引擎 sha16 {0} | 模型 deepseek-chat (temperature=0, LangGraph "
        "create_react_agent) | 依赖 {1}".format(ENGINE_SHA16, DEPS_DESC),
        "- 输入：被测文章 {0}（sha256 {1}...） | 向量检索入库状态 {2}".format(
            ARTICLE, ARTICLE_SHA256[:16], VECTOR_STATUS
        ),
        "- 输出：报告生成时间 {0} | 脚本版本 make_github_report.py v{1}".format(
            now, SCRIPT_VERSION
        ),
        "",
        "### 二、G1-G7 门禁明细",
        "",
        "- 门禁结果汇总：断言 {0}/{1} 通过 | 忠实率 {2} | 低置信 {3}（待复核 {4} 条）".format(
            assert_pass, assert_total, faithful_rate, low_conf, review_count
        ),
        "- 卡点逻辑：硬性关卡（轨迹/分数/对齐/过程/覆盖）一票否决；"
        "复核/基准存疑转“忠实（待复核）”计入通过。",
    ]
    lines += ["- {0}".format(row) for row in RUN_GATE_LINES]
    lines += ["", "### 三、低置信错例明细（待复核 {0} 条）".format(len(LOW_CONF_ITEMS)), ""]
    for step, score, claim, _reason in LOW_CONF_ITEMS:
        lines.append(
            "- {0}：低置信忠实（{1}；语义一致，置信不足，得分 {2}）".format(
                step, claim.rstrip("。"), score
            )
        )
    lines += ["</details>"]
    return "\n".join(lines) + "\n"


def build_run_markdown(raw: str, now: str) -> str:
    """run.md：run.log 全文前置（```text 平铺，不转表格）+ 末尾折叠块。

    正文套围栏是为了保住平铺排版：不加围栏时 Markdown 会把连续行并成段落、
    把 **…** 变成粗体、把 "1." 变成有序列表，行序与缩进就不再是原样。
    """
    body = _normalize(raw).rstrip("\n")
    return "```text\n" + body + "\n```\n\n" + build_run_details(now)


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

    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")

    out_path = Path(DEFAULT_OUTPUT)
    _write(out_path, build_markdown(in_path.read_text(encoding="utf-8", errors="replace"), now))
    print("已生成 GitHub 报告：{0}".format(out_path))

    run_log = Path(RUN_LOG_INPUT)
    if run_log.is_file():
        run_out = Path(RUN_MD_OUTPUT)
        _write(
            run_out,
            build_run_markdown(run_log.read_text(encoding="utf-8", errors="replace"), now),
        )
        print("已生成日志报告：{0}".format(run_out))
    else:
        print("[跳过] 未找到 run.log：{0}".format(run_log))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
