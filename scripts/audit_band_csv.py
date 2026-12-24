#!/usr/bin/env python3
"""band.csv 的 60 行能否**独立复核**？——用包内的 m̄(ρ) 映射 + 包内公式重算，逐行判。

2026-12-22 更正：我曾断言"band.csv 无法独立复核"，理由是它没有 mean_m 列。**错。**
设计 ρ → 实测 m̄ 的映射在包里（`p1_handoff.py` 的 `M_OF_RHO` 表 + `m_of_rho()` 分段线性），
所以 60 行可以由**自己的 rho 列**重算。本条闸就是那次复核。

容差是**逐行推出来的**，不是全局常数：
    bound_i = |∂band/∂m̄|_i × 5e-5        （m̄ 的归档精度是 4 位小数，舍入半宽 5e-5）
只有残差 ≤ 该行自己的上界，才算"舍入精确解释了它"；否则那里有第二个来源。
"""
import csv
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gate_roots import band  # noqa: E402

# 与 p1_handoff.py:39-41 同源（实测 mean|corr| 关于 design ρ 的分段线性表）
M_OF_RHO = [(0.0, 0.0488), (0.1, 0.1040), (0.2, 0.2005), (0.3, 0.2997),
            (0.4, 0.3994), (0.5, 0.5000), (0.6, 0.5986), (0.7, 0.6991),
            (0.8, 0.7970), (0.9, 0.8979)]


def m_of_rho(rho):
    if rho >= 0.9:
        return 0.8979 + (rho - 0.9) * (1.0 - 0.8979) / 0.1
    for (r0, m0), (r1, m1) in zip(M_OF_RHO, M_OF_RHO[1:]):
        if r0 <= rho <= r1:
            return m0 + (rho - r0) * (m1 - m0) / (r1 - r0)
    return rho


def dband_dm(T, m, h=1e-6):
    return (band(T, m + h) - band(T, m - h)) / (2 * h)


def audit_track(d):
    """tau_binding_track.csv 自带 mean_m，可逐行复核；容差同为逐行推导。"""
    rows = list(csv.DictReader(open(os.path.join(d, "tau_binding_track.csv"), newline="", encoding="utf-8")))
    worst, over = 0.0, []
    for r in rows:
        T, m = int(float(r["T"])), float(r["mean_m"])
        got, arch = band(T, m), float(r["band"])
        resid = abs(got - arch)
        bound = abs(dband_dm(T, m)) * 5e-5 + 5e-5
        worst = max(worst, resid / bound)
        if resid > bound:
            over.append((T, r["rho"], m, arch, got, resid, bound, resid / bound))
    print("AUDIT_TRACK rows=%d  max(resid/bound) = %.2f" % (len(rows), worst))
    for o in over[:6]:
        print("  OVER T=%d rho=%s m̄=%.4f archived=%.4f recomputed=%.4f resid=%.1e bound=%.1e (%.1f×)" % o)
    return not over


HERE = os.path.dirname(os.path.abspath(__file__))


def _default_dir():
    for d in (".", os.path.join(HERE, "results"), os.path.join(HERE, "..", "results"), HERE):
        if os.path.exists(os.path.join(d, "tau_binding_track.csv")):
            return d
    return "."


def main():
    d = sys.argv[1] if len(sys.argv) > 1 else _default_dir()
    ok_track = audit_track(d)
    print("AUDIT_TRACK_OK %d" % (1 if ok_track else 0))
    rows = list(csv.DictReader(open(os.path.join(d, "band.csv"), newline="", encoding="utf-8")))
    worst_ratio, over, n = 0.0, [], 0
    for r in rows:
        T, rho = int(float(r["T"])), float(r["rho"])
        m = m_of_rho(rho)
        got = band(T, m)
        arch = float(r["band"])
        resid = abs(got - arch)
        bound = abs(dband_dm(T, m)) * 5e-5 + 5e-5      # 传播项 + band 自身的 4 位舍入
        n += 1
        ratio = resid / bound if bound else 0.0
        worst_ratio = max(worst_ratio, ratio)
        if resid > bound:
            over.append((T, rho, m, arch, got, resid, bound, ratio))
    print("AUDIT_BANDCSV rows=%d  max(resid/bound) = %.2f" % (n, worst_ratio))
    for o in over[:8]:
        print("  OVER T=%d rho=%.2f m̄=%.4f archived=%.4f recomputed=%.4f resid=%.1e bound=%.1e (%.1f×)"
              % o)
    print("AUDIT_BANDCSV_OK %d" % (1 if not over else 0))
    return 0 if (not over and ok_track) else 1


if __name__ == "__main__":
    sys.exit(main())
