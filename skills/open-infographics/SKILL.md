---
name: open-infographics
description: 基于内容结构与数据形态自动分类并绘制出版级高质量信息图（论文/Keynote 双闭环架构图、系统基础设施调度剖面图、投研级 Bento 多维数据看板、量化多面板趋势曲线、Tufte 数理直觉与分类图谱、概念心法叙事图）。在 Colab 环境下优先调度开源生图旗舰（Qwen-Image-2.1 / Qwen-Image-2.1-Turbo）执行结构化分区直出或“RGBA 透明插画 + 精确坐标图表”混合渲染，并自动校验文字清单、零溢出与零重叠。适用于课堂笔记图解、论文机制图、技术演讲配图与数据仪表盘。
---

# Open Infographics：内容与数据自适应的开源高质量信息图系统

不同的知识与数据结构需要截然不同的视觉语法：把双层反馈架构画成卡通漫画会丢失工程拓扑，把多维排行榜或概率分布曲线直接丢给纯扩散模型则容易画歪刻度或写错小数。本技能将技术课程、学术论文、工程 Keynote 与专业投研报告的视觉表达归纳为 **6 大标准图解范式（Archetypes）**，并在 Google Colab 上优先调用开源生图旗舰 **`Qwen/Qwen-Image-2.1`**（及 8 步蒸馏版 **`Qwen-Image-2.1-Turbo`**）完成高质量出图。

---

## 一、六大图解范式路由矩阵（Content & Data → Visual Archetype）

先判断当前小节或数据集的**核心关系（FT Visual Vocabulary + 论文/Keynote 规范）**，严禁把所有内容强塞进同一种方框流：

| 范式 ID (`archetype`) | 视觉原型来源 | 适用内容与数据特征 | 推荐画幅 | Colab 开源模型最优引擎 (`mode`) |
| :--- | :--- | :--- | :--- | :--- |
| **`dual-loop-arch`** | 顶会论文方法图 / AI Engineer Keynote（冰蓝双泳道架构） | 在线执行 + 离线演化双闭环、数据飞轮、Generator–Verifier–Updater 管线、多候选采样（`K=4`）+ 底部核心规模指标 | `16:9` (`1600×960`) | `qwen-hybrid`（开源 RGBA 3D/矢量徽标 + 正交双泳道蓝图）或 `qwen-direct`（`Qwen-Image-2.1` 分区架构直出） |
| **`infra-schematic`** | 系统工程 Keynote / OSDI 调度剖面图（白底翠绿编号系统图） | 沙箱与权限边界、ACI/容器底座、多集群调度、KV Cache 分级卸载、攻击拦截链路、底部 `Optimized vs Typical` 时延对比 | `16:10` (`1600×1000`) | `qwen-hybrid`（开源 RGBA 系统节点图标 + 精确 `[A][B][C]` 块序列/资源利用率条/虚线边界框） |
| **`bento-dashboard`** | FT / WSJ / Menlo 专业投研海报（顶部 KPI + 编号双栏 Bento 看板） | 基准评测排行榜（SWE-bench 等）、多模型/多脚手架横向对比、数据集构成占比、攻击成功率与成本对照表、严谨口径脚注 | `4:3` (`1440×1080`) | `qwen-hybrid`（开源 RGBA 主题视觉徽章 + 100% 精确比例横向条形图、涨跌差值列、堆叠占比条、排名微表） |
| **`quant-small-multiples`** | 机构量化研报多面板图（*Herman's Note* 海军蓝/暗金/绯红多子图） | 数据规模缩放曲线（Scaling Laws）、`pass@k` vs `pass^k` 随 `k` 演化曲线、多步轨迹成本/准确率折线、消融实验柱状/折线组 | `16:10` (`1600×1020`) | `qwen-hybrid`（精确数学坐标 SVG 曲线/柱图 + 虚线基线 + 阴影事件窗 + **线尾直接数值标注** + 开源 RGBA 导览角标） |
| **`math-intuition-grid`** | Tufte / 3Blue1Brown 数理直觉小多图 + 演化合成图（白底墨线+绯红高亮） | 3–6 个并列形式化概念/分布/指标家族（如三类数据信号、五元隐私规范、主动交互效用）+ 右下角“它们如何连在一起”演化 DAG | `4:3` (`1520×1140`) | `qwen-hybrid`（黑墨主曲线 + 绯红阴影/直觉短句 + 灰色现实案例 + 底部演化关系图） |
| **`editorial-story`** | 技术心法叙事图 / 课程全景地图（暖白编辑部矢量插画） | 炉边谈话工程心法（如快速原型 vs 瀑布规格）、人机协同决策故事、定性论证链课程地图（`map`） | `16:9` (`1920×1088`) 或 `3:2` (`1536×1024`) | **`qwen-direct`**（Colab `Qwen/Qwen-Image-2.1` 结构化分区设计简报直出高清完整插画信息图） |

> **复用友好画幅原则**：默认优先采用 `16:9` / `16:10` / `4:3` 横版画幅（`1440–1920px` 宽）。横版图解既符合论文与 Keynote 视觉习惯，又能在复用到 `book-mechanism-cards`（`410px` 逻辑中栏 → `820px @2x`）时保持约 `245–310px` 的黄金高度，绝不撑破单卡 `4,300px` 上限。

---

## 二、标准四步工作流

### Step 1：提取真实证据与受控文字清单（`labels`）
所有图解严格遵守“**只重组、不编造**”铁律：
1. 先从课堂笔记（或论文/数据源）确定依据条目 `refs`，提取图上允许出现的短语与精确数字列表 `labels`（建议 6–16 条短语，数字逐字照抄原文）。
2. 自动判定或核对最匹配的图解范式：
   ```bash
   python3 <skill>/scripts/infographic_studio.py classify --spec visual-spec.json
   ```

### Step 2：编写结构化图解规格 `visual-spec.json`
不同范式共享统一顶层头（`id`, `archetype`, `mode`, `title`, `subtitle`, `kicker`, `labels`, `footer`），并按范式填入对应结构化载荷（详见 [references/taxonomy-and-prompts.md](references/taxonomy-and-prompts.md)）：
- `dual-loop-arch`：`lanes`（如“在线执行”与“离线训练”两条泳道节点）、`feedback_edges`（跨泳道正交反馈箭头）、`kpis`（底部 3 组红/蓝大数字指标）。
- `infra-schematic`：`top_bar`（全局容量/入口条）、`clusters`（带 `①..⑥` 翠绿编号徽标的子系统虚线框、块数组 `blocks`、分层进度条 `tiers`）、`timeline_compare`（底部 `Optimized` vs `Typical` 对比轴）。
- `bento-dashboard`：`kpis`（顶部 3–6 张核心指标卡）、`panels`（`01..06` 编号 Bento 卡：支持 `hbar` 横向条形+差值列、`stacked` 100% 构成条、`table` 紧凑排行表）。
- `quant-small-multiples`：`charts`（2–6 个精确坐标子图：支持 `line` / `bar` / `dual_line`、`baseline` 虚线参考线、`shade` 阴影窗口、线尾直接数值标注 `callout`）。
- `math-intuition-grid`：`concepts`（`①..⑥` 概念/曲线面板：标题 + 绯红一句话直觉 + 灰色实例 + 函数曲线或示意类型）+ `synthesis_dag`（演化连接图节点与边）。
- `editorial-story`：`zones`（3–4 个视觉叙事分区 + 角色/场景视觉提示 `rgba_prompt`）+ `bottom_banner`（一句话收束横幅）。

### Step 3：Colab 开源模型批量生成与合成（优先路径）
在 Colab 可用时，将一讲或多讲的全部 `visual-spec.json` 汇总为 `batch.json`，**单次挂载 `L4`/`A100` 会话批量跑完开源模型出图与 `@2x` 合成**（避免逐张开关机浪费时间与 CU）：
```bash
python3 <skill>/scripts/infographic_studio.py colab-batch \
  --manifest <run>/visuals/batch.json \
  --out-dir <run>/visuals \
  --gpu L4
```
- 对 `mode: "qwen-direct"` 条目：自动将 `spec` 编译为无噪声的**结构化分区设计简报（Structured Zone Design Brief）**（自动剔除未列入 `labels` 的杂散数字，根治乱画伪图表问题），在 Colab GPU 上调用 `Qwen/Qwen-Image-2.1`（32 步高精直出）生成完整信息图。
- 对 `mode: "qwen-hybrid"` 条目：在同一个 Colab `Qwen-Image-2.1` 会话中生成 **4 通道原生透明底插画徽章（`RGBA color_type=6`）**，随即嵌入精确坐标 HTML5/SVG 图表模板，经无头 Chrome `@2x` 渲染并执行 DOM 级越界/重叠/文字核验。
- 若离线或无 Colab 环境，可直接运行本地确定性高精度渲染兜底：
  ```bash
  python3 <skill>/scripts/infographic_studio.py render --spec visual-spec.json --out raw-s03.png
  ```

### Step 4：逐张目视核验与网页压缩适配
1. 用 `read_file` 逐张查看生成的 PNG：确认中文/英文无错字乱码、箭头方向与原文因果一致、数据条/曲线比例准确、无压线或裁切。
2. 若用于 `baocut-course-notes`，调用 `illustrate.py fit --in raw-s03.png --out visuals/s03.jpg --max 1600` 压缩至 `< 1.5 MB` 并写入 `notes.json` 的 `visual` 字段（保留完整 `labels` 与 `refs` 供外部评审核对）。
