import json
import tempfile
import unittest
from pathlib import Path

import infographic_studio as st


class InfographicStudioTest(unittest.TestCase):
    def test_classify_all_eighteen_archetypes(self):
        self.assertEqual(st.classify_spec({"lanes": [{"name": "在线"}]})["archetype"], "dual-loop-arch")
        self.assertEqual(st.classify_spec({"clusters": [{"name": "Sandbox"}]})["archetype"], "infra-schematic")
        self.assertEqual(st.classify_spec({"panels": [{"title": "排行榜"}]})["archetype"], "bento-dashboard")
        self.assertEqual(st.classify_spec({"charts": [{"title": "Scaling"}]})["archetype"], "quant-small-multiples")
        self.assertEqual(st.classify_spec({"concepts": [{"title": "幂律"}]})["archetype"], "math-intuition-grid")
        self.assertEqual(st.classify_spec({"tensors": [{"name": "Q", "shape": "[B,H,T,D]"}]})["archetype"], "tensor-shape-flow")
        self.assertEqual(st.classify_spec({"equation_lhs": "Attn", "terms": [{"symbol": "Q"}]})["archetype"], "color-equation-anatomy")
        self.assertEqual(st.classify_spec({"actors": ["A", "B"], "events": [{"from": "A", "to": "B"}]})["archetype"], "sequence-causality-timeline")
        self.assertEqual(st.classify_spec({"tokens": ["a", "b"], "matrix": [[1.0, "-inf"], [0.5, 0.5]]})["archetype"], "circuit-attribution-matrix")
        self.assertEqual(st.classify_spec({"stages": [{"name": "SFT"}]})["archetype"], "training-recipe-pipeline")
        self.assertEqual(st.classify_spec({"ridge_label": "295 FLOPs/B"})["archetype"], "hardware-roofline-sharding")
        self.assertEqual(st.classify_spec({"points": [{"name": "M1", "x": 10, "y": 90, "pareto": True}]})["archetype"], "tradeoff-pareto-frontier")
        self.assertEqual(st.classify_spec({"comic_panels": [{"title": "P1"}]})["archetype"], "concept-comic")
        self.assertEqual(st.classify_spec({"mappings": [{"source": "A", "target": "B"}]})["archetype"], "structural-analogy")
        self.assertEqual(st.classify_spec({"gnomon_n": 5})["archetype"], "visual-proof-step")
        self.assertEqual(st.classify_spec({"misconception": {"title": "Trap"}})["archetype"], "refutation-boundary")
        self.assertEqual(st.classify_spec({"frames": [{"phase": "S1", "items": ["a", "b"]}]})["mode"], "anim-loop")
        res = st.classify_spec({"title": "工程心法", "labels": ["工程心法", "先做评测"]})
        self.assertEqual(res, {"archetype": "editorial-story", "mode": "open-bilingual-dit"})
        # Legacy mode aliases remain normalized seamlessly
        self.assertEqual(st.classify_spec({"title": "A", "mode": "qwen-hybrid"})["mode"], "open-hybrid")
        self.assertEqual(st.classify_spec({"title": "B", "mode": "qwen-direct"})["mode"], "open-bilingual-dit")

    def test_preference_ingestion_and_dpo_pair_compilation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            exported = root / "sample-prefs.jsonl"
            row = {
                "schema": "open_infographics.human_pref/v1",
                "note_title": "CS329Z 第13讲",
                "course": "CS329Z",
                "ref": "s3",
                "archetype": "tensor-shape-flow",
                "labels": ["GQA", "[B, 32, 1, 128]"],
                "choice": "open-hybrid",
                "reason_tags": ["结构/数字更准", "另一方有错字/幻觉"],
                "reason_text": "Hybrid 矩阵维度完全准确；Bilingual DiT 配色舒服但把 128 写成了 120",
                "variants": [
                    {"id": "open-hybrid", "model": "Qwen-Image-2.1 RGBA + SVG @2x", "prompt": "rgba emblem prompt"},
                    {"id": "open-bilingual-dit", "model": "Qwen/Qwen-Image-2.1", "prompt": "direct zone brief"},
                ],
                "timestamp": "2026-12-08T06:00:00Z",
            }
            exported.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
            store = root / "pref_store"
            rep = st.ingest_preferences([exported], store)
            self.assertEqual(rep["total_annotations"], 1)
            self.assertEqual(rep["overall_choices"]["open-hybrid"], 1)
            self.assertEqual(rep["by_archetype"]["tensor-shape-flow"]["open-hybrid"], 1)
            dpo_lines = (store / "dpo_prompt_pairs.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(dpo_lines), 1)
            pair = json.loads(dpo_lines[0])
            self.assertEqual(pair["chosen_paradigm"], "open-hybrid")
            self.assertEqual(pair["rejected_paradigm"], "open-bilingual-dit")

    def test_prompt_excludes_unlisted_numbers_and_keeps_labels(self):
        spec = {
            "id": "s13",
            "archetype": "dual-loop-arch",
            "title": "观测掩码与摘要压缩",
            "labels": ["观测掩码与摘要压缩", "保留动作历史", "隐藏冗长输出", "命中前缀缓存"],
        }
        compiled = st.compile_qwen_prompt(spec)
        self.assertIn("观测掩码与摘要压缩", compiled["direct_prompt"])
        self.assertIn("命中前缀缓存", compiled["direct_prompt"])
        self.assertEqual(compiled["aspect_ratio"], "16:9")

    def test_render_static_and_animated_archetypes_with_visual_qa(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rgba = root / "emblem.png"
            rgba.write_bytes(
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x02\x00\x00\x00\x02\x08\x06\x00\x00\x00r\xb6\r$\x00\x00\x00\x16IDATx\x9cc\xfc\xcf\xc0\xf0\x9f\x81\x81\x81\t\x18\x19\x18\x00`\xac\x05\xff\x9c\xee\x1b8\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            samples = [
                {
                    "id": "arch",
                    "archetype": "dual-loop-arch",
                    "title": "双闭环飞轮",
                    "lanes": [
                        {"name": "在线", "nodes": [{"title": "请求"}, {"title": "采样", "stack": ["候选1★", "候选2"]}]},
                        {"name": "离线", "nodes": [{"title": "单测过滤"}, {"title": "模型更新"}]},
                    ],
                    "kpis": [{"value": "10k", "label": "轨迹样本"}],
                    "labels": ["双闭环飞轮", "在线", "离线", "单测过滤", "10k"],
                    "strict_labels": True,
                },
                {
                    "id": "tensor",
                    "archetype": "tensor-shape-flow",
                    "title": "GQA 张量维度追踪",
                    "tensors": [
                        {"name": "Hidden", "shape": "[B, 1, 4096]", "op_next": "W_QKV"},
                        {"name": "KV Cache", "shape": "[B, 8, T+1, 128]"},
                    ],
                    "parallel_branch": {"frozen_title": "冻结主干 W", "frozen_desc": "INT4 量化驻留", "active_title": "LoRA B·A", "active_desc": "r=16 低秩增量"},
                    "labels": ["GQA 张量维度追踪", "[B, 1, 4096]", "[B, 8, T+1, 128]", "LoRA B·A"],
                    "strict_labels": True,
                },
                {
                    "id": "eq",
                    "archetype": "color-equation-anatomy",
                    "title": "缩放点积注意力色彩解剖",
                    "equation_lhs": "Attn(Q,K,V)",
                    "terms": [
                        {"symbol": "QK^T", "op_after": "/", "name": "查询键对齐内积", "intuition": "计算两两相关性"},
                        {"symbol": "√d_k", "name": "方差缩放因子", "intuition": "防止 Softmax 梯度饱和"},
                    ],
                    "labels": ["缩放点积注意力色彩解剖", "QK^T", "√d_k", "方差缩放因子"],
                    "strict_labels": True,
                },
                {
                    "id": "roofline",
                    "archetype": "hardware-roofline-sharding",
                    "title": "H100 Roofline 与张量切分",
                    "ridge_label": "拐点: 295 FLOPs/B",
                    "labels": ["H100 Roofline 与张量切分", "拐点: 295 FLOPs/B", "All-Gather 激活聚合"],
                    "strict_labels": True,
                },
                {
                    "id": "analogy",
                    "archetype": "structural-analogy",
                    "title": "海关检疫类比双 LLM 隔离",
                    "source_domain": "海关隔离检疫通道",
                    "target_domain": "CaMeL P-LLM / Q-LLM",
                    "mappings": [{"source": "无印章分拣员", "target": "无工具权限 Q-LLM", "relation": "职责同构 ⇔"}],
                    "breakdown_limit": "纸质包裹不会改写分拣员规则，但不可信文本仍可操控枚举值。",
                    "labels": ["海关检疫类比双 LLM 隔离", "海关隔离检疫通道", "无工具权限 Q-LLM"],
                    "strict_labels": True,
                },
                {
                    "id": "proof",
                    "archetype": "visual-proof-step",
                    "title": "奇数求和等于平方数无字证明",
                    "gnomon_n": 5,
                    "steps": [{"state": "第 5 层 L 型磬折形", "note": "新增 9 个单位方格", "delta": "+9 => 5²=25"}],
                    "labels": ["奇数求和等于平方数无字证明", "5² = 25", "+9 => 5²=25"],
                    "strict_labels": True,
                },
                {
                    "id": "refute",
                    "archetype": "refutation-boundary",
                    "title": "KV Cache 常见误区纠偏",
                    "misconception": {"title": "误以为缓存了最终输出词", "claim": "相同问题直接查表返回", "points": ["混淆了精确缓存与注意力状态"]},
                    "true_mechanism": {"title": "缓存各层历史 Key/Value 张量", "claim": "避免历史前缀重复投影", "points": ["每步解码访存维持线性"]},
                    "labels": ["KV Cache 常见误区纠偏", "缓存各层历史 Key/Value 张量"],
                    "strict_labels": True,
                },
            ]
            for sp in samples:
                out_png = root / f"{sp['id']}.png"
                rep = st.render_spec_to_png(sp, out_png, rgba_path=rgba)
                self.assertEqual(rep["problems"], [], f"Failed on {sp['id']}: {rep}")
                qa = st.run_visual_qa(out_png)
                self.assertTrue(qa["passed"], f"Visual QA failed on {sp['id']}: {qa}")

            # Test animated 4-6s micro-loop + 2x2 filmstrip + motion QA
            anim_out = root / "bpe_loop.gif"
            anim_rep = st.render_anim_micro_loop(
                {
                    "id": "bpe",
                    "title": "BPE 子词合并追踪微动图",
                    "frames": [
                        {"phase": "Step 1", "focus": "高频相邻对定位", "items": ["l", "o", "w"], "active": [0, 1], "note": "聚光灯锁定 (l, o)"},
                        {"phase": "Step 2", "focus": "合并与终态驻留", "items": ["lo", "w"], "active": [0], "note": "词表更新完成"},
                    ],
                },
                anim_out,
            )
            self.assertTrue(anim_out.exists() and anim_out.stat().st_size > 10000)
            self.assertTrue(anim_rep["qa"]["passed"], f"Anim QA failed: {anim_rep}")
            self.assertTrue(Path(anim_rep["filmstrip"]).exists())


if __name__ == "__main__":
    unittest.main()
