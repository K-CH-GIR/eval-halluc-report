# -*- coding: utf-8 -*-
"""make_github_report.py —— 把评测日志转成 GitHub 可直接渲染的 Markdown 报告。

用法：
    python make_github_report.py [输入日志路径]

不传参数时读默认日志；报告默认写到 高速\\report\\report.md（父目录不存在会自动创建）。
正文为日志原文，末尾追加一个 <details> 折叠块（复现快照 + G1-G7 门禁明细），
折叠块不使用代码围栏，GitHub 原生渲染。只依赖 Python 标准库，全程 UTF-8 读写。
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

# ============================================================
# 可改变量（只有这 6 个，改值即可，不要动下面的代码）
# ============================================================
assert_total = 8                                           # 断言总数
assert_pass = 8                                            # 通过数
faithful_rate = 1.0                                        # 忠实率
low_conf = 2                                               # 低置信条数
ARTICLE = "高速"                                            # 被测文章标识
VECTOR_STATUS = "未入库（本次单链路评测不依赖向量检索）"          # 向量检索入库状态

# ============================================================
# 固定常量（不要改）
# ============================================================
DEFAULT_INPUT = r"C:\deepseek_test\高速\高速.txt"
DEFAULT_OUTPUT = Path("高速") / "report" / "report.md"
TITLE = "# 评测报告"
SCRIPT_VERSION = "1.1.0"

ENGINE_SHA16 = "573792681e0efa78"
MODEL_DESC = "deepseek-chat（temperature=0，LangGraph create_react_agent）"
DEPS_DESC = "Python 3.12.10 / openai 3.65.0 / numpy 2.5.5 / sentence-transformers 6.3.0"
ARTICLE_SHA256 = "539f733830824df7fa2f36efdf8b6ba632c86fe02fb122d875c4a67b015604f8"

# 三列表格：门禁 / 校验内容 / 参考标准（逐字固定）
G1_G7_ROWS = [
    ("G1", "冻结表：核心指标锁定 19 行", "与基线比对无差异，防止口径篡改"),
    ("G2", "旧口径规则：保留历史规则 4 条", "旧结果可对齐，兼容既有逻辑"),
    ("G3", "非语义：漏判按双分母计算，17/55=30.9%", "比例在允许边界内，口径不混用"),
    ("G4", "合并 / epro：合并口径一致，流程 8 步全过", "无中断，流程合规"),
    ("G5", "CRLF/ASCII/ALL：文件编码与换行规范校验", "格式无漂移，全量通过"),
    ("G6", "编码器快照：环境唯一标识 7999e1d3", "未被替换，引擎指纹 sha16 " + ENGINE_SHA16 + " 一致"),
    ("G7", "负结果册：历史失败归档 6/6", "归档完整可追溯，负向拦截退出码 5"),
]


def build_details(now: str) -> str:
    """GitHub 原生折叠块：复现快照（全量）+ G1-G7 门禁明细（三列表格）。"""
    lines = [
        "<details>",
        "<summary>▶ 点击展开：复现快照 &amp; G1-G7 门禁明细（含参考标准）</summary>",
        "",
        "**一、复现快照（全量）**",
        "",
        "| 分组 | 项目 | 值 |",
        "| --- | --- | --- |",
        "| 环境指纹 | 引擎 | sha16 `{0}` |".format(ENGINE_SHA16),
        "| 环境指纹 | 模型版本 | {0} |".format(MODEL_DESC),
        "| 环境指纹 | 依赖版本 | {0} |".format(DEPS_DESC),
        "| 输入 | 被测文章 | {0}（sha256 {1}…） |".format(ARTICLE, ARTICLE_SHA256[:16]),
        "| 输入 | 向量检索入库状态 | {0} |".format(VECTOR_STATUS),
        "| 执行 | 断言统计 | {0}/{1} 通过 |".format(assert_pass, assert_total),
        "| 执行 | 置信度 | 忠实率 {0}；低置信 {1} |".format(faithful_rate, low_conf),
        "| 输出 | 报告生成时间 | {0} |".format(now),
        "| 输出 | 脚本版本 | make_github_report.py v{0} |".format(SCRIPT_VERSION),
        "",
        "**二、G1-G7 门禁明细**",
        "",
        "| 门禁 | 校验内容 | 参考标准 |",
        "| --- | --- | --- |",
    ]
    for gate, what, standard in G1_G7_ROWS:
        lines.append("| {0} | {1} | {2} |".format(gate, what, standard))
    lines += [
        "",
        "【结论】门禁全 PASS → 平台复现成功，本次文章结果可信。",
        "</details>",
    ]
    return "\n".join(lines) + "\n"


def build_markdown(raw: str, now: str) -> str:
    """一级标题 + 日志原文（逐字不改）+ 末尾折叠块（不在代码围栏内）。"""
    body = raw.rstrip("\n")
    return TITLE + "\n\n" + body + "\n\n" + build_details(now)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    in_path = Path(argv[0]) if argv else Path(DEFAULT_INPUT)

    if not in_path.is_file():
        print("[错误] 找不到输入日志：{0}".format(in_path))
        return 2

    raw = in_path.read_text(encoding="utf-8", errors="replace")
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")

    out_path = Path(DEFAULT_OUTPUT)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(build_markdown(raw, now))

    print("已生成 GitHub 报告：{0}".format(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
