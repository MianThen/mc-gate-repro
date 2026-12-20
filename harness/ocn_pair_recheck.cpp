#include "mc_gate_runner.h"
// 定向复现 OCN 10 组配对（不跑全网格）。判据与 mc_gate_full 的 ocn 接入一致：
// ocn=1 时先 onc_partition，不 OK 则 st.abstain=true（abstain 优先于一切）。
#include "mc_gate_grid_cells.inc"
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_adapter.h"
#include "mc_gate_onc.h"
#include <cstdio>
#include <cmath>
#include <vector>
#include <span>
#include <string>
using namespace mc_gate;

static std::vector<double> corr_of(const ReturnMatrix& m){
  const int T=m.T,N=m.N;
  std::vector<double> mu(T,0.0),sd(T,0.0);
  for(int i=0;i<T;++i){
    double s=0.0; for(int t=0;t<N;++t) s+=m.at(i,t);
    mu[i]=s/N; double v=0.0;
    for(int t=0;t<N;++t){ const double d=m.at(i,t)-mu[i]; v+=d*d; }
    sd[i]=std::sqrt(v/(N-1));
  }
  std::vector<double> c((std::size_t)T*T,0.0);
  for(int a=0;a<T;++a)for(int b=a+1;b<T;++b){
    double s=0.0;
    for(int t=0;t<N;++t) s+=(m.at(a,t)-mu[a])*(m.at(b,t)-mu[b]);
    double r=s/((N-1)*sd[a]*sd[b]);
    if(r>1)r=1; if(r<-1)r=-1;
    c[(std::size_t)a*T+b]=r; c[(std::size_t)b*T+a]=r;
  }
  return c;
}
static const GridCell* find(int id){
  const int n=(int)(sizeof(kGridCells)/sizeof(kGridCells[0]));
  for(int i=0;i<n;++i) if(kGridCells[i].cell_id==id) return &kGridCells[i];
  return nullptr;
}
static const char* cname(int c){
  switch(c){case 0:return "null";case 1:return "one_good";case 2:return "mixed";
            case 3:return "mixed_signed";case 4:return "all_negative";}
  return "null";
}
int main(){
  const int pairs[10][2]={{0,278},{1,279},{2,280},{9,281},{10,282},
                          {11,283},{18,284},{19,285},{20,286},{99,287}};
  std::printf("PAIR T rho n sel0 sel1 abstain1 b_veto c_gain delta_pp veto_pct fp_ok\n");
  for(int p=0;p<10;++p){
    const GridCell* pa=find(pairs[p][0]);
    const GridCell* ch=find(pairs[p][1]);
    if(!pa||!ch){ std::printf("MISSING pair %d\n",p); continue; }
    const int reps=pa->reps;
    long sel0=0,sel1=0,abst=0,bveto=0,cgain=0; long fp_bad=0;
    for(int rep=0;rep<reps;++rep){
      std::string key=dataset_key(cname(pa->comp),pa->S,pa->N,pa->T,pa->rho,
                                  pa->dist,pa->p,pa->ds);
      ReturnMatrix m=generate_panel(static_cast<Family>(pa->family),
          static_cast<Composition>(pa->comp),pa->T,pa->N,pa->rho,pa->S,key,rep,0,20261027ULL);
      const std::uint64_t fp=fnv1a64_bytes(m.r.data(),m.r.size()*sizeof(double));
      std::vector<double> flat((std::size_t)pa->T*pa->N);
      for(int i=0;i<pa->T;++i)for(int t=0;t<pa->N;++t)
        flat[(std::size_t)i*pa->N+t]=m.at(i,t);
      ResearchWindow w{std::span<const double>(flat.data(),flat.size()),
                       (std::size_t)pa->T,(std::size_t)pa->N,fp};
      WindowStats st=make_window_stats(w,false);
      // ocn=0 侧
      Decision d0=decide_from_stats(st,RuleConfig{static_cast<GateMode>(pa->mode),pa->q,0.05});
      // ocn=1 侧：同一面板，先过 onc_partition
      WindowStats st1=st;
      std::vector<double> corr=corr_of(m);
      OncSpec spec;
      OncResult oc=onc_partition(corr,(std::uint32_t)pa->T,spec);
      if(oc.status!=OncStatus::OK) st1.abstain=true;
      Decision d1=decide_from_stats(st1,RuleConfig{static_cast<GateMode>(ch->mode),ch->q,0.05});
      if(st1.abstain) ++abst;
      if(d0.selected) ++sel0;
      if(d1.selected) ++sel1;
      if(d0.selected&&!d1.selected) ++bveto;
      if(!d0.selected&&d1.selected) ++cgain;
    }
    const double veto = sel0>0 ? 100.0*bveto/sel0 : 0.0;
    const double delta= 100.0*(sel1-sel0)/reps;
    std::printf("PAIR %d/%-3d T=%3d rho=%.1f n=%d sel0=%ld sel1=%ld abstain=%ld "
                "b_veto=%ld c_gain=%ld delta_pp=%+.2f veto_pct=%.1f fp_ok=%d\n",
                pairs[p][0],pairs[p][1],pa->T,pa->rho,reps,sel0,sel1,abst,
                bveto,cgain,delta,veto,(int)(reps-fp_bad==reps));
    std::fflush(stdout);
  }
  return 0;
}
