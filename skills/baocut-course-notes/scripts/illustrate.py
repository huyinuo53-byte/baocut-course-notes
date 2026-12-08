#!/usr/bin/env python3
"""Hand-drawn infographic explainers made with an image model (e.g. Codex image generation).

  prompt --notes N --ref s3|map      print the generation prompt for one explainer
  draw   --notes N --ref s3 --src visuals/draw-s03.infographic|.html --out visuals/raw-s03.png
         code-drawn explainer through the code-visuals skill (AntV syntax or HTML + rough.js), rendered by
         headless Chrome and checked against visual.labels; for when no image tool or quota is left
  fit    --in raw.png --out visuals/s03.jpg   downscale/compress for the page (needs ffmpeg)

Order of work: write the explainer's facts into the full notes first, then set visual.refs and
visual.labels (every word the picture may show, copied from the notes), then generate with the
prompt, then fit. Image models misspell and invent; the precision review checks the picture
against labels and the transcript, so keep labels few and short.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from course_notes import dump, read_json, safe_path, text_of
from reading_layout import FIELDS

STYLE = ('手绘风格的中文教学信息图：米白纸张底色；彩色马克笔与彩铅质感的线条，轻微手绘抖动；'
         '用圆角卡片分区，卡片用蓝色、绿色、橙色描边配浅色底；简洁可爱的扁平人物和图标表达角色与动作；'
         '粗体大号中文标题，左侧圆圈编号；用粗箭头连接步骤或因果；底部一条圆角横幅写一句话总结。'
         '版面留白充足、层次清楚，手机上缩小后标题和标签仍然清晰可读。')
RULES = ('严格要求：图中出现的文字只能来自下面的“文字清单”，逐字照抄，不增不删不改，不出现清单以外的数字、英文、日期或标点句子；'
         '中文字形端正、没有错别字和乱码；不加水印、logo、签名或真实人物肖像；不画清单没有提到的事实或因果关系。')


def section_context(note, ref):
    if ref == 'map':
        v = note.get('map') or {}
        facts = [f"第{i}节 {s['title']}：{s['takeaway']}" for i, s in enumerate(note['sections'], 1)]
        return '本课地图（论证链或知识结构）', v, facts, '横版 3:2（如 1536×1024）'
    i = int(ref.lstrip('s'))
    s = note['sections'][i - 1]
    v = s.get('visual') or {}
    facts = [f"一句话结论：{s['takeaway']}"]
    for token in v.get('refs', []):
        field = FIELDS.get(token[0])
        if field and token[0] != 'f':
            facts.append(text_of(s[field][int(token[1:])]))
    return f"第 {i} 节 · {s['title']}", v, facts, '竖版 2:3（如 1024×1536），手机单列阅读'


def prompt(args):
    note = read_json(args.notes)
    title, visual, facts, size = section_context(note, args.ref)
    labels = visual.get('labels')
    if not labels:
        raise ValueError(f'Write {args.ref} visual.labels first: the exact short phrases the picture may show, taken from the full notes')
    text = (f'画一张{size}的{STYLE}\n\n主题：{title}\n\n只能依据这些事实构图（不要把它们整段写进图里）：\n'
            + '\n'.join(f'- {f}' for f in facts)
            + '\n\n文字清单（图中全部文字，逐字照抄）：\n' + '\n'.join(f'- {t}' for t in labels)
            + f'\n\n{RULES}')
    print(text if args.plain else dump({'ref': args.ref, 'size': size, 'target': visual.get('path'), 'prompt': text}))


CODE_VISUALS = [
    Path(__file__).resolve().parents[2] / 'code-visuals',
    Path.home() / '.agents/skills/code-visuals',
    Path.home() / '.gemini/config/skills/code-visuals',
    Path.home() / '.claude/skills/code-visuals',
    Path.home() / '.codex/skills/code-visuals',
    Path.home() / '.cursor/skills/code-visuals',
]
OPEN_INFOGRAPHICS = [
    Path(__file__).resolve().parents[2] / 'open-infographics',
    Path.home() / '.agents/skills/open-infographics',
    Path.home() / '.gemini/config/skills/open-infographics',
    Path.home() / '.claude/skills/open-infographics',
    Path.home() / '.codex/skills/open-infographics',
    Path.home() / '.cursor/skills/open-infographics',
]


def studio(args):
    """Content- & data-adaptive infographic via open-infographics skill (Colab Qwen-Image-2.1 or @2x spec render)."""
    note = read_json(args.notes)
    _, visual, _, _ = section_context(note, args.ref)
    labels = visual.get('labels')
    if not labels:
        raise ValueError(f'Write {args.ref} visual.labels first: the exact short phrases the picture may show, taken from the full notes')
    skill = next((d for d in OPEN_INFOGRAPHICS if (d / 'scripts' / 'infographic_studio.py').exists()), None)
    if not skill:
        raise ValueError('open-infographics skill not found; install it next to this skill')
    spec = read_json(args.spec)
    spec['labels'] = labels
    spec['strict_labels'] = True
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(spec, f, ensure_ascii=False)
    try:
        cmd = [sys.executable, str(skill / 'scripts' / 'infographic_studio.py'), 'render', '--spec', f.name, '--out', str(safe_path(args.out))]
        if args.rgba:
            cmd += ['--rgba', str(safe_path(args.rgba))]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    finally:
        os.unlink(f.name)
    print(res.stdout.strip())
    if res.returncode:
        raise ValueError(res.stderr.strip() or res.stdout.strip() or 'studio render failed')


def draw(args):
    """Code-drawn explainer via the code-visuals skill: no image model, so no image quota and no misspelt words."""
    note = read_json(args.notes)
    _, visual, _, _ = section_context(note, args.ref)
    labels = visual.get('labels')
    if not labels:
        raise ValueError(f'Write {args.ref} visual.labels first: the exact short phrases the picture may show, taken from the full notes')
    skill = next((d for d in CODE_VISUALS if (d / 'scripts' / 'render.py').exists()), None)
    if not skill:
        raise ValueError('code-visuals skill not found; install it next to this skill or in ~/.claude/skills/code-visuals')
    src = safe_path(args.src)
    mode = 'antv' if src.suffix == '.infographic' else 'page'
    size = (['--width', '1536', '--height', '1024'] if args.ref == 'map' and mode == 'page' else
            ['--width', '1200', '--height', '800'] if args.ref == 'map' else [])
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(labels, f, ensure_ascii=False)
    try:
        res = subprocess.run([sys.executable, str(skill / 'scripts' / 'render.py'), mode, '--dsl' if mode == 'antv' else '--html',
                              str(src), '--labels-json', f.name, '--out', str(safe_path(args.out)), *size],
                             capture_output=True, text=True, timeout=400)
    finally:
        os.unlink(f.name)
    print(res.stdout.strip())
    if res.returncode:
        raise ValueError(res.stderr.strip() or 'render failed')


def _compress_image(src: Path, out: Path, max_side: int) -> int:
    if not shutil.which('ffmpeg'):
        raise ValueError('ffmpeg not found; compress the image another way to under 3 MB')
    out.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() == '.gif':
        shutil.copy2(src, out)
        return out.stat().st_size
    res = subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', str(src), '-vf',
                          f"scale='min({max_side},iw)':'min({max_side},ih)':force_original_aspect_ratio=decrease",
                          '-q:v', '3', str(out)], capture_output=True, text=True)
    if res.returncode:
        raise ValueError('ffmpeg failed: ' + res.stderr[-300:])
    return out.stat().st_size


def fit(args):
    src, out = safe_path(args.input), safe_path(args.out)
    nbytes = _compress_image(src, out, args.max)
    print(dump({'output': str(out), 'bytes': nbytes}))


def fit_ab(args):
    """Compress BOTH Open-Hybrid and Open Bilingual DiT outputs from `open-infographics colab-batch --mode dual-ab`
    and automatically wire `variants` into `notes.json` for in-reading A/B comparison & preference annotation."""
    notes_p = safe_path(args.notes)
    run_dir = notes_p.parent.resolve()
    raw_dir = safe_path(args.raw_dir)
    out_dir = safe_path(args.out_dir)
    man_p = raw_dir / 'ab_candidates_manifest.json'
    if not man_p.exists():
        raise ValueError(f'Missing {man_p}; run `open-infographics colab-batch --mode dual-ab` first')
    ab_man = read_json(man_p).get('items') or {}
    note = read_json(notes_p)
    wired = []

    def _match_entry(key_candidates):
        for k in key_candidates:
            if k in ab_man:
                return k, ab_man[k]
        return None, None

    # 1. Course map (optional)
    _, map_entry = _match_entry(('map', 'course_map', 's00'))
    if map_entry and isinstance(note.get('map'), dict):
        v_list = []
        for cand in map_entry.get('variants') or []:
            cid = cand['id']
            src_p = Path(cand['raw_path'])
            dst_p = out_dir / f'map-{cid}.jpg'
            _compress_image(src_p, dst_p, args.max)
            rel = dst_p.resolve().relative_to(run_dir).as_posix()
            v_list.append({
                'id': cid,
                'label': cand.get('label', cid),
                'path': rel,
                'model': cand.get('model', ''),
                'prompt': cand.get('prompt', ''),
            })
        if len(v_list) >= 2:
            note['map']['path'] = v_list[0]['path']
            note['map']['archetype'] = map_entry.get('archetype', '')
            if not note['map'].get('labels') and map_entry.get('labels'):
                note['map']['labels'] = map_entry['labels']
            note['map']['variants'] = v_list
            wired.append('map')

    # 2. Section visuals (s1/s01 .. sN)
    for idx, sec in enumerate(note.get('sections') or [], 1):
        if not isinstance(sec.get('visual'), dict):
            continue
        _, entry = _match_entry((f's{idx}', f's{idx:02d}'))
        if not entry:
            continue
        v_list = []
        for cand in entry.get('variants') or []:
            cid = cand['id']
            src_p = Path(cand['raw_path'])
            dst_p = out_dir / f's{idx:02d}-{cid}.jpg'
            _compress_image(src_p, dst_p, args.max)
            rel = dst_p.resolve().relative_to(run_dir).as_posix()
            v_list.append({
                'id': cid,
                'label': cand.get('label', cid),
                'path': rel,
                'model': cand.get('model', ''),
                'prompt': cand.get('prompt', ''),
            })
        if len(v_list) >= 2:
            sec['visual']['path'] = v_list[0]['path']
            sec['visual']['archetype'] = entry.get('archetype', '')
            if not sec['visual'].get('labels') and entry.get('labels'):
                sec['visual']['labels'] = entry['labels']
            sec['visual']['variants'] = v_list
            wired.append(f's{idx:02d}')

    notes_p.write_text(json.dumps(note, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(dump({'notes': str(notes_p), 'wired_ab_sections': wired, 'count': len(wired)}))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='command', required=True)
    pr = sub.add_parser('prompt'); pr.add_argument('--notes', required=True); pr.add_argument('--ref', required=True)
    pr.add_argument('--plain', action='store_true', help='print only the prompt text')
    dr = sub.add_parser('draw'); dr.add_argument('--notes', required=True); dr.add_argument('--ref', required=True)
    dr.add_argument('--src', required=True, help='.infographic (AntV syntax) or .html (freeform page)'); dr.add_argument('--out', required=True)
    st = sub.add_parser('studio', help='render data/architecture adaptive infographic via open-infographics'); st.add_argument('--notes', required=True); st.add_argument('--ref', required=True)
    st.add_argument('--spec', required=True, help='visual-spec.json matching one of the 18 archetypes'); st.add_argument('--out', required=True); st.add_argument('--rgba', help='optional Colab RGBA emblem PNG')
    ft = sub.add_parser('fit'); ft.add_argument('--in', dest='input', required=True); ft.add_argument('--out', required=True)
    ft.add_argument('--max', type=int, default=1600, help='longest side in px')
    fa = sub.add_parser('fit-ab', help='compress dual A/B visuals (Open-Hybrid + Open Bilingual DiT) and wire variants into notes.json')
    fa.add_argument('--notes', required=True); fa.add_argument('--raw-dir', required=True); fa.add_argument('--out-dir', required=True)
    fa.add_argument('--max', type=int, default=1536, help='longest side in px')
    args = p.parse_args()
    try:
        {'prompt': prompt, 'draw': draw, 'studio': studio, 'fit': fit, 'fit-ab': fit_ab}[args.command](args)
    except (ValueError, KeyError, IndexError, OSError, subprocess.TimeoutExpired) as exc:
        p.exit(1, 'Error: ' + str(exc) + '\n')


if __name__ == '__main__':
    main()
