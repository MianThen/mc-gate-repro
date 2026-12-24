#!/usr/bin/env python3
"""P4-3: PSD-guaranteed shrinkage path R(a)=(1-a)R_real + a*J, scan a, test FPR peak at a*.

为何不用 λ 缩放：真实矩阵最大一对 0.9672，均匀缩放要求 λ*0.9672<=1 即 λ<=1.034，
而峰位 m̄=0.7847 对应 λ≈1.29 -> λ>1.034 部分不是"外推"而是**无效相关矩阵**（非 PSD）。
收缩路径 R(a) 的三个性质都是构造保证的：
  恒为有效相关矩阵（两 PSD 凸组合）、m̄ 精确线性 m̄(a)=0.6077+0.3923a、a=1 时 m̄=1 越过峰位。
峰位预测 a*=(0.7847-0.6077)/0.3923=0.451，且该预测**只依赖 m̄，与相关结构无关**；
峰的高度依赖结构，理论不预测 —— 两者必须分开写。
"""
import importlib.util, math, sys
import numpy as np
from scipy.stats import norm

KAP=50.4; KR=math.sqrt(KAP); Q=0.05; T=4; N=266
MBAR0=0.6077; MBAR_PEAK=0.7847

def load(path):
    import json
    d=json.load(open(path)); arms=list(d['returns'].keys())
    return np.array([d['returns'][a] for a in arms],dtype=float), arms

def corr_of(P):
    Z=(P-P.mean(axis=1,keepdims=True))/P.std(axis=1,ddof=1,keepdims=True)
    return (Z@Z.T)/(P.shape[1]-1)

def mbar_of(C):
    t=C.shape[0]; return float(np.mean([abs(C[i,j]) for i in range(t) for j in range(i+1,t)]))

def thresholds(mb, q=Q, T=T, N=N):
    te=max(1.0,min(float(T), T/(1.0+(T-1)*mb)))
    a=KR*(math.sqrt(2*math.log(max(te,1e-12))/N)+norm.ppf(1-q)/math.sqrt(N-1))
    b=KR*norm.ppf(1-q/T)/math.sqrt(N)
    return a,b,max(a,b),te

def chol_apply(C, Z):
    """把 iid 标准正态 Z (T x N) 相关化：L = chol(C)"""
    L=np.linalg.cholesky(C)
    return L@Z

def circ_bootstrap(X, L, rng):
    T_,N_=X.shape
    nb=int(math.ceil(N_/L)); starts=rng.integers(0,N_,size=nb)
    idx=np.concatenate([(np.arange(s,s+L)%N_) for s in starts])[:N_]
    return X[:,idx]

def run_alpha(R_real, alpha, L, reps, rng):
    """a=0 用真实面板的块自助（保留异质峰度与序列相关）；
    a>0 用相关化 iid 正态（因为真实面板的秩结构在 a>0 时不再对应 R(a)）。
    这条不对称必须在正文声明。"""
    C=(1-alpha)*corr_of(R_real)+alpha*np.ones((T,T))
    mb=mbar_of(C); a,b,thr,te=thresholds(mb)
    hits=0
    if alpha==0.0:
        R0=R_real-R_real.mean(axis=1,keepdims=True)
        for _ in range(reps):
            P=circ_bootstrap(R0,L,rng)
            s=(KR*P.mean(axis=1)/P.std(axis=1,ddof=1)).max()
            hits+= (s>thr)
    else:
        Z=rng.standard_normal((T,N))
        for _ in range(reps):
            X=chol_apply(C, rng.standard_normal((T,N)))
            s=(KR*X.mean(axis=1)/X.std(axis=1,ddof=1)).max()
            hits+=(s>thr)
    p=hits/reps
    return dict(alpha=alpha,mbar=mb,teff=te,thr_dsr=a,thr_bh=b,thr=thr,
                p=p,se=math.sqrt(p*(1-p)/reps),reps=reps,L=L)

def main():
    R,arms=load(sys.argv[1] if len(sys.argv)>1 else "formal_oos_report_20260912.json")
    rng=np.random.default_rng(20261113)
    alphas=[0,0.1,0.2,0.3,0.40,0.45,0.50,0.60,0.75,0.90]
    a_star=(MBAR_PEAK-MBAR0)/(1.0-MBAR0)
    print(f"a* (peak prediction, structure-free) = {a_star:.4f}")
    print(f"m̄(a) linear prediction: m̄ = {MBAR0:.4f} + {1-MBAR0:.4f}*a")
    for L in (8,12):
        print(f"\n=== L={L} ===")
        print(f"{'a':>5} {'m̄':>7} {'pred m̄':>8} {'diff':>7} {'teff':>6} {'thr':>7} {'bind':>4} {'FPR':>8} {'SE':>6}")
        rows=[]
        for al in alphas:
            r=run_alpha(R,al,L,4000,rng); rows.append(r)
            pm=MBAR0+(1-MBAR0)*al
            bind='DSR' if r['thr_dsr']>r['thr_bh'] else 'BH'
            print(f"{al:5.2f} {r['mbar']:7.4f} {pm:8.4f} {r['mbar']-pm:+7.4f} {r['teff']:6.3f} "
                  f"{r['thr']:7.4f} {bind:>4} {100*r['p']:7.3f}% {100*r['se']:5.3f}")
        pk=max(rows,key=lambda x:x['p'])
        print(f"  peak at a={pk['alpha']:.2f} (m̄={pk['mbar']:.4f}, FPR={100*pk['p']:.2f}%)  vs prediction a*={a_star:.3f}")
    return 0

if __name__=="__main__":
    sys.exit(main())
