#!/usr/bin/env python3
"""p2_probit_fit.py — 复算 §6.1 的 `measured` 过渡锐度（ρ 空间）。

背景（P2 缺陷 #2）：§6.1 报告 "transition width in rho = 0.038-0.048 (all T)"，
但正文不交代来源，§7 也不交代。本脚本是那个数字的唯一落点。

输入：`summary_p2.csv` 中 run == 'A' 的 21 行（`A:null:rho_scan`），
      7 个 ρ 点 × T∈{4,20,100}，每点 4000 reps，`f_bh` = 逐 rep 判 `thr_bh > thr_dsr` 的占比。

方法：对每个 T，把 Φ⁻¹(f_bh) 对 ρ 做**无权**最小二乘直线拟合
      （即 probit 尺度上的普通最小二乘；RESULTS.md 旧文称之为"加权"，
       实测无权拟合才复现出印刷值，故以本脚本为准）。
      slope 的倒数 = 过渡带在 ρ 上的 SD；拟合线过 0.5 的 ρ = 50% 翻转点。

输出末行 PROBIT_FIT_OK 1/0，便于机检。

用法：
    python3 p2_probit_fit.py            # 打印逐 T 表 + 区间断言
    python3 p2_probit_fit.py --check    # 只打印断言结果

注意（未覆盖）：§6.1 同一张表里还有 "transition width in q, relative to q* = 19%-38%"，
来源是 RESULTS2.md §4 的几何 q 网格（q = q*×{0.60,0.75,0.90,1.00,1.15,1.35}，2000 reps），
**不是本脚本的输入**，本脚本不声称覆盖它。见 §7.4 该条 bullet 的措辞。
"""
import csv
import math
import os
import sys
from collections import defaultdict
from statistics import NormalDist

_ND = NormalDist()
ppf = _ND.inv_cdf

HERE = os.path.dirname(os.path.abspath(__file__))
SUMMARY = os.path.join(HERE, "summary_p2.csv")

# §6.1 正文印刷值的区间（供断言）；改这里等于改正文，须同步
PRINTED_LO = 0.038
PRINTED_HI = 0.048
# RESULTS.md §2.1 的逐 T 印刷值，供逐格核对
PRINTED_SD = {4: 0.0398, 20: 0.0480, 100: 0.0376}
PRINTED_X50 = {4: 0.7799, 20: 0.4860, 100: 0.2526}


def ols(xs, ys):
    """无权最小二乘：返回 (intercept, slope)。"""
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    slope = sxy / sxx
    return my - slope * mx, slope


def load_run_a():
    if not os.path.exists(SUMMARY):
        raise SystemExit("缺少输入 %s" % SUMMARY)
    by_t = defaultdict(list)
    with open(SUMMARY, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("run") != "A":
                continue
            by_t[int(row["T"])].append(
                (float(row["rho"]), float(row["f_bh"]), int(row["reps"]))
            )
    return by_t


def main(argv):
    only_check = "--check" in argv
    by_t = load_run_a()

    hard = []
    rows = []
    for T in sorted(by_t):
        pts = sorted(by_t[T])
        if len(pts) < 3:
            hard.append("T=%d 只有 %d 个 ρ 点，不足以拟合" % (T, len(pts)))
            continue
        reps = {p[2] for p in pts}
        if len(reps) != 1:
            hard.append("T=%d 的 reps 不统一：%s" % (T, sorted(reps)))
        xs = [p[0] for p in pts]
        fs = [p[1] for p in pts]
        # f_bh 落在 (0,1) 开区间内才可做 probit；端点用 1/(2n) 校正并在报告里注明
        n = next(iter(reps))
        zs = []
        clipped = 0
        for f in fs:
            if f <= 0.0 or f >= 1.0:
                clipped += 1
                f = 0.5 / n if f <= 0.0 else 1.0 - 0.5 / n
            zs.append(ppf(f))
        a, b = ols(xs, zs)
        sd = 1.0 / b
        x50 = -a / b
        rows.append(dict(T=T, n=len(pts), reps=n, slope=b, sd=sd, x50=x50, clipped=clipped))
        if T in PRINTED_SD and abs(round(sd, 4) - PRINTED_SD[T]) > 5e-5:
            hard.append("T=%d 过渡 SD 复算 %.4f != 印刷 %.4f" % (T, sd, PRINTED_SD[T]))
        if T in PRINTED_X50 and abs(round(x50, 4) - PRINTED_X50[T]) > 5e-5:
            hard.append("T=%d 50%% 翻转点复算 %.4f != 印刷 %.4f" % (T, x50, PRINTED_X50[T]))

    if not rows:
        print("PROBIT_FIT_OK 0")
        return 1

    lo = min(r["sd"] for r in rows)
    hi = max(r["sd"] for r in rows)
    if not (abs(lo - PRINTED_LO) < 5e-4 and abs(hi - PRINTED_HI) < 5e-4):
        hard.append(
            "区间复算 [%.4f, %.4f] 与 §6.1 印刷的 [%.3f, %.3f] 不符"
            % (lo, hi, PRINTED_LO, PRINTED_HI)
        )

    if not only_check:
        print("输入：summary_p2.csv  run == 'A'（A:null:rho_scan）")
        print()
        print("| T | ρ 点数 | reps | probit slope | 过渡 SD (ρ 空间) | 50% 翻转点 |")
        print("|--:|--:|--:|--:|--:|--:|")
        for r in rows:
            print(
                "| %d | %d | %d | %.3f | **%.4f** | %.4f |"
                % (r["T"], r["n"], r["reps"], r["slope"], r["sd"], r["x50"])
            )
        print()
        print("过渡 SD 区间：**%.3f–%.3f**（§6.1 印刷 %.3f–%.3f）" % (lo, hi, PRINTED_LO, PRINTED_HI))
        if any(r["clipped"] for r in rows):
            print("注：有 %d 个端点概率被 1/(2n) 校正" % sum(r["clipped"] for r in rows))

    if hard:
        for h in hard:
            print("HARD", h)
        print("PROBIT_FIT_OK 0")
        return 1
    print("PROBIT_FIT_OK 1")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
