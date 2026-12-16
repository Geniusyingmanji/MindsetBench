# CPU 离线构造与统一运行

在仓库根目录运行，先安装项目开发依赖，或在 PowerShell 设置 `$env:PYTHONPATH='src'`。无需 GPU。本次在本机生成的 `artifacts/paired-v2/` 和 `runs/` 均由 Git 忽略。试做看 quiz.md，审校看 review.md；manifest.json 含种子、各类数量、淘汰计数及题库 SHA256。不要把答案文件或种子当作模型输入。

## 新题

```powershell
python scripts/paired_worlds.py --seed 8731 --out artifacts/other --check
python scripts/paired_worlds.py --seed 8731 --out artifacts/other
```

不加 `--check` 时必须使用尚不存在的目录。每份192个目标，即12种机制各8对，不是192个独立机制。给定相同 Lenses 源库、代码和种子可重建。示范复用公开库，不能直接宣称私有图式留出。题面为受控合成，组内共享结构，业务背景不是学科深度的保证。

| 图式 | 配对改变的条件 |
|---|---|
| 间隔选择、外部性、扩散 | 首尾相接、受损者否决权、严格超过与达到 |
| 证据、工期、身份 | 复制来源、删除依赖、全局排他 |
| 动态平衡、判别、缓存 | 更新次序、漏判损失、命中刷新 |
| 序贯博弈、覆盖、反事实 | 谁先行动、冗余要求、维持结论的最低链数 |

每侧独立会话，均测 alone/source/foil。both 为同一条件下两侧均正确的配对比例；probe_rate 是命中另一侧答案的比例，不是已证实的错误动机。仅保留条件改变后完整答案不同的实例，故不能据此评估对无关变化的稳定性。规则模块另测不相关干预。两套算法共享输入参数，不能取代专家审查。按家族切分，不按行切分。

## 运行

额外模块：`--suites counterexamples` 为[反例学习](../data/counterexamples/README.md)，每轮400次。`--suites composition` 为[组合实验](COMPOSITION.md)，本地生成后每轮480次。下面的五套示例不包含这两套。新克隆请先运行生成脚本创建 paired 或 composition 数据，再显式选择相应模块。

```powershell
python scripts/experiment.py plan --suites paired lenses recognition rules ultra
python scripts/experiment.py mock --suites paired lenses recognition rules ultra --db runs/check.sqlite --limit 50
python scripts/experiment.py mock --suites paired lenses recognition rules ultra --db runs/check.sqlite --limit 3000 --report runs/check.json
```

`plan` 为默认模式，不调用模型。`mock` 固定输出 A，仅检查流程。五套每模型每轮合计2233个逻辑请求：576、960、489、144、64。只用公开部分时省略 paired。`--paired` 可指定其他本地快照。跨轮分别报告，不把多次采样视作独立题目。当前只接文本协议，不把图像或开放语义题强制转为精确匹配。

要使用现有兼容端点，显式设置环境变量 `MB_ENDPOINT`（完整 chat completions 地址）、`MB_KEY`，再调用 `python scripts/experiment.py live --suites rules --models MODEL --limit 10 --tokens 512 --db runs/real.sqlite`。远程仅允许 HTTPS，本机回环可用 HTTP。live 会向指定服务发送题面，可能计费；私有题须事先确认端点。多模型用空格分隔，共用同一服务。`--repeats`、`--seed` 可指定重复与种子，服务可能不支持指定参数。`--limit` 是本次启动新增逻辑调用上限，不是金额、HTTP 尝试次数或跨次总限额。底层参数协商可能重发。没有配置密钥也能进行离线演练。

SQLite 保存请求、原始回答、模型、条件和用量。一库一次实验，单进程运行。保持相同参数和数据重启，可调高调用限额；已完成记录不重复请求。不同快照或提示哈希不一致则拒绝混跑。若请求后、保存前进程终止，最后一次可能需要重发。报告文件不覆盖。`complete=false` 可能是预算用尽或 Lenses 首轮未产生合法字母；后者记录错误编号，整轮不生成第二阶段，不偷偷猜选项。`missing_usage` 非零时用量只是已知部分。结果未经真实模型与独立语义校准，不作论文结论。
