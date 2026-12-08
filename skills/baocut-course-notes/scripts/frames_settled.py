#!/usr/bin/env python3
"""vNext frame picker: settled pre-transition frames + deictic-phrase triggers, 1080p, 3x2 contact sheets.

Runs where the video is (a Colab VM in the A/B job; any machine with ffmpeg, numpy, opencv):

  frames_settled.py VIDEO --transcript transcript.json --out DIR [--old-times old.json] [--keep-times keep.json]

Why: the v3 picker (frames.py) grabs the first frame after a scene change, which on slides is often a
half-built page, a transition blur, or a title-only build step; and its 320x180 sheets are too small to
read code or numbers. Here:
  1. Scene pass: decode at 2 fps / 256x144 gray, transitions where the mean abs frame difference jumps.
  2. For each segment [t_k, t_k+1) pick the frame ~0.8 s before it ends (all builds, code output and
     annotations are on screen by then), among 3 nearby candidates, by Laplacian variance (blur/black filter).
  3. Deictic triggers: transcript phrases such as "look at this table", "as you can see", "这张图" open a
     +-3 s window sampled at 2 fps; the frame with the most text edges and no talking head wins.
  4. pHash dedupe (keep the sharper, fuller one), talking-head filter, cap at --max frames by priority
     (forced keep-times > deictic > long segments), save 1920x1080 JPEG (-q:v 2) and 3x2 sheets of 640x360.
  5. If --old-times is given (the v3 candidates' times), each old frame is re-extracted from the same
     source and scored against the settled frame of its segment, so timing is compared apart from resolution.
"""
import argparse
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

W, H, FPS = 256, 144, 2.0
DEICTIC = re.compile(
    r"\b(look at|take a look|as you can see|you can see (here|that|this)|this (table|plot|graph|figure|chart|code|slide|diagram|example|line|number|curve|picture|image|screenshot|result|prompt|equation|formula|output)"
    r"|these (numbers|results|lines|plots|examples)|here (is|are|we have|you can)|over here|right here|on the (left|right)|(top|bottom) (left|right)|this one here)\b"
    r"|这张图|这个图|这张表|这个表|这行代码|这段代码|这里|你们看|大家看|如图", re.I)


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **kw)


def probe_duration(video):
    out = run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(video)], text=True).stdout
    return float(out.strip() or 0)


def probe_height(video):
    out = run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=height', '-of', 'csv=p=0', str(video)], text=True).stdout
    return int(out.strip().splitlines()[0]) if out.strip() else None


def scene_pass(video):
    """Return (times, gray frames uint8 [N,H,W]) at FPS. Tries NVDEC first, falls back to CPU decode."""
    base = ['-vf', f'fps={FPS},scale={W}:{H}', '-pix_fmt', 'gray', '-f', 'rawvideo', '-']
    for pre in (['-hwaccel', 'cuda'], []):
        p = run(['ffmpeg', '-v', 'error', '-threads', '0', *pre, '-i', str(video), *base])
        if p.returncode == 0 and p.stdout:
            arr = np.frombuffer(p.stdout, np.uint8)
            n = arr.size // (W * H)
            return np.arange(n) / FPS, arr[: n * W * H].reshape(n, H, W), bool(pre)
    raise RuntimeError(f'ffmpeg decode failed: {p.stderr[-400:]}')


def transitions(frames, thr=0.045, merge=1.5):
    """Change bursts as (first, last) sample indices: a segment ends at a burst's first change and the next
    one starts after its last change, so flashes and build animations never land inside a segment's tail."""
    d = np.abs(frames[1:].astype(np.int16) - frames[:-1].astype(np.int16)).mean(axis=(1, 2)) / 255.0
    bursts = []
    for i in (int(j) + 1 for j in np.where(d > thr)[0]):
        if bursts and (i - bursts[-1][1]) / FPS <= merge:
            bursts[-1][1] = i
        else:
            bursts.append([i, i])
    return bursts, d


def grab(video, t, out=None, size=None):
    """Extract one frame at t (accurate seek). Returns BGR image (1080p unless size)."""
    vf = ['-vf', f'scale={size[0]}:{size[1]}'] if size else []  # native resolution: 1080p sources stay 1080p, 720p are not upscaled
    p = run(['ffmpeg', '-v', 'error', '-ss', f'{max(t, 0):.3f}', '-i', str(video), '-frames:v', '1', *vf, '-f', 'image2pipe', '-vcodec', 'png', '-'])
    if p.returncode or not p.stdout:
        return None
    img = cv2.imdecode(np.frombuffer(p.stdout, np.uint8), cv2.IMREAD_COLOR)
    if out is not None and img is not None:
        cv2.imwrite(str(out), img, [cv2.IMWRITE_JPEG_QUALITY, 95])  # ~ ffmpeg -q:v 2
    return img


def window(video, t0, dur):
    with tempfile.TemporaryDirectory() as td:
        run(['ffmpeg', '-v', 'error', '-ss', f'{max(t0, 0):.3f}', '-i', str(video), '-t', f'{dur:.3f}', '-vf', f'fps={FPS}', '-q:v', '2', f'{td}/f%03d.jpg'])
        files = sorted(Path(td).glob('f*.jpg'))
        return [(max(t0, 0) + k / FPS, cv2.imread(str(f))) for k, f in enumerate(files)]


# Haar cascades left core OpenCV in 5.x; without them the talking-head filter falls back to edges only.
_FACE = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml') if hasattr(cv2, 'CascadeClassifier') else None


def score(img):
    g = cv2.cvtColor(cv2.resize(img, (960, 540)), cv2.COLOR_BGR2GRAY)
    lap = float(cv2.Laplacian(g, cv2.CV_64F).var())
    edges = float((cv2.Canny(g, 80, 160) > 0).mean())
    faces = _FACE.detectMultiScale(g, 1.2, 5, minSize=(60, 60)) if _FACE is not None else []
    face_frac = max((w * h for (_, _, w, h) in faces), default=0) / (960 * 540)
    return {'lap': round(lap, 1), 'edges': round(edges, 4), 'mean': round(float(g.mean()), 1), 'std': round(float(g.std()), 1),
            'face_frac': round(face_frac, 4), 'black': bool(g.mean() < 12 or g.std() < 5),
            'talking_head': bool(face_frac > 0.04 and edges < 0.035)}


def phash(img):
    g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (32, 32)).astype(np.float32)
    d = cv2.dct(g)[:8, :8]
    return int(''.join('1' if v > np.median(d) else '0' for v in d.flatten()), 2)


def ham(a, b):
    return bin(a ^ b).count('1')


def deictic_times(transcript):
    data = json.loads(Path(transcript).read_text('utf-8'))
    rows = data.get('sentences') or data.get('segments') or data.get('sequence') or data.get('document') or []
    if isinstance(rows, dict):
        rows = rows.get('sentences') or rows.get('segments') or []
    hits = []
    for r in rows:
        text = r.get('text', '')
        m = DEICTIC.search(text)
        if not m:
            continue
        t = r['start']
        words = r.get('words') or []
        pos = len(text[: m.start()].split())
        if words and pos < len(words):
            t = words[pos].get('start', t)
        elif r.get('end'):
            t = r['start'] + (r['end'] - r['start']) * m.start() / max(len(text), 1)
        hits.append((float(t), m.group(0)))
    return hits


def sheet(items, out, cols=3, rows=2):
    cw, ch = 640, 360
    canvas = np.full((rows * ch, cols * cw, 3), 255, np.uint8)
    for k, (t, img) in enumerate(items[: cols * rows]):
        r, c = divmod(k, cols)
        canvas[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw] = cv2.resize(img, (cw, ch))
        label = f'{int(t // 60):02d}:{int(t % 60):02d}'
        cv2.rectangle(canvas, (c * cw, r * ch), (c * cw + 118, r * ch + 40), (0, 0, 0), -1)
        cv2.putText(canvas, label, (c * cw + 8, r * ch + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.95, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(out), canvas, [cv2.IMWRITE_JPEG_QUALITY, 90])


def pick(video, transcript, out, old_times=(), keep_times=(), max_frames=50, pre=0.8):
    out = Path(out)
    (out / 'pairs').mkdir(parents=True, exist_ok=True)
    (out / 'sheets').mkdir(exist_ok=True)
    duration = probe_duration(video)
    times, frames, nvdec = scene_pass(video)
    cuts, diffs = transitions(frames)
    starts = [0] + [last for _, last in cuts]
    ends = [first for first, _ in cuts] + [len(times)]
    segments = [(a / FPS, b / FPS) for a, b in zip(starts, ends) if (b - a) / FPS >= 2.5]

    def seg_of(t):
        for k, (a, b) in enumerate(segments):
            if a <= t < b:
                return k
        return min(range(len(segments)), key=lambda k: min(abs(t - segments[k][0]), abs(t - segments[k][1]))) if segments else None

    settled, cache = {}, {}

    def settle(k):
        if k in cache:
            return cache[k]
        a, b = segments[k]
        end = b - 1 / FPS  # last sample before the change; the change happened within the next 0.5 s
        best = None
        for dt in (pre - 0.5, pre + 0.2, pre + 1.2):
            t = max(a, end - dt)
            img = grab(video, t)
            if img is None:
                continue
            s = score(img)
            if s['black']:
                continue
            if best is None or s['lap'] > best[2]['lap']:
                best = (t, img, s)
        cache[k] = best
        return best

    forced = {seg_of(t + 0.6) for t in keep_times} - {None}  # a cited frame cut at a scene change shows the scene starting there
    for k in range(len(segments)):
        r = settle(k)
        if r:
            settled[k] = r
    pool = []
    for k, (t, img, s) in settled.items():
        if s['talking_head'] and k not in forced:
            continue
        a, b = segments[k]
        pool.append({'time': round(t, 2), 'kind': 'settled', 'segment': [round(a, 2), round(b, 2)], 'score': s, 'img': img,
                     'forced': k in forced, 'priority': (3 if k in forced else 1) + min((b - a) / 60, 1.0)})
    hits, last = [], -1e9
    for t, phrase in deictic_times(transcript):
        if t - last >= 15:
            hits.append((t, phrase))
            last = t
    for t, phrase in hits[:60]:
        cands = [(tt, im) for tt, im in window(video, t - 3, 6) if im is not None]
        scored = [(tt, im, score(im)) for tt, im in cands]
        scored = [x for x in scored if not x[2]['black'] and not x[2]['talking_head'] and x[2]['lap'] > 30]
        if not scored:
            continue
        tt, im, s = max(scored, key=lambda x: x[2]['edges'])
        pool.append({'time': round(tt, 2), 'kind': 'deictic', 'trigger': phrase, 'trigger_time': round(t, 2), 'score': s, 'img': im,
                     'forced': False, 'priority': 2.0})
    for p in pool:
        p['phash'] = phash(p['img'])
    pool.sort(key=lambda p: (-p['forced'], -p['score']['edges'] * math.log1p(p['score']['lap'])))
    kept, dropped_dupes = [], 0
    for p in pool:
        dup = next((q for q in kept if ham(q['phash'], p['phash']) <= 8), None)
        if dup is not None and not p['forced']:
            dropped_dupes += 1
            continue
        kept.append(p)
    kept.sort(key=lambda p: -p['priority'])
    kept = sorted(kept[:max_frames], key=lambda p: p['time'])
    for p in kept:
        name = f'sf_{int(round(p["time"] * 1000)):09d}.jpg'
        cv2.imwrite(str(out / name), p['img'], [cv2.IMWRITE_JPEG_QUALITY, 95])
        p['path'] = name
    for n in range(0, len(kept), 6):
        sheet([(p['time'], p['img']) for p in kept[n:n + 6]], out / 'sheets' / f'sheet-{n // 6 + 1:02d}.jpg')

    pairs, saved = [], 0
    pair_keep = {seg_of(t + 0.6) for t in keep_times}
    unmatched = 0
    for t in old_times:
        # Only compare inside one slide segment: a time in a transition gap would be matched to a neighbouring shot.
        # A v3 frame at a scene change shows the scene that starts there: look 0.6 s ahead so a change time that falls
        # just before a segment end (0.5 s sampling grid) is paired with the scene it actually shows.
        k = next((k for k, (a, b) in enumerate(segments) if a - 0.3 <= t + 0.6 < b), None)
        if k is None or k not in settled or settled[k][2]['talking_head']:
            unmatched += 1
            continue
        old_img = grab(video, t + 0.04)
        if old_img is None:
            continue
        so = score(old_img)
        if so['talking_head']:
            unmatched += 1
            continue
        nt, nimg, sn = settled[k]
        row = {'old_time': round(t, 2), 'new_time': round(nt, 2), 'segment': [round(x, 2) for x in segments[k]], 'old': so, 'new': sn,
               'old_hash_dist': ham(phash(old_img), phash(nimg))}
        if saved < 10 and (k in pair_keep or row['old_hash_dist'] > 4 or saved < 4):
            ms = int(round(t * 1000))
            cv2.imwrite(str(out / 'pairs' / f'old_{ms:09d}.jpg'), cv2.resize(old_img, (960, 540)), [cv2.IMWRITE_JPEG_QUALITY, 88])
            cv2.imwrite(str(out / 'pairs' / f'new_{ms:09d}.jpg'), cv2.resize(nimg, (960, 540)), [cv2.IMWRITE_JPEG_QUALITY, 88])
            row['images'] = [f'pairs/old_{ms:09d}.jpg', f'pairs/new_{ms:09d}.jpg']
            saved += 1
        pairs.append(row)

    def mean(xs):
        xs = list(xs)
        return round(sum(xs) / len(xs), 4) if xs else None

    blur_thr = 60.0
    metrics = {
        'duration': round(duration, 1), 'nvdec': nvdec, 'segments': len(segments), 'transitions': len(cuts),
        'settled_candidates': len(settled), 'deictic_hits': len(hits), 'pool': len(pool), 'dupes_dropped': dropped_dupes,
        'kept': len(kept), 'kept_deictic': sum(p['kind'] == 'deictic' for p in kept), 'kept_forced': sum(p['forced'] for p in kept),
        'new_lap_mean': mean(p['score']['lap'] for p in kept), 'new_edges_mean': mean(p['score']['edges'] for p in kept),
        'new_blurry_share': mean(p['score']['lap'] < blur_thr for p in kept),
        'pairs': len(pairs), 'pairs_unmatched': unmatched, 'source_height': int(frames_h) if (frames_h := probe_height(video)) else None,
        'pair_old_lap_mean': mean(r['old']['lap'] for r in pairs), 'pair_new_lap_mean': mean(r['new']['lap'] for r in pairs),
        'pair_old_edges_mean': mean(r['old']['edges'] for r in pairs), 'pair_new_edges_mean': mean(r['new']['edges'] for r in pairs),
        'pair_old_blurry_share': mean(r['old']['lap'] < blur_thr for r in pairs), 'pair_new_blurry_share': mean(r['new']['lap'] < blur_thr for r in pairs),
        'pair_old_black_share': mean(r['old']['black'] for r in pairs),
        'pair_new_fuller_share': mean(r['new']['edges'] > r['old']['edges'] * 1.05 for r in pairs),
        'pair_changed_share': mean(r['old_hash_dist'] > 4 for r in pairs),
        'blur_threshold_lap': blur_thr, 'pre_transition_s': pre,
    }
    for p in kept:
        p.pop('img'), p.pop('phash')
    (out / 'frames.json').write_text(json.dumps({'metrics': metrics, 'frames': kept, 'pairs': pairs}, ensure_ascii=False, indent=1), 'utf-8')
    return metrics


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('video')
    ap.add_argument('--transcript', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--old-times', help='JSON list of v3 candidate times to compare against')
    ap.add_argument('--keep-times', help='JSON list of times whose slide must be kept (frames the notes cite)')
    ap.add_argument('--max', type=int, default=50)
    a = ap.parse_args()
    load = lambda p: json.loads(Path(p).read_text()) if p else []
    print(json.dumps(pick(a.video, a.transcript, a.out, load(a.old_times), load(a.keep_times), a.max)))


if __name__ == '__main__':
    main()
