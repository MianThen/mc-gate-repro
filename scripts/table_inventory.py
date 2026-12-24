#!/usr/bin/env python3
"""表块清单：用 md2tex 自己的解析器数表块/数 caption，并给出**每个**表块的身份。

为什么不用 `grep -c '^|'`：那样会把 `strip_meta` 会剥掉的元数据段表（大量
`引用|目标|状态` 记账表）算进来，于是得到"41 块 / 17 无 caption"这种既不是
渲染块数、也不是实际缺口的口径。口径只有一处可信：`md2tex.convert_file()`
返回的 `('table', colspec, header, body, caption)` 块。

用法：
    python3 table_inventory.py .            # 打印全量清单（file | caption | 表头）
    python3 table_inventory.py . --uncap    # 只列无 caption 的
    python3 table_inventory.py . --check    # 断言无 caption 的集合 == DECLARED（见下）

`--check` 的意义：显式声明"哪些表**故意**不带 caption 及为什么"，于是任何
新增的无 caption 表、或某张表意外丢失 caption，都会被身份级地抓出来
（比"总数 == 3"强：总数判据说不出是哪一张）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import md2tex  # noqa: E402

ORDER = ['ABSTRACT.md',
         'SECTION1_introduction.md', 'SECTION2_positioning.md', 'SECTION3_estimators.md',
         'SECTION4_design.md', 'SECTION5_1_grid.md', 'SECTION5_2_determinism.md',
         'SECTION5_3_dgp.md', 'SECTION5_4_budget.md', 'SECTION5_5_panel_accounting.md',
         'SECTION5_6_two_tracks.md', 'SECTION6_results.md', 'SECTION7_verification.md',
         'SECTION8_discussion.md']

# 故意不带 caption 的表：身份 = (文件, 表头首格)。理由必须写明。
DECLARED = {
    ("SECTION3_estimators.md", "symbol"): "§3.8 符号表（17 行纯术语索引，句中已指向 § 号）",
    ("SECTION5_2_determinism.md", "stream"): "§5.2.2 五条随机流；正文句内已列全，后文只用 five sub-streams 指称",
}


def blocks_in(md_dir):
    out = []
    for fn in ORDER:
        p = os.path.join(md_dir, fn)
        if not os.path.exists(p):
            continue
        for b in md2tex.convert_file(p, fn):
            if b[0] != 'table':
                continue
            header_cells = [c.strip() for c in b[2]]
            first = header_cells[0] if header_cells else '?'
            # 去掉 inline 产生的 LaTeX 外壳，便于人工比对
            first = first.replace('$', '').replace('\\', '')
            out.append((fn, first, b[4]))
    return out


def main():
    md_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    rows = blocks_in(md_dir)
    uncap = [r for r in rows if not r[2]]

    if '--check' in sys.argv:
        got = set((f, h) for f, h, c in uncap)
        want = set(DECLARED)
        extra = sorted(got - want)
        gone = sorted(want - got)
        for f, h in extra:
            print("UNCAPTIONED_UNDECLARED %s :: %s" % (f, h))
        for f, h in gone:
            print("DECLARED_BUT_CAPTIONED %s :: %s（该声明已过期，请删）" % (f, h))
        print("TABLE_BLOCKS %d  CAPTIONED %d  UNCAPTIONED %d  DECLARED %d"
              % (len(rows), len(rows) - len(uncap), len(uncap), len(DECLARED)))
        ok = not extra and not gone
        print("TABLE_INVENTORY_OK %d" % (1 if ok else 0))
        return 0 if ok else 1

    show = uncap if '--uncap' in sys.argv else rows
    for f, h, c in show:
        cap = c[:48] if c else '—'
        print("%-32s | %-46s | %s" % (f, h, cap))
    print()
    print("TABLE_BLOCKS %d  CAPTIONED %d  UNCAPTIONED %d" % (len(rows), len(rows) - len(uncap), len(uncap)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
