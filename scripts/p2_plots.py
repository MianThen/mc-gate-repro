#!/usr/bin/env python3
"""Evidence figure for the executed Phase-2 runs (summary_p2.csv)."""
import csv, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "summary_p2.csv"))))
f = lambda r, k: float(r[k])
RHO_STAR = {4: 0.7847, 20: 0.4851, 100: 0.2520}
Q_STAR = {20: 0.1975, 100: 0.0282}
COL = {4: "#2E86AB", 20: "#E08E45", 100: "#C4453C"}

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16.5, 4.6))

# (a) rho flip
for T in (4, 20, 100):
    rs = sorted([r for r in rows if r["run"] == "A" and int(r["T"]) == T], key=lambda r: f(r, "rho"))
    ax1.plot([f(r, "rho") for r in rs], [f(r, "f_bh") for r in rs], "o-", color=COL[T], label=f"T={T}")
    ax1.axvline(RHO_STAR[T], color=COL[T], ls=":", lw=1.2)
ax1.axhline(0.5, color="k", lw=0.8, ls="--")
ax1.set_xlabel(r"design $\rho$")
ax1.set_ylabel(r"fraction of reps with $thr_{bh} > thr_{dsr}$  (BH regime)")
ax1.set_title(r"(a) regime flip lands on analytic $\rho^*$  (dotted)", fontsize=10)
ax1.legend(fontsize=8); ax1.grid(alpha=0.25)

# (b) q flip at rho=0.3
for T in (20, 100):
    rs = sorted([r for r in rows if r["run"] == "B" and int(r["T"]) == T and abs(f(r, "S") - 1.2) < 1e-6],
                key=lambda r: f(r, "q"))
    ax2.plot([f(r, "q") for r in rs], [f(r, "f_bh") for r in rs], "o-", color=COL[T], label=f"T={T}")
    ax2.axvline(Q_STAR[T], color=COL[T], ls=":", lw=1.2)
ax2.axhline(0.5, color="k", lw=0.8, ls="--")
ax2.set_xscale("log")
ax2.set_xlabel("q")
ax2.set_ylabel("BH regime fraction")
ax2.set_title(r"(b) q flip at $\rho$=0.3 vs analytic $q^*$ (dotted)", fontsize=10)
ax2.legend(fontsize=8); ax2.grid(alpha=0.25)

# (c) handoff: the two arms swap out
for T in (4, 20, 100):
    rs = sorted([r for r in rows if r["run"] == "C" and int(r["T"]) == T], key=lambda r: f(r, "rho"))
    x = [f(r, "rho") / RHO_STAR[T] for r in rs]
    ax3.plot(x, [f(r, "div_FD_pct") for r in rs], "o-", color=COL[T], label=f"Full vs DsrOnly (T={T})")
    ax3.plot(x, [f(r, "div_FF_pct") for r in rs], "s--", color=COL[T], alpha=0.55,
             label=f"Full vs FdrOnly (T={T})")
ax3.axvline(1.0, color="k", lw=0.8, ls=":")
ax3.set_xlabel(r"$\rho \,/\, \rho^*(T)$")
ax3.set_ylabel("divergence (%)")
ax3.set_title(r"(c) at $\rho<\rho^*$ only the FDR arm differs; at $\rho>\rho^*$ only the DSR arm", fontsize=9)
ax3.legend(fontsize=7); ax3.grid(alpha=0.25)

fig.tight_layout()
fig.savefig(os.path.join(HERE, "figB_evidence.png"), dpi=150)
print("wrote figB_evidence.png")
