#!/usr/bin/env python3
"""Fig. 2：区制翻转的证据（summary_p2.csv）。

三面板 → **两面板**。原来的 (c)「两条辅助规则在 $\\rho^*$ 两侧各自偏离」被删：
同一张 V 形归一化图已由 Fig. 3(a) 承载，且表 6.2 的 excess 列逐行给了同一件事。
删掉一个把另一张图画过一遍的面板，与删 figC(c) 是同一把尺子。

版心：sn-jnl 单栏 5.16 in。图按成品尺寸出，`width=\\linewidth` 即 1:1。
"""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "summary_p2.csv"))))
f = lambda r, k: float(r[k])
RHO_STAR = {4: 0.7847, 20: 0.4851, 100: 0.2520}
Q_STAR = {20: 0.1975, 100: 0.0282}
COL = {4: "#2E86AB", 20: "#E08E45", 100: "#C4453C"}

plt.rcParams.update({"font.size": 7.5, "axes.labelsize": 8, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "legend.fontsize": 6.5, "pdf.fonttype": 42})

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(5.16, 2.5))

# (a) rho flip
for T in (4, 20, 100):
    rs = sorted([r for r in rows if r["run"] == "A" and int(r["T"]) == T], key=lambda r: f(r, "rho"))
    ax1.plot([f(r, "rho") for r in rs], [f(r, "f_bh") for r in rs], "o-", ms=3.5, lw=1.2,
             color=COL[T], label=f"T={T}")
    ax1.axvline(RHO_STAR[T], color=COL[T], ls=":", lw=0.8)
ax1.axhline(0.5, color="k", lw=0.7, ls="--")
ax1.set_xlabel(r"design $\rho$")
ax1.set_ylabel(r"BH-regime fraction")
ax1.set_title(r"(a) flip lands on analytic $\rho^*$", fontsize=7.5)
ax1.legend(frameon=False, loc="upper left"); ax1.grid(alpha=0.25, lw=0.4)

# (b) q flip at rho=0.3
for T in (20, 100):
    rs = sorted([r for r in rows if r["run"] == "B" and int(r["T"]) == T and abs(f(r, "S") - 1.2) < 1e-6],
                key=lambda r: f(r, "q"))
    ax2.plot([f(r, "q") for r in rs], [f(r, "f_bh") for r in rs], "o-", ms=3.5, lw=1.2,
             color=COL[T], label=f"T={T}")
    ax2.axvline(Q_STAR[T], color=COL[T], ls=":", lw=0.8)
ax2.axhline(0.5, color="k", lw=0.7, ls="--")
ax2.set_xscale("log")
ax2.set_xlabel("nominal $q$")
ax2.set_ylabel("BH-regime fraction")
ax2.set_title(r"(b) q flip at $\rho$=0.3 vs analytic $q^*$", fontsize=7.5)
ax2.legend(frameon=False, loc="upper left"); ax2.grid(alpha=0.25, lw=0.4)

fig.tight_layout(pad=0.3)
fig.savefig(os.path.join(HERE, "figB_evidence.pdf"))
for stale in ("figB_evidence.png",):
    if os.path.exists(os.path.join(HERE, stale)):
        os.remove(os.path.join(HERE, stale))
print("wrote figB_evidence.pdf")
