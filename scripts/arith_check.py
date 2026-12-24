#!/usr/bin/env python3
"""ARITH 档复算：把"只有记录值"的数字，升成"可被机器核对"的两档。

为什么需要这一层（2026-12-20 定）：
矩阵里大量数字属 `RECORD-ONLY`——检查只断言"记录文件里有这个字符串"，
那只能抓打字错误，抓不了"把均值/插值当成比率"。但复现包里**没有逐 rep 流**，
所以既不能 REGENERATE 也不能 REPLAY。可用的中间层是：**已发表的百分比都是
整数计数之商，而分母（reps）写在记录里**。于是可以断言

    ARITH-k     存在整数 k，使 k/reps 与印刷值在印刷精度内一致
    ARITH-ratio 两个已由 ARITH-k 核定的计数之比，舍入后等于印刷的倍数

两档都**不涉及随机数**，因此比 RECORD-ONLY 强；但它们只证明"数字是计数的商"，
**不证明该计数可由给定随机流再现**（那需要 REPLAY/REGENERATE）。措辞不得升格。

容差不用魔数：由该数字自身的小数位推出 tol = 0.5 × 10^(-decimals)。
2026-12-20 的教训：`11.6%` 是 1 位小数（半宽 0.05pp），若套用 0.0005pp 会以
"容差太紧"为由假红；`464/4000` 恰好整除只是巧合，不是构造。

唯一性也断言：当计数步长 step > 2·tol 时，满足容差的整数 k 只有一个，
此时要求"恰好一个"，而不是"存在一个"——"存在"比正文的指称粗。
"""
import sys

# ---- ARITH-k：百分比 = k/reps ----
# (id, 印刷值%, 小数位, reps, 出处)
CASES_K = [
    ("fpr-L8",      1.717, 3, 6000, "P4_2_results.md §2 表（L/reps/FPR）"),
    ("fpr-L12",     1.167, 3, 6000, "P4_2_results.md §2 表（主值）+ §4 'L=12: 70 事件 / 6000 reps'"),
    ("fpr-L1",      1.900, 3, 3000, "P4_2_results.md §2 表（L=1 负向对照）"),
    ("pow-S06",    11.6,   1, 4000, "P4_2_results.md §3 表（注入 S=0.6）"),
    ("pow-S12",    62.3,   1, 4000, "P4_2_results.md §3 表（注入 S=1.2）"),
    ("pow-S18",    96.0,   1, 4000, "P4_2_results.md §3 表（注入 S=1.8）"),
    ("p4-FPR-act",  1.250, 3, 1200, "p4_4.log 行 T=4（actual）"),
    ("p4-FPR-wid",  0.417, 3, 1200, "p4_4.log 行 T=100（actual）"),
    ("p4-ch-wid",  26.333, 3, 1200, "p4_4.log 行 T=100（(b) 门槛钉 T=4）"),
    ("p4-ch-thr",   0.000, 3, 1200, "p4_4.log 行 T=100（(c) 只 4 臂）"),
    # 63× / 3.2× 的两端（同属 8000 reps 网格）
    ("div-rho353", 22.10,  2, 8000, "SECTION6:154（ρ=0.353 分歧）"),
    ("div-rho785",  0.35,  2, 8000, "SECTION6:156（ρ*=0.785 分歧）"),
    ("fpr-rho353",  0.91,  2, 8000, "SECTION6:154（ρ=0.353 门控 FPR）"),
    ("fpr-rho785",  2.90,  2, 8000, "SECTION6:156（ρ*=0.785 门控 FPR）"),
]

# ---- ARITH-ratio：倍数 = k1/k2（两个 k 都来自上面已核定的计数）----
# (id, 印刷值(倍), 小数位, 分子 case id, 分母 case id, 出处)
CASES_RATIO = [
    ("div-63x", 63.0, 0, "div-rho353", "div-rho785", "SECTION6:160 / §1.4(ii) 'a factor of 63'"),
    ("fpr-32x", 3.2,  1, "fpr-rho785", "fpr-rho353", "SECTION6:161 / §1.4(ii) 'a factor of 3.2'"),
]

# ---- 不属于本档的（必须在报告里点名，否则会被误以为覆盖）----
NOT_ARITH = [
    ("Table 6.6 的 1.962/1.702/1.433/1.365", "τ_full/τ_bh 是**解析比值**，不是计数之比；属 DERIVE 档（由 τ 公式闭式重算），强于本档"),
    ("4.13–4.15% 峰值", "是 8000 reps 下若干 ρ 的 FPR 区间，须逐点 ARITH-k；当前只逐点核，不核'区间'本身"),
    ("1.2–1.7× 半合成区间", "是若干格 FPR 之比构成的范围，端点须先逐点 ARITH-k"),
]


def tol_of(decimals):
    return 0.5 * 10.0 ** (-decimals)


def check_k(printed, decimals, reps):
    """返回 (ok, k, detail)。断言存在且（可证时）唯一。"""
    step = 100.0 / reps
    tol = tol_of(decimals)
    k0 = int(round(printed / step))
    cands = [k for k in range(max(0, k0 - 4), k0 + 5)
             if abs(k * step - printed) <= tol + 1e-12]
    if not cands:
        return False, None, "无整数解（step=%.6f%%, tol=%.4gpp）" % (step, tol)
    # 取**最贴合**的候选，而不是区间内第一个——否则 11.6%(4000) 会报成 k=462(11.55%)
    # 而真值是 k=464(11.600%)。仍按容差判通过与否，但报告要报最贴合解。
    best = min(cands, key=lambda k: abs(k * step - printed))
    detail = "k=%d → %.6f%%（偏差 %.5fpp；步长 %.6f%%，tol %.4gpp）" % (
        best, best * step, abs(best * step - printed), step, tol)
    if step > 2 * tol:
        if len(cands) != 1:
            return False, best, detail + "，但出现 %d 个候选（应为唯一）" % len(cands)
        detail += "，唯一可证"
    else:
        detail += "，步长 < 2tol → 唯一性不可证（%d 个候选），印刷精度本身无法钉到单一计数" % len(cands)
    return True, best, detail


def verify(ids):
    """给 claim_matrix_check 用的窄接口：核对指定 case id（含其 ratio 依赖）。"""
    ks = {}
    for cid, v, dec, reps, _src in CASES_K:
        ok, k, _d = check_k(v, dec, reps)
        if not ok:
            return False, "ARITH-k %s 失败（%s）" % (cid, _d), ks
        ks[cid] = k
    want = set(ids)
    for cid, v, dec, a, b, _src in CASES_RATIO:
        if cid not in want:
            continue
        if a not in ks or b not in ks:
            return False, "ARITH-ratio %s 依赖缺失" % cid, ks
        if abs(ks[a] / ks[b] - v) > tol_of(dec) + 1e-12:
            return False, "ARITH-ratio %s：%d/%d=%.4f，正文 %.3f" % (cid, ks[a], ks[b], ks[a] / ks[b], v), ks
    for cid in want:
        if cid not in ks and not any(c[0] == cid for c in CASES_RATIO):
            return False, "ARITH：未知 case %s" % cid, ks
    return True, "ARITH 核定 %d 个 case" % len(want), ks


def main():
    ks, bad = {}, 0
    print("== ARITH-k ==")
    for cid, v, dec, reps, src in CASES_K:
        ok, k, detail = check_k(v, dec, reps)
        if ok:
            ks[cid] = k
        else:
            bad += 1
        print("%-4s %-11s %8.3f%%  %s  │ %s" % ("PASS" if ok else "FAIL", cid, v, detail, src))

    print()
    print("== ARITH-ratio（分子/分母都取自已核定的计数）==")
    for cid, v, dec, a, b, src in CASES_RATIO:
        if a not in ks or b not in ks:
            print("FAIL %-9s 依赖的计数未核定（%s / %s）" % (cid, a, b))
            bad += 1
            continue
        got = ks[a] / ks[b]
        tol = tol_of(dec)
        ok = abs(got - v) <= tol + 1e-12
        if not ok:
            bad += 1
        print("%-4s %-9s %7.3f×  = %d/%d = %.4f（tol %.3g）  │ %s"
              % ("PASS" if ok else "FAIL", cid, v, ks[a], ks[b], got, tol, src))

    print()
    print("== 明确不在本档覆盖内（防止被读成'已验证'）==")
    for what, why in NOT_ARITH:
        print("OUT-OF-SCOPE %s：%s" % (what, why))

    print()
    print("ARITH_CASES %d  ARITH_FAIL %d" % (len(CASES_K) + len(CASES_RATIO), bad))
    print("ARITH_OK %d" % (1 if bad == 0 else 0))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
