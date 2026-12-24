#!/usr/bin/env python3
"""refresh_anchors.py — 把 `CLAIM_EVIDENCE_MATRIX.md` 里的行号提示刷新到实测位置，并生成导航侧车。

分家（2026-12-22）：
  · **判定**只读句子唯一命中（`claim_matrix_check.anchors_check`）；
  · **导航**只读本脚本产出的 `ANCHORS_HINTS.md` 与矩阵里的 `file.md:NNN` 提示。
本脚本是行号的**唯一写者**，故"生成器与人手冲突"不会进入判定链——行号错了只是导航旧了，不会红。

用法：
    python3 refresh_anchors.py            # 刷新矩阵里的行号 + 重写 ANCHORS_HINTS.md
    python3 refresh_anchors.py --dry-run  # 只报告会改几处
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import claim_matrix_check as C  # noqa: E402

HINTS = os.path.join(HERE, "ANCHORS_HINTS.md")


def locate_all():
    """rid -> [(file, (a,b), sentence)] ；顺序与 ANCHORS 一致。"""
    out = {}
    for rid, lst in C.ANCHORS.items():
        rows = []
        for (f, ps, pe) in lst:
            si, ei = C._locate(f, ps), C._locate(f, pe)
            span = None if (len(si) != 1 or len(ei) != 1) else (si[0], ei[0])
            rows.append((f, span, ps))
        out[rid] = rows
    return out


def rebuild_cell(cell, spans):
    """按顺序把 cell 里的 token 行号换成实测位置。spans 是 [(file,(a,b))...]。"""
    pos = 0

    def repl(m):
        nonlocal pos
        cnt = len(C._spec_elements(m.group(2)))
        seg = spans[pos:pos + cnt]
        pos += cnt
        if len(seg) != cnt or any(s[1] is None for s in seg):
            return m.group(0)
        parts = ["%d" % s[1][0] if s[1][0] == s[1][1] else "%d-%d" % s[1]
                 for s in seg]
        return "%s:%s" % (m.group(1), ",".join(parts))

    return C.TOKEN_RE.sub(repl, cell)


def main():
    dry = "--dry-run" in sys.argv
    md_path = os.path.join(HERE, "CLAIM_EVIDENCE_MATRIX.md")
    src = open(md_path, encoding="utf-8").read()
    C.MD_TEXT = src                 # parse_matrix 读的是模块全局，必须先设
    _, cells = C.parse_matrix()
    C.SOURCE_CELL.update(cells)
    located = locate_all()

    changed, bad = 0, []
    lines = src.splitlines(True)
    for rid, spans in located.items():
        cell = cells.get(rid)
        if cell is None:
            bad.append((rid, "矩阵里没有这一行"))
            continue
        new_cell = rebuild_cell(cell, spans)
        if new_cell != cell:
            changed += 1
            for i, l in enumerate(lines):
                if cell in l:
                    lines[i] = l.replace(cell, new_cell)
                    break
    if not dry:
        open(md_path, "w", encoding="utf-8").writelines(lines)
        with open(HINTS, "w", encoding="utf-8") as fh:
            fh.write("# ANCHORS_HINTS — 行号导航（生成物，勿手改）\n\n")
            fh.write("判定不读本表：`claim_matrix_check.py` 只查锚点句唯一命中。\n")
            fh.write("本表由 `refresh_anchors.py` 独占改写，供跳转用。\n\n")
            fh.write("| 行 | 文件 | 当前行 | 锚点句（起） |\n|---|---|---|---|\n")
            for rid in sorted(located):
                for (f, span, ps) in located[rid]:
                    where = "—（非唯一命中）" if span is None else (
                        str(span[0]) if span[0] == span[1] else "%d–%d" % span)
                    fh.write("| %s | `%s` | %s | %s |\n" % (rid, f, where, ps[:64].replace("|", "\\|")))
    print("REFRESH_ANCHORS 改动单元格 %d；提示写入 %s" % (changed, os.path.basename(HINTS)))
    for b in bad:
        print("  MISSING %s：%s" % b)
    print("REFRESH_ANCHORS_OK %d" % (1 if not bad else 0))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
