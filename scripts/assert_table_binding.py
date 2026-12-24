#!/usr/bin/env python3
"""表 ↔ 数据绑定闸：产物对**数据**（现有闸都是产物对源 md）。

为什么需要：本项目的失败模式是"用眼睛判断溯源"——指向不存在的远端、指向不存在的表、
"表印的就是这三个"、两个不同的最大值。每一次都是"读了一遍觉得对"。本闸把"某个印刷值
有源且源行唯一"变成机械判据。

四条谓词（缺一条就会假绿）：
  1. 区间包含，不是四舍五入相等：s ∈ [p − u/2, p + u/2], u = 10^−d，d 取自印刷字符串的
     小数位数。恰好落在边界 → 记 tie，单独印出，不静默通过（printf 半数舍入与 Python
     banker's rounding 不同，边界是真歧义）。
  2. 源行由 key 列唯一确定；命中 0 行或 >1 行都是红。**取第一条是静默截断的同族错误。**
  3. 打印检验格数；0 格必须印成"没查"，不得与"通过"混同。
  4. 比例格若分母已知，输出隐含整数计数；多解 → AMBIGUOUS（不是 FAIL，但也不是 OK）。
    这条把"印刷精度够不够唯一反解"变成可执行判据。

另有一类**定义绑定**（`N_BINDING`）：设计常数的源不在格子里，故不进 BINDINGS/seen_tables。
§4.4 的 `N=266` 由三处产物支撑并在此绑定：`rho_star.csv` 的 N 列（126/266/520 各 3 行）、
`formal_oos_report_20260912.json` 的 `rebalance_periods=266` 与 `skipped_steps=0`、
`returns` 四臂各 266 条（总 1064）。读不到文件 = 没查，不是通过。

用法：
  python3 assert_table_binding.py <data_dir>            # 全量
  python3 assert_table_binding.py <data_dir> --probe "0.785" rho_star.csv T=4,N=266
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _default_data_dir():
    """数据目录：先看 cwd，再看脚本旁的 results/（v1.1 包布局），最后看脚本自身目录。"""
    for d in (".", os.path.join(HERE, "results"), os.path.join(HERE, "..", "results"), HERE):
        if (os.path.exists(os.path.join(d, "coverage_ac.csv"))
                or os.path.exists(os.path.join(d, "band.csv"))):
            return d
    return "."


def parse_printed(tok):
    """'0.785' → (0.785, 3)；'0.55' → (0.55, 2)；'19%' → (0.19, 2)。"""
    t = tok.strip().replace("−", "-").replace("+", "")
    pct = t.endswith("%")
    if pct:
        t = t[:-1]
    dp = len(t.split(".")[1]) if "." in t else 0
    scale = 100.0 if pct else 1.0
    v = float(t) / scale
    return v, dp


def _num(tok):
    """归一化：U+2212 减号、前置 '+'、千分位。论文表里三种都出现过。"""
    return tok.strip().replace("\u2212", "-").replace("+", "").replace(",", "")


def printed_u(printed_tok):
    """印刷单位下的半个末位。百分数串的末位是 10^-d 个百分点，折成分数要再除 100。
    2026-12-22 的 bug：这里曾漏除 100，导致百分数格（55.0%、74.1%）的区间宽了 1000 倍，
    三对 veto 全在"假绿"里通过——是本闸自己的 selftest 抓到的。"""
    printed_tok = _num(printed_tok)
    p, d = parse_printed(printed_tok)
    pct = printed_tok.strip().endswith("%")
    return p, d, (10.0 ** (-d) / (100.0 if pct else 1.0))


def interval_ok(source, printed_tok):
    """谓词 1：印刷值 p 与真值 s 在 d 位小数上一致 ⇔ s ∈ [p − u/2, p + u/2)。"""
    p, d, u = printed_u(printed_tok)
    lo, hi = p - u / 2.0, p + u / 2.0
    eps = 1e-12
    if abs(source - lo) < eps or abs(source - hi) < eps:
        return True, "tie"
    return (lo < source < hi), "ok"


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_log_pairs(path):
    """ocn_pair_recheck.log：'PAIR 0/278 T=  4 rho=0.0 n=8000 sel0=20 …'"""
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.startswith("PAIR "):
                continue
            parts = line.split()
            rec = {"pair": parts[1]}
            for k, v in (p.split("=", 1) for p in parts[2:] if "=" in p):
                rec[k] = v
            rows.append(rec)
    return rows


def _match(row, k, v):
    """过滤键的后缀：'~' = 子串；'~NOT' = 子串取反（给"总计减去本轮补标"这类差集）。"""
    if k.endswith("~NOT"):
        return str(v) not in (row.get(k[:-4]) or "")
    if k.endswith("~"):
        return str(v) in (row.get(k.rstrip("~")) or "")
    """过滤键三种形态：str 精确、float 精确、(值, 容差) 区间。

    区间是给"论文印 3 位、源存 4 位"的键用的：半宽取印刷末位的一半，
    于是 0.353(3 位) 能命中 0.3531(4 位) 而不命中 0.3540。
    """
    if isinstance(v, tuple):
        x, tol = v
        try:
            return abs(float(row[k]) - float(x)) <= tol
        except (KeyError, ValueError):
            return False
    if k.endswith("~"):          # 已在上面处理
        return str(v) in (row.get(k.rstrip("~")) or "")
    if isinstance(v, (list, set, frozenset)):
        return row.get(k) in v
    if isinstance(v, str):
        return row.get(k) == v
    try:
        return abs(float(row[k]) - float(v)) < 1e-12
    except (KeyError, ValueError):
        return False


def select(rows, filters):
    """谓词 2：过滤键命中一个行集；该集上取值恒定才可绑（见 main 的判定）。"""
    return [r for r in rows if all(_match(r, k, v) for k, v in filters.items())]


# ---- 绑定表：第一版只绑"承载主张且结构简单"的表 ----
# 每条：table, label, 印刷值, 源文件, 源列, 过滤键, 可选分母
# scale: 源列单位与印刷单位的换算（百分数列写 100）
BINDINGS = [
    ("7.3", "本轮补标的 7", "7", "coverage_ac.csv", "*", {"note~": "labelled at this round"}, {"kind": "COUNTROWS"}),
    ("7.3", "起初即执行 26", "26", "coverage_ac.csv", "*",
     {"landing": "yes", "note~NOT": "labelled at this round"}, {"kind": "COUNTROWS"}),
    # Table 7.3（§7.6）：分母与分桶各自成条。只比总数会放过"桶间互换"。
    ("7.3", "AC 分母 45", "45", "coverage_ac.csv", "*", {}, {"kind": "COUNTROWS"}),
    ("7.3", "landing yes 33", "33", "coverage_ac.csv", "*", {"landing": "yes"}, {"kind": "COUNTROWS"}),
    ("7.3", "landing no 12", "12", "coverage_ac.csv", "*", {"landing": "no"}, {"kind": "COUNTROWS"}),
    ("7.3", "桶 card-not-wired 4", "4", "coverage_ac.csv", "*", {"category": "card-not-wired"}, {"kind": "COUNTROWS"}),
    ("7.3", "桶 out-of-scope 3", "3", "coverage_ac.csv", "*", {"category": "out-of-scope"}, {"kind": "COUNTROWS"}),
    ("7.3", "桶 partial 1", "1", "coverage_ac.csv", "*", {"category": "partial"}, {"kind": "COUNTROWS"}),
    ("7.3", "桶 one-off+static 4", "4", "coverage_ac.csv", "*",
     {"category": ["one-off-grid", "static-check"]}, {"kind": "COUNTROWS"}),
    ("6.2", "band(4,0.353)", "+0.2434", "tau_binding_track.csv", "band", {"T": 4, "rho": (0.353, 5e-4), "mean_m": "0.3529", "reps": "2000"}, None),
    ("6.2", "e_dsr(4,0.353)", "0", "tau_binding_track.csv", "excess_dsr", {"T": 4, "rho": (0.353, 5e-4), "mean_m": "0.3529", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(4,0.353)", "442", "tau_binding_track.csv", "excess_fdr", {"T": 4, "rho": (0.353, 5e-4), "mean_m": "0.3529", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(4,0.706)", "+0.0502", "tau_binding_track.csv", "band", {"T": 4, "rho": (0.706, 5e-4), "mean_m": "0.7038", "reps": "2000"}, None),
    ("6.2", "e_dsr(4,0.706)", "0", "tau_binding_track.csv", "excess_dsr", {"T": 4, "rho": (0.706, 5e-4), "mean_m": "0.7038", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(4,0.706)", "87", "tau_binding_track.csv", "excess_fdr", {"T": 4, "rho": (0.706, 5e-4), "mean_m": "0.7038", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(4,0.785)", "+0.0011", "tau_binding_track.csv", "band", {"T": 4, "rho": (0.785, 5e-4), "mean_m": "0.7830", "reps": "2000"}, None),
    ("6.2", "e_dsr(4,0.785)", "9", "tau_binding_track.csv", "excess_dsr", {"T": 4, "rho": (0.785, 5e-4), "mean_m": "0.7830", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(4,0.785)", "7", "tau_binding_track.csv", "excess_fdr", {"T": 4, "rho": (0.785, 5e-4), "mean_m": "0.7830", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(4,0.902)", "−0.0872", "tau_binding_track.csv", "band", {"T": 4, "rho": (0.902, 5e-4), "mean_m": "0.9008", "reps": "2000"}, None),
    ("6.2", "e_dsr(4,0.902)", "124", "tau_binding_track.csv", "excess_dsr", {"T": 4, "rho": (0.902, 5e-4), "mean_m": "0.9008", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(4,0.902)", "0", "tau_binding_track.csv", "excess_fdr", {"T": 4, "rho": (0.902, 5e-4), "mean_m": "0.9008", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(20,0.485)", "+0.0015", "tau_binding_track.csv", "band", {"T": 20, "rho": (0.485, 5e-4), "mean_m": "0.4829", "reps": "3000"}, None),
    ("6.2", "e_dsr(20,0.485)", "19", "tau_binding_track.csv", "excess_dsr", {"T": 20, "rho": (0.485, 5e-4), "mean_m": "0.4829", "reps": "3000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(20,0.485)", "34", "tau_binding_track.csv", "excess_fdr", {"T": 20, "rho": (0.485, 5e-4), "mean_m": "0.4829", "reps": "3000"}, {"kind": "COUNT"}),
    ("6.2", "band(20,0.558)", "−0.0500", "tau_binding_track.csv", "band", {"T": 20, "rho": (0.558, 5e-4), "mean_m": "0.5575", "reps": "2000"}, None),
    ("6.2", "e_dsr(20,0.558)", "76", "tau_binding_track.csv", "excess_dsr", {"T": 20, "rho": (0.558, 5e-4), "mean_m": "0.5575", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(20,0.558)", "0", "tau_binding_track.csv", "excess_fdr", {"T": 20, "rho": (0.558, 5e-4), "mean_m": "0.5575", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(20,0.776)", "−0.2022", "tau_binding_track.csv", "band", {"T": 20, "rho": (0.776, 5e-4), "mean_m": "0.7744", "reps": "2000"}, None),
    ("6.2", "e_dsr(20,0.776)", "395", "tau_binding_track.csv", "excess_dsr", {"T": 20, "rho": (0.776, 5e-4), "mean_m": "0.7744", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(20,0.776)", "0", "tau_binding_track.csv", "excess_fdr", {"T": 20, "rho": (0.776, 5e-4), "mean_m": "0.7744", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(100,0.227)", "+0.0252", "tau_binding_track.csv", "band", {"T": 100, "rho": (0.227, 5e-4), "mean_m": "0.2278", "reps": "2000"}, None),
    ("6.2", "e_dsr(100,0.227)", "2", "tau_binding_track.csv", "excess_dsr", {"T": 100, "rho": (0.227, 5e-4), "mean_m": "0.2278", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(100,0.227)", "53", "tau_binding_track.csv", "excess_fdr", {"T": 100, "rho": (0.227, 5e-4), "mean_m": "0.2278", "reps": "2000"}, {"kind": "COUNT"}),
    ("6.2", "band(100,0.252)", "−0.0005", "tau_binding_track.csv", "band", {"T": 100, "rho": (0.252, 5e-4), "mean_m": "0.2525", "reps": "3000"}, None),
    ("6.2", "e_dsr(100,0.252)", "30", "tau_binding_track.csv", "excess_dsr", {"T": 100, "rho": (0.252, 5e-4), "mean_m": "0.2525", "reps": "3000"}, {"kind": "COUNT"}),
    ("6.2", "e_fdr(100,0.252)", "40", "tau_binding_track.csv", "excess_fdr", {"T": 100, "rho": (0.252, 5e-4), "mean_m": "0.2525", "reps": "3000"}, {"kind": "COUNT"}),
    # Table 6.1，ρ*(T)：行标签现在是"crossing, in the m̄ coordinate"。
    # 三行里**只有第 1 行是错位的**：第 5 行 Δρ* 用 rho_design 列、第 6 行 Δm̄* 用 mbar 列，各自都对；
    # 第 1 行标签曾写 "correlation" 而值取自 mbar 列——2026-12-22 已把标签改为报 m̄ 坐标。
    # **注意**：rho_star.csv 有 mbar_crossing 与 rho_design_crossing 两列，论文印的值与
    # mbar 列一致（T=4: 0.7847→0.785；rho 列为 0.7875→0.788）。两尺度最大差 0.0028，
    # 小于本表自报的不变度 0.0034，故按 mbar 列绑定并在题注声明。
    # 拆行后：ρ* 与 m̄* 各占一行，两行各自绑到对应的列（4 位小数，无 tie）
    ("6.1", "rho*(4)",   "0.7875", "rho_star.csv", "rho_design_crossing", {"T": 4,   "N": 266}, None),
    ("6.1", "rho*(20)",  "0.4852", "rho_star.csv", "rho_design_crossing", {"T": 20,  "N": 266}, None),
    ("6.1", "rho*(100)", "0.2519", "rho_star.csv", "rho_design_crossing", {"T": 100, "N": 266}, None),
    ("6.1", "mbar*(4)",  "0.7847", "rho_star.csv", "mbar_crossing",       {"T": 4,   "N": 266}, None),
    ("6.1", "mbar*(20)", "0.4851", "rho_star.csv", "mbar_crossing",       {"T": 20,  "N": 266}, None),
    ("6.1", "mbar*(100)","0.2520", "rho_star.csv", "mbar_crossing",       {"T": 100, "N": 266}, None),
    # Table 6.1，q*(T)：在 ρ=0.3 处的名义水平
    ("6.1", "q*(4)",   "0.55",  "q_star.csv", "q_star", {"T": 4,   "rho": 0.3}, None),
    ("6.1", "q*(20)",  "0.198", "q_star.csv", "q_star", {"T": 20,  "rho": 0.3}, None),
    ("6.1", "q*(100)", "0.028", "q_star.csv", "q_star", {"T": 100, "rho": 0.3}, None),
    # Table 6.1，两条不变度：Δρ* 用 rho_design 列，Δm̄* 用 mbar 列
    # 不变度：不是单格，是 max over N of |v(126) − v(520)|，用 SPAN 谓词
    ("6.1", "max|drho*|", "0.0034", "rho_star.csv", "rho_design_crossing", {"T": 4}, "SPAN"),
    ("6.1", "max|dmbar*|", "0.0033", "rho_star.csv", "mbar_crossing",      {"T": 4}, "SPAN"),
    # Table 6.6，veto：分母是 sel0（不是 n），故谓词 4 要拿到 sel0
    ("6.6", "veto 0/278",  "55.0%",  "ocn_pair_recheck.log", "veto_pct", {"pair": "0/278"},  ("sel0", 100.0)),
    ("6.6", "veto 2/280",  "74.1%",  "ocn_pair_recheck.log", "veto_pct", {"pair": "2/280"},  ("sel0", 100.0)),
    ("6.6", "veto 20/286", "11.6%",  "ocn_pair_recheck.log", "veto_pct", {"pair": "20/286"}, ("sel0", 100.0)),
]

# Table 6.5 的 T_b 上界：没有独立数据文件（表由解方程得到），故第一版不绑，记为"无源"。
# UNBOUND 必须分两类：读者能不能按论文写出的式子自己算出来？
#   DERIVED  = 能（包内阈值 + 闭式）→ 不是溯源缺口，只是本闸还没绑
#   MEASURED = 不能（无产物、无闭式）→ **这才是缺口**
# ORPHAN：**包内有这个数据文件，但没有任何随包脚本/C++ 源写它**。与 UNBOUND 不同——
# 这里缺的不是"逐行产物"，而是"产出它的代码"。判据：在整棵树里 grep 写该文件名的源。
ORPHAN = [
    ("tau_binding_track.csv", "Table 6.2 的 27 格全部依赖它；包内只有 assert_table_binding.py 与"
                              " audit_band_csv.py 读它，没有写它的脚本（p1_handoff.py 只写 rho_star/q_star/band/figA）"),
]

UNBOUND = [
    ("6.5", "T_b 上界六行", "DERIVED",
     "读者可按 (3.3)+(3.12) 用包内阈值复算；本闸未绑是因为求解器不在包内，不是缺产物"),
    ("6.1", "transition width in rho (0.038-0.048)", "MEASURED",
     "per-replication crossing 的 SD：包内无逐 rep 产物，论文亦未给闭式 → 真缺口"),
    ("6.1", "transition width in q (19%-38%)", "MEASURED",
     "同上；且 T=4 该行缺失，范围只覆盖 T=20,100"),
]

# 7.6 的 33/45 不是"待第二版的值绑定"：它已经由 Table 7.3 那批 COUNTROWS 行绑定——
# BINDINGS 里 9 行点名 coverage_ac.csv（AC 分母 45 / landing yes 33 / landing no 12 /
# card-not-wired 4 / out-of-scope 3 / partial 1 / one-off-grid 2 + static-check 2 /
# 本轮补标的 7 / 其余 26）。本表也没有别的 7.6 值绑定可延：账本是计数表，没有数值列。
# 2026-12-23：条目移除，让脚本与 1.38 的提交信息（DEFERRED 清零）口径一致。
DEFERRED = []


# ---- 定义绑定：设计常数 N=266 的产物依据（不是格子，不进 BINDINGS/seen_tables）----
N_WANT_ROWS = {"126": 3, "266": 3, "520": 3}
N_WANT_T = {"4": 3, "20": 3, "100": 3}
N_WANT_ARM = 266
N_WANT_ARMS = 4


def n_binding_core(rho_rows, oos):
    """纯判定 → (probs, lines)。selftest 用同一函数做负向测试。"""
    probs, lines = [], []
    ndist, tdist = {}, {}
    for r in rho_rows:
        k = str(r.get("N", "")).strip()
        ndist[k] = ndist.get(k, 0) + 1
        kt = str(r.get("T", "")).strip()
        tdist[kt] = tdist.get(kt, 0) + 1
    if ndist != N_WANT_ROWS:
        probs.append("rho_star.csv N 列分布 %s ≠ %s" % (ndist, N_WANT_ROWS))
    elif tdist != N_WANT_T:
        probs.append("rho_star.csv T 列分布 %s ≠ %s" % (tdist, N_WANT_T))
    else:
        lines.append("rho_star.csv N 列 126/266/520 各 3 行，T 列 4/20/100 各 3 行")
    if oos is None:
        probs.append("formal_oos_report_20260912.json 读不到 —— 没查，不是通过")
        return probs, lines
    rp, ss = oos.get("rebalance_periods"), oos.get("skipped_steps")
    if rp != 266:
        probs.append("rebalance_periods=%r ≠ 266" % (rp,))
    if ss != 0:
        probs.append("skipped_steps=%r ≠ 0" % (ss,))
    ret = oos.get("returns")
    if not isinstance(ret, dict):
        probs.append("returns 不是按臂分列（%s）" % type(ret).__name__)
    else:
        lens = {k: len(v) for k, v in ret.items()}
        tot = sum(lens.values())
        if len(lens) != N_WANT_ARMS or any(v != N_WANT_ARM for v in lens.values()) \
                or tot != N_WANT_ARMS * N_WANT_ARM:
            probs.append("returns 分臂长度 %s（总 %d）≠ %d×%d=%d"
                         % (lens, tot, N_WANT_ARMS, N_WANT_ARM, N_WANT_ARMS * N_WANT_ARM))
        elif rp == 266 and ss == 0:
            lines.append("oos rebalance_periods=266 skipped_steps=0 returns %d 臂 × 266 = %d"
                         % (len(lens), tot))
    return probs, lines


def selftest():
    """四条谓词各自的正反例。没有自证的闸 = 僵尸闸（`≤` 谓词尤其如此）。"""
    ok = True

    def check(name, cond, detail=""):
        nonlocal ok
        if not cond:
            ok = False
            print("SELFTEST_FAIL [%s] %s" % (name, detail))

    # 1 区间包含
    check("区间-内含", interval_ok(0.7847, "0.785")[0])
    check("区间-外含", not interval_ok(0.7875, "0.785")[0], "0.7875 应在 [0.7845,0.7855) 之外")
    check("区间-边界记 tie", interval_ok(0.1975, "0.198")[1] == "tie")

    # 2 唯一命中
    rows = [{"T": "4", "N": "126"}, {"T": "4", "N": "520"}, {"T": "20", "N": "266"}]
    check("唯一-命中一", len(select(rows, {"T": 4, "N": 126})) == 1)
    check("唯一-命中多", len(select(rows, {"T": 4})) == 2, "必须>1 才算歧义，不能被第一条吞掉")
    check("唯一-命中零", len(select(rows, {"T": 99})) == 0)

    # 3/4 计数反解（谓词 4 的核心）
    def implied(printed, d):
        p, dp, u = printed_u(printed)
        return [k for k in range(int(d) + 1) if p - u / 2 < k / d < p + u / 2]
    check("计数-唯一", implied("4.125%", 8000) == [330], str(implied("4.125%", 8000)))
    amb = implied("44.2%", 8000)
    check("计数-多解记 ambiguous", len(amb) > 1, str(amb))

    # 5 上界谓词两段：覆盖 + 紧度
    def bound(src, X, slack, dp=1):
        u = 10.0 ** (-dp)
        return ("over" if src > X + u / 2 else ("loose" if X - src > slack else "ok"))
    check("上界-紧", bound(10.19, 10.2, 0.5) == "ok")
    # 55.0% 末位是 0.1 个百分点 = 1e-3 分数单位；半宽 0.05pp = 5e-4
    check("百分数半宽", abs(printed_u("55.0%")[2] - 1e-3) < 1e-15, "u 应为 1e-3（=0.1pp）")
    check("百分数半宽-2", abs(printed_u("74.1%")[2] - 1e-3) < 1e-15)
    check("上界-被突破", bound(10.9, 10.2, 0.5) == "over")
    check("上界-空泛", bound(10.2 - 40, 10.2, 0.5) == "loose", "不能只判 ≤，否则 X=100 也绿")

    check("RANGE-端点", interval_ok(0.0381, "0.038")[0] and interval_ok(0.0479, "0.048")[0])
    check("RANGE-越界", not interval_ok(0.0381, "0.039")[0])

    # 6 定义绑定 N=266 的正反例（正向一例 + 负向四例）
    rho_ok = [{"N": str(n), "T": str(t)} for n in (126, 266, 520) for t in (4, 20, 100)]
    oos_ok = {"rebalance_periods": 266, "skipped_steps": 0,
              "returns": {a: [0.0] * 266 for a in ("a", "b", "c", "d")}}
    check("N-正向", not n_binding_core(rho_ok, oos_ok)[0])
    bad = [dict(r) for r in rho_ok]
    bad.pop()
    check("N-行数改", bool(n_binding_core(bad, oos_ok)[0]))
    o2 = dict(oos_ok)
    o2["rebalance_periods"] = 265
    check("N-期数改", bool(n_binding_core(rho_ok, o2)[0]))
    o3 = dict(oos_ok)
    o3["returns"] = {a: [0.0] * 266 for a in ("a", "b", "c")}
    check("N-缺臂", bool(n_binding_core(rho_ok, o3)[0]))
    check("N-无文件", bool(n_binding_core(rho_ok, None)[0]))

    print("TABLE_BINDING_SELFTEST_OK %d" % (1 if ok else 0))
    return 0 if ok else 1


def main():
    args = [a for a in sys.argv[1:]]
    probe = "--probe" in args
    if probe:
        args.remove("--probe")
    data_dir = args[0] if args else _default_data_dir()

    cache = {}

    def rows_of(fname):
        if fname not in cache:
            path = os.path.join(data_dir, fname)
            cache[fname] = load_log_pairs(path) if fname.endswith(".log") else load_csv(path)
        return cache[fname]

    if probe:
        printed, fname, filt = args[1], args[2], args[3]
        filters = dict(kv.split("=") for kv in filt.split(","))
        rows = select(rows_of(fname), filters)
        print("PROBE %s ← %s %s（命中 %d 行）" % (printed, fname, filters, len(rows)))
        if len(rows) != 1:
            print("PROBE_AMBIGUOUS 命中 %d 行，需收紧过滤键" % len(rows))
            return 1
        for col, val in rows[0].items():
            try:
                ok, why = interval_ok(float(val), printed)
            except (TypeError, ValueError):
                continue
            print("   %-22s %-10s %s" % (col, val, ("一致(%s)" % why if ok else "不一致")))
        return 0

    fails, ties, ambig, checked = [], [], [], 0
    seen_tables = set()
    for table, label, printed, fname, col, filters, denom in BINDINGS:
        seen_tables.add(table)
        rows = rows_of(fname)

        # 键可以命中**多行**（源的键不唯一时），但取值必须在该行集上恒定；不恒定就是真歧义
        # ——两条 sweep 在同一设计点重合、或重复测量给出不同值——必须报出来，不许默默取第一条。
        # 这与"区间只容一个候选"是同一条纪律的另一面。
        hits = select(rows, filters)
        if not hits:
            fails.append("%s %s：源行 0 命中（键 %s）" % (table, label, filters))
            continue
        _kind = denom.get("kind") if isinstance(denom, dict) else denom
        _spread_by_design = (_kind in ("SPAN", "RANGE", "COUNTROWS"))
        _vals = set()
        for h in hits:
            try:
                _vals.add(round(float(h[col]), 9))
            except (KeyError, ValueError):
                _vals.add(None)
        if len(_vals) > 1 and not _spread_by_design:
            ambig.append("%s %s：命中 %d 行，%s 在行集上取 %d 个不同值 %s"
                             % (table, label, len(hits), col, len(_vals),
                                sorted(v for v in _vals if v is not None)))
            continue
        src_val = _vals.pop() if len(_vals) == 1 else None

        if isinstance(denom, dict) and denom.get("kind") == "COUNTROWS":
            # 数"命中某过滤键的行数"。分母（45）与分桶（8/10/4）都靠它：
            # 只比总数会放过桶间互换，故每个桶各自一条。
            checked += 1
            want, src = int(_num(printed)), len(select(rows, filters))
            if want != src:
                fails.append("%s %s：印 %d 行，源命中 %d 行（键 %s）"
                             % (table, label, want, src, filters))
            continue

        if isinstance(denom, dict) and denom.get("kind") == "COUNT":
            checked += 1
            if src_val is None:
                fails.append("%s %s：源列 %s 不可解析" % (table, label, col))
                continue
            want, src = int(_num(printed)), int(round(src_val))
            if want != src:
                fails.append("%s %s：印 %d，源 %d" % (table, label, want, src))
            continue

        if isinstance(denom, dict) and denom.get("kind") == "BOUND":
            checked += 1
            if src_val is None:
                fails.append("%s %s：源列 %s 不可解析" % (table, label, col))
                continue
            src = src_val
            X, dp, u = printed_u(printed)
            slack = float(denom["slack"])
            if src > X + u / 2:
                fails.append("%s %s：声称上界 %s，源 %.6g 超过它" % (table, label, printed, src))
            elif X - src > slack:
                fails.append("%s %s：上界空泛——声称 %s 比源 %.6g 松了 %.6g（声明容差 %.6g）"
                             % (table, label, printed, src, X - src, slack))
            continue

        if isinstance(denom, dict) and denom.get("kind") == "RANGE":
            # 印刷串形如 "0.038–0.048" / "19%–38%"：两个端点各绑一行，且必须 min/max 一致
            lo_t, hi_t = printed.replace("−", "-").split("–")
            vals = [float(r[col]) for r in rows
                    if all(abs(float(r.get(k, "nan")) - float(v)) < 1e-12 for k, v in filters.items())]
            if not vals:
                fails.append("%s %s：RANGE 无源行（%s）" % (table, label, filters))
                continue
            want = denom.get("pick", "minmax")
            src_lo, src_hi = (min(vals), max(vals)) if want == "minmax" else (sorted(vals)[1], sorted(vals)[-2])
            checked += 2
            for tok, src in ((lo_t, src_lo), (hi_t, src_hi)):
                ok, why = interval_ok(src, tok)
                if not ok:
                    fails.append("%s %s：印 %s，源 %.6g → 区间不含" % (table, label, tok, src))
                elif why == "tie":
                    ties.append("%s %s：印 %s 与源 %.6g 恰在边界" % (table, label, tok, src))
            continue
        if denom == "SPAN":
            # 谓词：max over rows of |v(N=126) − v(N=520)|，两行都必须唯一命中
            byN = {}
            for r in rows:
                if all((abs(float(r.get(k, "nan")) - float(v)) < 1e-12) for k, v in filters.items()):
                    byN[r.get("N")] = float(r[col])
            if "126" not in byN or "520" not in byN:
                fails.append("%s %s：SPAN 需要 N=126 与 N=520 各一行，实得 %s" % (table, label, sorted(byN)))
                continue
            src = abs(byN["126"] - byN["520"])
            checked += 1
            ok, why = interval_ok(src, printed)
            if not ok:
                fails.append("%s %s：印 %s，源 span=%.6g（%s: %.4f vs %.4f）→ 区间不含"
                             % (table, label, printed, src, col, byN["126"], byN["520"]))
            elif why == "tie":
                ties.append("%s %s：印 %s 与 span %.6g 恰在边界" % (table, label, printed, src))
            continue
        if src_val is None:
            fails.append("%s %s：源列 %s 值不可解析（命中 %d 行）" % (table, label, col, len(hits)))
            continue
        src = src_val
        if isinstance(denom, tuple):
            denom, scale = denom
            src = src / scale
        checked += 1
        ok, why = interval_ok(src, printed)
        if not ok:
            fails.append("%s %s：印 %s，源 %s=%.6g（列 %s）→ 区间不含" % (table, label, printed, col, src, col))
            continue
        if why == "tie":
            ties.append("%s %s：印 %s 与源 %.6g 恰在边界" % (table, label, printed, src))
        # 谓词 4：比例格反解隐含计数
        if isinstance(denom, tuple):
            try:
                d = float(hits[0][denom[0]])
            except (KeyError, ValueError):
                continue
            p, dp, u = printed_u(printed)
            ks = [k for k in range(int(d) + 1) if p - u / 2 < k / d < p + u / 2]
            if len(ks) == 1:
                if abs(ks[0] / d - src) > 1e-9:
                    fails.append("%s %s：隐含计数 %d/%d=%.4f 与源 %.6f 不符"
                                 % (table, label, ks[0], int(d), ks[0] / d, src))
            elif len(ks) > 1:
                ambig.append("%s %s：%s 在 n=%d 上隐含 %d 个解（k=%d…%d）"
                             % (table, label, printed, int(d), len(ks), ks[0], ks[-1]))

    for f in fails:
        print("TABLE_BINDING_FAIL " + f)
    for t in ties:
        print("TABLE_BINDING_TIE " + t)
    for a in ambig:
        print("TABLE_BINDING_AMBIGUOUS " + a)
    # ---- 定义绑定 N=266 ----
    rho_rows = rows_of("rho_star.csv")
    oos_paths = [os.path.join(data_dir, "formal_oos_report_20260912.json"),
                 os.path.join(data_dir, "..", "phase4ab", "formal_oos_report_20260912.json")]
    loaded = []
    for p in oos_paths:
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                loaded.append(json.load(fh))
    if len(loaded) == 2 and loaded[0] != loaded[1]:
        fails.append("N_BINDING：两处 formal_oos_report_20260912.json 内容不一致")
    nprobs, nlines = n_binding_core(rho_rows, loaded[0] if loaded else None)
    for line in nlines:
        print("N_BINDING %s" % line)
    for p in nprobs:
        fails.append("N_BINDING：%s" % p)
    print("N_BINDING_OK %d" % (1 if not nprobs else 0))

    checked_txt = ("%d 格" % checked) if checked else "0 格 — 没查，不是通过"
    print("TABLE_BINDING %d（%d 张表，%s，FAIL %d，tie %d，ambiguous %d）"
          % (0 if fails else 1, len(seen_tables), checked_txt, len(fails), len(ties), len(ambig)))
    n_m = 0
    for t, lab, cls, why in UNBOUND:
        if cls == "MEASURED":
            n_m += 1
        print("TABLE_BINDING_UNBOUND-%s %s %s：%s" % (cls, t, lab, why))
    for f, why in ORPHAN:
        print("TABLE_BINDING_ORPHAN %s：%s" % (f, why))
    print("UNBOUND 汇总：DERIVED %d（不是缺口）、MEASURED %d（真缺口）"
          % (len(UNBOUND) - n_m, n_m))
    print("DEFERRED %d 条（%s）" % (len(DEFERRED), "; ".join(d[0] + " " + d[1] for d in DEFERRED)))
    return 1 if fails else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
