// dgp_moment_audit.cpp — §5.3 族矩审计
//
// 问题：Does each family reproduce the moments it states?
//
// 做法：对 mc_gate_dgp.h 的 generate_with_kappa 逐族采样，报
//   sd / 超额峰度 / acf1(r) / acf1(|r|) / 平均相关，
// 与 (a) 该族在 §4.2 中声明的矩、(b) **该声明字面所指的真实分布**（真多元 t 参考实现）
// 对账。第三条是关键：只比数字不比分布，会把"标错名字"读成"矩对上了"。
//
// 四组输出：
//   ROW/TAIL  — 网格实际点上逐族的矩与尾共现
//   DIST      — 样本超额峰度在 rep 间的分位数（判断"矩可测"还是"矩不可测"）
//   CONV      — 同一族随 N 的收敛（分离有限样本效应与真实律）
//   CACHE     — 注入检验：normal_z 的 thread_local 缓存是否跨面板泄漏
//
// 编译：g++ -O2 -std=c++20 -I<.../performance_analytics> dgp_moment_audit.cpp -o dgp_moment_audit
// 输出：仅 stdout，一行一条，便于 §5.3 引行号。

#include "mc_gate_dgp.h"

#include <cstdio>
#include <cmath>
#include <vector>
#include <algorithm>

using namespace mc_gate;

// ---------------------------------------------------------------------------
// 单序列统计
// ---------------------------------------------------------------------------
struct SeriesStats {
  double mean = 0.0;
  double sd = 0.0;
  double exkurt = 0.0;   // 超额峰度（biased，与 P4-1 同口径）
  double acf1 = 0.0;     // lag-1 自相关（r）
  double acfabs1 = 0.0;  // lag-1 自相关（|r - mean|）
};

static SeriesStats series_stats(const std::vector<double>& x) {
  SeriesStats s;
  const int n = static_cast<int>(x.size());
  if (n < 3) return s;
  double sum = 0.0;
  for (double v : x) sum += v;
  s.mean = sum / n;

  double m2 = 0.0, m4 = 0.0;
  for (double v : x) {
    const double d = v - s.mean;
    const double d2 = d * d;
    m2 += d2;
    m4 += d2 * d2;
  }
  m2 /= n;
  m4 /= n;
  s.sd = std::sqrt(m2);
  s.exkurt = (m2 > 0.0) ? (m4 / (m2 * m2) - 3.0) : 0.0;

  double c1 = 0.0;
  for (int t = 0; t + 1 < n; ++t) c1 += (x[t] - s.mean) * (x[t + 1] - s.mean);
  c1 /= n;
  s.acf1 = (m2 > 0.0) ? (c1 / m2) : 0.0;

  std::vector<double> a(static_cast<std::size_t>(n));
  double am = 0.0;
  for (int t = 0; t < n; ++t) { a[static_cast<std::size_t>(t)] = std::fabs(x[t] - s.mean); am += a[static_cast<std::size_t>(t)]; }
  am /= n;
  double av = 0.0, ac = 0.0;
  for (int t = 0; t < n; ++t) { const double d = a[static_cast<std::size_t>(t)] - am; av += d * d; }
  for (int t = 0; t + 1 < n; ++t) ac += (a[static_cast<std::size_t>(t)] - am) * (a[static_cast<std::size_t>(t) + 1] - am);
  av /= n;
  ac /= n;
  s.acfabs1 = (av > 0.0) ? (ac / av) : 0.0;
  return s;
}

static void series_moments(const ReturnMatrix& m, double& sd, double& ek, double& a1, double& aa) {
  sd = ek = a1 = aa = 0.0;
  std::vector<double> buf(static_cast<std::size_t>(m.N));
  for (int i = 0; i < m.T; ++i) {
    for (int t = 0; t < m.N; ++t) buf[static_cast<std::size_t>(t)] = m.at(i, t);
    const SeriesStats s = series_stats(buf);
    sd += s.sd; ek += s.exkurt; a1 += s.acf1; aa += s.acfabs1;
  }
  if (m.T > 0) { sd /= m.T; ek /= m.T; a1 /= m.T; aa /= m.T; }
}

// 面板内 i<j 的有符号平均相关（不是 mean_abs_corr）
static double mean_signed_corr(const ReturnMatrix& m) {
  if (m.T < 2 || m.N < 3) return 0.0;
  std::vector<double> mu(static_cast<std::size_t>(m.T), 0.0), sd(static_cast<std::size_t>(m.T), 0.0);
  for (int i = 0; i < m.T; ++i) {
    double s = 0.0;
    for (int t = 0; t < m.N; ++t) s += m.at(i, t);
    mu[static_cast<std::size_t>(i)] = s / m.N;
    double v = 0.0;
    for (int t = 0; t < m.N; ++t) { const double d = m.at(i, t) - mu[static_cast<std::size_t>(i)]; v += d * d; }
    sd[static_cast<std::size_t>(i)] = std::sqrt(v / (m.N - 1));
  }
  double acc = 0.0;
  long long cnt = 0;
  for (int a = 0; a < m.T; ++a)
    for (int b = a + 1; b < m.T; ++b) {
      double cov = 0.0;
      for (int t = 0; t < m.N; ++t)
        cov += (m.at(a, t) - mu[static_cast<std::size_t>(a)]) * (m.at(b, t) - mu[static_cast<std::size_t>(b)]);
      cov /= (m.N - 1);
      const double den = sd[static_cast<std::size_t>(a)] * sd[static_cast<std::size_t>(b)];
      acc += (den > 0.0) ? (cov / den) : 0.0;
      ++cnt;
    }
  return (cnt > 0) ? acc / static_cast<double>(cnt) : 0.0;
}

// ---------------------------------------------------------------------------
// 真多元 t(ν) 参考：g ~ N(0, Σ), Σ=(1-ρ)I+ρJ；r = g·sqrt((ν-2)/ν)/sqrt(W/ν)
// 这是 §4.2 表格里 "multivariate t, ν=5" 字面上所指的分布。
// 输出为**单位方差**，与 kSigmaP 无关（只比形状量）。
// ---------------------------------------------------------------------------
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

// ---------------------------------------------------------------------------
struct MomentEst { double v = 0.0, se = 0.0; };

struct Accum {
  int n = 0;
  double s = 0.0, s2 = 0.0;
  void add(double x) { ++n; s += x; s2 += x * x; }
  MomentEst est() const {
    MomentEst e;
    if (n < 1) return e;
    e.v = s / n;
    if (n >= 2) {
      const double var = (s2 - n * e.v * e.v) / (n - 1);
      e.se = std::sqrt(var > 0.0 ? var : 0.0) / std::sqrt(static_cast<double>(n));
    }
    return e;
  }
};

struct PanelAccum {
  Accum sd_rel, exkurt, acf1, acfabs1, mcorr;
  std::vector<double> ek_all;
  int reps = 0;
};

static void accum_panel(PanelAccum& pa, const ReturnMatrix& m, bool norm_by_kp = true) {
  double sd = 0, ek = 0, a1 = 0, aa = 0;
  series_moments(m, sd, ek, a1, aa);
  pa.sd_rel.add(norm_by_kp ? (sd / kSigmaP) : sd);
  pa.exkurt.add(ek);
  pa.ek_all.push_back(ek);
  pa.acf1.add(a1);
  pa.acfabs1.add(aa);
  pa.mcorr.add(mean_signed_corr(m));
  ++pa.reps;
}

static double quantile(std::vector<double> v, double q) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  const double pos = q * (static_cast<double>(v.size()) - 1.0);
  const std::size_t lo = static_cast<std::size_t>(std::floor(pos));
  const std::size_t hi = static_cast<std::size_t>(std::ceil(pos));
  const double f = pos - static_cast<double>(lo);
  return v[lo] * (1.0 - f) + v[hi] * f;
}

// 尾共现：( 条件率, 边际率 )
static void tail_rates(const ReturnMatrix& m, double c, double& cond_rate, double& marg_rate) {
  cond_rate = 0.0; marg_rate = 0.0;
  if (m.T < 2) return;
  std::vector<double> mu(static_cast<std::size_t>(m.T)), sd(static_cast<std::size_t>(m.T));
  for (int i = 0; i < m.T; ++i) {
    double s = 0.0;
    for (int t = 0; t < m.N; ++t) s += m.at(i, t);
    mu[static_cast<std::size_t>(i)] = s / m.N;
    double v = 0.0;
    for (int t = 0; t < m.N; ++t) { const double x = m.at(i, t) - mu[static_cast<std::size_t>(i)]; v += x * x; }
    sd[static_cast<std::size_t>(i)] = std::sqrt(v / (m.N - 1));
  }
  long long n_pair = 0, n_j = 0, n_i = 0, n_ij = 0;
  for (int i = 0; i < m.T; ++i)
    for (int j = 0; j < m.T; ++j) {
      if (i == j) continue;
      for (int t = 0; t < m.N; ++t) {
        const bool ei = std::fabs(m.at(i, t) - mu[static_cast<std::size_t>(i)]) > c * sd[static_cast<std::size_t>(i)];
        const bool ej = std::fabs(m.at(j, t) - mu[static_cast<std::size_t>(j)]) > c * sd[static_cast<std::size_t>(j)];
        ++n_pair;
        if (ej) ++n_j;
        if (ei) ++n_i;
        if (ei && ej) ++n_ij;
      }
    }
  marg_rate = (n_pair > 0) ? static_cast<double>(n_j) / n_pair : 0.0;
  cond_rate = (n_i > 0) ? static_cast<double>(n_ij) / n_i : 0.0;
}

static const char* fam_name(Family f) {
  switch (f) {
    case Family::Gauss:    return "gauss";
    case Family::T5:       return "t5";
    case Family::Garch:    return "garch";
    case Family::ShortVol: return "shortvol";
  }
  return "?";
}

// t5 族（本实现：独立混合）与真多元 t5 的 derived 超额峰度
static double t5_impl_target(double rho) { return 6.0 * (rho * rho + (1.0 - rho) * (1.0 - rho)); }

static void run_family(Family fam, double rho, int T, int N, int reps,
                       std::uint64_t seed0, const char* tag) {
  PanelAccum pa;
  Accum tail_cond, tail_marg;
  for (int r = 0; r < reps; ++r) {
    const ReturnMatrix m = generate_with_kappa(fam, Composition::Null, T, N, rho, 0.0,
                                               seed0 + static_cast<std::uint64_t>(r) * 7919ULL, 0);
    accum_panel(pa, m);
    if (fam == Family::Gauss || fam == Family::T5) {
      double cr = 0.0, mr = 0.0;
      tail_rates(m, 3.0, cr, mr);
      if (mr > 0.0) { tail_cond.add(cr); tail_marg.add(mr); }
    }
  }
  const MomentEst sd = pa.sd_rel.est();
  const MomentEst ek = pa.exkurt.est();
  const MomentEst a1 = pa.acf1.est();
  const MomentEst aa = pa.acfabs1.est();
  const MomentEst mc = pa.mcorr.est();

  double d_ek = 0.0;
  const char* d_ek_note = "0";
  if (fam == Family::T5) { d_ek = t5_impl_target(rho); d_ek_note = "6(rho^2+(1-rho)^2)"; }
  else if (fam == Family::Garch) { d_ek = std::nan(""); d_ek_note = "none(4th moment infinite)"; }
  else if (fam == Family::ShortVol) { d_ek = std::nan(""); d_ek_note = "none(not a §4.2 family)"; }

  std::printf("ROW  %s %-9s rho=%.2f N=%6d T=%3d reps=%4d | sd/sigp %8.4f (1.0000+-%.4f) | exkurt %+9.3f (derived %+9.3f %s, +-%.3f) | acf1 %+8.4f (+-%.4f) | acfabs1 %+8.4f (+-%.4f) | mcorr %+7.4f (%.4f+-%.4f)\n",
              tag, fam_name(fam), rho, N, T, pa.reps,
              sd.v, sd.se,
              ek.v, d_ek, d_ek_note, ek.se,
              a1.v, a1.se,
              aa.v, aa.se,
              mc.v, rho, mc.se);
  if (tail_cond.n > 0) {
    const MomentEst tc = tail_cond.est(), tm = tail_marg.est();
    std::printf("TAIL %s %-9s rho=%.2f | P(|rj|>3sd | |ri|>3sd)=%.4f  P(|rj|>3sd)=%.4f  ratio=%6.2f\n",
                tag, fam_name(fam), rho, tc.v, tm.v, (tm.v > 0 ? tc.v / tm.v : 0.0));
  }
  if (pa.ek_all.size() >= 20) {
    std::printf("DIST %s %-9s rho=%.2f N=%6d | exkurt q05/q25/q50/q75/q95 = %+.2f / %+.2f / %+.2f / %+.2f / %+.2f   (mean %+.3f)\n",
                tag, fam_name(fam), rho, N,
                quantile(pa.ek_all, 0.05), quantile(pa.ek_all, 0.25), quantile(pa.ek_all, 0.50),
                quantile(pa.ek_all, 0.75), quantile(pa.ek_all, 0.95), ek.v);
  }
}

// ---------------------------------------------------------------------------
// CACHE 注入检验：normal_z 的 thread_local 缓存是否跨面板泄漏
// 先抽奇数次正态（让缓存留下一个值），再生成面板；与未预热时逐位比较。
// ---------------------------------------------------------------------------
static std::uint64_t digest(const ReturnMatrix& m) {
  std::uint64_t h = 1469598103934665603ULL;
  for (double v : m.r) {
    std::uint64_t bits = 0;
    static_assert(sizeof(bits) == sizeof(v), "double must be 64-bit");
    __builtin_memcpy(&bits, &v, sizeof(bits));
    for (int k = 0; k < 8; ++k) {
      h ^= (bits >> (8 * k)) & 0xFFULL;
      h *= 1099511628211ULL;
    }
  }
  return h;
}

static void cache_leak_test() {
  const int T = 4, N = 266;
  const double rho = 0.30;
  const std::uint64_t sd0 = 424242ULL;

  const std::uint64_t h_clean = digest(generate_with_kappa(Family::T5, Composition::Null, T, N, rho, 0.0, sd0, 0));

  // 预热：抽 1 次正态 → 缓存留 1 个值（Box-Muller 的第二个）
  { Pcg64 g(999); (void)normal_z(g); }
  const std::uint64_t h_primed = digest(generate_with_kappa(Family::T5, Composition::Null, T, N, rho, 0.0, sd0, 0));

  std::printf("CACHE leak_test T=%d N=%d seed=%llu | clean=%016llx primed=%016llx -> %s\n",
              T, N, (unsigned long long)sd0,
              (unsigned long long)h_clean, (unsigned long long)h_primed,
              (h_clean == h_primed) ? "NO_LEAK" : "LEAK");

  // 同一面板连跑两次（缓存应在面板末尾为空）
  const std::uint64_t h_again = digest(generate_with_kappa(Family::T5, Composition::Null, T, N, rho, 0.0, sd0, 0));
  std::printf("CACHE repeat_test | first=%016llx again=%016llx -> %s\n",
              (unsigned long long)h_clean, (unsigned long long)h_again,
              (h_clean == h_again) ? "STABLE" : "UNSTABLE");

  // 面板消耗的正态数奇偶（决定缓存是否在面板末尾残留）
  // gauss/t5: N 次 f + T*N 次 e；t5 每次 6 个正态，gauss 每次 1 个
  std::printf("CACHE parity N=266: gauss T=4 -> %d normals (even), t5 T=4 -> %d (even)\n",
              266 * (1 + 4), 6 * 266 * (1 + 4));
}

// ---------------------------------------------------------------------------
int main() {
  std::printf("DGP_AUDIT_BEGIN\n");
  std::printf("PARAMS kP=%.4f kScale=%.9f kSigmaP=%.12e\n", kP, kScale, kSigmaP);

  // ---- GARCH 四阶矩存在性（解析） -------------------------------------
  {
    const double alpha = 0.08, beta = 0.90, Ez4 = 9.0;   // t5: E[z^4]=9
    const double cond = 1.0 - beta * beta - 2.0 * alpha * beta - alpha * alpha * Ez4;
    std::printf("GARCH_M4 alpha=%.2f beta=%.2f phi=%.2f E[z^4]=%.1f | 1-b^2-2ab-a^2*E[z^4] = %+.4f -> %s\n",
                alpha, beta, alpha + beta, Ez4, cond,
                cond > 0.0 ? "finite 4th moment" : "INFINITE 4th moment");
    std::printf("GARCH_VAR omega=%.4f 1-a-b=%.4f -> unconditional var=%.4f\n",
                0.02, 1.0 - alpha - beta, 0.02 / (1.0 - alpha - beta));
  }

  const std::uint64_t S0 = 20261115ULL;
  const int R = 200;

  std::printf("--- GRID: 各族在网格实际点上（gauss/garch/shortvol 只出现 rho=0.30）---\n");
  run_family(Family::Gauss,    0.30, 4,   266, R, S0,      "GRID");
  run_family(Family::Gauss,    0.30, 100, 266, R, S0 + 1,  "GRID");
  run_family(Family::T5,       0.30, 4,   266, R, S0 + 2,  "GRID");
  run_family(Family::T5,       0.30, 100, 266, R, S0 + 3,  "GRID");
  run_family(Family::Garch,    0.30, 4,   266, R, S0 + 4,  "GRID");
  run_family(Family::Garch,    0.30, 100, 266, R, S0 + 5,  "GRID");
  run_family(Family::ShortVol, 0.30, 4,   266, R, S0 + 6,  "GRID");

  std::printf("--- RHO: t5 族的 rho 依赖（网格有 0 / 0.3 / 0.7）---\n");
  run_family(Family::T5, 0.00, 100, 266, R, S0 + 10, "RHO");
  run_family(Family::T5, 0.70, 100, 266, R, S0 + 11, "RHO");

  std::printf("--- REF: 真多元 t(5)，即 §4.2 标签字面所指的分布 ---\n");
  for (double rho : {0.30, 0.70}) {
    PanelAccum pa;
    Accum tail_cond, tail_marg;
    for (int r = 0; r < R; ++r) {
      const ReturnMatrix m = gen_mvt(4, 266, rho, 5.0, S0 + 100 + static_cast<std::uint64_t>(r) * 7919ULL);
      accum_panel(pa, m, /*norm_by_kp=*/false);
      double cr = 0.0, mr = 0.0;
      tail_rates(m, 3.0, cr, mr);
      if (mr > 0.0) { tail_cond.add(cr); tail_marg.add(mr); }
    }
    const MomentEst ek = pa.exkurt.est(), a1 = pa.acf1.est(), aa = pa.acfabs1.est(), mc = pa.mcorr.est();
    std::printf("ROW  REF mvt5      rho=%.2f N=%6d T=%3d reps=%4d | sd/sigp %8.4f (unit-var ref) | exkurt %+9.3f (derived    +6.000 multivariate-t, +-%.3f) | acf1 %+8.4f (+-%.4f) | acfabs1 %+8.4f (+-%.4f) | mcorr %+7.4f (%.4f+-%.4f)\n",
                rho, 266, 4, pa.reps, ek.v * 0.0 + 1.0,
                ek.v, ek.se, a1.v, a1.se, aa.v, aa.se, mc.v, rho, mc.se);
    const MomentEst tc = tail_cond.est(), tm = tail_marg.est();
    std::printf("TAIL REF mvt5      rho=%.2f | P(|rj|>3sd | |ri|>3sd)=%.4f  P(|rj|>3sd)=%.4f  ratio=%6.2f\n",
                rho, tc.v, tm.v, (tm.v > 0 ? tc.v / tm.v : 0.0));
    std::printf("DIST REF mvt5      rho=%.2f N=%6d | exkurt q05/q25/q50/q75/q95 = %+.2f / %+.2f / %+.2f / %+.2f / %+.2f   (mean %+.3f)\n",
                rho, 266,
                quantile(pa.ek_all, 0.05), quantile(pa.ek_all, 0.25), quantile(pa.ek_all, 0.50),
                quantile(pa.ek_all, 0.75), quantile(pa.ek_all, 0.95), ek.v);
  }

  // ---- CONV：同一族随 N 的收敛（分离有限样本效应与真实律）-------------
  std::printf("--- CONV: N 方向收敛，T=4, rho=0.30, reps=60 ---\n");
  for (int N : {126, 266, 520, 2000, 10000, 100000}) {
    run_family(Family::T5,    0.30, 4, N, 60, S0 + 200, "CONV");
    run_family(Family::Garch, 0.30, 4, N, 60, S0 + 300, "CONV");
  }

  // ---- CACHE 注入检验 -------------------------------------------------
  cache_leak_test();

  std::printf("DGP_AUDIT_DONE\n");
  return 0;
}
