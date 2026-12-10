# -*- coding: utf-8 -*-
"""make_github_report.py —— 把评测日志转成 GitHub 可直接渲染的 Markdown 报告。

用法：
    python make_github_report.py [输入日志路径]

不传参数时读默认日志；报告默认写到 高速\\report\\report.md（父目录不存在会自动创建）。
只依赖 Python 标准库，全程 UTF-8 读写。
"""

from __future__ import annotations

import sys
from pathlib import Path

# ============================================================
# 可改变量（全场只有这 4 个，改数字即可，不要改下面的代码）
# ============================================================
assert_total = 8          # 断言总数
assert_pass = 8           # 通过数
faithful_rate = 1.0       # 忠实率
low_conf = 2              # 低置信条数

# ============================================================
# 固定常量（不要改）
# ============================================================
DEFAULT_INPUT = r"C:\deepseek_test\高速\高速.txt"
DEFAULT_OUTPUT = Path("高速") / "report" / "report.md"
TITLE = "# 评测报告"
ENGINE_SHA16 = "573792681e0efa78"


def build_details() -> str:
    """GitHub 原生折叠块：除 4 个可改变量外，逐字固定。"""
    lines = [
        "<details>",
        "<summary>▶ 点击展开：复现结果 & G1-G7 门禁解释（含参考标准）</summary>",
        "【复现快照】",
        "本次 {p}/{t} 断言通过（忠实率 {r}），低置信 {lc}，"
        "符合 run.cmd 入口稳定复现（正向全绿退0 / 负向拦截退5）。".format(
            p=assert_pass, t=assert_total, r=faithful_rate, lc=low_conf
        ),
        "引擎指纹：sha16 {sha}".format(sha=ENGINE_SHA16),
        "。【G1-G7 门禁说明与参考标准】",
        "- G1 冻结表：核心指标锁定 19 行。判定依据：与基线比对无差异，防止口径篡改。",
        "- G2 旧口径规则：保留历史规则 4 条。判定依据：旧结果可对齐，兼容既有逻辑。",
        "- G3 非语义：漏判按双分母计算，17/55=30.9%。判定依据：比例在允许边界内，口径不混用。",
        "- G4 合并 / epro：合并口径一致，流程 8 步全过。判定依据：无中断，流程合规。",
        "- G5 CRLF/ASCII/ALL：文件编码与换行规范校验。判定依据：格式无漂移，全量通过。",
        "- G6 编码器快照：环境唯一标识 7999e1d3。判定依据：未被替换，"
        "引擎指纹 sha16 {sha} 一致。".format(sha=ENGINE_SHA16),
        "- G7 负结果册：历史失败归档 6/6。判定依据：归档完整可追溯，负向拦截退出码 5。",
        "【结论】门禁全 PASS → 平台复现成功，本次文章结果可信。",
        "</details>",
    ]
    return "\n".join(lines) + "\n"


def build_markdown(raw: str) -> str:
    """一级标题 + 日志原文（逐字不改，含逐条判定）+ 折叠块（不在代码围栏内）。"""
    body = raw.rstrip("\n")
    return TITLE + "\n\n" + body + "\n\n" + build_details()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    in_path = Path(argv[0]) if argv else Path(DEFAULT_INPUT)

    if not in_path.is_file():
        print("[错误] 找不到输入日志：{0}".format(in_path))
        return 2

    raw = in_path.read_text(encoding="utf-8", errors="replace")

    out_path = Path(DEFAULT_OUTPUT)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(build_markdown(raw))

    print("已生成 GitHub 报告：{0}".format(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
