#!/usr/bin/env python3
"""Fig. 4：把同一张面反过来读——$T_b(\\bar\\rho)$，即"多少次候选之后 deflation 轨不再绑定"。

这一张是 figD 的**右半**独立出来。左半（`band` 在 $(T,\\bar m)$ 平面上的热图 + $\\rho^*(T)$ 轨迹）
被删：figA 已在 $\\rho$ 平面画了同一条 `band`，表 6.1 又逐点给了轨迹——那是同一个面的第三次观看。

原来的图没有生成脚本（`figD_inverse.png` 是手工时代的产物），所以这里新写一份，并且
**根与检查共用同一实现**：`gate_roots.root_Tb`。否则图上那个 10.2 与表 6.5 的 10.2 会像论文
批评"独立再实现"那样悄悄分叉。

D6：$\\bar\\rho$ 用**未截断**的 0.6077。图上标的是根 10.19、界 $\\le10.2$。
版心 5.16 in。
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from gate_roots import MBAR_MEASURED, root_Tb, N

HERE = os.path.dirname(os.path.abspath(__file__))

plt.rcParams.update({"font.size": 7.5, "axes.labelsize": 8, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "pdf.fonttype": 42})

fig, ax = plt.subplots(figsize=(5.16, 3.0))
m = np.linspace(0.02, 0.92, 400)
Tb = np.array([root_Tb(x) for x in m])
ax.semilogy(m, Tb, color="#8C2F13", lw=1.6)

# 表 6.5 的五个设计点在曲线上标点。**数字不写在图上**，只留一个注记：
# 五个标签硬怼在一条双曲线上必然互相压字（实测 0.30/0.50/0.6077/0.90 四处重叠），
# 而逐点数值表 6.5 已经给了。图要表达的是**形状**：衰减 + 20.44 的渐近线 + 我们落在哪。
for mm in (0.30, 0.50, MBAR_MEASURED, 0.70, 0.90):
    ax.plot([mm], [root_Tb(mm)], "o", color="#8C2F13", ms=3, zorder=5)

r0 = root_Tb(MBAR_MEASURED)
ax.annotate(r"$\bar\rho$=%.4f" % MBAR_MEASURED + "\n" + r"$T_b$=%.2f  ($\leq$10.2)" % r0,
            xy=(MBAR_MEASURED, r0), xytext=(0.30, 3.1),
            fontsize=6.5, ha="left",
            arrowprops=dict(arrowstyle="-|>", lw=0.6, color="k",
                            connectionstyle="arc3,rad=-0.15"))

CAP = np.sqrt(np.pi / 2) * np.sqrt(N)
ax.axhline(CAP, color="k", ls=":", lw=0.9)
ax.text(0.02, CAP * 1.10, "$\\sqrt{\\pi/2}\\sqrt{N}$ = %.2f  (cap on $t_{eff}$)"
        % CAP, fontsize=6, ha="left")

ax.set_xlabel(r"$\bar\rho$  (empirical mean absolute correlation)")
ax.set_ylabel(r"$T_b$: candidates before DSR is inert")
ax.set_xlim(0.0, 0.92)
ax.set_ylim(1.6, 6500.0)
ax.grid(alpha=0.25, lw=0.4)
fig.tight_layout(pad=0.3)
fig.savefig(os.path.join(HERE, "figD_roots.pdf"))
for stale in ("figD_inverse.png", "figD_roots.png"):
    if os.path.exists(os.path.join(HERE, stale)):
        os.remove(os.path.join(HERE, stale))
print("wrote figD_roots.pdf")
