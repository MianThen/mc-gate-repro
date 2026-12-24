#!/usr/bin/env python3
"""AC-44：已撤回／已退役常数的语境护栏（负向对照式）。

撤回不是删除——正文需要保留这些数字以便复算与追溯。故判据不是"零出现"，
而是"每次出现都必须处在一个明确的语境里"。两条规则：

  R1  1.2528  —— 拟合值被误当作解析值 sqrt(pi/2)=1.2533141 的产物。
      所在**句子**必须含撤回标记（撤回/勘误/withdrawn/...）。

  R2  251.7   —— 退役的限值 chi2_0.99(202)。它必须出现在"两把尺子对照"的
      论证句里，故所在句子必须**同时**含 `(202)` 与该值，且含退役标记
      （retired/superseded/撤回/...）；并且**不得**出现在表格行中——表格行
      会被下游当作限值清单或操作性陈述引用。

判据按**句子**而非行：markdown 会在句中硬换行，行级判据会误报。
"操作性陈述"一条无法机检，由 §7 的评审清单承担。

用法：python3 tools/mc_gate_constant_guard.py [根目录]
"""
import os
import re
import sys

RETRACT = ("撤回", "勘误", "已停用", "旧记", "withdrawn", "withdraw",
           "retract", "superseded", "retired", "作废")
# scope: "paper" = 只查论文正文文件；"all" = 全文树
RULES = {
    "1.2528": {"need_all": [], "forbid_table": False, "scope": "all"},
    "251.7": {"need_all": ["(202)"], "forbid_table": True, "scope": "paper"},
}
PAPER_GLOB = ("SECTION",)   # 论文正文文件名前缀
EXTS = (".py", ".md", ".tex", ".txt")
SENT_SPLIT = re.compile(r"(?<=[.!?。；;])\s+")


def sentences(text):
    """按段落先合并软换行，再切句；返回 (句文本, 起止偏移)。"""
    out = []
    pos = 0
    for para in text.split("\n\n"):
        flat = re.sub(r"\s*\n\s*", " ", para)
        start = pos
        for s in SENT_SPLIT.split(flat):
            out.append((s, start))
            start += len(s) + 1
        pos += len(para) + 2
    return out


def check_line(line, needle, rule):
    """表格行一律禁止（R2）。"""
    if rule["forbid_table"] and line.lstrip().startswith("|"):
        return False, "表格行（禁止作限值/操作性引用）"
    return True, ""


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    hits = ok = 0
    fails = []
    for dirpath, _d, filenames in os.walk(root):
        if "/.git" in dirpath or "/build" in dirpath:
            continue
        for fn in sorted(filenames):
            if not fn.endswith(EXTS) or fn == os.path.basename(__file__) \
               or fn.startswith("guard_") or fn == "mc_gate_constant_guard.py":
                continue
            path = os.path.join(dirpath, fn)
            try:
                text = open(path, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            rel = os.path.relpath(path, root)
            lines = text.splitlines()
            sents = sentences(text)
            is_paper = fn.startswith(PAPER_GLOB)
            for needle, rule in RULES.items():
                if needle not in text:
                    continue
                if rule.get("scope") == "paper" and not is_paper:
                    continue   # 历史报告允许保留旧数，不追溯
                for idx, line in enumerate(lines, 1):
                    if needle not in line:
                        continue
                    hits += 1
                    good, why = check_line(line, needle, rule)
                    if good:
                        # 找到该行所属句子
                        owner = None
                        for s, _off in sents:
                            if needle in s and line.strip()[:40] in s:
                                owner = s
                                break
                        if owner is None:
                            owner = next((s for s, _ in sents if needle in s), line)
                        if not any(t in owner for t in RETRACT):
                            good, why = False, "所在句子无撤回标记"
                        elif not all(t in owner for t in rule["need_all"]):
                            good, why = False, "所在句子缺 " + ",".join(rule["need_all"])
                    if good:
                        ok += 1
                        print("GUARD_OK   %s:%d  %s（语境合规）" % (rel, idx, needle))
                    else:
                        fails.append((rel, idx, needle, why))
                        print("GUARD_BARE %s:%d  %s  -> %s | %s"
                              % (rel, idx, needle, why, line.strip()[:70]))
    for rel, idx, needle, why in fails:
        print("GUARD_FAIL %s:%d %s %s" % (rel, idx, needle, why))
    print("CONST_GUARD hits=%d contextual=%d bare=%d" % (hits, ok, hits - ok))
    print("CONST_GUARD_OK %d" % (1 if hits == ok else 0))
    return 0 if hits == ok else 1


if __name__ == "__main__":
    sys.exit(main())
