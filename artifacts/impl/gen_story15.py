#!/usr/bin/env python3
"""Генератор блока STORY для smuta.html из artifacts/story-decisions-15.md.

Парсит md (сцены, вопросы, подводки, варианты, эффекты, реплики, дефолты двора,
вступление) и эмитит JS-блок (JSON-совместимый) в artifacts/impl/story15_block.js.
Веса ботов w заданы осмысленно (хлеб народу / умеренные ходы популярнее).
Запуск: python3 -B artifacts/impl/gen_story15.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MD = (ROOT / 'artifacts' / 'story-decisions-15.md').read_text(encoding='utf-8')

# --- вступление (дословно, блокцитата после ## Вступление) ---
m = re.search(r'## Вступление\n\n> (.+)\n', MD)
assert m, 'вступление не найдено'
INTRO = m.group(1).strip()

# --- сцены ---
SCENE_RE = re.compile(
    r'^### (\d{1,2})\. (.+?) — «(.+?)»\n\n(.+?)\n\n\*\*(.+?)\*\*\n', re.M)
ROW_RE = re.compile(r'^\| (\d{1,2}[ABC]) \| (.+?) \| `([^`]+)` \| (.+?) \|$', re.M)

# веса демо-ботов по вариантам (осмысленно: хлеб народу и умеренность популярнее)
W = {
    1: (3, 2, 1), 2: (3, 1, 2), 3: (2, 3, 1), 4: (3, 2, 1), 5: (2, 3, 1),
    6: (3, 2, 2), 7: (3, 2, 1), 8: (2, 3, 1), 9: (3, 1, 2), 10: (2, 3, 1),
    11: (1, 3, 2), 12: (3, 1, 2), 13: (2, 3, 1), 14: (3, 2, 1), 15: (3, 2, 1),
}
FALLBACK = {
    1: 'bread', 2: 'granary', 3: 'purse', 4: 'scales', 5: 'coins',
    6: 'gate', 7: 'scroll', 8: 'banner', 9: 'riot', 10: 'letters',
    11: 'cathedra', 12: 'strelets', 13: 'purse', 14: 'banner', 15: 'crown',
}

story = []
scenes = list(SCENE_RE.finditer(MD))
assert len(scenes) == 15, f'сцен {len(scenes)}'
rows = list(ROW_RE.finditer(MD))
assert len(rows) == 45, f'вариантов {len(rows)}'
for i, sm in enumerate(scenes):
    rnd = int(sm.group(1))
    scene, q, lead, qbold = sm.group(2), sm.group(3), sm.group(4), sm.group(5)
    assert q == qbold, f'вопрос в заголовке и жирной строке расходится: {rnd}'
    opts = []
    for j, letter in enumerate('ABC'):
        row = rows[(rnd - 1) * 3 + j]
        oid, n, eff, c = row.groups()
        assert oid == f'{rnd}{letter}', (oid, rnd, letter)
        e = {}
        for token in eff.split():
            if token == 'D=1':
                e['D'] = 1
                continue
            km = re.fullmatch(r'([NEWKL])([+-]\d+)', token)
            assert km, token
            e[km.group(1)] = int(km.group(2))
        opts.append({'id': oid, 'n': n, 'e': e, 'w': W[rnd][j], 'c': c})
    story.append({
        'round': rnd, 'act': (rnd - 1) // 5 + 1, 'scene': scene, 'q': q,
        'lead': lead, 'art': f'assets/projector/card{rnd}.svg',
        'fallback': FALLBACK[rnd], 'opts': opts,
    })

# --- дефолты хода двора ---
DEFAULT = re.findall(r'^\| \d{1,2} \| `(\d{1,2}[ABC])` \|', MD, re.M)
assert len(DEFAULT) == 15
COURT = ['ABC'.index(o[-1]) for o in DEFAULT]

block = []
block.append('const STORY = ' + json.dumps(story, ensure_ascii=False, indent=0) + ';')
block.append('/* ход двора при нуле голосов: ' + ' '.join(DEFAULT) + ' */')
block.append('const COURT_MOVE = ' + json.dumps(COURT) + ';')
block.append('const INTRO_TEXT = ' + json.dumps(INTRO, ensure_ascii=False) + ';')
out = ROOT / 'artifacts' / 'impl' / 'story15_block.js'
out.write_text('\n'.join(block) + '\n', encoding='utf-8')
print(f'OK: {len(story)} сцен, {len(rows)} вариантов, дефолты {" ".join(DEFAULT)}')
print(f'блок записан: {out} ({out.stat().st_size} байт)')