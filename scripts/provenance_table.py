#!/usr/bin/env python3
"""provenance_table.py — 论文引用的**数据产物**，祖先链能否在包内走完？

状态（三态 + 一个声明态）：
  RUNNABLE           生成器在包内且依赖在权威树可用（stdlib）
  PRESENT-UNRUNNABLE 生成器在包内，但依赖 scipy/numpy（权威树没有）
  NO-PRODUCER        包内没有代码以**这个文件名**写它，且**清单也没有声明** → 未声明的异常
                     **注意**：这是"文件名级不可追"，不是"不存在"。C++ 引擎可能以运行时
                     可配的文件名写出，故 NO-PRODUCER 的正解是"补一行声明或补一个改名映射"，
                     而不是断言该产物没有生成过程。（2026-12-22：我曾把"找不到"当成"没有"，
                     同一个错误别再犯第二次。）
  HAND-BUILT-GAP     包内没有代码写它，但**清单里已声明**（每条带 reason + 声明出处）。
                     **定性不是补产**：这仍是一条真缺口，只是有了名字，不再是"未声明的异常"。

退出码语义：**存在未声明的 NO-PRODUCER → 1，否则 0**。
  PROVENANCE_OK 1 = "没有未声明的 NO-PRODUCER"，**不等于缺口清零**；每次运行都单列已声明缺口
  计数与逐条 reason。恒红等于没有闸（判据 1）：旧版四态把缺口永远留在红里，新缺口不改变
  任何一个可观测信号——那和 `SOURCE_CELL` 红了两年是同一机制。
  清单（INVENTORY）是唯一真源：家族、声明态、role 都只写在这里，本闸与 provenance_keyset.py
  都只读它。声明必须真的存在——"逐 rep 量未保留"是另一件事，不能拿来抵掉声明态。

清单条目有五种 role，只有 product 参与上面的四态判定：
  product     论文（§ 节文件 / 证据台账）引用的数据产物
  input       运行记录或外部输入：有它才好复算，但它本身不是"表的数据源"
  external    不在本树（另一个仓库的包，例如复现包 MANIFEST.csv）
  superseded  早一版契约封印（0303ff1）下的快照，保留作核对，不是论文数源
  unused      树内无任何非 HANDOFF 文档引用 —— 该删的杂物，删不删要单独裁决

每条记录的 `fam`（家族）不是手填的自由文本：`provenance_keyset.py` 会用
`basis` 指向的**声明位置**去核（config 声明域 / §x.y 节文件里出现文件名或 label）。
清单是本文件的唯一真源，闸只读不写。

NO-PRODUCER 行下面多打一行 `COL_EVIDENCE`：拿该文件**表头列名**再查一遍写路径。
把"文件名级不可追"抬到"列名级不可追"——比"我不认识这个文件名"硬一档。

用法： python3 provenance_table.py <论文树根>
"""
import os
import re
import sys

DOCS = "cpp_engine/docs/mc_gate_phase2"


def docs_dir(root):
    """数据文件所在目录：树内是 DOCS，v1.1 包内是 results/（按哪边数据文件多判）。"""
    cands = [os.path.join(root, DOCS), os.path.join(root, "results")]
    best = None
    for d in cands:
        if os.path.isdir(d):
            n = sum(1 for f in os.listdir(d)
                    if f.endswith((".csv", ".jsonl", ".json")) and os.path.isfile(os.path.join(d, f)))
            if n and (best is None or n > best[1]):
                best = (d, n)
    return best[0] if best else cands[0]


def _package_mode(root):
    return os.path.normpath(docs_dir(root)) != os.path.normpath(os.path.join(root, DOCS))


def text_dirs(root):
    """读 md 声明的目录：数据目录 + provenance/（包内节摘录）+ 包根（README）。"""
    out = [docs_dir(root), os.path.join(root, "provenance")]
    if _package_mode(root):
        out.append(root)
    return [d for d in out if os.path.isdir(d)]


def find_section7(root):
    for d in text_dirs(root):
        for name in ("SECTION7_verification.md", "SECTION7_excerpt.md"):
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    return None
DATA_RE = re.compile(r"[A-Za-z0-9_]+\.(?:csv|jsonl)")

# 清单：文件 -> {role, fam, basis, label, note, aliases?, pathnote?}
INV_SITE = "§7.6 产物覆盖 + INVENTORY（逐条点名；唯一真源）"

INVENTORY = {
    # ---- 产品：论文引用的数据产物 -------------------------------------------
    "band.csv": dict(
        role="product", fam="handover sweep (analytic)", basis="§5.4.2",
        label="handover sweep", note=""),
    "q_star.csv": dict(
        role="product", fam="handover sweep (analytic)", basis="§5.4.2",
        label="handover sweep", note=""),
    "rho_star.csv": dict(
        role="product", fam="handover sweep (analytic)", basis="§5.4.2",
        label="handover sweep", note=""),
    "tau_binding_track.csv": dict(
        role="product", fam="binding-track probe", basis="§5.4.2",
        label="binding-track probe", note="",
        decl=dict(cls="HAND-BUILT",
                  reason="Table 6.2 的 27 格唯一数据源；包内有读者无写入者；p1_handoff.py 只写 rho_star/q_star/band",
                  site=INV_SITE)),
    "summary_p2.csv": dict(
        role="product", fam="off-grid scan (runs A-D)", basis="§5.4.2",
        label="off-grid scan", note="",
        decl=dict(cls="HAND-BUILT",
                  reason="runs A-D 的汇总；生成脚本未归档（原始输出走 /tmp/qgate 已不可追）",
                  site=INV_SITE)),
    "table2_projection.csv": dict(
        role="product", fam="binding-track projection", basis="CLAIM_EVIDENCE_MATRIX.md",
        label=None, note="",
        decl=dict(cls="HAND-BUILT",
                  reason="由 tau_binding_track.csv 与 8000-rep null 的 FPR 拼出的投影表；生成脚本未归档",
                  site=INV_SITE)),
    "p3_thresholds.csv": dict(
        role="product", fam="analytic threshold table", basis="§2",
        label=None, note="",
        decl=dict(cls="HAND-BUILT", reason="解析阈值表；生成脚本未归档", site=INV_SITE)),
    "coverage_ac.csv": dict(
        role="product", fam="AC coverage ledger", basis="§7.6",
        label=None, note="",
        decl=dict(cls="HAND-BUILT", reason="验收账本逐行手工维护；无生成脚本", site=INV_SITE)),

    # ---- 输入：运行记录 / 外部证据 -------------------------------------------
    "aggregates_p2.jsonl": dict(
        role="input", fam="off-grid scan (runs A-D)", basis="§5.4.2",
        label="off-grid scan", note="",
        pathnote="summary_p2.csv 的 JSONL 孪生（run A-D，cell_id 9000-93xx）"),
    "aggregates_full_grid_20261102.jsonl": dict(
        role="input", fam="archived grid record (11-02/11-03 grid: ABL 120, ALT w/o rho)",
        basis="RESULTS6_PRECHECK.md", label="aggregates_full_grid_20261102.jsonl", note="",
        pathnote="cpp_engine/docs/mc_gate_results/；**不是当前 680 格**（RESULTS6_PRECHECK §2）"),
    "aggregates_full_grid_20261103_run2.jsonl": dict(
        role="input", fam="archived grid record (11-02/11-03 grid: ABL 120, ALT w/o rho)",
        basis="RESULTS6_PRECHECK.md", label="20261103_run2.jsonl", note="",
        aliases=["_20261103_run2.jsonl"],
        pathnote="cpp_engine/docs/mc_gate_results/；**不是当前 680 格**"),
    "formal_oos_report_20260912.json": dict(
        role="input", fam="real-panel OOS replay (4 arms x 266 periods)",
        basis="P4_2_results.md", label=None, note="",
        pathnote="cpp_engine/docs/phase4ab/"),

    # ---- 外部 --------------------------------------------------------------
    "MANIFEST.csv": dict(
        role="external", fam="repro package manifest",
        basis="external:github.com/MianThen/mc-gate-repro", label=None,
        note="复现包内的逐文件 SHA-256 清单，本树无副本"),

    # ---- 落选：早一版封印 / 无引用 -------------------------------------------
    "baseline_table_0303ff1.csv": dict(
        role="superseded", fam="core 680 grid (pre-freeze snapshot, seal 0303ff1)",
        basis="RESULTS6_PRECHECK.md", label=None, note="",
        pathnote="(T,N,S,rho) 与当前 config 100% 一致；152 格 reps 为 1000（旧分配），现行 8000"),
    "summary_p2_paper0303ff1.csv": dict(
        role="superseded", fam="core 680 grid (pre-freeze snapshot, seal 0303ff1)",
        basis="PAPER_NUMBERS.md", label=None, note="",
        pathnote="PAPER_NUMBERS B6 已判定它不是 §6.1 过渡宽的源（只有 6 个 P1 行，无 rho 扫描）"),
    # ---- 运行临时路径（文档里提到，但不随包归档）-----------------------------
    "aggregates.jsonl": dict(
        role="transient", fam="—", basis="—", label=None, note="",
        pathnote="/tmp/qgate/C27 的硬编码输出；归档副本见 mc_gate_results/"),
    "panels.jsonl": dict(
        role="transient", fam="—", basis="—", label=None, note="",
        pathnote="/tmp/qgate/C27 的硬编码输出；归档副本见 mc_gate_results/"),
}

PRODUCTS = {k: v for k, v in INVENTORY.items() if v["role"] == "product"}
INPUTS = {k: v for k, v in INVENTORY.items() if v["role"] != "product"}
LOGS = re.compile(r"\.log$")


def classified(name):
    if name in INVENTORY:
        return True
    return any(name in (rec.get("aliases") or []) for rec in INVENTORY.values())


_WRITE_INDEX = None


def write_index(root):
    """一次走树，收集所有"写路径"行（open(...,w) / writerow / to_csv）。

    token 级检索（文件名或列名）都建在这张索引上，语义与逐文件版本一致：
    行里既有该 token 又有写标记，才算它是写入者。
    """
    global _WRITE_INDEX
    if _WRITE_INDEX is not None:
        return _WRITE_INDEX
    idx = []
    for dirpath, dirnames, files in os.walk(root):
        dirnames[:] = [x for x in dirnames if x not in (".git", "build", "node_modules")]
        for fn in files:
            if not fn.endswith((".py", ".sh")):
                continue
            p = os.path.join(dirpath, fn)
            try:
                lines = open(p, encoding="utf-8", errors="ignore").read().splitlines()
            except OSError:
                continue
            rel = os.path.relpath(p, root)
            for i, line in enumerate(lines, 1):
                if ("open(" in line and '"w"' in line) or "writerow" in line or "to_csv" in line:
                    idx.append((rel, i, line))
    _WRITE_INDEX = idx
    return idx


def producers(root, token):
    return sorted({(r, i) for (r, i, line) in write_index(root) if token in line})


def header_of(root, fname):
    p = os.path.join(docs_dir(root), fname)
    if not (os.path.exists(p) and p.endswith(".csv")):
        return None
    try:
        line = open(p, encoding="utf-8", errors="ignore").readline().strip()
    except OSError:
        return None
    return line.split(",") if line else None


def column_evidence(root, fname):
    """表头每列是否在树内有一条写路径。0 列 = 没查，不是通过。"""
    hdr = header_of(root, fname)
    if hdr is None:
        return None
    nowrite = [c for c in hdr if c and not producers(root, c)]
    return dict(cols=len(hdr), nowrite=nowrite)


def unrunable(root, rel):
    try:
        txt = open(os.path.join(root, rel), encoding="utf-8", errors="ignore").read()
    except OSError:
        return False
    return bool(re.search(r"^\s*(?:import|from)\s+(?:scipy|numpy|pandas|matplotlib)\b", txt, re.M))


def cited(root):
    out = set()
    for d in text_dirs(root):
        for name in os.listdir(d):
            if name.endswith(".md"):
                out |= set(DATA_RE.findall(open(os.path.join(d, name), encoding="utf-8").read()))
    return out


def gap_classes(products, inventory):
    """三圈 + 第 0 类：HAND-BUILT / UNUSED / UNBOUND-MEASURED（DERIVED 不计入缺口）。"""
    hand = sorted(f for f, rec in products.items()
                  if rec.get("decl") and rec["decl"].get("cls") == "HAND-BUILT")
    unused = sorted(k for k, v in inventory.items() if v.get("role") == "unused")
    measured, derived = [], []
    try:
        import assert_table_binding as atb
        for row in getattr(atb, "UNBOUND", []):
            (measured if row[2] == "MEASURED" else derived).append(row)
    except Exception as exc:  # 读不到就是没查，不能当 0
        return hand, unused, None, None, "UNBOUND 读不到（%s）—— 没查，不是通过" % exc
    return hand, unused, measured, derived, ""


PROSE_BINDINGS = [
    ("8 archived data products", 8, "products"),
    ("5 hand-built gaps", 5, "hand"),
    ("0 unused files", 0, "unused"),
    ("2 measured ranges that no file backs", 2, "measured"),
    ("1 derived quantity", 1, "derived"),
    ("the five claim-carrying tables", 5, "claim_tables"),
    ("four carry a value binding that covers 50 printed cells", 4, "tables_bound"),
    ("50 printed cells", 50, "cells"),
    ("the 12 data files in `results/`", 12, "denom_total"),
    ("2 run records", 2, "denom_records"),
    ("2 superseded snapshots", 2, "denom_superseded"),
    ("Two further archived grid records", 2, "grid_records"),
]
SUBSTANTIVE_TABLES = ("6.1", "6.2", "6.5", "6.6", "7.3")

DATA_EXT = (".csv", ".jsonl", ".json")


def denom(root):
    """目录里的数据文件分母：按清单 role 分组。KEYSET_FILES 12 与 §7.6 的 8 是同一把尺子。
    数按实算；分组不齐就返回 None（没查，不是通过）。"""
    d = docs_dir(root)
    files = sorted(f for f in os.listdir(d)
                   if f.endswith(DATA_EXT) and os.path.isfile(os.path.join(d, f)))
    g = {"products": [], "run records": [], "superseded": [], "other": []}
    for f in files:
        rec = INVENTORY.get(f)
        if not rec:
            g["other"].append(f)
            continue
        role = rec.get("role")
        if role == "product":
            g["products"].append(f)
        elif role == "input":
            g["run records"].append(f)
        elif role in ("superseded", "unused"):
            g["superseded"].append(f)
        else:
            g["other"].append(f)
    return files, g



def grid_records(root):
    """§7.6 那句 "Two further archived grid records" 的计数：包内 provenance/grid_run_records/，
    树内 cpp_engine/docs/mc_gate_results/（只数 aggregates_full_grid_*.jsonl）。找不到 = 没查。"""
    for rel, only_prefix in (("provenance/grid_run_records", False),
                             ("cpp_engine/docs/mc_gate_results", True)):
        d = os.path.join(root, rel)
        if os.path.isdir(d):
            fs = sorted(f for f in os.listdir(d)
                        if os.path.isfile(os.path.join(d, f))
                        and (not only_prefix or f.startswith("aggregates_full_grid_")))
            if fs:
                return [os.path.join(d, f) for f in fs], d
    return None, None


def prose_counts(root, products, inventory):
    hand, unused, measured, derived, err = gap_classes(products, inventory)
    if err:
        return None, err
    vals = dict(products=len(products), hand=len(hand), unused=len(unused),
                measured=len(measured), derived=len(derived))
    files, g = denom(root)
    if g["other"]:
        return None, "分母分组不全（不在清单的 role 里）：%s" % " ".join(g["other"])
    grid_files, _gd = grid_records(root)
    if grid_files is None:
        return None, "网格记录目录找不到（provenance/grid_run_records/ 或 docs/mc_gate_results/）—— 没查，不是通过"
    vals["grid_records"] = len(grid_files)
    vals["denom_total"] = len(files)
    vals["denom_products"] = len(g["products"])
    vals["denom_records"] = len(g["run records"])
    vals["denom_superseded"] = len(g["superseded"])
    if (len(g["products"]) + len(g["run records"]) + len(g["superseded"]) != len(files)):
        return None, "分母分组之和不等于文件数：%s vs %d" % (
            [len(g["products"]), len(g["run records"]), len(g["superseded"])], len(files))
    try:
        import assert_table_binding as atb
        bound_tables = {row[0] for row in getattr(atb, "BINDINGS", [])}
        vals["tables_bound"] = len(bound_tables & set(SUBSTANTIVE_TABLES))
        vals["cells"] = len(getattr(atb, "BINDINGS", []))
        vals["claim_tables"] = len(SUBSTANTIVE_TABLES)
    except Exception as exc:
        return None, "BINDINGS 读不到（%s）—— 没查，不是通过" % exc
    return vals, ""


def prose_check(sec7_text, vals):
    """每个短语必须在 §7.6 里出现且数字与工具实算相等（换行折行不算差异）。"""
    norm = " ".join(sec7_text.split())
    out = []
    for phrase, want, key in PROSE_BINDINGS:
        got = vals[key]
        if phrase not in norm:
            out.append(("MISSING", phrase, want, got))
        elif want != got:
            out.append(("DRIFT", phrase, want, got))
        else:
            out.append(("OK", phrase, want, got))
    return out


def classify(prods, bad, rec):
    """纯函数：一条产品记录 → (state, where)。selftest 用同一函数。"""
    d = rec.get("decl")
    if prods:
        return ("PRESENT-UNRUNNABLE" if bad else "RUNNABLE"), ", ".join(r for (r, _i) in prods)
    if d:
        cls = d.get("cls", "?")
        state = "HAND-BUILT-GAP" if cls == "HAND-BUILT" else "DECLARED-GAP"
        return state, d.get("reason", "")
    return "NO-PRODUCER", "—— 无代码以此名写出，清单未声明"


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    print("%-24s %-30s %-8s %-19s %s" % ("文件", "家族", "声明", "状态", "生成器"))
    print("-" * 106)
    gaps, undecl, unrun, decl = [], [], [], []
    for f, rec in sorted(PRODUCTS.items()):
        prods = producers(root, f)
        bad = [r for (r, i) in prods if unrunable(root, r)]
        state, where = classify(prods, bad, rec)
        if prods:
            if bad:
                unrun.append(f)
        elif rec.get("decl"):
            d = rec["decl"]
            gaps.append(f)
            decl.append((f, d.get("cls", "?"), d.get("reason", ""), d.get("site", "")))
        else:
            gaps.append(f)
            undecl.append(f)
        print("%-24s %-30s %-8s %-19s %s"
              % (f, rec["fam"][:30], rec["basis"], state, where[:40]))
        if state.endswith("GAP") or state == "NO-PRODUCER":
            ev = column_evidence(root, f)
            if ev is None:
                print("    COL_EVIDENCE %s：表头不可读 —— 没查，不是通过" % f)
            elif not ev["cols"]:
                print("    COL_EVIDENCE %s：表头空 —— 没查，不是通过" % f)
            else:
                print("    COL_EVIDENCE %s：表头 %d 列，其中 %d 列树内无写路径：%s"
                      % (f, ev["cols"], len(ev["nowrite"]), " ".join(ev["nowrite"][:10])))
    uncls = sorted(x for x in cited(root) if not classified(x) and not LOGS.search(x))
    print()
    for f in uncls:
        print("PROVENANCE_UNCLASSIFIED %s（正文引用了，但不在本表：需归类）" % f)
    print("PROVENANCE_PRODUCTS %d  INPUTS/OTHER %d" % (len(PRODUCTS), len(INPUTS)))
    print("PROVENANCE_NO_PRODUCER %d（%d 条已声明 + %d 条未声明；**仍是真缺口**）"
          % (len(gaps), len(decl), len(undecl)))
    for f, cls, reason, site in decl:
        print("    PROVENANCE_DECLARED_GAP %-24s %-11s %s  ｜ 声明出处：%s"
              % (f, cls, reason, site))
    print("PROVENANCE_UNDECLARED %d：%s" % (len(undecl), " ".join(undecl) if undecl else "无"))
    print("PROVENANCE_UNRUNNABLE  %d：%s" % (len(unrun), " ".join(unrun) if unrun else "无"))
    print("PROVENANCE_UNCLASSIFIED %d" % len(uncls))
    hand, unused, measured, derived, gerr = gap_classes(PRODUCTS, INVENTORY)
    if gerr:
        print("PROVENANCE_GAP_CLASSES 没查：%s" % gerr)
    else:
        print("PROVENANCE_CLASS HAND-BUILT %d：%s" % (len(hand), " ".join(hand) or "无"))
        print("PROVENANCE_CLASS UNUSED %d：%s" % (len(unused), " ".join(unused) or "无"))
        print("PROVENANCE_CLASS UNBOUND-MEASURED %d：%s"
              % (len(measured), "；".join("%s %s" % (r[0], r[1]) for r in measured) or "无"))
        print("PROVENANCE_CLASS_0 DERIVED %d（不计入缺口）：%s"
              % (len(derived), "；".join("%s %s" % (r[0], r[1]) for r in derived) or "无"))
    # 分母：目录里的数据文件按清单 role 分组（12 = 8 products + 2 run records + 2 superseded）
    dfiles, dg = denom(root)
    print("PROVENANCE_DENOM %d = %d products + %d run records + %d superseded snapshots%s"
          % (len(dfiles), len(dg["products"]), len(dg["run records"]), len(dg["superseded"]),
             ("  [other %d]" % len(dg["other"])) if dg["other"] else ""))
    print("    DENOM products: %s" % " ".join(dg["products"]))
    print("    DENOM run records: %s" % " ".join(dg["run records"]))
    print("    DENOM superseded: %s" % " ".join(dg["superseded"]))
    # §7.6 的数字必须由本工具打印并与正文一致（绑闸复核）
    badp = None
    vals, perr = prose_counts(root, PRODUCTS, INVENTORY)
    sec7 = find_section7(root)
    if perr or sec7 is None:
        print("PROVENANCE_PROSE_BINDING 没查：%s" % (perr or "找不到 SECTION7 文本"))
    else:
        print("PROVENANCE_PROSE_BINDING_SRC %s%s"
              % (sec7, "（包内节摘录）" if not sec7.endswith("SECTION7_verification.md") else ""))
        txt = open(sec7, encoding="utf-8").read()
        res = prose_check(txt, vals)
        badp = [r for r in res if r[0] != "OK"]
        for kind, phrase, want, got in res:
            print("PROVENANCE_PROSE_BINDING %-4s %-32s 印 %s / 算 %s" % (kind, phrase, want, got))
        if badp:
            print("PROVENANCE_PROSE_DRIFT %d" % len(badp))
    ok_all = (not undecl) and (not gerr) and (vals is not None) and not badp
    print("PROVENANCE_OK %d（= 没有未声明的 NO-PRODUCER 且 §7.6 计数一致；**不等于缺口清零**）"
          % (1 if ok_all else 0))
    return 0 if ok_all else 1


def _selftest():
    """四条负向/正向：状态机必须按声明态走，未声明的必须红（rc 语义靠它）。"""
    cases = [
        ("a 无生成器+无声明→NO-PRODUCER",
         classify([], [], dict(role="product"))[0] == "NO-PRODUCER"),
        ("b 无生成器+已声明→HAND-BUILT-GAP",
         classify([], [], dict(role="product", decl=dict(cls="HAND-BUILT", reason="x", site="y")))[0]
         == "HAND-BUILT-GAP"),
        ("c 有生成器→RUNNABLE",
         classify([("a.py", 1)], [], dict(role="product"))[0] == "RUNNABLE"),
        ("d 有生成器+坏依赖→PRESENT-UNRUNNABLE",
         classify([("a.py", 1)], ["a.py"], dict(role="product"))[0] == "PRESENT-UNRUNNABLE"),
        ("e 未声明者不在已声明集合",
         classify([], [], dict(role="product"))[0] == "NO-PRODUCER"
         and classify([], [], dict(role="product"))[0] != "HAND-BUILT-GAP"),
    ]
    bad = 0
    for label, ok in cases:
        print("SELFTEST %-40s %s" % (label, "OK" if ok else "*** FAIL ***"))
        bad += 0 if ok else 1
    print("PROVENANCE_SELFTEST_CASES %d  FAIL %d" % (len(cases), bad))
    print("PROVENANCE_SELFTEST_OK %d" % (1 if bad == 0 else 0))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    sys.exit(main())
