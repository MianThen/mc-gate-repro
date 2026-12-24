#!/usr/bin/env python3
"""check_phase6_metadata.py — 阶段 6（作者与伦理行政信息）的退出闸口。

`md2tex.py` 对未消标记只报 SOFT（否则整条构建线被挡住，阶段 4/7 也没法干活）。
真正的闸口在这里：**只要有一项没落定，就 `PHASE6_OK 0`**。

查六件事：
  1. `DECLARATIONS.md` 存在，且含 CE 必须的三条（Funding / Competing interests /
     Author contributions）；
  2. 源里没有 `PENDING:` / `REVIEW:` 标记；
  3. `md2tex.py` 的 `TITLE` / `AUTHOR` / `AFFIL` 三个常量不再含 `TO BE SET`；
  4. 产物 `paper_snjnl.tex` 里每条声明都以 `\\bmhead{}` 出现；
  5. 产物里没有残留的 `TO BE SET`；
  6. 产物里有 `Statements and Declarations` 总标题。

用法：
    python3 check_phase6_metadata.py            # 全查
    python3 check_phase6_metadata.py --src      # 只查源（不要求已生成 tex）

输出末行 PHASE6_OK 1/0。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DECL = os.path.join(HERE, 'DECLARATIONS.md')
MD2TEX = os.path.join(HERE, 'md2tex.py')
TEX = os.path.join(HERE, 'paper_snjnl.tex')

# CE 刊级页明文必须的三条（SG "Statements & Declarations" 段）
REQUIRED = ['Funding', 'Competing interests', 'Author contributions']


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def orcid_valid(orc):
    """ISO 7064 mod 11-2 校验。返回 (ok, 说明)。

    ORCID 写错一位不会报错，只会安静地指向别人的记录——这正是必须机检而不是目测的理由。
    """
    d = orc.replace('-', '').strip().upper()
    if len(d) != 16 or not d[:15].isdigit():
        return False, '不是 16 位数字（去掉连字符后为 %r，长度 %d）' % (d, len(d))
    total = 0
    for ch in d[:15]:
        total = (total + int(ch)) * 2
    res = (12 - total % 11) % 11
    expect = 'X' if res == 10 else str(res)
    if d[15] != expect:
        return False, '校验位应为 %s，给的是 %s' % (expect, d[15])
    return True, 'ok'


def parse_items(text):
    """按段落取 `**标题.**` 形式声明的标题清单。"""
    items = []
    cur = []
    for ln in text.splitlines():
        if ln.strip():
            cur.append(ln.strip())
        else:
            if cur:
                para = ' '.join(cur)
                m = re.match(r'^\*\*(.+?)\.\*\*', para)
                if m:
                    items.append(m.group(1).strip())
                cur = []
    if cur:
        m = re.match(r'^\*\*(.+?)\.\*\*', ' '.join(cur))
        if m:
            items.append(m.group(1).strip())
    return items


def main():
    only_src = '--src' in sys.argv
    hard = []

    # ---- 1. 源文件与必备条目 ----
    if not os.path.exists(DECL):
        hard.append('缺少 DECLARATIONS.md')
        heads = []
    else:
        src = read(DECL)
        heads = parse_items(src)
        if not heads:
            hard.append('DECLARATIONS.md 里解析不出任何 `**标题.**` 段落')
        for r in REQUIRED:
            if r not in heads:
                hard.append('缺 CE 必备声明条目：%s（现有：%s）' % (r, ', '.join(heads) or '无'))
        # ---- 2. 未消标记 ----
        for mk in ('PENDING:', 'REVIEW:'):
            if mk in src:
                ln = [i for i, l in enumerate(src.splitlines(), 1) if mk in l]
                hard.append('源里仍有未消标记 %s（行 %s）' % (mk, ln))

    # ---- 3. 题名/作者/单位/邮箱/ORCID ----
    if os.path.exists(MD2TEX):
        mt = read(MD2TEX)
        for name in ('TITLE', 'RUNHEAD', 'AUTHOR_FIRST', 'AUTHOR_LAST', 'AFFIL_ORG',
                     'AFFIL_DIV', 'AFFIL_CITY', 'AFFIL_STATE', 'AFFIL_COUNTRY',
                     'EMAIL', 'ORCID'):
            m = re.search(r"^%s\s*=\s*'([^']*)'" % name, mt, re.M)
            if not m:
                hard.append('md2tex.py 里找不到常量 %s' % name)
                continue
            val = m.group(1)
            if 'TO BE SET' in val or 'PENDING' in val:
                hard.append('%s 仍是占位符：%r' % (name, val))
        # ORCID 校验和（ISO 7064 mod 11-2）：写错一位不会报错，只会指向别人的记录。
        m = re.search(r"^ORCID\s*=\s*'([^']*)'", mt, re.M)
        if m and m.group(1).strip() and 'PENDING' not in m.group(1):
            ok, why = orcid_valid(m.group(1).strip())
            if not ok:
                hard.append('ORCID %r 校验失败：%s' % (m.group(1).strip(), why))

    # ---- 4–6. 产物侧 ----
    if not only_src:
        if not os.path.exists(TEX):
            hard.append('缺少产物 paper_snjnl.tex（先跑 md2tex.py . paper_snjnl.tex sn）')
        else:
            tex = read(TEX)
            if '\\bmhead{Statements and Declarations}' not in tex:
                hard.append('产物缺总标题 \\bmhead{Statements and Declarations}')
            for h in heads:
                if '\\bmhead{%s}' % h not in tex:
                    hard.append('产物缺条目 %s' % h)
            if 'TO BE SET' in tex:
                hard.append('产物里仍有 TO BE SET')

    for h in hard:
        print('HARD', h)
    print('PHASE6_OK %d' % (0 if hard else 1))
    return 1 if hard else 0


if __name__ == '__main__':
    sys.exit(main())
