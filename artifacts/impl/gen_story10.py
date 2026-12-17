#!/usr/bin/env python3
"""Генератор блока STORY для smuta.html из artifacts/story-decisions-10.md
(«Смута. Хлеб и меч», 10 раундов, 2 акта по 5 сцен).

Парсит md (сцены, вопросы, подводки, варианты, эффекты, реплики, дефолты двора,
вступление) и эмитит JS-блок (JSON-совместимый) в artifacts/impl/story10_block.js.
Веса ботов w наследуются от старых сцен по таблице STORY10_NOTES.md
(new1=old1, new2=old3, new3=old4, new4=old5, new5=old9, new6=old6,
new7=old7, new8=old8, new9=old13, new10=old15).
Иллюстрации: assets/projector/rN.svg (копии старых card*.svg по той же таблице).
Запуск: python3 -B artifacts/impl/gen_story10.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MD = (ROOT / 'artifacts' / 'story-decisions-10.md').read_text(encoding='utf-8')

# --- вступление (дословно, блокцитата после ## Вступление) ---
m = re.search(r'## Вступление\n\n> (.+)\n', MD)
assert m, 'вступление не найдено'
INTRO = m.group(1).strip()

# --- сцены ---
SCENE_RE = re.compile(
    r'^### (\d{1,2})\. (.+?) — «(.+?)»\n\n(.+?)\n\n\*\*(.+?)\*\*\n', re.M)
ROW_RE = re.compile(r'^\| (\d{1,2}[ABC]) \| (.+?) \| `([^`]+)` \| (.+?) \|$', re.M)

# веса демо-ботов: наследование от старых сцен (осмысленно: хлеб народу и
# умеренность популярнее; D-варианты и репрессии реже)
W = {
    1: (3, 2, 1),   # old 1
    2: (2, 3, 1),   # old 3: откуп пошлин (D) реже
    3: (3, 2, 1),   # old 4
    4: (2, 3, 1),   # old 5
    5: (3, 1, 2),   # old 9: подавление реже
    6: (3, 2, 2),   # old 6
    7: (3, 2, 1),   # old 7
    8: (2, 3, 1),   # old 8
    9: (2, 3, 1),   # old 13: обозы покровителя (D) реже
    10: (3, 2, 1),  # old 15
}
FALLBACK = {
    1: 'bread', 2: 'purse', 3: 'scales', 4: 'coins', 5: 'riot',
    6: 'gate', 7: 'scroll', 8: 'banner', 9: 'purse', 10: 'crown',
}

story = []
scenes = list(SCENE_RE.finditer(MD))
assert len(scenes) == 10, f'сцен {len(scenes)}'
rows = list(ROW_RE.finditer(MD))
assert len(rows) == 30, f'вариантов {len(rows)}'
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
        'lead': lead, 'art': f'assets/projector/r{rnd}.svg',
        'fallback': FALLBACK[rnd], 'opts': opts,
    })

# --- дефолты хода двора ---
DEFAULT = re.findall(r'^\| \d{1,2} \| `(\d{1,2}[ABC])` \|', MD, re.M)
assert len(DEFAULT) == 10
COURT = ['ABC'.index(o[-1]) for o in DEFAULT]

block = []
block.append('const STORY = ' + json.dumps(story, ensure_ascii=False, indent=0) + ';')
block.append('/* ход двора при нуле голосов: ' + ' '.join(DEFAULT) + ' */')
block.append('const COURT_MOVE = ' + json.dumps(COURT) + ';')
block.append('const INTRO_TEXT = ' + json.dumps(INTRO, ensure_ascii=False) + ';')
out = ROOT / 'artifacts' / 'impl' / 'story10_block.js'
out.write_text('\n'.join(block) + '\n', encoding='utf-8')
print(f'OK: {len(story)} сцен, {len(rows)} вариантов, дефолты {" ".join(DEFAULT)}')
print(f'блок записан: {out} ({out.stat().st_size} байт)')
