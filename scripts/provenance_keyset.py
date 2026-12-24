#!/usr/bin/env python3
"""provenance_keyset.py — ① 键集定族：清单里的"家族"列能不能被**声明**复现？

对 `docs/mc_gate_phase2/` 里每个数据文件（`*.csv` / `*.jsonl` / `*.json`）：
  1. 取键集：CSV 取表头，JSONL 取首行键（嵌套键按 `a.b` 展平），JSON 取顶层键；
  2. 与 `cpp_engine/configs/mc/mc_gate_core_v1.json` 的**声明域**比对
     （`T/N/rho/S/q/dist/reps/composition/p/ds` 的取值域 + `cell_id` 值域）；
  3. "家族"列必须由一个**声明位置**复现，三态：
       `basis = "config"`            → 文件坐标必须完全落在 config 声明域内；
       `basis = "<树内文件名/§x.y>"`   → 该处必须引用本数据文件名**或**其家族 label；
       `basis = "external:<repo>"`   → 本树无副本，不判（外部包）。
  4. 同 schema（键集相同）而家族不同 → 红（两条刻度混用，同一个形状不许有两个身世）；
  5. 目录里有、清单里没有 → 红；清单里有、树里找不到 → 红；
  6. 查了 0 个文件 → 红（**0 格 — 没查，不是通过**）。

用法：
  python3 provenance_keyset.py             # 判定（非 0 退出 = 有红）
  python3 provenance_keyset.py --selftest  # 六条负向测试（必须先红，才证明闸会红）

⚠ 本闸只判"键集 ↔ 声明"，不判"产物有没有生成过程"——那是 provenance_table.py 的事。
⚠ 键集只证明"这个文件长什么样、落在哪个声明域"，不证明它的数值对。
⚠ "家族"列的真源是 provenance_table.INVENTORY；本闸不写任何清单。
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import provenance_table as pt  # noqa: E402  （清单是唯一真源，本闸只读不写）

_CONF_CANDS = [os.path.join("cpp_engine", "configs", "mc", "mc_gate_core_v1.json"),
               os.path.join("configs", "mc", "mc_gate_core_v1.json")]


def _find_root():
    """树内：HERE/../../.. ；v1.1 包内：scripts/ 的上一级（有 configs/mc/）。"""
    d = HERE
    for _ in range(6):
        for rel in _CONF_CANDS:
            if os.path.exists(os.path.join(d, rel)):
                return d, rel
        d = os.path.dirname(d)
    return os.path.abspath(os.path.join(HERE, "..", "..", "..")), _CONF_CANDS[0]


ROOT, CONF_REL = _find_root()
COORD = ("T", "N", "rho", "S", "q", "dist", "reps", "composition", "p", "ds")
INT_KEYS = {"T", "N", "reps", "ds", "cell_id"}
DATA_EXT = (".csv", ".jsonl", ".json")


# ---------------------------------------------------------------- 读取

def read_file(path):
    """-> (keyset, rows)"""
    name = os.path.basename(path)
    if not os.path.exists(path):
        return set(), []
    if name.endswith(".csv"):
        with open(path, newline="", encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            return set(rd.fieldnames or []), list(rd)
    if name.endswith(".jsonl"):
        rows, keys = [], set()
        for line in open(path, encoding="utf-8", errors="ignore"):
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except ValueError:
                continue
            keys |= _flat_keys(o)
            rows.append(o)
        return keys, rows
    if name.endswith(".json"):
        try:
            o = json.load(open(path, encoding="utf-8", errors="ignore"))
        except ValueError:
            return set(), []
        return (_flat_keys(o) if isinstance(o, dict) else set()), [o]
    return set(), []


def _flat_keys(obj, prefix=""):
    out = set()
    if not isinstance(obj, dict):
        return out
    for k, v in obj.items():
        out.add(prefix + k)
        if isinstance(v, dict):
            out |= _flat_keys(v, prefix + k + ".")
    return out


def _cast(k, v):
    if v in ("", None):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    return int(f) if k in INT_KEYS and f == int(f) else round(f, 6)


def load_config():
    conf = {"path": os.path.join(ROOT, CONF_REL), "dom": {}, "ids": set(),
            "blocks": {}, "byid": {}, "ok": False}
    if not os.path.exists(conf["path"]):
        return conf
    d = json.load(open(conf["path"], encoding="utf-8"))
    cells = d.get("cells", [])
    for k in COORD:
        conf["dom"][k] = set()
    for c in cells:
        conf["ids"].add(c.get("cell_id"))
        for k in COORD:
            if c.get(k) is not None:
                conf["dom"][k].add(_cast(k, c.get(k)))
        if c.get("cell_id") is not None:
            conf["byid"][c.get("cell_id")] = c
        b = c.get("block")
        conf["blocks"][b] = conf["blocks"].get(b, 0) + 1
    conf["ok"] = bool(cells)
    return conf


def resolve_path(name):
    """先在论文目录找；找不到再到整树找（input 可能归档在 docs/<other>/）。"""
    p = os.path.join(HERE, name)
    if os.path.exists(p):
        return p
    for dirpath, dirnames, files in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "build", "node_modules")]
        if name in files:
            return os.path.join(dirpath, name)
    return None


def features(path, conf):
    keys, rows = read_file(path)
    f = {"path": path, "name": os.path.basename(path), "keys": keys, "rows": len(rows),
         "coord_keys": [k for k in COORD if k in keys], "offgrid": {}, "vals": {},
         "cellids": [], "cellid_out": 0, "ongrid": None,
         "nokeys": (not keys) or (not rows) or (not conf["ok"])}
    if f["nokeys"]:
        return f
    for k in f["coord_keys"]:
        s = {_cast(k, r.get(k)) for r in rows if _cast(k, r.get(k)) is not None}
        f["vals"][k] = s
        off = sorted(s - conf["dom"][k], key=str)
        if off:
            f["offgrid"][k] = off
    if "cell_id" in keys:
        f["cellids"] = sorted({_cast("cell_id", r.get("cell_id"))
                               for r in rows if _cast("cell_id", r.get("cell_id")) is not None})
        f["cellid_out"] = sum(1 for c in f["cellids"] if c not in conf["ids"])
    if f["coord_keys"]:
        f["ongrid"] = (not f["offgrid"]) and f["cellid_out"] == 0
    # cell_id 与它在该 cell 上"应该有的坐标"是否一致（强于值域包含）
    f["cell_mismatch"] = {}
    if "cell_id" in keys and f["cellid_out"] == 0 and conf["byid"]:
        for r in rows:
            c = conf["byid"].get(_cast("cell_id", r.get("cell_id")))
            if not c:
                continue
            for k in f["coord_keys"]:
                a, b = _cast(k, r.get(k)), _cast(k, c.get(k))
                if a is not None and b is not None and a != b:
                    f["cell_mismatch"][k] = f["cell_mismatch"].get(k, 0) + 1
    return f


# ---------------------------------------------------------------- 声明位置

def _site_dirs():
    ds = [HERE]
    pd = os.path.join(ROOT, "provenance")
    if os.path.isdir(pd):
        ds.append(pd)
    return ds


def resolve_site(basis):
    """basis -> (kind, path_or_token)。§x.y 按 SECTION<x>_<y>*.md 约定解析；
    v1.1 包内没有 SECTION 原文，改在 provenance/ 的节摘录里按同名约定解析。"""
    b = (basis or "").strip()
    if b == "config":
        return "config", None
    if b.startswith("external:"):
        return "external", b[len("external:"):]
    tok = b.lstrip("§")
    if re.match(r"^\d+(?:\.\d+)*$", tok):
        parts = tok.split(".")
        if len(parts) > 1:
            pat = re.compile(r"^SECTION%s_%s(?!\d).*\.md$" % (parts[0], parts[1]))
            cands = [os.path.join(d, f) for d in _site_dirs()
                     for f in sorted(os.listdir(d)) if pat.match(f)]
            if not cands:   # §7.6 这类：子节没有独立文件，落在 §7 的节文件里
                pat = re.compile(r"^SECTION%s_[A-Za-z0-9_]+\.md$" % parts[0])
                cands = [os.path.join(d, f) for d in _site_dirs()
                         for f in sorted(os.listdir(d)) if pat.match(f)]
        else:
            pat = re.compile(r"^SECTION%s(_[A-Za-z0-9_]+)?\.md$" % parts[0])
            cands = [os.path.join(d, f) for d in _site_dirs()
                     for f in sorted(os.listdir(d)) if pat.match(f)]
        if len(cands) == 1:
            return "site", cands[0]
        return "unresolved", "%s → 命中 %d 个候选：%s" % (basis, len(cands), cands)
    for d in _site_dirs():
        for cand in (tok, tok + ".md"):
            p = os.path.join(d, cand)
            if os.path.exists(p):
                return "site", p
    return "unresolved", "%s → 树内无此文件" % basis


def site_mentions(path, name, label):
    try:
        txt = open(path, encoding="utf-8", errors="ignore").read()
    except OSError:
        return False
    if name in txt:
        return True
    return bool(label) and label.lower() in txt.lower()


# ---------------------------------------------------------------- 判定

def check(records, feat_fn, exists_fn, cite_fn, present_extra=frozenset(), coord_domain_ok=True):
    """records: name -> dict(role, fam, basis, label, note)
    feat_fn(name) -> features | exists_fn(name) -> bool | cite_fn(name) -> [引用它的树内文件]
    返回 (findings, stats)；findings 元素为 (severity, code, name, why)。
    """
    F = []

    def red(code, name, why):
        F.append(("RED", code, name, why))

    def info(code, name, why):
        F.append(("INFO", code, name, why))

    sig_fam, seen = {}, set()
    for name in sorted(records):
        rec = records[name]
        role = rec["role"]
        seen.add(name)
        if role in ("external", "transient"):
            info(role.upper(), name, "%s（不判族；%s）"
                 % (rec.get("basis", "—"), rec.get("pathnote", "")))
            continue
        if not exists_fn(name):
            red("PHANTOM", name, "清单里有、树里找不到（role=%s）" % role)
            continue
        f = feat_fn(name)
        if f["nokeys"]:
            red("NOKEYS", name, "键集或数据为空 —— 没查，不是通过")
            continue
        if role == "unused":
            cites = cite_fn(name)
            if cites:
                red("MISCLASSIFIED_UNUSED", name, "标成 unused，但被引用：%s" % cites)
            else:
                red("UNUSED", name, "树内无任何非 HANDOFF 文档引用（该删的杂物；删除走单独一次提交）")
            continue

        kind, site = resolve_site(rec.get("basis", ""))
        if kind == "unresolved":
            red("NOMATCH", name, "家族『%s』的声明位置无法解析：%s" % (rec.get("fam"), site))
        elif kind == "config":
            if coord_domain_ok and f["ongrid"] is not True:
                ev = ["%s off-grid %s" % (k, off[:4]) for k, off in sorted(f["offgrid"].items())]
                if f["cellid_out"]:
                    ev.append("cell_id 越域 %d 个" % f["cellid_out"])
                red("NOMATCH", name, "家族写在 config，但坐标不在 config 声明域内：%s"
                    % ("; ".join(ev) or "无坐标键，无法落在网格上"))
        else:
            if not site_mentions(site, name, rec.get("label")):
                red("NOMATCH", name, "家族『%s』的声明位置 %s 既不引用本文件名、也不含 label『%s』"
                    % (rec.get("fam"), os.path.basename(site), rec.get("label")))

        if role == "product" and f.get("cell_mismatch"):
            red("CELLCOORD", name, "行内 cell_id 与 config 该格的坐标不符：%s"
                % ", ".join("%s %d 行" % kv for kv in sorted(f["cell_mismatch"].items())))

        if role in ("product", "input") and f["keys"]:
            sig = frozenset(f["keys"])
            prev = sig_fam.get(sig)
            if prev and prev[1] != rec.get("fam"):
                red("MULTI", name, "与 %s 同 schema 却是另一个家族（%s vs %s）"
                    % (prev[0], prev[1], rec.get("fam")))
            else:
                sig_fam[sig] = (name, rec.get("fam"))

    for name in sorted(present_extra):
        red("UNLISTED", name, "目录里的数据文件没进清单（未声明家族）")

    if not records:
        red("ZERO", "-", "清单里一个数据文件都没有 —— 没查，不是通过")

    stats = {"listed": len(seen),
             "red": sum(1 for x in F if x[0] == "RED"),
             "info": sum(1 for x in F if x[0] == "INFO")}
    return F, stats


# ---------------------------------------------------------------- 主程序

def data_dir():
    """数据文件所在目录：树内是 HERE（论文目录），包内是 results/（取数据文件多的那个）。"""
    cands = [HERE, os.path.join(ROOT, "results"), os.path.join(HERE, "..", "results"), ROOT]
    best = None
    for d in cands:
        d = os.path.abspath(d)
        if os.path.isdir(d):
            n = sum(1 for f in os.listdir(d)
                    if f.endswith(DATA_EXT) and os.path.isfile(os.path.join(d, f)))
            if n and (best is None or n > best[1]):
                best = (d, n)
    return best[0] if best else HERE


def doc_dirs():
    if any(f.startswith("SECTION") for f in os.listdir(HERE)):
        return [HERE]
    ds = [HERE]
    for cand in (os.path.join(ROOT, "provenance"), ROOT):
        if os.path.isdir(cand):
            ds.append(cand)
    return ds


def present_files():
    d = data_dir()
    return {f for f in os.listdir(d)
            if f.endswith(DATA_EXT) and os.path.isfile(os.path.join(d, f))}


def cite_index(names):
    """数据文件名 -> 引用它的树内 md（跳过 HANDOFF*，那是会话记录不是申报）。"""
    idx = {}
    for dd in doc_dirs():
        for f in sorted(os.listdir(dd)):
            if not f.endswith(".md") or f.startswith("HANDOFF"):
                continue
            txt = open(os.path.join(dd, f), encoding="utf-8", errors="ignore").read()
            for name in names:
                if name in txt:
                    idx.setdefault(name, []).append(f)
    return idx


def main():
    conf = load_config()
    if not conf["ok"]:
        print("CONFIG_MISSING %s" % conf["path"])
        print("KEYSET_OK 0")
        return 1
    print("CONFIG %s  cells=%d  cell_id %s..%s"
          % (CONF_REL, len(conf["ids"]), min(conf["ids"]), max(conf["ids"])))
    for k in COORD:
        v = sorted(conf["dom"][k], key=str)
        print("   %-12s n=%d  %s" % (k, len(v), v if len(v) <= 12 else str(v[:12]) + " …"))
    print()

    records = pt.INVENTORY
    present = present_files()
    cites = cite_index(present)
    feat_fn = lambda n: features(resolve_path(n) or os.path.join(HERE, n), conf)   # noqa: E731
    exists_fn = lambda n: resolve_path(n) is not None                             # noqa: E731
    cite_fn = lambda n: cites.get(n, [])                           # noqa: E731
    F, stats = check(records, feat_fn, exists_fn, cite_fn,
                     present_extra=present - set(records))

    print("%-34s %-24s %-10s %-14s %s" % ("文件", "家族", "role", "basis", "坐标"))
    print("-" * 118)
    for name in sorted(records):
        rec = records[name]
        f = feat_fn(name) if exists_fn(name) else None
        if f is None:
            coord = "缺失"
        elif f["nokeys"]:
            coord = "空/无数据"
        elif f["coord_keys"]:
            coord = "%s%s" % (",".join(f["coord_keys"]),
                              (" OFF:" + ",".join(sorted(f["offgrid"]))) if f["offgrid"] else " in-domain")
            if f.get("cell_mismatch"):
                coord += " cell-x %s" % ",".join(sorted(f["cell_mismatch"]))
        else:
            coord = "无坐标键"
        print("%-34s %-24s %-10s %-14s %s"
              % (name, str(rec.get("fam"))[:24], rec["role"], str(rec.get("basis"))[:14], coord[:32]))
    print()
    for sev, code, name, why in F:
        print("%s %s %s：%s" % ("✗" if sev == "RED" else "·", code, name, why))
    print()
    nm = [x for x in F if x[1] == "NOMATCH"]
    mu = [x for x in F if x[1] == "MULTI"]
    print("KEYSET_FILES %d（目录） %d（清单） RED %d" % (len(present), len(records), stats["red"]))
    print("KEYSET_NOMATCH %d：%s" % (len(nm), " ".join(x[2] for x in nm) or "无"))
    print("KEYSET_MULTI   %d：%s" % (len(mu), " ".join(x[2] for x in mu) or "无"))
    print("KEYSET_OK %d" % (1 if stats["red"] == 0 else 0))
    return 0 if stats["red"] == 0 else 1


# ---------------------------------------------------------------- 自检

def _selftest():
    """六条负向测试：每条都必须红，而且红的必须是它该红的那种。"""

    def mk(name, ongrid=True, keys=None, off=None, cidout=0):
        keys = set(keys or {"T", "rho"})
        return {"path": name, "name": name, "keys": keys, "rows": 3,
                "coord_keys": [k for k in COORD if k in keys],
                "offgrid": dict(off or {}), "vals": {}, "cellids": [],
                "cellid_out": cidout, "ongrid": ongrid, "nokeys": False}

    def run(records, feats, exists=True, cites=None, patch_mentions=None, extra=()):
        global site_mentions
        orig = site_mentions
        if patch_mentions is not None:
            site_mentions = patch_mentions
        try:
            F, _ = check(records,
                         lambda n: feats[n],
                         lambda n: exists,
                         lambda n: (cites or {}).get(n, []),
                         present_extra=frozenset(extra))
        finally:
            site_mentions = orig
        return F

    cases = []

    # a) phantom：清单里有、树里没有
    rec = {"ghost.csv": dict(role="product", fam="x", basis="config", label=None)}
    cases.append(("a phantom", any(x[1] == "PHANTOM"
                                   for x in run(rec, {"ghost.csv": mk("ghost.csv")}, exists=False))))

    # b) 家族 label 在声明位置找不到
    rec = {"band.csv": dict(role="product", fam="handover sweep", basis="§5.4.2",
                            label="handover sweep")}
    cases.append(("b label-not-found",
                  any(x[1] == "NOMATCH" for x in run(
                      rec, {"band.csv": mk("band.csv", ongrid=False, off={"rho": [0.15]})},
                      patch_mentions=lambda p, n, l: False))))

    # c) 家族写 config 但坐标 off-grid
    rec = {"band.csv": dict(role="product", fam="core 680", basis="config", label=None)}
    cases.append(("c config-basis-offgrid",
                  any(x[1] == "NOMATCH" for x in run(
                      rec, {"band.csv": mk("band.csv", ongrid=False, off={"rho": [0.15]})}))))

    # d) 同 schema 不同家族
    rec = {"a.csv": dict(role="product", fam="fam1", basis="§5.4.2", label="fam1"),
           "b.csv": dict(role="product", fam="fam2", basis="§5.4.2", label="fam2")}
    cases.append(("d same-schema-two-families",
                  any(x[1] == "MULTI" for x in run(
                      rec, {"a.csv": mk("a.csv"), "b.csv": mk("b.csv")},
                      patch_mentions=lambda p, n, l: True))))

    # e) 目录里有、清单里没有
    rec = {"a.csv": dict(role="product", fam="fam1", basis="§5.4.2", label="fam1")}
    F = run(rec, {"a.csv": mk("a.csv")}, patch_mentions=lambda p, n, l: True, extra={"b.csv"})
    cases.append(("e unlisted-file", any(x[1] == "UNLISTED" for x in F)))

    # f) 0 格
    cases.append(("f zero-files", any(x[1] == "ZERO" for x in run({}, {}, exists=False))))

    bad = 0
    for label, ok in cases:
        print("SELFTEST %-26s %s" % (label, "RED-AS-EXPECTED" if ok else "*** NOT RED ***"))
        bad += 0 if ok else 1
    print("SELFTEST_CASES %d  FAIL %d" % (len(cases), bad))
    print("SELFTEST_OK %d" % (1 if bad == 0 else 0))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    sys.exit(main())
