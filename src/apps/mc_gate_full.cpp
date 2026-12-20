#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_baselines.h"
#include "mc_gate_adapter.h"
#include "mc_gate_output.h"
#include "mc_gate_replay.h"
#include "mc_gate_grid_cells.inc"
#include "mc_gate_onc.h"
#include "mc_gate_runner.h"

#include <cstdint>
#include <cstddef>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <cmath>
#include <span>
#include <cstdlib>
#include <filesystem>
#include <system_error>

static const char* comp_name(mc_gate::Composition cc) {
    switch (cc) {
        case mc_gate::Composition::Null:        return "null";
        case mc_gate::Composition::OneGood:     return "one_good";
        case mc_gate::Composition::Mixed:       return "mixed";
        case mc_gate::Composition::MixedSigned: return "mixed_signed";
        case mc_gate::Composition::AllNegative: return "all_negative";
    }
    return "null";
}

static std::vector<double> corr_of(const mc_gate::ReturnMatrix& m) {
    const int T = m.T;
    const int N = m.N;
    std::vector<double> mu(T, 0.0), sd(T, 0.0);
    for (int i = 0; i < T; ++i) {
        double s = 0.0;
        for (int t = 0; t < N; ++t) s += m.at(i, t);
        mu[static_cast<std::size_t>(i)] = s / N;
        double v = 0.0;
        for (int t = 0; t < N; ++t) {
            const double d = m.at(i, t) - mu[static_cast<std::size_t>(i)];
            v += d * d;
        }
        sd[static_cast<std::size_t>(i)] = std::sqrt(v / (N - 1));
    }
    std::vector<double> c(static_cast<std::size_t>(T) * static_cast<std::size_t>(T), 0.0);
    for (int a = 0; a < T; ++a) {
        c[static_cast<std::size_t>(a) * static_cast<std::size_t>(T) + static_cast<std::size_t>(a)] = 1.0;
        for (int b = a + 1; b < T; ++b) {
            double s = 0.0;
            for (int t = 0; t < N; ++t)
                s += (m.at(a, t) - mu[static_cast<std::size_t>(a)]) *
                     (m.at(b, t) - mu[static_cast<std::size_t>(b)]);
            const double den = (N - 1) * sd[static_cast<std::size_t>(a)] * sd[static_cast<std::size_t>(b)];
            double r = den > 0.0 ? s / den : 0.0;
            if (r > 1.0) r = 1.0;
            if (r < -1.0) r = -1.0;
            c[static_cast<std::size_t>(a) * static_cast<std::size_t>(T) + static_cast<std::size_t>(b)] = r;
            c[static_cast<std::size_t>(b) * static_cast<std::size_t>(T) + static_cast<std::size_t>(a)] = r;
        }
    }
    return c;
}

int main(int argc, char** argv) {
    using namespace mc_gate;

    int limit = -1;
    int cap = 0;
    int skip = 0;
    const char* outdir = "/tmp/qgate/C27";
    int cell_id_arg = -1;
    bool limit_explicit = false;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--out") == 0 && i + 1 < argc) {
            outdir = argv[i + 1];
            ++i;
        } else if (std::strcmp(argv[i], "--cell-id") == 0 && i + 1 < argc) {
            cell_id_arg = std::atoi(argv[i + 1]);
            ++i;
        } else if (std::strcmp(argv[i], "--limit") == 0 && i + 1 < argc) {
            limit = std::atoi(argv[i + 1]);
            limit_explicit = true;
            ++i;
        } else if (std::strcmp(argv[i], "--reps-cap") == 0 && i + 1 < argc) {
            cap = std::atoi(argv[i + 1]);
            ++i;
        } else if (std::strcmp(argv[i], "--skip") == 0 && i + 1 < argc) {
            skip = std::atoi(argv[i + 1]);
            ++i;
        }
    }

    const int total = static_cast<int>(sizeof(kGridCells) / sizeof(kGridCells[0]));
    if (limit < 0) limit = total;   // 默认全量：写死行数会让新增格被静默跳过
    long long ac41_ok = 0;
    if (cell_id_arg >= 0) {
        int pos = -1;
        for (int k = 0; k < total; ++k) {
            if (kGridCells[k].cell_id == cell_id_arg) { pos = k; break; }
        }
        if (pos < 0) {
            std::fprintf(stderr, "mc_gate_full: --cell-id %d not found\n", cell_id_arg);
            return 2;
        }
        skip = pos;
        if (!limit_explicit) limit = 1;   // --cell-id 默认只跑这一格
    }
    if (skip < 0) skip = 0;
    if (skip > total) skip = total;
    if (limit > total - skip) limit = total - skip;
    if (limit < 0) limit = 0;

    std::printf("GRID total=%d limit=%d\n", total, limit);

    std::error_code dir_ec;
    std::filesystem::create_directories(outdir, dir_ec);
    const std::string agg_path = std::string(outdir) + "/aggregates.jsonl";
    const std::string pan_path = std::string(outdir) + "/panels.jsonl";
    FILE* fa = std::fopen(agg_path.c_str(), "wb");
    if (fa == nullptr) {
        std::fprintf(stderr, "mc_gate_full: 无法写入 %s\n", agg_path.c_str());
        return 1;
    }
    FILE* fp_panels = std::fopen(pan_path.c_str(), "wb");
    if (fp_panels == nullptr) {
        std::fprintf(stderr, "mc_gate_full: 无法写入 panels.jsonl\n");
        return 1;
    }
    std::vector<OutputRecord> outs;
    long long rawt_eq_ok = 0, rawt_eq_bad = 0, rawt_skip = 0;

    for (int k = skip; k < skip + limit; ++k) {
        const GridCell& c = kGridCells[k];
        int reps = (cap > 0 && c.reps > cap) ? cap : c.reps;
        int sel[6] = {0, 0, 0, 0, 0, 0};
        int fam_sel = 0;
        std::uint64_t fp = 0;
        int invalid = 0;
        const char* arm = (c.mode == 1) ? "GATE_DsrOnly"
                        : (c.mode == 2) ? "GATE_FdrOnly"
                        : (c.mode == 3) ? "GATE_RawT" : "GATE_Full";

        for (int rep = 0; rep < reps; ++rep) {
            bool bad_rep = false;
            bool any[6] = {false, false, false, false, false, false};
            bool have_pick = false;
            long long pick_idx = 0;
            bool pick_ab = false;
            std::string pick_rsn = "selected";
            RuleResult r1, r2, r3, r4, r5;

            for (int d_i = 0; d_i < c.cpr; ++d_i) {
                Family fam = static_cast<Family>(c.family);
                Composition cmp = static_cast<Composition>(c.comp);
                std::string key = dataset_key(comp_name(cmp), c.S, c.N, c.T, c.rho, c.dist, c.p, c.ds + d_i);
                ReturnMatrix m = generate_panel(fam, cmp, c.T, c.N, c.rho, c.S, key, rep, 0, 20261027ULL);
                fp = fnv1a64_bytes(m.r.data(), m.r.size() * sizeof(double));
                std::vector<double> flat(static_cast<std::size_t>(c.T) * static_cast<std::size_t>(c.N));
                for (int i = 0; i < c.T; ++i) {
                    for (int t = 0; t < c.N; ++t) {
                        flat[static_cast<std::size_t>(i) * static_cast<std::size_t>(c.N) + static_cast<std::size_t>(t)] = m.at(i, t);
                    }
                }
                std::fprintf(fp_panels, "{\"cell_id\":%d,\"ds\":%d,\"key\":\"%s\"}\n",
                             c.cell_id, c.ds + d_i, key.c_str());
                ResearchWindow w{ std::span<const double>(flat.data(), flat.size()),
                                  static_cast<std::size_t>(c.T), static_cast<std::size_t>(c.N), fp };
                WindowStats st = make_window_stats(w, false);
                if (st.T != c.T || st.N != c.N || st.sr.size() != static_cast<std::size_t>(c.T)) {
                    std::printf("AC41_FAIL cell=%d stats.T=%d want=%d stats.N=%d want=%d sr=%zu\n",
                                c.cell_id, st.T, c.T, st.N, c.N, st.sr.size());
                    return 2;
                }
                ++ac41_ok;

                if (st.abstain) {
                    ++invalid;
                    std::printf("INVALID cell=%d ds=%d rep=%d\n", c.cell_id, c.ds + d_i, rep);
                    bad_rep = true;
                    break;
                }

                if (c.ocn != 0) {
                    std::vector<double> corr = corr_of(m);
                    OncSpec spec;
                    OncResult oc = onc_partition(corr, static_cast<std::uint32_t>(c.T), spec);
                    if (oc.status != OncStatus::OK) {
                        st.abstain = true;
                    }
                }

                const GateMode gm = static_cast<GateMode>(c.mode);
                Decision dec = decide_from_stats(st, RuleConfig{ gm, c.q, 0.05 });
                r1 = rule_b0(m);
                r2 = rule_b1(m, 0.05);
                r3 = rule_b2(m);
                r4 = rule_b3(m);
                r5 = rule_b4_cscv(m, 6, 0.5);

                if (dec.selected) ++fam_sel;
                if (st.abstain) {
                    ++rawt_skip;
                } else {
                    Decision dec_raw = decide_from_stats(st, RuleConfig{ GateMode::RawT, c.q, 0.05 });
                    if (dec_raw.selected == r2.selected) ++rawt_eq_ok; else ++rawt_eq_bad;
                }
                any[0] = any[0] || dec.selected;
                any[1] = any[1] || r1.selected;
                any[2] = any[2] || r2.selected;
                any[3] = any[3] || r3.selected;
                any[4] = any[4] || r4.selected;
                any[5] = any[5] || r5.selected;
                // §7.2：abstain 是决策结果，与是否选中无关，必须独立记录。
                // 旧写法把它塞进 selected 分支，导致弃权 reps 的 abstain 恒为 0
                // （decide.h 的弃权检查早于 mode 分派，弃权时 selected 必为 false）。
                if (dec.abstain) {
                    pick_ab = true;
                    if (!have_pick) {
                        pick_rsn = dec.reason ? std::string(dec.reason) : std::string("abstained");
                    }
                }
                if (!have_pick && dec.selected) {
                    have_pick = true;
                    pick_idx = static_cast<long long>(dec.index);
                    pick_rsn = dec.reason ? std::string(dec.reason) : std::string("selected");
                }
            }

            if (bad_rep) continue;

            auto push1 = [&](const char* id, bool sel_flag, long long idx, bool ab, std::string rsn) {
                OutputRecord o{};
                o.cell_id = c.cell_id;
                o.rep_id = rep;
                o.rule_id = id;
                o.selected = sel_flag;
                o.index = idx;
                o.abstain = ab;
                o.returns_sha256 = fp;
                o.reason = std::move(rsn);
                outs.push_back(o);
            };

            if (any[0]) ++sel[0];
            if (any[1]) ++sel[1];
            if (any[2]) ++sel[2];
            if (any[3]) ++sel[3];
            if (any[4]) ++sel[4];
            if (any[5]) ++sel[5];

            push1(arm, any[0], pick_idx, pick_ab, pick_rsn);
            push1("B0", any[1], static_cast<long long>(r1.index), false, "baseline");
            push1("B1", any[2], static_cast<long long>(r2.index), false, "baseline");
            push1("B2", any[3], static_cast<long long>(r3.index), false, "baseline");
            push1("B3", any[4], static_cast<long long>(r4.index), false, "baseline");
            push1("B4", any[5], static_cast<long long>(r5.index), false, "baseline");
        }

        const int valid = reps - invalid;

        if (c.cpr > 1) {
            std::printf("RETK10 cell=%d cpr=%d fam_sel=%d any_sel=%d reps=%d\n",
                        c.cell_id, c.cpr, fam_sel, sel[0], valid);
        }

        const char* rule_names[6] = {arm, "B0", "B1", "B2", "B3", "B4"};
        for (int i = 0; i < 6; ++i) {
            std::fprintf(fa, "{\"cell_id\":%d,\"rule\":\"%s\",\"reps\":%d,\"selected\":%d}\n",
                         c.cell_id, rule_names[i], valid, sel[i]);
        }

        std::printf("OCNCELL cell=%d ocn=%d\n", c.cell_id, c.ocn);
        std::printf("CELL %d %d %d\n", c.cell_id, valid, valid * 6);
    }

    std::fclose(fa);
    std::fclose(fp_panels);

    write_decisions_jsonl_gz("/tmp/qgate/C27/decisions.jsonl.gz", outs);

    std::printf("AGG_CELLS %d\n", limit * 6);
    std::printf("RECORDS %zu\n", outs.size());

    std::printf("RAWTEQ ok=%lld bad=%lld skip=%lld\n", rawt_eq_ok, rawt_eq_bad, rawt_skip);
    std::printf("AC41 ok=%lld\n", ac41_ok);
    std::printf("GRID_DONE\n");

    return 0;
}
