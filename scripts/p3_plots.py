#!/usr/bin/env python3
"""Fig. 3：(a) 分歧包络是 V 形，(b) $t_{eff}$ 饱和到 $\\sqrt{\\pi/2}\\sqrt N$。

三面板 → **两面板**：原 (c)「retry-$K$ 的 FPR」被删。表 6.7 的 `discrepancy` 列已把
"实测 ≡ 独立性、union bound 松"逐 $K$ 写在纸面，§6.5 正文也给出同一句结论；
那是被表格承载的定性点，不值得再占一个面板（与删 figD 左半同一把尺子）。

版心 5.16 in；图按成品尺寸出。
"""
import csv, math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm

from gate_roots import MBAR_MEASURED

HERE = os.path.dirname(os.path.abspath(__file__))
N = 266
rows = [r for r in csv.DictReader(open(os.path.join(HERE, "summary_p2_paper0303ff1.csv")))]
RHO_STAR = {4: 0.7847, 20: 0.4851, 100: 0.2520}
COL = {4: "#2E86AB", 20: "#E08E45", 100: "#C4453C"}

plt.rcParams.update({"font.size": 7.5, "axes.labelsize": 8, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "legend.fontsize": 6.5, "pdf.fonttype": 42})

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(5.16, 2.4))

# (a) envelope
for T in (4, 20, 100):
    rs = [r for r in rows if r["tag"] == "P4" and int(r["T"]) == T]
    rs.sort(key=lambda r: float(r["rho"]))
    x = [float(r["rho"]) / RHO_STAR[T] for r in rs]
    ax1.plot(x, [float(r["div_FF_pct"]) for r in rs], "s--", color=COL[T], alpha=0.55, ms=3)
    ax1.plot(x, [float(r["div_FD_pct"]) for r in rs], "o-", color=COL[T], ms=3.5, lw=1.2, label=f"T={T}")
ax1.axvline(1.0, color="k", lw=0.8, ls=":")
ax1.annotate("clamped\n$\\rho$=0.95", xy=(1.19, 9.0), fontsize=6, color="#2E86AB")
ax1.set_xlabel(r"$\rho/\rho^*(T)$")
ax1.set_ylabel("divergence (%)")
ax1.set_title("(a) envelope is a V, not a double peak", fontsize=7.5)
ax1.legend(frameon=False, loc="upper right")
ax1.grid(alpha=0.25, lw=0.4)

# (b) teff saturation
def teff(T, m): return T / (1.0 + (T - 1.0) * m)
Ts = np.logspace(0.5, 4.2, 300)
m0 = math.sqrt(2 / math.pi) / math.sqrt(N)
# 第一项的 m 是**地板值** m0（ρ=0 时的经验 m̄），不是 0：写 0 会让 t_eff 等于 T，
# 曲线会一路冲上去（实测到 1.6e4），图就废了。
for m, lab in ((m0, f"$\\rho$=0 ($\\bar m$={m0:.4f})"), (0.3, r"$\rho$=0.3"),
               (MBAR_MEASURED, r"$\rho$=0.6077 (four-arm)")):
    ax2.plot(Ts, [teff(T, m) for T in Ts], lw=1.5, label=lab)
CAP = math.sqrt(math.pi / 2) * math.sqrt(N)     # 与 §3 (3.12) 同源
ax2.axhline(CAP, color="k", ls="--", lw=0.9,
            label=f"cap $\\sqrt{{\\pi/2}}\\sqrt{{N}}$ = {CAP:.2f}")
ax2.set_xscale("log")
ax2.set_xlabel("nominal $T$ (strategies tested)")
ax2.set_ylabel(r"effective trials $t_{eff}$")
ax2.set_title(r"(b) $t_{eff}$ saturates at $1/\bar m$", fontsize=7.5)
ax2.legend(frameon=False, loc="center right")
ax2.grid(alpha=0.25, lw=0.4)

fig.tight_layout(pad=0.3)
fig.savefig(os.path.join(HERE, "figC_round2.pdf"))
for stale in ("figC_round2.png",):
    if os.path.exists(os.path.join(HERE, stale)):
        os.remove(os.path.join(HERE, stale))
print("wrote figC_round2.pdf")
