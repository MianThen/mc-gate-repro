#!/usr/bin/env python3
"""PDF 文本层探针：只读产物 PDF，不读源。

为什么要独立一道闸：有些缺陷**只在渲染结果里存在**——md 里对、tex 里对、PDF 里错。
2026-12-22 实测两例：§5.2.1 的键定义印成一行 LaTeX 源码（`\\{\\}kappa=(...`）；
更早的 `PENDING:DOI` 占位符与 fig 编号丢失。

分工（三层，各管一半）：
  tex 层    md2tex 的 HARD：被转义的 LaTeX 反斜杠（配额 0）
  PDF 文本层 本闸：未解析引用、占位符、转义泄漏
  视觉层    只能渲染看一眼：重叠、断行、列宽

用法：python3 assert_pdf_text.py [pdf_dir]     默认当前目录
退出码：0 = 全部命中数为 0；1 = 有命中
"""
import os
import re
import subprocess
import sys

# (名字, 正则, 为什么它是缺陷)
PATTERNS = [
    ("转义泄漏", r"\\textbackslash|\{\\?\}", "正文里出现被转义的 LaTeX（转换器把数学区当普通文本处理过）"),
    ("未解析引用", r"\?\?", "交叉引用/文献引用没有解析"),
    # 注意：不能扫裸 TODO —— 本稿正文里 "phase-2 TODO ledger" 是合法的专名，
    # 首跑就误报一次（2026-12-22）。只认占位符形态。
    ("占位符", r"PENDING|FIXME|\bTBD\b|XXX+", "占位符被印进了成稿"),
    ("表格源码", r"\\begin\{tabular\}|\\midrule|\\toprule", "表块没有转成真正的表（渲染源码外泄）"),
    # 第五类「命令残留 \cmd{」已删除（2026-12-22）：正文一旦谈论 LaTeX 命令就会命中，
    # 与本闸首跑的裸 TODO 是同一个病。这一层分不清"反斜杠泄漏"与"正文在讲反斜杠"，
    # 那是 tex 层 HARD 的活（它读 tex，不在渲染后的文本里猜）。
]

PDFS = ["paper_snjnl.pdf", "paper_article.pdf"]


def text_of(pdf):
    r = subprocess.run(["pdftotext", pdf, "-"], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return r.stdout


def main():
    pdf_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    checked = 0
    hits = []
    for name in PDFS:
        path = os.path.join(pdf_dir, name)
        if not os.path.exists(path):
            print("PDF_TEXT_MISSING %s（跳过；这不是通过，是没查）" % name)
            continue
        body = text_of(path)
        if body is None:
            print("PDF_TEXT_UNREADABLE %s（pdftotext 失败）" % name)
            hits.append((name, "不可读", 0, []))
            continue
        checked += 1
        for tag, pat, why in PATTERNS:
            ms = list(re.finditer(pat, body))
            if not ms:
                continue
            samples = []
            for m in ms[:3]:
                a = max(0, m.start() - 40)
                samples.append(body[a:m.end() + 40].replace("\n", " ").strip())
            hits.append((name, tag, len(ms), samples))
            print("PDF_TEXT_FAIL [%s] %s：%d 处 —— %s" % (name, tag, len(ms), why))
            for s in samples:
                print("    …%s…" % s)
    total = sum(n for _, _, n, _ in hits)
    # 打印"查了多少对象"：绿也分"查过没问题"与"没东西可查"（用户 2026-12-22 的要求）
    print("PDF_TEXT_OK %d（%d 个 PDF，%d 个模式，命中 %d）"
          % (0 if total else 1, checked, len(PATTERNS), total))
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
