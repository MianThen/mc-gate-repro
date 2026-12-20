#include "mc_gate_dgp.h"
#include <cstdio>
#include <cmath>
#include <vector>
#include <algorithm>
using namespace mc_gate;
static double q(std::vector<double> v,double p){std::sort(v.begin(),v.end());
  double pos=p*(v.size()-1.0); size_t lo=(size_t)std::floor(pos), hi=(size_t)std::ceil(pos);
  double f=pos-lo; return v[lo]*(1-f)+v[hi]*f;}
int main(){
  printf("GARCHVAR_BEGIN\n");
  for(int N : {126,266,520,2000,10000}){
    std::vector<double> sd_v, var_v;
    const int reps=400;
    for(int r=0;r<reps;++r){
      auto m = generate_with_kappa(Family::Garch, Composition::Null, 4, N, 0.30, 0.0,
                                   777ULL+(unsigned long long)r*6151ULL, 0);
      double s2=0;
      for(int i=0;i<4;++i){
        double mu=0; for(int t=0;t<N;++t) mu+=m.at(i,t); mu/=N;
        double v=0; for(int t=0;t<N;++t){double d=m.at(i,t)-mu; v+=d*d;} v/=(N-1);
        s2+=v;
      }
      s2/=4.0;
      var_v.push_back(s2/(kSigmaP*kSigmaP));
      sd_v.push_back(std::sqrt(s2)/kSigmaP);
    }
    double mvar=0, msd=0; for(double v:var_v) mvar+=v; for(double v:sd_v) msd+=v;
    mvar/=reps; msd/=reps;
    printf("GARCHVAR N=%5d reps=%d | E[var]/sig^2 = %.4f  [q05 %.3f, q95 %.3f] | E[sd]/sig = %.4f | sqrt(E[var]) = %.4f\n",
           N, reps, mvar, q(var_v,0.05), q(var_v,0.95), msd, std::sqrt(mvar));
  }
  // 同样看 t5 / gauss 作为对照（应当精确为 1）
  for(auto fam : {Family::Gauss, Family::T5}){
    for(int N : {126,266,520}){
      std::vector<double> var_v;
      for(int r=0;r<400;++r){
        auto m = generate_with_kappa(fam, Composition::Null, 4, N, 0.30, 0.0, 777ULL+(unsigned long long)r*6151ULL, 0);
        double s2=0;
        for(int i=0;i<4;++i){
          double mu=0; for(int t=0;t<N;++t) mu+=m.at(i,t); mu/=N;
          double v=0; for(int t=0;t<N;++t){double d=m.at(i,t)-mu; v+=d*d;} v/=(N-1);
          s2+=v;
        }
        s2/=4.0; var_v.push_back(s2/(kSigmaP*kSigmaP));
      }
      double mvar=0; for(double v:var_v) mvar+=v; mvar/=400;
      printf("CONTROL %-6s N=%5d | E[var]/sig^2 = %.4f  [q05 %.3f, q95 %.3f]\n",
             fam==Family::Gauss?"gauss":"t5", N, mvar, q(var_v,0.05), q(var_v,0.95));
    }
  }
  printf("GARCHVAR_DONE\n");
  return 0;
}
