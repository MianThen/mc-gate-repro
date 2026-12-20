// AC-08 v2: prediction -> verification. No exclusion.
// z_corr = z_raw - delta*S/se ,  delta = DELTA266*sqrt(266/N) for garch only
#include "mc_gate_grid_cells.inc"
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_baselines.h"
#include "mc_gate_streams.h"
#include <cstdio>
#include <cstdint>
#include <cmath>
#include <string>
#include <vector>
#include <unordered_map>
using namespace mc_gate;
static double c_kappa(int fam){
  switch(fam){case 0:return 0.5;case 1:return 2.0;case 2:return 3.5;default:return 4.25;}
}
static const char* comp_name(int c){
  switch(c){case 0:return "null";case 1:return "one_good";case 2:return "mixed";
            case 3:return "mixed_signed";case 4:return "all_negative";}
  return "null";
}
int main(int argc,char**argv){
  const double DELTA266 = (argc>1)? atof(argv[1]) : 0.0950;
  const bool RHO_DEP = (argc>2) && atoi(argv[2])==1;
  constexpr std::uint64_t run_seed=20261027ULL;
  constexpr int REPS=200;
  const int total=(int)(sizeof(kGridCells)/sizeof(kGridCells[0]));
  std::unordered_map<std::string,int> done;
  double s_raw=0, s_k2=0, s_corr=0, maxz_raw=0, maxz_corr=0; int panels=0, ngarch=0;
  std::printf("CELL S T N fam rho mean_sr se z_raw k z_corr\n");
  for(int kk=0;kk<total;++kk){
    const GridCell& c=kGridCells[kk];
    const std::string key=dataset_key(comp_name(c.comp),c.S,c.N,c.T,c.rho,c.dist,c.p,c.ds);
    if(done.count(key)) continue;
    done[key]=1; ++panels;
    const Family fam=static_cast<Family>(c.family);
    const Composition comp=static_cast<Composition>(c.comp);
    double sum_sr=0;
    for(int rep=0;rep<REPS;++rep){
      const int kap=kappa_of(key,rep,0,run_seed,c.T);
      ReturnMatrix mm=generate_with_kappa(fam,comp,c.T,c.N,c.rho,c.S,
                                          seed_of(key,rep,0,"ret",run_seed),kap);
      sum_sr+=strategy_sr(mm,kap);
    }
    const double mean_sr=sum_sr/REPS;
    const double var_single=(c.p+c_kappa(c.family)*c.S*c.S)/(double)c.N;
    const double se=std::sqrt(var_single/(double)REPS);
    const double z_raw=(mean_sr-c.S)/se;
    double d=0.0;
    if(c.family==2){                       // garch only
      d=DELTA266*std::sqrt(266.0/(double)c.N);
      if(RHO_DEP) d*= (0.08997+0.15513*c.rho)/0.0950;   // fitted delta(rho)/0.095
      ++ngarch;
    }
    const double kk_=d*c.S/se;
    const double z_corr=z_raw-kk_;
    s_raw+=z_raw*z_raw; s_k2+=kk_*kk_; s_corr+=z_corr*z_corr;
    if(std::fabs(z_raw)>maxz_raw) maxz_raw=std::fabs(z_raw);
    if(std::fabs(z_corr)>maxz_corr) maxz_corr=std::fabs(z_corr);
    std::printf("%d %.2f %d %d %d %.2f %.6f %.6f %.6f %.6f %.6f\n",
                c.cell_id,c.S,c.T,c.N,c.family,c.rho,mean_sr,se,z_raw,kk_,z_corr);
  }
  std::printf("SUMMARY panels=%d garch=%d reps=%d delta266=%.5f rhodep=%d\n",
              panels,ngarch,REPS,DELTA266,(int)RHO_DEP);
  std::printf("SUM z2_raw=%.6f k2=%.6f z2_corr=%.6f\n",s_raw,s_k2,s_corr);
  std::printf("TESTA z2_raw_minus_k2=%.6f\n",s_raw-s_k2);
  std::printf("MAXZ raw=%.6f corr=%.6f\n",maxz_raw,maxz_corr);
  return 0;
}
