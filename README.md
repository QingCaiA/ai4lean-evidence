# AI4Lean Evidence

AI4Lean Evidence 保存公开数学项目中指定 Lean 模块的复验记录。每次复验针对特定的源码版本和目标声明。核对一项结果时，需要同时查看命题范围、输入版本和该次运行的日志。

| 核对内容 | 资料 |
| --- | --- |
| 检查了哪些命题 | [命题与适用范围](CLAIMS.md) · [输入版本及源码清单](projects.json) |
| 试点记录与复验程序 | [本地试点记录](pilots.csv) · [审计入口](run.py) · [CI 配置](.github/workflows/evidence.yml) · [GitHub Actions](https://github.com/QingCaiA/ai4lean-evidence/actions/workflows/evidence.yml) |
| 后续批次运行情况 | [分批验证说明](batches/README.md) · [分批运行记录](https://github.com/QingCaiA/ai4lean-evidence/actions/workflows/replay.yml) |
| 五项试点的证据归档 | [Zenodo 证据归档](https://doi.org/10.5281/zenodo.25683495) · [GitHub Release](https://github.com/QingCaiA/ai4lean-evidence/releases/tag/v1.0.0) |

## 五项试点与后续复验

下文的试点表格保留五项试点在本地验收时的等级。第六阶段分批复验只覆盖既有公开版本中的指定模块。队列中包括候选版本，是否通过以对应提交的运行记录为准。

本目录的等级和时间是本地试点的历史记录。对外分发时，十份日志里调用重放器的本机目录统一替换为 `<PROJECT>/`，相应回执和摘要随之更新。编译输出与五份输入 ZIP 未改动。R04、R05、R12、R27 的原研究许可说明取自对应 Zenodo 归档，见 inputs 下同名子目录；R73 自带许可。local.ps1 只适用于原机目录布局，其他环境请使用下方 Python 入口。

本工具只用 Python 标准库管理不同 Lean 版本的验证。五个输入包保留原字节，所有补验产生新的记录。每次正式复跑都新建工程目录，拒绝预置的项目编译对象。结果需要核对版本、源码摘要、编译退出码、具名目标、公理白名单和内核重放，且必须拒绝预设错误。仅在信任源码和依赖时执行；独立目录不能替代操作系统沙箱。

## 只核对随包回执

解压后进入本目录。需要 Python 3.11 或以上版本，无需 Lean、Git 或网络。在 Linux 上可把 python 换成 python3。

```text
python -I -B -X utf8 run.py --check
python -I -B -X utf8 test_runner.py
```

第一条命令复查分发清单、输入、日志、目标、声明数及公理。显示 OFFLINE CHECK ONLY 表明只查已有材料。第二条执行自动化回归测试，临时副本上的破坏性测试不会修改原数据。若文件来自第三方，请另用可信渠道保存的摘要核对发行包。摘要本身不能证明作者身份或历史时间。

## 真正重编与重放

五个原件均锁在 [inputs](inputs)。R04、R27 和 R73 第二版使用 Lean 4.19.0 及固定版本 Mathlib。R05、R12 使用 Lean 4.36.0 及自带标准库。可用 elan 安装，也可以直接指定官方 Lean 可执行文件。

```text
elan toolchain install leanprover/lean4:v4.19.0
elan toolchain install leanprover/lean4:v4.36.0
python -I -B -X utf8 run.py R05 R12
```

若已有与 R04 清单一致的九个依赖仓库及编译对象，直接传入包含 mathlib、batteries 等目录的包根路径。没有时可在联网环境先执行下方第一行，调用 Lake 下载依赖和官方缓存。这条准备路径要求 Git 和可用的对应工具链。本地试跑使用既有依赖，CI 从固定版本取得所需模块。

```text
python -I -B -X utf8 prepare.py deps
python -I -B -X utf8 run.py R04 --packages deps/.lake/packages
python -I -B -X utf8 run.py --packages deps/.lake/packages
```

第三行一次运行所有项目。可用 --lean19 与 --lean36 指定二进制路径，或通过 LEAN19、LEAN36、MATHLIB_PACKAGES 环境变量传入。默认写入 runs 下的新目录，--out 可选不存在的新路径。完整模式任何项目失败都会返回非零，逐项保留 failure.json 或 result.json，汇总在 summary.json。未完成的 RUNNING 不算成功。回执时间均为 UTC。

```text
python -I -B -X utf8 run.py R04 R12 --packages deps/.lake/packages --out runs/batch-01
python -I -B -X utf8 run.py R04 R12 --check --reports runs/batch-01
```

## 支持范围

| 项目 | 固定输入 | 重放范围 | 重点测试 |
|---|---|---|---|
| [R04](receipts/R04/result.json) | 878d47a | 13 个库模块 | 两个原问题、输入限制、严格图域、有限域穷举和符号反例 |
| [R05](receipts/R05/result.json) | 8c5bc2e | 11 个模块，含 Audit 和 Slots | 大型证书、阈值和槽位 |
| [R12](receipts/R12/result.json) | a4619c4 | 11 个库模块 | 两条规则、最小最终周期与共同谱 |
| [R27](receipts/R27/result.json) | f1f600d | 28 个库模块 | 跨分量整体异色与两侧界 |
| [R73 第二版](receipts/R73/result.json) | 5bb3c7e | 39 个库模块 | 一般图严格门槛、三角形之间允许重色 |

执行原工程的证明模块与审计入口。替换运行编排和原 Replay 驱动，使用 [Lean 4.19 适配器](Replay19.lean) 或 [Lean 4.36 适配器](Replay36.lean)。仅 R04 额外运行两项原始 Python 有限实验。其他工程的辅助枚举、图件或论文统计不在验证范围内。公理仅允许 propext、Classical.choice、Quot.sound 的子集。重放器对所有本方逻辑声明建立共享依赖遍历，列出跳过的编译实现项并检查引用。没有重建 Lean 内核或第三方依赖，也没有证明 Python 驱动正确。工具链、外部编译对象和执行主机属于信任边界。

每个项目的 receipts 目录保存 build.json、compile.log、audit.log、kernel.json、kernel.log、negative.log、result.json。R04 另含 claims.log 和 finite.log。声明数含自动生成定理、辅助命题及定义，不能换算成独立数学成果。所有试点至少包含三次独立的控制实验，分别检查 sorry、证明了另一命题、额外公理。R04 还改动第 80 题的符号。没有修改原始证明。回执中的路径和编译产物摘要可能依平台变化。

## 接入其他项目

仅适用于普通单文件 olean 输出、显式普通 import 的可信 Lean 4.19.0 或 4.36.0 工程。支持 Std 或本试点同类的 Git 锁定依赖目录。涉及多阶段生成、外部插件、拆分模块、非标准导入或巨型第三方证明的项目须另做适配，不能只改编号。不要在已冻结目录内操作。

1. 在新副本中准备可读源码 ZIP 和 Audit.lean，具名入口用 #print axioms 检查。执行 `python enroll.py --help`，按完整提交、入口和可选目录前缀生成候选清单。脚本只生成草案，不能判断提交真实性或命题对应关系。
2. 核实原始出处、声明及其前提。将 ZIP 放在 inputs/编号.zip，将草案合并至 projects.json，检查 exclude 是否仅列出验证驱动。Audit 本身有定理时必须纳入重放。需要附加计算时逐条检查 finite 指令的脚本名与选项。
3. 在 milestones.json 另列锁定计数及关键声明。用 `python manifest.py` 输出候选 SHA-256 清单，人工审查新增文件及变化后才替换 SHA256SUMS。先在新目录验证，再归档已通过的回执。全局清单变更会使旧记录的锁值不匹配，旧快照与回执须独立保留，不能直接重写锁值。
4. 新发行版重新执行回归测试并更新 CI 矩阵。CI 只读仓库，运行脚本、上传回执。托管运行成功并与确切提交关联后才可评 E4。请按具体提交核对两组运行记录。

QingCaiA 发起研究，OpenAI Codex 实现验证与整理。保留各源包原有作者和许可范围，未另行授予再分发许可。历史回执、作者自动化与外部独立人类评审应分别记录。
