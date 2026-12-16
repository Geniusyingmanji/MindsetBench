# MindsetBench

MindsetBench 研究模型能否把源任务中的核心思考方法（mindset）迁移到远域任务，帮助完成更深的建模、推理与方案设计。

领域、文体和任务形式的变化衡量迁移广度；形成解释、生成策略、验证方案并根据证据修订衡量思考深度。
源题可以帮助解出整题、只改善部分步骤，也可以仍不足以解决目标；不为制造迁移收益而修改评分。

## 主动学习开发集

[反例学习100](data/counterexamples/README.md) 提供50组双世界、主动测试、反馈更新和重排字段迁移。每组一侧证实原假设，另一侧证伪。该开发集不计入已校准研究集。

[统一运行器](docs/UNIFIED_LOCAL.md) 支持离线计划、模拟执行、显式启用的在线实验与断点续跑。[组合实验](docs/COMPOSITION.md) 和配对实验的生成工具可在本地创建独立样本，仓库不包含私有题面快照或实验数据库。

## 当前任务（2026-09-12）

筛选后保留3道可执行题，另有20道开放候选，覆盖12个开放目标家族，包含同家族的深度变体。
这不是23道已认证高难题。两条轨道分别评分，不混算正确率；入口见[研究索引](data/research-tracks.json)和[可执行研究集](data/manifests/current-research.json)。

| 方向 | 数量 | 通俗 case | 要增加的思考深度 |
| --- | ---: | --- | --- |
| 巡展退展干预 | 1 | 资助哪几家机构，才能阻止其他机构接连退出？ | 多情景传播、规则不确定性与稳健方案验证 |
| 文学节协作试探 | 2 | 试探没有问出新信息，为什么仍可能值得做？ | 逆推机制，同时追踪信息与状态，再优化撤补后的成本 |
| 公共评价与档案表征 | 4 | 投诉少了是否真修好了？档案标签为何改变资源机会？ | 界定问题、追踪记录过程与设计查证 |
| 文化解释与协商制度 | 4 | 同一句话是否代表同一种传统？方案改了，旧赞同还能算吗？ | 生成竞争解释与规则，检验其适用边界 |
| 文学解释与教育延续 | 4 | 谁在承诺？学会了提问，还是只学会照着问？ | 跨情境创作、区分机械照做与可修订能力 |
| 概念建构与规范修复 | 4 | 为证明修复成功，会不会再次要求别人交出决定权？ | 自定目标与核验标准，让原则约束实际处置 |
| 史学解释与批评规范 | 2 | 分灶是否结束互助？改了稿是否就回应了批评？ | 解释单位、可质疑的标准与针对保留主张的反例 |
| 翻译模型与集体归属 | 2 | 一个词是否处处同义？一起演出能否授权未来的“我们”？ | 比较解释模型，交付不越过证据和授权的作品 |

开放题不只要求写分析：模型必须交付实际译文、公众说明、活动材料或执行条款；收到固定第二批证据后，回看原稿和封存案例，同步修订解释与成品。
允许有实质内容的有限目标和多种合理方案，不把“没有唯一答案”或“不能保证一切”自动判错。
更多通俗解释见[38个案例](docs/cases.md)，完整模型输入见[评测示例](docs/test_example.md)。

## 评测快照

以下均为GPT-5.6-sol开发集校准结果，不是正式留出集结论。最新计数来自[9月12日只读核对](data/evaluations/depth-open-20260912-progress.json)。

### 可执行题：238次评测

| 当前保留题 | 无源 | 有源 | 结果说明 |
| --- | ---: | ---: | --- |
| 进阶巡展，16384输出预算 | 4/5 | 2/5 | 存在真实方案验证错误；样本不足以认定负迁移 |
| 文学节复位版 | 3/5 | 3/5 | 两条件均4/5找到最优方案，部分整题失败来自成本报告错误 |
| 文学节不复位版 | 0/5 | 0/5 | 干扰／双参考也各0/5；四条件方案成本12–20，最优为11 |

文学节四条件40份回答均无格式失败或截断，机制数量、反例和全分支可执行性全部通过，难度主要在策略优化与成本验证。
另20次正确／错误方法提示诊断也已完成，不复位版仍均0/5；尚未观察到源题或正确方法提示稳定解锁难题。
详情见[文学节报告](docs/DEPTH_PERFORMATIVE.md)和[完整迭代结果](docs/DEPTH_ITERATION.md)。

前三批10道可执行深度实例中，9道已退出当前研究集：基础巡展、遗稿修复、住房建模、分区预算与史料查证没有提供足够的冷启动语义难度。
仅有JSON括号错误的题也退出高难集，冻结题面和原始成绩保留供复现。更早6道浅层边界题及专用实现已删除，可从Git恢复；依据见[构造与清理记录](docs/DEPTH_FRONTIER.md)。

### 开放题：264阶段、131份完整两阶段作答

翻译／集体归属补测24/24阶段已于9月11日14:32完成，与原批合计每题无源／有源各5份完整作答，两阶段输出预算均为16384。
目前文学／教学、概念／修复、史学／批评、翻译／集体归属共8道候选达到这一采集下限。
本次保存了[补测全部原文](data/evaluations/depth-open-interpretation-confirm-20260911-collected.json)和[同配置合并结果](data/evaluations/depth-open-interpretation-confirm-20260911-pooled.json)，没有重发请求。

采集完成不等于难度评审完成：独立语义评分仍为0。263份非空阶段回答中，已有记录的作者审读覆盖240份，补测另23份待语义审读；旧1份空白截断原样保留。
作者诊断观察到有效自纠和有限保障，也发现反例打错主张、查证对照与宣称不一致、最终成品遗漏关键材料等局部问题，不将这些标签直接换成整题错误率。

当前尚无已校准、可支持稳定正迁移结论的高难子集。网关移除了请求中的temperature，实际采样与seed支持未知；五份返回也不自动等于五份独立抽样。
下一步优先完成独立语义评审，并区分“源题明显有益、只帮助局部、仍无法解决”的难度层次。[评审交接](docs/OPEN_REVIEW_GUIDE.md)

## 如何评测

可执行题包含源题及解答、目标题、表面相似但结构不同的干扰题，以及语义验题器：

| 条件 | 模型输入 |
| --- | --- |
| target-only | 目标题 |
| with-source | 源题与解答＋目标题 |
| with-lure | 干扰题与解答＋目标题 |
| with-both | 两个参考任务，顺序盲化＋目标题 |

还支持H0–H5提示阶梯、正确／错误mindset、随机source等诊断条件。评分接受不同有效解法，分别报告整题成功、语义分项、可执行性和成本，不直接平均不同任务的性能单位。

开放题目前只比较无源／有源：先提交初稿，再提供冻结的新材料和原稿，请模型修订。六项公开标准是问题界定、证据、竞争解释、查证、决策和修订；题面、回答与评审表可只读导出，不自动生成语义分数。
当前仍是固定证据的两阶段协议，不是模型主动查询、环境按查询返回反馈的在线active learning。
迁移距离与难度分开记录，作者暂定L3／L4标签不等于实测难度或独立距离认证。

## 本地验证

需要Python 3.11+：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python scripts/build_depth_frontier.py --check
.venv/bin/python scripts/build_depth_allocation.py --check
.venv/bin/python scripts/build_depth_archive.py --check
.venv/bin/python scripts/build_depth_performative.py --check
.venv/bin/mb validate data/manifests/current-research.json --strict-v1
.venv/bin/mb verify all --dataset data/manifests/current-research.json
.venv/bin/pytest -q
.venv/bin/ruff check .
```

本次全仓593项测试通过，Ruff、构造同步与当前3题验题通过。软件测试覆盖构造、验题、提示回放、结果绑定和评审工具，不代表模型答对数量或独立人文语义评分。

## 运行模型评测

Matrix凭据通过`MINDSETBENCH_API_KEY`提供，不写入仓库。以下是新的本地开放题实验；启动前检查没有其他校准队列运行，不复用已有冻结实验ID改变配置。

```bash
.venv/bin/python scripts/run_depth_calibration.py \
  --open-suite data/open/depth-open-interpretation2.json \
  --database artifacts/runs/local-interpretation.sqlite \
  --experiment-id local-interpretation-v1 \
  --model gpt-5.6-sol --conditions target-only with-source \
  --samples-per-item 2 --max-output-tokens 16384 \
  --concurrency 2 --request-timeout-seconds 480 --max-retries 1
```

上述实验计划16阶段，脚本共用运行锁并支持按原配置断点续跑。先加`--validate-only`可离线检查；`--export`只读导出已有回答，不发模型请求。
可执行题复现见[文学节报告](docs/DEPTH_PERFORMATIVE.md)。SQLite、虚拟环境和本机缓存保持在忽略目录，发布的题面、计划、回答JSON与汇总在`data/`中。

## 文档入口

- [通俗案例](docs/cases.md)／[实际输入与评分示例](docs/test_example.md)
- [最新补测](docs/OPEN_DEPTH_INTERPRETATION_CONFIRM.md)／[总体实测](docs/DEPTH_ITERATION.md)／[题库状态](data/CASE_STATUS.md)
- [开放任务协议](docs/OPEN_DEPTH.md)／[独立评审指南](docs/OPEN_REVIEW_GUIDE.md)
- [总体计划](PLAN.md)／[任务规范](docs/SPEC.md)／[远域协议](docs/FAR_TRANSFER_PROTOCOL.md)
- [历史校准复盘](docs/far50-calibration-report.md)／[研究轨道索引](data/research-tracks.json)
## 迁移能力开发集（2026-12-16）

以下模块独立于下方研究快照，均未完成真实模型校准。不要将任务实例、题对和重复实验条件相加作为独立题数。

| 入口 | 研究问题 | 规模 |
|---|---|---|
| [Lenses](data/lenses/README.md) | 能否自己找出有用的源题，选对后能否用于解题？ | 12类思维，48个图式，192道目标 |
| [Recognition](data/recognition/README.md) | 能否直接辨认同构、建立映射、按结构分组？ | 489条自动评分输入，另有72条自由归纳 |
| [Ultra](data/ultra/README.md) | 能否随关键前提或临时规则变化而调整？ | 8组配对题；独立规则实验24组，每组6条件 |
| [CrossMind](data/crossmind100/README.md) | 同一种思路能否迁移至代码、视觉、交互和开放任务？ | 100个目标，20个设计图式 |

## 研究快照（2026-09-12）
