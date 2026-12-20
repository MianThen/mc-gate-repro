// decide_from_z.cpp — crossmachine_decide.txt 的生成源
//
// 用途：把已落盘的 normal_z 位模式（crossmachine_z_*.txt）按生成器的消费顺序重建面板，
// 计算族内 max-SR（门控判据），用于测「决策层统计量的跨机差」。
//
// 为什么不直接调 generate_with_kappa：那样只能在本机跑，拿不到另一台机的面板。
// 而 z 位模式是已落盘的两机产物，喂回消费顺序即可精确重建——前提是消费顺序完全一致。
//
// 消费顺序（AC-39，mc_gate_dgp.h:107-163）：
//   第一遍 N 个 f：gauss 用 normal_z；t5/garch 用 t5_z（每次 6 个 normal_z）；shortvol 用 shortvol_z(normal_z)
//   第二遍 T*N 个 e：同上，但 garch 的 e 还要乘 sig[t]（共享波动路径）
//
// 越界保护：z 文件只有 20000 个值，need=per*N*(1+T) 超过时直接报 INSUFFICIENT 并退出，
// 绝不静默读越界（早期版本曾因此产出过假的跨机差，勿重犯）。
//
// 编译：g++ -O2 -std=c++20 -I<.../performance_analytics> decide_from_z.cpp -o decide_from_z
// 用法：./decide_from_z <zfile> <family> <T> <N> <rho>


// 安全版：越界时直接报错，不静默读垃圾
#include "mc_gate_dgp.h"
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <vector>
#include <cmath>
using namespace mc_gate;
struct ZFeeder{
  const std::vector<double>* z; std::size_t i=0; bool bad=false;
  double next(){ if(i>=(*z).size()){bad=true; return 0.0;} return (*z)[i++]; }
};
static double sr_row(const double* r,int N){
  double s=0;for(int t=0;t<N;++t)s+=r[t];
  double m=s/N,v=0;for(int t=0;t<N;++t){double d=r[t]-m;v+=d*d;}
  return m/std::sqrt(v/(N-1));
}
int main(int argc,char**argv){
  FILE* f=std::fopen(argv[1],"r"); if(!f){perror("open");return 1;}
  std::vector<double> z; char line[128];
  while(std::fgets(line,sizeof line,f)){
    if(line[0]=='C'||line[0]=='#'||line[0]=='\n') continue;
    std::uint64_t b=std::strtoull(line,nullptr,16);
    double d; std::memcpy(&d,&b,8); z.push_back(d);
  }
  std::fclose(f);
  const char* fam=argv[2]; int T=std::atoi(argv[3]),N=std::atoi(argv[4]);
  double rho=std::atof(argv[5]);
  Family F=Family::Gauss;
  if(!std::strcmp(fam,"t5"))F=Family::T5;
  else if(!std::strcmp(fam,"garch"))F=Family::Garch;
  else if(!std::strcmp(fam,"shortvol"))F=Family::ShortVol;

  long per = (F==Family::Gauss||F==Family::ShortVol)?1:6;
  long need = per*(long)N*(1+T);
  if((long)z.size() < need){
    std::printf("INSUFFICIENT need=%ld have=%zu\n",need,z.size());
    return 3;
  }
  ZFeeder fd{&z};
  auto t5z=[&](){ double z0=fd.next(); double c2=0;
    for(int i=0;i<5;++i){double zi=fd.next();c2+=zi*zi;}
    return (z0/std::sqrt(c2/5.0))*std::sqrt(3.0/5.0); };

  std::vector<double> fv(N),sig(N,1.0);
  if(F==Family::Gauss){for(int t=0;t<N;++t)fv[t]=fd.next();}
  else if(F==Family::T5){for(int t=0;t<N;++t)fv[t]=t5z();}
  else if(F==Family::Garch){
    double s2=1.0,ap=0.0;
    for(int t=0;t<N;++t){s2=0.02+0.08*ap+0.90*s2;double sg=std::sqrt(s2);
      double zf=t5z();ap=(sg*zf)*(sg*zf);sig[t]=sg;fv[t]=sg*zf;}
  } else { ShortVol sv; for(int t=0;t<N;++t)fv[t]=shortvol_z(sv,fd.next()); }

  std::vector<double> r((std::size_t)T*N);
  double br=std::sqrt(rho),be=std::sqrt(1.0-rho);
  for(int i=0;i<T;++i) for(int t=0;t<N;++t){
    double e;
    if(F==Family::Gauss)e=fd.next();
    else if(F==Family::T5)e=t5z();
    else if(F==Family::Garch)e=sig[t]*t5z();
    else { ShortVol sv; e=shortvol_z(sv,fd.next()); }
    r[(std::size_t)i*N+t]=kSigmaP*(br*fv[t]+be*e);
  }
  if(fd.bad){ std::printf("OVERRUN\n"); return 4; }
  double best=-1e300;
  for(int i=0;i<T;++i) best=std::fmax(best,sr_row(&r[(std::size_t)i*N],N));
  std::printf("%.17e\n",best);
  return 0;
}
