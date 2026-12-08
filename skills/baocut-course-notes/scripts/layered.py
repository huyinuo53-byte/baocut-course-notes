"""Layered reading page for notes v3: course map -> one card per point -> full notes.

The layout lives inside notes.json, so there is no separate layout file to bind by hash.
Validation is structural only; fidelity of takeaways and explainer diagrams is checked by
fidelity_eval.py against an independent review.
"""
import base64
import json
from pathlib import Path

from course_notes import Problems, esc, figure_source, safe_path, seconds, stamp, text_of
from reading_layout import FIELDS, emphasize, issue_badge, resolve, supplements

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
REF_LABELS = {'p': '课堂段落', 'e': '课堂案例', 'n': '整理者说明', 'x': '外部资料', 'f': '原帧'}


RASTER = {
    b'\x89PNG\r\n\x1a\n': 'image/png',
    b'\xff\xd8\xff': 'image/jpeg',
    b'RIFF': 'image/webp',
    b'GIF87a': 'image/gif',
    b'GIF89a': 'image/gif',
}
MAX_RASTER = 3_000_000
AB_REASON_TAGS = (
    '结构/数字更准',
    '中文排版更清晰',
    '视觉美感/构图更好',
    '一眼看懂(低认知负担)',
    '类比/故事感更强',
    '另一方有错字/幻觉',
    '版面过挤/留白失衡',
)


def svg_uri(item, run_dir, where):
    """Data URI for an explainer: a plain SVG, or a generated PNG/JPEG/WebP/GIF illustration whose
    visible text is declared in `labels` so reviewers can check every word drawn into the pixels."""
    if not isinstance(item, dict) or not isinstance(item.get('path'), str) or not isinstance(item.get('alt'), str) or not item['alt'].strip():
        raise ValueError(where + ' visual needs path and alt text')
    path = safe_path(Path(run_dir) / item['path'])
    suffix = path.suffix.lower()
    if not path.is_relative_to(Path(run_dir).resolve()) or suffix not in ('.svg', '.png', '.jpg', '.jpeg', '.webp'):
        raise ValueError(where + ' visual must be an .svg or .png/.jpg/.webp inside the run directory')
    data = path.read_bytes()
    if suffix != '.svg':
        mime = next((m for magic, m in RASTER.items() if data.startswith(magic) and (magic != b'RIFF' or data[8:12] == b'WEBP')), None)
        if not mime:
            raise ValueError(f'{where} visual {item["path"]} is not a PNG/JPEG/WebP file')
        labels = item.get('labels')
        if not isinstance(labels, list) or not labels or any(not isinstance(t, str) or not t.strip() for t in labels):
            raise ValueError(f'{where} illustration needs labels: every text string visible in the image, for review')
        if len(data) > MAX_RASTER:
            raise ValueError(f'{where} illustration is {len(data) // 1000} KB; compress to under {MAX_RASTER // 1_000_000} MB (e.g. sips -Z 1536 / WebP)')
        return f'data:{mime};base64,' + base64.b64encode(data).decode('ascii')
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as exc:
        raise ValueError(f'{where} visual {item["path"]} is not UTF-8 (byte {exc.start}); write SVG files as UTF-8, e.g. with svgcard.py') from None
    if '<svg' not in text[:400] or '<!ENTITY' in text:
        raise ValueError(where + ' visual is not a plain SVG file')
    # Embedded through <img>, so any script or external reference inside the SVG never runs.
    return 'data:image/svg+xml;base64,' + base64.b64encode(data).decode('ascii')


def section_tokens(section, i, entry_flow):
    if entry_flow is None:
        return [f'{k}{j}' for k, field in FIELDS.items() for j in range(len(section.get(field, [])))]
    if not isinstance(entry_flow, str):
        raise ValueError(f'Section {i+1} flow must be a token string')
    return entry_flow.split()


def validate(note, run_dir, problems=None):
    """Structural checks for the layered page. With a Problems list, collects every failure
    with its field path; without one, raises the first (render behaviour)."""
    local = problems is None
    problems = Problems() if local else problems
    if note.get('schema_version') != 3:
        raise ValueError('Layered rendering requires notes schema_version 3')
    sections = note.get('sections') or []
    supp = supplements(note)
    expected = {(kind, i, j) for i, s in enumerate(sections) for kind, field in FIELDS.items() for j in range(len(s.get(field, [])))}
    seen, flows, visuals = set(), [], 0

    def place(token, i, shown):
        key = resolve(token, i)
        kind, owner, index = key
        if kind == 'x':
            if index >= len(supp):
                raise ValueError('Unknown supplement reference: ' + token)
        elif key not in expected:
            raise ValueError('Unknown or out-of-range content reference: ' + token)
        if key in seen:
            raise ValueError('Duplicate content reference: ' + token)
        seen.add(key)
        if kind == 'f' and owner != i and sections[owner]['frames'][index].get('source_type', 'video_frame') != 'pdf_page':
            raise ValueError('Video frame must remain in its timed section')
        if kind == 'x':
            shown.append(supp[index]['text'])
        elif kind != 'f':
            shown.append(text_of(sections[owner][FIELDS[kind]][index]))

    def check_variants(v_obj, where_lbl):
        variants = v_obj.get('variants')
        if variants is None:
            return
        if not isinstance(variants, list) or len(variants) < 2:
            raise ValueError(f'{where_lbl} variants must be a list of at least 2 visual candidates')
        base_labels = v_obj.get('labels') or ['图解']
        for k_idx, cand in enumerate(variants):
            if not isinstance(cand, dict) or not isinstance(cand.get('id'), str) or not cand['id'].strip() or not isinstance(cand.get('path'), str):
                raise ValueError(f'{where_lbl} variants[{k_idx}] requires id and path')
            svg_uri({'path': cand['path'], 'alt': cand.get('label') or v_obj.get('alt', 'variant'), 'labels': base_labels}, run_dir, f'{where_lbl} variant {k_idx+1}')

    def visual(s, i, tokens):
        svg_uri(s['visual'], run_dir, f'Section {i+1}')
        check_variants(s['visual'], f'Section {i+1}')
        refs = s['visual'].get('refs')
        if not isinstance(refs, list) or not refs or any(r not in tokens for r in refs):
            raise ValueError(f'Section {i+1} visual refs must list the full-note tokens it is drawn from')

    for i, s in enumerate(sections):
        where = f'sections[{i}]'
        for key in ('short', 'takeaway'):
            if not isinstance(s.get(key), str) or not s[key].strip():
                problems.append((f'{where}.{key}', ValueError(f'Section {i+1} requires {key}')))
        tokens, shown = problems.attempt(f'{where}.flow', section_tokens, s, i, s.get('flow')) or [], []
        for token in tokens:
            problems.attempt(f'{where}.flow:{token}', place, token, i, shown)
        terms = s.get('terms', [])
        if not isinstance(terms, list) or any(not isinstance(t, str) or not t.strip() for t in terms):
            problems.append((f'{where}.terms', ValueError('Emphasis terms must be nonempty plain strings')))
        else:
            missing = [t for t in terms if not any(t in text for text in shown)]
            if missing:
                problems.append((f'{where}.terms', ValueError(f'Section {i+1} emphasis terms not found in its full notes: {missing}')))
        if s.get('visual') is not None:
            before = len(problems)
            problems.attempt(f'{where}.visual', visual, s, i, tokens)
            visuals += len(problems) == before
        flows.append(tokens)
    missing = {k for k in expected if k not in seen}
    if missing:
        problems.append(('sections[].flow', ValueError('Layered page omits content: ' + str(sorted(missing)))))
    summary_terms = note.get('summary_terms', [])
    if not isinstance(summary_terms, list) or any(not isinstance(t, str) or not t.strip() for t in summary_terms):
        problems.append(('summary_terms', ValueError('Summary emphasis terms must be nonempty plain strings')))
    elif summary_terms:
        summary_texts = [text_of(p) for p in note.get('summary', []) if isinstance(p, (str, dict))]
        missing_sum = [t for t in summary_terms if not any(t in txt for txt in summary_texts)]
        if missing_sum:
            problems.append(('summary_terms', ValueError(f'Summary emphasis terms not found in summary: {missing_sum}')))
    for j, x in enumerate(supp):
        x_terms = x.get('terms', [])
        if not isinstance(x_terms, list) or any(not isinstance(t, str) or not t.strip() for t in x_terms):
            problems.append((f'supplements[{j}].terms', ValueError('Supplement emphasis terms must be nonempty plain strings')))
        elif x_terms:
            x_txt = x.get('text', '') if isinstance(x.get('text'), str) else ''
            missing_x = [t for t in x_terms if t not in x_txt]
            if missing_x:
                problems.append((f'supplements[{j}].terms', ValueError(f'Supplement {j} emphasis terms not found in its text: {missing_x}')))
    for j, q in enumerate(note.get('self_test', [])):
        q_terms = q.get('terms', [])
        if not isinstance(q_terms, list) or any(not isinstance(t, str) or not t.strip() for t in q_terms):
            problems.append((f'self_test[{j}].terms', ValueError('Self-test emphasis terms must be nonempty plain strings')))
        elif q_terms:
            ans_txt = q.get('answer', '') if isinstance(q.get('answer'), str) else ''
            missing_q = [t for t in q_terms if t not in ans_txt]
            if missing_q:
                problems.append((f'self_test[{j}].terms', ValueError(f'Self-test {j+1} emphasis terms not found in its answer: {missing_q}')))
    if note.get('map') is not None:
        before = len(problems)
        problems.attempt('map', svg_uri, note['map'], run_dir, 'Course map')
        problems.attempt('map.variants', check_variants, note['map'], 'Course map')
        visuals += len(problems) == before
    starts = []
    for j, group in enumerate(note.get('groups', [])):
        start = group.get('start')
        if isinstance(start, bool) or not isinstance(start, int) or not 1 <= start <= len(sections) or start in starts:
            problems.append((f'groups[{j}]', ValueError('Invalid or repeated navigation group start')))
            continue
        problems.attempt(f'groups[{j}].label', esc, group.get('label'))
        starts.append(start)
    for token, text in note.get('bridges', {}).items():
        if not isinstance(token, str) or not token[1:].isdigit() or token[0] != 'x' or int(token[1:]) >= len(supp):
            problems.append((f'bridges.{token}', ValueError('Bridge must reference an existing supplement')))
        else:
            problems.attempt(f'bridges.{token}', esc, text)
    if local and problems:
        raise problems[0][1]
    unplaced = [j for j in range(len(supp)) if ('x', -1, j) not in seen]
    return flows, unplaced, visuals


CASE_LABELS = (('setup', '起因'), ('scene', '现场'), ('lesson', '启示'))


def content_html(item, terms):
    """Render a content item: plain text, or vNext lead signpost + text + <ul> items / case triple."""
    if not isinstance(item, dict) or not ({'lead', 'items'} | set(dict(CASE_LABELS))) & set(item):
        return emphasize(text_of(item), terms)
    text_of(item)  # validates shape
    html = f'<strong class="lead">{esc(item["lead"])}：</strong>' if item.get('lead') else ''
    if item.get('setup'):
        html += '<span class="case">' + ''.join(f'<span class="case-row"><b>{label}</b>{emphasize(item[k], terms)}</span>' for k, label in CASE_LABELS) + '</span>'
    elif item.get('text'):
        html += emphasize(item['text'], terms)
    if item.get('items'):
        html += '<ul class="points">' + ''.join('<li>' + emphasize(x, terms) + '</li>' for x in item['items']) + '</ul>'
    return html


def caveat_html(item):
    if isinstance(item, dict) and item.get('caveat'):
        return '<span class="caveat"><b>核对与边界</b>' + esc(item['caveat']) + '</span>'
    return ''


def supplement_terms(item, section_terms=()):
    own = item.get('terms') or []
    return list(dict.fromkeys([*own, *(section_terms or [])]))


def emphasis_audit(note):
    """Measure bold coverage across long prose blocks (>=120 chars) and external supplements (>=80 chars)."""
    sections, supp = note.get('sections') or [], supplements(note)
    placed_owner = {}
    for i, s in enumerate(sections):
        flow = s.get('flow')
        toks = flow.split() if isinstance(flow, str) else [f'{k}{j}' for k, field in FIELDS.items() for j in range(len(s.get(field, [])))]
        for tok in toks:
            try:
                kind, _, idx = resolve(tok, i)
                if kind == 'x':
                    placed_owner[idx] = i
            except ValueError:
                pass
    long_prose, bold_prose, unbolded_prose = 0, 0, []
    for i, s in enumerate(sections):
        terms = s.get('terms') or []
        for kind, field in FIELDS.items():
            if kind == 'f':
                continue
            for j, raw in enumerate(s.get(field, [])):
                txt = text_of(raw) if isinstance(raw, (str, dict)) else ''
                if len(txt) >= 120:
                    long_prose += 1
                    if '<strong>' in emphasize(txt, terms):
                        bold_prose += 1
                    else:
                        unbolded_prose.append(f'sections[{i}].{field}[{j}]')
    long_supp, bold_supp, unbolded_supp = 0, 0, []
    for j, x in enumerate(supp):
        txt = x.get('text', '') if isinstance(x.get('text'), str) else ''
        if len(txt) >= 80:
            long_supp += 1
            sec_terms = sections[placed_owner[j]].get('terms', []) if j in placed_owner else []
            if '<strong>' in emphasize(txt, supplement_terms(x, sec_terms)):
                bold_supp += 1
            else:
                unbolded_supp.append(f'supplements[{j}]')
    warnings = []
    if long_prose and bold_prose / long_prose < 0.7:
        warnings.append(f'Low bold coverage in long paragraphs ({bold_prose}/{long_prose} >=120-char blocks have bold terms; missing e.g. {unbolded_prose[:5]})')
    if unbolded_supp:
        warnings.append(f'Supplements without bold emphasis ({bold_supp}/{long_supp} >=80-char supplements bolded; add terms to {unbolded_supp})')
    return {'long_prose_total': long_prose, 'long_prose_bolded': bold_prose,
            'long_supplements_total': long_supp, 'long_supplements_bolded': bold_supp,
            'warnings': warnings}


def supplement_html(item, index, terms, bridge=None):
    merged_terms = supplement_terms(item, terms)
    origin = []
    if item.get('pages'):
        origin.append('PDF物理页 ' + '、'.join(str(p) for p in item['pages']))
    if item.get('source_url'):
        origin.append('<a href="' + esc(item['source_url']) + '">原始资料 ↗</a>')
    return (f'<div class="inline-reading" id="supplement-{index}"><span class="chip chip-external">外部资料</span>'
            f'<div class="source-tag">{esc(item.get("source_label", "官方讲义"))}</div><h3>{esc(item["title"])}</h3>'
            + (f'<p class="bridge">整理者衔接：{esc(bridge)}</p>' if bridge else '') +
            f'<p data-content="x{index}">{emphasize(item["text"], merged_terms)}</p><p class="source-tag">{" · ".join(origin)}</p>')


def explainer_html(item, run_dir, where, ref_id, caption_body, aria_prefix):
    variants = item.get('variants') or []
    if len(variants) < 2:
        return (f'<figure class="explainer"><button class="zoom" aria-label="{aria_prefix}"><img src="{svg_uri(item, run_dir, where)}" alt="{esc(item["alt"])}"></button>'
                f'<figcaption><span class="chip chip-editor">整理者图解</span>{caption_body}</figcaption></figure>')

    base_labels = item.get('labels') or ['图解']
    cards_html, view_btns, choice_btns, meta_variants = [], [], [], []
    letters = ('A', 'B', 'C', 'D')
    view_btns.append('<button type="button" class="ab-vbtn" data-ab-view-btn="split" aria-pressed="true">并排对比</button>')
    for idx, cand in enumerate(variants[:2]):
        cid = str(cand['id'])
        let = letters[idx]
        lbl = cand.get('label') or f'{let} · {cid}'
        short_lbl = 'Open-Hybrid' if 'hybrid' in cid else ('Open Bilingual DiT' if 'dit' in cid or 'direct' in cid else cid)
        uri = svg_uri({'path': cand['path'], 'alt': lbl, 'labels': base_labels}, run_dir, f'{where} {cid}')
        cards_html.append(
            f'<div class="ab-pane" data-ab-pane="{esc(cid)}">'
            f'<div class="ab-pane-hdr"><b>方案 {let} · {esc(short_lbl)}</b><small>{esc(cand.get("model", ""))}</small></div>'
            f'<button class="zoom" aria-label="{aria_prefix}（{esc(lbl)}）"><img src="{uri}" alt="{esc(item["alt"])} ({esc(lbl)})"></button>'
            f'</div>'
        )
        view_btns.append(f'<button type="button" class="ab-vbtn" data-ab-view-btn="{esc(cid)}" aria-pressed="false">单看 {let}</button>')
        choice_btns.append(f'<button type="button" class="ab-cbtn" data-ab-choice="{esc(cid)}" aria-pressed="false">选 {let} ({esc(short_lbl)})</button>')
        meta_variants.append({
            'id': cid,
            'label': lbl,
            'path': cand.get('path', ''),
            'model': cand.get('model', ''),
            'prompt': cand.get('prompt', ''),
        })
    choice_btns.append('<button type="button" class="ab-cbtn" data-ab-choice="both-good" aria-pressed="false">两者都好</button>')
    choice_btns.append('<button type="button" class="ab-cbtn" data-ab-choice="both-bad" aria-pressed="false">都需改进</button>')
    tag_btns = ''.join(
        f'<button type="button" class="ab-tbtn" data-ab-tag="{esc(tg)}" aria-pressed="false">{esc(tg)}</button>'
        for tg in AB_REASON_TAGS
    )
    meta_json = json.dumps({
        'ref': ref_id,
        'archetype': item.get('archetype', ''),
        'alt': item.get('alt', ''),
        'labels': item.get('labels', []),
        'variants': meta_variants,
    }, ensure_ascii=False).replace('</', '<\\/')
    arch_chip = f'<span class="ab-arch-tag">{esc(item["archetype"])}</span>' if item.get('archetype') else ''
    return (
        f'<figure class="explainer explainer-ab" data-ab-ref="{esc(ref_id)}" data-ab-view="split">'
        f'<div class="ab-toolbar"><div class="ab-toolbar-left"><span class="chip chip-editor">双范式对比</span>{arch_chip}</div>'
        f'<div class="ab-view-group" role="group" aria-label="视图切换">{"".join(view_btns)}</div></div>'
        f'<div class="ab-grid">{"".join(cards_html)}</div>'
        f'<div class="ab-feedback" aria-label="生图偏好与理由标注">'
        f'<div class="ab-row"><span class="ab-lbl">阅读顺手选优：</span>{"".join(choice_btns)}<span class="ab-status">未标注</span></div>'
        f'<div class="ab-row ab-tags-row"><span class="ab-lbl">快捷理由标签：</span>{tag_btns}</div>'
        f'<div class="ab-row"><input type="text" class="ab-note-inp" aria-label="补充理由或提示词建议" placeholder="顺手记一句理由或 Prompt 微调建议（自动保存在本地，随时可导出微调数据）…"></div>'
        f'</div>'
        f'<script type="application/json" class="ab-meta">{meta_json}</script>'
        f'<figcaption><span class="chip chip-editor">整理者图解</span>{caption_body}</figcaption></figure>'
    )


def render(note, run_dir):
    flows, unplaced, visual_count = validate(note, run_dir)
    sections, supp = note['sections'], supplements(note)
    figures, frame_count = {}, 0
    for i, s in enumerate(sections):
        start, end = seconds(s['start']), seconds(s['end'])
        for j, frame in enumerate(s.get('frames', [])):
            origin, uri = figure_source(frame, run_dir, start, end)
            caption = esc(frame['caption'])
            label = f'资料图 · 第 {frame["page"]} 页' if frame.get('source_type') == 'pdf_page' else '视频原帧'
            figures[(i, j)] = (f'<figure data-frame="{i+1}:{j}"><button class="zoom" aria-label="放大：{caption}"><img src="{uri}" alt="{caption}" loading="lazy"></button>'
                               f'<figcaption><span class="figure-label">{label}</span>{caption}<span class="figure-hint">点击图片查看细节 ↗</span>'
                               f'<details class="figure-provenance"><summary>来源与时间</summary><p>{origin} · {caption}</p></details></figcaption></figure>')
            frame_count += 1
    body = '<section id="map" class="map"><div class="section-heading">一张图看懂本课</div>'
    if note.get('map'):
        m = note['map']
        body += explainer_html(m, run_dir, 'Course map', 'map', esc(m.get('caption', '按本课各节关键判断绘制')), '放大课程地图')
    if note.get('summary'):
        body += '<h2>' + esc(note.get('summary_title', '先把握本课主线')) + '</h2><div class="summary-list">'
        body += ''.join('<p class="summary-item">' + emphasize(text_of(p), note.get('summary_terms', [])) + '</p>' for p in note['summary'])
        body += '</div>'
    body += ('<p class="legend"><span class="chip chip-lecture">课堂</span>讲师讲述（默认，不另加标签） '
             '<span class="chip chip-editor">整理者</span>提炼、图解与说明 <span class="chip chip-external">外部资料</span>课外核对来源</p></section>')
    for i, (s, tokens) in enumerate(zip(sections, flows)):
        terms = s.get('terms', [])
        body += (f'<section id="s{i+1}" class="card"><div class="section-heading"><span>第 {i+1:02d} 节</span><small>{stamp(s["start"])}—{stamp(s["end"])} · 课堂时间</small></div>'
                 f'<h2>{esc(s["title"])}</h2><p class="takeaway"><span class="chip chip-editor">一句话</span>{esc(s["takeaway"])}</p>')
        if s.get('visual'):
            v = s['visual']
            refs = ' '.join(f'<a class="ref" href="#s{i+1}-{r}"><span class="item-no">{tokens.index(r) + 1}</span>{REF_LABELS[r[0]]}</a>' for r in v['refs'])
            body += explainer_html(v, run_dir, 'Section', f's{i+1}', f'依据完整笔记 {refs}', f'放大图解：{esc(v["alt"])}')
        counts = {}
        for t in tokens:
            counts[t[0]] = counts.get(t[0], 0) + 1
        summary = ' · '.join(f'{n} 条{REF_LABELS[k]}' for k, n in counts.items())
        body += f'<details class="deep"><summary><span class="deep-open">展开完整笔记</span><span class="deep-close">收起完整笔记</span><small>{summary}</small></summary><div class="deep-body">'
        extension_open = False
        for n, token in enumerate(tokens, 1):
            kind, owner, index = resolve(token, i)
            if extension_open and kind != 'f':
                body += '</div>'
                extension_open = False
            anchor = f'<span class="item-no" id="s{i+1}-{token}">{n}</span>'
            if kind == 'f':
                body += figures[(owner, index)].replace('<figure ', f'<figure id="s{i+1}-{token}" ', 1).replace('<figcaption>', f'<figcaption><span class="item-no">{n}</span>', 1)
            elif kind == 'x':
                body += supplement_html(supp[index], index, terms, note.get('bridges', {}).get(token)).replace('<span class="chip', anchor + '<span class="chip', 1)
                extension_open = True
            else:
                item = s[FIELDS[kind]][index]
                text = content_html(item, terms)
                if kind == 'n':
                    body += f'<p class="inline-note" data-content="s{i+1}:n{index}">{anchor}<span class="chip chip-editor">整理者说明</span><br>{text}{caveat_html(item)}</p>'
                elif kind == 'e':
                    tag = 'div' if '<ul' in text or 'class="case"' in text else 'p'
                    body += f'<{tag} class="example" data-content="s{i+1}:e{index}">{anchor}<span class="chip chip-lecture">课堂案例</span>{text}{caveat_html(item)}</{tag}>'
                else:
                    body += f'<div class="para" data-content="s{i+1}:p{index}">{anchor}{text}{caveat_html(item)}</div>' if '<ul' in text or 'class="case"' in text else f'<p data-content="s{i+1}:p{index}">{anchor}{text}{caveat_html(item)}</p>'
        if extension_open:
            body += '</div>'
        body += '</div></details></section>'
    if unplaced:
        body += '<section id="extensions"><h2>延伸资料</h2><p class="quiz-intro">以下补充未放入具体知识点，单独列出。</p>'
        body += ''.join(supplement_html(supp[j], j, [], note.get('bridges', {}).get(f'x{j}')) + '</div>' for j in unplaced) + '</section>'
    tests = note.get('self_test', [])
    if tests:
        body += '<section id="self-test"><h2>自测：先回答，再核对</h2><p class="quiz-intro">先用自己的话回答，再展开参考答案；答不清楚时，回到对应知识点。</p>'
        for n, item in enumerate(tests, 1):
            sec_idx = item.get('section')
            sec_terms = sections[sec_idx - 1].get('terms', []) if isinstance(sec_idx, int) and 1 <= sec_idx <= len(sections) else []
            ans_terms = list(dict.fromkeys([*(item.get('terms') or []), *sec_terms]))
            link = f'<a href="#s{sec_idx}">回查第 {sec_idx} 节 →</a>' if sec_idx else ''
            body += (f'<article class="quiz-card"><div class="quiz-question"><div class="quiz-kicker">问题 {n:02d}</div><h3 id="q{n}">{esc(item["question"])}</h3></div>'
                     f'<details class="quiz-answer"><summary aria-describedby="q{n}"><span class="answer-action-open">查看参考答案</span><span class="answer-action-close">收起参考答案</span></summary>'
                     f'<div class="answer-body"><div class="answer-label">参考答案 · 核对思路</div><p>{emphasize(item["answer"], ans_terms)}</p>{link}</div></details></article>')
        body += '</section>'
    toc = f'<details class="course-toc" open><summary>阅读目录 · {len(sections)} 节</summary><nav aria-label="课程目录"><a href="#map">一张图看懂本课</a>'
    groups = {g['start']: g['label'] for g in note.get('groups', [])}
    for i, s in enumerate(sections, 1):
        if i in groups:
            toc += '<div class="toc-group">' + esc(groups[i]) + '</div>'
        mark = ' ◆' if s.get('visual') else ''
        toc += f'<a href="#s{i}"><span>{i:02d}</span>{esc(s["short"])}{mark}</a>'
    if tests:
        toc += f'<div class="toc-group">复习</div><a href="#self-test">{len(tests)} 道自测</a>'
    toc += '</nav></details>'
    url = note.get('source_url')
    values = {'TITLE': esc(note['title']), 'COURSE': esc(note.get('course_title', '课程学习笔记')),
              'ISSUE': esc(note.get('issue', '')), 'BADGE': issue_badge(note.get('issue')), 'HEADING': esc(note.get('heading', note['title'])),
              'SUBTITLE': esc(note.get('subtitle', '')),
              'META': f'{len(sections)} 节 · {visual_count} 张图解 · {frame_count} 幅原帧 · {len(tests)} 道自测',
              'SOURCE': '<a href="' + esc(url) + '">回看课堂 ↗</a>' if url else '',
              'LIMITS': ''.join('<p>' + esc(text_of(t)) + '</p>' for t in note['limitations']), 'TOC': toc, 'BODY': body,
              'STYLE': (ASSETS / 'editorial.css').read_text(encoding='utf-8') + (ASSETS / 'layered.css').read_text(encoding='utf-8'),
              'SCRIPT': (ASSETS / 'editorial.js').read_text(encoding='utf-8') + (ASSETS / 'layered.js').read_text(encoding='utf-8')}
    import re
    template = (ASSETS / 'layered.html').read_text(encoding='utf-8')
    page = re.sub(r'\{\{([A-Z]+)\}\}', lambda m: values[m[1]], template)
    return page, {'visuals': visual_count, 'frames': frame_count, 'unplaced_supplements': len(unplaced)}
