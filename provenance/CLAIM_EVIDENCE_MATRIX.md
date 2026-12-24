# Excerpt — CLAIM_EVIDENCE_MATRIX.md

Quoted declaration sites from the manuscript (frozen tag results-freeze-1.53).
The package does not ship the manuscript text; these excerpts exist so that the
provenance checks can resolve `basis` declarations without it.

---

| ID | 主张（原句锚点） | 数字 | 口径 | 来源（文件:行） | 复算 | 状态 |
|---|---|---|---|---|---|---|
| C01 | 单次选择 ⇒ 两轨只是两个**阈值构造**；step-up 一阶阈值 = $q/T$ ≡ Bonferroni ≡ Storey($\hat\pi_0{=}1$) | $\tau_{bh}\equiv\tau_{bonf}$，差 0.0000（T=4/20/100） | `derived` | `SECTION1_introduction.md:65-70`；`ABSTRACT.md:20-22`；`SECTION3_estimators.md` §3.4；`p3_thresholds.csv` 列 `tau_bh`/`tau_bonf` | `claim_matrix_check.py C01`：逐行断言 $\lvert\tau_{bh}-\tau_{bonf}\rvert<5\times10^{-5}$ | `OK` |
| C02 | **恰一轨绑定**，交接点是闭式曲线 $\rho^*(T)$ | $\rho^*$ = 0.7847 / 0.4851 / 0.2520（T=4/20/100，N=266，取 `mbar_crossing` 列） | `derived` | `SECTION1_introduction.md:50-53`；`SECTION6_results.md` §6.2；`rho_star.csv:2-4,6-8,10-12` | `p1_handoff.py` 生成；检查断言 N=266 行三值与上表差 <2e-4 | `OK` |
| C03 | $\rho^*$ 对面板长度不变：正文记 **"moves by at most 0.0034"**（实测最大，N=126→520；旧句 "better than 0.003" 已于 P2 删除） | 实测 $\lvert\Delta\rho^*\rvert$ = **0.0033 / 0.0031 / 0.0021**（m̄ 口径；design 口径 0.0034 / 0.0031 / 0.0021），T=4/20/100 | `measured` | 正文 `SECTION1_introduction.md:83-84`、`SECTION6_results.md:23` 与 `SECTION6_results.md:49-50`；来源 `rho_star.csv` 全表 | 检查从 `rho_star.csv` 重算三行首末差，**并断言正文写 0.0034 / <0.0035 且旧句已删**（双向绑定：改回旧值即红） | `OK` |
| C04 | $q^*(T)$ 同为闭式、随 $T$ 下降 | $q^*$ = 0.7925 / 0.7466 / 0.7215（ρ=0，T=4/20/100） | `derived` | `SECTION1_introduction.md:81-83`；`q_star.csv:2,9,16` | 检查断言 ρ=0 行随 T 单调下降且首值 = 0.7925 | `OK` |
| C05 | $\widehat t_{\mathrm{eff}}\lesssim 1.2533\sqrt N$，常数是**解析**$\sqrt{\pi/2}$ 而非拟合 | $1.2533\sqrt{266}=20.4409$；实测地板 $1/0.04892=20.4415$（+0.003%） | `derived` | `SECTION1_introduction.md:90`；`SECTION6_results.md:226`；`band.csv`（m=0.04892）；`PAPER_NUMBERS.md` A5/A6 | 检查断言 $\sqrt{\pi/2}=1.25331$ 且与 `band.csv` 地板一致到 1e-3 相对 | `OK` |
| C06 | 给定 $\bar\rho$ 存在有限 $T_b$；在实测相关水平下 $T_b\le 10.2$（取**未截断**的 m̄=0.6077；P2 前的 0.61/10.1 已改） | 表 6.5 各行 67.3 / 18.4 / **10.2（0.6077 行，根 10.19）** / 6.3 / 2.1 | `derived` | `SECTION6_results.md:230-253`（表 6.5）、`SECTION6_results.md:232`；`SECTION1_introduction.md:93-97` | 检查二分复现五行根，**并断言表行改用 0.6077/1.65/≤10.2、正文无 `T_b\le10.1`**（改回旧值即红） | `OK` |
| C07 | 分歧最小处 = 错误最多处：**63 倍 / 3.2 倍** | div(Full,Fdr) 22.10%→0.35%（63.1×）；FPR 0.9125%→2.90%（3.18×） | `measured` | `SECTION1_introduction.md:100-102`；`SECTION6_results.md:196-205`（表 6.4）；`table2_projection.csv` 行 (4,0.353)/(4,0.785) | 检查从 CSV 取两行重算两比值；**63×/3.2× 另由 `arith_check.py` 的 ARITH-ratio 核定**（1768/28=63.14→63；232/73=3.18→3.2） | `OK` |
| C08 | 每条执行中的检查都有已演示的失败注入：**26 of 26** | `COVERAGE 26/26` | `consistency` | `SECTION1_introduction.md:114-115`；`SECTION7_verification.md:197`；`tools/run_mc_gate_acceptance.sh`（26 个 `ok` 标签）+ `tools/mc_gate_negctrl_audit.py` | 检查用 `git show HEAD:cpp_engine/tools/run_mc_gate_acceptance.sh` 数标签；**必须在干净 HEAD worktree 跑审计**，见 D3 | `OK` |
| C09 | 45 条声明判据中 33 条有机器可检落点，余 12 条逐条列出 | 45 行 / landing=33 / 无落点=12（4 未接线 + 3 超范围 + 1 部分 + 2 一次性网格 + 2 静态检查） | `consistency` | `SECTION1_introduction.md:115-116`；`SECTION7_verification.md:198-205`；`coverage_ac.csv`（45 行） | 检查直接计数 CSV：45/33/12 与五类分解 4+3+1+2+2 | `OK` |
| C10 | 真实族 = 四臂 × **266 期**、零跳步 | `rebalance_periods=266`，`skipped_steps=0` | `measured` | `SECTION8_discussion.md:13`、`SECTION8_discussion.md:92`；`docs/phase4ab/formal_oos_report_20260912.json` | 检查读 JSON 断言 `rebalance_periods==266` 且 `skipped_steps==0` | `OK` |
| C11 | 真实矩下的 FPR 是**区间** 1.2–1.7%，不是单点 | L=8 1.717%±0.168；L=12 **1.167%**±0.139（主值）；L=1 1.900%（负向对照） | `measured` | `SECTION8_discussion.md:18`；`P4_2_results.md` §2 | `arith_check.py`：三值均为整数计数之商（103/6000、**记录批自己写着 70/6000**、57/3000），容差按印刷小数位；产出脚本 `run_fpr_power()` 仍未被 `main()` 调用（D4 判 e′：不重跑、不改数） | `ARITH-k` |
| C12 | 峰位**不可定位**，$\alpha^*=0.451$ 落在平台上，判 `BOUNDARY` | argmax L=12→0.40（2.500%）、L=8→0.50（2.725%）；平台 α∈[0.3,0.75] 内最大对比 1.35σ | `BOUNDARY` | `SECTION8_discussion.md:19,24-32`；`P4_3_results.md:21,32,55,57` | `p4_3_shrinkage.py` 的 `main()` 可跑（4000 reps × 10 α × 2 L）；本检查不重跑 | `RECORD-ONLY` |
| C13 | $\delta$ 在真实持续性下**不可检出**，只作上界 | 实测偏倚 −1.15% / +0.51% / −1.39%（SE≈0.63%，合 **±1.4% 以内**）vs $\delta=9.5\%$ | `measured` | `SECTION8_discussion.md:20,34-39`；`P4_2_results.md` §4 | 同 C11 的死代码问题 | `RECORD-ONLY` |
| C14 | 族变大两条路方向相反之第一条：$T\uparrow$ **稀释** $\bar m$ | `m̄` 0.6077→0.0662（解析 0.0658）；$\widehat t_{\rm eff}$ 1.417→13.302；$\tau_{\rm full}$ 1.0807→1.7076；FPR 1.250%→0.417% | `measured` | `SECTION8_discussion.md:50,55-60`；`P4_4_results.md:22,25` | `p4_4_blocks.py <json> 1200` 可达（CLI 有 reps 参数）；本检查不重跑 | `RECORD-ONLY` |
| C15 | 第二条：$K\uparrow$ **并集放大** | K=10 时 FPR 16.33%（独立模型 16.31%，联集界 17.64%） | `measured` | `SECTION8_discussion.md:51`；`SECTION6_results.md:320`；`h6_perds_0303ff1.log` | 记录批 + 日志；H6 驱动不在本章程树内 | `RECORD-ONLY` |
| C16 | 两通道**不是相消**：门槛通道压倒宽度通道 | 实际 0.417% / 门槛钉 T=4 → **26.333%** / 只取 4 臂 → **0.000%** | `measured` | `SECTION8_discussion.md:64-76`；`P4_4_results.md:43-45` | `arith_check.py`：15/1200、316/1200、0/1200（`p4_4.log` 记 reps=1200）；`p4_4_blocks.py` 同一次运行打印三列 | `ARITH-k` |
| C17 | 四臂实现 SR 与三阈值判决：全部拒绝，最宽松者也是观测值的 2 倍 | SR +0.4834/−0.5452/−0.6009/−0.0058；$\tau_{bh}(4)=0.9757$、$\tau_{BY}(4)=1.0935$、$\tau_{\rm full}=1.0807$；低 50.5% / 55.8% / 55.3% | `derived`+`measured` | `SECTION8_discussion.md:109-116`；`formal_oos_report_20260912.json`；`p3_thresholds.csv` 行 T=4/ρ=0.6077 | 检查从 JSON 重算四臂 $\sqrt\kappa\,\bar r/s$ 与 $\bar m$，并从解析式重算三阈值与三个"低于"百分比 | `OK` |
| C18 | 功效曲线三点，`S=0.4834` 那点**未执行** | S=0.6/1.2/1.8 → 11.6% / 62.3% / 96.0%（各 4000 reps） | `measured` | `SECTION8_discussion.md:128-136`；`P4_2_results.md` §3；`SECTION4_design.md:116`（标 not run） | `arith_check.py`：464/4000、2492/4000、3840/4000（1 位小数下唯一性不可证，已注明）；S=0.4834 仍无 artefact，正文只给上界 | `ARITH-k` |
| C19 | 与最保守的秩轨（BY）对比：族大时松 11.7%，真实臂数下只松 1.17% | 1.4323 vs 1.6229（11.75%）；1.0807 vs 1.0935（1.17%） | `derived` | `SECTION8_discussion.md:163-171`；`p3_thresholds.csv` | 检查从 CSV 取两行并重算两个百分比 | `OK` |
| C20 | 高斯 copula 路径比块自助**更保守**，故"低于名义"a fortiori 成立 | 高斯 1.900%±0.176 vs 块自助 1.275% / 1.450% | `measured` | `SECTION8_discussion.md:191-193`；`P4_3_results.md:139-140` | 记录批；同 C12 的复算门槛 | `RECORD-ONLY` |
| C21 | 观测效应量处的检出概率：正文统一为**上界 <11.6%**（P2 后 §1.5、§8.3、§5.4.3 同口径；旧 "about 6%" 与 "interpolation" 已删） | **< 11.6%**（由 S=0.6 的实测点 11.6% + 检测率对 S 单调推出；观测点 S=0.4834 本身未执行） | `derived`（上界） | `SECTION1_introduction.md:126-131`；`SECTION8_discussion.md:127-136`；`SECTION5_4_budget.md:56-80` | 检查断言四处同口径（§1.5 写 bounded above by 11.6%、§8.3 写 bound 且无 interpolation、§5.4.3 写 below 11.6%、台账 J6 注废）；任一退回首句即红 | `OK` |

| 通路 | 注入 | 应红 | 实测 |
|---|---|---|---|
| a | 篡改来源 CSV：`rho_star.csv` 的 `mbar_crossing` ×0.999、`table2_projection.csv` 的 `div_FF_pct` ×1.01 | C02、C07 | 2/2 红 |
| b | 篡改矩阵引文（`1.2–1.7%` → `1.4–1.6%`） | C11 引文缺失被检出 | 红 |
| c | 抹掉正文锚点（§1.4(i) 的 `better than 0.003`、§1.5 的 `about 6%`） | C03、C21 转红 | 红 |
| d | 分位数 +3e-3（阈值整体漂移） | C17 三阈值比对失败 | 红 |
| e | 往 `SECTION1_introduction.md` 顶部插一行 | C01–C09、C21 共 10 行行号失配 | 红 |
