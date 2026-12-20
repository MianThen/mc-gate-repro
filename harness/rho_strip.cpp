// ρ 条带：在 ρ*(T) 附近加密，测 GATE 的 null FPR 与基线，验证"峰在 ρ*"的预测。
// 与 NUL 块同构：comp=null, S=0, dist=t5, N=266。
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
  const int REPS = argc>1 ? atoi(argv[1]) : 1000;
  const int N=266;
  struct Pt{int T; double rho;};
  std::vector<Pt> pts;
  // T=4: rho*=0.785 ; T=20: 0.485 ; T=100: 0.252  （B1 表）
  for(double r: {0.0,0.3,0.7,0.75,0.785,0.85})      pts.push_back({4,r});
  for(double r: {0.0,0.3,0.40,0.485,0.55,0.7})      pts.push_back({20,r});
  for(double r: {0.0,0.15,0.25,0.30,0.35,0.7})      pts.push_back({100,r});
  std::printf("T rho gate B0 B1 B2 B3 B4 teff thr_dsr thr_bh thr_full binding reps\n");
  for(auto p:pts){
    long sel[6]={0,0,0,0,0,0};
    double msum=0;
    for(int rep=0;rep<REPS;++rep){
      std::string key=dataset_key("null",0.0,N,p.T,p.rho,"t5",50.4,0);
      ReturnMatrix m=generate_panel(Family::T5,Composition::Null,p.T,N,p.rho,0.0,key,rep,0,20261027ULL);
      std::vector<double> flat((std::size_t)p.T*N);
      for(int i=0;i<p.T;++i)for(int t=0;t<N;++t) flat[(std::size_t)i*N+t]=m.at(i,t);
      ResearchWindow w{std::span<const double>(flat.data(),flat.size()),(std::size_t)p.T,(std::size_t)N,0};
      WindowStats st=make_window_stats(w,false);
      if(st.abstain) continue;
      msum += st.m;
      if(decide_from_stats(st,RuleConfig{GateMode::Full,0.05,0.05}).selected) ++sel[0];
      if(rule_b0(m).selected) ++sel[1];
      if(rule_b1(m,0.05).selected) ++sel[2];
      if(rule_b2(m).selected) ++sel[3];
      if(rule_b3(m).selected) ++sel[4];
      if(rule_b4_cscv(m,6,0.5).selected) ++sel[5];
    }
    const double mb=msum/REPS;
    const double te=gate_teff((double)p.T,mb);
    const double a=gate_dsr_thr(te,(double)N,0.05), b=gate_bh_thr((double)p.T,(double)N,0.05);
    std::printf("%d %.3f %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.6f %.6f %.6f %s %d\n",
      p.T,p.rho,(double)sel[0]/REPS,(double)sel[1]/REPS,(double)sel[2]/REPS,
      (double)sel[3]/REPS,(double)sel[4]/REPS,(double)sel[5]/REPS,
      te,a,b,(a>b?a:b),(a>b?"DSR":"BH"),REPS);
    std::fflush(stdout);
  }
  return 0;
}
