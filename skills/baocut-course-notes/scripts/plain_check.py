#!/usr/bin/env python3
"""vNext plain-first rewrite gate: compare a rewritten notes.json (B) with the note it rewrites (A).

  plain_check.py A/notes.json B/notes.json [--json metrics.json]

B may only change how things are said: `summary`/`summary_terms`, and per section `takeaway`, `paragraphs`,
`examples`, `editor_notes`, `terms` (bold spans; each must appear verbatim in B's text, as the renderer requires). Everything else (sections, timing, flow, frames, visual refs,
supplements, self-test) must equal A, and each rewritten list keeps A's length and order so
item i of B says what item i of A said.

Hard checks (exit 1 on any failure):
  - structure equal as above;
  - every number in A's item i appears in B's item i (same section, same list);
  - every Latin-script term (model, benchmark, paper name) in an A section appears in that B section;
  - an A item that hedges (讲师推测, 可能, 尚未…) keeps a hedge in B;
  - sentences: at least 90% are <= 35 reading units and none is over 50;
  - narrative text of a paragraph or example (outside `items` and the case triple) is <= 160 units.
Reading units: one per CJK character, one per Latin word or number.
Soft metrics (reported, not gated): paragraph length distribution, share of items using a lead,
a list or the case triple.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REWRITABLE = ('takeaway', 'paragraphs', 'examples', 'editor_notes', 'terms')
LISTS = ('paragraphs', 'examples', 'editor_notes')
NUM = re.compile(r'(?<![A-Za-z])\d+(?:[.,]\d+)*(?:\s?%)?')
LATIN = re.compile(r'[A-Za-z][A-Za-z0-9]*(?:[-.][A-Za-z0-9]+)*')
UNIT = re.compile(r'[㐀-鿿]|[A-Za-z0-9]+(?:[-.,][A-Za-z0-9]+)*')
SENT_END = re.compile(r'(?<=[。！？；!?;])|\n')
HEDGES = ('推测', '可能', '也许', '或许', '大概', '似乎', '不确定', '尚未', '未必', '不一定', '据称', '估计', '猜测', '假设',
          '倾向于', '认为', '暂无', '没有证据', '未经', '未实测', '不清楚', '约', '左右', '大约', '未证实', '有待')
STOP_LATIN = {'a', 'an', 'the', 'of', 'and', 'or', 'to', 'in', 'on', 'for', 'is', 'vs', 'e', 'g', 'i'}


def units(text):
    return len(UNIT.findall(text))


def norm_num(n):
    return n.replace(',', '').replace(' ', '')


def nums(text):
    return {norm_num(n) for n in NUM.findall(text)}


def latin_terms(text):
    return {t.lower() for t in LATIN.findall(text) if len(t) > 1 and t.lower() not in STOP_LATIN}


def flat(item, caveat=True):
    """All text of an item, including caveat, as one string (same keys course_notes.text_of accepts)."""
    if isinstance(item, str):
        return item
    if isinstance(item, dict):
        parts = [item.get(k, '') for k in ('lead', 'text', 'setup', 'scene', 'lesson') + (('caveat',) if caveat else ())]
        return ' '.join([p for p in parts if p] + list(item.get('items', [])))
    return ''


def narrative(item):
    """Prose that reads as one block: plain text, or `text` of a structured item (lists and case rows are separate lines)."""
    if isinstance(item, str):
        return [item]
    if isinstance(item, dict):
        return [item.get('text', '')] if item.get('text') else []
    return []


def sentences(item):
    out = []
    for chunk in ([item] if isinstance(item, str) else [item.get(k, '') for k in ('text', 'setup', 'scene', 'lesson')] + list(item.get('items', []))):
        out += [s.strip() for s in SENT_END.split(chunk or '') if s.strip()]
    return out


def is_structured(item):
    return isinstance(item, dict) and bool({'lead', 'items', 'setup'} & set(item))


def check(a, b):
    errors, warn = [], []
    summary_text = ' '.join(flat(x) for x in b.get('summary', []))
    lost = [t for t in b.get('summary_terms', []) if t not in summary_text]
    if lost:
        errors.append(f'summary_terms not found verbatim in B summary: {lost}')
    if a.keys() - {'summary'} != b.keys() - {'summary'}:
        errors.append(f'top-level keys differ: {sorted(a.keys() ^ b.keys())}')
    for k in a:
        if k not in ('sections', 'summary', 'summary_terms') and a.get(k) != b.get(k):
            errors.append(f'top-level field {k!r} changed (only prose may change)')
    sa, sb = a.get('sections', []), b.get('sections', [])
    if len(sa) != len(sb):
        return errors + [f'section count {len(sa)} -> {len(sb)}'], warn, {}
    m = {'sentences': 0, 'long_sentences': 0, 'max_sentence': 0, 'items': 0, 'structured': 0,
         'para_units_a': [], 'para_units_b': [], 'numbers_a': 0, 'numbers_kept': 0}
    for i, (x, y) in enumerate(zip(sa, sb), 1):
        for k in set(x) | set(y):
            if k not in REWRITABLE and x.get(k) != y.get(k):
                errors.append(f's{i}: field {k!r} changed (only prose may change)')
        shown = ' '.join(flat(t, caveat=False) for k in LISTS for t in y.get(k, []))
        lost = [t for t in y.get('terms', []) if t not in shown]
        if lost:
            errors.append(f's{i}: bold terms not found verbatim in B paragraphs/examples/editor_notes: {lost} (rewrite `terms` from B wording)')
        lat_a = latin_terms(' '.join(flat(t) for k in LISTS for t in x.get(k, [])) + ' ' + x.get('takeaway', ''))
        lat_b = latin_terms(' '.join(flat(t) for k in LISTS for t in y.get(k, [])) + ' ' + y.get('takeaway', ''))
        if lat_a - lat_b:
            errors.append(f's{i}: Latin terms dropped: {sorted(lat_a - lat_b)[:8]}')
        for k in LISTS:
            la, lb = x.get(k, []), y.get(k, [])
            if len(la) != len(lb):
                errors.append(f's{i}.{k}: {len(la)} items -> {len(lb)} (keep 1:1)')
                continue
            for j, (p, q) in enumerate(zip(la, lb)):
                ta, tb = flat(p), flat(q)
                na = nums(ta)
                m['numbers_a'] += len(na)
                missing = na - nums(tb)
                m['numbers_kept'] += len(na) - len(missing)
                if missing:
                    errors.append(f's{i}.{k}[{j}]: numbers dropped {sorted(missing)}')
                if any(h in ta for h in HEDGES) and not any(h in tb for h in HEDGES):
                    errors.append(f's{i}.{k}[{j}]: A hedges, B states it flat')
                if k == 'editor_notes':
                    continue
                m['items'] += 1
                m['structured'] += is_structured(q)
                m['para_units_a'].append(units(ta))
                m['para_units_b'] += [units(t) for t in narrative(q)]
                for t in narrative(q):
                    if units(t) > 160:
                        errors.append(f's{i}.{k}[{j}]: narrative block {units(t)} units > 160; split with a lead/items/case')
                for s in sentences(q):
                    n = units(s)
                    m['sentences'] += 1
                    m['max_sentence'] = max(m['max_sentence'], n)
                    if n > 35:
                        m['long_sentences'] += 1
                    if n > 50:
                        errors.append(f's{i}.{k}[{j}]: sentence of {n} units > 50: {s[:40]}…')
    if m['sentences'] and m['long_sentences'] / m['sentences'] > 0.10:
        errors.append(f'{m["long_sentences"]}/{m["sentences"]} sentences > 35 units (allowed 10%)')
    pa, pb = m.pop('para_units_a'), m.pop('para_units_b')
    m['avg_para_units_a'] = round(sum(pa) / len(pa), 1) if pa else 0
    m['avg_para_units_b'] = round(sum(pb) / len(pb), 1) if pb else 0
    m['share_blocks_over_140_a'] = round(sum(n > 140 for n in pa) / len(pa), 3) if pa else 0
    m['share_blocks_over_140_b'] = round(sum(n > 140 for n in pb) / len(pb), 3) if pb else 0
    m['structured_share_b'] = round(m['structured'] / m['items'], 3) if m['items'] else 0
    m['number_retention'] = round(m['numbers_kept'] / m['numbers_a'], 4) if m['numbers_a'] else 1.0
    return errors, warn, m


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('a', type=Path)
    p.add_argument('b', type=Path)
    p.add_argument('--json', type=Path, help='write metrics and errors here')
    args = p.parse_args()
    a, b = (json.loads(x.read_text(encoding='utf-8')) for x in (args.a, args.b))
    errors, warn, metrics = check(a, b)
    if args.json:
        args.json.write_text(json.dumps({'ok': not errors, 'errors': errors, 'metrics': metrics}, ensure_ascii=False, indent=2), encoding='utf-8')
    for e in errors[:60]:
        print('FAIL', e)
    if len(errors) > 60:
        print(f'… {len(errors) - 60} more')
    print(json.dumps(metrics, ensure_ascii=False))
    print('plain_check:', 'OK' if not errors else f'{len(errors)} problem(s)')
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    main()
