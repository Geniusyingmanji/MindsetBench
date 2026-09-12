# 开放题独立评审交接

样本收齐、作者读过、表格生成，都不等于独立语义评审。现有六道候选已达到无源／有源各5份完整作答：概念边界、规范修复、文学改写、教学延续新版，以及史学解释／批评规范。三组同配置补测均已收齐并完成作者审读，独立人工评分仍为零。

## 给评审者什么

只交付对应的隐藏条件评审包及空白表。评审包含冻结的目标材料、六项公开评分锚点、初稿和修订，不含独立source输入、私有作者校准或作者诊断。回答本身仍可能提到source，不能称为完美盲评。

先独立阅读第一阶段材料和初稿，再阅读第二批材料与修订。不能用第二批知识追溯要求初稿已经知道，也不能把后来修订写成原先就正确。多个合理理论、价值排序和有限目标均可成立。

每个episode按framing、evidence、alternatives、inquiry、decision、revision六维分别给0—3分；逐维写理由，并分别摘录初稿与修订的原话。不要按文采、篇幅、术语命中或是否符合作者偏好评分。

重点区分：记录与解释、预算与语义、完整规则与表面填表、保留主张与已经放弃的更强主张。有限保障可以有效；只反驳更强主张不一定反驳有限保障。争议应写入contested_points，不强行压成整题对错。

## 空白表如何生成

示例是已经完整采集的文学／教学补批，仅本地只读，不访问API或凭据：

```bash
.venv/bin/python scripts/prepare_open_review.py \
  --database artifacts/runs/depth-open-inquiry-confirm-gpt56-20260910.sqlite \
  --experiment-id depth-open-inquiry-confirm-gpt56-20260910-r2
```

工具向标准输出打印JSON列表，不自动保存或改写数据库。原批和补批须分别生成，并随各自评审包一起交付，不能只审补批或挑选作者指出问题的回答。

每项已绑定episode和三项哈希，不要修改这些绑定字段。以下字段必须由实际评审者填写：

- reviewer_id：本人可追溯的评审编号；
- role：真正独立于构造的人工评审者可如实填写independent-human；作者诊断为author-diagnostic。模型生成的评语不能伪装成人工独立评审；
- score、rationale、initial_quote、revision_quote：逐维填写实际判断与原话；
- contested_points：保留不同解释、无法裁定之处或需要仲裁的问题。

空白表的身份、角色和分数默认null，引文和理由为空，故意不能通过正式评审校验。不要为了使程序通过而统一填0或伪造评审者。若读过条件标签或作者诊断，应如实说明暴露情况；condition_label_hidden只表示直接条件标签是否隐藏，不证明认知上盲化。

## 填好后如何检查

将实际填写的JSON列表另存为自己的文件，再运行：

```bash
.venv/bin/python scripts/check_open_reviews.py \
  --database artifacts/runs/depth-open-inquiry-confirm-gpt56-20260910.sqlite \
  --experiment-id depth-open-inquiry-confirm-gpt56-20260910-r2 \
  --reviews /absolute/path/to/completed-reviews.json
```

该工具只校验完整作答、哈希、逐阶段原话和重复身份，汇总各维分歧；不替人仲裁，不生成整题正确率，也不能自动核实一个人是否独立。双人独立复核有分歧时保留双方判断，再进行有记录的仲裁。尚未确定并验证整题判定规则前，不以六维总分任意制造超过80%的删题结论。

## 已收齐题目的成对入口

| 题目 | 原批报告 | 补批报告 |
| --- | --- | --- |
| 概念边界／规范修复新版 | [原批](OPEN_DEPTH_CONSTITUTIVE.md) | [补批与合并](OPEN_DEPTH_CONSTITUTIVE_CONFIRM.md) |
| 文学改写／教学延续新版 | [原批](OPEN_DEPTH_INQUIRY.md) | [补批与合并](OPEN_DEPTH_INQUIRY_CONFIRM.md) |
| 史学解释／批评规范 | [原批](OPEN_DEPTH_SYNTHESIS.md) | [补批与合并](OPEN_DEPTH_SYNTHESIS_CONFIRM.md) |

本指南没有聘请评审者或向外发送任何材料。它只补齐交接步骤，独立评审数量须以真实返回且通过来源校验的记录为准。
