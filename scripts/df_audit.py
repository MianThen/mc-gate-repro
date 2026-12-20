#!/usr/bin/env python3
"""AC-43：面板账目、chi2 的 df、以及二者的**关系**由 config 复算，禁止登记常数。

动机（本轮实测）：chi2 的限值曾被写成 251.7 = chi2_202(0.99)，而 202 来自契约 5.5 的手工表。
该表有两处漂移：
  - ALT 少算 rho 维（登记 81，实际 135）
  - 把无 z 的 9 个登记面板计入 df（实际该从 df 扣掉）
净差 +45：202 -> 247。限值因此错了 20%，且**没有任何检查会发现**。

两个量各有其职：
  D    = 独立面板数（去重 dataset_key，含停用格登记的面板）   -> AC-38
  df   = 产出 z 的面板数 = D - parked_own                     -> chi2 的 df

关键：仅仅分别算出 D 与 df 是不够的。若停用格变 8 或 10，两个数会各自"正确"地漂，
而减法关系悄悄断掉 —— 这正是 202 那个 bug 的机制（局部都对，关系错了）。
故 I3 把关系本身钉住。

不变量：
  I1) D == 全 config 去重 dataset_key 数 == DECLARED 之和
  I2) df == 可运行 cell 去重 dataset_key 数
  I3) parked_own ≜ D − df 必须同时等于
        (a) 独立算出的 |all_keys − live_keys|   （口径一致性）
        (b) PARKED_OWN_EXPECT                    （声明的停用格独占面板数）
      且 df == D − parked_own                     （恒等，挡实现漂移）

用法：python3 tools/mc_gate_df_audit.py [config.json] [--selftest]
"""
import collections
import copy
import json
import math
import sys

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
CFG = ARGS[0] if ARGS else "configs/mc/mc_gate_core_v1.json"

# 契约 5.5 的登记值（v1.4.3：ALT 81->135，合计 202->256）
DECLARED = {"NUL": 27, "ALT": 135, "MIX": 12, "DEC": 12, "NEG": 9,
            "GAR": 18, "GAU": 18, "FRQ": 12, "SVL": 4,
            "BYA": 0, "RET": 9, "ABL": 0, "SWP": 0, "OCN": 0}

# 停用格独占的面板数：RET 的 ds=1..9 各占一个面板，且不产出 z
PARKED_OWN_EXPECT = 9


def dkey(c):
    """必须与 C++ dataset_key() 同构，否则去重口径不一致。"""
    return (c["composition"], round(float(c["S"]), 4), int(c["N"]), int(c["T"]),
            round(float(c["rho"]), 4), c["dist"], round(float(c["p"]), 4), int(c["ds"]))


def chi2_q99(df):
    """Wilson-Hilferty，与 mc_gate_truth_check.cpp 的 chi2_q99 同式。"""
    z = 2.3263478740408408
    return df * (1.0 - 2.0 / (9.0 * df) + z * math.sqrt(2.0 / (9.0 * df))) ** 3


def audit(cells, declared, parked_own_expect=PARKED_OWN_EXPECT):
    """返回 dict：D / df / parked_own / failed_blocks / rel_errors / ok。"""
    live = [c for c in cells if int(c.get("calls_per_rep", 0)) > 0]
    all_keys = {dkey(c) for c in cells}
    live_keys = {dkey(c) for c in live}
    parked_only = all_keys - live_keys

    seen, own = set(), collections.Counter()
    for c in cells:
        if dkey(c) not in seen:
            seen.add(dkey(c))
            own[c.get("block", "?")] += 1

    failed = [(b, own.get(b, 0), d) for b, d in declared.items() if own.get(b, 0) != d]

    D, df = len(all_keys), len(live_keys)
    parked_own = D - df

    # I3：关系断言（三条，任一失败即红）
    rel = []
    if parked_own != len(parked_only):
        rel.append("I3a parked_own=%d != |all_keys-live_keys|=%d"
                   % (parked_own, len(parked_only)))
    if parked_own != parked_own_expect:
        rel.append("I3b parked_own=%d != expect=%d" % (parked_own, parked_own_expect))
    if df != D - parked_own:
        rel.append("I3c df=%d != D-parked_own=%d" % (df, D - parked_own))

    ok = (not failed) and (not rel) and D == sum(declared.values()) and df > 0
    return {"D": D, "df": df, "parked_own": parked_own, "own": own,
            "live": len(live), "park": len(cells) - len(live),
            "parked_only": len(parked_only), "failed": failed,
            "rel": rel, "ok": ok}


def selftest(cfg):
    """负向对照：每条变异都**必须**让审计变红，否则审计是假的。"""
    cells = cfg["cells"]
    cases = []

    cases.append(("baseline（config 原样）", audit(cells, DECLARED)["ok"], True))

    stale = dict(DECLARED); stale["ALT"] = 81
    cases.append(("把 ALT 退回陈旧的 81（本轮修掉的错）",
                  audit(cells, stale)["ok"], False))

    stale2 = dict(DECLARED); stale2["RET"] = 0
    cases.append(("把 RET 面板抹成 0", audit(cells, stale2)["ok"], False))

    m = copy.deepcopy(cells)
    for c in m:
        if c.get("block") == "NUL" and int(c.get("calls_per_rep", 0)) > 0:
            c["rho"] = 0.123; break
    cases.append(("改一格 rho（新增面板）", audit(m, DECLARED)["ok"], False))

    m = copy.deepcopy(cells)
    for c in m:
        if int(c.get("calls_per_rep", 0)) > 0:
            c["dist"] = "gauss2"; break
    cases.append(("改一格 dist（新增面板）", audit(m, DECLARED)["ok"], False))

    m = copy.deepcopy(cells)
    nc = copy.deepcopy(cells[0]); nc["cell_id"] = 9999; nc["block"] = "ZZZ"
    nc["calls_per_rep"] = 1; nc["rho"] = 0.9876; nc["S"] = 7.77
    m.append(nc)
    cases.append(("新增一格全新 key", audit(m, DECLARED)["ok"], False))

    # 第 7 条：重犯"补 RET 9 格"这个错——关系式与"停用格不产 z"语义同时被钉住
    m = copy.deepcopy(cells)
    for c in m:
        if c["cell_id"] in range(199, 208):
            c["calls_per_rep"] = 1
    cases.append(("把 RET ds=1..9 全改为 cpr=1（重犯补格错）",
                  audit(m, DECLARED)["ok"], False))

    print("=== DF_SELFTEST 负向对照 ===")
    good = 0
    for name, got, want in cases:
        hit = (got == want)
        good += hit
        print("  %-40s ok=%d expect=%d  %s" % (name, got, want, "HIT" if hit else "MISS"))
    print("DF_SELFTEST %d/%d" % (good, len(cases)))

    # 展示第 7 条到底断在哪
    m = copy.deepcopy(cells)
    for c in m:
        if c["cell_id"] in range(199, 208):
            c["calls_per_rep"] = 1
    r = audit(m, DECLARED)
    print("MUT_REFILL D=%d parked_own=%d df=%d rel=%s"
          % (r["D"], r["parked_own"], r["df"], r["rel"] or "none"))
    return 0 if good == len(cases) else 1


def main():
    cfg = json.load(open(CFG, encoding="utf-8"))
    if "--selftest" in sys.argv:
        return selftest(cfg)

    r = audit(cfg["cells"], DECLARED)
    D, df = r["D"], r["df"]

    print("CFG total=%d runnable=%d parked=%d"
          % (r["live"] + r["park"], r["live"], r["park"]))
    if r["park"]:
        print("PARKED ids=%s  (calls_per_rep=0：只登记面板，不产出 z)"
              % [c["cell_id"] for c in cfg["cells"]
                 if int(c.get("calls_per_rep", 0)) == 0])
    print("PANELS all=%d  z-carrying=%d  parked-only=%d"
          % (D, df, r["parked_only"]))

    print("\n%-5s %6s %8s %10s %8s" % ("block", "cells", "panels", "declared", "delta"))
    per_block = collections.Counter(c.get("block", "?") for c in cfg["cells"])
    printed = set()
    for b in list(r["own"]) + [x for x in per_block if x not in r["own"]]:
        d = DECLARED.get(b)
        n = r["own"].get(b, 0)
        mark = "ok" if (d is None or n == d) else "%+d" % (n - d)
        print("%-5s %6d %8d %10s %8s"
              % (b, per_block[b], n, "-" if d is None else d, mark))
        printed.add(b)
    for b in DECLARED:
        if b in printed:
            continue
        d = DECLARED[b]
        print("%-5s %6d %8d %10d %8s" % (b, 0, 0, d, "ok" if d == 0 else "%+d" % -d))

    decl_sum = sum(DECLARED.values())
    print("\nDECLARED total=%d   D=%d   delta=%+d" % (decl_sum, D, D - decl_sum))
    print("df (z-carrying) = %d = D - %d" % (df, r["parked_own"]))
    print("chi2_0.99(df=%d) = %.4f" % (df, chi2_q99(df)))
    print("chi2_0.99(D=%d) = %.4f   (错误口径：把无 z 的登记面板也计入)"
          % (D, chi2_q99(D)))
    if decl_sum != D:
        print("chi2_0.99(declared=%d) = %.4f   (陈旧口径)" % (decl_sum, chi2_q99(decl_sum)))

    for b, got, want in r["failed"]:
        print("DF_AUDIT block=%s got=%d declared=%d delta=%+d" % (b, got, want, got - want))
    for e in r["rel"]:
        print("DF_REL_FAIL %s" % e)

    print("DF_REL_OK %d  D=%d parked_own=%d df=%d"
          % (1 if not r["rel"] else 0, D, r["parked_own"], df))
    print("DF_AUDIT_PANELS %d DF_AUDIT_DF %d DF_AUDIT_LIMIT %.4f"
          % (D, df, chi2_q99(df)))
    print("DF_AUDIT_OK %d" % (1 if r["ok"] else 0))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
