#!/usr/bin/env python3
"""图件闸（HARD，rc=1）：五条，全部读**源 md + 文件系统**，不读 tex。

① 孤儿图件：`fig*` 文件必须都在正文里被 `![alt](path)` 引用
② 图未被引用：每个图块必须被正文引一次以上
③ 编号连续：caption 的 `Figure N.` 必须是 1..N 且按块序；首次引用序也必须是 1..N
④ 格式：扩展名 ∈ {pdf, eps}；png 仅在 pHYs dpi ≥ 600 时放行（线条图优先矢量）
⑤ 版面序：图块行号必须**晚于**它的首次引用句行号

为什么 ⑤ 与 ③ 是两回事：LaTeX 的 figure 是浮动体，**不会**出现在定义点之前。
若源里图块写在引用句之前，成稿里图会先于文字出现——CE 的 "cited in order" 在源里
通过、在印刷页上错。③ 管编号序，⑤ 管版面序。

为什么读源不读 tex：数 tex 里的 `\\includegraphics` 会让"检查"变成"看产物"，
而产物是同一个转换器生成的——那是自指。strip_meta 那次全绿就是这么来的。

用法：python3 assert_figures.py <md_dir> [--selftest]
"""
import os
import re
import struct
import sys
import zlib

import md2tex

def md_files(md_dir):
    """按 §1..§8 的阅读序返回文件名（实际名形如 SECTION6_results.md）。"""
    found = {}
    for x in sorted(os.listdir(md_dir)):
        m = re.match(r"SECTION(\d+).*\.md$", x)
        if m:
            found[int(m.group(1))] = x
    return [found[k] for k in sorted(found)]
FIG_EXT = (".pdf", ".eps", ".png")
CIT = re.compile(r"Fig(?:ure)?s?\.?\s*((?:\d+)(?:\s*(?:,|and|&|–|-)\s*\d+)*)")


def png_dpi(path):
    d = open(path, "rb").read()
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    i = 8
    while i + 8 <= len(d):
        ln = int.from_bytes(d[i:i + 4], "big")
        typ = d[i + 4:i + 8]
        if typ == b"pHYs":
            x = int.from_bytes(d[i + 8:i + 12], "big")
            unit = d[i + 16]
            return round(x * 0.0254) if unit == 1 else None
        if typ == b"IDAT":
            return None
        i += 12 + ln
    return None


def collect(md_dir):
    """按阅读序收集：图块（文件、编号、行号）与引用（编号、行号）。"""
    figs, cits = [], []
    for name in md_files(md_dir):
        path = os.path.join(md_dir, name)
        blocks = md2tex.convert_file(path, name)
        lines = md2tex.strip_meta(path, open(path, encoding="utf-8").read().splitlines())
        for b in blocks:
            if b[0] == "figure":
                figs.append(dict(file=name, path=b[1], no=b[4], ln=b[5]))
        for k, ln in enumerate(lines, 1):
            t = ln.strip()
            # caption 行（`*Figure N.`）自己会命中 CIT，必须排除；`![` 行同理
            if t.startswith(("*Figure ", "![")):
                continue
            for m in CIT.finditer(ln):
                for part in re.split(r"\s*(?:,|and|&)\s*", m.group(1)):
                    rng = re.match(r"^(\d+)\s*[–-]\s*(\d+)$", part.strip())
                    nums = ([int(x) for x in range(int(rng.group(1)), int(rng.group(2)) + 1)]
                            if rng else [int(part)] if part.strip().isdigit() else [])
                    for n in nums:
                        cits.append(dict(file=name, no=n, ln=k))
    return figs, cits


def run(md_dir, quiet=False):
    figs, cits = collect(md_dir)
    bad = []

    # ④ 格式（先做：孤儿与编号都以"合法图件"为前提）
    for f in figs:
        p = os.path.join(md_dir, f["path"])
        ext = os.path.splitext(p)[1].lower()
        if not os.path.exists(p):
            bad.append("④ 图件不存在：%s（%s）" % (f["path"], f["file"]))
            continue
        if ext in (".pdf", ".eps"):
            continue
        if ext == ".png":
            d = png_dpi(p)
            if d is None or d < 600:
                bad.append("④ %s 是栅格且 dpi=%s（png 仅在 ≥600 dpi 时放行；线条图请出矢量 pdf/eps）"
                           % (f["path"], d))
            continue
        bad.append("④ %s 扩展名不在 %s 内" % (f["path"], "/".join(FIG_EXT)))

    # ① 孤儿
    on_disk = sorted(x for x in os.listdir(md_dir)
                     if x.startswith("fig") and os.path.splitext(x)[1].lower() in FIG_EXT)
    used = {f["path"] for f in figs}
    for x in on_disk:
        if x not in used:
            bad.append("① 孤儿图件：%s 在目录里但没有被任何 `![alt](path)` 引用" % x)

    # ② 未被引用
    cited = {c["no"] for c in cits}
    for f in figs:
        if f["no"] not in cited:
            bad.append("② Fig. %s 从未在正文被引用（块在 %s:%s）"
                       % (f["no"], f["file"], f["ln"]))

    # ③ 首次引用序 + caption 编号
    seq, seen = [], set()
    for c in cits:
        if c["no"] not in seen:
            seen.add(c["no"])
            seq.append(c["no"])
    if seq != list(range(1, len(seq) + 1)):
        bad.append("③ 首次引用序不是 1..N：%s" % seq)
    nos = [f["no"] for f in figs]
    if None in nos or nos != list(range(1, len(nos) + 1)):
        bad.append("③ caption 编号不是 1..N 且按块序：%s" % nos)

    # ⑤ 版面序：块行必须晚于首次引用行
    first = {}
    for c in cits:
        first.setdefault(c["no"], c)
    for f in figs:
        c = first.get(f["no"])
        if not c:
            continue
        if c["file"] != f["file"]:
            idx = lambda n: int(re.match(r"SECTION(\d+)", n).group(1))
            if idx(c["file"]) > idx(f["file"]):
                bad.append("⑤ Fig. %s 的首次引用在 %s，图块却在更早的 %s"
                           % (f["no"], c["file"], f["file"]))
        elif f["ln"] <= c["ln"]:
            bad.append("⑤ Fig. %s 的图块（%s:%d）不晚于首次引用（:%d）：LaTeX 不会把图提到定义点之前"
                       % (f["no"], f["file"], f["ln"], c["ln"]))

    if not quiet:
        for b in bad:
            print("FAIL " + b)
        print("FIGURES %d  CITATIONS %d  FAIL %d" % (len(figs), len(cits), len(bad)))
        print("FIGURES_OK %d" % (0 if bad else 1))
    return not bad


# ------------------------------------------------------------------ 自检
def _mk_png(path, dpi=None):
    def chunk(t, d):
        return (struct.pack(">I", len(d)) + t + d
                + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF))
    out = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
    if dpi:
        ppm = int(round(dpi / 0.0254))
        out += chunk(b"pHYs", struct.pack(">IIB", ppm, ppm, 1))
    out += chunk(b"IDAT", zlib.compress(b"\x00\x00")) + chunk(b"IEND", b"")
    open(path, "wb").write(out)


BASE = """## 6.1 The handover point

We report the locus (Fig. 1).

%(bench)s

Later (Fig. 2).

%(bsecond)s
"""


def _fixture(d, bench_after=True, drop_cite=False, swap=False, orphan=False, raster=False):
    for f in os.listdir(d):
        os.remove(os.path.join(d, f))
    if raster:
        _mk_png(os.path.join(d, "figZ_one.png"), dpi=150)
        one = "![a](figZ_one.png)\n\n*Figure 1. First panel.*\n"
    else:
        open(os.path.join(d, "figZ_one.pdf"), "wb").write(b"%PDF-1.4\n")
        one = "![a](figZ_one.pdf)\n\n*Figure 1. First panel.*\n"
    open(os.path.join(d, "figZ_two.pdf"), "wb").write(b"%PDF-1.4\n")
    two = "![b](figZ_two.pdf)\n\n*Figure 2. Second panel.*\n"
    c1, c2 = "We report the locus (Fig. 1).", "Later (Fig. 2)."
    if drop_cite:
        c1 = "We report the locus."
    if swap:
        c1, c2 = "We report the locus (Fig. 2).", "Later (Fig. 1)."
    body = BASE % dict(bench=one, bsecond=two)
    # 需要把图块挪到引用句之前时，直接改排版
    if not bench_after:
        body = BASE % dict(bench="", bsecond=two)
        body = body.replace('## 6.1 The handover point\n', '## 6.1 The handover point\n\n' + one + '\n')
    body = body.replace("We report the locus (Fig. 1).", c1).replace("Later (Fig. 2).", c2)
    open(os.path.join(d, "SECTION6_results.md"), "w", encoding="utf-8").write(body)
    if orphan:
        open(os.path.join(d, "figZ_orphan.pdf"), "wb").write(b"%PDF-1.4\n")


def selftest():
    import tempfile
    d = tempfile.mkdtemp(prefix="figtest-")
    cases = [
        ("基线（应为绿）", dict(), True),
        ("⑤ 图块挪到引用句之前", dict(bench_after=False), False),
        ("② 删掉一处引用", dict(drop_cite=True), False),
        ("③ 首次引用序颠倒", dict(swap=True), False),
        ("① 孤儿图件", dict(orphan=True), False),
        ("④ 栅格 png 150dpi", dict(raster=True), False),
    ]
    ok_all = True
    for name, kw, want in cases:
        _fixture(d, **kw)
        got = run(d, quiet=True)
        tag = "OK" if got == want else "MISMATCH"
        if got != want:
            ok_all = False
        print("  %-28s 期望 %s 实得 %s  %s" % (name, want, got, tag))
    print("FIG_SELFTEST_OK %d" % (1 if ok_all else 0))
    return ok_all


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        sys.exit(0 if selftest() else 1)
    if len(sys.argv) < 2:
        print("usage: assert_figures.py <md_dir> [--selftest]")
        sys.exit(2)
    sys.exit(0 if run(sys.argv[1]) else 1)
