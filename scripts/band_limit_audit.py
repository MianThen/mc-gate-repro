#!/usr/bin/env python3
"""|band| 极限与阈值的**唯一来源**。

背景：0.2583 与 0.2584 曾在两份文档里同时存在（同一个量的两位小数印刷差）。
§7.5 的 BOUNDARY 规则说"在印刷精度上未被确定的判据不算满足"——所以不能挑一个，必须重算。

本脚本重算并输出：
  1. |band|(rho->1) 的解析极限（teff 被钳到 1，只剩 z_q 项）
  2. 两个阈值反解：|band|=0.02（可判性，derived）、|band|=0.20（强证据，convention）
  3. 空类检查：落在 [0.02, 0.20) 的格数——若为 0，则 WEAK 是空类

用法：python3 band_limit_audit.py [--selftest]
"""
import math, sys

# --- 无 scipy 依赖：Acklam 有理逼近 + 二分反解 -----------------------------
def norm_ppf(p):
    """标准正态分位数（Acklam 2003），精度 ~1e-9。"""
    if p <= 0.0 or p >= 1.0:
        raise ValueError("p must be in (0,1)")
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow, phigh = 0.02425, 1 - 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / \
               ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    if p > phigh:
        q = math.sqrt(-2 * math.log(1 - p))
        return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / \
                ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1)
    q = p - 0.5
    r = q * q
    return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / \
           (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1)


def brentq(f, a, b, tol=1e-12, maxiter=200):
    """二分 + 二分法混合（Brent 简化版），f(a)*f(b)<0。"""
    fa, fb = f(a), f(b)
    if fa == 0: return a
    if fb == 0: return b
    if fa * fb > 0:
        raise ValueError(f"brentq: f(a)={fa}, f(b)={fb} 同号")
    for _ in range(maxiter):
        m = 0.5 * (a + b)
        fm = f(m)
        if abs(b - a) < tol or fm == 0:
            return m
        if fa * fm < 0:
            b, fb = m, fm
        else:
            a, fa = m, fm
    return 0.5 * (a + b)


K_SCALE = 7.099295739719547
K_P = 50.4
Q = 0.05
N = 266
M_OF_RHO = [(0.0,0.0488),(0.1,0.1040),(0.2,0.2005),(0.3,0.2997),(0.4,0.3994),
            (0.5,0.5000),(0.6,0.5986),(0.7,0.6991),(0.8,0.7970),(0.9,0.8979)]

def teff(T, m):
    return min(max(T / (1.0 + (T - 1.0) * m), 1.0), T)

def dsr_thr(te, N, q):
    return K_SCALE * (math.sqrt(2.0 * math.log(te) / N) + norm_ppf(1.0 - q) / math.sqrt(N - 1))

def bh_thr(T, N, q):
    return norm_ppf(1.0 - q / T) / math.sqrt(N / K_P)

def m_of_rho(rho):
    if rho >= 0.9:
        return 0.8979 + (rho - 0.9) * (1.0 - 0.8979) / 0.1
    for (r0, m0), (r1, m1) in zip(M_OF_RHO, M_OF_RHO[1:]):
        if r0 <= rho <= r1:
            return m0 + (rho - r0) * (m1 - m0) / (r1 - r0)
    return rho

def band(T, rho):
    return dsr_thr(teff(T, m_of_rho(rho)), N, Q) - bh_thr(T, N, Q)

def band_limit(T):
    """rho -> 1 的解析极限：teff 钳到 1，dsr 项只剩 z_q/sqrt(N-1)。"""
    return dsr_thr(1.0, N, Q) - bh_thr(T, N, Q)

def main():
    t = 4
    lim = abs(band_limit(t))
    print(f"|band|(T={t}, rho->1) = {lim:.10f}")
    print(f"  四位小数 = {lim:.4f}")
    print(f"  五位小数 = {lim:.5f}")

    # 反解
    r20 = brentq(lambda r: band(t, r) + 0.20, 0.9, 1.0)
    r02 = brentq(lambda r: band(t, r) + 0.02, 0.5, 1.0)
    rstar = brentq(lambda r: band(t, r), 0.5, 1.0)
    print(f"\nrho(|band|=0.20) = {r20:.6f}")
    print(f"rho(|band|=0.02) = {r02:.6f}")
    print(f"rho*             = {rstar:.6f}")

    # 空类检查（T=4 的 BH 侧）
    print(f"\nT=4 BH 侧 |band| 在 [rho*, 1) 上的范围：")
    print(f"  最小 = |band(rho*)| = {abs(band(t, rstar + 1e-9)):.6f}")
    print(f"  最大 = {lim:.6f}")
    occupied = abs(band(t, rstar + 1e-9)) < 0.02
    print(f"  WEAK (0.02 <= |band| < 0.20) 在 T=4 BH 侧是否非空: {occupied}")

    # 全网格空类检查
    weak_cells = []
    for T in (4, 20, 100):
        for i in range(0, 101):
            rho = i / 100.0
            v = abs(band(T, rho))
            if 0.02 <= v < 0.20:
                weak_cells.append((T, rho, v))
    print(f"\n全网格落在 [0.02, 0.20) 的格数 = {len(weak_cells)}")
    print(f"  -> WEAK 类在当前网格上{'非空' if weak_cells else '为空'}")

    # 自检
    ok = (
        abs(lim - 0.2583) < 5e-5
        and abs(r20 - 0.988331) < 1e-5
        and abs(rstar - 0.787459) < 1e-5
        and abs(band(t, 0.885) + 0.071568) < 1e-5
    )
    print(f"\nBAND_LIMIT_OK {1 if ok else 0}  |band|(rho->1)={lim:.4f} rho(0.20)={r20:.6f} rho*={rstar:.6f} band(0.885)={band(t,0.885):+.6f}")
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
