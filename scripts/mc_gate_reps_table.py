#!/usr/bin/env python3
"""mc_gate_reps_table.py — 从 config 生成 §4.4/§5.4 的复现数表。

规则：正文的预算表必须由本脚本产出，不得手填。
手填的数字是对 config 的"声明"，生成出来的才是对 config 的"事实"。

用法：
    python3 tools/mc_gate_reps_table.py                 # 块×reps 明细
    python3 tools/mc_gate_reps_table.py --totals        # 只出三档汇总
    python3 tools/mc_gate_reps_table.py --check 421 214 45   # 断言三档格数

输出末行 REPS_TABLE_OK 1/0，便于机检。

**两个必须知道的坑（2026-12-20 阶段 1 基线核对时发现）**

1. 脚本原在 `cpp_engine/tools/`，迁到 `cpp_engine/docs/mc_gate_phase2/` 后
   写死的 `../configs/...` 指到不存在的 `cpp_engine/docs/configs/`，直接 FileNotFoundError。
   现改为向上逐级搜索，可用环境变量 `MC_GATE_CONFIG` 覆盖。
2. **不带 `--check` 时恒退出 OK**，什么也没断言；而工作树里的 config 可能脏。
   对 HEAD 版做断言要显式指配置：
       git show HEAD:cpp_engine/configs/mc/mc_gate_core_v1.json > /tmp/cfg_head.json
       MC_GATE_CONFIG=/tmp/cfg_head.json python3 mc_gate_reps_table.py --check 421 214 45
   输出首两行 `CONFIG` / `CONFIG_SHA256` 记录本次实际读到的配置。
"""
import json
import os
import sys
from collections import Counter, defaultdict

REL_CONFIG = os.path.join("configs", "mc", "mc_gate_core_v1.json")


def _find_config():
    """向上逐级找 configs/mc/mc_gate_core_v1.json。

    历史：本脚本原在 `cpp_engine/tools/`，`..` 正好是 `cpp_engine/`；
    迁到 `cpp_engine/docs/mc_gate_phase2/` 后 `..` 变成 `cpp_engine/docs/`，
    路径静默失效（Phase 1 基线核对时发现）。改为向上搜索，避免再次随位置漂移。
    """
    env = os.environ.get("MC_GATE_CONFIG")
    if env:
        return env
    d = os.path.dirname(os.path.abspath(__file__))
    while True:
        cand = os.path.join(d, REL_CONFIG)
        if os.path.exists(cand):
            return cand
        parent = os.path.dirname(d)
        if parent == d:
            return os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", REL_CONFIG)
        d = parent


CONFIG = _find_config()


def load_cells():
    with open(CONFIG, encoding="utf-8") as f:
        d = json.load(f)
    return d["cells"] if isinstance(d, dict) and "cells" in d else d


def _config_at_head():
    """本次读到的 config 是否等于 HEAD 版（0=不一致/无法判定）。"""
    import hashlib
    import subprocess
    try:
        with open(CONFIG, "rb") as f:
            got = hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return 0
    cfg_dir = os.path.dirname(os.path.abspath(CONFIG))
    try:
        root = subprocess.run(["git", "-C", cfg_dir, "rev-parse", "--show-toplevel"],
                              capture_output=True, text=True)
        if root.returncode != 0:
            return -1                    # 不是 git 树，无法判定（打印 SKIP）
        rel = os.path.relpath(os.path.abspath(CONFIG), root.stdout.strip())
        blob = subprocess.run(["git", "-C", root.stdout.strip(), "show", "HEAD:" + rel.replace(os.sep, "/")],
                              capture_output=True)
        if blob.returncode != 0:
            return 0
        return 1 if hashlib.sha256(blob.stdout).hexdigest() == got else 0
    except OSError:
        return -1


def config_fingerprint():
    """打印本次实际读到的 config 路径与 sha256。

    为什么要打印：权威树的工作树里 `mc_gate_core_v1.json` 可能处于**脏状态**
    （2026-12-20 实测：HEAD 版 680 格 = 421/214/45，工作树版 278 格 = 101/150/27）。
    不带指纹的运行会静默读错配置，且默认调用不带 `--check` 时恒为 OK——
    那就成了"检查通过但什么也没检查"。打印指纹让"读的是哪份"变成可见事实。
    """
    import hashlib
    try:
        with open(CONFIG, "rb") as f:
            h = hashlib.sha256(f.read()).hexdigest()
        return CONFIG, h
    except OSError as e:
        return CONFIG, "sha256 unavailable (%s)" % e


def main():
    path, sha = config_fingerprint()
    print("CONFIG %s" % path)
    print("CONFIG_SHA256 %s" % sha)
    at_head = _config_at_head()
    print("CONFIG_AT_HEAD %d" % at_head)
    if at_head == 0 and "--check" in sys.argv:
        # 读到的 config 不是 HEAD 版：判据仍可算，但它算的不是正文那套网格。
        # 2026-12-20 实测：主树磁盘上的 mc_gate_core_v1.json 曾为 278 格，HEAD 为 680 格。
        print("HEAD_GUARD_DIRTY 本次读到的 config 与 HEAD 不一致，--check 的结论不代表 HEAD：")
        print("  git -C <主树> worktree add --detach /tmp/mcgate_head <基线 SHA>")
        print("  MC_GATE_CONFIG=/tmp/mcgate_head/cpp_engine/configs/mc/mc_gate_core_v1.json \\")
        print("    python3 mc_gate_reps_table.py --check 421 214 45")
        return 2
    cells = load_cells()
    by_block = defaultdict(Counter)
    for c in cells:
        by_block[c["block"]][c["reps"]] += 1

    reps_totals = Counter(c["reps"] for c in cells)

    if "--totals" in sys.argv:
        for r in sorted(reps_totals):
            print("REPS %-6d cells=%d" % (r, reps_totals[r]))
    else:
        print("%-5s %-6s %s" % ("block", "cells", "reps"))
        for b in sorted(by_block, key=lambda b: -sum(by_block[b].values())):
            n = sum(by_block[b].values())
            detail = ", ".join("%d x %d" % (v, k) for k, v in sorted(by_block[b].items(), reverse=True))
            print("%-5s %-6d %s" % (b, n, detail))
        print()
        print("TOTAL cells=%d" % len(cells))
        for r in sorted(reps_totals):
            print("  reps=%-6d cells=%d" % (r, reps_totals[r]))

    ok = True
    if "--check" in sys.argv:
        i = sys.argv.index("--check")
        want = [int(x) for x in sys.argv[i + 1:i + 4]]
        got = [reps_totals.get(r, 0) for r in (1000, 2000, 8000)]
        ok = got == want
        if not ok:
            print("CHECK_FAIL want=%s got=%s" % (want, got))
        else:
            print("CHECK_OK %s" % got)

    print("REPS_TABLE_OK %d" % (1 if ok else 0))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
