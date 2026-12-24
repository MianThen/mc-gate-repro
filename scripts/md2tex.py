#!/usr/bin/env python3
# md2tex.py — 把 docs/mc_gate_phase2 的 markdown 节文件转成一份 LaTeX 稿
#
# 设计约束（改动前先读）：
#   1. **md 是唯一真源**，.tex 是构建产物，永不手改。改内容只改 md，然后重跑本脚本。
#   2. **保留字面编号**：表用 "Table X.Y"，节用 "5.3" 这类字面号，一律 \section* / \subsection*
#      不启用自动编号。原因：正文有 45 处硬编码表号与 48 处 Proposition/Remark 引用，且表号
#      是两套体系（§5 三级 5.3.1、§6/§7 二级 6.1），LaTeX 自动编号无法同时复现。
#   3. **剥掉三类内部内容**，否则会印进 PDF：
#        - 每节开头的 "> 来源标签：..." 中文批注块
#        - 每节末尾的 "## 交叉引用清单" 整节
#        - 每节末尾的 "## 待办" 整节
#      块引用按**整块**判断（整块含 CJK 才剥），不按单行——中文批注常换行到纯 ASCII 行。
#   4. "§" → "\S"（正文里 §6.7 这类引用）。
#   5. caption 放在 tabular **之前**（Springer 体例），且必须与紧随其后的 "*Table X.Y. ...*" 配对。
#   6. 自检见 check()：tabular 数 == caption 数、引用集与 caption 集互含、环境配平、花括号配平、
#      无残留 markdown 标记。任一条不过就非零退出。
#
# 用法：python3 md2tex.py <md目录> <输出.tex>

import os
import re
import sys
import glob

CJK = re.compile(r'[\u4e00-\u9fff]')
mode_global = 'article'   # 由 main() 设置；check() 需要区分 sn/ article
md_dir_global = '.'       # 同上，check() 里复核 abstract 需要读源文件
HEADINGS = []   # 源文件里出现过的全部标题（规范化后），用于与产物对账

# ---------------------------------------------------------------------------
# 题名、作者、单位（阶段 6 元数据）
#
# 署名用**真名拼音**，不用 GitHub handle：handle 在 Crossref/WoS 里检索不到关联，
# 且见刊后改署名要走勘误流程、多数期刊不接受。`MianThen` 的正确去处是
# Data and code availability 那条（已在 DECLARATIONS.md 里）。
# Springer 名在前姓在后：Zhiliang Tang。
#
# 题名由作者授权执行者选定。择题口径：
#   (1) 必须同时露出**方法**（Monte Carlo evaluation）与**对象域**（strategy selection），
#       否则 CE 编辑会按实证金融文章误读本稿（见 SUBMISSION_COMPLIANCE §3 的保留意见）；
#   (2) 必须承载论文自己的**主张**，而 §1.4 明确说"贡献是那张图，不是分量"，
#       所以题名要给"哪个阈值在哪儿起约束"这件事，而不能只写"两种修正的评估"；
#   (3) 不得声称两个修正本身是新的——§2.2 逐条注明五个构造都不是本稿提出的；
#   (4) 用正文已有的词（threshold / binds / multiple-testing corrections / strategy selection），
#       不新造术语。"Which … where" 就是 §1.4(i) 那张 handover map 的通俗说法。
# ---------------------------------------------------------------------------
# 单行字面量：check_phase6_metadata.py 按 `^TITLE = '...'` 抓常量，拆成多行会让它抓不到
# （2026-12-20 实测：拆行后闸报"找不到常量 TITLE"，而实际是它自己正则不认括号）。
TITLE = 'Which threshold binds where: a Monte Carlo evaluation of two multiplicity corrections for strategy selection'
# 页眉短题（\title[short]{full} 的 short），取冒号前半句。
# 注意（2026-12-20 实测）：本类在**当前配置下不印 running head**——编译出的 PDF 正文页
# 只有页脚页码（第 3 页首行即正文、末行是 "3"），\title 里的 \markboth 没有被渲染。
# 仍保留此常量的两个理由：① 投稿系统会**单独**要一个 running title，值应当一致；
# ② 若换类或编辑要求开页眉，这里已是短题而不是整句。
RUNHEAD = 'Which threshold binds where'
AUTHOR_FIRST = 'Zhiliang'
AUTHOR_LAST = 'Tang'
AFFIL_ORG = 'Northeastern University'
# 学院 → 系（中文里"数学与统计学院"下有"数学系"），按英文惯例系在前、院在后。
AFFIL_DIV = 'Department of Mathematics, School of Mathematics and Statistics'
AFFIL_CITY = 'Shenyang'
AFFIL_STATE = 'Liaoning'
AFFIL_COUNTRY = 'China'
EMAIL = 'thenmian060216@gmail.com'
# ORCID 已按 ISO 7064 mod 11-2 校验通过（check_phase6_metadata.py 会再验一次）。
# 不用 \orcid{}：该宏内部 \includegraphics{Orcidlogo.eps}，而本树没有这个 EPS，
# 用了会编译失败。故以纯文本写进单位行。
ORCID = '0009-0006-7124-7870'

# 需要转义的 LaTeX 特殊字符（在普通文本里）
SPECIALS = {
    '\\': r'\textbackslash{}',
    '&': r'\&',
    '%': r'\%',
    '#': r'\#',
    '_': r'\_',
    '{': r'\{',
    '}': r'\}',
    '~': r'\textasciitilde{}',
    '^': r'\textasciicircum{}',
}

# 普通文本里出现、但应转成数学模式的符号
UNICODE_MATH = {
    '≥': r'$\ge$', '≤': r'$\le$', '≈': r'$\approx$', '≠': r'$\ne$',
    '±': r'$\pm$', '→': r'$\to$', '←': r'$\leftarrow$', '∈': r'$\in$',
    '×': r'$\times$', '·': r'$\cdot$', '∞': r'$\infty$', '≡': r'$\equiv$',
    '≲': r'$\lesssim$', '≳': r'$\gtrsim$', '∼': r'$\sim$', '≤': r'$\le$',
    '−': r'$-$',
    'α': r'$\alpha$', 'β': r'$\beta$', 'γ': r'$\gamma$', 'δ': r'$\delta$',
    'ε': r'$\epsilon$', 'ζ': r'$\zeta$', 'η': r'$\eta$', 'θ': r'$\theta$',
    'κ': r'$\kappa$', 'λ': r'$\lambda$', 'μ': r'$\mu$', 'ν': r'$\nu$',
    'ξ': r'$\xi$', 'π': r'$\pi$', 'ρ': r'$\rho$', 'σ': r'$\sigma$',
    'τ': r'$\tau$', 'φ': r'$\varphi$', 'χ': r'$\chi$', 'ψ': r'$\psi$',
    'ω': r'$\omega$', 'Δ': r'$\Delta$', 'Σ': r'$\Sigma$', 'Φ': r'$\Phi$',
    'Ω': r'$\Omega$', 'Γ': r'$\Gamma$', 'Λ': r'$\Lambda$',
    # 上下箭头：§6.7 的基线表用 ↑/↓ 表示方向。这两个曾**不在本表里**，
    # 于是原样进正文，而 ec-lmr 里没有该字形（2026-12-20 实测 tectonic 报
    # "could not represent character ↓ (0x2193)"），PDF 上是缺字形。
    '↑': r'$\uparrow$', '↓': r'$\downarrow$',
}

DASHES = {'—': '---', '–': '--', '…': r'\ldots{}'}

# 多字符序列必须**先于**单字符映射，否则 'ρ̄' 会被拆成 'ρ' + 组合符
UNICODE_SEQ = [
    ('ρ̄', r'$\bar\rho$'), ('m̄', r'$\bar m$'), ('α*', r'$\alpha^{*}$'),
    ('τ̄', r'$\bar\tau$'), ('δ̄', r'$\bar\delta$'),
]


# 正文里直接书写的 LaTeX 命令（引用是唯一的实际用途）。它们必须原样进产物：
# 否则 inline() 的转义会把反斜杠变成 \textbackslash{}，命令静默消失。
RAW_CMD = re.compile(r'\\(?:cite[pt]?|ref|label)\{[^}]*\}')


def protect(text, store, prefix):
    """把 $...$、`...` 与白名单 LaTeX 命令抽出，换成占位符，避免被转义。"""
    out = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == '\\':
            m = RAW_CMD.match(text, i)
            if m:
                key = '\x00%s%d\x00' % (prefix, len(store))
                store[key] = ('RAW', m.group(0))
                out.append(key)
                i = m.end()
                continue
        if c == '$':
            # 先认 $$...$$：否则 find('$', i+1) 会在 i+1 处命中（即第二个 $），
            # 于是只把 '$$' 这两个字符当作数学保护起来，里面的内容裸奔、被转义成
            # \textbackslash\{\}。2026-12-22 实测 §5.2.1 的键定义就是这么毁的。
            if text.startswith('$$', i):
                j = text.find('$$', i + 2)
                if j > i:
                    key = '\x00%s%d\x00' % (prefix, len(store))
                    store[key] = ('MATH', text[i:j + 2])
                    out.append(key)
                    i = j + 2
                    continue
            j = text.find('$', i + 1)
            if j > i:
                key = '\x00%s%d\x00' % (prefix, len(store))
                store[key] = ('MATH', text[i:j + 1])
                out.append(key)
                i = j + 1
                continue
        if c == '`':
            j = text.find('`', i + 1)
            if j > i:
                key = '\x00%s%d\x00' % (prefix, len(store))
                store[key] = ('CODE', text[i + 1:j])
                out.append(key)
                i = j + 1
                continue
        out.append(c)
        i += 1
    return ''.join(out)


def restore(text, store):
    for key, (kind, val) in store.items():
        if kind in ('MATH', 'RAW'):
            text = text.replace(key, val)
        else:
            esc = ''.join(SPECIALS.get(ch, ch) for ch in val)
            mapped = apply_unicode(esc)
            if any(ord(ch) > 127 for ch in mapped):
                # 仍有非 ASCII：不能进 texttt（pdflatex 会炸），退化为普通文本
                mapped = ''.join(ch for ch in mapped if ord(ch) < 128)
                text = text.replace(key, mapped)
            else:
                text = text.replace(key, r'\texttt{%s}' % mapped)
    return text


def apply_unicode(t):
    for a, b in UNICODE_SEQ:
        t = t.replace(a, b)
    for ch, rep in UNICODE_MATH.items():
        t = t.replace(ch, rep)
    return t


def inline(text, quote_state):
    """行内 markdown → LaTeX。quote_state 是长度 1 的列表，用于跨调用保持引号配对。"""
    store = {}
    t = protect(text, store, 'x')

    # 转义
    for ch, rep in SPECIALS.items():
        t = t.replace(ch, rep)

    # 强调（在转义之后插入命令，避免命令本身被转义）
    t = re.sub(r'\*\*(.+?)\*\*', r'\\textbf{\1}', t)
    t = re.sub(r'(?<!\*)\*([^*\n]+?)\*(?!\*)', r'\\emph{\1}', t)

    # 符号
    for ch, rep in DASHES.items():
        t = t.replace(ch, rep)
    t = apply_unicode(t)
    t = t.replace('§', r'\S')

    # 直引号配对
    out = []
    for ch in t:
        if ch == '"':
            out.append('``' if quote_state[0] == 0 else "''")
            quote_state[0] ^= 1
        else:
            out.append(ch)
    t = ''.join(out)

    return restore(t, store)


def split_row(line):
    """按未转义的 | 切分表格行。"""
    cells = []
    cur = []
    i = 0
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    while i < len(s):
        c = s[i]
        if c == '\\' and i + 1 < len(s) and s[i + 1] == '|':
            cur.append('|')
            i += 2
            continue
        if c == '|':
            cells.append(''.join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(c)
        i += 1
    cells.append(''.join(cur).strip())
    return cells


def colspec(sep_cells):
    spec = []
    for c in sep_cells:
        c = c.strip()
        if c.startswith(':') and c.endswith(':'):
            spec.append('c')
        elif c.endswith(':'):
            spec.append('r')
        else:
            spec.append('l')
    return ''.join(spec)


def is_block_start(line):
    s = line.strip()
    return (s.startswith('#') or s.startswith('|') or s.startswith('>')
            or re.match(r'^-\s', s) or re.match(r'^\d+\.\s', s)
            or s.startswith('*Table ') or s.startswith('$$')
            or re.match(r'^-{3,}$', s))


TRUNC_ERRORS = []


def strip_meta(path, lines):
    """截掉**末尾**的「交叉引用清单」与「待办」整节。

    这里的坑差点吃掉了 12% 的正文：SECTION6_results.md 的 "## 待办" 原本在文件
    第 225/441 行（中段），后面紧跟着 §6.5–6.8。旧实现「首个匹配即 break」把
    待办之后的一切都删了——而那个待办写的正是"6.5/6.6/6.7 待写"。一个写于正文
    之前的清单，变成了删除它自己后面正文的指令。

    现行规则：元数据标题只允许出现在文件末尾 10% 内；否则记录错误（check() 会把
    它升级为 HARD 失败），且**不在该处截断**。
    """
    idxs = [i for i, ln in enumerate(lines)
            if re.match(r'^#{1,3}\s*(交叉引用清单|待办)', ln.strip())]
    if not idxs:
        return lines
    first = min(idxs)
    # 结构性判据（比百分比可靠）：截断点之后只允许列表项、空行、以及其它元数据标题。
    # 只要出现一行正文（段落、表格、内容小标题），就判为"待办在手写正文之前"，拒绝截断。
    # 判别信号是"其后是否还有**非元数据标题**"：正文总是以标题开头，而元数据节
    # 内部只有列表、空行与表格（交叉引用清单本身就是一张表）。§6 那次正是
    # "## 待办 ... ## 6.5"，被这条规则抓住。
    for ln in lines[first:]:
        t = ln.strip()
        if re.match(r'^#{1,3}\s', t) and not re.match(r'^#{1,3}\s*(交叉引用清单|待办)', t):
            TRUNC_ERRORS.append(
                '%s: 元数据标题出现在第 %d/%d 行，其后仍有正文标题（%r）；'
                '若在此截断会丢内容，已拒绝截断'
                % (os.path.basename(path), first + 1, len(lines), t[:50]))
            return lines          # 不予截断，保住正文
    return lines[:first]


def convert_file(path, doc_title):
    lines = strip_meta(path, open(path, encoding='utf-8').read().splitlines())
    blocks = []
    i = 0
    qs = [0]
    while i < len(lines):
        line = lines[i]
        s = line.strip()

        if not s:
            i += 1
            continue

        # 分隔线
        if re.match(r'^-{3,}$', s):
            i += 1
            continue

        # 标题
        m = re.match(r'^(#{1,3})\s+(.*)$', s)
        if m:
            level = len(m.group(1))
            title = m.group(2).strip()
            title = re.sub(r'^§\s*', '', title)
            title = re.sub(r'\s*\(draft[^)]*\)$', '', title, flags=re.I)
            qs[0] = 0
            cmd = {1: 'section', 2: 'subsection', 3: 'subsubsection'}[level]
            HEADINGS.append(inline(title, qs))
            blocks.append(('heading', cmd, inline(title, qs)))
            i += 1
            continue

        # 块引用：整块收集，含 CJK 则剥掉
        if s.startswith('>'):
            buf = []
            while i < len(lines) and lines[i].strip().startswith('>'):
                buf.append(re.sub(r'^>\s?', '', lines[i].strip()))
                i += 1
            joined = ' '.join(buf)
            if CJK.search(joined):
                continue  # 内部批注，丢弃
            # 保护已下沉到 protect()（它现在认得 $$...$$）；此处切分只为**排版**：
            # 把块引用里的显示公式单独包 displaymath，而不是塞回段中。
            if '$$' in joined:
                parts = joined.split('$$')
                if len(parts) % 2 == 1:
                    pieces = []
                    for k, piece in enumerate(parts):
                        if k % 2:
                            pieces.append('\\begin{displaymath}\n%s\n\\end{displaymath}'
                                          % piece.strip())
                        elif piece.strip():
                            pieces.append(inline(piece, qs))
                    blocks.append(('quote', '\n'.join(pieces)))
                    continue
            blocks.append(('quote', inline(joined, qs)))
            continue

        # 显示公式 $$ ... $$（单行或跨行）。\tag 只能在 equation 环境用，故分开处理
        if s.startswith('$$'):
            inner_lines = []
            if s.count('$$') >= 2 and len(s.strip()) > 2:
                inner_lines.append(s.strip()[2:-2].strip())
                i += 1
            else:
                rest = s.strip()[2:]
                if rest:
                    inner_lines.append(rest)
                i += 1
                while i < len(lines):
                    ln = lines[i]
                    if '$$' in ln:
                        head = ln.split('$$')[0]
                        if head.strip():
                            inner_lines.append(head)
                        i += 1
                        break
                    inner_lines.append(ln)
                    i += 1
            inner = '\n'.join(x for x in inner_lines if x.strip())
            blocks.append(('math', inner))
            continue

        # 图（矢量优先）。`![alt](path)` 独占一行；caption 与表同规则，前缀 `*Figure N.`。
        # 前缀里的 N **只用于源内导航与机检**：产物是 \caption{正文}，由 LaTeX 按
        # sn-jnl 的 \figurename 自动印成 "Fig. N"。若把 N 写进 caption 正文会印成
        # "Fig. 1 Figure 1."（表格那边相反：表号是字面量，导言区只对 table 抑制 labelformat）。
        mf = re.match(r'^!\[(.*?)\]\((\S+?)\)\s*$', s)
        if mf:
            alt, fpath = mf.group(1), mf.group(2)
            fig_ln = i + 1
            caption, capno = None, None
            j = i + 1
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip().startswith('*Figure '):
                cbuf = []
                while j < len(lines):
                    cbuf.append(lines[j].strip())
                    if lines[j].strip().endswith('*') and len(''.join(cbuf)) > 1:
                        j += 1
                        break
                    j += 1
                ctext = ' '.join(cbuf).strip()
                if ctext.startswith('*'):
                    ctext = ctext[1:]
                if ctext.endswith('*'):
                    ctext = ctext[:-1]
                mm = re.match(r'Figure\s+(\d+)\.\s*', ctext)
                if mm:
                    capno = int(mm.group(1))
                    ctext = ctext[mm.end():]
                caption = inline(ctext.strip(), qs)
                i = j
            else:
                i += 1
            blocks.append(('figure', fpath, alt, caption, capno, fig_ln))
            continue

        # 表格（可能后跟 caption）
        if s.startswith('|'):
            rows = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                rows.append(split_row(lines[i]))
                i += 1
            if len(rows) < 2:
                print('WARN 表格行数不足，跳过：%s' % path)
                continue
            header, sep, body = rows[0], rows[1], rows[2:]
            # caption：跳过空行后若以 *Table 开头则配对
            caption = None
            j = i
            while j < len(lines) and not lines[j].strip():
                j += 1
            if j < len(lines) and lines[j].strip().startswith('*Table '):
                cbuf = []
                while j < len(lines):
                    cbuf.append(lines[j].strip())
                    if lines[j].strip().endswith('*') and len(''.join(cbuf)) > 1:
                        j += 1
                        break
                    j += 1
                ctext = ' '.join(cbuf)
                ctext = ctext.strip()
                if ctext.startswith('*'):
                    ctext = ctext[1:]
                if ctext.endswith('*'):
                    ctext = ctext[:-1]
                caption = inline(ctext.strip(), qs)
                i = j
            header_c = [inline(c, qs) for c in header]
            body_c = [[inline(c, qs) for c in row] for row in body]
            blocks.append(('table', colspec(sep), header_c, body_c, caption))
            continue

        # 无序列表
        if re.match(r'^-\s', s):
            items = []
            while i < len(lines) and re.match(r'^-\s', lines[i].strip()):
                cur = re.sub(r'^-\s+', '', lines[i].strip())
                i += 1
                # 续行：非空、非新条目、非块起始
                while i < len(lines):
                    nxt = lines[i]
                    if not nxt.strip():
                        break
                    if re.match(r'^-\s', nxt.strip()) or is_block_start(nxt):
                        break
                    cur += ' ' + nxt.strip()
                    i += 1
                items.append(cur)
            blocks.append(('ul', [inline(x, qs) for x in items]))
            continue

        # 有序列表
        if re.match(r'^\d+\.\s', s):
            items = []
            while i < len(lines) and re.match(r'^\d+\.\s', lines[i].strip()):
                cur = re.sub(r'^\d+\.\s+', '', lines[i].strip())
                i += 1
                while i < len(lines):
                    nxt = lines[i]
                    if not nxt.strip():
                        break
                    if re.match(r'^\d+\.\s', nxt.strip()) or is_block_start(nxt):
                        break
                    cur += ' ' + nxt.strip()
                    i += 1
                items.append(cur)
            blocks.append(('ol', [inline(x, qs) for x in items]))
            continue

        # 段落
        para = []
        while i < len(lines) and lines[i].strip() and not is_block_start(lines[i]):
            para.append(lines[i].strip())
            i += 1
        blocks.append(('p', inline(' '.join(para), qs)))

    return blocks


def normalize_dashes(s):
    """最后一道保险：把残留的破折号/省略号换成 LaTeX 形式。

    为什么需要：`inline()` 会把 `$...$` 与 `\text{...}` 里的内容**原样保护**
    （否则数学会被转义弄坏），于是写在数学里的 `199–207` 绕过 DASHES 表直接进正文。
    T1 编码的 `ec-lmr` 没有 U+2013 字形，编译只报 warning、PDF 上是缺字
    （2026-12-20 实测：`could not represent character "–" (0x2013) in font "ec-lmr10"`）。
    在 `\text{}` 里 `--` 正好就是 en dash，所以这一步是安全的。
    """
    return (s.replace('—', '---')
             .replace('–', '--')
             .replace('…', r'\ldots{}'))


def render(blocks):
    out = []
    for b in blocks:
        kind = b[0]
        if kind == 'heading':
            out.append('\\%s*{%s}\n' % (b[1], b[2]))
        elif kind == 'p':
            out.append(b[1] + '\n')
        elif kind == 'math':
            if '\\tag{' in b[1]:
                out.append('\\begin{equation}\n%s\n\\end{equation}\n' % b[1])
            else:
                out.append('\\[\n%s\n\\]\n' % b[1])
        elif kind == 'quote':
            out.append('\\begin{quote}\n%s\n\\end{quote}\n' % b[1])
        elif kind == 'ul':
            out.append('\\begin{itemize}\n')
            for x in b[1]:
                out.append('  \\item %s\n' % x)
            out.append('\\end{itemize}\n')
        elif kind == 'ol':
            out.append('\\begin{enumerate}\n')
            for x in b[1]:
                out.append('  \\item %s\n' % x)
            out.append('\\end{enumerate}\n')
        elif kind == 'figure':
            _, fpath, alt, caption, capno, _ln = b
            out.append('\\begin{figure}[htbp]\n\\centering\n')
            out.append('\\includegraphics[width=\\linewidth]{%s}\n' % fpath)
            if caption:
                out.append('\\caption{%s}\n' % caption)
            out.append('\\end{figure}\n')

        elif kind == 'table':
            _, spec, header, body, caption = b
            out.append('\\begin{table}[htbp]\n\\centering\n')
            if caption:
                out.append('\\caption{%s}\n' % caption)
            else:
                out.append('% WARNING: uncaptioned table\n')
            # 只在超宽时等比缩小、绝不放大：\width 在 tabular 内部是自然宽度，
            # 因此 \ifdim 判定的是"这张表本来有多宽"。早期版本用 tabularx 的 X 列，
            # 但 X 只能断词、断不了行内公式，数学密集的表照样溢出（实测 304pt）。
            # sn-jnl 与 \resizebox 冲突（最小复现：sn-jnl + resizebox + tabular
            # 必报 Missing \endgroup），故在 sn 模式下退回 tabularx 并用 footnotesize
            # 压宽度；article 模式用 resizebox（实测溢出 18 → 10）。
            if mode_global == 'sn':
                out.append('\\footnotesize\n')
                xspec = spec.replace('l', 'X')
                out.append('\\begin{tabularx}{\\textwidth}{%s}\n\\toprule\n' % xspec)
            else:
                out.append('\\small\n')
                out.append('\\resizebox{\\textwidth}{!}{%\n')
                out.append('\\begin{tabular}{%s}\n\\toprule\n' % spec)
            out.append(' & '.join(header) + ' \\\\\n\\midrule\n')
            for row in body:
                out.append(' & '.join(row) + ' \\\\\n')
            out.append('\\bottomrule\n')
            if mode_global == 'sn':
                out.append('\\end{tabularx}\n\\end{table}\n')
            else:
                out.append('\\end{tabular}}\n\\end{table}\n')
    return '\n'.join(out)


def check(tex, blocks):
    """两层检查。
    HARD = 转换器正确性，失败即非零退出；
    SOFT = 稿件完整性（表格缺 caption、表未被正文引用），只报告不阻断——这些是内容待办，
           不是转换错误，混在一起会让"转换成功"和"稿件合格"无法区分。
    """
    hard, soft = [], []
    hard.extend(TRUNC_ERRORS)

    n_blocks = sum(1 for b in blocks if b[0] == 'table')
    n_fig = sum(1 for b in blocks if b[0] == 'figure')
    n_tab = len(re.findall(r'\\begin\{tabular[x]?\}', tex))
    n_inc = len(re.findall(r'\\includegraphics', tex))
    # 表与图**各自独立计数**：表号是字面量（\caption{Table 6.1. ...}），图号由 LaTeX 自动生成
    # （\caption{...} 不含 "Table "），所以"图 caption 数"必须靠差集而不是同一条正则。
    n_cap_tab = len(re.findall(r'\\caption\{Table ', tex))
    n_cap_fig = len(re.findall(r'\\caption\{', tex)) - n_cap_tab
    n_cap = n_cap_tab + n_cap_fig
    if n_tab != n_blocks:
        hard.append('静默丢表：md 解析出 %d 个表块，tex 只有 %d 个 tabular' % (n_blocks, n_tab))
    if n_fig != n_inc:
        hard.append('静默丢图：md 解析出 %d 个图块，tex 只有 %d 个 \\includegraphics' % (n_fig, n_inc))
    if n_fig != n_cap_fig:
        hard.append('图块与图 caption 数不等：%d 个图块 / %d 个图 caption'
                    '（表与图分开计数，不许合并）' % (n_fig, n_cap_fig))
    fignos = [b[4] for b in blocks if b[0] == 'figure']
    if any(x is None for x in fignos):
        hard.append('图 caption 缺 "Figure N." 前缀：%s（源内导航与机检都靠它）'
                    % ', '.join(b[1] for b in blocks if b[0] == 'figure' and b[4] is None))
    elif fignos != list(range(1, len(fignos) + 1)):
        hard.append('图 caption 编号不是 1..%d 且按块序：%s'
                    % (len(fignos), fignos))

    for env in ('table', 'tabular', 'tabularx', 'itemize', 'enumerate', 'quote'):
        nb = len(re.findall(r'\\begin\{%s\}' % env, tex))
        ne = len(re.findall(r'\\end\{%s\}' % env, tex))
        if nb != ne:
            hard.append('环境 %s 不配平：begin=%d end=%d' % (env, nb, ne))

    if tex.count('{') != tex.count('}'):
        hard.append('花括号不配平：{=%d }=%d' % (tex.count('{'), tex.count('}')))

    # 注释行不算正文（preamble 里有中文说明）。**三类残留检查必须在 body_only 上做**：
    # 早前只有 CJK 用了 body_only，`**`/`|`/`#` 用的是全文 tex，
    # 于是 preamble 注释里写一句 "**必须**" 就会把整条构建判红（2026-12-20 实测踩到）。
    body_only = '\n'.join(l for l in tex.splitlines() if not l.lstrip().startswith('%'))

    # 残留 markdown 检查：先剥掉数学环境——显示公式里的 | 是合法的绝对值，
    # 不是表格竖线（曾误报过一次）。
    non_math = re.sub(r'\\begin\{equation\}.*?\\end\{equation\}', '', body_only, flags=re.S)
    non_math = re.sub(r'\\\[.*?\\\]', '', non_math, flags=re.S)
    for pat, name, hay in ((r'\*\*', '**', body_only), (r'^\s*\|', '表格竖线', non_math),
                           (r'^#{1,6}\s', '标题井号', body_only)):
        if re.search(pat, hay, re.M):
            hard.append('残留 markdown 标记：%s' % name)
    # 引用计数：源 md 里写了几条 \cite，产物里就必须有几条（防止命令被转义吞掉）
    n_src_cite = 0
    try:
        for _fn in ['SECTION1_introduction.md', 'SECTION2_positioning.md',
                    'SECTION3_estimators.md', 'SECTION4_design.md',
                    'SECTION5_1_grid.md', 'SECTION5_2_determinism.md',
                    'SECTION5_3_dgp.md', 'SECTION5_4_budget.md',
                    'SECTION5_5_panel_accounting.md', 'SECTION5_6_two_tracks.md',
                    'SECTION6_results.md', 'SECTION7_verification.md',
                    'SECTION8_discussion.md']:
            _p = _os.path.join(md_dir_global, _fn)
            if _os.path.exists(_p):
                n_src_cite += len(RAW_CMD.findall(open(_p, encoding='utf-8').read()))
    except Exception:
        n_src_cite = -1
    if n_src_cite >= 0:
        n_tex_cite = len(re.findall(r'\\(?:cite[pt]?)\{', tex))
        if n_tex_cite != n_src_cite:
            hard.append('引用命令丢失：源 %d 条，产物 %d 条' % (n_src_cite, n_tex_cite))

    m = CJK.search(body_only)
    if m:
        hard.append('残留中文字符（第 %d 行附近）'
                    % (body_only[:m.start()].count('\n') + 1))
    # 非 CJK 的非 ASCII：报 SOFT 而不是 HARD。原因是"能否显示"取决于字体，
    # 而这里面多数是**能显示**的（实测只剩 ó 与 – 两个：前者来自 López de Prado
    # 的姓氏、后者是未经 DASHES 表转换的 en dash，XeTeX 下都能正常排版）。
    # 真正的硬错误靠 UNICODE_MATH 覆盖：字体不支持的字形编译只报 warning，
    # PDF 上却是缺字 —— 2026-12-20 §6.7 基线表的 ↑/↓ 就是这么漏进去的
    # （ec-lmr 无该字形），现已加入 UNICODE_MATH。
    bad_chars = sorted({c for c in body_only if ord(c) > 127 and not CJK.match(c)})
    if bad_chars:
        soft.append('产物含非 ASCII 字符（请确认字体支持）：%s'
                    % ' '.join('%s(U+%04X)' % (c, ord(c)) for c in bad_chars))

    # ---- 标题覆盖：与解析流无关，直接拿源标题对产物 ----
    tex_heads = []
    for ln in tex.splitlines():
        m = re.match(r'^\\(?:sub)*section\*\{(.*)\}$', ln.strip())
        if m:
            tex_heads.append(m.group(1))
    expect = list(HEADINGS)
    if mode_global == 'sn' and expect and expect[0] == 'Abstract':
        expect = expect[1:]      # sn 模式下 abstract 进字段，不作正文标题
    missing = [h for h in expect if h not in tex_heads]
    if missing:
        hard.append('标题覆盖缺失 %d 个：%s' % (len(missing), ' | '.join(missing[:4])))
    if len(tex_heads) != len(expect):
        hard.append('标题数不一致：md %d vs tex %d' % (len(expect), len(tex_heads)))

    # ---- 摘要完整性：abstract/keywords 不进标题对账，必须单独查 ----
    if mode_global == 'sn':
        import os as _os
        try:
            fm, _fm_stats = extract_front_matter(_os.path.join(md_dir_global, 'ABSTRACT.md'))
        except Exception:
            fm = None
        if fm:
            m = re.search(r'\\abstract\{(.*?)\}\n', tex, re.S)
            if not m:
                hard.append('sn 模式缺少 \\abstract{} 字段')
            else:
                n_tex = len(m.group(1).split())
                n_src = len(fm['abstract'].split())
                if abs(n_tex - n_src) > 2:
                    hard.append('abstract 被截断：源 %d 词，tex %d 词' % (n_src, n_tex))
            k = re.search(r'\\keywords\{(.*?)\}\n', tex, re.S)
            if not k:
                hard.append('sn 模式缺少 \\keywords{} 字段')
            elif len(k.group(1).split(';')) < 4:
                hard.append('keywords 少于 4 个（CE 要求 4-6）')
            if '\\pacs[' not in tex:
                hard.append('sn 模式缺少 JEL 分类字段（源里有而产物没有 = 静默丢内容）')

    # ---- SOFT ----
    cap_nums = set(re.findall(r'\\caption\{Table (\d+(?:\.\d+)*)\.', tex))
    from collections import Counter
    cnt = Counter(re.findall(r'Table (\d+(?:\.\d+)*)', tex))
    uncited = sorted(n for n in cap_nums if cnt[n] <= 1)
    if uncited:
        soft.append('%d 张编号表在正文中从未被引用：%s' % (len(uncited), ', '.join(uncited)))
    if n_blocks != n_cap_tab:
        soft.append('%d 个表块没有 caption（%d 个表块 / %d 个表 caption）'
                    % (n_blocks - n_cap_tab, n_blocks, n_cap_tab))

    # ---- 转义泄漏（配额 0）----
    # md2tex 的 inline() 会把正文里的反斜杠转成 \textbackslash{}\{\}。若这段被转义的文本
    # 其实落在数学区里（典型：块引用中的 $$...$$），PDF 上就是一串源码。
    # 合法用途（正文里真要印一个反斜杠）目前为零，故配额 0；将来要放开就在这里写理由与额度。
    leak_lines = [str(tex.count('\n', 0, m.start()) + 1)
                  for m in re.finditer(r'\\textbackslash', tex)]
    if leak_lines:
        hard.append('产物含被转义的 LaTeX 反斜杠（\\textbackslash）：%d 处，tex 行 %s'
                    % (len(leak_lines), ', '.join(leak_lines[:5])))

    # ---- 表首次引用顺序（CE: "cited in text in consecutive numerical order"）----
    # 判据取**首次引用**的先后。caption 自身那处不算引用，故跳过紧跟 \caption{ 之后的匹配。
    # 与"是否被引用"是两个不同的缺口：一张表可以既被引用、又引用得太晚。
    # 2026-12-20 实测的历史状态：12 张未被引用 + 3 处逆序（5.3.4 / 6.3 / 6.1）。
    # 逆序全部由**跨节的向前引用**造成（§5.1 引 Table 6.2、§6.2 引 Table 6.6）；
    # 修法是把这些向前引用降级成"§6.2 的网格表"这类节指针，而不是删掉信息。
    ref_seq = []
    for m2 in re.finditer(r'Table (\d+(?:\.\d+)*)', tex):
        if tex[max(0, m2.start() - 9):m2.start()] == '\\caption{':
            continue
        ref_seq.append(tuple(int(x) for x in m2.group(1).split('.')))
    seen2, first_order = set(), []
    for num in ref_seq:
        if num not in seen2:
            seen2.add(num)
            first_order.append(num)
    inv = [(a, b) for a, b in zip(first_order, first_order[1:]) if b < a]
    if inv:
        soft.append('表首次引用未按编号顺序（%d 处逆序）：%s'
                    % (len(inv),
                       '；'.join('%s 早于 %s'
                                % ('.'.join(map(str, b)), '.'.join(map(str, a)))
                                for a, b in inv[:4])))

    return hard, soft, dict(blocks=n_blocks, tables=n_tab, captions=n_cap,
                            figures=n_fig, fig_captions=n_cap_fig)



def extract_front_matter(abstract_path):
    """从 ABSTRACT.md 抽出 abstract / keywords / JEL。

    **必须按段落解析，不能逐行解析**：ABSTRACT.md 里的 abstract 是一个 17 行的段落，
    逐行取只会拿到第一行（曾在 sn-jnl 版里把 abstract 截成半句话，而所有检查都通过——
    因为摘要不进标题对账、也不进词数对账）。
    """
    txt = open(abstract_path, encoding='utf-8').read()
    lines = strip_meta(abstract_path, txt.splitlines())
    paras, cur = [], []
    for ln in lines:
        if ln.strip():
            cur.append(ln.strip())
        elif cur:
            paras.append(' '.join(cur))
            cur = []
    if cur:
        paras.append(' '.join(cur))

    # 段落**累积**而不是覆盖：旧实现 `got['abstract'] = ...` 在摘要被空行拆成多段时只留最后一段
    # （与 declarations 的"只取首段"同源）。当前 ABSTRACT.md 的摘要是单段 17 行，所以这是**潜伏**
    # 而非生效的缺陷；修法按类做，不按个案打补丁。
    qs = [0]
    bag = {'abstract': [], 'keywords': [], 'jel': []}
    cur = None                      # 当前归属：无标记的段落续到上一个标记块（与 declarations 同规则）
    for para in paras:
        if para.startswith('**Abstract.**'):
            cur = 'abstract'
            bag['abstract'].append(para[len('**Abstract.**'):].strip())
        elif para.startswith('**Keywords.**'):
            cur = 'keywords'
            bag['keywords'].append(para[len('**Keywords.**'):].strip().rstrip('.'))
        elif para.startswith('**JEL'):
            cur = 'jel'
            bag['jel'].append(para.split('**')[-1].strip().rstrip('.'))
        elif para.startswith('**'):
            cur = None              # 别的字段（Title/Author/…），不归这三类
        elif para.strip() in ('---', '***', '___'):
            cur = None              # 分隔线：不是任何字段的续段（曾把 `---` 续到 JEL 尾巴上）
        elif cur == 'abstract':
            bag['abstract'].append(para)   # 续段只对摘要成立；keywords/JEL 按定义是单行
    bag['abstract'] = [inline(x, qs) for x in bag['abstract']]
    got = {'abstract': '\n\n'.join(bag['abstract']),
           'keywords': ' '.join(bag['keywords']),
           'jel': ' '.join(bag['jel'])}
    stats = {'paras': len(paras), 'abstract_paras': len(bag['abstract'])}
    return got, stats


DECL_HEAD = re.compile(r'^\*\*(.+?)\.\*\*\s*(.*)$', re.S)
# 提交前必须消掉的标记。故意写成肉眼与 grep 都认得出的一串，
# 不允许它们以"空白占位符"的形式混过去。
DECL_MARKERS = ('PENDING:', 'REVIEW:')


def extract_declarations(md_dir):
    """从 DECLARATIONS.md 抽出 (标题, 正文) 列表。

    格式约定：每条声明是一个段落，以 `**标题.**` 开头，其后是正文。
    **与 abstract 同样按段落解析，不逐行**——逐行会在换行处切断，而所有检查仍会通过。

    位置约定（CE 刊级页）：整块排在参考文献**之后**，因此本函数的结果不进 body，
    由 main() 单独拼到 \\bibliography 之后。sn-jnl.cls 只提供 \\bmhead（subparagraph 级
    加粗标题），没有强制定位的声明环境，位置完全由拼装点决定。
    """
    p = os.path.join(md_dir, 'DECLARATIONS.md')
    if not os.path.exists(p):
        return []
    txt = open(p, encoding='utf-8').read()
    lines = strip_meta(p, txt.splitlines())
    paras, cur = [], []
    for ln in lines:
        s = ln.strip()
        if not s or s.startswith('#'):
            if cur:
                paras.append(' '.join(cur))
                cur = []
            continue
        cur.append(s)
    if cur:
        paras.append(' '.join(cur))

    # 每条声明的正文 = 该标题所在段落 **加上紧跟其后的所有续段**，直到下一条标题。
    # 旧实现只取"以 **标题.** 开头"的那一个段落，续段被静默丢弃——2026-12-21 实测：
    # Data availability 改成三段后，产物里只剩第一段（§1.2 依赖的预注册指针整段消失，
    # bookmark 之外的检查全绿）。这类丢失与 abstract 截断同源：解析流被截，恒等式两边同截。
    # 标题之前的段落不属于任何声明，收集起来交给 check_declarations 报 HARD，不许静默丢。
    items, stray, qs = [], [], [0]
    for para in paras:
        m = DECL_HEAD.match(para)
        if m:
            items.append([m.group(1).strip(), [m.group(2).strip()]])
        elif items:
            items[-1][1].append(para)
        else:
            stray.append(para)
    stats = {'paras': len(paras),
             'owned': sum(len(bs) for _, bs in items),
             'stray': len(stray)}
    # 逐段 inline 再用空行拼接：续段在 md 里是独立段落，合成一坨会丢掉段间分隔。
    return [(h, '\n\n'.join(inline(x, qs) for x in bs)) for h, bs in items], stray, stats


def render_declarations(items, mode):
    """把声明块渲染成 LaTeX 片段（排在参考文献之后）。"""
    if not items:
        return ''
    out = []
    if mode == 'sn':
        out.append('\n\\bmhead{Statements and Declarations}\n')
        for head, body in items:
            out.append('\n\\bmhead{%s}\n%s\n' % (head, body))
    else:
        # 用 \noindent\textbf 而不是 \section*：标题覆盖检查按 \section*/\subsection* 计数，
        # 而 DECLARATIONS.md 不在 order 列表里、其标题不在 HEADINGS 中，
        # 用 \section* 会凭空多出一个"无源标题"并把标题数对账打红。
        out.append('\n\\noindent\\textbf{Statements and Declarations}\\par\n')
        for head, body in items:
            out.append('\n\\noindent\\textbf{%s.} %s\n' % (head, body))
    return ''.join(out)


def check_extract_identity(items, decl_stats, fm_stats):
    """解析器段数恒等式——挡住"丢段 / 并错 / 孤立"三种静默损失。

    为什么必须单独立一条：`check_declarations` 只对**标题**做守恒（\bmhead 条数 == 源标题数），
    而标题数不变、正文被截或两段被并成一段时，它全绿。2026-12-21 实测到首段被丢（Data
    availability 三段只剩一段），2026-12-21 又查到 abstract 侧同源的覆盖赋值（潜伏未发）。

    等式（源 → 解析 → 产物 三处对齐，任一处不守恒即 HARD）：
        paras == owned + stray        源段数不许凭空少（少 = 丢段或并段）
        owned == 产物段数            解析出的段必须原样出现在产物里（并段会让它变小）
        stray == 0                    不属于任何声明的段不许静默丢弃
    """
    hard = []
    if not decl_stats:
        return hard
    n_out = sum(len(b.split('\n\n')) for _, b in items)
    if decl_stats['stray']:
        hard.append('DECLARATIONS.md 有 %d 个段落不属于任何声明（首标题之前），会被静默丢弃'
                    % decl_stats['stray'])
    if decl_stats['paras'] != decl_stats['owned'] + decl_stats['stray']:
        hard.append('extract 段数不守恒：源 %d 段 != 归属 %d + 无主 %d'
                    % (decl_stats['paras'], decl_stats['owned'], decl_stats['stray']))
    if decl_stats['owned'] != n_out:
        hard.append('声明正文段数被改动：解析出 %d 段，产物 %d 段（并段或丢段）'
                    % (decl_stats['owned'], n_out))
    if fm_stats and fm_stats.get('abstract_paras', 1) > 1:
        hard.append('ABSTRACT.md 的摘要有 %d 段——多段摘要在 sn 的 \\abstract{} 里无处安放，'
                    '必须先合成一段（这是断言而非渲染细节）' % fm_stats['abstract_paras'])
    return hard


def check_declarations(tex, md_dir, items, mode, stray=None):
    """声明块自检：条数守恒 + 每条标题都在产物里 + 未消标记单独报出。

    这里刻意**不**从产物反推条数（那是自指）：基准取源文件解析出的标题清单。
    stray = 出现在第一条声明标题之前的段落（无主段落）。它们不会进入产物，
    因此必须报 HARD 而不是忽略——静默丢弃正是本闸要防的失败模式。
    """
    hard, soft = [], []
    if not items:
        if 'Statements and Declarations' in tex:
            hard.append('declarations: 源里没有 DECLARATIONS.md，产物里却有声明块')
        return hard, soft

    if mode == 'sn':
        if '\\bmhead{Statements and Declarations}' not in tex:
            hard.append('declarations: sn 模式缺少总标题 \\bmhead{Statements and Declarations}')
        for head, _ in items:
            if '\\bmhead{%s}' % head not in tex:
                hard.append('declarations: 产物缺少条目 \\bmhead{%s}' % head)
        n_expect = len(items) + 1
        n_got = tex.count('\\bmhead{')
        if n_got != n_expect:
            hard.append('declarations: \\bmhead 条数 %d != 源 %d（含总标题）' % (n_got, n_expect))
    else:
        if '\\noindent\\textbf{Statements and Declarations}' not in tex:
            hard.append('declarations: article 模式缺少声明块')
        for head, _ in items:
            if '\\textbf{%s.}' % head not in tex:
                hard.append('declarations: 产物缺少条目 %s' % head)

    src = open(os.path.join(md_dir, 'DECLARATIONS.md'), encoding='utf-8').read()
    # 只报 SOFT，不报 HARD：标记出现在产物里是源里还有标记的必然结果，
    # 把它做成 HARD 会让整个构建失败，反而挡住阶段 4/7 的工作。
    # 真正的闸口是独立的 check_declarations.py（DECLARATIONS_OK 0），供阶段 6/8 卡。
    for mk in DECL_MARKERS:
        if mk in src:
            soft.append('declarations: 源里仍有未消标记 %s（阶段 6/8 之前必须替换）' % mk)
    return hard, soft


def affil_latex():
    """单位行：sn-jnl 的 \\orgdiv/\\orgname/\\orgaddress/\\city/\\state/\\country 全是
    pass-through 宏，用它们写能让类文件自己排版；缺院系时省略 \\orgdiv 而不是留空。
    ORCID 以纯文本附在末尾（理由见常量区的注释：\\orcid{} 需要 Orcidlogo.eps）。
    """
    parts = []
    if AFFIL_DIV.strip():
        parts.append('\\orgdiv{%s}' % AFFIL_DIV.strip())
    parts.append('\\orgname{%s}' % AFFIL_ORG)
    parts.append('\\orgaddress{\\city{%s}, \\state{%s}, \\country{%s}}'
                 % (AFFIL_CITY, AFFIL_STATE, AFFIL_COUNTRY))
    line = ', '.join(parts)
    if ORCID.strip() and 'PENDING' not in ORCID:
        # ORCID 用句号另起，不用逗号并进单位串——并进会读成
        # "…Liaoning, China, ORCID 0009-…"，把 ORCID 当成单位的一部分（2026-12-20 实测如此）。
        line += '. ORCID %s' % ORCID.strip()
    return line


def sn_preamble(fm):
    head = (
        '% =====================================================================\n'
        '% GENERATED FILE -- DO NOT EDIT.\n'
        '% Produced by md2tex.py from the markdown sources in this directory.\n'
        '% Edit the .md files and re-run:  python3 md2tex.py <md_dir> <out.tex> sn\n'
        '% =====================================================================\n'
    )
    body = [
        '\\documentclass[pdflatex,sn-mathphys-ay]{sn-jnl}',
        '',
        '\\usepackage{amsmath,amssymb,amsfonts}',
        '\\usepackage{booktabs}',
        '\\usepackage{tabularx}',
        '\\usepackage{adjustbox}',
        '\\usepackage{caption}',
        '\\captionsetup[table]{labelformat=empty}',
        '\\captionsetup[figure]{labelsep=space}',   # Springer: "Fig. 1 Text", not "Fig. 1: Text"
        '\\usepackage{graphicx}',
        '\\usepackage{textcomp}',
        '',
        '\\begin{document}',
        '',
        '\\title[%s]{%s}' % (RUNHEAD, TITLE),
        '\\author*[1]{\\fnm{%s}\\sur{%s}}\\email{%s}'
        % (AUTHOR_FIRST, AUTHOR_LAST, EMAIL),
        '\\affil*[1]{%s}' % affil_latex(),
        '',
        '\\abstract{%s}' % fm['abstract'],
        '',
        '\\keywords{%s}' % fm['keywords'],
        '',
        '\\pacs[JEL Classification]{%s}' % fm['jel'].replace(';', ','),
        '',
        '\\maketitle',
        '',
        '',
    ]
    return head + '\n'.join(body) + '\n'


def selftest_extract():
    """段数恒等式的注入自证：基线绿 + 四种破坏各自红一条。

    为什么要有它：一个检查若无法构造出使它失败的最小改动，它验的就不是它声称的东西。
    这里用的是**真实** extractor（写临时文件 → 跑真函数 → 比对），不另写一份逻辑。
    """
    import tempfile

    BASE_DECL = (
        "# DECLARATIONS\n\n"
        "**Funding.**\nThe author received no financial support.\n\n"
        "A second paragraph of the funding statement.\n\n"
        "**Competing interests.** None declared.\n")
    BASE_ABS = (
        "# Title\n\n**Abstract.**\nOne paragraph of abstract.\n\n"
        "**Keywords.** alpha; beta; gamma; delta\n\n**JEL.** C1; C2\n")

    def run(decl_txt, abs_txt=None):
        d = tempfile.mkdtemp()
        with open(os.path.join(d, 'DECLARATIONS.md'), 'w', encoding='utf-8') as f:
            f.write(decl_txt)
        if abs_txt is not None:
            with open(os.path.join(d, 'ABSTRACT.md'), 'w', encoding='utf-8') as f:
                f.write(abs_txt)
        items, stray, dstats = extract_declarations(d)
        fm_stats = None
        if abs_txt is not None:
            _got, fm_stats = extract_front_matter(os.path.join(d, 'ABSTRACT.md'))
        return items, stray, dstats, check_extract_identity(items, dstats, fm_stats)

    fails, log = [], []

    items, stray, dst, hard = run(BASE_DECL)
    ok = (len(items) == 2 and items[0][1].count('\n\n') == 1 and not hard and not stray)
    log.append(('1 基线（续段累积）', ok, items[0][1][:44] if items else '', hard))

    lost = BASE_DECL.replace("A second paragraph of the funding statement.\n\n", "")
    items2, _, dst2, hard2 = run(lost)
    log.append(('2 源里删掉续段（应仍守恒）', not hard2, '', hard2))

    # 并段注入只能在 checker 层做：若源里本来就并成一段，源→解析→产物三处一致、恒等式确实守恒
    # （那是作者的写法，不是转换器的缺陷）。要测的是"转换器把两段并成一段"：
    # 拿基线的 stats，喂进去一个被合并的 items。
    items0, _, dst0, _ = run(BASE_DECL)
    merged_items = [(items0[0][0], items0[0][1].replace('\n\n', ' '))] + items0[1:]
    hard3 = check_extract_identity(merged_items, dst0, None)
    log.append(('3 转换器并段（应红）', any('段数' in h for h in hard3), '', hard3))

    orphan = "A paragraph before any heading.\n\n" + BASE_DECL
    items4, stray4, dst4, hard4 = run(orphan)
    log.append(('4 孤立段（应红）',
                len(stray4) == 1 and any('不属于任何声明' in h for h in hard4), '', hard4))

    two_para_abs = BASE_ABS.replace(
        "One paragraph of abstract.\n\n**Keywords.**",
        "One paragraph of abstract.\n\nA second abstract paragraph.\n\n**Keywords.**")
    items5, _, dst5, hard5 = run(BASE_DECL, two_para_abs)
    log.append(('5 多段摘要（应红）', any('摘要' in h for h in hard5), '', hard5))

    for name, ok, extra, hard in log:
        print('%-28s %s  %s' % (name, 'OK  ' if ok else 'FAIL', extra))
        for h in hard:
            print('     HARD %s' % h[:110])
    bad = [n for n, ok, _, _ in log if not ok]
    if bad:
        print('EXTRACT_SELFTEST_FAIL 坏例：%s' % ', '.join(bad))
        return 1
    print('EXTRACT_SELFTEST_OK 1')
    return 0


def main():
    if '--selftest-extract' in sys.argv:
        return selftest_extract()
    if len(sys.argv) < 3:
        print('usage: md2tex.py <md_dir> <out.tex> [article|sn]')
        return 2
    md_dir, out_path = sys.argv[1], sys.argv[2]
    mode = sys.argv[3] if len(sys.argv) > 3 else 'article'
    global mode_global, md_dir_global
    mode_global = mode
    md_dir_global = md_dir

    order = ['ABSTRACT.md',
             'SECTION1_introduction.md', 'SECTION2_positioning.md', 'SECTION3_estimators.md',
             'SECTION4_design.md', 'SECTION5_1_grid.md', 'SECTION5_2_determinism.md',
             'SECTION5_3_dgp.md', 'SECTION5_4_budget.md', 'SECTION5_5_panel_accounting.md',
             'SECTION5_6_two_tracks.md', 'SECTION6_results.md', 'SECTION7_verification.md',
             'SECTION8_discussion.md']

    all_blocks = []
    for fn in order:
        p = os.path.join(md_dir, fn)
        if not os.path.exists(p):
            print('MISSING %s' % p)
            return 2
        bl = convert_file(p, fn)
        if fn == 'ABSTRACT.md' and mode == 'sn':
            continue
        all_blocks.extend(bl)

    body = normalize_dashes(render(all_blocks))
    decl_raw, decl_stray, decl_stats = extract_declarations(md_dir)
    decl_items = [(h, normalize_dashes(b)) for h, b in decl_raw]

    fm_stats = None          # article 分支也要用（段数恒等式），先给默认值
    if mode == 'sn':
        fm, fm_stats = extract_front_matter(os.path.join(md_dir, 'ABSTRACT.md'))
        bib = os.path.join(md_dir, 'sn-bibliography.bib')
        tail = ''
        if os.path.exists(bib):
            # sn-jnl 已由类选项 (sn-mathphys-ay) 发过 \bibstyle，
            # 再写 \bibliographystyle 会让 BibTeX 报 "another \bibstyle command"。
            tail = '\n\\bibliography{sn-bibliography}\n'
        # 声明块排在参考文献**之后**（CE 刊级页；Springer 政策页说之前，两页冲突，
        # 已在 SUBMISSION_COMPLIANCE_CE_20261220.md §2 #12 记录取舍）。
        decl = render_declarations(decl_items, 'sn')
        tex = sn_preamble(fm) + body + tail + decl + '\n\\end{document}\n'
        open(out_path, 'w', encoding='utf-8').write(tex)
        hard, soft, stats = check(tex, all_blocks)
        d_hard, d_soft = check_declarations(tex, md_dir, decl_items, 'sn', decl_stray)
        x_hard = check_extract_identity(decl_items, decl_stats, fm_stats)
        hard, soft = hard + d_hard + x_hard, soft + d_soft
        print('wrote %s (sn-jnl)' % out_path)
        print('table_blocks=%d tabular=%d captions=%d'
              % (stats['blocks'], stats['tables'], stats['captions']))
        print('declarations=%d' % len(decl_items))
        if soft:
            print('SOFT:')
            for e in soft:
                print('  - %s' % e)
        if hard:
            print('MD2TEX_CHECK_FAILED')
            for e in hard:
                print('  - %s' % e)
            return 1
        print('MD2TEX_OK 1')
        return 0

    preamble = r"""% =====================================================================
% GENERATED FILE -- DO NOT EDIT.
% Produced by md2tex.py from the markdown sources in this directory.
% Edit the .md files and re-run:  python3 md2tex.py <md_dir> <out.tex>
% =====================================================================
\documentclass[11pt]{article}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{amsmath,amssymb}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{adjustbox}
\usepackage{caption}
\captionsetup[table]{labelformat=empty}   % table numbers are literal, so suppress the label for
% tables only. Figure numbers are the opposite case: the caption carries no number and LaTeX prints
% "Fig. N" from sn-jnl's \figurename. Suppressing globally would leave (Fig. 1) pointing at an
% unnumbered float.
\captionsetup[figure]{labelsep=space}     % Springer style is "Fig. 1 Text", not "Fig. 1: Text".
\usepackage[margin=1in]{geometry}
\usepackage{graphicx}
% 引文：正文有 11 处 \citet/\citep。脚手架**必须**加载 natbib 并用同一个 .bst，
% 否则 \citet 未定义、XeTeX 在第一处引用处硬报错（Undefined control sequence）。
% 2026-12-20 实测：本脚手架在引文插入后（11-18）就已编不过，遗留的 paper_article.pdf
% 是引文之前的产物——属"生成物比源旧"的陈旧副本，已随本轮重新生成而消失。
\usepackage[authoryear]{natbib}
\bibliographystyle{sn-mathphys-ay}
% sn-mathphys-ay.bst 会发 \bibcommenthead，而它只在 sn-jnl.cls 里定义。
% 脚手架用 article 类，必须自己提供一个空实现，否则 \bibliography 处 Undefined control sequence。
\providecommand{\bibcommenthead}{}
% hyperref 暂不加载：tectonic 的 XeTeX 引擎下缺 hxetex.def，且本稿未使用 \ref/\url。
% 最终 sn-jnl 版再按模板要求补回。
\setlength{\parskip}{0.35em}
\setlength{\parindent}{0pt}
\begin{document}
"""
    postamble = '\n\\end{document}\n'
    # 脚手架同样出参考文献表，否则 \citet 只换到 [?]，快速迭代看不出文献表排版问题。
    art_bib = ''
    if os.path.exists(os.path.join(md_dir, 'sn-bibliography.bib')):
        art_bib = '\n\\bibliography{sn-bibliography}\n'
    # 声明块接在参考文献之后（同样的相对次序）。
    tex = (preamble + body + art_bib
           + render_declarations(decl_items, 'article') + postamble)

    open(out_path, 'w', encoding='utf-8').write(tex)

    hard, soft, stats = check(tex, all_blocks)
    d_hard, d_soft = check_declarations(tex, md_dir, decl_items, 'article', decl_stray)
    x_hard = check_extract_identity(decl_items, decl_stats, fm_stats)
    hard, soft = hard + d_hard + x_hard, soft + d_soft
    print('wrote %s' % out_path)
    print('table_blocks=%d tabular=%d captions=%d'
          % (stats['blocks'], stats['tables'], stats['captions']))
    print('declarations=%d' % len(decl_items))
    if soft:
        print('SOFT (稿件完整性，非转换错误):')
        for e in soft:
            print('  - %s' % e)
    if hard:
        print('MD2TEX_CHECK_FAILED')
        for e in hard:
            print('  - %s' % e)
        return 1
    print('MD2TEX_OK 1')
    return 0


def selftest_protect():
    """protect()/inline() 的自证：五条正例 + 一条源码级注入检查。

    为什么必须有：2026-12-22 修了 `$$...$$` 被拆成两个 `$` 的缺陷，**产物逐字节不变**，
    所以没有任何闸因这次修复变红，也没有任何闸会因它被改回去而变红。
    纵深防御要可测，就得有自己的 selftest。
    """
    def conv(src):
        return inline(src, [0])

    cases = [
        ('$$x$$',              r'$$x$$',            '双美元整段保护'),
        (r'$$\frac{a}{b}$$',  r'$$\frac{a}{b}$$', '嵌套花括号完整'),
        ('$x$',                r'$x$',              '行内保护'),
        (r'\cite{k}',         r'\cite{k}',        '白名单命令'),
        (r'cost $5 and $6',    None,                '落单 $ 不得吞后文'),
    ]
    ok = True
    for src, want, why in cases:
        got = conv(src)
        if want is not None:
            if got != want:
                print('PROTECT_SELFTEST_FAIL [%s] %r -> %r（期望 %r）' % (why, src, got, want))
                ok = False
        else:
            if 'textbackslash' in got:
                print('PROTECT_SELFTEST_FAIL [%s] 转义泄漏：%r' % (why, got))
                ok = False
    body = open(__file__, encoding='utf-8').read()
    if "text.startswith('$$', i)" not in body:
        print('PROTECT_SELFTEST_FAIL [注入] 源码里已没有 $$ 分支——有人把它删了')
        ok = False
    print('PROTECT_SELFTEST_OK %d' % (1 if ok else 0))
    return 0 if ok else 1


if __name__ == '__main__':
    if '--selftest-protect' in sys.argv:
        sys.exit(selftest_protect())
    sys.exit(main())
