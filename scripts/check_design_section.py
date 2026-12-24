#!/usr/bin/env python3
"""§4 出口判据机检。

关键：**排除引用块**（以 '>' 开头的行）。§4 开头的判据声明里必须写出被禁的词
（"本节不出现'足以''证明''校准正确'"），那是禁令本身，不是断言。
"""
import re, sys

def strip_quotes(text):
    """去掉引用块行（> 开头）与代码块，只留正文。"""
    out, in_fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith('```'):
            in_fence = not in_fence
            continue
        if in_fence or line.lstrip().startswith('>'):
            continue
        out.append(line)
    return '\n'.join(out)

def main():
    body = strip_quotes(open('SECTION4_design.md', encoding='utf-8').read())
    checks = []

    # 1. 无"足以/证明/校准正确"类断言
    banned = ['足以', '证明', '校准正确', '已证明', '可验证']
    hits = {w: body.count(w) for w in banned if body.count(w)}
    checks.append(("1 无证据性断言", hits == {}, hits))

    # 2. 三族 + 取值 + 671+9 + reps 齐全
    need = ['i.i.d. Gaussian', 'multivariate $t$', 'GARCH',
            '$\\nu=5$', '$\\varphi=0.98$',
            '680', '671', '199', '207', '$D$', '247',
            '2,000', '8,000', '20,000', '6,000',
            '$q=0.05$', '$N=266$', '$T\\in\\{4,20,100\\}$']
    missing = [n for n in need if n not in body]
    checks.append(("2 要素齐全", missing == [], missing))

    # 3. 9 停用格写明不可补
    checks.append(("3 停用格不可补", 'cannot be backfilled' in body, ''))

    # 4. 不写 301.635（那是 §5.5 的运行时导出量）
    checks.append(("4 不写 301.635", '301.635' not in body, ''))

    # 5. 收口句把"是否足够"交给 §5
    checks.append(("5 收口交 §5", 'is the subject of §5' in body, ''))

    ok = all(c[1] for c in checks)
    for name, passed, info in checks:
        print(f"  {'OK ' if passed else 'FAIL'}  {name}" + (f"  {info}" if info else ""))
    print(f"\nDESIGN_SECTION_OK {1 if ok else 0}")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
