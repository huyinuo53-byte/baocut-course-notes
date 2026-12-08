import unittest

import figure_layout as fl


def note():
    return {'sections': [
        {'paragraphs': ['讲师先用胡椒瓶任务说明 ReAct 的思考与行动。', '规划、记忆和工具三个组件怎样配合 LLM 核心。', '不同综述的用词不同，但都在讲同一个循环。'],
         'editor_notes': ['整理者核对了讲义页码。'],
         'frames': [{'source_type': 'video_frame', 'path': 'frames/a.jpg', 'time': 10, 'caption': '视频 0:10 分步动画：此时只显示规划。'},
                    {'source_type': 'pdf_page', 'path': 'sources/l/page-029.jpg', 'page': 29, 'source_label': '讲义', 'caption': '胡椒瓶任务的 ReAct 轨迹：思考、行动、观察。'},
                    {'source_type': 'pdf_page', 'path': 'sources/l/page-030.jpg', 'page': 30, 'source_label': '讲义', 'caption': '五组件完整版：规划、记忆、工具连到 LLM 核心。'},
                    {'source_type': 'pdf_page', 'path': 'sources/l/page-031.jpg', 'page': 31, 'source_label': '讲义', 'caption': '两篇综述用词不同，但都是同一个循环。'}],
         'flow': 'p0 p1 p2 n0 f0 f1 f2 f3', 'visual': {'refs': ['p0', 'f2']}},
        {'paragraphs': ['下一节。'], 'frames': [], 'flow': 'p0 f1:3'},
    ]}


class FigureLayoutTest(unittest.TestCase):
    def test_drop_frame_renumbers_local_and_cross_section_tokens(self):
        n = note()
        fl.drop_frame(n, 0, 0)
        self.assertEqual(n['sections'][0]['flow'], 'p0 p1 p2 n0 f0 f1 f2')
        self.assertEqual(n['sections'][0]['visual']['refs'], ['p0', 'f1'])
        self.assertEqual(n['sections'][1]['flow'], 'p0 f1:2')
        self.assertEqual(len(n['sections'][0]['frames']), 3)

    def test_interleave_puts_each_figure_after_the_text_it_describes(self):
        n = note()
        fl.drop_frame(n, 0, 0)
        log = []
        fl.interleave(n, log)
        self.assertEqual(n['sections'][0]['flow'], 'p0 f0 p1 f1 p2 f2 n0')
        self.assertEqual(log[0]['section'], 1)

    def test_figure_matching_nothing_stays_where_the_writer_put_it(self):
        n = {'sections': [{'paragraphs': ['甲乙丙丁。', '戊己庚辛。'], 'frames': [{'source_type': 'pdf_page', 'caption': 'xyz'}], 'flow': 'p0 p1 f0'}]}
        fl.interleave(n, [])
        self.assertEqual(n['sections'][0]['flow'], 'p0 p1 f0')

    def test_video_prefix_is_removed_from_a_caption_reused_for_a_deck_page(self):
        for cap, want in [('视频68:33.643：原图标', '原图标'), ('视频 1282 秒的 Hybrid 幻灯片', 'Hybrid 幻灯片'),
                          ('02:24 讲师介绍路线图', '讲师介绍路线图'), ('开场投票页：A/B/C', '开场投票页：A/B/C')]:
            self.assertEqual(fl.VIDEO_PREFIX.sub('', cap, count=1), want)


if __name__ == '__main__':
    unittest.main()
