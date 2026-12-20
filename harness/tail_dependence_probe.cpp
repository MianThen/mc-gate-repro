// tail_dependence_probe.cpp — §5.3 决定性诊断
//
// 命题：若族真的是 "multivariate t"，则它在尾部**渐近依赖**（tail dependence λ>0）：
//   P(|r_j|>c | |r_i|>c) 随 c→∞ 趋于一个正数。
// 若族是"独立 t5 混合 + 线性相关"（本实现），则渐近**独立**：该条件率随 c 衰减到 0。
//
// 两者在 c=3 时可能只差 2 倍，在 c=6 时应当分离。故扫 c。
//
// 同时报 |r| 的横截面相关（vol co-movement），作为第二个面。

#include "mc_gate_dgp.h"

#include <cstdio>
#include <cmath>
#include <vector>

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

// 条件率 / 边际率
static void tail_pair(const ReturnMatrix& m, double c, double& cond, double& marg) {
  cond = 0.0; marg = 0.0;
  const int T = m.T, N = m.N;
  if (T < 2) return;
  std::vector<double> mu(T), sd(T);
  for (int i = 0; i < T; ++i) {
    double s = 0.0;
    for (int t = 0; t < N; ++t) s += m.at(i, t);
    mu[i] = s / N;
    double v = 0.0;
    for (int t = 0; t < N; ++t) { const double x = m.at(i, t) - mu[i]; v += x * x; }
    sd[i] = std::sqrt(v / (N - 1));
  }
  long long np = 0, nj = 0, ni = 0, nij = 0;
  for (int i = 0; i < T; ++i)
    for (int j = 0; j < T; ++j) {
      if (i == j) continue;
      for (int t = 0; t < N; ++t) {
        const bool ei = std::fabs(m.at(i, t) - mu[i]) > c * sd[i];
        const bool ej = std::fabs(m.at(j, t) - mu[j]) > c * sd[j];
        ++np; if (ej) ++nj; if (ei) ++ni; if (ei && ej) ++nij;
      }
    }
  marg = np ? static_cast<double>(nj) / np : 0.0;
  cond = ni ? static_cast<double>(nij) / ni : 0.0;
}

// |r| 的横截面平均相关（vol co-movement）
static double abs_corr(const ReturnMatrix& m) {
  const int T = m.T, N = m.N;
  if (T < 2) return 0.0;
  std::vector<double> a(static_cast<std::size_t>(T) * N);
  for (int i = 0; i < T; ++i) {
    double s = 0.0;
    for (int t = 0; t < N; ++t) s += m.at(i, t);
    const double mu = s / N;
    for (int t = 0; t < N; ++t) a[static_cast<std::size_t>(i) * N + t] = std::fabs(m.at(i, t) - mu);
  }
  double acc = 0.0; long long cnt = 0;
  for (int i = 0; i < T; ++i)
    for (int j = i + 1; j < T; ++j) {
      double mi = 0.0, mj = 0.0;
      for (int t = 0; t < N; ++t) { mi += a[static_cast<std::size_t>(i) * N + t]; mj += a[static_cast<std::size_t>(j) * N + t]; }
      mi /= N; mj /= N;
      double c = 0.0, vi = 0.0, vj = 0.0;
      for (int t = 0; t < N; ++t) {
        const double di = a[static_cast<std::size_t>(i) * N + t] - mi;
        const double dj = a[static_cast<std::size_t>(j) * N + t] - mj;
        c += di * dj; vi += di * di; vj += dj * dj;
      }
      const double den = std::sqrt(vi * vj);
      if (den > 0.0) { acc += c / den; ++cnt; }
    }
  return cnt ? acc / cnt : 0.0;
}

int main() {
  const int T = 100, N = 20000;   // 大样本：把 c 推到真正的尾部
  const double rho = 0.30;
  const int reps = 8;
  const double cs[] = {2.5, 3.0, 4.0, 5.0, 6.0, 7.0};

  std::printf("TAILDEP_BEGIN T=%d N=%d rho=%.2f reps=%d\n", T, N, rho, reps);

  // 各族：实现
  struct Case { const char* name; int kind; };   // 0=gauss 1=t5 2=mvt
  const Case cases[] = {{"gauss", 0}, {"t5_impl", 1}, {"mvt5_ref", 2}};

  for (const Case& cs_ : cases) {
    for (double c : cs) {
      double cond_sum = 0.0, marg_sum = 0.0, ac_sum = 0.0;
      for (int r = 0; r < reps; ++r) {
        ReturnMatrix m;
        if (cs_.kind == 0) m = generate_with_kappa(Family::Gauss, Composition::Null, T, N, rho, 0.0, 7000ULL + r, 0);
        else if (cs_.kind == 1) m = generate_with_kappa(Family::T5, Composition::Null, T, N, rho, 0.0, 7000ULL + r, 0);
        else m = gen_mvt(T, N, rho, 5.0, 7000ULL + r);
        double cd = 0.0, mg = 0.0;
        tail_pair(m, c, cd, mg);
        cond_sum += cd; marg_sum += mg; ac_sum += abs_corr(m);
      }
      const double cond = cond_sum / reps, marg = marg_sum / reps;
      std::printf("TAILDEP %-9s c=%.1f | P(|rj|>c*sd)=%.6f  P(|rj|>c*sd | |ri|>c*sd)=%.6f  ratio=%7.3f | corr(|r|)=%.4f\n",
                  cs_.name, c, marg, cond, (marg > 0 ? cond / marg : 0.0), ac_sum / reps);
    }
  }

  // 关键量：c 从 3 到 7，比值是升还是降（渐近依赖 vs 渐近独立）
  std::printf("TAILDEP_DONE\n");
  return 0;
}
