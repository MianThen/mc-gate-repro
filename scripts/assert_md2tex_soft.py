#!/usr/bin/env python3
"""把 md2tex 的三条"表相关 SOFT"升成机器闸（不改 md2tex.py 本身）。

为什么要这个 wrapper：`md2tex.py:627-658` 把下面三件事都写进 `soft`——
  ① 编号表在正文中从未被引用
  ② 表块没有 caption
  ③ 表首次引用未按编号顺序
而 `soft` **不改变退出码**（正文一被改动，与正文有关的 SOFT 就退化成"需人工读输出"）。
人工读 SOFT 等于把 HARD 又变回人眼，所以这里把它机器判一遍。

用法：
    python3 assert_md2tex_soft.py [md_dir] [out.tex] [mode]
    默认 md_dir='.'、out.tex=/tmp/mcgate_assert.tex、mode='sn'

退出码：
    0  三条表相关 SOFT 全为空
    1  任一条非空（把该条原文打印出来）
    2  md2tex 自身失败（HARD）或无法解析其输出——此时**不能**判成"SOFT 为空"

边界（必须写清，否则这个闸自己会说谎）：
    * 它只判**表**相关的 SOFT；declarations 的未消标记属阶段 6/8 的待办，不在此闸范围。
    * 它判的是"md2tex 层"的三条；表格渲染是否真的正确，仍由 PDF 目视与 FRESHNESS 负责。
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# 三条表相关 SOFT 的识别子串（与 md2tex.py 中的格式串一一对应）
TABLE_SOFT_PATTERNS = [
    ("未引用", "张编号表在正文中从未被引用"),
    ("无 caption", "个表块没有 caption"),
    ("逆序", "表首次引用未按编号顺序"),
]


def main():
    md_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    out_path = sys.argv[2] if len(sys.argv) > 2 else "/tmp/mcgate_assert.tex"
    mode = sys.argv[3] if len(sys.argv) > 3 else "sn"

    r = subprocess.run([sys.executable, os.path.join(HERE, "md2tex.py"), md_dir, out_path, mode],
                       capture_output=True, text=True)
    out = r.stdout + r.stderr

    # 先确认 md2tex 自己跑通：它失败时 SOFT 列表可能不完整，此时"SOFT 为空"毫无意义。
    if r.returncode != 0:
        print("MD2TEX_RC %d（HARD 未过，本闸无法判定 SOFT，判 2）" % r.returncode)
        for line in out.splitlines():
            if line.startswith("  - ") or "MD2TEX" in line:
                print("  " + line.strip())
        return 2

    # 取 SOFT 段（两种模式打印的标题不同，统一按"行首两空格 + '- '"识别条目）
    soft_lines, in_soft = [], False
    for line in out.splitlines():
        if line.startswith("SOFT"):
            in_soft = True
            continue
        if in_soft:
            if line.startswith("  - "):
                soft_lines.append(line[4:].strip())
            elif line.strip() and not line.startswith(" "):
                in_soft = False

    # "无 caption" 有正当额度：DECLARED 里声明的那些是**故意**不带编号的。
    # 所以这一条不是要求为零，而是要求"数量 == 声明数"，且身份由 table_inventory --check 判。
    # 另两条（未引用 / 逆序）没有正当额度，必须为空。
    try:
        import table_inventory
        allowance = len(table_inventory.DECLARED)
    except Exception:
        allowance = 0

    hit = []
    for tag, pat in TABLE_SOFT_PATTERNS:
        for s in soft_lines:
            if pat not in s:
                continue
            if tag == "无 caption":
                m = re.match(r"(\d+) 个表块没有 caption", s)
                n = int(m.group(1)) if m else -1
                if n == allowance:
                    print("TABLE_SOFT_ALLOWED [无 caption] %s（声明额度 %d）" % (s, allowance))
                    continue
            hit.append((tag, s))
    others = [s for s in soft_lines if not any(p in s for _, p in TABLE_SOFT_PATTERNS)]

    print("MD2TEX_SOFT_TOTAL %d（其中表相关 %d、其余 %d）" % (len(soft_lines), len(hit), len(others)))
    for tag, s in hit:
        print("TABLE_SOFT_FAIL [%s] %s" % (tag, s))
    for s in others:
        print("SOFT_OTHER（不属本闸） %s" % s)

    if hit:
        print("MD2TEX_SOFT_OK 0")
        return 1
    print("MD2TEX_SOFT_OK 1")
    return 0


if __name__ == "__main__":
    sys.exit(main())
