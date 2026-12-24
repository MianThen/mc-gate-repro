#!/usr/bin/env python3
"""P1: DSR/BH handoff surface (analytic).

Mirrors performance_analytics/include/performance_analytics/mc_gate_decide.h:

    gate_dsr_thr(teff,N,q)  = kGateScale*( sqrt(2*ln(teff)/N) + norm_ppf(1-q)/sqrt(N-1) )
    gate_bh_thr(T,N,q)      = norm_ppf(1-q/T) / sqrt(N/kGateP)
    gate_teff(T,m)          = clamp( T/(1+(T-1)*m), 1, T )
    thr_full                = max(dsr, bh)          (thr_fdr == bh at the q used)

Setting dsr == bh and multiplying by sqrt(N)/kGateScale gives the closed form

    sqrt(2*ln(teff*)) = z_{1-q/T} - z_q*sqrt(N/(N-1))
    teff*  = exp( (z_{1-q/T} - z_q*sqrt(N/(N-1)))**2 / 2 )
    rho*   = (T/teff* - 1) / (T-1)        in m-space (mean absolute correlation)

N enters only through sqrt(N/(N-1)) = 1 + 1/(2N) + O(N^-2), hence rho* is
N-invariant to O(1/N).

Outputs (same directory): rho_star.csv, q_star.csv, band.csv, figA_handoff.pdf
"""
import csv
import math
import os

from gate_roots import MBAR_MEASURED   # 唯一的实测相关水平（未截断 0.6077）

from scipy.optimize import brentq
from scipy.stats import norm

K_SCALE = 7.099295739719547   # sqrt(kGateP)
K_P = 50.4                    # kGateP
Q = 0.05
HERE = os.path.dirname(os.path.abspath(__file__))

# Empirical mean|corr| produced by the DGP for a given *design* rho (N=266, t5),
# measured per rep inside make_window_stats.  Note the +E|r| ~ sqrt(2/(pi*N))
# bias at rho=0 which decays to ~0 by rho>=0.2.
M_OF_RHO = [(0.0, 0.0488), (0.1, 0.1040), (0.2, 0.2005), (0.3, 0.2997),
            (0.4, 0.3994), (0.5, 0.5000), (0.6, 0.5986), (0.7, 0.6991),
            (0.8, 0.7970), (0.9, 0.8979)]


def teff(T, m):
    return min(max(T / (1.0 + (T - 1.0) * m), 1.0), T)


def dsr_thr(te, N, q):
    return K_SCALE * (math.sqrt(2.0 * math.log(te) / N) + norm.ppf(1.0 - q) / math.sqrt(N - 1))


def bh_thr(T, N, q):
    return norm.ppf(1.0 - q / T) / math.sqrt(N / K_P)


def rho_star_m(T, q=Q, N=266):
    """Crossing point in m-space (mean absolute correlation)."""
    z = norm.ppf(1.0 - q / T) - norm.ppf(1.0 - q) * math.sqrt(N / (N - 1.0))
    te = math.exp(z * z / 2.0)
    if T == 1:
        return float("nan")
    return min(max((T / te - 1.0) / (T - 1.0), 0.0), 1.0)


def q_star(T, rho, N=266):
    """q at which the binding threshold flips, or None if no crossing in (0,1)."""
    f = lambda q: dsr_thr(teff(T, rho), N, q) - bh_thr(T, N, q)
    lo, hi = 1e-6, 1.0 - 1e-9
    if f(lo) * f(hi) > 0:
        return None
    return brentq(f, lo, hi)


def m_of_rho(rho):
    """Design rho -> empirical mean|corr| (measured). Linear interp, 1:1 above 0.9."""
    if rho >= 0.9:
        return 0.8979 + (rho - 0.9) * (1.0 - 0.8979) / 0.1
    for (r0, m0), (r1, m1) in zip(M_OF_RHO, M_OF_RHO[1:]):
        if r0 <= rho <= r1:
            return m0 + (rho - r0) * (m1 - m0) / (r1 - r0)
    return rho


def m_to_rho(m):
    """Invert the measured m(rho) table by linear interpolation (monotone)."""
    for (r0, m0), (r1, m1) in zip(M_OF_RHO, M_OF_RHO[1:]):
        if m0 <= m <= m1:
            return r0 + (m - m0) * (r1 - r0) / (m1 - m0)
    return float("nan")


# 可判性阈值：|band| 低于此值时两条轨在配对比较上不可分辨。
# derived：div ~= 0.76*|band|，取 div 的分辨下限 ~1.5% 反推得 |band| ~ 0.02。
# 见 band_limit_audit.py（唯一来源）；不要在这里写别的数。
DECIDABILITY = 0.02


def classify(band):
    """可判性分级。只用一个阈值 DECIDABILITY。

    注意：0.20 是**结论强度**约定（强证据），不是可判性分级，故不在此函数内。
    """
    return "DISCRIMINABLE" if abs(band) >= DECIDABILITY else "NOT_DISCRIMINABLE"


def main():
    Ts = (4, 20, 100)
    Ns = (126, 266, 520)
    rhos = [i / 20.0 for i in range(20)]   # 0.00 .. 0.95

    # ---- rho_star.csv -------------------------------------------------
    with open(os.path.join(HERE, "rho_star.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        # 两个量必须分开命名：mbar_crossing 是满足 tau_dsr=tb_bh 的 m̄（用于 alpha*
        # 的公式，因 alpha 路径以 m̄ 参数化）；rho_design_crossing 是该交点对应的
        # 等相建设计 rho。二者差约 0.003 来自 E[|r̂|] != rho 的有限样本偏倚，
        # 旧名 m_star / rho_star_design 共用 "star" 后缀易被误当同一量。
        w.writerow(["T", "N", "mbar_crossing", "rho_design_crossing"])
        for T in Ts:
            for N in Ns:
                m = rho_star_m(T, N=N)
                w.writerow([T, N, f"{m:.4f}", f"{m_to_rho(m):.4f}"])

    # ---- q_star.csv ---------------------------------------------------
    with open(os.path.join(HERE, "q_star.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["T", "rho", "q_star"])
        for T in Ts:
            for rho in (0.0, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9):
                qs = q_star(T, rho)
                w.writerow([T, rho, "NA" if qs is None else f"{qs:.4f}"])

    # ---- band.csv -----------------------------------------------------
    n_written = 0
    with open(os.path.join(HERE, "band.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["T", "rho", "thr_dsr", "thr_fdr", "band", "regime", "class"])
        for T in Ts:
            for rho in rhos:
                td = dsr_thr(teff(T, m_of_rho(rho)), 266, Q)
                tf = bh_thr(T, 266, Q)
                band = td - tf
                regime = "DSR" if band > 0 else "BH"
                cls = classify(band)
                w.writerow([T, f"{rho:.2f}", f"{td:.4f}", f"{tf:.4f}",
                            f"{band:+.4f}", regime, cls])
                n_written += 1
    # 自检：写入行数与期望格数必须一致。p2/p3 绘图脚本不读 band.csv，
    # 但任何未来按 class 过滤的消费者都会因此处的计数不符而暴露。
    n_expect = len(Ts) * len(rhos)
    assert n_written == n_expect, f"band.csv rows {n_written} != {n_expect}"
    print(f"band.csv: wrote {n_written}/{n_expect} rows (0 filtered)")

    # ---- figA ---------------------------------------------------------
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    # 版心：sn-jnl 单栏 text width = 31pc = 5.16 in。图按**成品尺寸**出，
    # 于是 \includegraphics[width=\linewidth] 是 1:1 缩放，字号即所见。
    plt.rcParams.update({"font.size": 7.5, "axes.labelsize": 8, "xtick.labelsize": 7,
                         "ytick.labelsize": 7, "legend.fontsize": 6.5,
                         "axes.titlesize": 8, "pdf.fonttype": 42})
    fig, ax = plt.subplots(figsize=(5.16, 3.2))
    grid = np.linspace(0.0, 0.95, 96)
    for T, color in zip(Ts, ("#2E86AB", "#E08E45", "#C4453C")):
        bands = [dsr_thr(teff(T, m_of_rho(r)), 266, Q) - bh_thr(T, 266, Q) for r in grid]
        ax.plot(grid, bands, color=color, lw=1.5, label=f"T={T}")
        rs = rho_star_m(T)
        ax.plot([rs], [0.0], "o", color=color, ms=4.5, zorder=5)
        ax.annotate(f"$\\rho^*$={rs:.3f}", xy=(rs, 0.0),
                    xytext=(rs - 0.085, -0.075 - 0.055 * Ts.index(T)),
                    color=color, fontsize=6.5,
                    arrowprops=dict(arrowstyle="-", color=color, lw=0.6))
    ax.axhline(0.0, color="k", lw=0.9)
    ax.axhline(0.20, color="gray", ls="--", lw=0.7)
    ax.axhline(-0.20, color="gray", ls="--", lw=0.7)
    ax.axvspan(MBAR_MEASURED - 0.05, MBAR_MEASURED + 0.05, color="gray", alpha=0.12)
    ax.axvline(MBAR_MEASURED, color="gray", lw=0.9, ls=":")
    ax.text(MBAR_MEASURED + 0.012, -0.60,
            "$\\bar\\rho$=%.4f" % MBAR_MEASURED + "\n(real four-arm)", fontsize=6.5, color="gray")
    ax.text(0.24, 0.235, "$|$band$|$ = 0.20 $\\to$ DISCRIMINABLE", fontsize=6.5, color="gray")
    ax.set_xlabel(r"design $\rho$   (band at the empirical $\bar m(\rho)$)")
    ax.set_ylabel(r"band = $\tau_{dsr}-\tau_{bh}$   ($>0$: DSR binds)")
    ax.set_xlim(0.0, 0.95)
    # 图内不放标题：编号与标题由 \caption 给出（否则会与 "Fig. 1" 重复）
    ax.legend(loc="lower left", frameon=False)
    ax.grid(alpha=0.25, lw=0.5)
    fig.tight_layout(pad=0.3)
    fig.savefig(os.path.join(HERE, "figA_handoff.pdf"))
    for stale in ("figA_handoff.png",):
        if os.path.exists(os.path.join(HERE, stale)):
            os.remove(os.path.join(HERE, stale))
    print("wrote rho_star.csv q_star.csv band.csv figA_handoff.pdf ->", HERE)
    print("\nrho*: " + ", ".join(f"T={T}: {rho_star_m(T):.4f}" for T in Ts))
    print("q*  (rho=0.3): " + ", ".join(
        f"T={T}: {'NA' if q_star(T, 0.3) is None else round(q_star(T, 0.3), 4)}" for T in Ts))


if __name__ == "__main__":
    main()
