#!/usr/bin/env python3
"""门控公式的**唯一实现**：τ_dsr / τ_bh / τ_BY / t_eff / 交点根 $T_b$。

为什么单独成模块：§6.4 的根同时被两处消费——
  · `claim_matrix_check.py`（C06 行：核对表 6.5 的六个根）
  · `fig_roots.py`（Fig. 4：画 $T_b(\bar\rho)$ 并标出 $\bar m=0.6077$ 处 10.19）
若各写一份，图与表就会像论文批评"独立再实现"那样悄悄分叉。所以：**一个实现，两个消费者**。
本模块无第三方依赖（`band_limit_audit` 提供 norm_ppf，与 §3 的分位数同源），
只依赖稿件侧的 $\kappa=50.4$、$N=266$、$q=0.05$。

注意 D6 的规则：$T_b$ 对 $\bar m$ **单调递减**。任何界里用的输入只能向下取整，
所以 $\bar m$ 一律用未截断的 0.6077，不得写成 0.61（那会把根从 10.19 压到 10.07，
误差 0.9% 且指向宽松侧）。
"""
import math

from band_limit_audit import norm_ppf

N, KAPPA, Q = 266, 50.4, 0.05
KR = math.sqrt(KAPPA)
MBAR_MEASURED = 0.6077          # 真实四臂面板的实测平均绝对相关；**未截断**


# --selftest 用：整体推移分位数。放在这里而不是调用方，是因为 z 只有一份实现——
# 扰动必须作用于**所有**阈值路径（C05/C06/C17/C19 都经由它）。
PERTURB = 0.0


def z(p):
    return norm_ppf(p) + PERTURB


def teff(T, m):
    """有效试验数：clamp(T/(1+(T-1)m), 1, T)。"""
    return max(1.0, T / (1.0 + (T - 1.0) * m))


def tau_dsr(T, m):
    te = teff(T, m)
    return KR * (math.sqrt(2.0 * math.log(max(te, 1e-12)) / N) + z(1 - Q) / math.sqrt(N - 1))


def tau_bh(T):
    return KR * z(1 - Q / T) / math.sqrt(N)


def tau_by(T, H):
    return KR * z(1 - Q / (T * H)) / math.sqrt(N)


def band(T, m):
    return tau_dsr(T, m) - tau_bh(T)


def root_Tb(m, lo=2.0, hi=5000.0):
    """解 tau_dsr(teff(T,m)) = tau_bh(T) 的连续根；无根返回 nan。"""
    if band(lo, m) <= 0:
        return float("nan")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if band(mid, m) > 0:
            lo = mid
        else:
            hi = mid
    return lo


if __name__ == "__main__":
    for m in (0.30, 0.50, MBAR_MEASURED, 0.70, 0.90):
        print("rho=%.4f  tau_full=%.4f  T_b=%.2f" % (m, tau_dsr(4, m), root_Tb(m)))
