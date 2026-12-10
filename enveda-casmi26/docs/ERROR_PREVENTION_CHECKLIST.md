# Project Error Prevention

## 2026-12-10: Preserve notebook source representation and avoid stdlib shadowing

- First E123 build exited 1 before package/scientific work: local `inspect.py` shadowed Python inspect during NumPy import. Renamed to `inspect_p3.py`; no dependency change.
- Second build exited 1 at raw-byte restoration: actual cell source was str, but the setter converted it to a list. Only an unpushed E1 draft existed. Preserve the original str/list type; retain invalid draft under the task's `failed_build/`.
- Final command `EnvedaCASMI2026/.venv/bin/python records/task-inbox/casmi26-e123-build-push/build_verify.py` exited 0: E1 restored bytes match P3; E1/E2/E3 45/47/46 checks passed. Full failure/success commands and logs: `../records/task-inbox/casmi26-e123-build-push/events.jsonl` and `evidence/build-verify*.log`.
- P3 native-tail actually already starts at rank 2 and accepts any one supporting engine. Inspect the real source before applying a requested relaxation; E3 is a 10% cap candidate, with further coverage widening explicitly unfulfilled. A documentation patch also failed on an assumed header; reading the actual header resolved it without partial writes.

## 2026-12-09: Check JSON types before package mutation

- **Observed/root cause:** first P3 build compared actual JSON boolean `is_private` against string `'true'`; exit 1 after creating its own empty directory, before writing notebook/metadata or scientific calls.
- **Repair:** use `is True`; validate first, then create package. Removed only this newly-created empty directory with `rmdir` (exit 0). Build, 53-check synthetic verification, and independent delivery review exited 0. No push or model inference occurred.
- **Evidence:** `../records/task-inbox/casmi26-p2-p3-build/events.jsonl`, `p3-build.log`, `p3-build-fixed.log`, `p3-verify.log`, `delivery-review.log`. Read actual producer types before defining validators.

## 2026-11-26: Verify comparable submission rows before Top-25 statistics

- **Observed:** the first v7 difference audit stopped at its 25-candidate assertion for the public477 reproduction CSV; no audit report was written by that attempt.
- **Cause and impact:** the file has 12 genuine 25-candidate rows and 388 single-`CCO` placeholders. Treating every row as a complete ranking would make 400-row Top-1/Top-25 agreement misleading and could falsely explain the public-score gap.
- **Repair and evidence:** `outputs/v7_plan_20261126_01/audit_diff.py` classifies placeholder rows first and compares the 12 valid rows separately; the corrected run exited 0 and wrote `diff_audit.json` with per-row results and input SHA. Check per-row list cardinality and placeholder semantics before comparing submissions.

## 2026-11-19: Read candidate tuple shape before a new probe

- **Observed:** the first GLACIER margin probe exited while unpacking `a_top25` entries as two values; no scoring or report occurred.
- **Cause and impact:** frozen candidate entries have more than two fields, while the new probe used two-value tuple unpacking. The fault was confined to input parsing.
- **Repair and evidence:** the probe now indexes the documented key and score positions (`item[0]`, `item[1]`); `.venv/bin/python src/glacier_margin_probe.py confirm` exited 0 and wrote `outputs/glacier_margin_20261119_01/confirm.json`. Inspect one actual producer row before coding a new consumer of frozen candidate records.

## 2026-11-19: Use the repository Python for S1 scoring probes

- **2026-12-09 recurrence:** local P3 dependency discovery used AI Python and failed importing pyarrow (exit 1, before scientific work); project `.venv` supplied pandas/RDKit/pyarrow without installation. Subsequent `build_p3.py`, `verify_p3.py`, `review_delivery.py` exited 0. Exact observed probe and correction evidence: `../records/task-inbox/casmi26-p2-p3-build/failure_notes.md` and `events.jsonl`. Keep registered Kaggle CLI environment separate from project offline test environment.

- **Observed:** a new precursor-window probe stopped before reading or scoring data when launched with the other competition's Python: first `pyarrow` was missing, then a dependency path supplied PyArrow but its RDKit version failed the official `2026.03.3` check. Neither attempt produced a scientific result.
- **Cause and impact:** the launcher used `/home/yuanyn/jyx/Competition/AI/.venv/bin/python` instead of this repository's registered `.venv/bin/python`.
- **Repair and evidence:** rerunning with `.venv/bin/python src/precursor_window_probe.py --output outputs/precursor_window_20261119_dev_01` exited 0, replayed all 64 baseline Top25 lists, and wrote the paired report. Use this repository's `.venv` for S1 scoring; the separate candidate-generator and ICEBERG environments retain their own pinned entrypoints.

## 2026-11-19: Kaggle dataset download omits publisher metadata

- **Observed:** the first full-file ICEBERG package check failed on `dataset-metadata.json`; all 39 downloaded model, code and wheel files matched `MANIFEST.json` byte counts and SHA256. The Kaggle CLI `datasets download --unzip` had exited 0; no model inference had started.
- **Cause and impact:** Kaggle's downloadable dataset archive did not include the publisher's metadata file listed in the publisher manifest. `ice_runner.py` and `fuse.py` do not reference that file. This is a packaging difference, not a model-file mismatch.
- **Action and evidence:** retain the failed preflight result, verify every actual inference file against the manifest, and document this one explicit omission; do not weaken checks for weights or code. The 39-file check found no other missing or mismatched files.

## 2026-11-19: Respect simulator adduct coverage during input preflight

- **Observed:** the first ICEBERG input preparation stopped before writing an input because 12 of 128 frozen control queries had no spectrum in the runner's positive `[M+H]+`/`[M+Na]+` coverage. No model inference ran.
- **Cause and impact:** the preflight incorrectly required every evaluation molecule to have a covered spectrum, although the runner explicitly leaves unsupported molecules unscored. This was an input-contract error, not missing source data.
- **Repair and evidence:** the corrected preparation keeps all 128 controls, passes an empty spectrum list for unsupported cases, and reports 116 covered queries, 649 covered spectra and 2,760 same-formula candidate SMILES in `outputs/orthogonal_simulator_20261119_01/confirm_probe/prepare.json`. Keep unsupported molecules at their frozen baseline rank in the overall metric; report simulator coverage separately.

## 2026-11-19: Join evaluation spectra from the actual candidate IDs

- **Observed:** the first bond-fragment probe reported exactly zero rank changes on 128 confirmation controls; 125 truth fragment scores were zero. The report is marked invalid in `outputs/bond_fragment_20261119_01/INVALID.md`.
- **Cause and impact:** the probe selected spectra with the old fold confirmation ID file while evaluating a different campaign's confirmation candidates. The join silently yielded no spectra for those candidates; no model or submission used the invalid result.
- **Repair and evidence:** `src/bond_fragment_probe.py` now derives needed IDs from the candidate records and requires a usable spectrum for every evaluation query. The corrected `outputs/bond_fragment_20261119_02/report.json` has nonzero confirmation rank changes and its source/input SHA values. For cross-campaign comparisons, assert complete join cardinality before scoring.

## 2026-11-19: Candidate generator needs the existing Parquet dependency path

- **Observed:** the first local campaign generator stopped while opening `query_features.parquet` with `ImportError: Unable to find a usable engine`; it did not create a candidate row or reach model inference.
- **Cause and impact:** the selected `mypoltype2` Python has pandas and torch but lacks `pyarrow`; this project's earlier fold0 dependency directory contains it. The campaign's first attempted confirmation run produced no scientific result.
- **Repair and evidence:** launch generator and queue with `PYTHONPATH=outputs/fold0_fp_prior_validation_20261110_01/pydeps`; a direct import/read check succeeded, and the restarted generator is writing resumable candidate rows. Preflight file-format modules using the project's registered dependency path before the next Parquet-backed run. The global checklist's 2026-11-09 Parquet item records the same environment-level cause.

## 2026-11-19: Fixed-candidate replay must preserve empty lists

- **Observed:** the first candidate-fusion replay filled a short pool-only list with PubChem candidates, falsely giving the pool-only OOD baseline nonzero recall. Its report and group rows are retained under `outputs/candidate_fusion_20261119_01/invalid_first_pass/`; they are invalid results.
- **Cause and impact:** the list builder applied a common fill rule to policies with different semantics. No training or Kaggle submission used the invalid output.
- **Repair and evidence:** `evaluate.py` now keeps `pool25` strictly pool-only and asserts that replayed `pool20_pc5` exactly matches all 257 frozen confirmation `b_top25` lists. The corrected `report.json` has OOD `pool25` MRR 0 and the replay exits 0.

## 2026-11-19: PubChem shortlist can be empty

- **Observed:** the first adaptive-gate run exited on `assert pc`; confirmation query IDs 706, 197434 and 206056 have `n_window=0` and an empty PubChem shortlist. No report was written by that attempt.
- **Repair and evidence:** `adaptive.py` assigns an empty shortlist a score gap of negative infinity, so it follows the pool-side policy. The rerun exited 0 and wrote `adaptive_report.json`. Check actual candidate-list cardinality before defining any score-gap or list-fusion rule.

## 2026-11-19: Skip empty Parquet selections before `take`

- **Observed:** the first collision-energy probe failed in PyArrow `RecordBatch.take` with `ArrowNotImplementedError` for input types `(string, null)` when a batch contained no target-source rows. It stopped before scoring and wrote no output report.
- **Cause and impact:** an empty Python index list became a null-typed Arrow index array. No scientific result was produced by that attempt.
- **Repair and evidence:** `src/collision_energy_probe.py` now skips batches with no selected indices. The rerun exited 0, replayed all 64 baseline Top25 lists exactly, and wrote `outputs/collision_energy_20261119_01/report.json`.

## 2026-11-19: Exact baseline replay must reuse the original vector

- **Observed:** the first channel-weight probe stopped at `Baseline vector replay differs for q000` before scoring or writing a report.
- **Cause and impact:** scaling the nominal 70/30 vector and normalizing it again introduced floating-point differences. The frozen baseline had not changed; no scientific result was produced by that attempt.
- **Repair and evidence:** `src/channel_weight_probe.py` returns the original vector for 70/30. The rerun exited 0, replayed all 64 frozen baseline Top25 lists, and wrote `outputs/channel_weight_20261119_dev_01/report.json`. Reuse the exact baseline calculation when an identity control is required.

## 2026-11-26: Fold1 ranker feature worker environment and notebook Numba cache

- **Observed:** the first feature worker failed during FPNet model loading with `AssertionError: Torch not compiled with CUDA enabled`; no query feature was written. The first confirm worker then failed at its first spectral call while restoring a Numba disk cache for functions extracted from an `.ipynb` (`AttributeError` in `importlib.import_module(None)`). The immediate cache fix failed before library loading with `TypeError: required field "lineno" missing from expr`.
- **Cause and impact:** this project's `.venv` has CPU-only PyTorch; an extracted notebook function lacks a stable importable module identity for Numba's disk cache. Replacing an AST decorator value also needs location metadata. The failed attempts created no scientific feature artifact; logs remain in `outputs/v7_plan_20261126_01/features_train.log` and `features_confirm.log`.
- **Repair and evidence:** use `device="cpu"`; set `cache=False` on extracted Numba decorators and call `ast.fix_missing_locations` before compilation. The resumed train worker wrote query features; the restarted confirm worker loaded the masked reference library and proceeded to scoring. Retain per-query files for bounded resumption.

## 2026-11-26: Fold1 ranker candidate metadata and empty mass windows

- **Observed:** confirm feature computation stopped at PubChem key `CRLSOMLCZFCGQS` because the prior metadata cache did not include every frozen `b_top25` candidate. Later, a training worker stopped at query 221097 because the reduced pool contained no candidate within either the 10 or 30 ppm mass window. Both failures occurred before writing the affected query feature; completed per-query files remained valid.
- **Cause and impact:** the metadata cache covers earlier consumers, not necessarily every candidate in the frozen confirm file; pool-only mass windows may legitimately be empty. Neither condition indicates that a fingerprint or candidate should be invented.
- **Repair and evidence:** `recover_pubchem_meta.py` recovered 23 confirm structures from each query's frozen PubChem window and recorded candidate SHA in `pubchem_meta_confirm_recovered.json`. The feature worker now writes an explicit zero-row 27-column training file for a true empty pool window, with zero contribution to model fitting. The high shard resumed from existing per-query files; `features_confirm.log` and `features_train_high.log` retain failure and continuation evidence.

## 2026-11-26: Frozen evaluation candidate sets can be empty

- **Observed:** the v7 confirm feature worker stopped at query 231862 with `No candidates for query`; its frozen `b_top25` is genuinely empty. The failure occurred after other query feature files were committed but before any ranker fit or confirm scoring.
- **Cause and impact:** the feature worker handled empty training mass windows but wrongly rejected an empty fixed evaluation list. The v6 evaluator had already allowed this query and scored its reciprocal rank and coverage as zero.
- **Repair and evidence:** the feature worker now writes a zero-row 27-column file for an empty evaluation list, and prediction skips model inference for zero rows. The original candidate list remains empty. Resume uses already committed per-query features; see `outputs/v7_plan_20261126_01/features_confirm.log` and the frozen candidate row. Check completion and v6 replay before accepting confirm results.

## 2026-11-26: Local ranker dependencies absent from core environment

- **Observed:** the first v7 ranker training invocation stopped at import with `ModuleNotFoundError: joblib`; no model fit began. The project `.venv` lacked `joblib`, `scikit-learn`, and its `threadpoolctl` dependency, although the existing `src/local_ranker_probe.py` used them.
- **Cause and impact:** `requirements.txt` pinned core data packages but did not list the ranker stack. Feature artifacts were unaffected.
- **Repair and evidence:** installed pinned `scikit-learn==1.8.0`, `joblib==1.5.3`, and `threadpoolctl==3.6.0` in the project `.venv` without changing NumPy/SciPy; a direct HistGBM import succeeded, and the pins were added to `requirements.txt`. The preflight failures are recorded in `outputs/v7_plan_20261126_01/ranker_train_preflight_failure.txt`; verify the model training receipt before accepting the training run.

## 2026-11-26: Fold1 ranker calibration changed frozen retrieval order and GL metadata

- **Observed:** the first v7 confirm replay kept the v6 baseline at MRR 0.543209 but the new ranker path scored 0.463188. A confirm-only zero-weight FPNet diagnostic scored 0.429593 when candidates were globally sorted and recovered PubChem structures were supplied to GLACIER.
- **Cause and impact:** `dual_gate_rerank` retains the current candidate slots while reranking within formula groups. Global score sorting moved PubChem candidates ahead of the frozen pool-first source order, and newly recovered metadata changed GL group membership. The apparent ranker effect therefore mixed changes in candidate order and metadata contract.
- **Repair and evidence:** the formal scorer now preserves pool-before-PubChem order, uses the v6 metadata for GL grouping, and combines the FPNet raw score with the centered mode-selected HistGBM logit. The confirm zero-weight, tau=10, lambda=0.5 replay returned exactly the v6 MRR 0.543209; the frozen confirm selection is recorded in `outputs/v7_plan_20261126_01/confirm_selected.json` and `frozen_recipe.json`. Preserve candidate source placement and metadata identity when comparing rerankers.

## 2026-11-26: Concurrent final feature workers exhausted launch-time headroom

- **Observed:** four final feature shards started together; shard 1 was killed with exit code 137 while the other three kept writing per-query features. During startup, available memory fell to about 6 GiB and swap usage rose. No final score was produced. Kernel logs were inaccessible, so the precise killer is unconfirmed.
- **Impact and action:** each shard independently loads the 2.54-million-spectrum reference and compiles the O4 functions. Keep completed atomic query files, let the surviving shards finish, then resume shard 1 alone; do not treat a worker PID as evidence that all shards were admitted safely. The failure and resume are recorded in `outputs/v7_plan_20261126_01/features_final_shard1.log` and the final feature file count.
# 2026-12-09：后台监控存活判断

- 观察：一次独立 `/proc/<pid>`/`ps` 查询未见 watcher，初步误判退出；随后独占锁仍被持有、同一 PID 的状态持续按分钟刷新，并在交付检查中再次可见该进程。没有重启、没有重复提交，也没有科学计算失败。
- 原因边界：已证实错误是把单次进程不可见当作死亡充分证据；本轮未证明操作系统层面不可见的原因，不推断为 namespace 或容器问题。
- 防复发：后台任务判断须交叉核对 PID/start_ticks/boot_id/命令行、非阻塞锁和连续新鲜心跳；证据矛盾时先定位，不凭 PID 查询结果启动第二个控制器。
- 验证：`records/task-inbox/casmi26-pull-0531/evidence/delivery-check-1.log`，执行 `AI/.venv/bin/python records/task-inbox/casmi26-pull-0531/verify_delivery.py`（经 run.py 留证），退出 0；身份和心跳在 `delivery_verification.json`。本条不宣称远端推理或评分成功。


## 2026-12-09：Kaggle push 的退出码与后台状态须分别验收

观察：P2a push CLI 退出 0，正文却为 `Maximum batch GPU session count of 2 reached`；P3 正文确认 v1 成功。启动门因 P2a 缺成功响应退出 1，未派发。拆分启动后两个 watcher 的首个 status 均以 `kernels.get` 拒绝退出 1；P3 相同命令复核仍退出 1，不带版本路径也拒绝。此前 P1 status 成功不足以证明稍后仍有权限；远端拒绝的底层原因未确定，不能解释为凭据失效或 slug 错误。

影响与防复发：两个 watcher 都已退出，不能凭 Popen 的 PID 声称接管成功。最终同时核对 /proc 不存在、锁已释放、blocked 心跳与异常记录；未产生提交 intent，未重发 push。P2a 容量条件未满足时保持未完成；P3 成功推送保留，不重推。状态恢复后先重新核验权限、远端版本及提交身份，再接续。

本轮脚本问题：repair.py 的说明写入变量 T 未定义导致退出 1；之前两项代码修改已落盘，没有模型调用或派发。修正 T 为 TASK 并单独补齐说明，未重放变更。启动失败不自动等于未产生副作用，须按日志逐项核实。

证据：`records/task-inbox/casmi26-p2a-p3-push/events.jsonl`、两个子目录的 `events.jsonl`、`watch_failure.json`；`final_review.py` 退出 0，仅证明失败状态、锁释放、包 SHA 未改及提交 -k 为 owner/slug，不证明任务验收。完整报告见该任务 `REPORT.md`。
