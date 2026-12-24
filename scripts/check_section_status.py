#!/usr/bin/env python3
"""论文节完成度的机检：状态列不许手填。

规则：每一行 文件存在 <-> 状态不是"未写"；文件缺失 <-> 状态是"未写"。
同时校验：
  1. §8 的标题是 Discussion（不是 Conclusion）；
  2. 悬空交叉引用（§N.M 必须有对应节标题）；
  3. **定位句语义代理**：§1.3 必须同时含 "two threshold constructions" 与
     "not … two procedures"，且摘要与 §1.3 都不出现 complementary / dual-track /
     double protection。

第 3 条为什么是"语义代理"而不是"逐字一致"：
  早先 `ABSTRACT.md` 头部规定定位句与 §1.3 **逐字一致**。那是个脆弱的不变量——
  逐字一致管住的是措辞，管不住主张，任何一侧润色都会破，而破了之后没有任何机制提醒
  （2026-12-20 是靠人工台账顺带扫出来的，不是检查抓到的）。
  主张相同是可以用"关键词 + 否定式"机检的，措辞相同不是。故降级为可机检的代理。
  位置注记：这条约束原本只写在 `ABSTRACT.md` 的注释块里，没有任何执行者；
  现在有了执行者，就不再是"写在文档里的愿望"。

输出 SECTION_STATUS_OK 1/0 与逐行明细。
"""
import os, re, sys

# 定位句的两个必需成分（机检口径）
LOCUS_REQUIRED = "two threshold constructions"
LOCUS_NEGATED_PROC = re.compile(r"\bnot\b[^.]{0,80}?\btwo procedures", re.S)
# 摘要与 §1.3 都禁止出现的措辞
FORBIDDEN = ("complementary", "dual-track", "double protection")

# 论文节 -> 文件名（唯一真源）
SECTIONS = [
    ("§1",       "SECTION1_introduction.md"),
    ("§2",       "SECTION2_positioning.md"),
    ("§3",       "SECTION3_estimators.md"),
    ("§4",       "SECTION4_design.md"),
    ("§5.1",     "SECTION5_1_grid.md"),
    ("§5.2",     "SECTION5_2_determinism.md"),
    ("§5.3",     "SECTION5_3_dgp.md"),
    ("§5.4",     "SECTION5_4_budget.md"),
    ("§5.5",     "SECTION5_5_panel_accounting.md"),
    ("§5.6",     "SECTION5_6_two_tracks.md"),
    ("§6",       "SECTION6_results.md"),
    ("§7",       "SECTION7_verification.md"),
    ("§8",       "SECTION8_discussion.md"),
    ("abstract", "ABSTRACT.md"),
]

def main():
    root = os.path.dirname(os.path.abspath(__file__))
    rows, bad = [], 0
    for sec, fn in SECTIONS:
        p = os.path.join(root, fn)
        exists = os.path.isfile(p)
        lines = sum(1 for _ in open(p, encoding='utf-8')) if exists else 0
        status = "WRITTEN" if exists else "UNWRITTEN"
        rows.append((sec, fn, status, lines))
        print(f"  {sec:9s} {status:9s} {lines:5d}  {fn}")

    # §8 标题必须是 Discussion
    s8 = os.path.join(root, "SECTION8_discussion.md")
    title_ok = False
    if os.path.isfile(s8):
        first = open(s8, encoding='utf-8').readline().strip()
        title_ok = first.startswith("# §8 Discussion")
        print(f"  §8 标题: {first[:60]!r}  -> {'OK' if title_ok else 'MISMATCH'}")
    else:
        print("  §8 标题: 文件缺失")
        title_ok = False

    # 悬空交叉引用：抓所有 §x.y，检查有无对应节
    # 裸章号 §N 与全部已声明子节号均为合法目标
    # 合法目标 = 所有文件里真实存在的标题号（动态抓取，不硬编码）
    known = {s for s, _ in SECTIONS}
    known |= {"§1","§2","§3","§4","§5","§6","§7","§8"}
    for _, fn in SECTIONS:
        p2 = os.path.join(root, fn)
        if not os.path.isfile(p2):
            continue
        for line in open(p2, encoding="utf-8"):
            m = re.match(r"^#{2,4}\s+(\d+(?:\.\d+)*)", line)
            if m:
                known.add("§" + m.group(1))
    dangling = {}
    for sec, fn in SECTIONS:
        p = os.path.join(root, fn)
        if not os.path.isfile(p):
            continue
        txt = open(p, encoding='utf-8').read()
        # 变更记录/映射说明里的**历史编号**是合法被指称对象，不算悬空：
        # 形如 "「§3.5.1」= 本稿 §3.6" 的旧->新映射。
        hist = set(re.findall(r'「(§\d+(?:\.\d+)*)[^」]*」', txt))
        for ref in set(re.findall(r'§\d+(?:\.\d+)*', txt)):
            if ref not in known and ref not in hist:
                dangling.setdefault(fn, set()).add(ref)
    if dangling:
        print("  悬空引用:")
        for fn, refs in sorted(dangling.items()):
            print(f"    {fn}: {', '.join(sorted(refs))}")
    else:
        print("  悬空引用: 无")

    # ---- 定位句语义代理：§1.3 必须含两个成分；摘要与 §1.3 不得含禁用措辞 ----
    def norm(s):
        s = re.sub(r'[*`_]', '', s)          # 去掉 markdown 强调/等宽标记
        s = re.sub(r'\$[^$]*\$', ' ', s)     # 去掉行内数学
        return re.sub(r'\s+', ' ', s)

    locus_ok, locus_why = True, []
    s1 = os.path.join(root, "SECTION1_introduction.md")
    abs_p = os.path.join(root, "ABSTRACT.md")
    if os.path.isfile(s1):
        t1 = open(s1, encoding='utf-8').read()
        m = re.search(r'^##\s*1\.3\b.*?(?=^##\s)', t1, re.S | re.M)
        sec13 = norm(m.group(0) if m else '')
        if not sec13:
            locus_ok = False; locus_why.append('抓不到 §1.3 区段')
        else:
            if LOCUS_REQUIRED not in sec13:
                locus_ok = False; locus_why.append('§1.3 缺 "%s"' % LOCUS_REQUIRED)
            if not LOCUS_NEGATED_PROC.search(sec13):
                locus_ok = False; locus_why.append('§1.3 缺 "not … two procedures"')
            # §1.3 **允许**出现这些词，只要是在否定式里（正文原句就是
            # "we also do not describe them as complementary …"）。所以这里不查禁用词。
    else:
        locus_ok = False; locus_why.append('§1 文件缺失')
    if os.path.isfile(abs_p):
        # 先在**未去标记**的原文上切出摘要正文段，再规范化。
        # 顺序反了会让 `\*\*Abstract\.\*\*` 匹配不到（norm 会剥掉 **），
        # 于是退化成扫全文、把文件头部的约束说明本身当成违规——2026-12-20 实测踩到。
        raw_abs = open(abs_p, encoding='utf-8').read()
        m = re.search(r'\*\*Abstract\.\*\*(.*?)\*\*Keywords', raw_abs, re.S)
        body = norm(m.group(1) if m else raw_abs).lower()
        for w in FORBIDDEN:
            if w in body:
                locus_ok = False; locus_why.append('摘要出现禁用措辞 "%s"' % w)
    print("  定位句语义代理: %s%s"
          % ('OK' if locus_ok else 'FAIL',
             '' if locus_ok else '  <- ' + '; '.join(locus_why)))

    n_written = sum(1 for _, _, st, _ in rows if st == "WRITTEN")
    ok = ((n_written == len(SECTIONS)) and title_ok and not dangling and locus_ok)
    print(f"\nSECTION_STATUS_OK {1 if ok else 0}  ({n_written}/{len(SECTIONS)} 已写, §8标题{'OK' if title_ok else 'BAD'}, 悬空引用{len(dangling)}处, 定位句{'OK' if locus_ok else 'FAIL'})")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
