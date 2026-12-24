#!/usr/bin/env python3
"""repo_guard.py — 读 git 的闸必须先确认自己在对的那棵树里。

为什么需要：`claim_matrix_check.py` 的 C08 数的是 **HEAD 上**验收脚本的判据标签。在错的树里它会
打印"标签数 12，正文写 26"——这是一个**看起来像真结论的假结论**，比直接报错危险得多。
文档拦不住下一个人，所以必须是闸。

判据**不是**"这棵树存在 results-freeze-*"：
  · 本地沙盒树也有 `results-freeze-1`（2bfe897）→ 存在性判据直接放行，正是要拦的那棵；
  · 公开 clone 有 0 个 tag → 也会不通过，但那是另一件事（读者根本不该跑这些闸）。

正确判据是断言**某个具体 tag 是 HEAD 的祖先**：

    git merge-base --is-ancestor results-freeze-1.17 HEAD

同时排除沙盒树与公开 clone，且不依赖"tag 数量"。

两个出口必须分开（沿用 `mc_gate_reps_table.py` 的 HEAD_GUARD_DIRTY 范式）：

  ┌ 不在对的树        → REPO_GUARD_WRONG_REPO + exit 2，**不给 OK/FAIL 结论**
  ├ 对的树但工作区脏  → HEAD_GUARD_DIRTY     + exit 2
  └ 正常             → 返回 True，调用方继续判定

冻结推进时只改 NEED_TAG 一处。
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

NEED_TAG = 'results-freeze-1.17'


def _git(args, cwd=HERE):
    return subprocess.run(['git'] + args, cwd=cwd, capture_output=True, text=True)


def _die(code, lines=()):
    print(code)
    for ln in lines:
        print(ln)
    sys.exit(2)


def require(need_tag=NEED_TAG, clean=False):
    """确认 HEAD 是 need_tag 的子孙。

    clean=True 时额外要求工作区干净（读磁盘内容做判定的闸才需要；只读 HEAD blob 的不需要）。
    """
    if _git(['rev-parse', '--show-toplevel']).returncode != 0:
        _die('REPO_GUARD_WRONG_REPO',
             ['  不在 git 工作树内（目录 %s）' % HERE])

    if _git(['rev-parse', '--verify', '--quiet', need_tag + '^{commit}']).returncode != 0:
        _die('REPO_GUARD_WRONG_REPO',
             ['  本树没有 tag %s。公开 clone（远端 tag 总数 0）、沙盒树、打包目录都会走到这里。'
              % need_tag])

    if _git(['merge-base', '--is-ancestor', need_tag, 'HEAD']).returncode != 0:
        head = _git(['rev-parse', '--short', 'HEAD']).stdout.strip()
        _die('REPO_GUARD_WRONG_REPO',
             ['  HEAD(%s) 不是 %s 的子孙——这不是论文树。' % (head or '?', need_tag)])

    if clean:
        st = _git(['status', '--porcelain', '--', '.']).stdout.strip()
        if st:
            _die('HEAD_GUARD_DIRTY',
                 ['  工作区有改动，读磁盘内容的判定不代表 HEAD：',
                  '  ' + st.splitlines()[0][:100]])

    return True


def main():
    """自检：打印判据与当前树的状态，不用来当闸的输出。"""
    top = _git(['rev-parse', '--show-toplevel']).stdout.strip()
    head = _git(['rev-parse', '--short', 'HEAD']).stdout.strip()
    tagsha = _git(['rev-parse', '--short', NEED_TAG + '^{commit}']).stdout.strip()
    anc = _git(['merge-base', '--is-ancestor', NEED_TAG, 'HEAD']).returncode == 0
    print('repo      %s' % top)
    print('HEAD      %s' % head)
    print('need_tag  %s = %s' % (NEED_TAG, tagsha or '(不存在)'))
    print('ancestor  %s' % ('yes' if anc else 'NO'))
    try:
        require()
        print('REPO_GUARD_OK 1')
        return 0
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 2


if __name__ == '__main__':
    sys.exit(main())
