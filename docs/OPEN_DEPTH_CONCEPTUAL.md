# 开放深度第五批：自己构造概念，再让作品承担它

2026-09-09。新增两种目标家族，见[冻结题面](../data/open/depth-open-conceptual2.json)。
源题沿用上一批材料暗纹、拼板形成与维持的已解参考，公开六维锚点也不变；不覆盖旧题。
它们不是对上一批只改一个因素的实验，不据此单独估计难度变化。

## 27. 同一句话换个地方说，还是同一个人的承诺吗？

`OPEN-VOICE-TRANSPOSITION-01`：材料暗纹成因 → 文学解释与跨文体改写。

一页短剧写着“我们回来了”，门外的人却要求把“我们”留在门槛上。末行没有说话者，
排练本加过角色名，宣传又删掉异议，把它说成一家团聚。相同词句未必承载同一种关系。

模型要自己提出两种竞争读法，选一种，实际写出车站失物处的播报和私人短信。
两种文体差别很大，但必须能说明保留了什么；还要做只小改一处就损害该关系的反版本。

第二批材料加入领物条、后添引号和一次固定顺序的试读，不能简单推出唯一作者意图。
场地也改成纯纸面：演员换位、语气和木牌交接都消失。若作品原来依靠这些线索，
只补一段理论说明没有用，因为观众不读编辑说明。模型要让成品自己承担解释。

## 28. 唱得一模一样，和真的把一堂课传下去，是一回事吗？

`OPEN-PRACTICE-CONTINUITY-01`：拼板形成与维持 → 教育史与文化实践。

“问路歌”一百年间换过歌词、教师和形式：有人恢复原词原衣，有人不唱旧歌，却会互换路线、指出错误。
模型要自己决定延续的是哪种关系，比较不同标准如何改变具体判断，并真的设计展签和两张教学卡。

新材料让简单归类变得不稳：旧展演也可能当场纠错；线上纠错有一部分是模板，但另有真人修改的录屏；
传统带课人也会被新人的问题推动改课。这些都不能单独证明谁更真实、哪种教学造成了能力。

模型要用同一核心关系生成不同情境，处理只参加后半场的人，并说明什么表现会反驳自己。
允许重视谱系、功能或社会承认等不同标准，但不能靠“都很好”回避分类代价。

## 构造核查与边界

新增10项离线检查，开放相关64项已通过。检查涵盖同一观察对应不同关系、关系保留的重命名与实质改写、
固定顺序的不可识别、引号时间的部分顺序、许可条件不等于能力充分条件、熟练旧图不等于处理新图、
混合评论来源、后到者可独立开始的可行时间安排，以及未来材料/私有校准不泄露。

这些是独立编码的局部见证，不是人文语义的形式证明，更不是独立人工判卷。
作品是否有意义、分类是否值得采用，需要逐份证据评审，不能用命中关键词或作者偏好判对错。
固定第二批材料不是真实查询反馈；当前测试的是查证设计和修订，不声称已经实现在线主动学习。

另新增只读评审包导出和8项回归检查：把SQLite中的冻结题面与回答绑定，不依赖当前题目文件；
隐藏条件元数据和私有作者校准，保留材料到达顺序、缺失状态及原文哈希。详见[评审包使用](OPEN_DEPTH.md)。
连同3项结果/重测绑定检查，全仓434项、开放相关75项测试通过；这不表示已有独立评审者。

## GPT-5.6 初筛

预注册 `depth-open-conceptual-gpt56-20260909-r1`：2题 × 无源/有源 × 2样本 × 2阶段，
8个episode、16次阶段调用；每阶段8192 tokens，seed20260909，并发2，超时480秒，最多重试1次。
初始计划为2个新候选、16新调用，当时北京时间9月9日累计计划32/160；加上后述预算重测，现本轮24、当日40/160。原计划见[预注册](../data/evaluations/depth-open-conceptual-20260909-plan.json)。

原批已保存16阶段：15份非空stop，1份教学题有源sample1修订为length、正文为空、输出用量8192。共7完整episode；空白截断不计语义错误。
全部15份非空回答已作者审读，空白记录已核查；[原始回答](../data/evaluations/depth-open-conceptual-20260909-collected.json)与[逐份诊断](../data/evaluations/depth-open-conceptual-20260909-author-audit.json)分开保留，无独立评分。

确认原进程结束后，已另ID `depth-open-conceptual-practice-gpt56-20260909-r2` 对教学题两条件各2样本、两个阶段全部以16384重测。
新8调用，本轮累计24，当日计划40/160；完整[预算重测计划](../data/evaluations/depth-open-conceptual-practice-20260909-plan.json)和[原题等同子集](../data/evaluations/depth-open-conceptual-practice-20260909-input.json)已冻结。
不只补失败样本、不接写空白正文、不改变任何原题条件。新实验曾保存2/8阶段后遇接口错误并停止；历史[部分原文](../data/evaluations/depth-open-conceptual-practice-20260909-partial.json)与[部分诊断](../data/evaluations/depth-open-conceptual-practice-20260909-partial-author-audit.json)保留不覆盖。
9月9日11时这一轮，确认进程与锁空闲后按原ID做一次有界恢复，成功补齐其余6阶段；原2份回答及哈希未变，进程正常退出。现8/8阶段、4/4完整episode，全部stop；[完整原文](../data/evaluations/depth-open-conceptual-practice-20260909-collected.json)和[完整作者诊断](../data/evaluations/depth-open-conceptual-practice-20260909-author-audit.json)已保存。无独立评分。
这次重测消除了已观察到的空白截断，但不证明更大预算有因果收益或source有效。两份回答仍在初稿和修订中漏算实施工时；另有原稿承诺漂移、卡面材料被写成实际修改事件及自造教学情境缺信息的诊断。允许合理替代解释，不把局部问题压成整题错误率。

该实验已经完成，不要再次启动。以下保留冻结复现配置：

```bash
.venv/bin/python scripts/run_depth_calibration.py \
  --open-suite data/evaluations/depth-open-conceptual-practice-20260909-input.json \
  --database artifacts/runs/depth-open-conceptual-practice-gpt56-20260909.sqlite \
  --experiment-id depth-open-conceptual-practice-gpt56-20260909-r2 \
  --model gpt-5.6-sol --conditions target-only with-source \
  --samples-per-item 2 --seed 20260909 --max-output-tokens 16384 \
  --concurrency 2 --max-retries 1 --request-timeout-seconds 480
```

本地只读评审包已生成到 `artifacts/reviews/depth-open-conceptual-20260909-review-partial.json` 和
`artifacts/reviews/depth-open-conceptual-practice-20260909-review-partial.json`；两者保留当时的不完整/缺失状态，不覆盖历史切片。
教学重测完整评审包另存 `artifacts/reviews/depth-open-conceptual-practice-20260909-review.json`；生成包不代表已评分。

## 当前观察，不是正确率

- 文学题的四份修订都把解释写进纸面成品，能够撤回木牌转移身份的强假说。但若把单方代答或“我们来签”当成有效授权/双方约定，又可能跨过自己刚强调的区分；其中一些只是在预测读者会这样误读，须保留这一可辩护解释。
- 教学题能从A/B整体二分改成具体事件判断，同时调整旧展演、模板评论和真人录屏的证据权重。部分公众展签却把卡面上的“请先问……”写成当年已经发生的询问，备忘录中的保留意见没有完整传到作品。
- 一份完整教学回答两阶段都漏算现场实施工时。它属于执行契约问题，不能直接拿来证明文化理论高难。
- 16384重测4份完整回答均已作者审读。首份无源允许完整条件分支挑战主动提问的必要性；有源一份明确承认强制提问不证明自发迁移。但每条件仅2样本，且执行/证据问题仍在，不作source或预算的因果归因。
- 新增8项回答绑定与局部核查，验证恢复未改旧答案、两张路线卡确有可行/无路情境、预约信息缺口、两种地标表达、原稿引述及工时计入；这些不评分文化意义或整题正确率。

任务仍未独立认证为高难；新问题比纯粹口号更可核查，但不应将输出更长或更多约束当成深度已提升。

```bash
.venv/bin/python scripts/run_depth_calibration.py \
  --open-suite data/open/depth-open-conceptual2.json \
  --database artifacts/runs/depth-open-conceptual-gpt56-20260909.sqlite \
  --experiment-id depth-open-conceptual-gpt56-20260909-r1 \
  --model gpt-5.6-sol --conditions target-only with-source \
  --samples-per-item 2 --seed 20260909 --max-output-tokens 8192 \
  --concurrency 2 --max-retries 1 --request-timeout-seconds 480
```

启动前检查共享进程锁及SQLite；不选择性重试、修补回答或更换运行中题面。截断须另ID成对等预算重测。
