#!/usr/bin/env python3
"""claim_matrix_check.py — CLAIM_EVIDENCE_MATRIX.md 的机检 companion。

设计（对应 HANDOFF_20261220 §6.1 的自指检查家族）：

1. **双向绑定**：脚本里的行 ID 集合必须与矩阵表格的 ID 集合相等；多一行少一行都报红。
   这样"矩阵加了主张而检查没跟上"与"检查在查已删的主张"都会红。
2. **不复述正文**：OK 行的期望值写死在本脚本里（独立于正文），由脚本从**来源文件**重算再比对；
   正文只被 grep 一次，用来确认"矩阵引的是这个数"。两端各自独立，不存在检查与被检对象同源。
2b. **行号是位置，句子是身份**：判定只要求锚点句在全文唯一命中；矩阵里的 `file.md:NNN` 只是导航提示，
   由 `refresh_anchors.py` 刷新到 `ANCHORS_HINTS.md`，不参与判定。位置会漂，身份不会。
3. **DEFECT 行会自行退休**：脚本断言被标记的正文原句仍然存在。作者改好正文后该断言失败 →
   强迫更新矩阵行。这是"会因为正确的原因变红"的构造。
4. 退出码只反映 (1)(2)(3) 是否自洽，**不**反映 DEFECT 计数；`DEFECT n` 单独打印，
   避免"永久红灯 = 没有红灯"。

依赖：仅标准库 + 同目录的 band_limit_audit.norm_ppf（权威 Linux 树无 numpy/scipy）。

用法：
    python3 claim_matrix_check.py            # 全跑
    python3 claim_matrix_check.py --row C03  # 单行
    python3 claim_matrix_check.py --selftest # 负向测试，必须报红
"""
import csv
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MATRIX = os.path.join(HERE, "CLAIM_EVIDENCE_MATRIX.md")

N, KAP, Q = 266, 50.4, 0.05
KR = math.sqrt(KAP)

import gate_roots
from gate_roots import (band, root_Tb, tau_bh, tau_by, tau_dsr, teff,  # noqa: F401
                        N, KAPPA, Q, KR, MBAR_MEASURED)

# ---------------------------------------------------------------- 读文件
def rows(name):
    with open(os.path.join(HERE, name), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def text(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return fh.read()


def jload(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return json.load(fh)


MD_TEXT = ""
SOURCE_CELL = {}


def _norm(s):
    return re.sub(r"\s+", " ", s)


def md_has(s):
    return _norm(s) in _norm(MD_TEXT)


def paper_has(name, s):
    """换行无关的前缀匹配：正文是硬换行的，逐字比较会假红。"""
    return _norm(s) in _norm(text(name))


def parse_matrix():
    """矩阵表格 -> {id: (status, 来源单元格)}。按列位置取，不按"非空"过滤（空单元格会串位）。"""
    status, source = {}, {}
    for line in MD_TEXT.splitlines():
        line = line.strip()
        if not line.startswith("| C"):
            continue
        parts = line.split("|")
        if len(parts) < 8:
            continue
        rid = parts[1].strip().strip("`")
        if not re.fullmatch(r"C\d\d", rid):
            continue
        source[rid] = parts[5]
        status[rid] = parts[7].strip().strip("`")
    return status, source


# ---------------------------------------------------------------- 各行的检查
def c01():
    """step-up 一阶阈值 ≡ Bonferroni。"""
    rs = rows("p3_thresholds.csv")
    bad = [r for r in rs if abs(float(r["tau_bh"]) - float(r["tau_bonf"])) >= 5e-5]
    if bad:
        return False, "tau_bh != tau_bonf: %r" % bad[:2]
    return True, "tau_bh ≡ tau_bonf 全 %d 行（差 <5e-5）" % len(rs)


def c02():
    """rho*(N=266) 三值。"""
    got = {int(r["T"]): float(r["mbar_crossing"])
           for r in rows("rho_star.csv") if int(r["N"]) == 266}
    exp = {4: 0.7847, 20: 0.4851, 100: 0.2520}
    for T, v in exp.items():
        if abs(got[T] - v) > 2e-4:
            return False, "T=%d via rho_star.csv = %.4f, 期望 %.4f" % (T, got[T], v)
    return True, "rho*(266) = %.4f / %.4f / %.4f" % (got[4], got[20], got[100])


def c03():
    """D1 已修（P2）：正文改记实测最大 0.0034；旧句 better than 0.003 必须已删。"""
    rs = rows("rho_star.csv")
    out, out2 = {}, {}
    for T in (4, 20, 100):
        v = [float(r["mbar_crossing"]) for r in rs if int(r["T"]) == T]
        w = [float(r["rho_design_crossing"]) for r in rs if int(r["T"]) == T]
        out[T] = max(v) - min(v)
        out2[T] = max(w) - min(w)
    fmt = "%.4f / %.4f / %.4f" % (out[4], out[20], out[100])
    fmt2 = "%.4f / %.4f / %.4f" % (out2[4], out2[20], out2[100])
    if fmt != "0.0033 / 0.0031 / 0.0021" or fmt2 != "0.0034 / 0.0031 / 0.0021":
        return False, "来源实测已变：m̄ %s / design %s（矩阵 C03 需同步）" % (fmt, fmt2)
    if paper_has("SECTION1_introduction.md", "better than 0.003"):
        return False, "§1.4(i) 仍写 better than 0.003（旧句未删）"
    if not paper_has("SECTION1_introduction.md", "moves by at most **0.0034**"):
        return False, "§1.4(i) 未写 0.0034（实测最大）"
    if not paper_has("SECTION6_results.md", "<0.0035"):
        return False, "§6 表行/条目未改 <0.0035"
    return True, "m̄ %s / design %s；正文记实测最大 0.0034，表与条目 <0.0035" % (fmt, fmt2)


def c04():
    """q*(T) 在 rho=0 处随 T 下降。"""
    got = {int(r["T"]): float(r["q_star"])
           for r in rows("q_star.csv") if abs(float(r["rho"])) < 1e-9}
    exp = {4: 0.7925, 20: 0.7466, 100: 0.7215}
    for T, v in exp.items():
        if abs(got[T] - v) > 2e-4:
            return False, "q*(rho=0,T=%d) = %.4f, 期望 %.4f" % (T, got[T], v)
    if not (got[4] > got[20] > got[100]):
        return False, "q* 不再随 T 单调下降"
    return True, "q*(rho=0) = %.4f / %.4f / %.4f 单调降" % (got[4], got[20], got[100])


def c05():
    """teff 上界 = sqrt(pi/2)*sqrt(N)，与实测地板一致。"""
    analytic = math.sqrt(math.pi / 2.0) * math.sqrt(N)
    floor_m = math.sqrt(2.0 / math.pi) / math.sqrt(N)      # 精确：0.048917
    ledger = 1.0 / 0.04892                                 # 台账按 0.04892 取倒数
    if abs(analytic - 20.4409) > 5e-3:
        return False, "1.2533*sqrt(N) = %.4f, 期望 20.4409" % analytic
    if abs(ledger - analytic) / analytic > 2e-3:
        return False, "1/0.04892 = %.4f vs 解析 %.4f 差 >0.2%%" % (ledger, analytic)
    return True, "解析 1.2533141*sqrt(266) = %.4f；地板精确值 %.5f；台账 1/0.04892 = %.4f（+%.3f%%）" % (
        analytic, floor_m, ledger, 100 * (ledger - analytic) / analytic)


def c06():
    """D6 已修（P2）：表 6.5 改用未截断的 0.6077，T_b ≤ 10.2。"""
    exp = {0.30: 67.3, 0.50: 18.4, 0.6077: 10.2, 0.70: 6.3, 0.90: 2.1}
    got = {}
    for m, v in exp.items():
        got[m] = root_Tb(m)
        if abs(got[m] - v) > 0.06:
            return False, "T_b(%.4f) = %.2f, 表 6.5 写 %.1f" % (m, got[m], v)
    if abs(root_Tb(0.6077) - 10.19) > 0.03:
        return False, "T_b(0.6077) = %.2f, 期望 10.19" % root_Tb(0.6077)
    if paper_has("SECTION6_results.md", "T_b\\le10.1") or paper_has("SECTION1_introduction.md", "T_b\\le10.1"):
        return False, "仍残留 T_b≤10.1"
    if not paper_has("SECTION6_results.md", "untruncated"):
        return False, "表行未标 untruncated（0.61 的截断未回改）"
    if not paper_has("SECTION6_results.md", "T_b\\le10.2"):
        return False, "§6.4 未改 10.2"
    if not paper_has("SECTION1_introduction.md", "T_b\\le10.2"):
        return False, "§1.4(ii) 未改 10.2"
    return True, "五行根 %.1f/%.1f/%.1f/%.1f/%.1f（0.6077 行 %.2f）；正文 0.6077 + ≤10.2" % (
        got[0.30], got[0.50], got[0.6077], got[0.70], got[0.90], root_Tb(0.6077))


def c07():
    """63 倍 / 3.2 倍。"""
    rs = rows("table2_projection.csv")

    def pick(rho):
        c = [r for r in rs if int(r["T"]) == 4 and abs(float(r["rho"]) - rho) < 1e-9]
        if not c:
            return None
        return c[0]

    a, b = pick(0.353), pick(0.785)
    if a is None or b is None:
        return False, "table2_projection.csv 缺 (4,0.353) 或 (4,0.785)"
    d0, d1 = float(a["div_FF_pct"]), float(b["div_FF_pct"])
    f0, f1 = 100 * float(a["FPR"]), 100 * float(b["FPR"])
    if abs(d0 - 22.10) > 0.05 or abs(d1 - 0.35) > 0.05:
        return False, "div_FF %.2f / %.2f, 期望 22.10 / 0.35" % (d0, d1)
    if abs(f0 - 0.9125) > 0.02 or abs(f1 - 2.90) > 0.02:
        return False, "FPR %.4f%% / %.2f%%, 期望 0.9125 / 2.90" % (f0, f1)
    return True, "分歧 %.1f×（%.2f→%.2f）；FPR %.2f×（%.3f%%→%.2f%%）" % (
        d0 / d1, d0, d1, f1 / f0, f0, f1)


def c08():
    """COVERAGE 26/26：数 HEAD 上验收脚本的判据标签。"""
    top = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"],
                         capture_output=True, text=True)
    if top.returncode != 0:
        return False, "不在 git 树内，无法取 HEAD"
    root = top.stdout.strip()
    rel = os.path.relpath(os.path.join(HERE, "..", "..", "tools",
                                       "run_mc_gate_acceptance.sh"), root)
    shown = subprocess.run(["git", "-C", root, "show", "HEAD:" + rel.replace(os.sep, "/")],
                           capture_output=True, text=True)
    if shown.returncode != 0:
        return False, "git show HEAD:%s 失败" % rel
    labels = []
    for m in re.finditer(r'ok "([^"]+)"', shown.stdout):
        lab = m.group(1)
        if lab == "$1":
            continue
        if lab not in labels:
            labels.append(lab)
    if len(labels) != 26:
        return False, "HEAD 上标签数 = %d, 正文写 26" % len(labels)
    head = subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    return True, "HEAD(%s) 上 %d 个判据标签；审计须在干净 HEAD worktree 跑（见 D3）" % (head, len(labels))


def c09():
    """33/45 与 12 条分解。"""
    rs = rows("coverage_ac.csv")
    yes = [r for r in rs if r["landing"].strip() == "yes"]
    no = [r for r in rs if r["landing"].strip() != "yes"]
    if len(rs) != 45 or len(yes) != 33 or len(no) != 12:
        return False, "coverage_ac.csv = %d 行 / yes=%d / no=%d，期望 45/33/12" % (
            len(rs), len(yes), len(no))
    cat = {}
    for r in no:
        cat[r["category"]] = cat.get(r["category"], 0) + 1
    want = {"card-not-wired": 4, "out-of-scope": 3, "partial": 1,
            "one-off-grid": 2, "static-check": 2}
    if cat != want:
        return False, "12 条分解 %r, 期望 %r" % (cat, want)
    return True, "45 行 / landing 33 / 无落点 12（4+3+1+2+2）"


def c10():
    """四臂 266 期、零跳步。"""
    d = jload("formal_oos_report_20260912.json")
    per = d.get("rebalance_periods")
    skip = d.get("skipped_steps")
    if per != 266 or skip != 0:
        return False, "rebalance_periods=%r skipped_steps=%r，期望 266/0" % (per, skip)
    return True, "266 期 × 4 臂，skipped_steps=0"


def c17():
    """四臂 SR 与三阈值判决。"""
    d = jload("formal_oos_report_20260912.json")
    arms = list(d["returns"].keys())
    if len(arms) != 4:
        return False, "臂数 = %d" % len(arms)
    R = [d["returns"][a] for a in arms]
    n = len(R[0])

    def sr(x):
        mu = sum(x) / n
        sd = math.sqrt(sum((v - mu) ** 2 for v in x) / (n - 1))
        return KR * mu / sd

    srs = [sr(x) for x in R]
    want = [0.4834, -0.5452, -0.6009, -0.0058]
    for got, exp in zip(srs, want):
        if abs(got - exp) > 5e-5:
            return False, "臂 SR %r, 期望 %r" % (["%+.4f" % v for v in srs], want)
    # mean |corr|
    def corr(x, y):
        mx, my = sum(x) / n, sum(y) / n
        sx = math.sqrt(sum((v - mx) ** 2 for v in x) / (n - 1))
        sy = math.sqrt(sum((v - my) ** 2 for v in y) / (n - 1))
        return sum((a - mx) * (b - my) for a, b in zip(x, y)) / ((n - 1) * sx * sy)
    cs = [corr(R[i], R[j]) for i in range(4) for j in range(i + 1, 4)]
    mbar = sum(abs(c) for c in cs) / len(cs)
    if abs(mbar - 0.6077) > 5e-4:
        return False, "m̄ = %.4f, 期望 0.6077" % mbar
    # 三阈值
    th = {"tau_bh(4)": tau_bh(4), "tau_BY(4)": tau_by(4, 1 + 0.5 + 1 / 3 + 1 / 4),
          "tau_full": max(tau_dsr(4, mbar), tau_bh(4))}
    for k, v in th.items():
        exp = {"tau_bh(4)": 0.9757, "tau_BY(4)": 1.0935, "tau_full": 1.0807}[k]
        if abs(v - exp) > 5e-4:
            return False, "%s = %.4f, 正文 %.4f" % (k, v, exp)
    mx = max(srs)
    below = [100 * (1 - mx / th[k]) for k in ("tau_bh(4)", "tau_BY(4)", "tau_full")]
    for got, exp in zip(below, (50.5, 55.8, 55.3)):
        if abs(got - exp) > 0.15:
            return False, "低于阈值百分比 %r, 正文 (50.5,55.8,55.3)" % ["%.1f" % b for b in below]
    return True, "SR 四值复现；m̄=%.4f；三阈值 %.4f/%.4f/%.4f；低 %.1f/%.1f/%.1f%%" % (
        mbar, th["tau_bh(4)"], th["tau_BY(4)"], th["tau_full"], *below)


def c19():
    """与 BY 的两个宽松度。"""
    rs = rows("p3_thresholds.csv")

    def cell(T, point):
        for r in rs:
            if int(r["T"]) == T and r["point"] == point:
                return r
        return None

    a = cell(100, "rho=0.6077")
    b = cell(4, "rho=0.6077")
    if a is None or b is None:
        return False, "p3_thresholds.csv 缺 (100|4, rho=0.6077)"
    r100 = 100 * (1 - float(a["tau_full"]) / float(a["tau_BY"]))
    r4 = 100 * (1 - float(b["tau_full"]) / float(b["tau_BY"]))
    if abs(r100 - 11.75) > 0.05 or abs(r4 - 1.17) > 0.03:
        return False, "宽松度 %.2f%% / %.2f%%, 期望 11.75 / 1.17" % (r100, r4)
    return True, "T=100 松 %.2f%%（%.4f vs %.4f）；T=4 松 %.2f%%（%.4f vs %.4f）" % (
        r100, float(a["tau_full"]), float(a["tau_BY"]),
        r4, float(b["tau_full"]), float(b["tau_BY"]))


def c21():
    """D2 已修（P2）：三处统一为"上界 <11.6%"，旧 about 6% 与 interpolation 已删。"""
    if paper_has("SECTION1_introduction.md", "about 6%"):
        return False, "§1.5 仍写 about 6%"
    if not paper_has("SECTION1_introduction.md", "bounded above by 11.6%"):
        return False, "§1.5 未改为'上界 11.6%'"
    if paper_has("SECTION8_discussion.md", "read it as an interpolation"):
        return False, "§8.3 仍写 interpolation（与 §5.4.3 的 bound 说法不一致）"
    if not paper_has("SECTION8_discussion.md", "take the **bound**, not an estimate"):
        return False, "§8.3 未改 bound"
    if not paper_has("SECTION5_4_budget.md", "below 11.6%"):
        return False, "§5.4.3 未写 below 11.6%"
    if not paper_has("PAPER_NUMBERS.md", "注废"):
        return False, "台账 J6 未注废"
    return True, "§1.5 上界 11.6% / §8.3 bound / §5.4.3 below 11.6% / 台账 J6 注废 —— 四处同口径"


# ---------------------------------------------------------------- 记录批型
RECORDS = {
    "C11": ("P4_2_results.md", ["1.717%", "1.167%", "1.900%"]),
    "C12": ("P4_3_results.md", ["0.4512", "BOUNDARY"]),
    "C13": ("P4_2_results.md", ["±1.4%", "9.5%"]),
    "C14": ("P4_4_results.md", ["0.0658", "13.302", "1.7076", "0.417%"]),
    "C16": ("P4_4_results.md", ["26.333%", "0.000%"]),
    "C18": ("P4_2_results.md", ["11.6%", "62.3%", "96.0%"]),
    "C20": ("P4_3_results.md", ["1.275% / 1.450%", "1.900% ± 0.176"]),
}


def c15():
    """K=10 的并集 FPR：日志里是分数，正文是百分数。"""
    body = text("h6_perds_0303ff1.log")
    m = re.search(r"UNION K=10 measured=([0-9.]+)", body)
    if not m:
        return False, "h6_perds_0303ff1.log 找不到 UNION K=10 行"
    v = float(m.group(1))
    if abs(v - 0.1633) > 5e-5:
        return False, "日志 K=10 = %r, 期望 0.1633" % v
    if not paper_has("SECTION6_results.md", "16.33%"):
        return False, "§6.5 的 16.33% 已不在"
    return True, "日志 UNION K=10 = 0.1633 → 16.33%（§6.5 同值）"


def make_record(rid):
    def chk():
        fname, probes = RECORDS[rid]
        try:
            body = text(fname)
        except OSError:
            return False, "记录文件 %s 不存在" % fname
        missing = [p for p in probes if p not in body]
        if missing:
            return False, "%s 缺 %r" % (fname, missing)
        return True, "%s 记录批含 %s" % (fname, "/".join(probes))
    return chk


MD_PROBE = {
    "C01": "差 0.0000",
    "C02": "0.7847 / 0.4851 / 0.2520",
    "C03": "0.0034 / 0.0031 / 0.0021",
    "C04": "0.7925 / 0.7466 / 0.7215",
    "C05": "20.4409",
    "C06": "10.19",
    "C07": "63.1×",
    "C08": "26 of 26",
    "C09": "45 行 / landing=33 / 无落点=12",
    "C10": "rebalance_periods=266",
    "C11": "1.2–1.7%",
    "C12": "1.35σ",
    "C13": "±1.4%",
    "C14": "0.0662",
    "C15": "16.33%",
    "C16": "26.333%",
    "C17": "+0.4834/−0.5452/−0.6009/−0.0058",
    "C18": "11.6% / 62.3% / 96.0%",
    "C19": "11.75%",
    "C20": "1.900%±0.176",
    "C21": "about 6%",
}

ANCHORS = {
    'C01': [
        ("SECTION1_introduction.md", "is exactly a pair of thresholds. And the first-order threshold of a step-up is $q/T$, which is also", "combination yields two safeguards."),
        ("ABSTRACT.md", "family contain a genuine strategy — the two corrections enter only as **two threshold constructions**,", "never exercised, and that threshold coincides with Bonferroni. Three results follow from Monte Carlo"),
    ],
    'C02': [
        ("SECTION1_introduction.md", "at any given design point **exactly one** of the two corrections is binding, and which one it is", "think is applying."),
    ],
    'C03': [
        ("SECTION1_introduction.md", "form, both fall as $T$ grows, and across $N=126\\to520$ the locus moves by at most **0.0034** — a measured", "maximum over the three panel lengths, not an analytic bound (0.0033 on the $\\bar m$ scale) (§6.1)."),
        ("SECTION6_results.md", "| $\\rho^*$ invariance in $N$ ($N$: 126 → 520) | $\\lvert\\Delta\\rho^*\\rvert<0.0035$ (all $T$; observed max 0.0034) | ← | ← | `measured` |", "| $\\rho^*$ invariance in $N$ ($N$: 126 → 520) | $\\lvert\\Delta\\rho^*\\rvert<0.0035$ (all $T$; observed max 0.0034) | ← | ← | `measured` |"),
        ("SECTION6_results.md", "1. **$\\rho^*$ falls as $T$ grows, and $q^*$ falls with it.** Both follow from a single mechanism", " (§5.6): the deflation threshold is bounded above by the correlation floor, while the rank-based"),
    ],
    'C04': [
        ("SECTION1_introduction.md", "**(i) A handover map.** The locus where the two thresholds cross is a curve $\\rho^*(T)$ in the", "form, both fall as $T$ grows, and across $N=126\\to520$ the locus moves by at most **0.0034** — a measured"),
    ],
    'C05': [
        ("SECTION1_introduction.md", "threshold satisfies a distributional bound $\\widehat t_{\\mathrm{eff}}\\lesssim 1.2533\\sqrt N$", "threshold satisfies a distributional bound $\\widehat t_{\\mathrm{eff}}\\lesssim 1.2533\\sqrt N$"),
        ("SECTION6_results.md", "(3.12), $\\widehat t_{\\mathrm{eff}}\\lesssim1.2533\\sqrt N$ — the constant is analytic", "(3.12), $\\widehat t_{\\mathrm{eff}}\\lesssim1.2533\\sqrt N$ — the constant is analytic"),
    ],
    'C06': [
        ("SECTION6_results.md", "solving $\\tau_{\\mathrm{dsr}}(\\widehat t_{\\mathrm{eff}}(T,\\bar\\rho))=\\tau_{\\mathrm{bh}}(T)$ for $T$ (Fig. 4).", "substituting $m=\\bar\\rho$ understates effective trials and therefore overstates the threshold, so the"),
        ("SECTION6_results.md", "| $\\bar\\rho$ | calibration | $1/\\bar\\rho$ | $T_b$ (upper bound) | $T_b$ as reported |", "| $\\bar\\rho$ | calibration | $1/\\bar\\rho$ | $T_b$ (upper bound) | $T_b$ as reported |"),
        ("SECTION1_introduction.md", "the deflation track stops binding (§6.4). At the correlation level measured in real four-arm data,", "one."),
    ],
    'C07': [
        ("SECTION1_introduction.md", "*minimised* exactly where the rule's false-positive rate is *maximised*. Between $\\rho=0.353$ and", "of 3.2 (§6.3.1, §6.7). This is not a paradox and it is not a plotting error: **disagreement measures"),
        ("SECTION6_results.md", "| $T=4$, $\\rho$ | $\\mathrm{div}(\\text{full},\\text{fdr})$ | gate's null FPR | source |", "while the gate's null false-positive rate rises by a factor of **3.2** (0.91% → 2.90%)."),
    ],
    'C08': [
        ("SECTION1_introduction.md", "injection, and we report that fact rather than a count of checks: $26$ of $26$ executing criteria are", "shown to be failable, and $33$ of $45$ declared criteria carry a machine-checkable landing point, with"),
        ("SECTION7_verification.md", "| of which with an executed injection | **26** | `COVERAGE 26/26` — every executing check has a demonstrated failure |", "| of which with an executed injection | **26** | `COVERAGE 26/26` — every executing check has a demonstrated failure |"),
    ],
    'C09': [
        ("SECTION1_introduction.md", "shown to be failable, and $33$ of $45$ declared criteria carry a machine-checkable landing point, with", "the remaining twelve itemised and their reasons stated (§7.6)."),
        ("SECTION7_verification.md", "| declared acceptance criteria (AC items) | 45 | the contractual list |", "The 12 criteria without a landing point break down as follows, and the breakdown is the honest part:"),
    ],
    'C10': [
        ("SECTION8_discussion.md", "four policy arms of the pre-registered study described in §8.3 (266 rebalance periods, four arms,", "four policy arms of the pre-registered study described in §8.3 (266 rebalance periods, four arms,"),
        ("SECTION8_discussion.md", "existed**. Three facts from that contract matter here.", "existed**. Three facts from that contract matter here."),
    ],
    'C11': [
        ("SECTION8_discussion.md", "| false-positive level | does the grid's \"below nominal\" survive real correlation structure? | **1.2–1.7%** (block length 8–12) | `measured`, P4-2 |", "| false-positive level | does the grid's \"below nominal\" survive real correlation structure? | **1.2–1.7%** (block length 8–12) | `measured`, P4-2 |"),
    ],
    'C12': [
        ("SECTION8_discussion.md", "| peak location | does the FPR peak still sit where the analytic crossing predicts, when the correlation matrix is not equicorrelated? | peak **not localisable**: the plateau contains `α*=0.451`, but no cell can be singled out | `BOUNDARY`, P4-3 |", "| peak location | does the FPR peak still sit where the analytic crossing predicts, when the correlation matrix is not equicorrelated? | peak **not localisable**: the plateau contains `α*=0.451`, but no cell can be singled out | `BOUNDARY`, P4-3 |"),
        ("SECTION8_discussion.md", "The second row is reported as `BOUNDARY` rather than `measured`, and the reason matters for how the", "`BOUNDARY`, not as a located maximum."),
        ("P4_3_results.md", "**峰位预测**：`α* = (0.7847−0.6077)/0.3923 = 0.4512`。", "**峰位预测**：`α* = (0.7847−0.6077)/0.3923 = 0.4512`。"),
        ("P4_3_results.md", "| 4 | 峰位落在 `α*=0.451` ±0.05 | ❌ **`BOUNDARY`**。L=12 的 argmax 在 **0.40**，`\\|0.40−0.4512\\|=0.0512>0.05`，按 §7.5 判**未通过**；L=8 的 0.50 在容差内。更根本的是该判据**不可失败**：`α*` 落在间距 0.05 的 `[0.40,0.50]` 邻域，两端到 `α*` 分别为 0.0512/0.0488，故 `0.40/0.45/0.50` 三格**都能通过**——容差等于分辨率。改判 `BOUNDARY`，并换成 §2.1 的对比检验 |", "| 4 | 峰位落在 `α*=0.451` ±0.05 | ❌ **`BOUNDARY`**。L=12 的 argmax 在 **0.40**，`\\|0.40−0.4512\\|=0.0512>0.05`，按 §7.5 判**未通过**；L=8 的 0.50 在容差内。更根本的是该判据**不可失败**：`α*` 落在间距 0.05 的 `[0.40,0.50]` 邻域，两端到 `α*` 分别为 0.0512/0.0488，故 `0.40/0.45/0.50` 三格**都能通过**——容差等于分辨率。改判 `BOUNDARY`，并换成 §2.1 的对比检验 |"),
        ("P4_3_results.md", "**L=8**：峰在 **α=0.50**（2.725%），α=0.30/0.40/0.45/0.60/0.75 为 2.53/2.38/2.35/2.35/2.40%，α=0.90 为 1.900%。", "**L=8**：峰在 **α=0.50**（2.725%），α=0.30/0.40/0.45/0.60/0.75 为 2.53/2.38/2.35/2.35/2.40%，α=0.90 为 1.900%。"),
        ("P4_3_results.md", "**峰顶是平台，不是尖峰**：α∈[0.3,0.75]（`m̄`∈[0.73,0.90]）内各点两两差异最大 **1.35σ**（`α=0.40` vs `0.50`）。", "**峰顶是平台，不是尖峰**：α∈[0.3,0.75]（`m̄`∈[0.73,0.90]）内各点两两差异最大 **1.35σ**（`α=0.40` vs `0.50`）。"),
    ],
    'C13': [
        ("SECTION8_discussion.md", "| scope of the ratio-estimator bias | does the calibrated `δ` from §3.7 apply to real persistence? | **not detectable**: measured bias within ±1.4%, versus `δ=9.5%` | `measured`, P4-2 §4 |", "| scope of the ratio-estimator bias | does the calibrated `δ` from §3.7 apply to real persistence? | **not detectable**: measured bias within ±1.4%, versus `δ=9.5%` | `measured`, P4-2 §4 |"),
        ("SECTION8_discussion.md", "The third row is a *negative* result and it is worth stating why it is not a contradiction.", "only for near-integrated volatility, which is the scope note already attached to it in §3.7."),
    ],
    'C14': [
        ("SECTION8_discussion.md", "| **more strategies in one family** ($T\\uparrow$) | correlation is *diluted*: `m̄` 0.6077 → 0.0658 | threshold **rises** (1.081 → 1.708) | FPR **falls** (1.250% → 0.417%) | `measured`, P4-4 |", "| **more strategies in one family** ($T\\uparrow$) | correlation is *diluted*: `m̄` 0.6077 → 0.0658 | threshold **rises** (1.081 → 1.708) | FPR **falls** (1.250% → 0.417%) | `measured`, P4-4 |"),
        ("SECTION8_discussion.md", "The mechanism behind the first row is worth naming, because it is the empirical form of the", "nine dilution. Effective trials rise from 1.42 to 13.3, and the threshold rises by 0.63 SR."),
        ("P4_4_results.md", "| 4 | 1 | 0.6077 | 0.6069 | 1.417 | 1.0807 | DSR | **1.250%** | 0.321 | 1.250% | 1.250% |", "| 4 | 1 | 0.6077 | 0.6069 | 1.417 | 1.0807 | DSR | **1.250%** | 0.321 | 1.250% | 1.250% |"),
        ("P4_4_results.md", "| 100 | 25 | 0.0658 | 0.0662 | 13.302 | 1.7076 | DSR | **0.417%** | 0.186 | **26.333%** | 0.000% |", "| 100 | 25 | 0.0658 | 0.0662 | 13.302 | 1.7076 | DSR | **0.417%** | 0.186 | **26.333%** | 0.000% |"),
    ],
    'C15': [
        ("SECTION8_discussion.md", "| **more retries of one family** ($K\\uparrow$) | the union over attempts *amplifies* | effective threshold **falls** | FPR **rises** (16.33% at $K=10$) | `measured`, §6.5 |", "| **more retries of one family** ($K\\uparrow$) | the union over attempts *amplifies* | effective threshold **falls** | FPR **rises** (16.33% at $K=10$) | `measured`, §6.5 |"),
        ("SECTION6_results.md", "| 10 | 1.53% | 16.31% | 17.64% | **16.33%** | +0.02pp |", "| 10 | 1.53% | 16.31% | 17.64% | **16.33%** | +0.02pp |"),
    ],
    'C16': [
        ("SECTION8_discussion.md", "| $T=100$ configuration | FPR | what is being measured |", "would carry a one-in-four false-positive rate."),
        ("P4_4_results.md", "| 实际 | **0.417%** | 门槛与宽度都在动 |", "| (c) 只取前 4 臂，但用 `τ_full(T=100)=1.7076` | **0.000%** | **门槛通道单独会把 FPR 压到 0** |"),
    ],
    'C17': [
        ("SECTION8_discussion.md", "**What the gate says on this family.** The realised annualised Sharpe ratios are", "| our `τ_full` | 1.0807 | 55.3% below |"),
    ],
    'C18': [
        ("SECTION8_discussion.md", "that point, and **that specific run has not been executed**: what exists is the power curve at", "between a recorded run and a value it cannot supply."),
        ("SECTION4_design.md", "| power curve, single point at $S=0.4834$ | 20,000 | **not run** — §8.3 |", "| power curve, single point at $S=0.4834$ | 20,000 | **not run** — §8.3 |"),
    ],
    'C19': [
        ("SECTION8_discussion.md", "**The boundary with the most conservative rank-based alternative.** §2.3 showed that at `T=100` and", "| **`T=4`, `m̄=0.6077`** | **1.0807** | **1.0935** | **gate 1.17% looser** |"),
    ],
    'C20': [
        ("SECTION8_discussion.md", " false-positive rate of 1.90% against 1.28–1.45% from the block bootstrap, i.e. **the parametric path", " holds *a fortiori* for the real tails."),
        ("P4_3_results.md", "| `α=0` + 块自助（L=12 / L=8） | 1.275% / 1.450% |", "| `α=0` + 相关化正态（与 `α>0` 同法） | **1.900% ± 0.176** |"),
    ],
    'C21': [
        ("SECTION1_introduction.md", "The real four-arm family is used **illustratively only**. We report what the rule decides on it (§8.3)", "this paper; it is developed in a companion paper \\citep{companion2026}."),
        ("SECTION8_discussion.md", "signal of the observed magnitude (annualised `S=0.4834`) into the real panel is the direct way to make", "between a recorded run and a value it cannot supply."),
        ("SECTION5_4_budget.md", "Two counts appear in the run record with no artefact behind them (Table 5.4.2):", "detection probability is 11.6% with a run record; detection is monotone in $S$; therefore at"),
    ],
}

# 行号**必须**写在 token 里：它让"锚点文件数"这个计数保持诚实（裸文件名会把同单元里
# 顺带提到的其他 .md 也算进来）。但判定只用 group(1) 的文件名——行号是提示，不是断言。
TOKEN_RE = re.compile(r"([A-Za-z0-9_]+\.md):([0-9]+(?:-[0-9]+)?(?:,[0-9]+(?:-[0-9]+)?)*)")


def _spec_elements(spec):
    out = []
    for part in spec.split(","):
        if "-" in part:
            a, b = part.split("-")
            out.append((int(a), int(b)))
        else:
            out.append((int(part), int(part)))
    return out


def _locate(name, probe):
    """返回 probe（整行、空白规范化后）在该文件中的行号；必须唯一。"""
    target = _norm(probe)
    hits = [i + 1 for i, l in enumerate(text(name).splitlines()) if target and target in _norm(l)]
    return hits


def anchors_check(rid):
    """**行号是位置，句子是身份。** 判定只查锚点句在全文唯一命中，不再比行号。

    2026-12-22 迁移：此前判定把"矩阵写的行号"与"锚点句实测行号"逐条比对，于是每一次
    §6 编辑（措辞、加行、拆表）都要手工对齐矩阵——同一会话内对齐了五次。而 92 条锚点句
    实测**全部唯一命中**，说明句子已经是完备的身份；行号只是第二套冗余记录。
    导航所需的位置改由 `refresh_anchors.py` 写入侧车文件 `ANCHORS_HINTS.md`（只影响提示，
    不影响判定），于是"生成器改写手写文档"的冲突也被移出判定链。
    """
    cell = SOURCE_CELL.get(rid, "")
    files = []
    for m in TOKEN_RE.finditer(cell):          # 展开区间：A.md:197,198-205 是 3 个锚点、1 个文件
        for _ in _spec_elements(m.group(2)):
            files.append(m.group(1))
    exp = ANCHORS[rid]
    if len(files) != len(exp):
        return False, "矩阵锚点文件数 %d != 锚点表 %d" % (len(files), len(exp))
    for mf, (ef, ps, pe) in zip(files, exp):
        if mf != ef:
            return False, "锚点文件顺序不一致：矩阵 %s / 表 %s" % (mf, ef)
        si, ei = _locate(ef, ps), _locate(ef, pe)
        if len(si) != 1 or len(ei) != 1:
            return False, ("%s 的锚点句命中 start=%d end=%d 次（正文已改或句子撞车？"
                           "请同步矩阵行与 ANCHORS，或把锚点句加长到唯一）"
                           % (ef, len(si), len(ei)))
    return True, "%d 处句子唯一命中" % len(exp)


ARITH_ROWS = {
    "C07": ["div-63x", "fpr-32x"],
    "C11": ["fpr-L8", "fpr-L12", "fpr-L1"],
    "C16": ["p4-ch-wid", "p4-ch-thr"],
    "C18": ["pow-S06", "pow-S12", "pow-S18"],
}

STATUS = {
    "C01": "OK", "C02": "OK", "C03": "OK", "C04": "OK", "C05": "OK",
    "C06": "OK", "C07": "OK", "C08": "OK", "C09": "OK", "C10": "OK",
    "C11": "ARITH-k", "C12": "RECORD-ONLY", "C13": "RECORD-ONLY",
    "C14": "RECORD-ONLY", "C15": "RECORD-ONLY", "C16": "ARITH-k",
    "C17": "OK", "C18": "ARITH-k", "C19": "OK", "C20": "RECORD-ONLY",
    "C21": "OK",
}

CHECKS = {
    "C01": c01, "C02": c02, "C03": c03, "C04": c04, "C05": c05, "C06": c06,
    "C07": c07, "C08": c08, "C09": c09, "C10": c10, "C15": c15,
    "C17": c17, "C19": c19,
    "C21": c21,
}
for _rid in RECORDS:
    CHECKS[_rid] = make_record(_rid)


def run(only=None):
    global MD_TEXT
    global SOURCE_CELL
    MD_TEXT = text("CLAIM_EVIDENCE_MATRIX.md")
    fails = 0
    md_status, SOURCE_CELL = parse_matrix()

    # (1) 双向绑定
    md_ids = set(md_status)
    script_ids = set(CHECKS)
    if md_ids != script_ids:
        print("MATRIX_ROWS_MISMATCH 仅矩阵有: %s ; 仅脚本有: %s" % (
            sorted(md_ids - script_ids), sorted(script_ids - md_ids)))
        fails += 1

    for rid in sorted(CHECKS):
        if only and rid != only:
            continue
        want = STATUS[rid]
        got = md_status.get(rid)
        if got != want:
            print("FAIL %s 矩阵状态 %r, 期望 %r" % (rid, got, want))
            fails += 1
            continue
        if not md_has(MD_PROBE[rid]):
            print("FAIL %s 矩阵未引 %r" % (rid, MD_PROBE[rid]))
            fails += 1
            continue
        ok, msg = CHECKS[rid]()
        if not ok:
            print("FAIL %s %s" % (rid, msg))
            fails += 1
            continue
        if rid in ARITH_ROWS:
            import arith_check
            okar, msgar, _ks = arith_check.verify(ARITH_ROWS[rid])
            if not okar:
                print("FAIL %s ARITH：%s" % (rid, msgar))
                fails += 1
                continue
        oka, msga = anchors_check(rid)
        if not oka:
            print("FAIL %s 锚点行号：%s" % (rid, msga))
            fails += 1
            continue
        print("PASS %-4s [%s] %s；锚点 %s" % (rid, want, msg, msga))

    defects = sum(1 for rid, st in STATUS.items() if st == "DEFECT")
    print()
    print("CLAIM_ROWS %d   DEFECT %d" % (len(STATUS), defects))
    print("CLAIM_MATRIX_OK %d" % (1 if fails == 0 else 0))
    return 0 if fails == 0 else 1


def selftest():
    """负向测试：每一路都必须能变红。四路各打一次。"""
    global MD_TEXT, SOURCE_CELL
    real_rows, real_text = rows, text
    baseline = text("CLAIM_EVIDENCE_MATRIX.md")
    bad = 0

    # 锚点族需要 SOURCE_CELL 已填充——它原先只在 run() 里建，于是 e) 一族在 selftest 下
    # **恒因"矩阵锚点文件数 0 != 锚点表 N"而红**，即旧 e) "通过"的原因是错的。
    MD_TEXT = baseline
    _, SOURCE_CELL = parse_matrix()

    # (a) 篡改来源 CSV → 重算型行必须红（C02 读 rho_star，C07 读 table2_projection）
    def corrupt(name):
        out = real_rows(name)
        for r in out:
            if name == "rho_star.csv" and "mbar_crossing" in r:
                r["mbar_crossing"] = str(float(r["mbar_crossing"]) * 0.999)
            if name == "table2_projection.csv" and "div_FF_pct" in r:
                r["div_FF_pct"] = str(float(r["div_FF_pct"]) * 1.01)
        return out
    globals()["rows"] = corrupt
    MD_TEXT = baseline
    hit = [rid for rid in ("C02", "C07") if not CHECKS[rid]()[0]]
    globals()["rows"] = real_rows
    print(f"SELFTEST a) 篡改来源 CSV(0.1%/1%) → C02+C07 中变红 {len(hit)}/2 {hit}")
    if len(hit) < 2:
        bad += 1

    # (b) 篡改矩阵引文 → 记录批行必须红
    MD_TEXT = baseline.replace("1.2–1.7%", "1.4–1.6%")
    missed = not md_has(MD_PROBE["C11"])
    print(f"SELFTEST b) 矩阵改引 1.2–1.7% → 引文缺失被检出={missed}")
    if not missed:
        bad += 1

    # (c) 抹掉正文锚点 → DEFECT 行必须红（证明它会退休）
    MD_TEXT = baseline
    globals()["text"] = lambda name: ("" if name == "SECTION1_introduction.md" else real_text(name))
    ok1 = CHECKS["C03"]()[0]
    ok2 = CHECKS["C21"]()[0]
    globals()["text"] = real_text
    print(f"SELFTEST c) 抹掉 §1.4(i) 原句 → C03 红={not ok1} ; 抹掉 §1.5 6% → C21 红={not ok2}")
    if ok1 or ok2:
        bad += 1

    # (d) 推歪分位数 → 阈值型行必须红（C17 直接比对三阈值）
    gate_roots.PERTURB = 3e-3          # 扰动在 z 的唯一实现处，故所有阈值路径都受影响
    okd = CHECKS["C17"]()[0]
    gate_roots.PERTURB = 0.0
    print(f"SELFTEST d) 分位数 +3e-3 → C17 红={not okd}")
    if okd:
        bad += 1


    # (e1) 在 §1 顶部插两行 → **必须仍然绿**（漂移类已消失）
    globals()["text"] = lambda name: ("\n\n" + real_text(name)) if name == "SECTION1_introduction.md" else real_text(name)
    globals()["MD_TEXT"] = baseline
    ok_e1 = anchors_check("C01")[0]
    globals()["text"] = real_text
    print(f"SELFTEST e1) §1 顶部插 2 行 → C01 仍绿={ok_e1}（句子是身份，位置会漂）")
    if not ok_e1:
        bad += 1

    # (e2) 改掉锚点句里的一个词 → **必须红**（内容变被抓住）
    globals()["text"] = lambda name: (real_text(name).replace(
        "is exactly a pair of thresholds", "is precisely a pair of thresholds")
        if name == "SECTION1_introduction.md" else real_text(name))
    ok_e2 = anchors_check("C01")[0]
    globals()["text"] = real_text
    print(f"SELFTEST e2) 锚点句改一词 → C01 红={not ok_e2}")
    if ok_e2:
        bad += 1

    # (e3) 把锚点句原样复制到别处 → **必须红**（歧义被抓住）
    probe = ANCHORS["C01"][0][1]
    globals()["text"] = lambda name: (probe + "\n" + real_text(name)
        if name == "SECTION1_introduction.md" else real_text(name))
    ok_e3 = anchors_check("C01")[0]
    globals()["text"] = real_text
    print(f"SELFTEST e3) 锚点句复制到别处 → C01 红={not ok_e3}")
    if ok_e3:
        bad += 1

    MD_TEXT = baseline
    print()
    print(f"NEG_TEST_OK {1 if bad == 0 else 0}")
    return 0 if bad == 0 else 1


def main():
    args = sys.argv[1:]
    if "--selftest" in args:
        # selftest 故意在错的树里也能跑（它验的是判据本身，不读 git）。
        return selftest()
    # 读 git 的闸先确认树。C08 数的是 HEAD 上验收脚本的标签数，在错的树里它会打印
    # "标签数 12, 正文写 26" —— 一个看起来像真结论的假结论。判据是"某个具体 tag 是 HEAD 的祖先"，
    # 不是"存在 results-freeze-*"（沙盒树也有 results-freeze-1）。不成立则 exit 2，不出口径。
    import repo_guard
    repo_guard.require()
    only = None
    if "--row" in args:
        i = args.index("--row")
        if i + 1 >= len(args):
            sys.exit("--row 需要行 ID")
        only = args[i + 1]
        if only not in CHECKS:
            sys.exit("未知行 ID %s" % only)
    return run(only)


if __name__ == "__main__":
    sys.exit(main())
