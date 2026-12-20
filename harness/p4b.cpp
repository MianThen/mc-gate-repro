// P4 left-arm extension: rho/rho* in {0.10,0.25} (+0.45 bridge), both arms + f_bh
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_adapter.h"
#include <cstdio>
#include <cstdint>
#include <vector>
#include <span>
#include <string>
using namespace mc_gate;
int main(){
  const int REPS=2000; const double S=1.2, q=0.05;
  const double RS_[3]={0.7847,0.4851,0.2520}; const int Ts[3]={4,20,100};
  const double RAT[3]={0.10,0.25,0.45};
  std::uint64_t RS=20261027ULL;
  for(int ti=0;ti<3;++ti){
    const int T=Ts[ti];
    for(int ri=0;ri<3;++ri){
      const double rho=RAT[ri]*RS_[ti];
      std::string key=dataset_key("one_good",S,266,T,rho,"t5",50.4,0);
      long nF=0,nD=0,nR=0;
      for(int rep=0;rep<REPS;++rep){
        ReturnMatrix m=generate(Family::T5,Composition::OneGood,T,266,rho,S,
            seed_of(key,rep,0,"ret",RS));
        std::vector<double> flat((std::size_t)T*266);
        for(int i=0;i<T;++i)for(int t=0;t<266;++t) flat[(std::size_t)i*266+t]=m.at(i,t);
        ResearchWindow w{std::span<const double>(flat.data(),flat.size()),(std::size_t)T,266,0};
        WindowStats st=make_window_stats(w,false);
        if(decide_from_stats(st,RuleConfig{GateMode::Full,q,0.05}).selected) ++nF;
        if(decide_from_stats(st,RuleConfig{GateMode::DsrOnly,q,0.05}).selected) ++nD;
        if(decide_from_stats(st,RuleConfig{GateMode::FdrOnly,q,0.05}).selected) ++nR;
      }
      const double fbh=(double)nR/REPS;
      std::printf("P4B T=%3d ratio=%.2f rho=%.4f f_bh=%.4f Full=%ld Dsr=%ld Fdr=%ld divFD=%.2f divFF=%.2f\n",
        T,RAT[ri],rho,fbh,nF,nD,nR,100.0*(nD-nF)/REPS,100.0*(nR-nF)/REPS);
      std::fflush(stdout);
    }
  }
  return 0;
}
