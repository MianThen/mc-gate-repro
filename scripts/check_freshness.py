#!/usr/bin/env python3
"""check_freshness.py — 产物是否比源旧（"生成物比源旧"这一类问题的闸）。

为什么需要：2026-12-20 实测到一个实例——`paper_article.pdf` 是 11-18 的 49 页件，
而 `paper_article.tex` 已经跟着 md 变过好几轮；更早还有一次是 article 脚手架在引文插入后
**根本编不过**，那份 PDF 于是停在引文之前。两次都不是"算错了"，是**没人看图**。
用眼睛看 PDF 是最不可靠的检查方式，因为它不报错。

两条检查，一条强一条弱：

1. **内容检查（强）**：重跑 `md2tex.py` 到临时文件，与 `paper_snjnl.tex` / `paper_article.tex`
   逐字节比对。这条不依赖时间戳，复制、checkout、rsync 都不会骗过它。
2. **时间戳检查（弱）**：PDF 的 mtime 必须晚于其 .tex 与其全部 md 源。
   PDF 无法廉价重算，所以只能用时间戳；时间戳可以被 `touch` 伪造，故单独看它是不够的。

**容差的出处**（2026-12-23，判据 4）：`EPS = 2.0` 秒。git 把一棵树里所有文件写成同一刻，
checkout 时按 index 顺序写、同一秒内 nanos 更小，于是 `pdf < tex` 在**任何** checkout 上都成立
——那不是"没重建"，是"checkout 的印记"（1.39 / 1.40 / 1.41 三个 tag 全部复现，而 1.41 的
工作树是 FRESHNESS_OK 1，这就是判别式）。可比的分辨率就是"同一秒"，2 秒是给写入顺序留的余量；
真漏重建的间隔是"编辑到构建"的分钟级，照样红。

**低于分辨率时印"没查"，不静默算通过**（判据 5）：当 `|pdf − tex| < EPS` 时另印一行
`FRESHNESS_TS_INDISTINCT … 时间戳判据本次未判定，以内容判据为准`。理由：这条弱判据唯一还能
抓的是"tex 重建了、pdf 忘了编"，而 PDF 文本模式是个固定清单、盖不到任意新句——把"同秒"记成
"通过"，等于让这一格在最终日志里看起来被查过。

**对冻结标签复核**（判据 2：用 HEAD 的工具跑 tag 的内容，不许同源自证）：

    python3 check_freshness.py --tag results-freeze-1.41
    → 临时 worktree 检出该 ref，用 **HEAD 的 md2tex.py** 生成 tex 与 tag 里提交的 tex 比，
      再跑 tag 内容上的 assert_pdf_text / assert_md2tex_soft；输出印
      `md2tex@HEAD <sha> vs <ref>` 让人看见是哪一份工具在跑，末行 FRESHNESS_TAG <ref> 1/0。
      ref 不存在 → `FRESHNESS_TAG <ref> NOCHECK`、rc=2（"没查" ≠ "查了且红"）。

源文件清单是**显式列出**的，不用 `*.md` 通配：本目录里还有 HANDOFF、SUBMISSION_PLAN、
SECTION_MAP、PHASE2_TODO_LEDGER、SUBMISSION_COMPLIANCE 等**不入稿**的文档，
通配会把它们算进"源"，于是每次改台账都会把构建判红。

输出末行 FRESHNESS_OK 1/0（默认模式）或 FRESHNESS_TAG <ref> 1/0/NOCHECK（--tag 模式）。
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REL = os.path.join('cpp_engine', 'docs', 'mc_gate_phase2')
EPS = 2.0

ARTIFACTS = [('paper_snjnl.tex', 'sn'), ('paper_article.tex', 'article')]
PDFS = [('paper_snjnl.pdf', 'paper_snjnl.tex'), ('paper_article.pdf', 'paper_article.tex')]


def source_files(root=None):
    """入稿的源：SECTION*.md + ABSTRACT.md + DECLARATIONS.md + 转换器 + 类/书目文件。"""
    root = root or HERE
    out = [f for f in sorted(os.listdir(root))
           if f.startswith('SECTION') and f.endswith('.md')]
    for extra in ('ABSTRACT.md', 'DECLARATIONS.md', 'md2tex.py',
                  'sn-bibliography.bib', 'sn-jnl.cls', 'sn-mathphys-ay.bst'):
        if os.path.exists(os.path.join(root, extra)):
            out.append(extra)
    return out


def check_dir(root, md2tex_dir=None):
    """md2tex_dir=None 用 root 自带的转换器；--tag 模式传 HEAD 的目录（判据 2）。"""
    md2tex_dir = md2tex_dir or root
    hard, warn = [], []
    srcs = source_files(root)
    if not srcs:
        print('HARD 找不到任何源文件')
        return 1
    newest = max(os.path.getmtime(os.path.join(root, f)) for f in srcs)
    newest_f = max(srcs, key=lambda f: os.path.getmtime(os.path.join(root, f)))

    # ---- 1. 内容检查 ----
    for fn, mode in ARTIFACTS:
        p = os.path.join(root, fn)
        if not os.path.exists(p):
            hard.append('缺少产物 %s' % fn)
            continue
        with tempfile.TemporaryDirectory() as td:
            tmp = os.path.join(td, fn)
            cmd = [sys.executable, os.path.join(md2tex_dir, 'md2tex.py'), root, tmp]
            if mode == 'sn':
                cmd.append('sn')
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                hard.append('重跑 md2tex 失败（%s）：%s'
                            % (fn, (r.stdout or r.stderr).strip().splitlines()[-1:]))
                continue
            a = open(p, 'rb').read()
            b = open(tmp, 'rb').read()
        if a != b:
            hard.append('%s 与当前 md 源不一致：重跑会得到不同内容（产物已过期）' % fn)

    # ---- 2. 时间戳检查（弱；低于分辨率印"没查"）----
    for pdf, tex in PDFS:
        pp, tp = os.path.join(root, pdf), os.path.join(root, tex)
        if not os.path.exists(pp):
            hard.append('缺少 %s' % pdf)
            continue
        m_pdf = os.path.getmtime(pp)
        m_tex = os.path.getmtime(tp) if os.path.exists(tp) else None
        if m_tex is not None and abs(m_pdf - m_tex) < EPS:
            print('FRESHNESS_TS_INDISTINCT %s pdf=%.0f tex=%.0f → 时间戳判据本次未判定'
                  '（同一秒，低于分辨率），以内容判据为准' % (pdf, m_pdf, m_tex))
        elif m_tex is not None and m_pdf + EPS < m_tex:
            hard.append('%s 比 %s 旧（PDF %.0f < TEX %.0f）' % (pdf, tex, m_pdf, m_tex))
        if m_pdf < newest:
            gone = (newest - m_pdf) / 3600.0
            warn.append('%s 比最新源 %s 旧 %.2f 小时' % (pdf, newest_f, gone))

    for w in warn:
        print('WARN', w)
    for h in hard:
        print('HARD', h)
    return 0 if not hard else 1


def repo_root():
    d = HERE
    while d != os.path.dirname(d):
        if os.path.exists(os.path.join(d, '.git')):
            return d
        d = os.path.dirname(d)
    return None


def check_tag(ref):
    """内容判据复核一个冻结标签：HEAD 的工具 + tag 的内容（判据 2）。"""
    repo = repo_root()
    if not repo:
        print('HARD --tag 需要 git 树（找不到 .git）')
        print('FRESHNESS_TAG %s NOCHECK（没查，不是红）' % ref)
        return 2
    head = subprocess.run(['git', '-C', repo, 'rev-parse', '--short', 'HEAD'],
                          capture_output=True, text=True)
    head_sha = (head.stdout or '').strip() or '?'
    with tempfile.TemporaryDirectory() as td:
        wt = os.path.join(td, 'wt')
        r = subprocess.run(['git', '-C', repo, 'worktree', 'add', '--detach', wt, ref],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print('HARD ref 不存在或 worktree 建不起来：%s' % (r.stderr or r.stdout).strip())
            print('FRESHNESS_TAG %s NOCHECK（没查，不是红）' % ref)
            return 2
        try:
            sha = subprocess.run(['git', '-C', wt, 'rev-parse', '--short', 'HEAD'],
                                 capture_output=True, text=True).stdout.strip()
            print('md2tex@HEAD %s vs %s（%s）' % (head_sha, ref, sha))
            root = os.path.join(wt, REL)
            rc = check_dir(root, md2tex_dir=HERE)
            for gate in ('assert_pdf_text.py', 'assert_md2tex_soft.py'):
                p = os.path.join(root, gate)
                if not os.path.exists(p):
                    continue
                g = subprocess.run([sys.executable, p], capture_output=True, text=True, cwd=root)
                print(g.stdout.strip().splitlines()[-1] if g.stdout.strip() else g.stderr.strip())
                if g.returncode != 0:
                    rc = 1
        finally:
            subprocess.run(['git', '-C', repo, 'worktree', 'remove', '--force', wt],
                           capture_output=True, text=True)
    print('FRESHNESS_TAG %s %d' % (ref, 1 if rc == 0 else 0))
    return rc


def main(argv):
    if '--tag' in argv:
        i = argv.index('--tag')
        if i + 1 >= len(argv):
            print('HARD --tag 缺 ref')
            print('FRESHNESS_TAG ? NOCHECK（没查，不是红）')
            return 2
        return check_tag(argv[i + 1])
    rc = check_dir(HERE)
    print('FRESHNESS_OK %d' % (1 if rc == 0 else 0))
    return rc


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
