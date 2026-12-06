import json
import tempfile
import unittest
from pathlib import Path

import infographic_studio as st


class InfographicStudioTest(unittest.TestCase):
    def test_classify_all_six_archetypes(self):
        self.assertEqual(st.classify_spec({"lanes": [{"name": "在线"}]})["archetype"], "dual-loop-arch")
        self.assertEqual(st.classify_spec({"clusters": [{"name": "Sandbox"}]})["archetype"], "infra-schematic")
        self.assertEqual(st.classify_spec({"panels": [{"title": "排行榜"}]})["archetype"], "bento-dashboard")
        self.assertEqual(st.classify_spec({"charts": [{"title": "Scaling"}]})["archetype"], "quant-small-multiples")
        self.assertEqual(st.classify_spec({"concepts": [{"title": "幂律"}]})["archetype"], "math-intuition-grid")
        res = st.classify_spec({"title": "工程心法", "labels": ["工程心法", "先做评测"]})
        self.assertEqual(res, {"archetype": "editorial-story", "mode": "qwen-direct"})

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

    def test_render_all_six_archetypes_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Create a tiny valid RGBA PNG emblem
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
                    "id": "infra",
                    "archetype": "infra-schematic",
                    "title": "沙箱隔离架构",
                    "top_bar": {"title": "入口网关", "meters": [{"pct": 75, "label": "75% 拦截"}]},
                    "clusters": [{"name": "Sandbox", "modules": [{"title": "权限控制", "blocks": ["A", "B", "X*"]}]}],
                    "timeline_compare": {"optimized": ["预热", "秒级就绪"], "typical": ["冷启动", "拉镜像"]},
                    "labels": ["沙箱隔离架构", "入口网关", "Sandbox", "权限控制"],
                    "strict_labels": True,
                },
                {
                    "id": "bento",
                    "archetype": "bento-dashboard",
                    "title": "基准得分看板",
                    "kpis": [{"label": "SWE-bench", "value": "65.4%"}],
                    "panels": [{"title": "解决率对比", "kind": "hbar", "rows": [{"label": "Agent-A", "num": 65.4, "display": "65.4%", "delta": "+12.1"}]}],
                    "labels": ["基准得分看板", "SWE-bench", "65.4%", "解决率对比"],
                    "strict_labels": True,
                },
                {
                    "id": "quant",
                    "archetype": "quant-small-multiples",
                    "title": "数据缩放曲线",
                    "charts": [{"title": "轨迹数量影响", "kind": "line", "x_labels": ["1k", "5k", "25k"], "series": [{"name": "解决率", "values": [22.0, 38.5, 49.2], "callout": "49.2%"}]}],
                    "labels": ["数据缩放曲线", "轨迹数量影响", "49.2%"],
                    "strict_labels": True,
                },
                {
                    "id": "math",
                    "archetype": "math-intuition-grid",
                    "title": "三类可靠性曲线",
                    "concepts": [{"title": "pass^k 衰减", "intuition": "每一步都必须成功", "shape": "pass_k", "highlight": "指数级下降", "xticks": ["k=1", "k=5", "k=10"]}],
                    "synthesis_dag": {"title": "演化关系", "links": [{"from": "单次通过", "via": "连续 k 次", "to": "生产稳健"}]},
                    "labels": ["三类可靠性曲线", "pass^k 衰减", "每一步都必须成功", "生产稳健"],
                    "strict_labels": True,
                },
                {
                    "id": "story",
                    "archetype": "editorial-story",
                    "title": "快速原型法则",
                    "zones": [{"heading": "一天搭原型", "visual": "先跑通最小闭环", "points": ["暴露真实瓶颈"]}],
                    "bottom_banner": "速度来自端到端试错，而非长篇文档",
                    "labels": ["快速原型法则", "一天搭原型", "暴露真实瓶颈"],
                    "strict_labels": True,
                },
            ]
            for sp in samples:
                out_png = root / f"{sp['id']}.png"
                rep = st.render_spec_to_png(sp, out_png, rgba_path=rgba)
                self.assertEqual(rep["problems"], [], f"Failed on {sp['id']}: {rep}")
                self.assertTrue(out_png.exists() and out_png.stat().st_size > 5000)


if __name__ == "__main__":
    unittest.main()
