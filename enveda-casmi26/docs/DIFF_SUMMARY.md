# 0.531 neural-rank-1-swap 与个人 0.517 基线对比

日期：2026-12-09；任务：`casmi26-pull-0531`。这是源码分析与复现部署记录，个人新 kernel 的隐藏集效果尚未验证。

## 证据与复核命令

以下路径相对 `/home/yuanyn/jyx/Competition`。`T=records/task-inbox/casmi26-pull-0531`，`P=/home/yuanyn/jyx/Competition/AI/.venv/bin/python`。Kaggle 命令统一使用 `NO_PROXY=api.kaggle.com PYTHONPATH=/home/yuanyn/jyx/Competition/NameThatLLM/outputs/public_baseline_repro_20261024_43/kaggle_cli $P -m kaggle`，下称 `K`；这是已有环境，没有安装依赖。

|证据编号|实际命令（参数缩写见上）及退出码|完整产物|
|---|---|---|
|E1|`K kernels pull sanpier/casmi26-lb-0-531-neural-rank-1-swap -p EnvedaCASMI2026/outputs/public_notebooks_20261209_0531/sanpier -m`；0|`T/evidence/pull-0531.log`、拉取目录|
|E2|`$P T/analyze_build.py`，由 `run.py` 记录；0|`T/evidence/static-build.log`、`static_manifest.json`、`decoded/`|
|E3|`$P T/deep_compare.py`，由 `run.py` 记录；0|`T/evidence/deep-compare.log`、`comparison.json`、`embedded/`、`native_cells/`、`v66ag_cells/`|
|E4|`K competitions submissions enveda-CASMI26-molecule-id-mass-spectra -v`；0|`T/evidence/official-submissions.log`|
|E5|`K kernels push -p EnvedaCASMI2026/outputs/personal_baselines_20261209_0531/casmi26-dec09-0531-base -t 32400`；0|`T/evidence/push.log`|
|E6|`$P T/verify_delivery.py`，由 `run.py` 记录；0|`T/evidence/delivery-check-1.log`、`delivery_verification.json`|
|E7|`K datasets files <dataset> --page-size 200`，七个新增数据源分别执行；均 0|`T/evidence/files-{v10,v11,crossphys,iceberg,glacier,v9,rdkit}.log`|

`T/events.jsonl` 保存展开后的真实 argv、退出码与日志路径；上表为可读缩写。下文源码结论均由 E1–E3 支持；账户分数由 E4 支持；合成边界检查仅由 E6 支持，不是效果验证。

## 1. 身份、效果与部署边界

- 作者公开 notebook 标称 **0.531**，并在说明中列出 e160 0.526、邻居 8→12 后 0.527、再加 swap 后 0.531（16 邻居仍为 0.527）。这些是作者自述消融，未由本账户独立复现。源 kernel 查询状态为 `CANCEL_ACKNOWLEDGED`（命令 `K kernels status sanpier/casmi26-lb-0-531-neural-rank-1-swap`，退出 0，`T/evidence/upstream-status.log`），不能拿它证明本次成功运行。（E1、E2）
- 本账户正式历史记录确认 `casmi26-dec03-native-tail`、`casmi26-dec02-v66ag` 均 **0.517**，对应 submission 59280937、59266698。native-tail 的这次公开分没有超过 v66ag；不据此推断逐行预测相同。（E4）
- 新个人私有 kernel 为 `okkojbjj/casmi26-dec09-0531-base` **v1**，推送成功。代码文件逐字节复制，SHA256 `266918c6cc6284dadb3c9c4c7dc36ff913508ca76e2efc615a132f3aef06d5e9`；仅更换个人 metadata 身份/标题并保持私有，沿用上游运行环境和输入。metadata SHA256 `87b59cd75ed1b0f5e285a0b244ab1f8a8e1d0f28f4717e5d9736d6f7bd788fc7`。（E2、E5、E6）
- 复现阶段没有改科学代码，没有本地训练或 GPU 推理。远端提交、分数与 C2 实际触发数量以任务目录监控的后续 receipt/audit 为准；不能把 AST 检查、commit smoke CSV 或 kernel RUNNING 当成隐藏集结果。（E2、E5、E6）

## 2. 整体架构与核心差异

|阶段|0.517 v66ag / native-tail|0.531 公开版本|
|---|---|---|
|候选与主干|既有多引擎候选、PubChem/自然产物与库证据、质量和分子式先验、DL/N1C/P5 等重排|大量直接继承：与两条旧路线各有 32 个解包后代码 cell 完全一致|
|analog 与 VT|analog 生成/打分；VT 排名；analog agreement|保留主干，analog 近邻取 12；扩充后续模型和后处理|
|旧个人扩展|native-tail 从历史快照投票，至少 2 票且要求引擎支持；只重排尾部，保护首位|不把这段 native-tail 补丁叠到新版本|
|新增 e160|无此组合|FC 证据重排 + AN2 插入 + 6P KEEP1 同分子式尾部融合|
|新增 STRAT|无|特定弱证据正离子查询回退到 overlay 前列表|
|新增 C2|无|对低库证据且 ICE/GL 均无覆盖的查询，四个神经模型一致支持时替换榜首，最多 15 行|

新 notebook 40 个代码 cell，native-tail 36、v66ag 33。不能把 0.517→0.531 的 +0.014 全归因于最后 swap：近邻、e160、回退均发生变化；作者自述最后一步差值为 +0.004。（E1–E3）

个人部署输入从旧的 16 个 dataset 增为 23 个；新增 `jnliang/casmi26-scorer-v10-fwdfrag`、`jnliang/casmi26-scorer-v11-isomercross`、`jnliang/casmi26-scorer-v7-crossphys`、`ahmedberatozer/casmi26-iceberg`、`ahmedberatozer/casmi26-glacier`、`jnliang/casmi26-scorer-v9-fwdfrag`、`metric/rdkit-2026-3-3-wheel`。已逐一查询完整文件清单；本次没有创建或更新 dataset。沿用 kernel source `popwenman/casmi26-scorer-train-v80` 和上游 docker digest。（E2、E3、E7）

## 3. 继承的特征工程与融合

以下配置是继承项，不应包装成此次新增收益。（E2、E3：`decoded/002.py`、`033.py`–`035.py`）

- 主融合 CUSTOM：top 0.25、mid 0.75、rescue 0，RRF offset 3。质量偏差中心 −1.5 ppm、free 3 ppm、full 8 ppm、权重 0.15；相关保护阈值 0.9，off 5 ppm。NP/PubChem/SPEC priors 0.12。
- 外部谱库：direct 阈值 0.80、tier2 0.72、至少 4 峰、15 ppm，并有 strict dual 3 ppm 校验。N1C 权重 0.35、gate 0.60、shield 0.90；DL 权重 1.35、K=5；P5 tail FR=325、W=3、APRIOR=0.5、gamma=1.5、KEEP1；NPX 权重 0.35、gamma 1.5、clip 4，top/alt shields 0.02/0.60。
- analog：库谱质量平移 modified cosine，取参考谱强峰并检索近邻；从近邻结构变换生成候选。模型 `analog_ranker3.txt`，候选特征含近邻数、最大/累计相似度、最小名次、匹配峰数、变换步数/路径、替代路径数、fragment 分数/名次/差值、候选数与查询质量、重原子数。
- analog 的 FPNet 特征包括 `fp_ab_z/rank`、`fp_f0_z/rank`。指纹拼接 ECFP4/ECFP6（各 4096）、FCFP4（2048）、RDK6（2048）、AtomPair/Torsion（各 2048）及 MACCS；指纹与预测权重点积后组内标准化。此处 pandas std 与 C2 的总体 std 口径不同，不能混作同一校准。
- 当前 analog 为 dump 模式：DUMP_K=200、W=2、KEEP_LEADER=False；配置中的 direct slots (2,4,6) 并不代表这次 dump 阶段直接占槽。最大阶段预算 6.5h、loop 2700s、end 7.25h 是源码护栏，不是实测耗时。
- VT：score 模式 c=1、c1=1.5、pmin=1、kmax=1、正离子 not-rest 分层、fill [3,8]；neural v2 权重 0.125、x1full 0.375、OURS 0.15；LP 0.25，PS=1，min_m=4，gate=False，TF/NP=0。
- VT/analog agreement：W=0.5，MIN_PRED=−1，direct tau 0.80，TOWER=False。只在原 VT stratum 内对匹配 analog key 加 `0.5*(1+clip(pred,-3,3)/3)`；不对 tower 候选加分。

## 4. e160：新增模型、FC/AN2 与 6P KEEP1

源码为 `decoded/037.py`。它利用预训练模型推理，不是本 notebook 新训练模型。（E2）

|模型|输入及组合要点|
|---|---|
|V10 FwdFrag|分子图与键断裂 fragment、条件化 MS 表征；fragment 上限 256，含 11 维 fragment 特征；按加合物/极性/5eV CE 分组，最多 32 谱行；final 与存在时的 best-validation 等权|
|V9 FwdFrag|final 预训练 forward-fragment 分数|
|CrossPhys|final_crossphys，借助 v7_g_xinst_final/final_model.pt backbone|
|V11 MultiSpec Isomer CrossPhys|best-validation 0.60 + final 0.40；若无 final，validation 权重 1；最多 4 条多样化谱、每谱 32 峰、最低相对强度 0.002；fragment/atom 限制 192/96|
|ICEBERG 2.1、GLACIER|结构生成/预测碎片谱与实验谱匹配；按同分子式组为候选提供谱一致性证据|

FC 的分子式共识取原 top10，按 `1/sqrt(1+i)` 投票。文献/来源特征为：

`doc = .46*min(1,lpmid/3) + .31*min(1,log1p(lotus)/2) + .13*min(1,lsid/5) + .10*min(1,popcount(src)/4)`。

质量证据为 `exp(-.5*(ppm/5)^2)`，缺失时 0.5；`sig=.75*mass+.50*formula_consensus+1.10*doc`，重排分为 `-log1p(i)+1.35*sig+w_spec*z`。只允许原 top4 竞争首位。**实际调用传入 spectral=None、is_virt=None、w_spec=0**，因此注释中的 spectral FC 和 virtual imputation 并未在本路线启用；也不能把未实际接入的 trinity 0.4/0.3/0.3 当成部署权重。（E2）

AN2 对库相似度低于 0.80、analog best prediction≥−0.5 的合格行排序，取 round(0.5×合格行数)，把选出的 analog 候选插到第二位并去重，保留原首位；隐藏 rerun 生效，普通 commit 使用宽松 guard 2。候选同时纳入 neural 待评分池。（E2）

6P 固定 FC 后首位，只对剩余列表做同分子式重排，基础分为倒数名次 `1/(i+2)`，最少覆盖 2。调用导入的 `rerank_multi`，源码本体未在本次展开审计，因此不对其内部未读实现作额外推断。分数融合配置如下：（E2）

|可用谱模拟器|模型顺序|权重|
|---|---|---|
|ICE 与 GL 均有|ICE, GL, V10, V9, CP, V11|.25, .25, .22, .10, .10, .08|
|只有一个|sim, V10, V9, CP, V11|.34, .26, .14, .14, .12|
|均无|V10, V9, CP, V11|.48, .22, .16, .14|

## 5. STRAT：有选择地撤销 overlay

`decoded/038.py`–`039.py` 定义弱查询：库最大相似度 **<0.825**，ExtLib 未改变首位（比较 pre-apex-extlib 与 pre-uniq），且该分子所有谱均为正离子。对这些查询，恢复 `submission_pre_overlay.csv` 的**整个列表**：它保留 VT 与 analog agreement，撤销 e160 的 FC/AN2/6P。其余查询维持 overlay 结果。C2 随后在最终列表上判定，因此不等于把所有新模块顺次无条件叠加。隐藏运行若缺回退材料或出异常保留 parent 并记录 trace；commit 的相应路径有断言。这是上游既有行为，本次原样复制，没有用新 fallback 掩盖本地部署错误。（E2）

## 6. neural-rank-1-swap 的实际算法

实际部署 `decoded/041.py` 的 **ARM='a'、CAP=15、library guard=0.825**。b/c 是备选诊断逻辑，不能混入对 a 的解释。它是缓存分数驱动的规则，不是另训一个神经 ranker。（E2、E6）

1. 取最终 top25。库最大相似度必须严格 `<0.825`。ICE 与 GL 的对应查询分数字典中，任意候选出现非 None 值就算覆盖，包括最终 top25 外的候选；两者都无覆盖才允许。NaN 也会被覆盖检查视作非 None。**没有显式负离子条件**，不能把“常出现在负离子”说成触发规则。
2. 以旧首位为 leader；空串、`C`、`CC`、`CCC` 属于坏占位。候选必须与 leader 同分子式，且经 tautomer canonicalization 后的 InChIKey 前 14 位不同。`CCO` 不在这份坏占位集合中，不能仅靠 C2 证明 smoke 不是占位。
3. leader 和 challenger 在 **V10、V9、CrossPhys、V11 四模型中都必须有有限原始分数**；每个模型均须满足 challenger **严格大于** leader。任一模型相等、缺失、NaN 或无穷都不通过。
4. 对每模型在当前 top25 的有限分数做 z-score，标准差为总体口径 `ddof=0`；不足两个有限值返回 NaN，std<1e−9 时有限项置 0。没有跨查询概率校准。主排序键为四个 `z(challenger)-z(leader)` 的最小值；次键为 .48/.22/.16/.14 加权差；不另加一个正 margin 门槛。
5. 每查询按最小优势、加权优势、原名次挑一个 challenger；跨查询按前两项四舍五入到 6 位后降序、molecule_id 字典序打破平局，最多改 15 行。
6. 输出 `[challenger, old_leader] + 去掉 challenger 的原尾部`。其余候选相对顺序不变，但旧第二名到 challenger 之间的绝对名次会后移；不能说“其他名次完全不变”。候选集合保持不变，不补召回。
7. 检查同一 400 个 ID、相同候选 multiset、改动行唯一非空且数量匹配 picks；CSV 临时文件 roundtrip 后原子替换。没有触发则保持原 CSV 字节不变。约 8.8h 开始约束、8.9h abort 是源码时间护栏。隐藏运行异常写 audit reason/trace 并保留 parent；普通 commit 只做 dry-run，不替换正式 submission。（E2）

E6 直接提取上游三个纯函数检查了 10 项：允许完整正例；0.825 拦截；0.824999 放行；top25 外 ICE 覆盖也拦截；任一模型平局拦截；NaN 拦截；相同 metric key 拦截；异分子式拦截；不足两有限值返回 NaN；零方差归零。没有执行 notebook、下载模型或启动 GPU。这些测试不覆盖隐藏输入与完整远端链路。（E6）

## 7. 运行成本、校验与可观测性

- 上游描述 T4×2、9h 内；本次提交沿用 T4 配置，`push -t 32400` 是请求上限。e160 总预算 8.75h 并留 300s、C2 8.8/8.9h 护栏均是代码常量，**不是本次耗时实测**。完整 commit 与隐藏 rerun 均尚无完成证据。（E1、E2、E5）
- 新增成本主要在四神经模型及 ICE/GL 的候选推理；顺序释放对象/empty_cache 不足以推导进程 NVML 峰值。当前没有本 kernel 的 RAM/VRAM 峰值证据，不能承诺某个 GB 数值。名义设备容量不等于实际占用。（E2）
- C2 本身不再跑网络，只读缓存并做 CPU 化学身份判断与排序。按 400×25×6×8 bytes，纯 float64 原始分数约 0.46 MiB；这只是量级估算，不含字典、字符串、RDKit、模型和历史缓存，更不是总 RSS/VRAM。（E2，按上述维度算术估算）
- commit 预检必须核验 `000-v66ag-proof.json` 的 rows=400、analog_rows>0、CSV SHA，并保留 `c2a_real_audit.json`。commit 原逻辑仅计算少量真实分子，其余可能为 CCO；所以自动提交流程使用 **kernel submission**，不把下载的 smoke CSV 直接提交。（E2、E3、E6）
- 自动提交形式是 `K competitions submit enveda-CASMI26-molecule-id-mass-spectra -k okkojbjj/casmi26-dec09-0531-base -v 1 -f submission.csv -m <唯一消息>`；`-k` 明确不带 `/1`。后台 watcher 先等远端 COMPLETE，再验证产物、查正式提交记录与配额，独占 intent 后提交；提交结果不明时查询正式记录，绝不盲目重发。最终科学效果须读官方 submission receipt。（E3、E6；实际执行进度见 `T/watch_state.json` 和 `T/events.jsonl`）

## 8. 可改进点与历史经验结合（均未在本轮运行）

1. **先拆分归因**：固定数据/候选/分区，对近邻 8/12、FC、AN2、6P、STRAT、C2 逐项 paired ablation；目前 .517 与作者 .531 并非单变量对照。记录 C2 合格数、cap 截断数、逐行 margin、真实触发与回退原因，再讨论增益。（E1–E4）
2. **主要敏感参数**：cap 0/5/10/15、库阈值 .80/.825/.85、最小 z 优势、四模型一致性要求。四个模型可能相关，一致支持不等于四份独立证据；top25 内 z-score 随候选集合变化，6 位舍入会改变边界 tie。所有候选参数属于待验证假设，不能事后用公开榜反复择优作无偏证明。（E2）
3. **覆盖盲区的含义**：ICE/GL 无分可能来自候选/极性限制、耗时预算或实际缺材料；应从 audit 分层，不能把“缺覆盖”一律解释为模型不适用。库保护及 same-formula/metric-key 不变量应保留。（E2）
4. **历史个人实验**：官方记录中 snapshot-vote2/fullAnalog+Dennis 约 .510、Dennis guarded-rank1 .510、VT 正离子 2:1 .512，均低于两条 .517。因此不能直接把旧 rank1 投票再叠到 C2；可以探索保留 C2 首位决策、仅在尾部引入独立支持，但需要重新验证候选顺序与互斥条件。（E4）
5. **已有效的本地线索**：项目 NOW 中记录过 GLACIER/ICEBERG 同分子式谱融合的本地收益，以及双模拟器额外提升的区间触及 0。它们支持认真研究谱模拟器与 neural 的互补性，不能直接外推到本次隐藏集。未来结合前应重新核对原 report 的分区、候选池和身份，而非复制本地权重；本轮不新增科学运行。可优先检查 `outputs/orthogonal_glacier_20261119_01/`、`outputs/orthogonal_simulator_20261119_01/` 和 `outputs/orthogonal_weight_20261119_01/`，这里不复述未经本轮逐文件重新核验的数值。（源码权重见 E2；历史材料定位命令与退出码见 `T/evidence/document-check.log`）
6. **证据缺口**：新增预训练资产的训练数据/结构身份独立性未在本次证明，远端吞吐、内存峰值、实际 swap 数与新个人 LB 分均未验证。下一步首先等现有 watcher 的正式结果，不开启新本地 GPU 工作。（E2、E5、E6）

## 9. 交付位置

- 公开源：`outputs/public_notebooks_20261209_0531/sanpier/`。
- 个人推送包：`outputs/personal_baselines_20261209_0531/casmi26-dec09-0531-base/`。
- 本摘要为项目根目录唯一维护副本；细粒度代码/比较证据放在 `../records/task-inbox/casmi26-pull-0531/`。
- 监控入口、日志、即时状态和最终回执分别为任务目录 `watch.py`、`launcher.log`、`watch_state.json`、`submission_receipt.json`（最后一项只在取得正式结果后生成）。任务报告为同目录 `REPORT.md`。（E2、E5、E6）
