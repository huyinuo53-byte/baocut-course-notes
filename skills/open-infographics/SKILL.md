---
name: open-infographics
description: 【严格限定科技与教育教学场景】跨 Coding Agent（Antigravity / Claude Code / Codex / Cursor）通用的开源科技图解与教学信息图/微动图生成技能。仅在科技研发（AI/CS/系统工程学术论文、技术架构与技术报告、算法原理、技术评测 Benchmark 看板）与教育教学（课堂笔记配图、机制学习卡片、数理科学概念讲解、趣味结构类比、误区纠偏及 4–6s 教学循环微动图）场景触发，在 Google Colab 上按认知复杂度调度 Qwen-Image-2.1 / Z-Image-Turbo RGBA + @2x 精确矢量合成并执行像素质检。商业营销海报、写实摄影与艺术插画、产品 UI 界面设计稿、非科技类泛商业/金融财报场景一律不触发。
---

# Open Infographics v2：科技与教育专用全局开源视觉生成系统

本技能**专门服务于「科技研发」与「教育教学」两大场景**，让 **Antigravity、Claude Code、Codex、Cursor** 等所有本地 Coding Agent 共享同一套经过 **`SciEduVisBench-2026`（16 大类 × 32 题 = 112 件作品）** 实测验证的开源生图流水线。全部能力封装在全局 CLI **`open-infographics`**（位于 `~/.local/bin/open-infographics`）中，不依赖任何特定 IDE 的私有生图接口。

---

## 零、场景边界护栏（Scope Guardrail：仅限科技与教育）

作为挂载在全部 Coding Agent 下的全局技能，调用前必须先核对场景边界，防止跨领域误触发：

- **✅ 必须触发（科技 + 教育两大核心场景）**：
  1. **科技与学术工程场景**：AI / 计算机 / 系统工程论文方法图与架构图、技术报告（Tech Report / Keynote）配图、张量/协议/硬件算力原理图、模型与系统 Benchmark 评测对比看板、Scaling Laws 与消融实验曲线。
  2. **教育教学与知识沉淀场景**：课堂笔记图解（配合 `baocut-course-notes`）、书籍/课程机制学习卡（配合 `book-mechanism-cards`）、数理与科学概念科普讲解、同构趣味类比、常见误区纠偏卡、算法/数学 4–6 秒教学循环微动图。
- **⛔ 一律不触发（明确排除边界）**：
  - 电商与商业营销宣传海报、品牌广告物料、社交媒体封面图；
  - 写实人物/风景摄影、纯艺术创意插画、头像与壁纸生成；
  - Web / App 产品前端 UI 界面视觉设计稿（Mockup）；
  - 与科技/教学无关的泛商业路演、宏观经济或金融财报图表。

---

## 一、核心认知复杂度路由法则（源自 112 幅实测的核心铁律）

实证评测揭示了纯扩散模型的**「优雅幻觉（Hallucinated Elegance）」**：端到端生图模型在单概念直觉图（`D1`）上极具亲和力，但在多组件耦合与离散数学守恒题（`D2 / D3`）上极易「画得极美但算错格子、画歪坐标或融化小字」。因此必须按**认知复杂度（`D1 / D2 / D3`）**执行三路引擎分工：

| 引擎模式 (`mode`) | 底层开源模型与分工 | 适用认知难度与任务特征 | 严苛护栏（违反必翻车） |
| :--- | :--- | :--- | :--- |
| **`qwen-hybrid`**<br>*(默认主力 · 实测 95.3/100)* | Colab 开源模型（`Z-Image-Turbo` 9步极速或 `Qwen-Image-2.1`）**只生成无文字的 4 通道原生透明主题插画/3D 图标（`RGBA`）** + 本地无头 Chrome `@2x` 精确绘制 SVG/HTML5 坐标、公式与中文标签 | **`D2 / D3` 高精度任务（占笔记配图 80%）**：双闭环架构、张量维度 `[B,H,T,d_k]`、色彩绑定公式、时序因果、注意力矩阵、Roofline、Pareto 前沿、Bento 看板、量化曲线、无字几何证明、分步演算 `Δ`、纠偏/Frayer 边界卡 | `rgba_prompt` **严禁要求模型在图标内写字**；所有文字与数字 100% 由浏览器矢量层从 `labels` 精确排版。 |
| **`qwen-direct`**<br>*(D1 叙事直出 · 实测 D1 97.1/100)* | Colab `L4 / A100` 上调用原生双语旗舰 **`Qwen/Qwen-Image-2.1`**（32–36步）或 **`Qwen-Image-2.1-Turbo`**（8步）端到端直出完整图文信息图 | **`D1` 空间叙事与视觉隐喻（占笔记配图 15%）**：课程全景地图 `editorial-story`、4 格概念漫画 `concept-comic`、低密度定性心法故事图 | 1. 必须用 `open-infographics prompt` 编译**结构化分区简报**，严禁塞入未清洗正文散点数字；<br>2. 标签控制在 `<= 12` 条短词；<br>3. **严禁用 `Z-Image-Turbo` 直出中文图**（6B 模型在 `D3` 汉字笔画会粘连融化，系统已自动拦截并路由至 `Qwen-Image-2.1` 家族）。 |
| **`anim-loop`**<br>*(动态微演示 · 实测 97+/100)* | 2x 超采样同步状态画布 / Colab `Manim CE`（配 `Noto Sans CJK SC`），生成 4–6s 无缝循环 `.gif` + `2×2` 分镜检视条 | **瞬态过程与参数演化（占笔记配图 5%）**：BPE/KV-Cache 算法步进、Softmax 温度 $T$ 连续扫描、协议握手与提示注入安全拦截 `anim-micro-loop` | **严禁用纯文生视频模型（如 `Wan2.1`）生成教学动图**（文字全为不可读乱码且坐标轴漂移）；必须保持静止空间锚点、变换前聚光灯高亮与末帧 `≥ 0.8s` 静止驻留。 |

---

## 二、18 大验证视觉范式速查表（Content & Data → Archetype）

动笔前先根据该小节的**核心因果/数据结构**选择对应 `archetype`（完整 JSON 字段模板见 [references/taxonomy-and-prompts.md](references/taxonomy-and-prompts.md)）：

### A. 学术论文、系统架构与硬核技术 YouTuber 范式（方向一）
1. **`dual-loop-arch`**（论文/Keynote 双闭环系统架构）：在线执行 + 离线精炼飞轮、`K` 候选采样堆叠 + 底部 3 项核心 KPI。
2. **`infra-schematic`**（OSDI 系统基础设施与沙箱剖面）：顶部全局容量条、`①..⑥` 翠绿虚线安全域/集群框、`[A][B][X*]` 块序列 + 底部 `Optimized vs Typical` 时延条。
3. **`tensor-shape-flow`**（Jay Alammar / Karpathy 张量维度流）：带色彩切片的张量块流水线，每条边强制标注 `[B, H, T, d_k]` 维度契约，支持 `❄️ 冻结权重 vs 🔥 可训练 LoRA/KV 旁路` 并联对比。
4. **`color-equation-anatomy`**（3Blue1Brown / Welch Labs 公式色彩绑定）：顶部深色公式横幅中每个代数符号赋予专属色相，1:1 同色直连下方几何投影与物理直觉卡片。
5. **`sequence-causality-timeline`**（ByteByteGo /《DDIA》时序与因果图）：顶部节点生命线（Client/Leader/Follower）+ 严格单调递增编号事件行与脑裂/过期令牌拦截标红。
6. **`circuit-attribution-matrix`**（Distill / Anthropic 电路归因与热力矩阵）：2D 下三角因果遮罩（`-∞`）注意力权重矩阵 + 右侧 `Query ⟹ Key` 电路归因路径卡。
7. **`training-recipe-pipeline`**（Raschka / DeepSeek-R1 多阶段训练谱系）：横向 `STAGE 01..05` 演化流水线（Pretrain → SFT → RLVR → Distillation）+ 底部虚线分叉实验旁路（如 `R1-Zero` 纯 RL 支路）。
8. **`hardware-roofline-sharding`**（GDM *Scaling Book* 算力屋顶与切分）：左半双对数 Roofline（HBM 带宽斜坡 + 峰值算力天花板 + 拐点 + 算子落点），右半 2D SPMD 行列切分与 `All-Gather / All-Reduce`。
9. **`tradeoff-pareto-frontier`**（多目标 Pareto 非支配前沿）：2D 成本-准确率散点图叠加翠绿帕累托前沿包络线与右侧指标对照表。
10. **`bento-dashboard`**（技术评测基准 Bento 多维看板）：顶部核心技术指标 KPI + 双栏编号 Bento 面板（SWE-bench 等评测横向精确条形+涨跌列、数据集 100% 构成条、模型指标对比微表）。
11. **`quant-small-multiples`**（科研实验多面板缩放与消融曲线）：2×2 对齐实验折线/柱图（Scaling Laws、`pass@k` 可靠性、消融对照）、虚线基线、阴影窗与**曲线末端直接数值标注**。
12. **`math-intuition-grid`**（Tufte 数理直觉小多图 + 演化合成图）：2×2 黑墨概念曲线配绯红一句话直觉 + 最后一格概念演化关系 DAG。

### B. 教育概念讲解、同构类比、误区纠偏与微动图范式（方向二）
13. **`editorial-story`**（课程全景地图与工程心法叙事）：暖米白 3–4 分区卡片 + 底部一句话收束横幅（适合 `qwen-direct` 或 `qwen-hybrid`）。
14. **`concept-comic`**（Julia Evans *Wizard Zines* 4 格技术漫画）：2×2 粗墨框分镜，每格对比 `💬 你敲的表层命令/对话` 与 `⚙️ 底层真实发生的系统机制`。
15. **`structural-analogy`**（*Kurzgesagt* / Gentner 结构映射类比）：左栏暖色生活源域 `⇔` 右栏蓝色技术目标域逐行 1:1 对齐，**底部强制附带红色「⚠️ 类比失效边界（Breakdown Limit）」横幅**防止过度引申。
16. **`visual-proof-step`**（*Brilliant* 无字几何证明 & Sweller 分步推演）：支持嵌套 L 型磬折形方格面积/计数守恒图（`gnomon_n`）与每步高亮增量 `Δ` 的分步推导卡。
17. **`refutation-boundary`**（误区陷阱纠偏 & Frayer 四象限边界卡）：左右对称对比 `❌ 常见直觉误区` vs `✅ 真实底层机制`，或四象限 Frayer 卡（定义 / 必备特征 / 合法正例 / **贴近阈值的近似反例 Near-Miss Non-Examples**）。
18. **`anim-micro-loop`**（Tversky/Lowe 4–6s 循环教学微动图）：输出 `1280×720` 无缝循环 `.gif` + 自动生成 `*_filmstrip.jpg` 四帧时间戳分镜条。

---

## 三、在制作笔记时的标准五步生图流程（所有 Agent 通用）

### 第 1 步：先定完整笔记证据，提取受控文字白名单 `labels`
- **铁律**：先写完该节正文与引用依据 `refs`，再从正文中逐字摘出允许出现在图上的短语与精确数字列表 `labels`（建议 6–15 条，严禁编造原文没有的数字）。

### 第 2 步：为一课（或一批卡片）编写 `visual-spec.json` 并汇总为 `batch.json`
- 不要为每张图单独开关一次 Colab 虚拟机！**将整堂课所有小节的 `spec`（含课程地图 `map`、`s01..s08` 静态图解及可选动图）放进同一个 `batch.json` 数组**（单批单次挂载 Colab L4 仅需 ~2–4 分钟、消耗约 `0.3–0.5 CU`，比逐张启动节省 85% 等待时间）：
  ```bash
  # 可选：单张预检路由范式与推荐引擎模式
  open-infographics classify --spec <run>/visuals/spec-s03.json
  ```

### 第 3 步：一键调度 Colab 开源模型批量出图 + `@2x` 合成 + 自动像素质检
```bash
open-infographics colab-batch \
  --manifest <run>/visuals/batch.json \
  --out-dir <run>/visuals/raw \
  --model auto
```
- **后台自动完成了什么**：
  1. 自动连接本机已授权的 Google Colab 会话池（任务跑完 `finally` 块自动销毁会话，确保 **0 台残留计费机器**；若总图数 `> 20` 张，自动按 20 张安全切片防 60 分钟代理断连）；
  2. 对 `qwen-direct` 条目调用 `Qwen/Qwen-Image-2.1`（L4/A100 无缝全帧 VAE 解码，消除拼接竖纹；T4 自动切换 8 步 `Qwen-Image-2.1-Turbo`）；
  3. 对 `qwen-hybrid` 条目调用开源模型生成 4 通道透明主题徽章（`rgba_assets/*_emblem.png`），随即唤起本机无头 Chrome 按 `@2x` Retina 合成精确 SVG/DOM 并检验零水平溢出；
  4. 对 `anim-micro-loop` 条目直接生成循环 `.gif` 与 `2×2` 分镜检视条 `*_filmstrip.jpg`；
  5. 对每张产出自动执行 Tier-1 视觉遥测（`p99/p01 ≥ 4.5` 纸墨对比度、`1.5%` 边缘零贴边裁切、非静止伪动图），汇总写入 `<run>/visuals/raw/infographic_report.json`。
- *离线 / 无 Colab 兜底*：若当前无网络或用户要求纯本地运行，加 `--backend local`（或单张运行 `open-infographics render --spec spec.json --out raw-s03.png`）即可零云端开销出图。

### 第 4 步：Agent 逐张视觉复核（必须用视觉读图工具看一眼！）
- 先检查 `infographic_report.json` 中所有条目的 `problems` 为空且 `qa.passed == true`；
- 再用 Agent 自身的读图工具（Antigravity 的 `read_file` / Claude Code 的 `Read` / Codex & Cursor 的图像读取）**逐张打开生成的 PNG（动图打开对应的 `*_filmstrip.jpg` 四帧分镜图）目视核验**：确认无中英错别字、无 `☒` 缺字方块、因果箭头方向与笔记完全一致。

### 第 5 步：压缩适配写入课堂笔记（并可零成本复用到学习卡片）
- 若在 `baocut-course-notes` 流程中：
  - 静态图调用 `python3 ~/.agents/skills/baocut-course-notes/scripts/illustrate.py fit --in <run>/visuals/raw/s03.png --out <run>/visuals/s03.jpg --max 1600` 压缩至 `< 1.5 MB`；
  - 循环微动图直接复制 `.gif` 至 `<run>/visuals/s05.gif`；
  - 写入 `notes.json` 对应小节的 `visual` 字段（`path`, `alt`, `refs`, `labels`）。
- 若后续继续用 `book-mechanism-cards` 制作机制学习卡：直接在卡片 JSON 中填写 `"reuse_visual": "<run>/visuals/s03.jpg"`，横版 `16:9 / 4:3` 高清图可直接无损嵌入 `1440px @2x` 学习卡！

---

## 四、跨 Coding Agent 兼容与沙箱权限说明（必读）

本技能已同步挂载至本机全部 Coding Agent 的全局技能目录，命令完全一致：

| Coding Agent | 全局技能自动发现路径 | 执行 `open-infographics` 时的沙箱与权限注意点 |
| :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/skills/open-infographics`<br>`~/.agents/skills/open-infographics` | 直接通过 `run_command` 运行 `open-infographics colab-batch ...`（建议 `WaitMsBeforeAsync: 10000` 后台异步等待通知），完成后用 `read_file` 看图核验。 |
| **Claude Code** | `~/.claude/skills/open-infographics` | 直接通过 Bash 工具运行 `open-infographics colab-batch ...`，完成后用 `Read` 工具打开 PNG / `*_filmstrip.jpg` 逐张核验。 |
| **Codex (`codex`)** | `~/.codex/skills/open-infographics` | Codex 默认沙箱禁网且拦截钥匙串与无头 Chrome：**执行 `colab-batch` 或 `render` 时，第一次即申请提权在沙箱外运行**（用于读取 macOS Keychain 的 `colab` OAuth 令牌及启动本地 Headless Chrome），不要修改 `HOME` 绕过。 |
| **Cursor (`cursor-agent`)** | `~/.cursor/skills/open-infographics` | 同上，`colab-batch` 与 `render` 涉及云端 Colab 连接与本地 Headless Chrome，直接申请**“在沙箱外运行”**即可。 |

### 运维安全兜底
- 任何时候若中途手动中断了批量任务，可运行 `cd ~/learning-machine/colab-kitchen && uv run kitchen doctor` 确认当前活跃 Colab VM 数量为 `0`（必要时 `uv run kitchen panic-stop` 一键清零）。
