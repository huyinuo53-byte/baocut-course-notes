# /// script
# dependencies = ["numpy", "pillow", "pymupdf"]
# ///
"""Two figure fixes for a finished notes.json, run before render:

  uv run scripts/figure_layout.py --notes RUN/notes.json [--deck lecture.pdf] [--no-dedupe] [--no-interleave]

dedupe      A video frame that shows a deck page (often mid-animation) is replaced by the finished page: dropped
            when the section already shows that page, otherwise turned into a pdf_page figure with the frame's time
            as related_time. Kept when the caption says the lecturer marked the slide (circles, boxes, pen), when
            no page matches, or when the caption describes a mid-build state and the page has no caption of its own.
interleave  Each figure moves next to the paragraph, case or editor note its caption talks about (weighted
            character-bigram overlap), keeping text order and figure order. A figure that matches nothing stays
            where the writer put it.

Writes notes.json in place and a log to RUN/figure-layout.json. The deck is looked up in RUN/sources when not
given (lecture*.pdf); without one, dedupe is skipped. Needs numpy, pillow and pymupdf only for dedupe.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from course_notes import text_of  # noqa: E402

MARKED = re.compile(r'红圈|蓝框|红框|手绘|圈出|圈住|画圈|标注|批注|划线|笔迹|激光笔|手写')
MID_BUILD = re.compile(r'尚未|还没|此时只|只显示|逐步|分步|动画中|半成品|未展开')
# "视频 56:18 原帧：", "视频 1282 秒的 ", "视频68:33.643：", "02:24 ": the video moment, which a deck page does not have
VIDEO_PREFIX = re.compile(r'^(?:视频\s*[\d:.]+\s*(?:秒)?\s*(?:的|原帧|画面)?\s*[：:]?|\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?)\s*')
CONTAIN, MIN_INK = 0.95, 0.01
NOTE_WEIGHT = 0.8
TOKEN = re.compile(r'([penfx])(\d+)(?::(\d+))?')


# ---------- token bookkeeping ----------

def drop_frame(note, i, j):
    """Remove frame j of section i and renumber every flow/visual token that points at that section's frames."""
    del note['sections'][i]['frames'][j]

    def fix(tok, here):
        m = TOKEN.fullmatch(tok)
        if not m or m[1] != 'f':
            return tok
        owner, k = (int(m[2]) - 1, int(m[3])) if m[3] is not None else (here, int(m[2]))
        if owner != i or k < j:
            return tok
        if k == j:
            return None
        return f'f{owner + 1}:{k - 1}' if m[3] is not None else f'f{k - 1}'

    for h, s in enumerate(note['sections']):
        if s.get('flow'):
            s['flow'] = ' '.join(t for t in (fix(t, h) for t in s['flow'].split()) if t)
        if s.get('visual', {}).get('refs'):
            s['visual']['refs'] = [t for t in (fix(t, h) for t in s['visual']['refs']) if t]


def default_flow(s):
    return ' '.join(f'{k}{j}' for k, field in (('p', 'paragraphs'), ('e', 'examples'), ('n', 'editor_notes'), ('f', 'frames'))
                    for j in range(len(s.get(field, []))))


# ---------- dedupe ----------

def find_deck(run):
    from slide_match import slide_pdf
    return slide_pdf(list(Path(run).glob('sources/**/*.pdf')))


def page_entries(note, deck):
    """pdf_page figures already cut from this deck: {page: entry}."""
    out = {}
    for s in note['sections']:
        for f in s.get('frames', []):
            cites = Path(str(f.get('source_url') or '')).name == deck.name or deck.name in f.get('source_label', '') or deck.stem in f['path']
            if f.get('source_type') == 'pdf_page' and cites:
                out.setdefault(f['page'], f)
    return out


def dedupe(note, run, deck, log):
    from PIL import Image
    from slide_match import best_pages, load_frame, render_page, render_pages
    pages = render_pages(deck)
    known = page_entries(note, deck)
    if not known:
        log.append({'skip': f'no pdf_page figure cites {deck.name}, so there is no label or url to give a new page figure'})
        return
    ref = next(iter(known.values()))
    # 2000 px is enough to zoom into a slide; a 4000 px deck page made the CS329Z L09 page 26 MB (L06 before it: 28 MB)
    pdir, width = Path(ref['path']).parent, min(Image.open(Path(run) / ref['path']).width, 2000)
    for i, s in enumerate(note['sections']):
        j = 0
        while j < len(s.get('frames', [])):
            f = s['frames'][j]
            if f.get('source_type') == 'pdf_page':
                j += 1
                continue
            frame = load_frame(Path(run) / f['path'])
            row = {'section': i + 1, 'frame': j, 'path': f['path'], 'time': f.get('time')}
            top = best_pages(frame, pages, n=6)
            row['best'] = [[p, round(c, 3), round(v, 3)] for p, c, v in top[:2]]
            hits = [p for p, c, _ in top if c >= CONTAIN]
            here = [g['page'] for g in s['frames'] if g.get('source_type') == 'pdf_page']
            if frame[0].mean() < MIN_INK or not hits:
                row['kept'] = 'no deck page matches'
            elif MARKED.search(f.get('caption', '')):
                row['kept'] = 'caption says the lecturer marked the slide'
            elif any(p in here for p in hits):
                row['dropped'] = f'deck page {next(p for p in hits if p in here)} is already shown in this section'
                log.append(row)
                drop_frame(note, i, j)
                continue
            elif MID_BUILD.search(f.get('caption', '')) and hits[0] not in known:
                row['kept'] = 'caption describes a mid-build moment and the page has no caption of its own'
            else:
                page = hits[0]
                if page in known:
                    path, caption = known[page]['path'], known[page]['caption']
                else:
                    m = re.search(r'(\D*)(\d+)(\.\w+)$', Path(ref['path']).name)
                    path = str(pdir / f'{m[1]}{page:0{len(m[2])}d}{m[3]}')
                    if not (Path(run) / path).exists():
                        render_page(deck, page, Path(run) / path, width)
                    caption = VIDEO_PREFIX.sub('', f['caption'], count=1) or f['caption']
                s['frames'][j] = {'source_type': 'pdf_page', 'path': path, 'source_label': ref['source_label'],
                                  **({'source_url': ref['source_url']} if ref.get('source_url') else {}),
                                  'page': page, 'related_time': f['time'], 'caption': caption}
                row['replaced'] = f'deck page {page}' + ('' if page in known else ' (rendered)')
            log.append(row)
            j += 1


# ---------- interleave ----------

def grams(text):
    t = text.lower()
    out = re.findall(r'[a-z][a-z0-9\-]+|\d+(?:\.\d+)?', t)
    cjk = re.sub(r'[^一-鿿]+', ' ', t).split()
    out += [w[k:k + 2] for w in cjk for k in range(len(w) - 1)]
    return set(out)


def interleave(note, log, threshold=0.12):
    secs = note['sections']
    for i, s in enumerate(secs):
        flow = (s.get('flow') or default_flow(s)).split()
        figs = [t for t in flow if t[0] == 'f']
        if not figs:
            continue
        rest = [t for t in flow if t[0] != 'f']
        anchors = [k for k, t in enumerate(rest) if t[0] in 'pen']
        if not anchors:
            continue
        texts = [grams(text_of(s[{'p': 'paragraphs', 'e': 'examples', 'n': 'editor_notes'}[rest[k][0]]][int(rest[k][1:])])) for k in anchors]
        df = {}
        for g in texts:
            for w in g:
                df[w] = df.get(w, 0) + 1
        idf = {w: math.log(1 + len(texts) / c) for w, c in df.items()}

        def score(cap, a):
            g = grams(cap)
            tot = sum(idf.get(w, math.log(1 + len(texts))) for w in g) or 1
            # an editor note often restates the slide, but the reader wants the figure beside the lecture's own text
            # (CS329Z L09 s4: the OPRO table scored 0.40 on the note, 0.36 on the paragraph about it)
            return sum(idf[w] for w in g & texts[a]) / tot * (NOTE_WEIGHT if rest[anchors[a]][0] == 'n' else 1.0)

        # where the writer put each figure: after the last text item before it (-1: before all text)
        default, seen = [], 0
        for t in flow:
            if t[0] == 'f':
                default.append(sum(1 for k in anchors if k < seen) - 1)
            else:
                seen += 1
        caps = []
        for t in figs:
            m = TOKEN.fullmatch(t)
            owner, k = (int(m[2]) - 1, int(m[3])) if m[3] is not None else (i, int(m[2]))
            caps.append(secs[owner]['frames'][k].get('caption', ''))
        n, A = len(figs), len(anchors)
        gain = [[(sc if (sc := score(caps[f], a)) >= threshold else 0.0) + (1e-3 if a == default[f] else 0.0) for a in range(A)] for f in range(n)]
        # monotone assignment (figure order kept): best[f][a] = max gain with figure f at anchor a
        best = [[0.0] * A for _ in range(n)]
        back = [[0] * A for _ in range(n)]
        for f in range(n):
            run_max, arg = -1.0, 0
            for a in range(A):
                if f == 0:
                    best[f][a] = gain[f][a]
                else:
                    if best[f - 1][a] > run_max:
                        run_max, arg = best[f - 1][a], a
                    best[f][a] = run_max + gain[f][a]
                    back[f][a] = arg
        a = max(range(A), key=lambda x: best[n - 1][x])
        place = [0] * n
        for f in range(n - 1, -1, -1):
            place[f] = a
            a = back[f][a]
        # a figure that matched nothing keeps the writer's place, moved only as far as needed to stay between its neighbours
        for f in range(n):
            if max(gain[f]) < threshold:
                lo = place[f - 1] if f else -1
                hi = next((place[g] for g in range(f + 1, n) if max(gain[g]) >= threshold), A - 1)
                place[f] = min(max(default[f], lo), hi)
        new, by_anchor = [], {}
        for f, a in enumerate(place):
            by_anchor.setdefault(anchors[a] if a >= 0 else -1, []).append(figs[f])
        new += by_anchor.get(-1, [])
        for k, t in enumerate(rest):
            new.append(t)
            new += by_anchor.get(k, [])
        if new != flow:
            log.append({'section': i + 1, 'before': ' '.join(flow), 'after': ' '.join(new),
                        'scores': {figs[f]: round(max(gain[f]), 3) for f in range(n)}})
            s['flow'] = ' '.join(new)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--notes', required=True)
    ap.add_argument('--deck', help='the lecture slide PDF; default: lecture*.pdf under RUN/sources')
    ap.add_argument('--no-dedupe', action='store_true')
    ap.add_argument('--no-interleave', action='store_true')
    a = ap.parse_args()
    path = Path(a.notes)
    run = path.parent
    note = json.loads(path.read_text('utf-8'))
    log = {'dedupe': [], 'interleave': []}
    if not a.no_dedupe:
        deck = Path(a.deck) if a.deck else find_deck(run)
        log['deck'] = str(deck) if deck else None
        if deck:
            dedupe(note, run, deck, log['dedupe'])
    if not a.no_interleave:
        interleave(note, log['interleave'])
    path.write_text(json.dumps(note, ensure_ascii=False, indent=2), 'utf-8')
    (run / 'figure-layout.json').write_text(json.dumps(log, ensure_ascii=False, indent=1), 'utf-8')
    d = log['dedupe']
    print(json.dumps({'dropped': sum('dropped' in r for r in d), 'replaced': sum('replaced' in r for r in d),
                      'kept': sum('kept' in r for r in d), 'sections_reordered': len(log['interleave'])}))


if __name__ == '__main__':
    main()
