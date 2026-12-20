// kurtosis_estimability.cpp — §5.3 补充：峰度这个量在本族的样本量下可不可测
//
// 背景：t5 的 8 阶矩不存在（ν=5<8），故样本超额峰度的**方差无穷**。
// 因此"实测峰度 = 3.48"在 N=266 上不是对"6"的检验，而是一次重尾抽样。
// 本程序用多个独立长序列给出该估计量的分布，供 §5.3 判断"可测/不可测"。
//
// 同时解析核对：
//   实现族（独立 t5 混合）超额峰度 = 6(ρ²+(1-ρ)²)
//   真多元 t5 超额峰度 = 6/(ν-4) = 6，与 ρ 无关
//   GARCH 四阶矩存在性 1-β²-2αβ-α²E[z⁴]

#include "mc_gate_dgp.h"

#include <cstdio>
#include <cmath>
#include <vector>
#include <algorithm>

using namespace mc_gate;

static ReturnMatrix gen_mvt(int T, int N, double rho, double nu, std::uint64_t seed) {
  ReturnMatrix m;
  m.T = T; m.N = N;
  m.r.assign(static_cast<std::size_t>(T) * static_cast<std::size_t>(N), 0.0);
  Pcg64 rng(seed);
  const double br = std::sqrt(rho), be = std::sqrt(1.0 - rho);
  const double scale = std::sqrt((nu - 2.0) / nu);
  for (int t = 0; t < N; ++t) {
    double w = 0.0;
    for (int k = 0; k < static_cast<int>(nu); ++k) { const double z = normal_z(rng); w += z * z; }
    const double g = std::sqrt(w / nu);
    const double u = normal_z(rng);
    for (int i = 0; i < T; ++i) {
      const double v = normal_z(rng);
      m.at(i, t) = scale * (br * u + be * v) / g;
    }
  }
  return m;
}

static double exkurt_one(const std::vector<double>& x) {
  const int n = static_cast<int>(x.size());
  double mu = 0.0;
  for (double v : x) mu += v;
  mu /= n;
  double m2 = 0.0, m4 = 0.0;
  for (double v : x) { const double d = v - mu; const double d2 = d * d; m2 += d2; m4 += d2 * d2; }
  m2 /= n; m4 /= n;
  return (m2 > 0.0) ? (m4 / (m2 * m2) - 3.0) : 0.0;
}

static double q(const std::vector<double>& v, double p) {
  if (v.empty()) return 0.0;
  std::vector<double> s = v;
  std::sort(s.begin(), s.end());
  const double pos = p * (static_cast<double>(s.size()) - 1.0);
  const std::size_t lo = static_cast<std::size_t>(std::floor(pos));
  const std::size_t hi = static_cast<std::size_t>(std::ceil(pos));
  const double f = pos - static_cast<double>(lo);
  return s[lo] * (1.0 - f) + s[hi] * f;
}

static void report(const char* name, double rho, const std::vector<double>& ek, double predicted) {
  double mean = 0.0;
  for (double v : ek) mean += v;
  mean /= static_cast<double>(ek.size());
  std::printf("KURT %-10s rho=%.2f | predicted %+7.3f | mean %+7.3f | q05 %+7.3f q25 %+7.3f q50 %+7.3f q75 %+7.3f q95 %+8.3f | min %+7.3f max %+8.3f | spread(q95-q05) %7.3f\n",
              name, rho, predicted, mean,
              q(ek, 0.05), q(ek, 0.25), q(ek, 0.50), q(ek, 0.75), q(ek, 0.95),
              *std::min_element(ek.begin(), ek.end()), *std::max_element(ek.begin(), ek.end()),
              q(ek, 0.95) - q(ek, 0.05));
}

int main() {
  std::printf("KURT_BEGIN\n");

  // ---- 解析：实现族的超额峰度对 rho 的依赖 ----------------------------
  std::printf("--- 解析：实现族（独立 t5 混合）exkurt = 6(rho^2+(1-rho)^2) ---\n");
  for (double rho : {0.0, 0.30, 0.50, 0.70}) {
    const double pred = 6.0 * (rho * rho + (1.0 - rho) * (1.0 - rho));
    std::printf("ANALYTIC impl   rho=%.2f -> exkurt %+7.4f   (multivariate t5 would be +6.0000, ratio %.3f)\n",
                rho, pred, 6.0 / pred);
  }
  std::printf("ANALYTIC note: grid uses rho in {0, 0.30, 0.70}; gauss/garch/shortvol only at rho=0.30\n");

  // ---- 模拟：长序列，看估计量本身的分布 -------------------------------
  const int N = 200000;
  const int reps = 24;
  const int T = 4;

  std::printf("--- 模拟：T=%d N=%d reps=%d（每条 rep 内对 T 条序列取均值）---\n", T, N, reps);

  for (double rho : {0.0, 0.30, 0.50, 0.70}) {
    std::vector<double> ek;
    for (int r = 0; r < reps; ++r) {
      const ReturnMatrix m = generate_with_kappa(Family::T5, Composition::Null, T, N, rho, 0.0,
                                                 31337ULL + static_cast<std::uint64_t>(r) * 1013ULL, 0);
      double acc = 0.0;
      std::vector<double> buf(static_cast<std::size_t>(N));
      for (int i = 0; i < T; ++i) {
        for (int t = 0; t < N; ++t) buf[static_cast<std::size_t>(t)] = m.at(i, t);
        acc += exkurt_one(buf);
      }
      ek.push_back(acc / T);
    }
    report("t5_impl", rho, ek, 6.0 * (rho * rho + (1.0 - rho) * (1.0 - rho)));
  }

  for (double rho : {0.0, 0.30, 0.70}) {
    std::vector<double> ek;
    for (int r = 0; r < reps; ++r) {
      const ReturnMatrix m = gen_mvt(T, N, rho, 5.0, 31337ULL + static_cast<std::uint64_t>(r) * 1013ULL);
      double acc = 0.0;
      std::vector<double> buf(static_cast<std::size_t>(N));
      for (int i = 0; i < T; ++i) {
        for (int t = 0; t < N; ++t) buf[static_cast<std::size_t>(t)] = m.at(i, t);
        acc += exkurt_one(buf);
      }
      ek.push_back(acc / T);
    }
    report("mvt5_ref", rho, ek, 6.0);
  }

  // ---- 同一估计量在网格长度 N=266 上的分布 ---------------------------
  std::printf("--- 模拟：网格长度 N=266，T=4, reps=400（估计量在实用样本量下的稳定性）---\n");
  for (double rho : {0.0, 0.30}) {
    std::vector<double> ek;
    for (int r = 0; r < 400; ++r) {
      const ReturnMatrix m = generate_with_kappa(Family::T5, Composition::Null, 4, 266, rho, 0.0,
                                                 555ULL + static_cast<std::uint64_t>(r) * 7919ULL, 0);
      double acc = 0.0;
      std::vector<double> buf(266);
      for (int i = 0; i < 4; ++i) {
        for (int t = 0; t < 266; ++t) buf[static_cast<std::size_t>(t)] = m.at(i, t);
        acc += exkurt_one(buf);
      }
      ek.push_back(acc / 4.0);
    }
    report("t5_impl_N266", rho, ek, 6.0 * (rho * rho + (1.0 - rho) * (1.0 - rho)));
  }

  // ---- GARCH：四阶矩存在性 + 样本方差的向下偏 ------------------------
  std::printf("--- GARCH: 四阶矩与样本方差 ---\n");
  {
    const double alpha = 0.08, beta = 0.90, Ez4 = 9.0;
    const double cond = 1.0 - beta * beta - 2.0 * alpha * beta - alpha * alpha * Ez4;
    std::printf("GARCH_M4 cond=1-b^2-2ab-a^2E[z^4]=%+.4f -> %s\n", cond,
                cond > 0.0 ? "finite" : "INFINITE (sample kurtosis diverges with N)");
  }
  for (int N2 : {126, 266, 520, 2000}) {
    std::vector<double> sv;
    for (int r = 0; r < 200; ++r) {
      const ReturnMatrix m = generate_with_kappa(Family::Garch, Composition::Null, 4, N2, 0.30, 0.0,
                                                 999ULL + static_cast<std::uint64_t>(r) * 6151ULL, 0);
      double acc = 0.0;
      std::vector<double> buf(static_cast<std::size_t>(N2));
      for (int i = 0; i < 4; ++i) {
        for (int t = 0; t < N2; ++t) buf[static_cast<std::size_t>(t)] = m.at(i, t);
        double mu = 0.0;
        for (double v : buf) mu += v;
        mu /= N2;
        double v2 = 0.0;
        for (double v : buf) { const double d = v - mu; v2 += d * d; }
        acc += v2 / (N2 - 1);
      }
      sv.push_back(std::sqrt(acc / 4.0) / kSigmaP);   // 样本 sd / 理论 sd
    }
    double mean = 0.0;
    for (double v : sv) mean += v;
    mean /= static_cast<double>(sv.size());
    std::printf("GARCH_SD N=%4d | E[sample sd]/sigma = %.4f  [q05 %.4f, q95 %.4f]  (unit variance would be 1.0000)\n",
                N2, mean, q(sv, 0.05), q(sv, 0.95));
  }

  std::printf("KURT_DONE\n");
  return 0;
}
