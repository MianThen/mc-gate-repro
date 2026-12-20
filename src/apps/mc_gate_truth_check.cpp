// AC-08：τ 回收（单格 |z|≤4.5，全局 Σz² ≤ chi2_{df}(0.99)，df=实测面板数，运行时计算）
#include <cstdio>
#include <cstdint>
#include <cstddef>
#include <cmath>
#include <string>
#include <vector>
#include <unordered_map>
#include <algorithm>
#include "mc_gate_grid_cells.inc"
#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_streams.h"
#include "mc_gate_baselines.h"

static const char* comp_name(int c) {
    switch (c) {
        case 0: return "null";
        case 1: return "one_good";
        case 2: return "mixed";
        case 3: return "mixed_signed";
        case 4: return "all_negative";
    }
    return "null";
}
// 运行时 χ² 分位（Wilson–Hilferty）。禁止把由计数导出的常数写死：
// 任何 config 变动都会静默改变 df，写死的限值不会跟着变。
static double chi2_q99(int df) {
    if (df <= 0) return 0.0;
    const double z = 2.3263478740408408;   // Phi^{-1}(0.99)
    const double t = 1.0 - 2.0 / (9.0 * df) + z * std::sqrt(2.0 / (9.0 * df));
    return df * t * t * t;
}
static double c_kappa(int fam) {           // §3.5
    switch (fam) {
        case 0: return 0.5;                // gauss  kappa=0
        case 1: return 2.0;                // t5     kappa=6
        case 2: return 3.5;                // garch  kappa=12（保守）
        default: return 4.25;              // shortvol kappa=15（保守）
    }
}
int main() {
    using namespace mc_gate;
    constexpr std::uint64_t run_seed = 20261027ULL;
    constexpr int REPS = 200;
    const int total = static_cast<int>(sizeof(kGridCells) / sizeof(kGridCells[0]));

    std::unordered_map<std::string, int> done;
    double sum_z2 = 0.0;
    double max_abs_z = 0.0;
    int panels = 0;
    int bad_cell = 0;

    for (int k = 0; k < total; ++k) {
        const GridCell& c = kGridCells[k];
        const std::string key = dataset_key(comp_name(c.comp), c.S, c.N, c.T, c.rho, c.dist, c.p, c.ds);
        if (done.count(key)) { continue; }   // §5.5：同 panel_ref 只算一次
        done[key] = 1;
        ++panels;

        const Family fam = static_cast<Family>(c.family);
        const Composition comp = static_cast<Composition>(c.comp);
        double sum_sr = 0.0;
        for (int rep = 0; rep < REPS; ++rep) {
            const int kappa = kappa_of(key, rep, 0, run_seed, c.T);
            ReturnMatrix m = generate_with_kappa(fam, comp, c.T, c.N, c.rho, c.S,
                                                 seed_of(key, rep, 0, "ret", run_seed), kappa);
            sum_sr += strategy_sr(m, kappa);
        }
        const double mean_sr = sum_sr / REPS;
        const double var_single = (c.p + c_kappa(c.family) * c.S * c.S) / static_cast<double>(c.N);
        const double se = std::sqrt(var_single / static_cast<double>(REPS));
        const double z = (mean_sr - c.S) / se;
        sum_z2 += z * z;
        if (std::fabs(z) > max_abs_z) max_abs_z = std::fabs(z);
        const int ok = (std::fabs(z) <= 4.5) ? 1 : 0;
        if (!ok) ++bad_cell;
        std::printf("TRUTH cell=%d S=%.4f mean_sr=%.6f se=%.6f z=%.6f ok=%d\n",
                    c.cell_id, c.S, mean_sr, se, z, ok);
    }
    // df = 产出 z 的独立面板数（复用块已被 done 去重，登记格不在 kGridCells 内）。
    const int df = panels;
    const double limit = chi2_q99(df);
    const double margin = (limit > 0.0) ? (sum_z2 - limit) / limit : 0.0;
    const int panels_ok = (sum_z2 <= limit && panels > 0);
    std::printf("TRUTH_PANELS %d df=%d sum_z2=%.6f limit=%.6f margin=%+.2f%% ok=%d\n",
                panels, df, sum_z2, limit, 100.0 * margin, panels_ok ? 1 : 0);
    // 单格判据贴边即 BOUNDARY：4.4996 与 4.5 的差是四舍五入级，不能算 PASS。
    const double z_limit = 4.5;
    const int boundary = (std::fabs(max_abs_z - z_limit) <= 1e-3) ? 1 : 0;
    const int maxz_ok = (bad_cell == 0 && !boundary);
    std::printf("TRUTH_MAXZ %.6f limit=%.1f bad_cells=%d boundary=%d ok=%d\n",
                max_abs_z, z_limit, bad_cell, boundary, maxz_ok ? 1 : 0);
    std::printf("AC08_OK %d\n", (maxz_ok && panels_ok) ? 1 : 0);
    std::printf("TRUTH_DONE\n");
    return 0;
}
