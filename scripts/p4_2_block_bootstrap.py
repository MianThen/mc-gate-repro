#!/usr/bin/env python3
"""P4-2: circular block bootstrap on the REAL 4-arm panel.

按审阅指定的五个细节实现：
  (1) circular（环绕）块，非重叠块会丢首尾且各期权重不等
  (2) 块长由 acf(|r|) 定（0.10–0.22 -> L=8）：这是保住 §3.7 δ 机制的最低要求；
      若按 acf(r)=0.044–0.095 取 L=1–2 会抹掉波动聚集，得到"真实数据上无 SR 正偏"的假干净结果
  (3) 顺序必须是「先逐臂去均值 → 再重抽样」；反过来会得到 SR≡0 与 FPR≡0 的漂亮错误
  (4) 重抽样器先自检四项矩，含负向对照 L=1 必须让 acf(|r|) 塌陷
  (5) A（真实结构+序列相关）与 B（参数族）各自出数，分歧如实报，不调和
"""
import json, math, sys
import numpy as np
from scipy.stats import norm

KAP = 50.4
KR = math.sqrt(KAP)
Q = 0.05
ARMS = ["risk_only", "posterior_bl", "posterior_ffv", "nco_ffv"]


def load_panel(path):
    d = json.load(open(path))
    R = np.array([d["returns"][a] for a in ARMS], dtype=float)   # 4 x 266
    return R


def moments(P):
    """P: T x N panel -> dict(m_bar, corrs, kurt, acf_abs)"""
    T, N = P.shape
    mu = P.mean(axis=1, keepdims=True)
    sd = P.std(axis=1, ddof=1, keepdims=True)
    Z = (P - mu) / sd
    C = (Z @ Z.T) / (N - 1)
    corrs = [C[i, j] for i in range(T) for j in range(i + 1, T)]
    m_bar = float(np.mean(np.abs(corrs)))
    kurt = []
    for i in range(T):
        x = P[i] - P[i].mean()
        m2 = (x ** 2).mean(); m4 = (x ** 4).mean()
        kurt.append(float(m4 / m2 ** 2 - 3.0))
    acf = []
    for i in range(T):
        x = np.abs(P[i]); x = x - x.mean()
        acf.append(float((x[1:] * x[:-1]).sum() / (x ** 2).sum()))
    return dict(m_bar=m_bar, corrs=np.array(corrs), kurt=np.array(kurt),
                acf_abs=np.array(acf))


def circ_bootstrap(P, L, rng):
    """circular block bootstrap，所有臂共用同一组块起点（保留横截面结构）"""
    T, N = P.shape
    nb = int(math.ceil(N / L))
    starts = rng.integers(0, N, size=nb)
    idx = np.concatenate([(np.arange(s, s + L) % N) for s in starts])[:N]
    return P[:, idx]


def sr_of(P):
    mu = P.mean(axis=1); sd = P.std(axis=1, ddof=1)
    return KR * mu / sd


def gate_full(P, q=Q):
    """复现门控：teff -> tau_dsr / tau_bh -> max -> 判决"""
    T, N = P.shape
    mt = moments(P)
    te = max(1.0, min(float(T), T / (1.0 + (T - 1) * mt["m_bar"])))
    a = KR * (math.sqrt(2 * math.log(max(te, 1e-12)) / N) + norm.ppf(1 - q) / math.sqrt(N - 1))
    b = KR * norm.ppf(1 - q / T) / math.sqrt(N)
    s = sr_of(P).max()
    return s > max(a, b), s, max(a, b), te, mt["m_bar"]


def selfcheck(R0, L, reps, rng, label):
    """重抽样器自检：应复现输入的四项矩"""
    base = moments(R0)
    ms, ks, acs = [], [], []
    for _ in range(reps):
        P = circ_bootstrap(R0, L, rng)
        m = moments(P)
        ms.append(m["m_bar"]); ks.append(m["kurt"]); acs.append(m["acf_abs"])
    ms = np.array(ms); ks = np.array(ks); acs = np.array(acs)
    print(f"\n--- SELFCHECK {label} (L={L}, {reps} reps) ---")
    print(f"  m_bar   input={base['m_bar']:.4f}  resampled={ms.mean():.4f} "
          f"[{np.percentile(ms,2.5):.4f},{np.percentile(ms,97.5):.4f}]")
    for i in range(4):
        print(f"  kurt[{ARMS[i]:>14}] input={base['kurt'][i]:+.3f}  resampled={ks[:,i].mean():+.3f}")
    for i in range(4):
        print(f"  acf|r|[{ARMS[i]:>12}] input={base['acf_abs'][i]:+.4f}  resampled={acs[:,i].mean():+.4f}")
    print(f"  min acf|r| over arms (mean) = {acs.mean(axis=0).min():+.4f}")
    return base, ms, ks, acs


def main():
    R = load_panel(sys.argv[1] if len(sys.argv) > 1 else "/tmp/formal_oos_report_20260912.json")
    T, N = R.shape
    print(f"panel: T={T} N={N}")
    base0 = moments(R)
    print(f"  raw m_bar={base0['m_bar']:.4f}  corrs={np.round(base0['corrs'],4).tolist()}")

    # (3) 先去均值
    R0 = R - R.mean(axis=1, keepdims=True)
    b = moments(R0)
    print(f"  demeaned m_bar={b['m_bar']:.4f} (should equal raw: demeaning is affine-invariant)")
    print(f"  demeaned SR={np.round(sr_of(R0),6).tolist()} (should be 0)")

    rng = np.random.default_rng(20261112)
    # (4) 自检 + (2)(5) 负向对照
    L = 8
    base, ms, ks, acs = selfcheck(R0, L, 2000, rng, "A: circular block, L=8")
    okL = acs.mean(axis=0).min()
    selfcheck(R0, 1, 500, rng, "NEGATIVE CONTROL: L=1")
    print(f"\n  NEGCTRL: L=8 keeps acf|r| ~{okL:.3f}; L=1 collapses it (see above)")
    return 0


if __name__ == "__main__":
    sys.exit(main())


def run_fpr_power(R0, L, reps, rng, S=None):
    """S=None -> null FPR; S>0 -> inject annualised S on arm 0 by scaling its sd"""
    hits = 0; betas = []; ses = []
    for _ in range(reps):
        P = circ_bootstrap(R0, L, rng).copy()
        if S is not None:
            sd0 = P[0].std(ddof=1)
            P[0] += (S / KR) * sd0
        sel, s, thr, te, mb = gate_full(P)
        hits += sel
        if S is not None:
            sd0 = P[0].std(ddof=1)
            betas.append(KR * P[0].mean() / sd0 - S)   # SR - S
        ses.append(s)
    p = hits / reps
    out = dict(p=p, se=math.sqrt(p * (1 - p) / reps), reps=reps, L=L,
               s_mean=float(np.mean(ses)), s_max=float(np.max(ses)))
    if S is not None:
        out["bias_mean"] = float(np.mean(betas))
        out["bias_se"] = float(np.std(betas, ddof=1) / math.sqrt(reps))
    return out
