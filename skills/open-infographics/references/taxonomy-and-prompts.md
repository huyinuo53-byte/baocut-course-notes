# 18 大验证图解范式 JSON 数据结构与开源提示词规范（v2）

本文档定义 `open-infographics` v2 全部 **18 类图解与微动图范式** 的 `visual-spec.json` 关键字段、开源模型分工原则与防幻觉提示词护栏。

---

## 一、开源生图五大实战铁律（源自 `SciEduVisBench-2026` 112 幅实测）

1. **认知复杂度决定引擎路由（拒绝「优雅幻觉」）**：
   - 凡含矩阵维度、公式对应、双对数坐标、排行榜数字、离散几何方格守恒（如 $1+3+5+7+9=5^2$）等 `D2/D3` 任务，**一律走 `mode: "qwen-hybrid"`**（开源模型画无字 4 通道透明徽章 + 浏览器 `@2x` 精确矢量排字）。
   - 仅在 `D1` 空间隐喻、4 格漫画或定性全景故事且 `labels <= 12` 条短语时，才使用 `mode: "qwen-direct"`（由 `Qwen/Qwen-Image-2.1` 直出）。
2. **结构化分区设计简报（Structured Zone Brief），绝不传散文段落**：
   - `open-infographics prompt` 只把 `labels` 白名单中的词条按 `[Header Band]`、`[Zone 1..N]`、`[Allowed Text List]` 喂给 `Qwen-Image-2.1`，彻底杜绝正文中散落数字引发模型乱画伪柱状图。
3. **6B `Z-Image-Turbo` 只做无字 RGBA 插画，绝不直出中文图**：
   - 实测 6B 模型在密集汉字笔画上会出现粘连畸变（`D3` 得分 80.0 vs `Qwen-Image-2.1` 95.4）；`Z-Image-Turbo` 仅在 `qwen-hybrid` 中承担 ~2.5s/张的极速无字透明主题徽章生成。
4. **结构类比图必须写明 `breakdown_limit`（类比失效边界）**：
   - 遵循 Gentner 结构映射理论 4 分满分锚点，防止学习者把生活源域的表面物理属性错误外推到计算机底层。
5. **循环微动图（`anim-micro-loop`）遵守抗瞬逝与字体安全规范**：
   - 固定空间锚点、变换前聚光灯高亮、末帧静止驻留 `≥ 1.0s`；仅用标准中英文与 ASCII 数学写法（如 `O(N^2)`、`x_i`），避免冷门 Unicode 上下标产生 `☒` 缺字块。

---

## 二、通用顶层字段（所有范式共享）

```json
{
  "id": "s03",
  "archetype": "tensor-shape-flow",
  "mode": "qwen-hybrid",
  "kicker": "03 / TENSOR & KV-CACHE FLOW",
  "title": "GQA 分组查询注意力与 KV-Cache 增量解码维度流",
  "subtitle": "通过 8 组键值头广播至 32 个查询头，将推理显存带宽开销压缩 4 倍",
  "rgba_prompt": "Clean isometric 3D minimal icon of stacked cobalt-blue and emerald tensor cubes, studio lighting, zero text",
  "footer": "依据：第 3 节讲义 p.18 · 单步解码复杂度从 O(T) 访存压缩至每层 1/4 KV 容量",
  "labels": ["GQA 分组查询注意力", "[B, 1, 4096]", "[B, 32, 1, 128]", "[B, 8, T+1, 128]"]
}
```

---

## 三、18 大范式专属载荷字段速查

### 1–6. 基础六大工程与定量范式
- **`dual-loop-arch`**：`lanes: [{"name": "在线执行", "nodes": [{"title": "...", "sub": "...", "stack": ["候选1★", "候选2"]}]}]`, `feedback_edges: [{"label": "异步落盘"}]`, `kpis: [{"value": "100%", "label": "单测过滤"}]`
- **`infra-schematic`**：`top_bar: {"title": "...", "meters": [{"pct": 80, "label": "..."}]}`, `clusters: [{"name": "Sandbox", "modules": [{"title": "...", "blocks": ["A","B","X*"], "tiers": [{"name":"HBM","pct":85}]}]}]`, `timeline_compare: {"optimized": [...], "typical": [...]}`
- **`bento-dashboard`**：`kpis: [{"label": "...", "value": "65.4%"}]`, `panels: [{"title": "...", "kind": "hbar|stacked|table", "rows": [{"label": "...", "num": 65.4, "display": "65.4%", "delta": "+12.1"}]}]`
- **`quant-small-multiples`**：`charts: [{"title": "...", "kind": "line|bar", "x_labels": ["1k","5k","25k"], "baseline": {"value": 20, "label": "基线"}, "series": [{"name": "...", "values": [22, 38, 49], "callout": "49%"}]}]`
- **`math-intuition-grid`**：`concepts: [{"title": "...", "intuition": "绯红一句话直觉", "example": "现实案例", "shape": "power|normal|pass_k|step"}]`, `synthesis_dag: {"title": "演化连接", "links": [{"from": "A", "via": "条件", "to": "B"}]}`
- **`editorial-story`**：`zones: [{"heading": "...", "visual": "...", "points": ["..."]}]`, `bottom_banner: "一句话核心心法收束"`

### 7–13. 新增七大硬核论文与科普 YouTuber 范式
- **`tensor-shape-flow`**（Alammar / Karpathy）：
  `tensors: [{"name": "Hidden", "shape": "[B, 1, 4096]", "op_next": "W_QKV 投影", "note": "当前解码 Token"}]`, 可选 `parallel_branch: {"frozen_title": "冻结主干 W", "frozen_desc": "...", "active_title": "LoRA 低秩 B·A", "active_desc": "..."}`
- **`color-equation-anatomy`**（3Blue1Brown / Welch Labs）：
  `equation_lhs: "Attention(Q,K,V)"`, `terms: [{"symbol": "softmax(QK^T / √d_k)", "op_after": "·", "name": "缩放点积寻址权重", "intuition": "抑制高维点积方差爆炸", "geometry": "T × T 下三角概率单纯形"}]`
- **`sequence-causality-timeline`**（ByteByteGo /《DDIA》）：
  `actors: ["Client", "Old Leader", "Storage (Fencing=2)"]`, `events: [{"from": "Old Leader", "to": "Storage (Fencing=2)", "label": "携带过期 Token=1 写入", "detail": "触发脑裂防护拦截", "status": "blocked|ok|async"}]`
- **`circuit-attribution-matrix`**（Distill / Anthropic Circuits）：
  `tokens: ["[BOS]", "The", "animal", "it"]`, `matrix: [[1.0, "-inf", "-inf", "-inf"], [0.3, 0.7, "-inf", "-inf"], ...]`, `attribution_edges: [{"from": "it (Query)", "to": "animal (Key)", "weight": "0.78", "role": "指代消解 OV 搬运回路"}]`
- **`training-recipe-pipeline`**（Raschka / DeepSeek-R1）：
  `stages: [{"name": "Cold-Start SFT", "desc": "数千条长思维链格式预热", "signals": ["可读格式", "语言一致性"]}]`, 可选 `bypass_branch: {"name": "R1-Zero 纯 RL 支路", "desc": "跳过 SFT 直接从 Base 做 GRPO 涌现自反思", "tag": "Zero-SFT"}`
- **`hardware-roofline-sharding`**（GDM *Scaling Book*）：
  `ridge_label: "拐点: 295 FLOPs/B"`, `peak_label: "峰值: 989 TFLOPs/s"`, `bandwidth_label: "HBM: 3.35 TB/s"`, `ops: [{"name": "Decode Attn", "zone": "memory", "x": 140, "y": 155}]`, `sharding_steps: [{"title": "Column-Parallel", "comm": "All-Gather", "desc": "..."}]`
- **`tradeoff-pareto-frontier`**（多目标 Pareto 包络）：
  `x_label: "单题成本 ($)", "y_label": "解决率 (%)"`, `points: [{"name": "Open-Hybrid v2", "x": 18, "y": 95, "pareto": true, "metric": "95.3分 / 极低成本"}]`

### 14–18. 新增五大教育类比、几何证明、误区纠偏与微动图范式
- **`concept-comic`**（Julia Evans *Wizard Zines* 4 格漫画）：
  `comic_panels: [{"title": "你敲下 git push", "speech": "把代码传到云端文件夹！", "hood": "协商 commit SHA 差集并打包发送 packfile 对象图"}]`（共 4 格）
- **`structural-analogy`**（*Kurzgesagt* / Gentner 同构类比）：
  `source_domain: "海关隔离检疫通道"`, `target_domain: "CaMeL 双 LLM 权限隔离"`, `mappings: [{"source": "无权签章的分拣员", "source_role": "只提炼包裹清单", "relation": "职责同构 ⇔", "target": "隔离 Q-LLM", "target_role": "解析不可信网页但不持工具令牌"}]`, **`breakdown_limit`**: `"现实包裹不会通过文字改写分拣员大脑，而 Q-LLM 仍可能输出诱导枚举值，故必须配合类型化数据流策略门。"`
- **`visual-proof-step`**（*Brilliant* 无字证明 & Sweller 分步 `Δ`）：
  可选 `gnomon_n: 5, identity: "1 + 3 + 5 + 7 + 9 = 5² = 25"`；或/及 `steps: [{"state": "L = (w·x - y)^2", "note": "前向残差平方", "delta": "∂L/∂w = 2(w·x - y)·x"}]`
- **`refutation-boundary`**（误区纠偏或 Frayer 四象限边界卡）：
  - 双栏纠偏模式：`misconception: {"title": "...", "claim": "...", "points": [...]}`, `true_mechanism: {"title": "...", "claim": "...", "points": [...]}`
  - 四象限边界模式：`frayer: {"definition": [...], "characteristics": [...], "examples": [...], "non_examples": ["贴近阈值的易混近似反例..."]}`
- **`anim-micro-loop`**（4–6s 循环微动图）：
  - 离散步进模式：`frames: [{"phase": "Step 1", "focus": "统计最高频相邻对", "items": ["l","o","w","e","r"], "active": [0,1], "note": "(l,o) 频次最高，点亮合并前聚光灯"}]`
  - 连续分布模式：`frames: [{"phase": "T = 0.3 低温尖锐化", "focus": "Winner-Take-All", "bars": [{"label": "Token A", "prob": 0.84}, {"label": "Token B", "prob": 0.10}], "active": [0], "note": "概率质量总和恒等于 100%"}]`
