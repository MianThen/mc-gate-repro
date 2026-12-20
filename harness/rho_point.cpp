// 单点高精度：T rho reps -> FPR + 阈值 + 绑定（用于判别 T=100 的 0.25 vs 0.30 张力）
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_adapter.h"
#include "mc_gate_baselines.h"
#include "mc_gate_runner.h"
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <span>
#include <string>
using namespace mc_gate;
int main(int argc,char**argv){
  const int T=atoi(argv[1]); const double rho=atof(argv[2]); const int REPS=atoi(argv[3]);
  const int N=266; long sel=0,nb=0; double msum=0, tsum=0, tmin=1e9, tmax=-1e9;
  for(int rep=0;rep<REPS;++rep){
    std::string key=dataset_key("null",0.0,N,T,rho,"t5",50.4,0);
    ReturnMatrix m=generate_panel(Family::T5,Composition::Null,T,N,rho,0.0,key,rep,0,20261027ULL);
    std::vector<double> flat((std::size_t)T*N);
    for(int i=0;i<T;++i)for(int t=0;t<N;++t) flat[(std::size_t)i*N+t]=m.at(i,t);
    ResearchWindow w{std::span<const double>(flat.data(),flat.size()),(std::size_t)T,(std::size_t)N,0};
    WindowStats st=make_window_stats(w,false);
    if(st.abstain) continue;
    msum+=st.m; tsum+=st.m;
    if(decide_from_stats(st,RuleConfig{GateMode::Full,0.05,0.05}).selected) ++sel;
    // 逐 rep 的实际绑定轨（用该 rep 的 m，不是均值）
    const double te=gate_teff((double)T,st.m);
    const double a=gate_dsr_thr(te,(double)N,0.05), b=gate_bh_thr((double)T,(double)N,0.05);
    if(b>a) ++nb;
    if(a-b<tmin) tmin=a-b; if(a-b>tmax) tmax=a-b;
  }
  const double mb=msum/REPS;
  const double te=gate_teff((double)T,mb);
  const double a=gate_dsr_thr(te,(double)N,0.05), b=gate_bh_thr((double)T,(double)N,0.05);
  const double p=(double)sel/REPS;
  std::printf("POINT T=%d rho=%.4f reps=%d FPR=%.6f se=%.6f bind_BH_frac=%.4f mean_m=%.6f "
              "thr_dsr=%.6f thr_bh=%.6f band=%+.6f band_min=%+.6f band_max=%+.6f\n",
              T,rho,REPS,p,std::sqrt(p*(1-p)/REPS),(double)nb/REPS,mb,a,b,a-b,tmin,tmax);
  return 0;
}
