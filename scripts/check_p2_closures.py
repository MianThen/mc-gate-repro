#!/usr/bin/env python3
"""check_p2_closures.py — 阶段 2 点名缺陷的独立复核（不依赖正文作者的说法）。

复核对象（HANDOFF_20261118.md §6 点名的两条真实缺陷）：

  缺陷 1  §6.2 的 `straddling` 行须与 §7 的可分辨性分级互引。
           判定不只看"有没有引用"，还要看引的方向对不对：
           - §6.2 区段必须出现 §7.5 的引用；
           - 必须把 straddling 格落到 `NOT_DISCRIMINABLE`；
           - 必须写明 T=4 BH 侧是 `DISCRIMINABLE` 而非 `WEAK`
             （原待办文字要求"标 WEAK"，与 §5.1.3/§5.1.4/§7.5 相反，
              会被 check_band_thresholds.py 的 OK-2 判红，故此处断言反方向）。

  缺陷 2  §6.1 的 `measured` 锐度 0.038–0.048 须在 §7 注明来自 P2 probit 拟合。
           §7 必须同时出现：`probit`、区间端点、正确输入文件名、脚本名与逐 T 复算值。

输出末行 P2_CLOSURES_OK 1/0。任一条失败即非零退出。
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
S6 = os.path.join(HERE, "SECTION6_results.md")
S7 = os.path.join(HERE, "SECTION7_verification.md")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def strip_todo(text):
    """砍掉文末 `## 待办` 及之后的内容：待办里的文字不算正文证据。"""
    m = re.search(r"^##\s*待办\s*$", text, re.M)
    return text[: m.start()] if m else text


def body_between(text, start_pat, end_pat):
    """取从 start_pat 命中处到 end_pat 命中处之间的正文。"""
    a = re.search(start_pat, text, re.M)
    if not a:
        return ""
    b = re.search(end_pat, text[a.end():], re.M)
    return text[a.end(): a.end() + b.start()] if b else text[a.end():]


def main():
    s6 = strip_todo(read(S6))
    s7 = strip_todo(read(S7))
    hard = []

    # ---------------- 缺陷 1 ----------------
    sec62 = body_between(s6, r"^##\s*6\.2\b", r"^##\s*6\.3\b")
    if not sec62:
        hard.append("缺陷1: 取不到 §6.2 区段")
    else:
        if "§7.5" not in sec62:
            hard.append("缺陷1: §6.2 正文未引用 §7.5")
        if "NOT_DISCRIMINABLE" not in sec62:
            hard.append("缺陷1: §6.2 未把 straddling 格落到 NOT_DISCRIMINABLE")
        if "DISCRIMINABLE" not in sec62.replace("NOT_DISCRIMINABLE", ""):
            hard.append("缺陷1: §6.2 未写明 T=4 BH 侧是 DISCRIMINABLE")
        if "WEAK" not in sec62:
            hard.append("缺陷1: §6.2 未处理 WEAK（须说明 WEAK 定义于 §7.5 且在本网格为空）")
        # 反方向断言：不得出现"T=4 …标 WEAK"的落笔
        if re.search(r"T\s*=\s*4[^。.]{0,40}标\s*`?WEAK", sec62):
            hard.append("缺陷1: §6.2 仍把 T=4 标成 WEAK（与 §5.1.3 相反）")

    # ---------------- 缺陷 2 ----------------
    if "probit" not in s7.lower():
        hard.append("缺陷2: §7 无 probit")
    for tok in ("0.038", "0.048"):
        if tok not in s7:
            hard.append("缺陷2: §7 缺区间端点 %s" % tok)
    for tok in ("summary_p2.csv", "p2_probit_fit.py"):
        if tok not in s7:
            hard.append("缺陷2: §7 未点名来源 %s" % tok)
    for tok in ("0.0398", "0.0480", "0.0376"):
        if tok not in s7:
            hard.append("缺陷2: §7 缺逐 T 复算值 %s" % tok)
    if "PROBIT_FIT_OK" not in s7:
        hard.append("缺陷2: §7 未给出机检落点 PROBIT_FIT_OK")

    # ---------------- 配套：脚本自身可运行 ----------------
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(HERE, "p2_probit_fit.py")],
                       capture_output=True, text=True)
    if "PROBIT_FIT_OK 1" not in r.stdout:
        hard.append("配套: p2_probit_fit.py 未退出 PROBIT_FIT_OK 1")

    for h in hard:
        print("HARD", h)
    print("P2_CLOSURES_OK %d" % (0 if hard else 1))
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
