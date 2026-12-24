#!/usr/bin/env python3
"""P4-4 块复制到 T=20/100。

设计：把真实 4 臂 × 266 期视为一个"块"，复制 k 块得 T=4k；**块间独立**
（每块各自做一次 independent circular block bootstrap），故块间相关 = 噪声地板。
不重验 δ（δ 已在 P4-2 用真实结构测过，见 P4-2 §4）。

符号**不预注册**：两条通道方向相反——
  通道一（稀释）：k 增大 -> m̄ 0.6077->0.0658 -> teff 升 -> τ_full 1.081->1.708 -> FPR 降
  通道二（宽度）：teff 升 -> 有效独立试验变多 -> max 分布上移 -> FPR 升
  解析量级：门槛 +0.627 SR vs max +0.643 SR，几乎相消，净符号待定。
故本脚本只报实测与两通道的分解，不假设方向。
"""
import importlib.util, json, math, sys
import numpy as np
from scipy.stats import norm

KAP=50.4; KR=math.sqrt(KAP); N=266; Q=0.05
MB4=0.6077; MB0=0.0489

def load(path):
    d=json.load(open(path)); arms=list(d['returns'].keys())
    return np.array([d['returns'][a] for a in arms],dtype=float), arms

def circ_idx(L, rng):
    nb=int(math.ceil(N/L)); starts=rng.integers(0,N,size=nb)
    return np.concatenate([(np.arange(s,s+L)%N) for s in starts])[:N]

def build(R0, k, L, rng):
    """k 块，每块独立块自助；返回 T=4k x N"""
    return np.vstack([R0[:, circ_idx(L,rng)] for _ in range(k)])

def mbar_of(P):
    T=P.shape[0]
    Z=(P-P.mean(axis=1,keepdims=True))/P.std(axis=1,ddof=1,keepdims=True)
    C=(Z@Z.T)/(P.shape[1]-1)
    iu=np.triu_indices(T,1)
    return float(np.abs(C[iu]).mean())

def ths(T,mb):
    te=max(1.0,min(float(T), T/(1.0+(T-1)*mb)))
    a=KR*(math.sqrt(2*math.log(max(te,1e-12))/N)+norm.ppf(1-Q)/math.sqrt(N-1))
    b=KR*norm.ppf(1-Q/T)/math.sqrt(N)
    return te,a,b,max(a,b)

def sr(P):
    return KR*P.mean(axis=1)/P.std(axis=1,ddof=1)

def main():
    R,arms=load(sys.argv[1] if len(sys.argv)>1 else "formal_oos_report_20260912.json")
    R0=R-R.mean(axis=1,keepdims=True)
    L=12
    reps=int(sys.argv[2]) if len(sys.argv)>2 else 2000
    THR4=ths(4,MB4)[3]
    print(f"blocks replication, L={L}, reps={reps}, tau_full(T=4)={THR4:.4f}")
    print(f"{'T':>4} {'k':>3} {'m̄解析':>8} {'m̄实测':>8} {'teff':>7} {'τ_full':>7} {'绑定':>4} "
          f"{'FPR':>8} {'SE':>6} {'(b)门槛钉T=4':>12} {'(c)只4臂':>9}")
    C_all=6*25+4800
    for k in (1,2,5,25):
        T=4*k; C=T*(T-1)//2; w=6*k; b=C-w
        mb_an=(w*MB4+b*MB0)/C
        te,a,bb,full=ths(T,mb_an)
        h=0; hb=0; hc=0; mbs=[]
        for _ in range(reps):
            P=build(R0,k,L,np.random.default_rng(2026 + _ * 7919 + k))
            mb=mbar_of(P); mbs.append(mb)
            s=sr(P)
            h += (s.max()>full)
            hb+= (s.max()>THR4)
            hc+= (s[:4].max()>full)
        p=h/reps; pb=hb/reps; pc=hc/reps
        se=math.sqrt(p*(1-p)/reps)
        print(f"{T:4d} {k:3d} {mb_an:8.4f} {np.mean(mbs):8.4f} {te:7.3f} {full:7.4f} "
              f"{'DSR' if a>bb else 'BH':>4} {100*p:7.3f}% {100*se:5.3f} {100*pb:11.3f}% {100*pc:8.3f}%")
    return 0

if __name__=="__main__":
    sys.exit(main())
