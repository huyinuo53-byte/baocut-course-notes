#!/usr/bin/env python3
"""Tech & Education Open-Source Infographic & Micro-Animation Studio (`open-infographics` v2).

Scoped strictly to Science/Technology (AI/CS papers, technical architectures, benchmark reports)
and Education/Pedagogy (course notes, mechanism study cards, concept analogies, visual proofs,
and 4-6s looping micro-animations). Routes content into 18 validated visual archetypes on Google Colab
(`Qwen/Qwen-Image-2.1`, `Qwen-Image-2.1-Turbo`, and `Z-Image-Turbo` 4-channel RGBA + @2x SVG/DOM).

Subcommands:
  classify    --spec spec.json                       Recommend archetype + mode from tech/edu content signals
  prompt      --spec spec.json [--plain]             Compile zero-hallucination Structured Zone Design Brief
  render      --spec spec.json --out out.png         Render @2x PNG (with optional RGBA open-model asset) + DOM QA
  anim        --spec spec.json --out out.gif         Render 4-6s looping pedagogical GIF + 2x2 filmstrip
  qa          --image out.png                        Run Tier-1 deterministic contrast, border & motion QA
  colab-batch --manifest batch.json --out-dir DIR    Batch-run open image models on Colab GPU + composite hybrids
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

# Ensure sibling v2 module imports cleanly even when invoked via ~/.local/bin symlink
_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from archetypes_v2 import (  # noqa: E402
    V2_ASPECTS,
    V2_RENDERERS,
    V2_STYLE_BRIEFS,
    render_anim_micro_loop,
    run_visual_qa,
)

ARCHETYPES = (
    # Core 6 foundation archetypes
    "dual-loop-arch",
    "infra-schematic",
    "bento-dashboard",
    "quant-small-multiples",
    "math-intuition-grid",
    "editorial-story",
    # 7 Academic / Hardcore Tech Creator archetypes (SciEduVisBench-2026 Direction 1)
    "tensor-shape-flow",
    "color-equation-anatomy",
    "sequence-causality-timeline",
    "circuit-attribution-matrix",
    "training-recipe-pipeline",
    "hardware-roofline-sharding",
    "tradeoff-pareto-frontier",
    # 4 Educational / Pedagogical Static archetypes + 1 Micro-Animation archetype (Direction 2)
    "concept-comic",
    "structural-analogy",
    "visual-proof-step",
    "refutation-boundary",
    "anim-micro-loop",
)

CHROME_CANDIDATES = [
    "/usr/local/bin/chromium-root-wrapper",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome",
    "chromium",
    "chromium-browser",
]

CIRCLED = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨"]


def esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def find_chrome() -> str:
    for cand in [os.environ.get("CHROME", "")] + CHROME_CANDIDATES:
        if not cand:
            continue
        if Path(cand).exists():
            return cand
        resolved = shutil.which(cand)
        if resolved:
            return resolved
    raise RuntimeError("Chrome/Chromium not found; set CHROME=/path/to/chrome")


MODE_ALIASES = {
    "qwen-hybrid": "open-hybrid",
    "open-hybrid": "open-hybrid",
    "hybrid": "open-hybrid",
    "qwen-direct": "open-bilingual-dit",
    "open-bilingual-dit": "open-bilingual-dit",
    "bilingual-dit": "open-bilingual-dit",
    "dual-ab": "dual-ab",
    "anim-loop": "anim-loop",
    "local": "local",
}


def normalize_mode(m: str | None) -> str | None:
    if not m:
        return None
    return MODE_ALIASES.get(str(m).strip().lower())


def classify_spec(spec: dict[str, Any]) -> dict[str, str]:
    """Deterministically classify content & data structure into one of the 18 validated archetypes."""
    explicit = spec.get("archetype")
    if explicit in ARCHETYPES:
        arch = explicit
    elif spec.get("frames") or spec.get("fps"):
        arch = "anim-micro-loop"
    elif spec.get("tensors") or spec.get("parallel_branch"):
        arch = "tensor-shape-flow"
    elif spec.get("equation_lhs") or (spec.get("terms") and isinstance(spec.get("terms"), list) and spec["terms"] and isinstance(spec["terms"][0], dict)):
        arch = "color-equation-anatomy"
    elif spec.get("actors") and spec.get("events"):
        arch = "sequence-causality-timeline"
    elif spec.get("matrix") or spec.get("attribution_edges"):
        arch = "circuit-attribution-matrix"
    elif spec.get("stages") or spec.get("bypass_branch"):
        arch = "training-recipe-pipeline"
    elif spec.get("ridge_label") or spec.get("sharding_steps"):
        arch = "hardware-roofline-sharding"
    elif spec.get("points") and any(isinstance(p, dict) and "pareto" in p for p in spec["points"]):
        arch = "tradeoff-pareto-frontier"
    elif spec.get("comic_panels"):
        arch = "concept-comic"
    elif spec.get("mappings") or spec.get("breakdown_limit"):
        arch = "structural-analogy"
    elif spec.get("gnomon_n") or (spec.get("steps") and any(isinstance(s, dict) and ("delta" in s or "state" in s) for s in spec["steps"])):
        arch = "visual-proof-step"
    elif spec.get("misconception") or spec.get("true_mechanism") or spec.get("frayer"):
        arch = "refutation-boundary"
    elif spec.get("charts"):
        arch = "quant-small-multiples"
    elif spec.get("concepts") or spec.get("synthesis_dag"):
        arch = "math-intuition-grid"
    elif spec.get("panels") or (spec.get("kpis") and not spec.get("lanes")):
        arch = "bento-dashboard"
    elif spec.get("clusters") or spec.get("timeline_compare"):
        arch = "infra-schematic"
    elif spec.get("lanes") or spec.get("feedback_edges"):
        arch = "dual-loop-arch"
    else:
        blob = json.dumps(spec, ensure_ascii=False).lower()
        if any(k in blob for k in ("roofline", "算术强度", "flops/byte", "all-reduce", "spmd")):
            arch = "hardware-roofline-sharding"
        elif any(k in blob for k in ("pareto", "帕累托", "非支配前沿")):
            arch = "tradeoff-pareto-frontier"
        elif any(k in blob for k in ("[b, ", "kv_cache", "lora", "张量维度", "head_dim")):
            arch = "tensor-shape-flow"
        elif any(k in blob for k in ("lamport", "happens-before", "时序因果", "脑裂")):
            arch = "sequence-causality-timeline"
        elif any(k in blob for k in ("常见误区", "frayer", "近似反例", "misconception")):
            arch = "refutation-boundary"
        elif any(k in blob for k in ("类比失效", "源域", "目标域", "analogy")):
            arch = "structural-analogy"
        elif any(k in blob for k in ("四格漫画", "wizard zine", "底层真相")):
            arch = "concept-comic"
        elif any(k in blob for k in ("pass^k", "pass@k", "scaling", "曲线", "折线", "ablation", "trend")):
            arch = "quant-small-multiples"
        elif any(k in blob for k in ("分布", "正态", "幂律", "taxonomy", "分类图谱", "连在一起")):
            arch = "math-intuition-grid"
        elif any(k in blob for k in ("榜单", "leaderboard", "份额", "占比", "对比表", "bento")):
            arch = "bento-dashboard"
        elif any(k in blob for k in ("sandbox", "沙箱", "cluster", "kv", "路由", "权限", "拦截")):
            arch = "infra-schematic"
        elif any(k in blob for k in ("闭环", "飞轮", "flywheel", "在线", "离线", "loop", "反馈")):
            arch = "dual-loop-arch"
        else:
            arch = "editorial-story"

    raw_mode = spec.get("mode")
    norm = normalize_mode(raw_mode)
    if arch == "anim-micro-loop":
        mode = "anim-loop"
    elif norm is not None:
        mode = norm
    else:
        # Default for course-note production: dual-ab (generate BOTH Open-Hybrid & Open Bilingual DiT for human preference selection);
        # also expose recommended_primary for single-image callers.
        mode = "open-bilingual-dit" if arch in ("editorial-story", "concept-comic") else "open-hybrid"
    return {"archetype": arch, "mode": mode}


def compile_qwen_prompt(spec: dict[str, Any]) -> dict[str, Any]:
    """Compile a Structured Zone Design Brief for `Qwen/Qwen-Image-2.1` strictly bounded to `labels`."""
    info = classify_spec(spec)
    arch = info["archetype"]
    labels = [str(x).strip() for x in (spec.get("labels") or []) if str(x).strip()]
    if not labels:
        raise ValueError("spec.labels must be a non-empty list of allowed visible text strings")

    title = spec.get("title") or labels[0]
    subtitle = spec.get("subtitle") or ""

    style_by_arch = {
        "dual-loop-arch": (
            "A 16:9 widescreen technical keynote architecture diagram (inspired by top AI engineering keynote & NeurIPS methodology figures). "
            "Clean slate-blue engineering canvas (#EEF3FA), crisp rounded white inner frame, two horizontal swimlanes (top online execution lane + bottom offline learning feedback loop), "
            "rounded blue-gray module cards with bold dark-navy Chinese/English labels, orthogonal feedback arrows, and a 3-column crimson KPI summary bar at the bottom. "
            "Sharp flat vector diagram aesthetic, zero clutter, zero watermarks."
        ),
        "infra-schematic": (
            "A 16:9 clean systems engineering & infrastructure schematic slide on a pure off-white background (#FAFAFC) with emerald-green numbered pill badges (① ② ③ ④), "
            "dashed subsystem boundary boxes, crisp monospace technical blocks, inline utilization progress bars, orthogonal green routing arrows, and a bottom timeline comparison bar. "
            "High-precision OSDI/SOSP systems keynote vector style."
        ),
        "bento-dashboard": (
            "A 4:3 technical benchmark & evaluation Bento grid poster (AI/systems technical report style) on a light cool-gray background (#F4F5F7) with pure white rounded Bento cards, "
            "bold technical masthead at top, top row of benchmark KPI cards with large numbers, and 2-column numbered analytical cards featuring clean horizontal bar charts and ablation comparison rows."
        ),
        "quant-small-multiples": (
            "A 16:10 scientific & ML experiment multi-chart figure on pure white background (#FFFFFF), clean 2-column grid of aligned scaling-law and ablation line/bar charts using muted navy (#16263B), "
            "ochre gold (#B08D44), and crimson (#A63232), dashed horizontal baseline reference lines, and direct end-of-line numeric callouts."
        ),
        "math-intuition-grid": (
            "A minimalist Tufte-style mathematical intuition explainer on pure white background (#FFFFFF), 2-column grid of clean black ink curves/diagrams with translucent crimson (#C81E3A) "
            "shaded highlight regions, crisp bold Chinese titles, one-line crimson intuition subtitles, and a clean directed concept-connection graph in the final panel."
        ),
        "editorial-story": (
            "A 16:9 warm-ivory (#FAF7F0) modern editorial technical infographic with crisp flat-vector spot illustrations, structured 3-column rounded cards in deep forest-green (#1F4738), "
            "terracotta (#B6533F), and slate-blue (#2F5D7C), bold Chinese typography, clear directional flow arrows, and a concise bottom takeaway banner."
        ),
        **V2_STYLE_BRIEFS,
        "anim-micro-loop": "A 16:9 synchronized pedagogical state-transition storyboard with fixed spatial anchors and spotlight highlights.",
    }

    zones: list[str] = [f'- [Header Band]: Main title "{title}"' + (f' with subtitle "{subtitle}"' if subtitle else "")]
    if spec.get("zones"):
        for idx, z in enumerate(spec["zones"], 1):
            zones.append(f'- [Zone {idx}]: "{z.get("heading", "")}" — {z.get("visual", "")}')
    elif spec.get("comic_panels"):
        for idx, cp in enumerate(spec["comic_panels"][:4], 1):
            zones.append(f'- [Comic Panel {idx} "{cp.get("title", "")}"]: speech "{cp.get("speech", "")}" | under-the-hood "{cp.get("hood", "")}"')
    elif spec.get("mappings"):
        for idx, mp in enumerate(spec["mappings"], 1):
            zones.append(f'- [Analogy Pair {idx}]: "{mp.get("source", "")}" <=> "{mp.get("target", "")}"')
        if spec.get("breakdown_limit"):
            zones.append(f'- [Breakdown Limit Banner]: "{spec["breakdown_limit"]}"')
    elif spec.get("lanes"):
        for idx, lane in enumerate(spec["lanes"], 1):
            node_names = " -> ".join(f'"{n["title"]}"' for n in lane.get("nodes", []))
            zones.append(f'- [Swimlane {idx} "{lane.get("name", "")}"]: {node_names}')
    else:
        body_labels = [lb for lb in labels if lb != title][:10]
        zones.append("- [Main Structured Diagram Zones]: Arrange clean visual cards/nodes exclusively using the exact phrases: " + ", ".join(f'"{x}"' for x in body_labels))

    if spec.get("bottom_banner"):
        zones.append(f'- [Bottom Takeaway Banner]: "{spec["bottom_banner"]}"')
    elif spec.get("kpis"):
        kpi_str = " | ".join(f'"{k["value"]} {k["label"]}"' for k in spec["kpis"][:3])
        zones.append(f"- [Bottom KPI Strip]: {kpi_str}")

    strict_rules = (
        "STRICT TYPOGRAPHY & FIDELITY RULES: Only render text strings from the Allowed Text List below, character-for-character. "
        "Do NOT invent extra numbers, dates, percentages, axes, watermarks, logos, or unrequested charts. "
        "Ensure every Chinese character and English term is crisp, upright, legible, and properly spaced."
    )
    direct_prompt = (
        f"{style_by_arch[arch]}\n\n"
        f"[Layout Structure & Zones]:\n" + "\n".join(zones) + "\n\n"
        f"[Allowed Text List (verbatim only)]:\n" + "\n".join(f"- {lb}" for lb in labels) + "\n\n"
        f"{strict_rules}"
    )

    default_rgba = (
        spec.get("rgba_prompt")
        or f"Minimalist isometric 3D vector technical emblem representing {spec.get('kicker') or arch}, "
        "clean matte geometric forms in slate-blue, emerald, and terracotta, crisp studio lighting, zero text, no letters, no numbers, isolated object."
    )
    aspect_by_arch = {
        "dual-loop-arch": ("16:9", 1600, 928),
        "infra-schematic": ("16:9", 1600, 960),
        "bento-dashboard": ("4:3", 1536, 1152),
        "quant-small-multiples": ("16:9", 1600, 992),
        "math-intuition-grid": ("4:3", 1536, 1152),
        "editorial-story": ("16:9", 1600, 960),
        **V2_ASPECTS,
        "anim-micro-loop": ("16:9", 1280, 720),
    }
    aspect, w, h = aspect_by_arch[arch]
    return {
        "id": spec.get("id", "vis"),
        "archetype": arch,
        "mode": info["mode"],
        "aspect_ratio": spec.get("aspect_ratio") or aspect,
        "width": int(spec.get("width") or w),
        "height": int(spec.get("height") or h),
        "direct_prompt": direct_prompt,
        "rgba_prompt": default_rgba,
    }


def _rgba_img_html(rgba_path: Path | None, size_px: int = 68) -> str:
    if not rgba_path or not rgba_path.exists():
        return ""
    b64 = base64.b64encode(rgba_path.read_bytes()).decode("ascii")
    return (
        f'<img class="rgba-emblem" src="data:image/png;base64,{b64}" '
        f'style="width:{size_px}px;height:{size_px}px;object-fit:contain;flex-shrink:0;filter:drop-shadow(0 4px 10px rgba(15,23,42,.12));" alt="">'
    )


# ---------------------------------------------------------------------------
# Six Precision HTML5 + SVG Archetype Builders (@2x Retina + Optional RGBA)
# ---------------------------------------------------------------------------

def _html_dual_loop_arch(spec: dict[str, Any], rgba_path: Path | None) -> tuple[str, int]:
    lanes = spec.get("lanes") or []
    top_lane = lanes[0] if len(lanes) >= 1 else {"name": "在线执行", "nodes": []}
    bot_lane = lanes[1] if len(lanes) >= 2 else None
    kpis = spec.get("kpis") or []
    edges = spec.get("feedback_edges") or []
    edge_map = {idx: e.get("label", "") for idx, e in enumerate(edges)}

    def render_node(n: dict[str, Any], arrow_after: str | None = None) -> str:
        stack = n.get("stack") or []
        if stack:
            pills = "".join(
                f'<div class="cand-pill {"active" if idx == 0 or "★" in str(s) else ""}">{esc(s)}</div>'
                for idx, s in enumerate(stack)
            )
            box = f'<div class="node stack-node"><div class="stack-cap">{esc(n["title"])}</div><div class="stack-list">{pills}</div></div>'
        else:
            sub_html = f'<div class="node-sub">{esc(n.get("sub", ""))}</div>' if n.get("sub") else ""
            box = f'<div class="node"><div class="node-title">{esc(n["title"])}</div>{sub_html}</div>'
        arr = f'<div class="h-arrow">{esc(arrow_after)}</div>' if arrow_after else ""
        return box + arr

    top_nodes = top_lane.get("nodes", [])
    top_row = "".join(render_node(n, "→" if i + 1 < len(top_nodes) else None) for i, n in enumerate(top_nodes))

    bot_html = ""
    if bot_lane:
        # Render bottom lane right-to-left visual feedback or left-to-right with reverse arrows like IMG_4407
        b_nodes = bot_lane.get("nodes", [])
        rev_dir = bot_lane.get("reverse", True)
        sym = "←" if rev_dir else "→"
        bot_row = "".join(render_node(n, sym if i + 1 < len(b_nodes) else None) for i, n in enumerate(b_nodes))
        right_lbl = esc(edge_map.get(0, "现实对齐 / 轨迹落盘"))
        left_lbl = esc(edge_map.get(1, "模型与策略更新"))
        bot_brace = esc(edge_map.get(2, ""))
        brace_html = f'<div class="u-brace"><span>{bot_brace}</span></div>' if bot_brace else ""
        bot_html = f"""
        <div class="cross-arrows">
          <div class="up-link">↑ <span>{left_lbl}</span></div>
          <div class="down-link"><span>{right_lbl}</span> ↓</div>
        </div>
        <div class="swimlane offline">
          <div class="lane-head"><span class="lane-tag">{esc(bot_lane.get("name", "离线演化"))}</span><span class="lane-note">{esc(bot_lane.get("note", ""))}</span></div>
          <div class="node-row">{bot_row}</div>
          {brace_html}
        </div>"""

    kpi_html = ""
    if kpis:
        cols = "".join(
            f'<div class="kpi-item"><span class="kpi-val">{esc(k["value"])}</span><span class="kpi-lbl">{esc(k["label"])}</span></div>'
            for k in kpis
        )
        kpi_html = f'<div class="kpi-strip">{cols}</div>'

    top_loop_lbl = esc(top_lane.get("feedback_label", ""))
    top_loop_html = f'<div class="top-feedback">↺ {top_loop_lbl}</div>' if top_loop_lbl else ""
    emblem = _rgba_img_html(rgba_path, 76)

    body = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ width: 960px; background: #e8eef7; font-family: -apple-system, "PingFang SC", "Noto Sans CJK SC", sans-serif; color: #152238; padding: 18px; }}
      #stage {{ background: linear-gradient(180deg, #f7faff 0%, #eef4fc 100%); border: 1.5px solid #cfdced; border-radius: 16px; padding: 24px 28px 22px; box-shadow: 0 8px 24px rgba(21,34,56,.06); }}
      .header {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; margin-bottom: 18px; }}
      .kicker {{ font-size: 11px; font-weight: 700; letter-spacing: .12em; color: #ad3b2b; text-transform: uppercase; margin-bottom: 5px; font-family: "SF Mono", Menlo, monospace; }}
      h1 {{ font-size: 25px; font-weight: 800; line-height: 1.25; color: #101d30; letter-spacing: -.01em; }}
      .sub {{ font-size: 13.5px; color: #475b76; margin-top: 5px; line-height: 1.45; }}
      .swimlane {{ border: 1.5px solid #9ab0ce; border-radius: 12px; background: rgba(255,255,255,.72); padding: 14px 16px 16px; position: relative; }}
      .swimlane.offline {{ background: rgba(235,242,252,.78); border-style: solid; }}
      .lane-head {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 11px; }}
      .lane-tag {{ font-size: 12px; font-weight: 700; color: #234069; background: #dce7f7; padding: 2px 10px; border-radius: 999px; }}
      .lane-note {{ font-size: 11.5px; color: #526884; }}
      .top-feedback {{ font-size: 11.5px; color: #2b548a; font-weight: 600; text-align: right; margin-bottom: 6px; }}
      .node-row {{ display: flex; align-items: stretch; justify-content: space-between; gap: 6px; }}
      .node {{ flex: 1; background: #dce7f6; border: 1.5px solid #7d97bc; border-radius: 9px; padding: 11px 10px; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center; min-width: 0; }}
      .node-title {{ font-size: 14px; font-weight: 700; color: #122036; line-height: 1.3; }}
      .node-sub {{ font-size: 11.5px; color: #475d7a; margin-top: 4px; line-height: 1.35; }}
      .stack-node {{ background: #eef4fc; padding: 8px 9px; }}
      .stack-cap {{ font-size: 11.5px; font-weight: 700; color: #234069; margin-bottom: 5px; }}
      .stack-list {{ width: 100%; display: flex; flex-direction: column; gap: 3px; }}
      .cand-pill {{ font-size: 11px; padding: 2px 6px; border-radius: 5px; background: #dce7f6; border: 1px solid #8ea7c8; color: #1f3556; font-weight: 600; }}
      .cand-pill.active {{ background: #2b5b9e; border-color: #1f467d; color: #fff; }}
      .h-arrow {{ display: flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 800; color: #2e507d; padding: 0 2px; flex-shrink: 0; }}
      .cross-arrows {{ display: flex; justify-content: space-between; padding: 7px 46px; font-size: 12px; font-weight: 700; color: #274873; }}
      .cross-arrows span {{ background: #fff; border: 1px solid #b5c6de; padding: 1px 8px; border-radius: 999px; }}
      .u-brace {{ margin-top: 9px; border-top: 1.5px dashed #8c5a4c; padding-top: 5px; text-align: center; font-size: 11.5px; color: #9c3628; font-weight: 600; }}
      .kpi-strip {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 16px; padding-top: 13px; border-top: 1px solid #cfdbec; }}
      .kpi-item {{ display: flex; align-items: baseline; gap: 8px; justify-content: center; }}
      .kpi-val {{ font-size: 17px; font-weight: 800; color: #b43425; font-family: "SF Mono", Menlo, sans-serif; }}
      .kpi-lbl {{ font-size: 12.5px; font-weight: 600; color: #2d425e; }}
    </style></head><body><div id="stage">
      <div class="header">
        <div>
          <div class="kicker">{esc(spec.get("kicker", "SYSTEM ARCHITECTURE"))}</div>
          <h1>{esc(spec["title"])}</h1>
          {f'<div class="sub">{esc(spec["subtitle"])}</div>' if spec.get("subtitle") else ''}
        </div>
        {emblem}
      </div>
      <div class="swimlane online">
        <div class="lane-head"><span class="lane-tag">{esc(top_lane.get("name", "在线执行"))}</span><span class="lane-note">{esc(top_lane.get("note", ""))}</span></div>
        {top_loop_html}
        <div class="node-row">{top_row}</div>
      </div>
      {bot_html}
      {kpi_html}
    </div></body></html>"""
    return body, 960


def _html_infra_schematic(spec: dict[str, Any], rgba_path: Path | None) -> tuple[str, int]:
    clusters = spec.get("clusters") or []
    top_bar = spec.get("top_bar") or {}
    tl = spec.get("timeline_compare") or {}
    emblem = _rgba_img_html(rgba_path, 64)

    top_meters = ""
    for m in top_bar.get("meters", []):
        pct = max(4, min(100, int(m.get("pct", 50))))
        top_meters += (
            f'<div class="meter-wrap"><div class="meter-bar"><div class="meter-fill" style="width:{pct}%"></div></div>'
            f'<span class="meter-txt">{esc(m["label"])}</span></div>'
        )
    top_html = ""
    if top_bar:
        top_html = f"""
        <div class="top-sched">
          <div class="step-pill"><span class="num">①</span> {esc(top_bar.get("title", "Global Control"))}</div>
          <div class="meters">{top_meters}</div>
          {f'<div class="sched-box">{esc(top_bar["router"])}</div>' if top_bar.get("router") else ''}
        </div>"""

    cluster_cols = []
    badge_idx = 1 if top_bar else 0
    for c in clusters:
        mods_html = []
        for mod in c.get("modules", []):
            badge_idx += 1
            num_ch = CIRCLED[badge_idx - 1] if badge_idx <= len(CIRCLED) else str(badge_idx)
            blocks = ""
            if mod.get("blocks"):
                b_spans = "".join(
                    f'<span class="tok {"hl" if str(b).endswith("*") else ""}">{esc(str(b).rstrip("*"))}</span>'
                    for b in mod["blocks"]
                )
                blocks = f'<div class="tok-row">{b_spans}</div>'
            tiers = ""
            if mod.get("tiers"):
                t_rows = "".join(
                    f'<div class="tier-row"><span class="t-name">{esc(t["name"])}</span>'
                    f'<div class="t-bar"><div class="t-fill" style="width:{int(t.get("pct",50))}%"></div></div>'
                    f'<span class="t-val">{esc(t.get("val",""))}</span></div>'
                    for t in mod["tiers"]
                )
                tiers = f'<div class="tiers">{t_rows}</div>'
            bullets = ""
            if mod.get("items"):
                bullets = '<div class="mod-items">' + "".join(f'<div class="mod-it">▸ {esc(it)}</div>' for it in mod["items"]) + "</div>"
            desc_html = f'<div class="mod-desc">{esc(mod["desc"])}</div>' if mod.get("desc") else ""
            mods_html.append(
                f'<div class="mod-card"><div class="mod-title"><span class="num">{num_ch}</span> {esc(mod["title"])}</div>'
                f'{desc_html}{blocks}{tiers}{bullets}</div>'
            )
        tag_html = f'<span class="cluster-tag">{esc(c["tag"])}</span>' if c.get("tag") else ""
        cluster_cols.append(
            f'<div class="cluster-box"><div class="cluster-head">{esc(c["name"])}{tag_html}</div>'
            f'<div class="mod-stack">{"".join(mods_html)}</div></div>'
        )

    tl_html = ""
    if tl:
        opt_steps = " → ".join(f'<span>{esc(s)}</span>' for s in tl.get("optimized", []))
        typ_steps = " → ".join(f'<span>{esc(s)}</span>' for s in tl.get("typical", []))
        tl_html = f"""
        <div class="tl-box">
          <div class="tl-title">{esc(tl.get("title", "端到端开销对比"))}</div>
          <div class="tl-row opt"><span class="tl-lbl">{esc(tl.get("opt_label", "Optimized"))}</span><div class="tl-track green">{opt_steps}</div><span class="tl-save">{esc(tl.get("saving", ""))}</span></div>
          <div class="tl-row typ"><span class="tl-lbl">{esc(tl.get("typ_label", "Typical"))}</span><div class="tl-track gray">{typ_steps}</div></div>
        </div>"""

    body = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ width: 960px; background: #f3f6f4; font-family: "SF Mono", "PingFang SC", "Noto Sans CJK SC", sans-serif; color: #18221d; padding: 18px; }}
      #stage {{ background: #fafcfb; border: 1.5px solid #cbd8d0; border-radius: 14px; padding: 22px 26px; }}
      .hdr {{ display: flex; justify-content: space-between; align-items: center; gap: 14px; margin-bottom: 14px; padding-bottom: 11px; border-bottom: 1px solid #dce6df; }}
      .kicker {{ font-size: 11px; font-weight: 700; color: #15803d; letter-spacing: .1em; }}
      h1 {{ font-size: 22px; font-weight: 800; color: #111c16; margin-top: 3px; font-family: -apple-system, "PingFang SC", sans-serif; }}
      .sub {{ font-size: 12.5px; color: #4c5d53; margin-top: 3px; font-family: -apple-system, "PingFang SC", sans-serif; }}
      .num {{ display: inline-flex; align-items: center; justify-content: center; color: #15803d; font-weight: 800; margin-right: 4px; }}
      .top-sched {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; background: #eef7f1; border: 1px solid #b7dcc3; border-radius: 9px; padding: 9px 14px; margin-bottom: 14px; font-size: 12.5px; font-weight: 700; }}
      .meters {{ display: flex; gap: 16px; align-items: center; flex-wrap: wrap; }}
      .meter-wrap {{ display: flex; align-items: center; gap: 7px; font-size: 11.5px; color: #2f4237; }}
      .meter-bar {{ width: 84px; height: 11px; background: #fff; border: 1px solid #88b396; border-radius: 3px; overflow: hidden; }}
      .meter-fill {{ height: 100%; background: #22c55e; }}
      .sched-box {{ background: #fff; border: 1.5px solid #2f4f3c; padding: 4px 11px; border-radius: 6px; font-size: 12px; }}
      .grid {{ display: grid; grid-template-columns: repeat({max(1, len(cluster_cols))}, 1fr); gap: 14px; }}
      .cluster-box {{ border: 1.5px dashed #6ca882; border-radius: 11px; padding: 13px 14px; background: #ffffff; }}
      .cluster-head {{ font-size: 15px; font-weight: 800; color: #15803d; margin-bottom: 10px; display: flex; justify-content: space-between; align-items: center; }}
      .cluster-tag {{ font-size: 11px; font-weight: 600; color: #3f5949; background: #eaf5ee; padding: 2px 8px; border-radius: 999px; }}
      .mod-stack {{ display: flex; flex-direction: column; gap: 10px; }}
      .mod-card {{ border: 1px solid #d7e3db; border-radius: 8px; padding: 10px 12px; background: #f8fbf9; }}
      .mod-title {{ font-size: 13.5px; font-weight: 700; color: #14241b; font-family: -apple-system, "PingFang SC", sans-serif; }}
      .mod-desc {{ font-size: 11.8px; color: #4d6055; margin-top: 4px; line-height: 1.45; font-family: -apple-system, "PingFang SC", sans-serif; }}
      .tok-row {{ display: flex; gap: 5px; flex-wrap: wrap; margin-top: 8px; }}
      .tok {{ padding: 3px 8px; border: 1.5px solid #489e67; background: #dcfce7; color: #14532d; font-size: 11.5px; font-weight: 700; border-radius: 4px; }}
      .tok.hl {{ background: #fef2f2; border-color: #dc2626; color: #991b1b; }}
      .tiers {{ display: flex; flex-direction: column; gap: 5px; margin-top: 8px; }}
      .tier-row {{ display: grid; grid-template-columns: 78px 1fr auto; gap: 8px; align-items: center; font-size: 11px; }}
      .t-bar {{ height: 9px; background: #e8efe9; border: 1px solid #b6cbbd; border-radius: 3px; overflow: hidden; }}
      .t-fill {{ height: 100%; background: linear-gradient(90deg, #22c55e, #86efac); }}
      .t-val {{ color: #3b4f43; font-weight: 600; }}
      .mod-items {{ margin-top: 6px; display: flex; flex-direction: column; gap: 3px; font-size: 11.6px; color: #2c3e33; font-family: -apple-system, "PingFang SC", sans-serif; }}
      .tl-box {{ margin-top: 14px; background: #fff; border: 1px solid #d4e0d8; border-radius: 9px; padding: 10px 14px; }}
      .tl-title {{ font-size: 12px; font-weight: 700; color: #2a3d32; margin-bottom: 6px; }}
      .tl-row {{ display: flex; align-items: center; gap: 10px; font-size: 11.5px; margin-top: 4px; }}
      .tl-lbl {{ width: 78px; font-weight: 700; }}
      .tl-row.opt .tl-lbl {{ color: #15803d; }}
      .tl-row.typ .tl-lbl {{ color: #64748b; }}
      .tl-track {{ padding: 3px 10px; border-radius: 999px; font-weight: 600; }}
      .tl-track.green {{ background: #dcfce7; border: 1.5px solid #16a34a; color: #14532d; }}
      .tl-track.gray {{ background: #f1f5f9; border: 1px dashed #94a3b8; color: #475569; padding-right: 48px; }}
      .tl-save {{ color: #15803d; font-weight: 700; }}
    </style></head><body><div id="stage">
      <div class="hdr">
        <div>
          <div class="kicker">{esc(spec.get("kicker", "SYSTEMS & PROTOCOL SCHEMATIC"))}</div>
          <h1>{esc(spec["title"])}</h1>
          {f'<div class="sub">{esc(spec["subtitle"])}</div>' if spec.get("subtitle") else ''}
        </div>
        {emblem}
      </div>
      {top_html}
      <div class="grid">{"".join(cluster_cols)}</div>
      {tl_html}
    </div></body></html>"""
    return body, 960


def _html_bento_dashboard(spec: dict[str, Any], rgba_path: Path | None) -> tuple[str, int]:
    kpis = spec.get("kpis") or []
    panels = spec.get("panels") or []
    emblem = _rgba_img_html(rgba_path, 66)
    palette = ["#111827", "#2563eb", "#d97706", "#059669", "#7c3aed", "#dc2626"]

    kpi_cards = ""
    for i, k in enumerate(kpis):
        dot_c = palette[i % len(palette)]
        sub_h = f'<div class="kpi-sub">{esc(k["sub"])}</div>' if k.get("sub") else ""
        kpi_cards += (
            f'<div class="kpi-card"><div class="kpi-top"><span class="dot" style="background:{dot_c}"></span>{esc(k["label"])}</div>'
            f'<div class="kpi-num">{esc(k["value"])}</div>{sub_h}</div>'
        )

    panel_cards = []
    for idx, p in enumerate(panels, 1):
        kind = p.get("kind", "hbar")
        content = ""
        if kind == "hbar":
            rows = p.get("rows") or []
            max_v = max([float(r.get("num", 1.0)) for r in rows] + [1.0])
            r_html = []
            for r_i, r in enumerate(rows):
                w_pct = max(3.0, min(100.0, (float(r.get("num", 0.0)) / max_v) * 100.0))
                bar_c = r.get("color") or palette[r_i % len(palette)]
                delta = str(r.get("delta", ""))
                d_cls = "pos" if delta.startswith("+") else ("neg" if delta.startswith("-") else "neu")
                delta_h = f'<div class="hb-delta {d_cls}">{esc(delta)}</div>' if delta else ""
                r_html.append(
                    f'<div class="hb-row"><div class="hb-name">{esc(r["label"])}</div>'
                    f'<div class="hb-track"><div class="hb-fill" style="width:{w_pct:.1f}%;background:{bar_c}"></div></div>'
                    f'<div class="hb-val">{esc(r.get("display", r.get("num", "")))}</div>{delta_h}</div>'
                )
            content = f'<div class="hb-list">{"".join(r_html)}</div>'
        elif kind == "stacked":
            segs = p.get("segments") or []
            seg_html = "".join(
                f'<div class="st-seg" style="width:{max(6, float(s.get("pct", 10)))}%;background:{s.get("color") or palette[i % len(palette)]}">'
                f'<span>{esc(s["label"]) + (" " + esc(s.get("display", "")) if float(s.get("pct", 10)) >= 24 else "")}</span></div>'
                for i, s in enumerate(segs)
            )
            lg_row = '<div class="st-legend">' + "".join(
                f'<span><i style="background:{s.get("color") or palette[i % len(palette)]}"></i>{esc(s["label"])} ({esc(s.get("display", str(s.get("pct",""))+"%"))})</span>'
                for i, s in enumerate(segs)
            ) + "</div>"
            extra_rows = ""
            if p.get("rows"):
                extra_rows = '<div class="mini-tbl">' + "".join(
                    f'<div class="mt-row"><span><strong>{esc(r["label"])}</strong></span><span>{esc(r.get("desc",""))}</span><span class="mt-val">{esc(r.get("display",""))}</span></div>'
                    for r in p["rows"]
                ) + "</div>"
            content = f'<div class="st-bar">{seg_html}</div>{lg_row}{extra_rows}'
        else:  # table / matrix
            headers = p.get("headers") or ["维度", "机制说明", "核心指标"]
            th = "".join(f"<th>{esc(h)}</th>" for h in headers)
            trs = "".join(
                "<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>"
                for row in (p.get("rows") or [])
            )
            content = f'<table class="b-table"><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'

        foot = f'<div class="p-foot">{esc(p["note"])}</div>' if p.get("note") else ""
        tk_h = f'<div class="p-takeaway">{esc(p["takeaway"])}</div>' if p.get("takeaway") else ""
        panel_cards.append(
            f'<div class="bento-card"><div class="p-head"><div><span class="p-idx">{idx:02d}</span>'
            f'<span class="p-title">{esc(p["title"])}</span></div>'
            f'<span class="p-unit">{esc(p.get("unit", ""))}</span></div>'
            f'{tk_h}{content}{foot}</div>'
        )

    body = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ width: 960px; background: #f3f4f6; font-family: -apple-system, "PingFang SC", "Noto Sans CJK SC", sans-serif; color: #111827; padding: 18px; }}
      #stage {{ background: #f3f4f6; padding: 6px 8px; }}
      .mast {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; margin-bottom: 14px; }}
      .kicker {{ font-size: 11.5px; font-weight: 700; color: #2563eb; margin-bottom: 4px; }}
      h1 {{ font-size: 28px; font-weight: 900; letter-spacing: -.02em; color: #0f172a; }}
      .sub {{ font-size: 13px; color: #4b5563; margin-top: 4px; max-width: 680px; line-height: 1.45; }}
      .stamp {{ text-align: right; font-size: 11px; color: #6b7280; flex-shrink: 0; }}
      .stamp b {{ display: block; font-size: 16px; color: #111827; font-family: "SF Mono", Menlo, monospace; }}
      .kpi-grid {{ display: grid; grid-template-columns: repeat({max(1, min(6, len(kpis)))}, 1fr); gap: 10px; margin-bottom: 14px; }}
      .kpi-card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 10px; padding: 11px 12px; }}
      .kpi-top {{ font-size: 11px; color: #4b5563; font-weight: 600; display: flex; align-items: center; gap: 5px; }}
      .dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; }}
      .kpi-num {{ font-size: 22px; font-weight: 900; color: #0f172a; margin: 4px 0 2px; font-family: "SF Mono", Menlo, sans-serif; }}
      .kpi-sub {{ font-size: 10.5px; color: #6b7280; }}
      .bento-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }}
      .bento-card {{ background: #fff; border: 1px solid #e5e7eb; border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; gap: 8px; }}
      .p-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }}
      .p-idx {{ font-size: 11.5px; font-weight: 800; color: #2563eb; margin-right: 6px; font-family: "SF Mono", Menlo, monospace; }}
      .p-title {{ font-size: 15.5px; font-weight: 800; color: #111827; }}
      .p-unit {{ font-size: 10.8px; color: #6b7280; }}
      .p-takeaway {{ font-size: 11.8px; color: #4b5563; line-height: 1.4; }}
      .hb-list {{ display: flex; flex-direction: column; gap: 7px; margin-top: 2px; }}
      .hb-row {{ display: grid; grid-template-columns: 108px 1fr auto auto; gap: 8px; align-items: center; font-size: 12px; }}
      .hb-name {{ font-weight: 600; color: #1f2937; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
      .hb-track {{ height: 12px; background: #f1f5f9; border-radius: 4px; overflow: hidden; }}
      .hb-fill {{ height: 100%; border-radius: 4px; }}
      .hb-val {{ font-family: "SF Mono", Menlo, monospace; font-weight: 700; font-size: 11.8px; color: #111827; text-align: right; min-width: 44px; }}
      .hb-delta {{ font-family: "SF Mono", Menlo, monospace; font-size: 11px; font-weight: 700; min-width: 46px; text-align: right; }}
      .hb-delta.pos {{ color: #059669; }} .hb-delta.neg {{ color: #dc2626; }} .hb-delta.neu {{ color: #6b7280; }}
      .st-bar {{ display: flex; height: 24px; border-radius: 6px; overflow: hidden; gap: 2px; margin-top: 2px; }}
      .st-seg {{ display: flex; align-items: center; justify-content: center; color: #fff; font-size: 10.5px; font-weight: 700; white-space: nowrap; overflow: hidden; padding: 0 4px; }}
      .st-legend {{ display: flex; flex-wrap: wrap; gap: 10px; font-size: 10.5px; color: #4b5563; margin-top: 3px; }}
      .st-legend i {{ display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px; vertical-align: -1px; }}
      .mini-tbl {{ display: flex; flex-direction: column; gap: 5px; margin-top: 6px; font-size: 11.5px; }}
      .mt-row {{ display: grid; grid-template-columns: 100px 1fr auto; gap: 8px; padding-bottom: 4px; border-bottom: 1px solid #f3f4f6; color: #374151; }}
      .mt-val {{ font-family: "SF Mono", Menlo, monospace; font-weight: 700; color: #111827; }}
      .b-table {{ width: 100%; border-collapse: collapse; font-size: 11.5px; }}
      .b-table th {{ text-align: left; color: #6b7280; font-weight: 600; padding: 5px 6px; border-bottom: 1px solid #e5e7eb; font-size: 10.8px; }}
      .b-table td {{ padding: 5.5px 6px; border-bottom: 1px solid #f3f4f6; color: #1f2937; }}
      .p-foot {{ margin-top: auto; padding-top: 6px; border-top: 1px dashed #e5e7eb; font-size: 10.3px; color: #6b7280; line-height: 1.4; }}
      .footer {{ margin-top: 12px; font-size: 10.5px; color: #6b7280; display: flex; justify-content: space-between; }}
    </style></head><body><div id="stage">
      <div class="mast">
        <div>
          <div class="kicker">{esc(spec.get("kicker", "BENCHMARK & DATA LANDSCAPE"))}</div>
          <h1>{esc(spec["title"])}</h1>
          {f'<div class="sub">{esc(spec["subtitle"])}</div>' if spec.get("subtitle") else ''}
        </div>
        <div style="display:flex;align-items:center;gap:12px;">
          {f'<div class="stamp">口径与来源<b>{esc(spec["stamp"])}</b></div>' if spec.get("stamp") else ''}
          {emblem}
        </div>
      </div>
      {f'<div class="kpi-grid">{kpi_cards}</div>' if kpis else ''}
      <div class="bento-grid">{"".join(panel_cards)}</div>
      {f'<div class="footer"><span>{esc(spec["footer"])}</span></div>' if spec.get("footer") else ''}
    </div></body></html>"""
    return body, 960


def _svg_quant_chart(ch: dict[str, Any]) -> str:
    w, h = 420, 210
    pad_l, pad_r, pad_t, pad_b = 42, 68, 18, 28
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    kind = ch.get("kind", "line")
    x_labels = ch.get("x_labels") or []
    series_list = ch.get("series") or []
    colors = ["#16263b", "#b08d44", "#a63232", "#2563eb"]

    all_vals: list[float] = []
    for s in series_list:
        all_vals.extend(float(v) for v in s.get("values", []))
    if ch.get("baseline") is not None:
        all_vals.append(float(ch["baseline"]))
    vmin = min(all_vals) if all_vals else 0.0
    vmax = max(all_vals) if all_vals else 1.0
    if kind == "bar" or (vmin >= 0.0 and vmax <= 100.0 and vmin < 25.0):
        vmin = min(0.0, vmin)
    span = (vmax - vmin) or 1.0
    if vmin == 0.0 and 95.0 <= vmax <= 100.0:
        y_min, y_max = 0.0, 105.0
        grid_vals = [0.0, 25.0, 50.0, 75.0, 100.0]
    else:
        y_min = vmin - 0.06 * span if (kind != "bar" and vmin < 0) else vmin
        y_max = math.ceil((vmax + 0.12 * span) / 10.0) * 10.0 if vmax > 20 else vmax + 0.12 * span
        grid_vals = [y_min + (y_max - y_min) * (step / 4.0) for step in range(5)]

    def y_px(val: float) -> float:
        return pad_t + ph - ((val - y_min) / ((y_max - y_min) or 1.0)) * ph

    elems: list[str] = []
    # Grid lines
    for yv in grid_vals:
        yp = y_px(yv)
        lbl = f"{int(round(yv))}" if abs(yv - round(yv)) < 0.05 else (f"{yv:.0f}" if abs(y_max - y_min) >= 12 else f"{yv:.2f}")
        elems.append(f'<line x1="{pad_l}" y1="{yp:.1f}" x2="{pad_l+pw}" y2="{yp:.1f}" stroke="#eef1f5" stroke-width="1"/>')
        elems.append(f'<text x="{pad_l-6}" y="{yp+3.5:.1f}" text-anchor="end" font-size="9.5" fill="#64748b">{lbl}</text>')

    if ch.get("shade"):
        s0, s1 = ch["shade"].get("from_idx", 0), ch["shade"].get("to_idx", max(1, len(x_labels) - 1))
        n_pts = max(2, len(x_labels))
        sx0 = pad_l + (s0 / (n_pts - 1)) * pw
        sx1 = pad_l + (s1 / (n_pts - 1)) * pw
        elems.append(f'<rect x="{sx0:.1f}" y="{pad_t}" width="{max(8.0, sx1-sx0):.1f}" height="{ph}" fill="#fbe9e7" opacity="0.65"/>')
        if ch["shade"].get("label"):
            elems.append(f'<text x="{(sx0+sx1)/2:.1f}" y="{pad_t+12}" text-anchor="middle" font-size="9.2" font-weight="700" fill="#a63232">{esc(ch["shade"]["label"])}</text>')

    if ch.get("baseline") is not None:
        by = y_px(float(ch["baseline"]))
        elems.append(f'<line x1="{pad_l}" y1="{by:.1f}" x2="{pad_l+pw}" y2="{by:.1f}" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="4,3"/>')
        if ch.get("baseline_label"):
            elems.append(f'<text x="{pad_l+4}" y="{by-4:.1f}" font-size="9" fill="#64748b">{esc(ch["baseline_label"])}</text>')

    if kind == "bar" and series_list:
        vals = [float(v) for v in series_list[0].get("values", [])]
        n_b = max(1, len(vals))
        slot = pw / n_b
        bw = min(44.0, slot * 0.58)
        for i, v in enumerate(vals):
            cx = pad_l + (i + 0.5) * slot
            top_y = y_px(v)
            base_y = y_px(0.0)
            bar_c = colors[1] if i >= n_b - 2 and n_b >= 3 else colors[0]
            elems.append(f'<rect x="{cx - bw/2:.1f}" y="{top_y:.1f}" width="{bw:.1f}" height="{max(2.0, base_y - top_y):.1f}" fill="{bar_c}" rx="2"/>')
            disp = (series_list[0].get("PointLabels") or series_list[0].get("point_labels") or [None]*n_b)[i] or (f"{v:.1f}" if v % 1 else f"{int(v)}")
            elems.append(f'<text x="{cx:.1f}" y="{top_y-5:.1f}" text-anchor="middle" font-size="9.8" font-weight="700" fill="#16263b">{esc(disp)}</text>')
            if i < len(x_labels):
                elems.append(f'<text x="{cx:.1f}" y="{pad_t+ph+15}" text-anchor="middle" font-size="9.5" fill="#475569">{esc(x_labels[i])}</text>')
    else:
        for s_idx, s in enumerate(series_list):
            vals = [float(v) for v in s.get("values", [])]
            if not vals:
                continue
            col = s.get("color") or colors[s_idx % len(colors)]
            n_pts = max(2, len(vals))
            pts = [(pad_l + (i / (n_pts - 1)) * pw if len(vals) > 1 else pad_l + pw / 2, y_px(v)) for i, v in enumerate(vals)]
            d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
            elems.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="2.2" stroke-linejoin="round"/>')
            for x, y in pts:
                elems.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.8" fill="{col}"/>')
            lx, ly = pts[-1]
            callout = s.get("callout") or f"{vals[-1]:g}"
            y_off = (s_idx - (len(series_list) - 1) / 2.0) * 11.0
            elems.append(f'<text x="{lx+6:.1f}" y="{ly+3.5+y_off:.1f}" font-size="10" font-weight="800" fill="{col}">{esc(callout)}</text>')
        if x_labels:
            step_x = max(1, (len(x_labels) - 1) // 4)
            idxs = sorted(set(list(range(0, len(x_labels), step_x)) + [len(x_labels) - 1]))
            for i in idxs:
                xp = pad_l + (i / max(1, len(x_labels) - 1)) * pw
                elems.append(f'<text x="{xp:.1f}" y="{pad_t+ph+15}" text-anchor="middle" font-size="9.3" fill="#475569">{esc(x_labels[i])}</text>')

    elems.append(f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t+ph}" stroke="#cbd5e1" stroke-width="1"/>')
    elems.append(f'<line x1="{pad_l}" y1="{pad_t+ph}" x2="{pad_l+pw}" y2="{pad_t+ph}" stroke="#94a3b8" stroke-width="1.1"/>')
    return f'<svg viewBox="0 0 {w} {h}" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg">{"".join(elems)}</svg>'


def _html_quant_small_multiples(spec: dict[str, Any], rgba_path: Path | None) -> tuple[str, int]:
    charts = spec.get("charts") or []
    emblem = _rgba_img_html(rgba_path, 58)
    panels = []
    for ch in charts:
        legend = ""
        if len(ch.get("series", [])) > 1:
            colors = ["#16263b", "#b08d44", "#a63232", "#2563eb"]
            lg = "".join(
                f'<span class="lg-it"><i style="background:{s.get("color") or colors[i%len(colors)]}"></i>{esc(s.get("name",""))}</span>'
                for i, s in enumerate(ch["series"])
            )
            legend = f'<div class="lg">{lg}</div>'
        note_h = f'<div class="q-note">{esc(ch["note"])}</div>' if ch.get("note") else ""
        src_h = f'<div class="q-src">{esc(ch["source"])}</div>' if ch.get("source") else ""
        panels.append(
            f'<div class="q-panel"><div class="q-head"><span class="q-title">{esc(ch["title"])}</span>{legend}</div>'
            f'{note_h}{_svg_quant_chart(ch)}{src_h}</div>'
        )
    body = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ width: 960px; background: #ffffff; font-family: -apple-system, "PingFang SC", "Noto Sans CJK SC", sans-serif; color: #0f172a; padding: 18px 22px; }}
      #stage {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 20px 24px; }}
      .hdr {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; border-bottom: 2px solid #16263b; padding-bottom: 10px; margin-bottom: 16px; }}
      h1 {{ font-size: 21px; font-weight: 800; color: #0f172a; }}
      .sub {{ font-size: 12.5px; color: #64748b; margin-top: 4px; }}
      .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px 20px; }}
      .q-panel {{ display: flex; flex-direction: column; gap: 3px; }}
      .q-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }}
      .q-title {{ font-size: 13.5px; font-weight: 800; color: #16263b; }}
      .q-note {{ font-size: 11px; color: #64748b; }}
      .lg {{ display: flex; gap: 9px; font-size: 10.5px; color: #475569; }}
      .lg-it {{ display: inline-flex; align-items: center; gap: 4px; }}
      .lg-it i {{ width: 11px; height: 2.5px; display: inline-block; }}
      .q-src {{ font-size: 10px; color: #94a3b8; margin-top: -2px; }}
      .foot {{ margin-top: 12px; padding-top: 8px; border-top: 1px solid #e2e8f0; font-size: 10.8px; color: #64748b; }}
    </style></head><body><div id="stage">
      <div class="hdr">
        <div>
          <h1>{esc(spec["title"])}</h1>
          {f'<div class="sub">{esc(spec["subtitle"])}</div>' if spec.get("subtitle") else ''}
        </div>
        {emblem}
      </div>
      <div class="grid">{"".join(panels)}</div>
      {f'<div class="foot">{esc(spec["footer"])}</div>' if spec.get("footer") else ''}
    </div></body></html>"""
    return body, 960


def _svg_tufte_curve(c: dict[str, Any]) -> str:
    w, h = 400, 165
    ox, oy, pw, ph = 26, 138, 354, 118
    shape = c.get("shape", "bell")
    hl = c.get("highlight", "")
    xticks = c.get("xticks") or []
    parts: list[str] = []

    if shape == "bars":
        vals = [float(v) for v in (c.get("values") or [1, 1, 1, 1, 1])]
        vals2 = [float(v) for v in (c.get("values2") or [])]
        vmax = max(vals + vals2 + [1.0])
        n = len(vals)
        slot = pw / n
        for i, v in enumerate(vals):
            cx = ox + (i + 0.5) * slot
            bh = (v / vmax) * (ph * 0.84)
            if vals2:
                parts.append(f'<rect x="{cx-10:.1f}" y="{oy-bh:.1f}" width="9" height="{bh:.1f}" fill="#111"/>')
                bh2 = (vals2[i] / vmax) * (ph * 0.84) if i < len(vals2) else 0
                parts.append(f'<rect x="{cx+1:.1f}" y="{oy-bh2:.1f}" width="9" height="{bh2:.1f}" fill="#c81e3a"/>')
            else:
                col = "#c81e3a" if i == c.get("highlight_idx", -1) else "#111"
                parts.append(f'<rect x="{cx-13:.1f}" y="{oy-bh:.1f}" width="26" height="{bh:.1f}" fill="{col}"/>')
        if hl:
            parts.append(f'<text x="{ox+pw/2:.1f}" y="{oy-ph*0.78:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#c81e3a">{esc(hl)}</text>')
    else:
        pts: list[tuple[float, float]] = []
        for i in range(61):
            t = i / 60.0
            if shape == "decay":
                y = math.exp(-3.4 * t)
            elif shape == "pass_k":
                # Dual curve: pass@k rises (black), pass^k decays (crimson dashed)
                y = 1.0 - (0.55 ** (1 + t * 7))
            elif shape == "lognormal":
                x = max(0.05, t * 3.5)
                y = min(1.0, (1.0 / (x * 0.65)) * math.exp(-((math.log(x) + 0.25) ** 2) / 0.45) * 0.52)
            elif shape == "powerlaw":
                y = 1.0 - 0.82 * t
            elif shape == "sigmoid":
                y = 1.0 / (1.0 + math.exp(-10 * (t - 0.5)))
            else:  # bell
                y = math.exp(-((t - 0.5) ** 2) / 0.042)
            pts.append((ox + t * pw, oy - y * (ph * 0.86)))

        if shape in ("bell", "decay"):
            i0, i1 = (20, 40) if shape == "bell" else (22, 55)
            poly = [(pts[i0][0], oy)] + pts[i0 : i1 + 1] + [(pts[i1][0], oy)]
            p_str = " ".join(f"{x:.1f},{y:.1f}" for x, y in poly)
            parts.append(f'<polygon points="{p_str}" fill="#f9d5dc" opacity="0.75"/>')
        if shape == "pass_k":
            pts2 = [(ox + (i / 60.0) * pw, oy - (0.72 ** (1 + (i / 60.0) * 7)) * (ph * 0.86)) for i in range(61)]
            d2 = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts2)
            parts.append(f'<path d="{d2}" fill="none" stroke="#c81e3a" stroke-width="2.2" stroke-dasharray="5,3"/>')
        if shape == "powerlaw":
            pts2 = [(ox + (i / 60.0) * pw, oy - max(0.02, 1.0 - 0.55 * (i / 60.0) - 0.43 * ((i / 60.0) ** 2.3)) * (ph * 0.86)) for i in range(61)]
            d2 = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts2)
            parts.append(f'<path d="{d2}" fill="none" stroke="#c81e3a" stroke-width="1.8" stroke-dasharray="4,3"/>')
        if shape == "lognormal":
            mx, ax = ox + 0.24 * pw, ox + 0.36 * pw
            parts.append(f'<line x1="{mx:.1f}" y1="{oy-ph*0.88:.1f}" x2="{mx:.1f}" y2="{oy}" stroke="#111" stroke-dasharray="3,3"/>')
            parts.append(f'<line x1="{ax:.1f}" y1="{oy-ph*0.88:.1f}" x2="{ax:.1f}" y2="{oy}" stroke="#c81e3a" stroke-dasharray="3,3"/>')

        d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        parts.append(f'<path d="{d}" fill="none" stroke="#111111" stroke-width="2.3"/>')
        if hl:
            parts.append(f'<text x="{ox+pw*0.56:.1f}" y="{oy-ph*0.52:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#c81e3a">{esc(hl)}</text>')

    parts.append(f'<line x1="{ox}" y1="{oy-ph}" x2="{ox}" y2="{oy}" stroke="#334155" stroke-width="1.1"/>')
    parts.append(f'<line x1="{ox}" y1="{oy}" x2="{ox+pw}" y2="{oy}" stroke="#334155" stroke-width="1.1"/>')
    for idx, tk in enumerate(xticks):
        tx = ox + ((idx + 0.5) / max(1, len(xticks))) * pw
        parts.append(f'<text x="{tx:.1f}" y="{oy+15}" text-anchor="middle" font-size="9.8" fill="#334155">{esc(tk)}</text>')
    return f'<svg viewBox="0 0 {w} {h}" width="100%" height="auto" xmlns="http://www.w3.org/2000/svg">{"".join(parts)}</svg>'


def _html_math_intuition_grid(spec: dict[str, Any], rgba_path: Path | None) -> tuple[str, int]:
    concepts = spec.get("concepts") or []
    dag = spec.get("synthesis_dag") or {}
    emblem = _rgba_img_html(rgba_path, 56)

    cards = []
    for i, c in enumerate(concepts):
        num = CIRCLED[i] if i < len(CIRCLED) else f"{i+1}."
        ex_h = f'<div class="m-ex">例：{esc(c["example"])}</div>' if c.get("example") else ""
        cards.append(
            f'<div class="m-cell"><div class="m-title">{num} {esc(c["title"])}</div>'
            f'<div class="m-intuit">{esc(c.get("intuition", ""))}</div>'
            f'{ex_h}{_svg_tufte_curve(c)}</div>'
        )
    if dag:
        steps_html = "".join(
            f'<div class="dag-chain"><span class="dag-box {"red" if r.get("highlight") else ""}">{esc(r["from"])}</span>'
            f'<span class="dag-arr">── {esc(r.get("via",""))} ──▶</span>'
            f'<span class="dag-box {"red" if r.get("to_highlight", True) else ""}">{esc(r["to"])}</span></div>'
            for r in (dag.get("links") or [])
        )
        cards.append(
            f'<div class="m-cell dag-cell"><div class="m-title">{esc(dag.get("title", "它们怎么连在一起"))}</div>'
            f'<div class="m-intuit">{esc(dag.get("takeaway", ""))}</div>'
            f'<div class="dag-body">{steps_html}</div></div>'
        )

    body = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ width: 940px; background: #ffffff; font-family: -apple-system, "PingFang SC", "Noto Sans CJK SC", sans-serif; color: #111111; padding: 20px 24px; }}
      #stage {{ background: #ffffff; padding: 8px 10px; }}
      .top {{ display: flex; justify-content: center; align-items: center; gap: 14px; margin-bottom: 18px; }}
      h1 {{ font-size: 23px; font-weight: 800; text-align: center; color: #111111; }}
      .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px 26px; }}
      .m-cell {{ display: flex; flex-direction: column; gap: 2px; }}
      .m-title {{ font-size: 15.5px; font-weight: 800; color: #111111; }}
      .m-intuit {{ font-size: 12.5px; font-weight: 600; color: #c81e3a; }}
      .m-ex {{ font-size: 11.2px; color: #6b7280; margin-bottom: 2px; }}
      .dag-body {{ margin-top: 10px; display: flex; flex-direction: column; gap: 9px; padding: 10px 12px; background: #fafafa; border-radius: 8px; border: 1px solid #e5e7eb; }}
      .dag-chain {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 12px; }}
      .dag-box {{ padding: 4px 10px; border: 1.5px solid #111; border-radius: 6px; font-weight: 700; background: #fff; }}
      .dag-box.red {{ border-color: #c81e3a; color: #c81e3a; background: #fff5f6; }}
      .dag-arr {{ font-size: 11px; color: #6b7280; font-weight: 600; }}
    </style></head><body><div id="stage">
      <div class="top"><h1>{esc(spec["title"])}</h1>{emblem}</div>
      <div class="grid">{"".join(cards)}</div>
    </div></body></html>"""
    return body, 940


def _html_editorial_story(spec: dict[str, Any], rgba_path: Path | None) -> tuple[str, int]:
    zones = spec.get("zones") or []
    emblem = _rgba_img_html(rgba_path, 78)
    colors = [("#edf4f0", "#1f4738"), ("#f8ece7", "#b6533f"), ("#ecf1f7", "#2f5d7c"), ("#f5f0e4", "#8a5a19")]
    z_cards = []
    for i, z in enumerate(zones):
        bg, fg = colors[i % len(colors)]
        pts = "".join(f'<li>{esc(p)}</li>' for p in (z.get("points") or []))
        vis_h = f'<div class="z-desc">{esc(z["visual"])}</div>' if z.get("visual") else ""
        pts_h = f"<ul>{pts}</ul>" if pts else ""
        z_cards.append(
            f'<div class="z-card" style="background:{bg};border-color:{fg}44">'
            f'<div class="z-num" style="background:{fg}">{i+1}</div>'
            f'<div class="z-head" style="color:{fg}">{esc(z["heading"])}</div>'
            f'{vis_h}{pts_h}</div>'
        )
    body = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><style>
      * {{ box-sizing: border-box; margin: 0; padding: 0; }}
      body {{ width: 960px; background: #faf6ec; font-family: -apple-system, "PingFang SC", "Noto Sans CJK SC", sans-serif; color: #26231e; padding: 18px; }}
      #stage {{ background: #fffdf7; border: 1.5px solid #dfd7c6; border-radius: 16px; padding: 24px 28px; }}
      .hdr {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; margin-bottom: 18px; }}
      .kicker {{ font-size: 11.5px; font-weight: 700; color: #b6533f; letter-spacing: .1em; }}
      h1 {{ font-size: 25px; font-weight: 800; color: #1f1c18; margin-top: 4px; font-family: "Songti SC", "Noto Serif CJK SC", serif; }}
      .sub {{ font-size: 13px; color: #5c5549; margin-top: 5px; }}
      .z-grid {{ display: grid; grid-template-columns: repeat({max(1, min(4, len(z_cards)))}, 1fr); gap: 14px; }}
      .z-card {{ border: 1.5px solid; border-radius: 12px; padding: 15px 14px; display: flex; flex-direction: column; gap: 7px; }}
      .z-num {{ width: 24px; height: 24px; border-radius: 50%; color: #fff; font-weight: 800; font-size: 12.5px; display: flex; align-items: center; justify-content: center; }}
      .z-head {{ font-size: 16px; font-weight: 800; }}
      .z-desc {{ font-size: 12.5px; color: #3c3730; line-height: 1.5; }}
      ul {{ padding-left: 16px; font-size: 12px; color: #464038; line-height: 1.55; display: flex; flex-direction: column; gap: 4px; }}
      .banner {{ margin-top: 16px; background: #1f4738; color: #fffdf7; border-radius: 10px; padding: 11px 18px; font-size: 14px; font-weight: 700; text-align: center; }}
    </style></head><body><div id="stage">
      <div class="hdr"><div><div class="kicker">{esc(spec.get("kicker", "CONCEPT PLAYBOOK"))}</div><h1>{esc(spec["title"])}</h1>
      {f'<div class="sub">{esc(spec["subtitle"])}</div>' if spec.get("subtitle") else ''}</div>{emblem}</div>
      <div class="z-grid">{"".join(z_cards)}</div>
      {f'<div class="banner">{esc(spec["bottom_banner"])}</div>' if spec.get("bottom_banner") else ''}
    </div></body></html>"""
    return body, 960


RENDERERS = {
    "dual-loop-arch": _html_dual_loop_arch,
    "infra-schematic": _html_infra_schematic,
    "bento-dashboard": _html_bento_dashboard,
    "quant-small-multiples": _html_quant_small_multiples,
    "math-intuition-grid": _html_math_intuition_grid,
    "editorial-story": _html_editorial_story,
    **V2_RENDERERS,
}


QA_JS = """
window.addEventListener('load', () => {
  const stage = document.getElementById('stage') || document.body;
  const r = stage.getBoundingClientRect();
  const problems = [];
  if (document.documentElement.scrollWidth > window.innerWidth + 3) {
    problems.push('horizontal overflow: ' + document.documentElement.scrollWidth + ' > ' + window.innerWidth);
  }
  for (const img of document.querySelectorAll('img')) {
    if (!img.complete || img.naturalWidth === 0) problems.push('broken image');
  }
  const pre = document.createElement('pre');
  pre.id = '__studio_qa';
  pre.style.display = 'none';
  pre.textContent = JSON.stringify({
    problems,
    box: {x: Math.max(0, Math.floor(r.left)), y: Math.max(0, Math.floor(r.top)), w: Math.ceil(r.width), h: Math.ceil(r.height)}
  });
  document.body.appendChild(pre);
});
"""


def render_spec_to_png(
    spec: dict[str, Any],
    out_path: Path,
    *,
    rgba_path: Path | None = None,
    scale: float = 2.0,
) -> dict[str, Any]:
    info = classify_spec(spec)
    arch = info["archetype"]
    if arch == "anim-micro-loop" or out_path.suffix.lower() == ".gif":
        rep = render_anim_micro_loop(spec, out_path)
        rep["problems"] = rep["qa"].get("issues", [])
        rep["missing_labels"] = []
        return rep
    builder = RENDERERS[arch]
    page_html, vw = builder(spec, rgba_path)
    page_html = page_html.replace("</body>", f"<script>{QA_JS}</script></body>")

    # Sync spec.labels with visible strings if auto_sync_labels is set, otherwise verify declared labels appear
    visible_plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<style[\s\S]*?</style>|<script[\s\S]*?</script>|<[^>]+>", " ", page_html))).strip()
    declared_labels = [str(x).strip() for x in (spec.get("labels") or []) if str(x).strip()]
    missing_labels = [lb for lb in declared_labels if lb not in visible_plain]

    out_path = out_path.expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    vh = 1400
    chrome_bin = find_chrome()

    fd, tmp_html = tempfile.mkstemp(prefix=".infographic-", suffix=".html", dir=out_path.parent)
    os.close(fd)
    tmp_p = Path(tmp_html)
    raw_p = out_path.with_name(".full-" + out_path.name + ".png")
    try:
        tmp_p.write_text(page_html, encoding="utf-8")
        flags = [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-sandbox",
            "--allow-file-access-from-files",
            f"--window-size={vw},{vh}",
            f"--force-device-scale-factor={scale}",
            "--virtual-time-budget=8000",
        ]
        dom = subprocess.run(flags + ["--dump-dom", tmp_p.as_uri()], capture_output=True, text=True, timeout=90).stdout
        m = re.search(r'<pre id="__studio_qa"[^>]*>(.*?)</pre>', dom, re.S)
        qa = json.loads(html.unescape(m.group(1))) if m else {"problems": ["QA script did not execute"], "box": None}
        if missing_labels and spec.get("strict_labels", False):
            qa["problems"].append(f"declared labels not rendered: {missing_labels}")

        subprocess.run(flags + [f"--screenshot={raw_p}", tmp_p.as_uri()], capture_output=True, text=True, timeout=90, check=True)
        box = qa.get("box")
        if box and shutil.which("ffmpeg"):
            pad = 10
            cx = max(0, box["x"] - pad)
            cy = max(0, box["y"] - pad)
            cw = min(vw - cx, box["w"] + 2 * pad)
            ch_px = min(vh - cy, box["h"] + 2 * pad)
            crop_vf = f"crop={int(cw * scale)}:{int(ch_px * scale)}:{int(cx * scale)}:{int(cy * scale)}"
            r = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(raw_p), "-vf", crop_vf, str(out_path)], capture_output=True, text=True)
            if r.returncode != 0:
                shutil.copy2(raw_p, out_path)
        else:
            shutil.copy2(raw_p, out_path)
    finally:
        tmp_p.unlink(missing_ok=True)
        raw_p.unlink(missing_ok=True)

    return {
        "id": spec.get("id", out_path.stem),
        "archetype": arch,
        "output": str(out_path),
        "rgba_embedded": bool(rgba_path and rgba_path.exists()),
        "problems": qa["problems"],
        "missing_labels": missing_labels,
    }


def _find_colab_kitchen() -> Path:
    env_p = os.environ.get("COLAB_KITCHEN_ROOT")
    if env_p and Path(env_p).exists():
        return Path(env_p).resolve()
    # Search upward from this script (`.../learning-machine/baocut-course-notes/skills/open-infographics/scripts/`)
    here = Path(__file__).resolve()
    for anc in here.parents:
        cand = anc / "colab-kitchen"
        if (cand / "colab_kitchen").exists():
            return cand
    raise RuntimeError("colab-kitchen not found; set COLAB_KITCHEN_ROOT")


def run_colab_batch(
    manifest_path: Path,
    out_dir: Path,
    *,
    gpu: str | None = None,
    model: str = "auto",
    backend: str = "colab",
    batch_mode: str = "dual-ab",
    chunk_size: int = 20,
) -> dict[str, Any]:
    """Batch-generate visuals on Colab GPU.

    When `batch_mode == "dual-ab"` (the default for course notes), EVERY static visual spec generates BOTH:
      1) `open-hybrid`       : Colab 4-channel RGBA spot emblem + Browser @2x precision SVG/DOM layout
      2) `open-bilingual-dit`: Colab `Qwen/Qwen-Image-2.1` (or `Qwen-Image-2.1-Turbo`) end-to-end bilingual infographic
    so both paradigms can be embedded side-by-side in `notes.json` for in-reading preference selection & DPO data collection.
    """
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    specs: list[dict[str, Any]] = payload["items"] if isinstance(payload, dict) else payload
    out_dir = out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    rgba_dir = out_dir / "rgba_assets"
    rgba_dir.mkdir(parents=True, exist_ok=True)

    img_reqs: list[Any] = []
    plan: list[tuple[dict[str, Any], dict[str, Any], str]] = []
    has_bilingual_dit = False

    OpenImageRequest = None
    OpenImageService = None

    def _ensure_kitchen() -> None:
        nonlocal OpenImageRequest, OpenImageService
        if OpenImageRequest is None:
            kitchen_root = _find_colab_kitchen()
            if str(kitchen_root) not in sys.path:
                sys.path.insert(0, str(kitchen_root))
            from colab_kitchen.capabilities.media_studio.open_image_service import (
                OpenImageRequest as _Req,
                OpenImageService as _Svc,
            )
            OpenImageRequest, OpenImageService = _Req, _Svc

    for sp in specs:
        compiled = compile_qwen_prompt(sp)
        if compiled["archetype"] == "anim-micro-loop":
            plan.append((sp, compiled, "anim-loop"))
            continue

        item_mode = normalize_mode(sp.get("mode")) if sp.get("mode") else None
        if batch_mode == "dual-ab" and item_mode in (None, "dual-ab"):
            eff_mode = "dual-ab"
        elif batch_mode in ("open-hybrid", "open-bilingual-dit"):
            eff_mode = batch_mode
        else:
            eff_mode = item_mode or compiled["mode"]

        if model == "z-image-turbo" and eff_mode == "open-bilingual-dit":
            eff_mode = "open-hybrid"

        plan.append((sp, compiled, eff_mode))

        want_dit = eff_mode in ("dual-ab", "open-bilingual-dit")
        want_rgba = eff_mode in ("dual-ab", "open-hybrid") and not sp.get("skip_rgba", False)

        if want_dit:
            _ensure_kitchen()
            has_bilingual_dit = True
            img_reqs.append(
                OpenImageRequest(
                    id=f"{compiled['id']}__bilingual_dit",
                    prompt=compiled["direct_prompt"],
                    aspect_ratio=compiled["aspect_ratio"],
                    width=compiled["width"],
                    height=compiled["height"],
                    steps=int(sp.get("steps") or (8 if "turbo" in model else 32)),
                    seed=int(sp.get("seed", 42)),
                    transparent=False,
                )
            )
        if want_rgba and (backend == "colab" or want_dit):
            _ensure_kitchen()
            img_reqs.append(
                OpenImageRequest(
                    id=f"{compiled['id']}__rgba",
                    prompt=compiled["rgba_prompt"],
                    aspect_ratio="1:1",
                    width=768,
                    height=768,
                    steps=int(sp.get("rgba_steps") or (8 if "turbo" in model else 24)),
                    seed=int(sp.get("seed", 42)),
                    transparent=True,
                )
            )

    open_run_meta: list[dict[str, Any]] = []
    generated_by_id: dict[str, Path] = {}
    actual_hf_by_id: dict[str, str] = {}
    if img_reqs and OpenImageService is not None:
        # In dual-ab or open-bilingual-dit mode, Qwen-Image-2.1 handles BOTH full bilingual infographics AND native 4-channel RGBA emblems in one model load!
        eff_model = "qwen-image-2.1" if (model in ("auto", "z-image-turbo") and has_bilingual_dit) else model
        svc = OpenImageService()
        step_sz = max(1, int(chunk_size))
        for c_idx in range(0, len(img_reqs), step_sz):
            sub_reqs = img_reqs[c_idx : c_idx + step_sz]
            raw_out = out_dir / f"_colab_open_image_part{c_idx // step_sz + 1}"
            res = svc.generate(sub_reqs, models=[eff_model], out_dir=raw_out, backend=backend, gpu_override=gpu)
            open_run_meta.append(
                {
                    "job_id": res.job_result.job_id,
                    "allocated_gpu": res.job_result.allocated_gpu,
                    "duration_sec": res.job_result.duration_sec,
                    "hardware": res.manifest.get("hardware"),
                    "count": len(sub_reqs),
                }
            )
            for row in res.manifest.get("outputs", []):
                generated_by_id[row["id"]] = raw_out / row["image_rel_path"]
                actual_hf_by_id[row["id"]] = row.get("hf_id") or eff_model

    results: list[dict[str, Any]] = []
    ab_candidates: dict[str, Any] = {}

    for sp, compiled, eff_mode in plan:
        sid = compiled["id"]
        arch = compiled["archetype"]
        if eff_mode == "anim-loop":
            target_gif = out_dir / (sp.get("out_name") or f"{sid}.gif")
            rep = render_anim_micro_loop(sp, target_gif)
            rep["mode"] = "anim-loop"
            results.append(rep)
            continue

        if eff_mode == "dual-ab":
            # 1) Candidate A: Open-Hybrid (RGBA emblem + @2x precision SVG/DOM)
            rgba_src = generated_by_id.get(f"{sid}__rgba")
            rgba_local = None
            if rgba_src and rgba_src.exists():
                rgba_local = rgba_dir / f"{sid}_emblem.png"
                shutil.copy2(rgba_src, rgba_local)
            hyb_png = out_dir / f"{sid}-open-hybrid.png"
            rep_hyb = render_spec_to_png(sp, hyb_png, rgba_path=rgba_local)
            qa_hyb = run_visual_qa(hyb_png)

            # 2) Candidate B: Open Bilingual DiT (Qwen-Image-2.1 / Turbo direct bilingual infographic)
            dit_src = generated_by_id.get(f"{sid}__bilingual_dit")
            if not dit_src or not dit_src.exists():
                raise RuntimeError(f"Missing Open Bilingual DiT output for {sid}")
            dit_png = out_dir / f"{sid}-open-bilingual-dit.png"
            shutil.copy2(dit_src, dit_png)
            qa_dit = run_visual_qa(dit_png)
            dit_hf = actual_hf_by_id.get(f"{sid}__bilingual_dit", "Qwen/Qwen-Image-2.1")
            hyb_hf = actual_hf_by_id.get(f"{sid}__rgba", "Qwen/Qwen-Image-2.1")

            variants_meta = [
                {
                    "id": "open-hybrid",
                    "label": "A · Open-Hybrid（开源 RGBA 插画 + @2x 精确矢量）",
                    "raw_path": str(hyb_png),
                    "model": f"{hyb_hf} RGBA + SVG/DOM @2x",
                    "prompt": compiled["rgba_prompt"],
                    "qa": qa_hyb,
                    "problems": rep_hyb.get("problems", []),
                },
                {
                    "id": "open-bilingual-dit",
                    "label": f"B · Open Bilingual DiT（{dit_hf.split('/')[-1]} 端到端直出）",
                    "raw_path": str(dit_png),
                    "model": dit_hf,
                    "prompt": compiled["direct_prompt"],
                    "qa": qa_dit,
                    "problems": qa_dit.get("issues", []),
                },
            ]
            ab_candidates[sid] = {
                "id": sid,
                "archetype": arch,
                "title": sp.get("title", ""),
                "labels": sp.get("labels", []),
                "seed": int(sp.get("seed", 42)),
                "variants": variants_meta,
            }
            results.append(
                {
                    "id": sid,
                    "archetype": arch,
                    "mode": "dual-ab",
                    "outputs": {"open-hybrid": str(hyb_png), "open-bilingual-dit": str(dit_png)},
                    "variants": variants_meta,
                    "problems": rep_hyb.get("problems", []),
                }
            )
        elif eff_mode == "open-bilingual-dit":
            target_png = out_dir / (sp.get("out_name") or f"{sid}.png")
            src_img = generated_by_id.get(f"{sid}__bilingual_dit")
            if not src_img or not src_img.exists():
                raise RuntimeError(f"Missing Open Bilingual DiT output for {sid}")
            shutil.copy2(src_img, target_png)
            qa = run_visual_qa(target_png)
            results.append(
                {
                    "id": sid,
                    "archetype": arch,
                    "mode": "open-bilingual-dit",
                    "model": actual_hf_by_id.get(f"{sid}__bilingual_dit", model),
                    "output": str(target_png),
                    "problems": qa.get("issues", []),
                    "qa": qa,
                }
            )
        else:
            target_png = out_dir / (sp.get("out_name") or f"{sid}.png")
            rgba_src = generated_by_id.get(f"{sid}__rgba")
            rgba_local = None
            if rgba_src and rgba_src.exists():
                rgba_local = rgba_dir / f"{sid}_emblem.png"
                shutil.copy2(rgba_src, rgba_local)
            rep = render_spec_to_png(sp, target_png, rgba_path=rgba_local)
            rep["mode"] = "open-hybrid"
            rep["model"] = actual_hf_by_id.get(f"{sid}__rgba", model) if rgba_local else "deterministic"
            rep["qa"] = run_visual_qa(target_png)
            results.append(rep)

    if ab_candidates:
        (out_dir / "ab_candidates_manifest.json").write_text(
            json.dumps({"schema": "open_infographics.ab_candidates/v2", "items": ab_candidates}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    summary = {"batch_mode": batch_mode, "open_image_jobs": open_run_meta, "items": results}
    (out_dir / "infographic_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def ingest_preferences(jsonl_paths: list[Path], store_dir: Path) -> dict[str, Any]:
    """Ingest exported in-note reading preference JSONL files into a deduplicated master dataset + DPO prompt pairs."""
    store_dir = store_dir.expanduser().resolve()
    store_dir.mkdir(parents=True, exist_ok=True)
    master_p = store_dir / "preferences_master.jsonl"
    dpo_p = store_dir / "dpo_prompt_pairs.jsonl"

    by_key: dict[str, dict[str, Any]] = {}
    if master_p.exists():
        for line in master_p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                k = f"{row.get('note_id') or row.get('note_title', '')}::{row.get('ref', '')}"
                by_key[k] = row

    added_or_updated = 0
    for jp in jsonl_paths:
        for line in jp.expanduser().read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            k = f"{row.get('note_id') or row.get('note_title', '')}::{row.get('ref', '')}"
            by_key[k] = row
            added_or_updated += 1

    ordered = list(by_key.values())
    master_p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in ordered) + ("\n" if ordered else ""), encoding="utf-8")

    dpo_rows = []
    for r in ordered:
        choice = r.get("choice")
        vmap = {v.get("id"): v for v in (r.get("variants") or []) if isinstance(v, dict)}
        if choice in ("open-hybrid", "open-bilingual-dit") and "open-hybrid" in vmap and "open-bilingual-dit" in vmap:
            other = "open-bilingual-dit" if choice == "open-hybrid" else "open-hybrid"
            dpo_rows.append(
                {
                    "note_title": r.get("note_title", ""),
                    "ref": r.get("ref", ""),
                    "archetype": r.get("archetype", ""),
                    "labels": r.get("labels", []),
                    "chosen_paradigm": choice,
                    "chosen_model": vmap[choice].get("model", ""),
                    "chosen_prompt": vmap[choice].get("prompt", ""),
                    "rejected_paradigm": other,
                    "rejected_model": vmap[other].get("model", ""),
                    "rejected_prompt": vmap[other].get("prompt", ""),
                    "reason_tags": r.get("reason_tags", []),
                    "reason_text": r.get("reason_text", ""),
                    "timestamp": r.get("timestamp", ""),
                }
            )
    dpo_p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in dpo_rows) + ("\n" if dpo_rows else ""), encoding="utf-8")
    rep = summarize_preferences(store_dir)
    rep["ingested_rows"] = added_or_updated
    rep["master_path"] = str(master_p)
    rep["dpo_pairs_path"] = str(dpo_p)
    return rep


def summarize_preferences(store_dir: Path) -> dict[str, Any]:
    store_dir = store_dir.expanduser().resolve()
    master_p = store_dir / "preferences_master.jsonl"
    rows = [json.loads(ln) for ln in master_p.read_text(encoding="utf-8").splitlines() if ln.strip()] if master_p.exists() else []
    counts: dict[str, int] = {"open-hybrid": 0, "open-bilingual-dit": 0, "both-good": 0, "both-bad": 0}
    by_arch: dict[str, dict[str, int]] = {}
    tag_counts: dict[str, int] = {}
    for r in rows:
        ch = str(r.get("choice", ""))
        if ch in counts:
            counts[ch] += 1
        arch = r.get("archetype") or "unspecified"
        by_arch.setdefault(arch, {"open-hybrid": 0, "open-bilingual-dit": 0, "both-good": 0, "both-bad": 0})
        if ch in by_arch[arch]:
            by_arch[arch][ch] += 1
        for tg in r.get("reason_tags") or []:
            tag_counts[str(tg)] = tag_counts.get(str(tg), 0) + 1
    return {
        "total_annotations": len(rows),
        "overall_choices": counts,
        "by_archetype": by_arch,
        "top_reason_tags": dict(sorted(tag_counts.items(), key=lambda kv: -kv[1])),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    c_cls = sub.add_parser("classify", help="Classify visual-spec.json into one of 18 archetypes + recommended mode")
    c_cls.add_argument("--spec", type=Path, required=True)

    c_pr = sub.add_parser("prompt", help="Compile zero-hallucination Structured Zone Design Brief for Open Bilingual DiT")
    c_pr.add_argument("--spec", type=Path, required=True)
    c_pr.add_argument("--plain", action="store_true")

    c_rn = sub.add_parser("render", help="Render @2x Retina PNG (or .gif) via Open-Hybrid SVG/DOM + QA")
    c_rn.add_argument("--spec", type=Path, required=True)
    c_rn.add_argument("--out", type=Path, required=True)
    c_rn.add_argument("--rgba", type=Path, default=None)
    c_rn.add_argument("--scale", type=float, default=2.0)

    c_an = sub.add_parser("anim", help="Render 4-6s looping pedagogical GIF + 2x2 timestamped filmstrip")
    c_an.add_argument("--spec", type=Path, required=True)
    c_an.add_argument("--out", type=Path, required=True)

    c_qa = sub.add_parser("qa", help="Run Tier-1 deterministic contrast, border-clipping, clutter & motion QA")
    c_qa.add_argument("--image", type=Path, required=True)
    c_qa.add_argument("--expect-animated", action="store_true")
    c_qa.add_argument("--filmstrip", type=Path, default=None)

    c_cb = sub.add_parser("colab-batch", help="Batch-generate BOTH Open-Hybrid & Open Bilingual DiT on Colab GPU + QA")
    c_cb.add_argument("--manifest", type=Path, required=True)
    c_cb.add_argument("--out-dir", type=Path, required=True)
    c_cb.add_argument("--mode", type=str, default="dual-ab", choices=("dual-ab", "auto-single", "open-hybrid", "open-bilingual-dit"))
    c_cb.add_argument("--gpu", type=str, default=None)
    c_cb.add_argument("--model", type=str, default="auto", help="auto (Qwen-Image-2.1 on L4/A100, Qwen-Image-2.1-Turbo on T4), qwen-image-2.1, qwen-image-2.1-turbo")
    c_cb.add_argument("--backend", type=str, default="colab", choices=("colab", "local"))
    c_cb.add_argument("--chunk-size", type=int, default=20)

    c_pf = sub.add_parser("prefs", help="Ingest or summarize human visual A/B preference annotations from course notes")
    c_pf.add_argument("action", choices=("ingest", "report"))
    c_pf.add_argument("--jsonl", type=Path, nargs="*", default=[])
    c_pf.add_argument("--store", type=Path, default=Path.home() / "learning-machine" / "visual-preferences")

    args = ap.parse_args()
    if args.cmd == "classify":
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        print(json.dumps(classify_spec(spec), ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "prompt":
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        res = compile_qwen_prompt(spec)
        print(res["direct_prompt"] if args.plain else json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "render":
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        rep = render_spec_to_png(spec, args.out, rgba_path=args.rgba, scale=args.scale)
        rep["qa"] = run_visual_qa(args.out, expect_animated=(args.out.suffix.lower() == ".gif"))
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 1 if rep["problems"] else 0
    if args.cmd == "anim":
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        rep = render_anim_micro_loop(spec, args.out)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep["qa"].get("passed") else 1
    if args.cmd == "qa":
        rep = run_visual_qa(args.image, expect_animated=args.expect_animated, filmstrip_out=args.filmstrip)
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0 if rep.get("passed") else 1
    if args.cmd == "colab-batch":
        rep = run_colab_batch(
            args.manifest,
            args.out_dir,
            gpu=args.gpu,
            model=args.model,
            backend=args.backend,
            batch_mode=args.mode,
            chunk_size=args.chunk_size,
        )
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "prefs":
        if args.action == "ingest":
            if not args.jsonl:
                raise SystemExit("Pass --jsonl <exported-preferences.jsonl> ...")
            print(json.dumps(ingest_preferences(args.jsonl, args.store), ensure_ascii=False, indent=2))
        else:
            print(json.dumps(summarize_preferences(args.store), ensure_ascii=False, indent=2))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
