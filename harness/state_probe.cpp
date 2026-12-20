// state_probe.cpp — 面板对「进入时缓存态」依赖性的生成源
//
// 用途：为 probe_start_state.txt 与 probe_clean_state.txt 提供可重放的生成源。
// 这两份产物是 §7.2 新失败类（隐藏状态渗进纯函数）的注入记录，针对 v1 实现。
//
// 被测性质（§5.2.1 的全称量词）：
//   "any execution that reaches the same (kappa,r,b,m) produces the same array"
// 实测结论：面板是 (kappa, 前驱 normal_z 缓存态) 的函数，不是 kappa 的纯函数。
//
// 关键实现约束（踩过的坑，勿改）：
//   normal_z 的缓存是 2-周期：空 --(1次)--> 非空 --(2次)--> 空。
//   因此「注入 2 次」与「注入 0 次」落在同一状态，{0,1} 是最小全覆盖探针集。
//   **不要用「抽偶数次来重置缓存」**——那只在缓存本来为空时成立；
//   缓存非空时，抽 2 次会留下一对的一半，反而制造错误状态。
//   本程序用「独立进程 + 显式注入次数」保证状态确定，不靠计数重置。
//
// 两种模式：
//   ./state_probe inject <n> <family> <T> <N>   注入 n 次前驱 normal_z 后生成，输出 digest
//   ./state_probe sweep                         逐格 fork 子进程，输出 20 组 × {0,1,2} 对照表
//
// **sweep 必须 fork 子进程，不能在单进程内连跑**：v1 的 normal_z 没有清缓存 API，
// 同进程内前一格结束时缓存态不确定（取决于该格 normal_z 调用次数奇偶），
// 会污染下一格的 inject0。实测：单进程 sweep 在 shortvol 上给出
// cf89ba87569f21ed，而真值（独立进程）是 dcf6779f03071470 —— 差一格。
// 这本身就是被论文记录的那个缺陷，因此生成源必须用进程隔离来规避它。
//
// 编译：g++ -O2 -std=c++20 -I<.../performance_analytics> state_probe.cpp -o state_probe

#include "mc_gate_dgp.h"

#include <cstdio>
#include <cstdint>
#include <cstring>
#include <cstdlib>

namespace {

// 与 dgp_moment_audit.cpp:280-292 同一算法：对 T*N 个 double 的位模式做 FNV-1a 64
std::uint64_t panel_digest(const mc_gate::ReturnMatrix& m) {
  std::uint64_t h = 1469598103934665603ULL;
  for (double v : m.r) {
    std::uint64_t bits = 0;
    std::memcpy(&bits, &v, sizeof(bits));
    for (int k = 0; k < 8; ++k) {
      h ^= (bits >> (8 * k)) & 0xFFULL;
      h *= 1099511628211ULL;
    }
  }
  return h;
}

mc_gate::Family parse_family(const char* s) {
  if (std::strcmp(s, "t5") == 0) return mc_gate::Family::T5;
  if (std::strcmp(s, "garch") == 0) return mc_gate::Family::Garch;
  if (std::strcmp(s, "shortvol") == 0) return mc_gate::Family::ShortVol;
  return mc_gate::Family::Gauss;
}

const char* family_name(mc_gate::Family f) {
  switch (f) {
    case mc_gate::Family::T5: return "t5";
    case mc_gate::Family::Garch: return "garch";
    case mc_gate::Family::ShortVol: return "shortvol";
    default: return "gauss";
  }
}

constexpr std::uint64_t kProbeSeed = 424242ULL;
constexpr double kProbeRho = 0.30;

// 注入 n 次前驱抽取，使 normal_z 的缓存处于确定状态，再生成面板。
// n=0 -> 空；n=1 -> 非空；n=2 -> 空（与 n=0 同态）
std::uint64_t probe_digest(int inject, mc_gate::Family fam, int T, int N) {
  for (int i = 0; i < inject; ++i) {
    mc_gate::Pcg64 priming(999ULL + static_cast<std::uint64_t>(i));
    (void)mc_gate::normal_z(priming);
  }
  const auto m = mc_gate::generate_with_kappa(fam, mc_gate::Composition::Null, T, N,
                                              kProbeRho, 0.0, kProbeSeed, /*kappa=*/0);
  return panel_digest(m);
}

void run_inject(int inject, const char* fam_name, int T, int N) {
  const std::uint64_t d = probe_digest(inject, parse_family(fam_name), T, N);
  std::printf("%016llx\n", static_cast<unsigned long long>(d));
}

void run_sweep(const char* self_path) {
  const mc_gate::Family fams[4] = {mc_gate::Family::Gauss, mc_gate::Family::T5,
                                   mc_gate::Family::Garch, mc_gate::Family::ShortVol};
  const int Ns[5] = {126, 252, 266, 504, 520};
  const int T = 4;

  std::printf("# probe_start_state — 面板是否依赖进入时的 normal_z 缓存态\n");
  std::printf("# 判据：inject0 与 inject1 不同 => DEPENDS_ON_START_STATE\n");
  std::printf("# 附注：inject2 == inject0（缓存 2-周期），故 {0,1} 是最小全覆盖探针集\n");
  std::printf("# seed=%llu rho=%.2f T=%d  (每格 fork 子进程，规避同进程缓存残留)\n",
              static_cast<unsigned long long>(kProbeSeed), kProbeRho, T);
  std::printf("%-9s %-5s %-18s %-18s %-18s %s\n",
              "family", "N", "inject0", "inject1", "inject2", "verdict");

  int depends = 0, total = 0;
  for (int fi = 0; fi < 4; ++fi) {
    for (int ni = 0; ni < 5; ++ni) {
      std::uint64_t d[3] = {0, 0, 0};
      for (int inj = 0; inj < 3; ++inj) {
        // 每格独立进程：这是唯一能保证「进入态确定」的办法（v1 无清缓存 API）
        char cmd[1024];
        std::snprintf(cmd, sizeof cmd, "\"%s\" inject %d %s %d %d",
                      self_path, inj, family_name(fams[fi]), T, Ns[ni]);
        std::FILE* fp = ::popen(cmd, "r");
        if (!fp) { std::fprintf(stderr, "popen failed\n"); return; }
        char buf[64] = {0};
        if (std::fgets(buf, sizeof buf, fp)) d[inj] = std::strtoull(buf, nullptr, 16);
        pclose(fp);
      }
      const bool dep = (d[0] != d[1]);
      if (dep) ++depends;
      ++total;
      std::printf("%-9s %-5d %016llx %016llx %016llx %s\n",
                  family_name(fams[fi]), Ns[ni],
                  static_cast<unsigned long long>(d[0]),
                  static_cast<unsigned long long>(d[1]),
                  static_cast<unsigned long long>(d[2]),
                  dep ? "DEPENDS_ON_START_STATE" : "INDEPENDENT");
    }
  }
  std::printf("SUMMARY depends=%d/%d\n", depends, total);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: %s {inject <n> <family> <T> <N> | sweep}\n", argv[0]);
    return 2;
  }
  if (std::strcmp(argv[1], "sweep") == 0) {
    run_sweep(argv[0]);
    return 0;
  }
  if (std::strcmp(argv[1], "inject") == 0 && argc >= 6) {
    run_inject(std::atoi(argv[2]), argv[3], std::atoi(argv[4]), std::atoi(argv[5]));
    return 0;
  }
  std::fprintf(stderr, "bad arguments\n");
  return 2;
}
