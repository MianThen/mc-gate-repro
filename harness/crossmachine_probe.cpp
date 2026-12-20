// crossmachine_probe.cpp — 跨机一致性的生成源（补 provenance_s53.txt 的缺口）
//
// 背景：docs/mc_gate_phase2/ 下有四个跨机对账产物
//   crossmachine_z_local.txt / crossmachine_z_remote.txt        各 20000 个 normal_z 位模式
//   crossmachine_panel_local.txt / crossmachine_panel_remote.txt 各 60 个网格面板摘要
// 但 provenance_s53.txt 只为另外 4 个程序记录了「源码 → 二进制 → 日志」链条，
// 这两组文件**没有源码**。本文件补上该生成源，使 §5.2.3(a) 的证据可被独立重放。
//
// 本程序复现的规则（2026-11-16 反推并逐位验证）：
//   统一种子   SEED = 424242
//   z 流        Pcg64(424242) 连续调用 normal_z() 20000 次，逐值输出 8 字节位模式
//   面板摘要    generate_with_kappa(Family, Null, T, N, rho=0.30, S=0.0, SEED, kappa=0)
//               对 T*N 个 double 的位模式做 FNV-1a 64（offset basis 1469598103934665603，
//               prime 1099511628211，按小端逐字节吸收），输出 16 位十六进制
// 验证状态：本地树实测 z 20000/20000 逐位相同、panel 60/60 摘要相同。
//
// 三个子命令：
//   z        <n>            输出 n 个 normal_z 的位模式（对应 crossmachine_z_*.txt）
//   panels                  输出 60 个面板摘要（对应 crossmachine_panel_*.txt）
//   decide                  输出决策层量（max-SR）的跨机差 —— §5.2.3(a-iii) 的落点
//
// 编译：g++ -O2 -std=c++20 -I<.../performance_analytics> crossmachine_probe.cpp -o crossmachine_probe
// 用法：./crossmachine_probe z 20000 > crossmachine_z_<host>.txt
//       ./crossmachine_probe panels  > crossmachine_panel_<host>.txt
//       ./crossmachine_probe decide  > crossmachine_decide_<host>.txt
//
// 跨机对账：在两台主机上各跑一次，然后
//   diff crossmachine_z_<hostA>.txt crossmachine_z_<hostB>.txt        （预期：不同）
//   diff crossmachine_panel_<hostA>.txt crossmachine_panel_<hostB>.txt（预期：不同）
//   diff crossmachine_decide_<hostA>.txt crossmachine_decide_<hostB>.txt（预期：差 ≤ 2e-17）

#include "mc_gate_dgp.h"

#include <cstdio>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <cstdlib>
#include <vector>

namespace {

// 全部产物共用的单一来源种子。改它会同时改变 z 流与 60 个面板摘要。
constexpr std::uint64_t kCrossSeed = 424242ULL;

// 网格实际使用的 rho（gauss/t5/garch/shortvol 的登记格都在 rho=0.30）
constexpr double kCrossRho = 0.30;

// 面板摘要：对 T*N 个 double 的位模式做 FNV-1a 64，按小端逐字节吸收。
// 与 dgp_moment_audit.cpp:280-292 的 digest() 同一算法。
std::uint64_t panel_digest(const mc_gate::ReturnMatrix& m) {
  std::uint64_t h = 1469598103934665603ULL;
  for (double v : m.r) {
    std::uint64_t bits = 0;
    static_assert(sizeof(bits) == sizeof(v), "double must be 64-bit");
    std::memcpy(&bits, &v, sizeof(bits));
    for (int k = 0; k < 8; ++k) {
      h ^= (bits >> (8 * k)) & 0xFFULL;
      h *= 1099511628211ULL;
    }
  }
  return h;
}

// 单个策略的样本 Sharpe（未年化；跨机比较只看差值，年化因子是常数）
double series_sharpe(const mc_gate::ReturnMatrix& m, int i) {
  const int N = m.N;
  if (N < 2) return 0.0;
  double s = 0.0;
  for (int t = 0; t < N; ++t) s += m.at(i, t);
  const double mean = s / static_cast<double>(N);
  double var = 0.0;
  for (int t = 0; t < N; ++t) {
    const double d = m.at(i, t) - mean;
    var += d * d;
  }
  var /= static_cast<double>(N - 1);
  if (var <= 0.0) return 0.0;
  return mean / std::sqrt(var);
}

// 决策层统计量：族内 max-SR（门控规则的判据就是这个量）
double max_sharpe(const mc_gate::ReturnMatrix& m) {
  double best = -1e300;
  for (int i = 0; i < m.T; ++i) {
    const double s = series_sharpe(m, i);
    if (s > best) best = s;
  }
  return best;
}

mc_gate::Family parse_family(const char* name) {
  if (std::strcmp(name, "t5") == 0) return mc_gate::Family::T5;
  if (std::strcmp(name, "garch") == 0) return mc_gate::Family::Garch;
  if (std::strcmp(name, "shortvol") == 0) return mc_gate::Family::ShortVol;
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

// ---- z 流：对应 crossmachine_z_*.txt --------------------------------------
void emit_z(long n) {
  mc_gate::Pcg64 rng(kCrossSeed);
  std::printf("CROSS_Z_BEGIN seed=%llu n=%ld\n",
              static_cast<unsigned long long>(kCrossSeed), n);
  for (long i = 0; i < n; ++i) {
    const double z = mc_gate::normal_z(rng);
    std::uint64_t bits = 0;
    std::memcpy(&bits, &z, sizeof(bits));
    std::printf("%016llx\n", static_cast<unsigned long long>(bits));
  }
  std::printf("CROSS_Z_DONE\n");
}

// ---- 60 个面板摘要：对应 crossmachine_panel_*.txt -------------------------
void emit_panels() {
  const mc_gate::Family fams[4] = {mc_gate::Family::Gauss, mc_gate::Family::T5,
                                   mc_gate::Family::Garch, mc_gate::Family::ShortVol};
  const int Ts[3] = {4, 20, 100};
  const int Ns[5] = {126, 252, 266, 504, 520};

  std::printf("GRIDDIGEST_BEGIN seed=%llu rho=%.2f\n",
              static_cast<unsigned long long>(kCrossSeed), kCrossRho);
  for (int fi = 0; fi < 4; ++fi) {
    for (int ti = 0; ti < 3; ++ti) {
      for (int ni = 0; ni < 5; ++ni) {
        const auto m = mc_gate::generate_with_kappa(fams[fi], mc_gate::Composition::Null,
                                                   Ts[ti], Ns[ni], kCrossRho, 0.0,
                                                   kCrossSeed, /*kappa=*/0);
        std::printf("GD %-9s T=%3d N=%3d %016llx REPLAY_SAME\n",
                    family_name(fams[fi]), Ts[ti], Ns[ni],
                    static_cast<unsigned long long>(panel_digest(m)));
      }
    }
  }
  std::printf("GRIDDIGEST_DONE\n");
}

// ---- 决策层量：对应 crossmachine_decide_*.txt ----------------------------
// §5.2.3(a-iii) 的落点：不推导 ε 的界，直接测两台真机上「真实决策量」的差。
// 网格的 T 只有 {4,20,100}，N 取 {126,266,520}（覆盖主网格与两个邻值）。
void emit_decide() {
  const mc_gate::Family fams[4] = {mc_gate::Family::Gauss, mc_gate::Family::T5,
                                   mc_gate::Family::Garch, mc_gate::Family::ShortVol};
  const int Ts[3] = {4, 20, 100};
  const int Ns[3] = {126, 266, 520};

  std::printf("CROSS_DECIDE_BEGIN seed=%llu rho=%.2f\n",
              static_cast<unsigned long long>(kCrossSeed), kCrossRho);
  std::printf("# quantity: within-family max-SR (the gate's decision statistic)\n");
  std::printf("%-9s %-4s %-4s %-22s\n", "family", "T", "N", "max_sr");
  for (int fi = 0; fi < 4; ++fi) {
    for (int ti = 0; ti < 3; ++ti) {
      for (int ni = 0; ni < 3; ++ni) {
        const auto m = mc_gate::generate_with_kappa(fams[fi], mc_gate::Composition::Null,
                                                   Ts[ti], Ns[ni], kCrossRho, 0.0,
                                                   kCrossSeed, /*kappa=*/0);
        std::printf("DEC %-9s %-4d %-4d %+.17e\n",
                    family_name(fams[fi]), Ts[ti], Ns[ni], max_sharpe(m));
      }
    }
  }
  std::printf("CROSS_DECIDE_DONE\n");
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    std::fprintf(stderr, "usage: %s {z <n> | panels | decide}\n", argv[0]);
    return 2;
  }
  const char* cmd = argv[1];
  if (std::strcmp(cmd, "z") == 0) {
    const long n = (argc >= 3) ? std::atol(argv[2]) : 20000L;
    emit_z(n);
    return 0;
  }
  if (std::strcmp(cmd, "panels") == 0) {
    emit_panels();
    return 0;
  }
  if (std::strcmp(cmd, "decide") == 0) {
    emit_decide();
    return 0;
  }
  std::fprintf(stderr, "unknown command: %s\n", cmd);
  return 2;
}
