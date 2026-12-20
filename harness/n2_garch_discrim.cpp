#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_baselines.h"
#include "mc_gate_streams.h"
#include <cstdio>
#include <cmath>
#include <vector>
#include <string>
using namespace mc_gate;
static void cell(const char* name, Family fam, double pers, bool indep, double S,
                 int T, int N, double rho, int reps){
  g_indep_vol = indep;
  if (pers <= 0) { g_alpha=0.08; g_beta=0.90; g_omega=0.02; }
  else { g_beta = 0.90; g_alpha = 0.08*(pers/0.98); g_beta = pers - g_alpha; g_omega = 1.0 - pers; }
  std::uint64_t RS=20261027ULL;
  const char* cn = (S==0.0)?"null":"one_good";
  std::string key=dataset_key(cn,S,N,T,rho,"garch",50.4,0);
  double s1=0,s2=0, s_sd1=0;
  for(int rep=0;rep<reps;++rep){
    const int idx=kappa_of(key,rep,0,RS,T);
    ReturnMatrix m=generate_with_kappa(fam, S==0.0?Composition::Null:Composition::OneGood,
                                       T,N,rho,S, seed_of(key,rep,0,"ret",RS), idx);
    const double sr=strategy_sr(m,idx);
    s1+=sr; s2+=sr*sr; s_sd1+=0.0;
  }
  const double mean=s1/reps, var=(s2/reps-mean*mean)*reps/(reps-1.0), sd=std::sqrt(var);
  const double ck = (fam==Family::Garch)?3.5:2.0;
  const double sd_f=std::sqrt((50.4+ck*S*S)/N);
  std::printf("%-22s S=%.1f  bias=%+8.5f  sd_emp=%.5f  sd_form=%.5f  ratio=%.3f  CV(sd)~%.3f\n",
              name,S,mean-S,sd,sd_f,sd/sd_f, sd/sd_f-1.0);
  std::fflush(stdout);
}
int main(){
  const int T=100,N=266,reps=2000; const double rho=0.3;
  for(double S:{0.0,0.6,1.2,1.8}){
    cell("garch p=0.98 shared",Family::Garch,0.98,false,S,T,N,rho,reps);
    cell("garch p=0.50 shared",Family::Garch,0.50,false,S,T,N,rho,reps);
    cell("garch p=0.98 indep ",Family::Garch,0.98,true ,S,T,N,rho,reps);
    cell("gauss (no cluster) ",Family::Gauss,-1.0,false,S,"100"==nullptr?0:T,N,rho,reps);
  }
  return 0;
}
