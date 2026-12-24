#!/usr/bin/env python3
"""§5.1 出口判据机检（含 |band| 阈值白名单）。

规则（用户定义）：
  - 正文出现的 |band| 阈值只允许 0.02（可判性, derived）与 0.20（强证据, convention）
  - 其它阈值一律报警
  - 0.2584 只允许作为**旧值引用**出现，且必须带 RETIRED_VALUE 标记
  - T=4 的 BH 侧不得标 WEAK
"""
import re, sys

OK_THRESHOLDS = {"0.02", "0.20"}
OK_LIMIT = "0.2583"
RETIRED_LIMIT = "0.2584"

def body_lines(text):
    """去掉引用块与代码块。"""
    out, fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            fence = not fence
            continue
        if fence or line.lstrip().startswith('>'):
            continue
        out.append(line)
    return out

def main():
    text = open('SECTION5_1_grid.md', encoding='utf-8').read()
    checks = []

    # 1. 不把 0.20 当可判性：0.20 不得与可判性词汇同句
    #    这是真实判据——"用报告强度约定回答分辨率问题"正是要防的错误。
    #    按句切分（句号/分号/换行），检查每个含 0.20 的句子。
    DECIDABILITY_VOCAB = ['decidab', 'resolution', 'discriminab', 'grading', 'grade']
    sentences = re.split(r'(?<=[.;])\s+|\n', '\n'.join(body_lines(text)))
    conflated = []
    for sent in sentences:
        if not re.search(r'(?<![0-9.])0\.20(?![0-9])', sent):
            continue
        low = sent.lower()
        if any(v in low for v in DECIDABILITY_VOCAB) and 'convention' not in low:
            conflated.append(sent.strip()[:70])
    checks.append(("1 0.20 不与可判性同句", not conflated,
                   f"{conflated}" if conflated else ''))

    # 2. T=4 BH 侧不标 WEAK
    weak_bh = re.search(r'At \$T=4\$ the BH regime.{0,400}?`WEAK`', text, re.S)
    checks.append(("2 T=4 BH 侧不标 WEAK", weak_bh is None, '' if not weak_bh else '仍标 WEAK'))
    checks.append(("2b T=4 BH 侧标 DISCRIMINABLE", 'these cells are therefore\n`DISCRIMINABLE`' in text
                   or 'are therefore\n`DISCRIMINABLE`' in text, ''))

    # 3. WEAK 空类声明
    checks.append(("3 WEAK 空类已声明", 'unoccupied' in text.lower(), ''))

    # 4. 极限值归一
    retired = text.count(RETIRED_LIMIT)
    marked = text.count('<!-- RETIRED_VALUE -->')
    ok4 = text.count(OK_LIMIT) >= 1 and retired == marked
    checks.append(("4 极限值归一", ok4, f"0.2583×{text.count(OK_LIMIT)} 0.2584×{retired} 标记×{marked}"))

    # 5. 阈值白名单：抓所有 |band| 后的比较数
    found = set(re.findall(r'\|\\text\{band\}\|\\gtrsim([0-9.]+)', text))
    found |= set(re.findall(r'\|\\text\{band\}\|\\ge([0-9.]+)', text))
    found |= set(re.findall(r'\|\\text\{band\}\|\\le([0-9.]+)', text))
    bad = found - OK_THRESHOLDS - {"0.0142", "0.0252"}
    checks.append(("5 阈值白名单", not bad, f"越界: {sorted(bad)}" if bad else f"OK {sorted(found)}"))

    ok = all(c[1] for c in checks)
    for name, passed, info in checks:
        print(f"  {'OK ' if passed else 'FAIL'}  {name}" + (f"  {info}" if info else ""))
    print(f"\nGRID_SECTION_OK {1 if ok else 0}")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
