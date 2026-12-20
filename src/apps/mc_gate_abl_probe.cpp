#include "mc_gate_seed.h"
#include "mc_gate_dgp.h"
#include "mc_gate_panel.h"
#include "mc_gate_baselines.h"
#include "mc_gate_adapter.h"
#include "mc_gate_decide.h"

#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <vector>
#include <span>
#include <string>
#include <algorithm>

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

int main(int argc, char** argv) {
    using namespace mc_gate;

    int T = 100;
    int N = 126;
    double rho = 0.3;
    double S = 0.0;
    int reps = 800;

    for (int i = 1; i < argc; ++i) {
        if (std::strcmp(argv[i], "--T") == 0 && i + 1 < argc) {
            T = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--N") == 0 && i + 1 < argc) {
            N = std::atoi(argv[++i]);
        } else if (std::strcmp(argv[i], "--rho") == 0 && i + 1 < argc) {
            rho = std::atof(argv[++i]);
        } else if (std::strcmp(argv[i], "--S") == 0 && i + 1 < argc) {
            S = std::atof(argv[++i]);
        } else if (std::strcmp(argv[i], "--reps") == 0 && i + 1 < argc) {
            reps = std::atoi(argv[++i]);
        }
    }

    const Composition cmp = (S == 0.0) ? Composition::Null : Composition::OneGood;
    const std::string key = dataset_key(comp_name(cmp), S, N, T, rho, "t5", 50.4, 0);
    long long cnt_full = 0, cnt_dsr = 0, cnt_fdr = 0, cnt_raw = 0, cnt_b1 = 0;
    long long b_dsr = 0, c_dsr = 0, b_fdr = 0, c_fdr = 0, raw_b1_diff = 0;
    long long full_in_dsr = 1, dsr_in_full = 1, full_in_fdr = 1, fdr_in_full = 1;
    long long n_bh_dom = 0, n_dsr_dom = 0;
    double te_sum = 0.0, dsr_sum = 0.0, bh_sum = 0.0, full_sum = 0.0, fdr_sum = 0.0;
    long long n_abstain = 0;

    for (int rep = 0; rep < reps; ++rep) {
        ReturnMatrix m = generate_panel(Family::T5, cmp, T, N, rho, S, key, rep, 0, 20261027ULL);
        std::vector<double> flat(static_cast<std::size_t>(T) * static_cast<std::size_t>(N));
        for (int i = 0; i < T; ++i) {
            for (int t = 0; t < N; ++t) {
                flat[static_cast<std::size_t>(i) * static_cast<std::size_t>(N) + static_cast<std::size_t>(t)] = m.at(i, t);
            }
        }
        ResearchWindow w{ std::span<const double>(flat.data(), flat.size()),
                          static_cast<std::size_t>(T), static_cast<std::size_t>(N), 0 };
        WindowStats st = make_window_stats(w, false);

        if (st.abstain) {
            ++n_abstain;
            continue;
        }

        const double te   = gate_teff(static_cast<double>(st.T), st.m);
        const double dsr  = gate_dsr_thr(te, static_cast<double>(st.N), 0.05);
        const double bh   = gate_bh_thr(static_cast<double>(st.T), static_cast<double>(st.N), 0.05);
        const double full = std::max(dsr, bh);
        const double fdr  = std::max(gate_dsr_thr(1.0, static_cast<double>(st.N), 0.05), bh);
        te_sum += te; dsr_sum += dsr; bh_sum += bh; full_sum += full; fdr_sum += fdr;
        if (bh > dsr) { ++n_bh_dom; } else { ++n_dsr_dom; }

        const bool s_full = decide_from_stats(st, RuleConfig{GateMode::Full,    0.05, 0.05}).selected;
        const bool s_dsr  = decide_from_stats(st, RuleConfig{GateMode::DsrOnly, 0.05, 0.05}).selected;
        const bool s_fdr  = decide_from_stats(st, RuleConfig{GateMode::FdrOnly, 0.05, 0.05}).selected;
        const bool s_raw  = decide_from_stats(st, RuleConfig{GateMode::RawT,    0.05, 0.05}).selected;
        const bool s_b1   = rule_b1(m, 0.05).selected;

        if (s_full) ++cnt_full;
        if (s_dsr)  ++cnt_dsr;
        if (s_fdr)  ++cnt_fdr;
        if (s_raw)  ++cnt_raw;
        if (s_b1)   ++cnt_b1;
        if (!s_full && s_dsr) ++b_dsr;
        if (s_full && !s_dsr) ++c_dsr;
        if (!s_full && s_fdr) ++b_fdr;
        if (s_full && !s_fdr) ++c_fdr;
        if (s_raw != s_b1) ++raw_b1_diff;
        if (s_full && !s_dsr) full_in_dsr = 0;
        if (s_dsr && !s_full) dsr_in_full = 0;
        if (s_full && !s_fdr) full_in_fdr = 0;
        if (s_fdr && !s_full) fdr_in_full = 0;
    }

    std::printf("ABL_SCOPE ocn=0 note=assertions_hold_only_in_ocn0\n");
    std::printf("ABL T=%d N=%d rho=%.2f S=%.4f comp=%s reps=%d\n", T, N, rho, S, comp_name(cmp), reps);
    std::printf("ABL_THR te=%.6f dsr=%.6f bh=%.6f full=%.6f fdr=%.6f\n", te_sum / reps, dsr_sum / reps, bh_sum / reps, full_sum / reps, fdr_sum / reps);
    std::printf("ABL_REGIME bh_dominant=%lld dsr_dominant=%lld\n", n_bh_dom, n_dsr_dom);
    std::printf("ABL_COUNT Full=%lld DsrOnly=%lld FdrOnly=%lld RawT=%lld B1=%lld\n", cnt_full, cnt_dsr, cnt_fdr, cnt_raw, cnt_b1);
    std::printf("ABL_DIFF Full_vs_DsrOnly b=%lld c=%lld\n", b_dsr, c_dsr);
    std::printf("ABL_DIFF Full_vs_FdrOnly b=%lld c=%lld\n", b_fdr, c_fdr);
    std::printf("ABL_DIFF RawT_vs_B1 diff=%lld\n", raw_b1_diff);
    std::printf("ABL_SUBSET Full_in_DsrOnly=%lld DsrOnly_in_Full=%lld Full_in_FdrOnly=%lld FdrOnly_in_Full=%lld\n", full_in_dsr, dsr_in_full, full_in_fdr, fdr_in_full);
    std::printf("ABL_ABSTAIN n=%lld of=%d\n", n_abstain, reps);
    std::printf("ABL_DONE\n");

    return 0;
}
