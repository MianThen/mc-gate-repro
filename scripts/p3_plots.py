#!/usr/bin/env python3
"""Round-2 figures on paper tree 0303ff1: (a) envelope V, (b) teff saturation, (c) H6 three columns."""
import csv, math, os, re
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
K, KP = 7.099295739719547, 50.4
N = 266
rows = [r for r in csv.DictReader(open(os.path.join(HERE, "summary_p2_paper0303ff1.csv")))]
RHO_STAR = {4: 0.7847, 20: 0.4851, 100: 0.2520}
COL = {4: "#2E86AB", 20: "#E08E45", 100: "#C4453C"}

fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16.8, 4.7))

# (a) envelope
for T in (4, 20, 100):
    rs = [r for r in rows if r["tag"] == "P4" and int(r["T"]) == T]
    rs.sort(key=lambda r: float(r["rho"]))
    x = [float(r["rho"]) / RHO_STAR[T] for r in rs]
    ax1.plot(x, [float(r["div_FF_pct"]) for r in rs], "s--", color=COL[T], alpha=0.55)
    ax1.plot(x, [float(r["div_FD_pct"]) for r in rs], "o-", color=COL[T], label=f"T={T}")
ax1.axvline(1.0, color="k", lw=1.0, ls=":")
ax1.annotate("clamped\n$\\rho$=0.95", xy=(1.21, 9.4), fontsize=7, color="#2E86AB")
ax1.set_xlabel(r"$\rho/\rho^*(T)$"); ax1.set_ylabel("divergence (%)")
ax1.set_title("(a) envelope is a V, not a double peak\nsolid: vs DsrOnly   dashed: vs FdrOnly", fontsize=9.5)
ax1.legend(fontsize=8, loc="center right"); ax1.grid(alpha=0.25)

# (b) teff saturation
def teff(T, m): return T / (1.0 + (T - 1.0) * m)
Ts = np.logspace(0.5, 4.2, 300)
m0 = math.sqrt(2 / math.pi) / math.sqrt(N)
for rho, m, lab in ((0.0, m0, f"$\\rho$=0 ($\\bar m$={m0:.4f} floor)"), (0.3, 0.3, r"$\rho$=0.3"), (0.61, 0.61, r"$\rho$=0.61 (A-share)")):
    ax2.plot(Ts, [teff(T, m) for T in Ts], lw=2, label=lab)
CAP = math.sqrt(math.pi / 2) * math.sqrt(N)   # 解析值，与 §3 (3.12) 同源；线用这个变量

ax2.axhline(CAP, color="k", ls="--", lw=1.2,
            label=f"cap $\\sqrt{{\\pi/2}}\\sqrt{{N}}$ = {CAP:.4f}")
ax2.set_xscale("log"); ax2.set_xlabel("nominal T (strategies tested)")
ax2.set_ylabel(r"effective trials $t_{eff}$")
ax2.set_title(r"(b) $t_{eff}$ saturates: $t_{eff}\leq 1/\bar m$", fontsize=9.5)
ax2.legend(fontsize=7.5, loc="lower right"); ax2.grid(alpha=0.25)

# (c) H6 three columns
per, uni = [], {}
for l in open(os.path.join(HERE, "h6_perds_0303ff1.log")):
    m = re.match(r"DS (\d+) rate=([\d.]+)", l)
    if m: per.append(float(m.group(2)))
    m = re.match(r"UNION K=\s*(\d+) measured=([\d.]+)", l)
    if m: uni[int(m.group(1))] = float(m.group(2))
Ks = sorted(uni)
ax3.plot(Ks, [100 * uni[K] for K in Ks], "o-", color="#1f77b4", label="measured")
ax3.plot(Ks, [100 * (1 - np.prod([1 - p for p in per[:K]])) for K in Ks], "x--", color="#d62728", label=r"independence $1-(1-p)^K$")
ax3.plot(Ks, [100 * min(1.0, sum(per[:K])) for K in Ks], "^:", color="gray", label=r"union bound $\min(1,Kp)$")
ax3.set_xlabel("K (independent retries)")
ax3.set_ylabel("FPR (%)")
ax3.set_title("(c) retry-K FPR: measured $\\equiv$ independence\n(max gap 0.03pp); union bound loose", fontsize=9.5)
ax3.legend(fontsize=7.5); ax3.grid(alpha=0.25)

fig.tight_layout()
fig.savefig(os.path.join(HERE, "figC_round2.png"), dpi=150)
print("wrote figC_round2.png")
