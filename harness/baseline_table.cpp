// §6.7 基线对照：在 0303ff1 树上，按块取 N=266 的代表格，逐规则报选中率。
// 规则与驱动一致：arm(Full/Dsr/Fdr/RawT) + B0..B4。
#include "mc_gate_grid_cells.inc"
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_adapter.h"
#include "mc_gate_baselines.h"
#include "mc_gate_runner.h"
#include <cstdio>
#include <vector>
#include <span>
#include <string>
#include <algorithm>
using namespace mc_gate;
static const char* cname(int c){
  switch(c){case 0:return "null";case 1:return "one_good";case 2:return "mixed";
            case 3:return "mixed_signed";case 4:return "all_negative";}
  return "null";
}
int main(int argc,char**argv){
  const int REPS = argc>1 ? atoi(argv[1]) : 1000;
  const int n=(int)(sizeof(kGridCells)/sizeof(kGridCells[0]));
  std::printf("BLOCK cell T N rho S comp arm sel_arm B0 B1 B2 B3 B4 reps\n");
  for(int k=0;k<n;++k){
    const GridCell& c=kGridCells[k];
    if(c.N!=266) continue;
    const char* blk="?";
    // 块名由 cell_id 区间近似不可靠，改为按 comp/dist/S 归类输出，块名由 python 侧补
    long sel[6]={0,0,0,0,0,0};
    for(int rep=0;rep<REPS;++rep){
      std::string key=dataset_key(cname(c.comp),c.S,c.N,c.T,c.rho,c.dist,c.p,c.ds);
      ReturnMatrix m=generate_panel(static_cast<Family>(c.family),
          static_cast<Composition>(c.comp),c.T,c.N,c.rho,c.S,key,rep,0,20261027ULL);
      std::vector<double> flat((std::size_t)c.T*c.N);
      for(int i=0;i<c.T;++i)for(int t=0;t<c.N;++t)
        flat[(std::size_t)i*c.N+t]=m.at(i,t);
      ResearchWindow w{std::span<const double>(flat.data(),flat.size()),
                       (std::size_t)c.T,(std::size_t)c.N,0};
      WindowStats st=make_window_stats(w,false);
      if(st.abstain) continue;
      if(decide_from_stats(st,RuleConfig{static_cast<GateMode>(c.mode),c.q,0.05}).selected) ++sel[0];
      if(rule_b0(m).selected) ++sel[1];
      if(rule_b1(m,0.05).selected) ++sel[2];
      if(rule_b2(m).selected) ++sel[3];
      if(rule_b3(m).selected) ++sel[4];
      if(rule_b4_cscv(m,6,0.5).selected) ++sel[5];
    }
    std::printf("%s %d %d %d %.2f %.2f %s %.4f %.4f %.4f %.4f %.4f %.4f %d\n",
      blk,c.cell_id,c.T,c.N,c.rho,c.S,cname(c.comp),
      (double)sel[0]/REPS,(double)sel[1]/REPS,(double)sel[2]/REPS,
      (double)sel[3]/REPS,(double)sel[4]/REPS,(double)sel[5]/REPS,REPS);
    std::fflush(stdout);
  }
  return 0;
}
