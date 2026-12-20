// delta(S,fam) = bias/S calibration; also tests phi-, rho-, T-, N-dependence
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_baselines.h"
#include "mc_gate_streams.h"
#include <cstdio>
#include <cmath>
#include <string>
using namespace mc_gate;
static double run(double phi,int T,int N,double rho,double S,int reps,bool indep=false){
  g_indep_vol=indep;
  if(phi<=0){ g_alpha=0.08; g_beta=0.90; g_omega=0.02; }
  else { g_alpha=0.08*(phi/0.98); g_beta=phi-g_alpha; g_omega=1.0-phi; }
  std::uint64_t RS=20261027ULL;
  const char* cn=(S==0.0)?"null":"one_good";
  std::string key=dataset_key(cn,S,N,T,rho,"garch",50.4,0);
  double s1=0;
  for(int rep=0;rep<reps;++rep){
    const int idx=kappa_of(key,rep,0,RS,T);
    ReturnMatrix m=generate_with_kappa(Family::Garch,S==0.0?Composition::Null:Composition::OneGood,
        T,N,rho,S,seed_of(key,rep,0,"ret",RS),idx);
    s1+=strategy_sr(m,idx);
  }
  return s1/reps - S;
}
int main(){
  const int reps=2000;
  std::printf("=== phi sweep (T=100,N=266,rho=0.3,S=1.2) ===\n");
  for(double phi:{0.50,0.80,0.90,0.98}){
    double b=run(phi,100,266,0.3,1.2,reps);
    std::printf("PHI %.2f tau=%6.2f bias=%+8.5f delta=%6.4f\n",phi,1/(1-phi),b,b/1.2);
    std::fflush(stdout);
  }
  std::printf("=== rho dependence (phi=0.98,T=100,N=266,S=1.2) ===\n");
  for(double rho:{0.0,0.3,0.7}){
    double b=run(0.98,100,266,rho,1.2,reps);
    std::printf("RHO %.2f bias=%+8.5f delta=%6.4f\n",rho,b,b/1.2);
    std::fflush(stdout);
  }
  std::printf("=== T dependence (phi=0.98,N=266,rho=0.3,S=1.2) ===\n");
  for(int T:{4,20,100}){
    double b=run(0.98,T,266,0.3,1.2,reps);
    std::printf("T %3d bias=%+8.5f delta=%6.4f\n",T,b,b/1.2);
    std::fflush(stdout);
  }
  std::printf("=== S dependence (phi=0.98,T=100,N=266,rho=0.3) ===\n");
  for(double S:{0.3,0.6,0.9,1.2,1.5,1.8}){
    double b=run(0.98,100,266,0.3,S,reps);
    std::printf("S %.1f bias=%+8.5f delta=%6.4f\n",S,b,b/S);
    std::fflush(stdout);
  }
  return 0;
}
