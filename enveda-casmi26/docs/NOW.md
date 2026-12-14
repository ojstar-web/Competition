# Current State

## 2026-12-14 决赛冲刺

北京时间 2026-12-15 06:06。Kaggle 截止为 12 月 15 日 07:59。保留 59584323 的 0.532。用户已允许在已看过标签的 116 分子上回查有增益、工程验收通过后逐个正式提交。以下是探索性回查，不能直接外推榜分。

以封存原版 P3 为起点。Top-K Diff 按分子计，顺序为 K=1/3/5/10/25。每版相对上一个候选版本统计。
- head，融合前首位和 PubChem 首位相同，四路神经打分一致，保留 H1N1 与保护。MRR@25 0.208889 到 0.261383。Top-K 顺序变化 17/17/17/17/17，集合变化 17/6/6/4/0。补回 0，挤出 0。工程验收通过 okkojbjj/casmi26-dec14-p3-head/2。H1N1 输入、尾段日志、有限分数、保护和 400 行 CSV 已核对，公开排名变化 0 行。验收摘要 6d758fa05438c0101061af39ba99ac587a4f0cc80302ada5849da67bc2d73806。正式提交 59846350，SubmissionStatus.COMPLETE，公开分 0.532
- rescue，增加 P5 或 VT 插入挤出的高证据历史候选。MRR@25 0.261383 到 0.265168。Top-K 顺序变化 0/1/4/10/51，集合变化 0/1/4/10/51。补回 3，挤出 0。工程验收通过 okkojbjj/casmi26-dec14-p3-rescue/1。H1N1 输入、尾段日志、有限分数、保护和 400 行 CSV 已核对，公开排名变化 0 行。验收摘要 2459038ab91ef41c2fcb9f3c8f7ac91973890a6ded41ed66c9e1c2ea8a23668e。正式提交 59859755，SubmissionStatus.COMPLETE，公开分 0.532
- coverage，同分子式的 PubChem 常规五席以外候选补至末位。MRR@25 0.265168 到 0.265513。Top-K 顺序变化 0/0/0/0/92，集合变化 0/0/0/0/92。补回 1，挤出 0。工程验收通过 okkojbjj/casmi26-dec14-p3-coverage/1。H1N1 输入、尾段日志、有限分数、保护和 400 行 CSV 已核对，公开排名变化 0 行。验收摘要 62b93aa0da84ee5b6d4a4cc3083528be61dcbdeddd113d13601cc4eb98fbea59。正式提交 59889039，SubmissionStatus.PENDING，公开分 待定
- expanded，从三份原始质量窗口补回具有文献或天然产物来源证据的结构。MRR@25 0.265513 到 0.266217。Top-K 顺序变化 0/0/0/0/92，集合变化 0/0/0/0/92。补回 2，挤出 0。工程验收通过 okkojbjj/casmi26-dec14-p3-expanded/1。H1N1 输入、尾段日志、有限分数、保护和 400 行 CSV 已核对，公开排名变化 0 行。验收摘要 64444a3a56902fc0a1708f449b71567352e84f3ad08980b1bac5876fa353d58b。正式提交 59887221，SubmissionStatus.PENDING，公开分 待定

基于三份 PubChem 质量窗口的无标签 CPU 核查，116 个分子累计 854,943 行。先前 53 个未见真候选中已确认 34 个出现在原始质量窗口，另外 19 个未匹配。没有将真值上传。

## 2026-12-13 P3 排错与漏检追踪

**优先独立验证有保护的首位纠错。** P3 的公开榜基准仍为 0.532。本次只对已评分的 116 个分子做事后分析，未生成新提交或使用新标签集。

- 30 个榜内排错分子中，11 个真候选就在第 2 名。按最后一次失去首位统计，双引擎融合 9 个，NPX 天然产物先验 6 个，STRAT 分组回退 1 个，另外 14 个在可核查的主流程快照里从未排第一。
- 若 PubChem 第一名同时排在融合前第一、仍在 P3 名单内且四路模型均支持它超过当前第一，并通过原保护与应有的 ICEBERG、GLACIER 证据检查，则把它提到第一，其余顺序不变。按已看过标签的同批数据回查，触发 17 个，能纠正 9 个首位，原来正确的首位损失 0 个，另 1 个真候选从第 3 降至第 4。17 个全来自 Eawag 的 Orbitrap，P3 公开样本 12 个中有 0 个符合先决条件。不能据此推断榜分变化。
- 70 个漏检中 5 个被 P5 插入挤出、2 个被 VT 插入挤出、10 个仅在 PubChem 前 25 等记录出现且没进主流程前 25。另 53 个在保存的候选里查不到，质量误差都低于 0.15 ppm，43 个的 PubChem 前 25 已含同分子式结构。原始质量窗口和预筛名单未完整保存，无法区分底库缺失与早期截断。
- 优先在独立来源检验首位纠错，再验证插入前保护高证据旧候选。原始 PubChem 窗口与预筛命中应在下一次获准的无标签推理中单独留痕。证据见 outputs/p3_dreams_blind_panel_20261212_01/postscore_stage_analysis 下的 REPORT.md、stage_trace.csv、proposal.py、verify.log 和 receipt.json。

## 2026-12-13 P3 与 DreaMS 配对诊断已完成

- 北京时间 12:06，Net 监控正常退出，finish_code=0。私有运行 okkojbjj/casmi26-p3-dec12-diagnostic-baseline/3 已完成。固定原版 P3（59584323，公开榜 0.532）与保留前 24 名、仅用 DreaMS 榜外候选替换第 25 名的方案，使用相同的 116 个分子、644 张谱图。两份预测在 12:05:10 封存，随后才由评分程序读取标签。诊断面板与公开榜样本不同。
- **补回 0，挤出 0，MRR@25 均为 0.2088890866，差值 0。** 每个分子的真候选名次或缺失状态都不变。按分子配对重采样 10,000 次所得差值的 95% 区间为 [0, 0]，仅描述本批观察。Top-1、3、5、10、25 两版分别命中 16、30、33、38、46 个分子，顺序变化和集合变化的分子数均依次为 0、0、0、0、27。
- P3 有 70 个分子的前 25 名未命中。DreaMS 实际替换 27 个分子，每个仅换掉第 25 名，涉及这 70 个漏检中的 17 个，均未补回。另 10 个原本命中，真候选的排名全部保留。所有替换的打分均有限，结构质量误差中位数 6.105 ppm，最大 9.787 ppm，满足 10 ppm 门槛。
- 55 个分子进入检索，其中 28 个未返回满足全部条件的榜外候选。其余 61 个中，43 个在 analog_cands.json 中缺少可核对的相似物候选记录，17 个受原规则保护，1 个仅有 3 个候选。均保持原样。
- 已核对 Kaggle 日志与 Net 回读交接摘要、全部 45 个交接文件及封存哈希。P3 处理 116 个分子，Engine 1 非空 115 个，零占位。H1N1 已应用，错误 0，四路模型各有 116 个分子的有限分数，ICEBERG 和 GLACIER 各 58 个。C2 触及 15 个，P3 原生尾段改动 37 个，违反保护 0。两份 CSV 的 ID 和顺序一致，各有 115 行 25 个候选及 1 行 3 个候选。RDKit 对部分结构发出芳香键和互变异构枚举警告，最终两份预测的每个候选均通过原评分函数的身份检查。
- 该固定策略未见增益，按约定仅诊断，正式提交 0 笔。V17 训练分子清单及 GeMS-A10 无标签预训练谱的身份仍未完全核实。面板已评分，后续仅作已知诊断数据使用。
- 证据目录为 outputs/p3_dreams_blind_panel_20261212_01。见 diagnostic_baseline_readback/diagnostic_baseline_handoff、diagnostic_pair、diagnostic_finish_v3.log、diagnostic_prediction_seal.json 和 diagnostic_result.json。预测封存 SHA256 为 212ffb4dcda3dc8346ff2f2c24a62535c8cdf4e1aaf5a8e9dc314e3f3e41dd89，结果 SHA256 为 96daefe0aff21bbb319e9c222a16b243fe40545033737c93175006801bdacb22。

## 2026-12-12 P3 独立盲测筹备

- 北京时间 2026-12-12 11:11。先按分子身份去重再冻结预测，原版 P3 v1 59584323 为基准。对照臂保持 P3 首位、强谱库与 C2 保护，仅允许把一个质量合格、原候选池外的 DreaMS 结构放进最后一个位置。两份预测封存后才由独立评分入口读取真值。
- 逐对象校验 MassBank 2026.11 相对 2026.03 新增的 5,707 条记录。质控后对官方训练集、两份训练结构索引及 P3 已绑定的 MassBank、GNPS 和内嵌公开参考谱做身份排重，筛得 116 个分子、1,434 条可用谱。冻结草稿每分子最多 6 条谱，共 644 条。身份采用原评分 Notebook 的去立体、规范互变异构的 InChIKey14。推理包只有匿名 ID、谱图和占位样例。真值单独保管，尚未为盲测评分开启。
- 草稿输入为 outputs/p3_dreams_blind_panel_20261212_01/draft_input，冻结规则、排重与盲输入证明见同目录的 protocol.json、target_formula_exclusion_receipt.json 和 draft_panel_receipt.json。标注为草稿，未上传、未出配对分。其余模型训练身份的完整覆盖仍需核验。
- 原版 P3 运行准备由 agentctl 20261212-105201-task-casmi-p3-dreams-blind-runtime-20261212 跟踪。盲测评分器已用合成例核验首位保护、正确候选补回、候选挤出和 Top-K Diff。
- 北京时间 2026-12-12 11:32 训练来源追查和匿名输入预检。把自然产物先验、MassSpecGym 1.5 全划分、Sanpier 官方训练结构表和 DreaMS 作者公开的 MoNA 微调结构加入排除表，共 585,039 个连接标识。扩展后筛选文件与参考谱排重后的原筛选文件逐字节一致，仍为 116 个分子、1,434 条可用谱。已冻结的 644 条匿名谱通过原版 P3 运行入口的真实输入预检。证据在同目录 with_supervised_exclusion_receipt.json、screen_with_supervised_receipt.json 和 draft_runtime_preflight.log。
- 严格独立性仍待证实。P3 内层 E004 加载的 V17 排序器对应 819 个查询，发布的 NPZ 和新增 Parquet 均缺少分子身份。作者恢复的构建器确认两个来源分组为 250 个常见天然产物和 569 个较少见分子，发布材料没有原始名单。DreaMS 论文记载 GeMS-A10 预训练使用约 2,400 万条未标注 MassIVE/GNPS 谱，原始采集来源截至 2022 年 11 月，无法逐分子查重。尚无真实配对 MRR@25、Top-K Diff 或提交。
- 输入预检将平台归为 Orbitrap 587 条和 QTOF 57 条。保留已知百分比和电压单位，不把它们换算成 eV。峰强来源是 MassBank 强度列，未证实等同于仪器原始计数。该面板没有 timsTOF 谱。
- 北京时间 2026-12-12 11:46，用户授权一次诊断盲测，成绩不作为提交依据。私有匿名输入 okkojbjj/casmi26-p3-dec12-diagnostic-input v1 已完成，下载复核了 test.parquet 和样例的原字节。私有原版 P3 诊断运行 okkojbjj/casmi26-p3-dec12-diagnostic-baseline v1 已推送。DreaMS 权重已在 Net CPU 通过合成谱前向，将在 P3 完成后对同一批输入评分，预测封存后再由独立评分入口读真值。本轮尚无竞赛提交。
- 北京时间 2026-12-12 12:18，原版 P3 诊断 v1 在推理前触发 E004 赛事路径断言。根因是原版按文件名查找 test.parquet，且第一次匿名载体也用了该名字。改名后的私有匿名载体 v2 已完成，回读谱图与占位样例的哈希保持一致。相同 P3 原件与诊断协议已作为诊断 Notebook v2 重启。无预测、无真值开启、无竞赛提交。
- 北京时间 2026-12-12 13:32，扩查替代严格面板来源。GNPS 3-羟基酰胺库 724 条谱、414 个有效结构，414 个全部落在官方训练集中。COMET 的混合采集小分库尚无法逐谱绑定独立真值和训练排重。证据归档在 source_metadata/strict_source_scout/SOURCE_SCREEN.md，冻结的 116 个诊断分子和协议保持原样。
- 北京时间 2026-12-12 13:42，核对三套 P3 分子打分器的发布配置。V80、bgunshui v2 和 Ishan x1full 均仅登记官方训练表、无外部谱路径。V80 的实际归档数据审计进一步绑定了官方训练表原始 SHA。DreaMS 骨干与作者发布权重逐字节一致。V17 原查询身份、GeMS 预训练分子身份及若干 jnliang 权重训练队列仍缺完整核验。证据见 source_metadata/supervised_pins/p3_learned/LEARNED_SOURCE_RECEIPT.json。
- 北京时间 2026-12-12 15:10，P3 诊断 v2 已处理 116 个匿名分子的双路候选，导出 2,878 条中间候选，两路神经打分均无输入失败。最后一次成功确认 v2 状态为 15:02:57 运行中。随后 Kaggle CLI 对多个私有 Notebook 以及竞赛提交记录返回认证拒绝，公开数据查询仍通。未读到 v2 终态或最终结果，Net 继续逐分钟复查，未改凭据、未重派 Notebook、未开真值。
- 北京时间 2026-12-12 15:23，网页输出 ZIP 的接续入口 import_diagnostic_output.py 已备好。校验冻结输入和 P3 版本、原版产物逐文件 SHA、盲测 ID 覆盖、保护回执及 H1N1 计数后，才可把原版交接件送入原有 CPU 第二臂。合成归档通过验证，篡改、缺文件、越界路径和符号链接被拒绝。还未收到真实归档，真值仍封存。
- 北京时间 2026-12-13 10:07，同一台 Net 的现有 Kaggle CLI 已成功读取私有运行和竞赛记录，未改凭据。监控日志表明，12 月 12 日 15:35 已再次成功读到 v2 运行状态，15:36 读到 ERROR。覆盖断言 E004 coverage 是 v2 终止的直接原因。原版 E004 完整分支容许第一路候选为空，诊断封装却误把第一路候选非空当成全部分子已处理。v2 日志显示 H1N1 已应用，四路模型覆盖 116 个分子，ICEBERG 和 GLACIER 各 58 个。
- 同一诊断的私有 Notebook v3 已从 Net 推送。冻结谱图、原版 P3 字节、DreaMS 改动和计分协议均保持原样。仅修复封装的覆盖检查，保留全量查询 ID、输出 1–25 个有效条目、原保护与 H1N1 验收，并将失败诊断保留为独立归档。合成验证接受完整 ID 下第一路候选可为空的原版行为，拒绝实际缺行、占位数错误和候选归档缺失。Net 监控仅在有效交接后继续配对评分。本轮无正式竞赛提交。

## 2026-12-12 P3 榜外候选核查

- 北京时间 2026-12-12 10:21。已授权范围内未找到独立、带标签且同时含精确 P3 v1 排序与保护状态的留出集。P3 真实公开产物只有 12 个无标签列表。之前 16 个云端开发样本属于较旧的带全量重训权重链路，510 个历史样本使用 V7 排序。P3 v1 日志指向 v80 全量重训。现有封存集仅核对状态。
- Kaggle 公开代码页按公开分排序，核实最高显示 0.532。此次选中 DreaMS 批量谱图嵌入作为独立的候选召回入口。源 Notebook 沿用的 0.531 记载属于底座，未获得该 DreaMS 增量的正式榜分证据。供体前后榜单中，12 个真实分子有 10 个候选集合变动，新增 45 个身份、挤出 46 个，Top-1 / 3 / 5 / 10 / 25 的顺序变化分别为 5 / 6 / 10 / 10 / 10。另有 388 条原为占位，未计入这些统计。
- 逐身份对照 P3，40 个供体新增身份不在 P3 最终候选中，其中 8 个也不在可追溯的原始候选池和冻结候选证据中，覆盖 4 个分子。这 8 个候选都能在已识别的加合物组上通过 10 ppm 中性质量复核，最大误差低于 2.53 ppm。原供体计算多电荷中性质量时忽略电荷数，合成的 [M+2H]2+ 例把 400 Da 算成 200 Da，P3 质量函数复算正确。这 41 条真实可见谱的加合物没有产生同类偏差。
- 值得保留的候选设计是仅比较 DreaMS 给出的榜外身份，按正确电荷计算中性质量，沿用 P3 强库和 C2 保护并保留 P3 首位。真实公开的 12 个 P3 分子均受强库保护。无独立带标签的 P3 配对增益，本轮未进入候选云端 H1N1 与最终 CSV 验收，也未提交。
- 逐行 Diff、候选化学与放行判断位于 outputs/p3_missing_candidate_audit_20261212_01/donor_diff.json、outputs/p3_missing_candidate_audit_20261212_01/chemistry_audit.json、outputs/p3_missing_candidate_audit_20261212_01/decision.json。

## 2026-12-12 P3 两项公开方案对照

- 北京时间 2026-12-12 09:52。以 P3 v1（59584323，公开榜 0.532）检查真实公开运行，并用两个各 255 个独立身份的历史 V7 开发面板诊断排序变化。两个方案均未达到离线放行门槛，本轮未推送新 Notebook、未做候选云端 H1N1 和最终 CSV 验收、未提交。
- PubChem 补回只检查单一 [M+H]+ 分子在原通道中的前两个候选。历史面板 171 个符合加合物条件的分子中，这些候选已在原榜内，Top-1 / 3 / 5 / 10 / 25 顺序变化均为 0，MRR@25 增量为 0。用 P3 v1 的真实原始候选水位回放时，关闭谱库保护会改 6 份列表的第 4 位及以后，插入与挤出均为 12。保留保护时，12 份真实公开榜单的所有 Top-K 顺序均无变化。公开版本共有 400 行，其中 388 行为占位。
- 多谱图裁决由至少两组可比较的真实采集条件投票，只互换原榜前两位。用与供体一致的评分权重回放 14 条公开配对逐谱分数，胜负方向 14/14 一致。历史面板确认集、复核集分别改 41、50 个首位，候选集合保持原样。确认集修复 8 个、损伤 20 个，MRR@25 -0.023529。复核集修复 7 个、损伤 18 个，MRR@25 -0.021569。这 510 个身份均曾用于该权重的全量训练，历史分数仅用于诊断。P3 可见正式保护回放无排序变化。
- 逐行证据见 `outputs/p3_public_ablation_20261212_01/summary.json`、`outputs/p3_public_ablation_20261212_01/topk_diffs.json`、`outputs/p3_public_ablation_20261212_01/case_index.json`。真实 P3 PubChem 水位和已经复核的原生逐谱缓存证据见该目录下 `public_sources/donor_runtime`。运行编号为 `20261212-092648-task-casmi-p3-public-ablation-20261212`。

## 2026-12-12 Kaggle 公开榜评分复核

Kaggle 官方提交 API 核对时间为北京时间 2026-12-12 09:21:28。P3（59584323）公开榜 MRR@25 为 0.532。

| 版本 | Kaggle 编号 | 公开榜 MRR@25 | 相对 P3 | 相对上一版本 |
| --- | --- | --- | --- | --- |
| P3 | 59584323 | 0.532（COMPLETE） | — | — |
| 八模型尾部重排 | 59709858 | 0.529（COMPLETE） | -0.003 | -0.003 |
| 八模型尾部重排＋多加合物首位纠错 | 59713346 | 0.529（COMPLETE） | -0.003 | 0.000 |

- 八模型尾部重排保留 P3 首位和候选集合。相对 P3 的公开榜差值为 -0.003，公开榜下降。离线两个各 255 分子的验证集差值为 +0.007172 和 +0.009550。
- 多加合物首位纠错以八模型版本为基准。新增步骤的公开榜差值为 0.000，在公开榜显示精度下持平。完整版本相对 P3 为 -0.003，公开榜下降。对应两个离线验证集的增量为 +0.005882 和 +0.001961。
- 差值按 Kaggle 公开榜显示的三位小数计算。分数是公开部分的聚合值，不能据此定位具体变化分子。

### 公开榜动向与近期公开方案

- 北京时间 2026-12-12 09:12，Kaggle 公开榜原始数据有 7,285 支队伍。本账号 0.532 排第 403，较 12 月 11 日 17:36 的第 347 下滑 56 位。榜首仍为 0.591。按 Kaggle 通用奖牌规则换算，公开榜第 24 位 0.550，第 364 位 0.533。
- cosmorin 的公开 0.532 方案在 sanpier 0.531 上融合 8 个额外模型和 4 个缓存模型，保留首位，对第 2–25 位重排。该方案与本项目 P3 的 native-tail 不同。见 [复现 Notebook](https://www.kaggle.com/code/cosmorin/how-to-reach-silver-casmi26-0-532-reproduction)。
- dankuomu 的新公开 Notebook 在上述复现上尝试补回单一 [M+H]+ 的 PubChem 候选，并按质量重排第 2–8 位。源码自报质量重排在 500 分子验证集 +0.000314，新增改动的正式公开榜增益尚无对应提交证据。标题带 541 的多谱图裁决 Notebook 也未核实该成绩，作者在同一份官方榜单上的最高公开分是 0.532。见 [质量候选 Notebook](https://www.kaggle.com/code/dankuomu/casmi26-iter17mh4mass)、[多谱图裁决 Notebook](https://www.kaggle.com/code/swx7ppj/casmi26-e1-multispectrum-adjudication-541)。

## 2026-12-11 UTC 日多加合物补充提交

- 北京时间 2026-12-12 02:01，Kaggle 正式收录 `59713346`，`okkojbjj/casmi26-dec11-p3-neon-multiadduct/1`，状态 `SubmissionStatus.PENDING`。在八模型尾部融合后，只有多个实测加合物共同判定首位分子式与质量不符，且后续候选对所有观测质量误差 ≤3 ppm，才替换第一位。
- 各 255 个分子的确认集和复核集配对 ΔMRR@25 分别 +0.005882 和 +0.001961。合计 4 个第 2 位升到第 1 位、0 个真候选掉名次；Top-1 变化 6 / 2，候选集相同。代表案例的首位质量误差 9.97 / 8.71 ppm，候选新首位 0.57 / 0.68 ppm。
- 400 ID 公共 CSV、H1N1 实际输入和尾段日志、质量补救前后 SHA 及公开 12 个受保护分子见 `outputs/rollover_20261211_01/mass_cloud_v1/verified_commit.json`。提交收据见 `outputs/rollover_20261211_01/mass_submission_receipt.json`。

## 2026-12-11 UTC 日额度追加提交

- 北京时间 2026-12-12 00:23，Kaggle 正式收录 `59709858`，`okkojbjj/casmi26-dec11-p3-neon-eight/1`，状态 `SubmissionStatus.PENDING`。在 P3 0.532 完整输出后加入八个独立模型的混合标准化与倒数名次融合，锁住首位，并保护直接谱库和 C2 已改行。
- confirm 共 64 个分子，MRR@25 0.558340 → 0.565184（配对差值 +0.006844，95% CI +0.002285 到 +0.012280）。Top-1 / Top-5 / Top-25 顺序变动 0 / 31 / 64，集合变动 0。
- final 共 64 个分子，MRR@25 0.555578 → 0.568782（配对差值 +0.013203，95% CI +0.004011 到 +0.024882）。Top-1 / Top-5 / Top-25 顺序变动 0 / 35 / 64，集合变动 0。
- native 共 16 个分子，MRR@25 0.875000 → 0.887500（配对差值 +0.012500，95% CI +0.000000 到 +0.035417）。Top-1 / Top-5 / Top-25 顺序变动 0 / 11 / 12，集合变动 0。
- 扩展confirm 255 个独立身份，MRR@25 0.616703 → 0.623875，配对 Δ +0.007172，95% CI [+0.004223,+0.010569]。Top-1 / Top-5 / Top-25 顺序变化 0 / 116 / 251。
- 扩展final 255 个独立身份，MRR@25 0.586705 → 0.596255，配对 Δ +0.009550，95% CI [+0.005967,+0.013661]。Top-1 / Top-5 / Top-25 顺序变化 0 / 126 / 253。
- 官方公开 commit 400 个 ID（12 个实际预测、388 个占位）。相对 P3 的 Top-1 / Top-5 / Top-25 顺序变动 0 / 0 / 0；12 个公开分子均被直接谱库保护。隔离试跑解除保护后，实际 Top-1 / Top-5 / Top-25 顺序变动 0 / 9 / 12；试跑输出未用于正式 CSV。
- 原产线 H1N1 自检和实际 GL 输入重算通过，ICE / GL 各 11 / 11 个分子有限得分。核对了尾段日志、全部 CSV 行、阶段 SHA 和变更化学样例。证据见 `outputs/rollover_20261211_01/neon_cloud_v1/verified_commit.json` 和 `outputs/rollover_20261211_01/neon_submission_receipt.json`。

## 2026-12-11 UTC 日剩余额度验证

- 日上限 5，开工时官方 2 次、剩余 3 次。北京时间 12-12 08:00 重置。当前优先审查一个有开发证据的版本，沿用最多两席且把待评分计入的云端预算。
- `restore-tail` 的 0.516 释放一个云端位置后，已推送 `casmi26-dec11-p3-neon-eight` v1 做官方 commit 验收。该推送未使用正式提交次数。
- 首选 `okkojbjj/casmi26-dec11-p3-neon-eight`，P3 0.532 的输出后叠加八个外部谱图模型（部分共享主干），固定首位和候选集合，保护直接库匹配与 C2 已改分子。两组各 64 个历史开发身份的配对 ΔMRR@25 为 +0.006844 和 +0.013203。复核集 95% CI [+0.004011,+0.024882]，8 赢 0 输。Top-1 / Top-5 / Top-25 顺序变化为 0 / 35 / 64，候选集合变化为 0。16 个生产链代理身份 MRR 0.8750→0.8875，2 赢 0 输。
- 扩展到确认和复核各 255 个分子，配对 ΔMRR@25 分别 +0.007172（95% CI [+0.004223,+0.010569]）和 +0.009550（[+0.005967,+0.013661]），合计 57 个真候选改善、0 个下降。复核 Top-1 / Top-5 / Top-25 顺序变化 0 / 126 / 253，集合变化 0。
- 真正 P3 云端可见输入的本地回放保持 12 个强库分子的提交 CSV 完全一致。隔离试跑解除保护后 12 个实际分子运行八模型，Top-5 改 9、Top-25 改 12，首位及集合无变化。原 H1N1 自检通过。候选包等待云端名额及 Kaggle commit 的完整审查。
- 第二候选 `okkojbjj/casmi26-dec11-p3-neon-multiadduct`：只有至少两种实测加合物支持同一中性质量、首位对各观测均偏离 >8 ppm、较低位候选对各观测均在 3 ppm 内时，才纠正首位。两个独立历史开发集各 255 个分子的 ΔMRR@25 为 +0.005882、+0.001961；合计 4 个第 2 位升第 1 位、0 个掉名次，Top-1 顺序变动 6 / 2，候选集合不变。已复核真实化学例，并在公开 12 分子本地回放全部保留强库保护。排在八模型尾部版之后。
- 双模拟器直接换首位、仅置换末位的榜外救援、多模型一致换首位、深层候选入榜、父谱证据这几个方向未通过各自的开发验证标准。原始证据、冻结条件和候选包清单存于 `outputs/rollover_20261211_01/`。

## 2026-12-11 Kaggle status

- 官方记录查询（Net-4090D 项目既有 Kaggle CLI）确认最高公开 MRR@25 为 **0.532**。P3（59584323）、E1（59630771）、E2（59630763）均 COMPLETE 并列。公开排名当时第 339 / 7,265，榜首 0.591。截止北京时间 2026-12-15 07:59（UTC 12-14 23:59）。
- 12 月 3 日授权批次已用 5/5。Snapshot 59264104 为 0.510，V66AG 59266698 和 native-tail 59280937 均为 0.517。Restore-tail v1 通过 400 行及哈希校验，公开运行覆盖 12 个真实预测、388 个占位行，12 个真实列表尾部变动且首位全保留。12-11 15:58 北京时间正式提交 59692829 已 COMPLETE，公开分 0.516。同系 V66AG 基线为 0.517。收据和校验记录见 `../records/task-inbox/casmi-five-execute-20261203/{submitted,verified}-casmi26-dec03-restore-tail.json`。
- Consensus-ICEGL v1 同一云端产物通过补验：用 `effective_query_spectra.parquet` 的 41 条谱图核对 12 个分子，绑定尾段输入、有限分数、日志及最终 CSV。ICE 和 GL 各 11 个分子具有有限分数。原固定 H1N1 helper 在提交前再次通过。12-11 16:03 北京时间正式提交 59693092 已 COMPLETE，公开分 0.520（V66AG 公开分 0.517）。共识和 ICE/GL 的单项贡献未单独评分。实际云端 slug `okkojbjj/casmi26-v66ag-formula-consensus-guarded-icegl`，收据及验收见同任务目录内 `{submitted,verified}-casmi26-dec03-consensus-icegl.json`。原验收拦截保留用于追溯。
- E1/E2 watcher 已退出，官方评分已完成。E3 待命，原方案里的放宽条件在 P3 已存在，当前包只新增 10% 覆盖上限。12 月 3 日旧协调器已退出，当前无接续写入进程。未改最终评审版本选择。
- 最新公开代码对照：cosmorin 的 0.532 分支使用 12 模型给第 2–25 位重新排序，和本项目 P3 的 native-tail 是不同途径。需要新增 dataset `cosmorin/casmi26-neon-3neural-scorers`。公开源码核对，未在本账号提交或评分。

最近官方复核为北京时间 2026-12-11 17:36。账户最高已评分为 0.532（59630771、59630763、59584323）。 公开排名为第 347 / 7,267，榜首 0.591。

## 2026-12-10 and earlier

Current task (2026-12-10): E1/E2/E3 built from P3; offline checks 45/47/46 passed. E1/E2 v1 pushed concurrently (-t 32400, both exit 0 and success body). Independent watchers PID 360386/360387 alive and locked, first owner/slug status exit 0, both RUNNING at 01:36 UTC. Official submission/score still pending; mutable state is `../records/task-inbox/casmi26-e123-build-push/e{1,2}/watch_state.json`. E3 unpushed, guard-only: P3 already rank2/any-engine, so requested further coverage widening remains unfulfilled. Authoritative evidence and continuation: `../records/task-inbox/casmi26-e123-build-push/REPORT.md` and `NOW.md`. Check live identity, lock, intent and official records before any restart/re-submit.

Previous task (2026-12-09): P3 v1 pushed; P2a push rejected by batch-session limit. Both prior watchers exited on kernels.get denial. Historical evidence: `../records/task-inbox/casmi26-p2a-p3-push/REPORT.md`.

## 2026-12-09 reproduction

- Pull and private v1 push succeeded (exit 0); notebook SHA is unchanged from upstream. Detailed mechanism and evidence commands: `DIFF_SUMMARY.md`.
- Official historical submissions confirm native-tail and v66ag at 0.517; the older 0.477 statement below is historical. Author's 0.531 has not been independently reproduced here.
- Background controller and evidence: `../records/task-inbox/casmi26-pull-0531/REPORT.md`; mutable status is `watch_state.json` there. Base kernel completed and was submitted; score and hidden-run swap count remain unverified. Do not start another watcher or resend submission without inspecting its lock, identity, intent and official records. Submission `-k` must be owner/slug, with version separately `-v 1`.

## Established facts

- Apex v3 Notebook 已按 `outputs/apex_opt_v3_plan_20261127_01/PROPOSAL.md` 生成于 `outputs/apex_opt_v3_20261127_01/`：P1 只放宽低库证据且 ExtLib2 未改 Rank 1 的分子，保留原 Rank 1 双信号门控及高质量 Rank 1–2 的 v2 规则；P2 增加候选/分数审计，未启用未经身份和标定核验的 fold1/v7 权重。30 个代码 Cell、17 个内嵌脚本及 46 个冻结 Cell 通过 AST；五个合成门控案例通过。尚无 Kaggle 运行成绩或 MRR 增益证据，详见 `outputs/apex_opt_v3_20261127_01/CHANGES.md`。
- `apex_opt_v2` 本地 Notebook 已生成：Cell 1 启用 ExtLib2，Cell 25 将其作为第 18 个数据源绑定到已核查的远端文件，Cell 50 对 VT0 跨越 pool 前两名增加指纹优势与独立路线先验/PubChem 双信号门控。30 个代码 Cell 和内嵌 VT 核心通过 AST，合成门控案例通过；尚未在 Kaggle 运行。详见 `outputs/apex_opt_v2_20261127_01/CHANGES.md`。
- V7 task one: the nominal public477 local reproduction CSV has only 12 genuine Top-25 rankings and 388 `CCO` placeholders. On the 12 comparable rows, v6 Top-1 agrees 9/12; full 400-row score-gap attribution is unsupported. See `outputs/v7_plan_20261126_01/diff_audit.json`.
- V7 task two completed masked `lv/ap` and 27D features for 1,030 train, 256 confirm, and 257 final queries. The training cohort has zero identity overlap with all 2,048 evaluation groups; the combined reference mask excludes 27,931 train/evaluation spectra, and the evaluation mask excludes 18,772 evaluation spectra. Two mode-selected HistGBM models were trained on 23,478 candidate rows. See `outputs/v7_plan_20261126_01/STATUS.md` and `ranker_training_report.json`.
- V7 confirm selected a frozen FPNet-plus-centered-ranker-logit score and recalibrated dual gate. The single final run scored Overall MRR@25 0.542291→0.584413 (paired 95% CI for delta [+0.019625,+0.065927]), Control 0.945668, OOD 0.223158, meeting the stated gates. Final coverage is 0.738281; OOD delta CI crosses zero. This final partition was seen in earlier project experiments, so it is not a project-wide untouched blind set. See `outputs/v7_plan_20261126_01/final_evaluation.json` and `frozen_recipe.json`.

- Historical public leaderboard reference was 0.477 (submission 58027349); the current best is listed above. See `outputs/public_highscore_research_20261109_01/DECISION.md`.
- The published V17 `rank_train.npz` has 142,762 candidate rows, 31 features and 1,638 query groups across 819 paired mode IDs. Its group IDs have not been independently mapped to molecular structures.
- The independent fold1 simulated missing-pool test supported a pool-top20 plus PubChem-top5 rescue, but the 50/50 simulated mixture cannot predict hidden-set class prevalence or public score. See `outputs/fold1_ood_retrieval_20261110_01/CONFIRM_GATE.json`.
- Fixed-candidate fold1 replay selected 1:1 pool/PubChem alternation on 32 pilot structure groups. On independent 128 OOD +128 control groups, OOD MRR@25 rose 0.029606→0.171204 versus 20+5 while control fell 0.826293→0.799618. A score-gap gate gave 0.148221 OOD and 0.814373 control, but its design followed inspection of that same confirm set; those gate figures are exploratory. Break-even simulated OOD proportions versus 20+5 are 15.85% and 9.13%, respectively; hidden prevalence is unknown. See `outputs/candidate_fusion_20261119_01/{report,adaptive_report}.json`; do not deploy either from an artificial mixture alone.
- Two unrelated GPU jobs occupy about 11.9 GiB in total. GLACIER final inference completed; recheck device memory and other campaign reservations before admitting another GPU job.
- Several third-party pretrained assets in the 0.477 stack lack the exact original training scripts and data versions. See `outputs/public_highscore_research_20261109_01/ASSET_GAPS.md`.
- `src/local_ranker_probe.py` trained three CPU rankers on SHA-pinned published V17 features. Paired 164-ID holdout: prior-0.30 MRR@25 0.7402, equal prior fusion 0.7388, mode-conditioned selection 0.7607 (exploratory +0.0206, paired 95% CI [+0.0090,+0.0326]); dropping four current fragmentation columns scored 0.7444. See `outputs/local_ranker_probe_20261119_01/report.json` and `research/2026-11-19/CASMI_LOCAL_STRATEGY.md`.
- Data processing is an explicit research track. `src/spectrum_processing_audit.py` audited all 1,213 downloadable test spectra and 18,772 fold1 physical spectra; the 64-peak baseline discards over 20% of summed intensity in 249/1,213 test spectra, while 353/400 test molecules have collision-energy range >10 eV. See `outputs/spectrum_processing_audit_20261119_01/report.json`.
- A paired local filter test changed only relative intensity floor/top-peak cap from 0.5%/64 to 0.1%/512. On 64 fixed fresh-development structures, binned MRR@25 stayed 0.9440104 and greedy MRR@25 stayed 0.9309896; no truth rank changed, though 41 and 43 prediction lists changed. On 40 legacy-development structures, binned MRR@25 fell 0.9611111 to 0.9423611 (one truth rank 1→4). The fixed candidate/reference coverage was unchanged. Runs: `outputs/peak_filter_ab_20261119_fresh_{control,relaxed}_01/` and `outputs/{baseline_20261023_03,peak_filter_ab_20261119_relaxed_01}/`.

- Fixed-S1 spectrum aggregation on the same 64 fresh-development structures replayed the baseline top25 lists 64/64. Mean MRR@25 0.944010; top-half spectra mean 0.954427, paired delta +0.010417 (95% bootstrap [−0.015625, 0.044271], 2 better and 1 worse); median 0.928385, max 0.930990, balanced mode/adduct 0.936198. All had truth Top25 coverage 1.0. This is exploratory, near-ceiling S1 evidence, not a proven gain on unseen structures. See `outputs/spectrum_aggregation_20261119_01/report.json`.
- On the other 76 fresh-development structures, top-half aggregation scored 0.921930 versus mean 0.921875, delta +0.000055 (95% bootstrap [−0.019682, 0.019737]); max aggregation scored 0.927412 but its interval crossed zero [−0.015296, 0.029605]. Top25 truth coverage stayed 1.0. The apparent top-half gain in the first 64 structures did not replicate materially. See `outputs/spectrum_aggregation_20261119_independent_01/report.json`.
- On the same fixed S1 retrieval, balancing row-median collision-energy groups exactly replayed the mean baseline's 64 truth ranks and MRR@25 0.944010; taking each group's high-scoring half reduced MRR to 0.936198 (1 better, 2 worse). All truth Top25 coverage remained 1.0. See `outputs/collision_energy_20261119_01/report.json`. Published V17 `rank_train.npz` stores X/Y/M/G only, and the public notebook loads it directly; no G-to-structure mapping was found in those assets.
- A reference-energy matching probe on the same 64 S1 molecules exactly replayed baseline Top25 lists. MRR@25 was 0.944010 at baseline and 20/40 eV decay, and 0.933594 at 10 eV; see `outputs/reference_energy_20261119_01/report.json`. This is exploratory near-ceiling evidence, not structure-disjoint confirmation.
- Independent from those 64, the remaining 76 fresh-dev S1 structures gave mean MRR@25 0.921875 versus energy-match 0.935223 (10 eV) and 0.935088 (20/40 eV). Three structures improved and none worsened, but the paired bootstrap intervals start at 0; all policies retained Top25 truth coverage 1.0. See `outputs/reference_energy_20261119_independent_01/report.json`. This confirms a positive observed S1 difference, not an unseen-structure benefit or a passed strict-positive CI gate.
- Effective-peak-count weighting of query spectra failed the fixed S1 development screen: 64-molecule MRR@25 fell from 0.944010 to 0.933594 (0 improved, 1 worsened; paired bootstrap [−0.03125, 0]); Top25 truth coverage stayed 1.0. See `outputs/peak_quality_aggregation_20261119_01/report.json`. Do not advance this rule to the independent partition.
- `outputs/local_strategy_campaign_20261119_01/protocol.json` froze disjoint design (64), confirm (256), and final (256) molecular groups, excluding prior pilot/confirm groups. Confirm `pool20_pc5` passed versus pool25: molecular delta +0.012130, 95% bootstrap [0.009378, 0.015221], unchanged pool-in control. Final `alternate1_1` versus `pool20_pc5` raised the artificial 50/50 mix MRR by +0.050419 (95% bootstrap [0.032036, 0.069537]) and OOD recall 0.5000→0.5703, but reduced 128 pool-in control MRR by 0.030217; its control interval [−0.040777, −0.020352] failed the predeclared gate. The pilot-fixed score-gap gate also failed control: overall +0.046601 [0.030147, 0.063801], control −0.015389 [−0.024039, −0.008034], OOD recall 0.5000→0.5625. Both rejected candidate files were deleted with cleanup receipts; reports and per-molecule rows remain. `queue_status.json` and both consumers are terminal.
- Low-peak adaptive query filtering (`<5` fragment bins: 0.1%/512, otherwise 0.5%/64) exactly replayed all 64 baseline Top25 lists; only 3/314 query spectra met the trigger and 2 vectors changed. Molecular MRR@25 stayed 0.944010 with zero rank or Top25-list changes and coverage 1.0. Rejected on the development set; no independent run or deployment. See `outputs/adaptive_peak_filter_20261119_dev_01/report.json`.
- Fragment/neutral-loss query weights of 50/50 and 90/10 were tested against 70/30 on the same fixed S1 library. Baseline Top25 replayed 64/64; 50/50 gave identical MRR@25 0.944010, while 90/10 fell to 0.938802. Both retained coverage 1.0. Rejected on development; see `outputs/channel_weight_20261119_dev_01/report.json`.
- All 1,213 public test spectra and all 1,184 spectra from the S1 fresh-validation source are labeled timsTOF; the full training corpus contains multiple instruments. Fixed-candidate same-instrument prioritization was tested below.
- Same-instrument S1 reference boosts of 1.25x and 2x were tested on the fixed 64-molecule development set. Of 30,978 reference spectra, 14,734 were timsTOF. Baseline Top25 replayed 64/64. The 1.25x boost left MRR@25 at 0.944010; 2x lowered it to 0.910938 (0 improved, 3 worsened). Rejected; see `outputs/instrument_reference_20261119_dev_01/report.json`.
- Rare-fragment/loss IDF weighting on the fixed 64-molecule S1 development set replayed the 0.944010 baseline and reduced MRR@25 to 0.941406 (square-root IDF) or 0.933594 (full IDF), with 0 improved and 1 or 2 worsened. Both kept Top25 truth coverage 1.0. Rejected; see `outputs/fragment_rarity_20261119_dev_01/report.json`.
- Common-fragment/loss frequency weighting on the same fixed S1 set also reduced MRR@25 from 0.944010 to 0.928385 (frequency^0.25) or 0.924479 (frequency^0.5), with 0 improved and 2 or 3 worsened. Top25 truth coverage remained 1.0. Rejected; see `outputs/fragment_frequency_20261119_dev_01/report.json`.
- High-m/z fragment weighting on that fixed S1 set replayed the 64/64 baseline Top25 lists. Square-root mass weighting left MRR@25 at 0.944010 with no truth-rank changes; linear mass weighting lowered it to 0.936198 (0 improved, 1 worsened). Both retained truth Top25 coverage 1.0. Rejected; see `outputs/high_mass_20261119_dev_01/report.json`.
- Query precursor-exclusion windows of 0, 0.5, 1.5 (baseline), and 2 Da were compared on the same 64 fresh-development structures, holding the S1 reference and candidates fixed. The baseline replayed 64/64 exact Top25 lists; every window scored MRR@25 0.944010, with no truth-rank change, despite 31, 17, and 4 changed Top25 lists for the alternate windows. No independent run is justified for this rule; see `outputs/precursor_window_20261119_dev_01/report.json`.
- A one-bond candidate-fragment rank fusion on fixed fold1 pool-only candidates raised confirm 128-control molecular MRR@25 from 0.815774 to 0.820331 at weight 0.25 (paired bootstrap 95% delta [0.000241, 0.010100]); 4 improved and 3 worsened. The independent final check reversed the signal: baseline 0.842377, fusion 0.841713, delta −0.000664 [−0.003777, 0.002657], 2 improved and 6 worsened. Reject this fragment weight; retain `outputs/bond_fragment_final_20261119_01/report.json` and rows as evidence. The first confirm report was invalid because its spectrum-ID join used an unrelated confirmation list; see `outputs/bond_fragment_20261119_01/INVALID.md` and corrected `outputs/bond_fragment_20261119_02/report.json`.
- The frozen 128 ICEBERG confirm pool controls have 116 queries with supported positive-mode spectra, 126 with same-formula candidate groups, and 115 with both. The remaining queries retain the baseline rank in the overall metric. A public MassSpecGym compound-pool file overlaps 12/128 confirm and 14/128 final controls, but compound membership alone does not establish training-spectrum overlap; see `outputs/orthogonal_simulator_20261119_01/confirm_probe/prepare.json`.
- The public ICEBERG package's 39 actual inference files matched published SHA256 values; Kaggle omitted only its dataset metadata file. The 128 frozen confirm pool controls scored baseline MRR@25 0.815774 versus ICEBERG same-formula fusion at fixed 0.5 weight 0.838963, delta +0.023189 (paired bootstrap 95% [−0.000348, 0.048884], 10 improved, 1 worsened). The independent 128 final pool controls scored 0.842377→0.863411, delta +0.021035 [0.002746, 0.041276], 11 improved and 1 worsened. Final runner status was `ok`: 115 scored molecules, 2,537 candidate scores, 8,914 predictions, zero prediction failures. Truth-in-candidate coverage was 0.976563; final conditional MRR rose 0.862594→0.884133. Pool membership alone is not training-spectrum provenance. See `outputs/orthogonal_simulator_20261119_01/{confirm_probe,final_probe}/report.json`. Fixed one-bond fragment + ICEBERG reached only 0.848456 on final, below ICEBERG alone; see `outputs/orthogonal_simulator_20261119_01/final_ensemble/report.json`.
- GLACIER same-formula fusion at fixed 0.5 weight scored 0.836750 versus baseline 0.815774 on 128 confirm pool controls, delta +0.020976 [0.005164, 0.041562], 8 improved and 0 worsened. On independent 128 final pool controls it scored 0.878385 versus baseline 0.842377, delta +0.036009 [0.013021, 0.063559], 10 improved and 1 worsened. Both runners reported `ok`, 115 scored molecules and no prediction failures. Final truth-in-candidate coverage was 0.976563, with conditional MRR 0.862594→0.899467. Among 114 final controls absent from the public MassSpecGym compound pool, delta was +0.025811 [0.005847, 0.050439]; pool membership does not prove training-spectrum provenance. ICEBERG+GLACIER fixed 0.5+0.5 fusion reached 0.880729 on final, +0.017318 [0.003646, 0.035547] relative to ICEBERG alone, but only +0.002344 [0, 0.005990] versus GLACIER alone. Retain GLACIER; treat joint as exploratory marginal gain. See `outputs/orthogonal_glacier_20261119_01/{confirm_probe,final_probe}/report.json`.
- A 12-point ICEBERG/GLACIER weight grid selected 0.5+0.5 on 128 confirm pool controls: MRR@25 0.852765 versus GLACIER-only 0.836750, delta +0.016016 [0.003906, 0.032031]. The disjoint 128 final controls scored 0.880729 versus 0.878385, delta +0.002344 [0, 0.005990], 2 improved and 0 worsened. This exact 0.5+0.5 final result had already been inspected in the preceding GLACIER comparison, so it is a replay rather than a fresh sealed validation. Its interval also touches zero; do not replace GLACIER-only under the strict-positive gate. Reports with input/source SHA: `outputs/orthogonal_weight_20261119_01/{confirm,final}.json`.
- A base-score top-two margin gate on same-formula GLACIER reranking failed the 128-control confirmation screen. At standardized thresholds 0.25/0.5, MRR@25 fell from 0.836750 to 0.830283/0.835057; thresholds 1/2 exactly replayed GLACIER. No positive threshold was selected, so no final-set evaluation or deployment. See `outputs/glacier_margin_20261119_01/confirm.json`.
- Within-formula rank fusion selected weight 2.0 on 128 confirm controls (MRR@25 0.865904 versus GLACIER score fusion 0.836750, paired bootstrap delta [−0.006668, 0.066016]). On disjoint 128 final controls it fell to 0.875846 versus GLACIER 0.878385, delta −0.002539 [−0.027995, 0.022135], 7 improved and 7 worsened. Reject rank fusion; keep score fusion. The final partition had been viewed in earlier GLACIER work, so this is exploratory. Reports: `outputs/glacier_rank_fusion_20261119_01/{confirm,final}.json`.
- A confirm-grid GLACIER-only weight of 0.75 scored 0.842067 versus fixed 0.5 at 0.836750 on 128 confirm controls. On disjoint 128 final controls, 0.75 scored 0.874479 versus 0.5 at 0.878385, delta −0.003906 [−0.011719, 0], with 0 improved and 1 worsened. Reject the weight change; final is exploratory because the partition had been viewed. See `outputs/glacier_weight_20261119_01/final.json`.

## Disproved or limited routes

- A global FPNet/PubChem frequency prior failed its fold0 gate.
- Broad or fixed-rank PubChem insertion can dilute in-pool performance; treat the local missing-pool rescue as class-specific evidence only.
- Alternating PubChem candidates and the tested score-gap gate trade away measurable pool-in MRR in the disjoint final set; neither passed the predeclared control gate. Their artificial 50/50 aggregate gain cannot be treated as hidden-set gain.
- Already exposed development structures and the published rank-training features do not establish hidden-structure generalization.
- Uniformly relaxing the baseline peak threshold/cap gave no rank gain on the fixed 64-structure fresh-development set and hurt one of 40 legacy cases; do not adopt it globally on this evidence.
- Relaxing only query spectra with fewer than five fragment bins likewise gave no target-metric change on the fixed 64-structure S1 development set; the trigger affected only three spectra there.
- The current four-column fragmentation feature block showed no stable gain in the paired V17 holdout; stronger fragmentation methods still need testing.

## Next step

Keep `pool20_pc5` as the accepted candidate rescue from this campaign; do not integrate `alternate1_1`, the score-gap gate, the fixed one-bond fragment score, the GLACIER margin gate, the GLACIER rank fusion, or the GLACIER-only 0.75 weight. Keep reference-energy matching experimental: the independent S1 signal did not pass a strict-positive bootstrap gate. Keep the current 0.5%/64 peak rule for the tested spectral-library baseline. ICEBERG and GLACIER fixed 0.5 same-formula fusions passed independent pool-control final checks; GLACIER has the larger local gain. The confirm-selected dual-model weight failed the strict-positive final comparison versus GLACIER alone. Before publication, validate the accepted reranker end to end and on hidden data. The public V17 feature archive has only X/Y/M/G and the public notebook loads it directly; a targeted asset and official Kaggle search did not yield a G-to-structure mapping. Obtain one before treating its ranker results as independent. Report candidate coverage and conditional MRR separately.
