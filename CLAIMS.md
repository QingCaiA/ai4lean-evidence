# 五项命题对照与核验边界

每个路径都相对 [输入包](inputs) 中的 Lean 工程根目录。完整文件摘要、提交、版本 DOI 和入口见 [projects.json](projects.json)。本文按原项目所引问题和 Lean 声明对照，不代表重新查新或由领域专家审阅原文。

## R04 · 三维锚积的结合律

- [原始版本](https://doi.org/10.5281/zenodo.25112835) · [问题 80 与 90 的 Lean 声明](https://github.com/QingCaiA/associative-anchor-products/blob/878d47af0d26f4d7f4029846621f3a3d39349b83/AnchorProducts/Problems.lean#L88-L95)。原项目所引 Euclidean Problem 80 和 Minkowski Problem 90 分别使用 `m = false` 和 `m = true`。后者反转叉积第一坐标并相应改变度量。
- 任意域 F 且 2 ≠ 0。在两种括号都能计算的公共定义域上，结合律等价于 δ = −γ²。主定理还允许 γ = 0。Basic.lean 的 Defined 显式约束四次除法的分母；直接使用 Lean 对零取逆的约定会改变数学问题。
- 只把三项输入限制在图域上，参数条件仍相同。若连中间量和结果也要留在图域，且 γ ≠ 0，除 δ = −γ² 外，三元域还允许 δ = 1。严格变体见 AnchorProducts.lean 第 30 行，不能用作主命题的反例。
- [Claim04.lean](Claim04.lean) 用原声明证明四个明确的类型。反向测试把 problem80 的结论改为 δ = γ²，要求出现类型错误。另核对 star_difference、bilinear_classification 与 matrix_classification 的公理与重放记录。
- 有限实验用 F₃ 中 468 个可逆对称矩阵逐一筛查每个矩阵的 19,683 个双线性分母。先用消去条件淘汰，再对每个唯一幸存者遍历全部三元组。这里的 9,211,644 组矩阵与分母配对和 9,211,644 次幸存者三元组遍历是两项计数。3,129,516 次两边都有定义，零分歧。另有 12 行严格图域检查。[有限实验原始输出](receipts/R04/finite.log)
- [历史工具输出摘录](R04-recovered.json) 记录北京时间 2026-12-12 10:52:11 的早期审计错误以及修改后的 10:54:43 干净构建和传递公理检查。10:54:54 的提交与当时工具记录对应，没有验收时逐文件摘要。保留“原归档 E1、找回的历史验收 E2、此次重放 E3”三条不同性质的记录。
- [本次重放](receipts/R04/kernel.json) 给出重复的 AnchorProducts.InChart.eq_1。13 个库模块有 128 条非 unsafe 声明记录，重复 1 条。重放 127 个不同声明，103 个定理声明。另列 300 个未重放的实现项，含 85 个有运行时对应实现的特化桩。核对其不被逻辑声明引用。Audit.lean 作为验证入口编译，不计入 13 个库模块。

## R05 · Gallai 六色阈值

[版本 DOI](https://doi.org/10.5281/zenodo.25112845)。对完全图的六个非负整数配额，和为边数，要求无彩虹三角形且每色边数恰好满足配额。12 点的 (26,8,8,8,8,8) 不可行，13 点及以后所有分配可行。Audit.lean 第 34 行 Specification.exactThreshold 独立陈述量词。另核对 Gallai.gSix、Gallai.tableChecked 与 Slots.lean 中的 62,239 个证书槽位计数。槽位数不是独立数学结果数量。这里 Audit 本身含形式化定理，纳入重放。

## R12 · 减法博弈的共同周期谱

[版本 DOI](https://doi.org/10.5281/zenodo.25115859)。Subtraction.lean 第 27、44、58 行。Wall 与 Sink 两条终止规则共用同一个走法集，胜负最小最终周期为 4 时可实现的共同最小 SG 最终周期恰为正的 4 的倍数。两种规则下，4 都是允许分离的最小胜负最终周期。允许有限前缀，不替代从零开始的纯周期问题。验证包括 79 个具名公理输出。

## R27 · 彩虹环和含环伪森林

[版本 DOI](https://doi.org/10.5281/zenodo.25124858)。Rainbow/Threshold.lean 分别给出伪森林下界、含环图上界和合并后的 pseudoforest_threshold。固定简单伪森林至少含一个环，阈值为 Θ_H(√(k³/ln k))。阈值要求对每个足够大的阶和所有合法整数配额均可实现。目标所有边需要整体异色，包括跨连通分量的边。另核对 cycle_threshold 和 square_threshold，不把两侧界各自更宽的适用域当作双侧结论。

## R73 · 一般图的逐片彩虹三角形打包，第二版

[第二版 DOI](https://doi.org/10.5281/zenodo.25656486)。Pack/Reading.lean 第 28 行 check_original 取有限简单图的有序端点和自然数标签，m ≥ 1、n ≥ 5m + 2，若边数加实际颜色数严格大于 C(n,2) + mn − C(m+1,2)，则存在 m 个顶点不交的三角形，每片内部三色互异，片间允许重复。Pack.sharp 给出等号障碍。未断言阶数门槛最佳，也未将有限调色板到自然数标签的文字翻译当作新增 Lean 定理。不要混用第一版和本地 38 模块稿的回执。
