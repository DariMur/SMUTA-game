#!/usr/bin/env python3
"""Сверка STORY в smuta.html с artifacts/story-decisions-10.md — дословно.

Проверяет: 10 сцен (название, вопрос, подводка), 30 вариантов (id, текст ответа,
эффекты по буквенным ключам N/E/W/K/L/D, реплика последствия), дефолты хода двора,
вступление, стартовые stats, маппинг ключей, приоритет финалов (endingKind).
Вывод: stdout (сохраняется в artifacts/impl/STORY10_SYNC_OUTPUT.txt).
Запуск: python3 -B artifacts/impl/check_story10_sync.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'smuta.html').read_text(encoding='utf-8')
MD = (ROOT / 'artifacts' / 'story-decisions-10.md').read_text(encoding='utf-8')

errors = []
checked = 0


def check(label, actual, expected):
    global checked
    checked += 1
    if actual != expected:
        errors.append(f'{label}:\n  smuta.html: {actual!r}\n  md:         {expected!r}')


def js_const(name):
    m = re.search(r'const ' + name + r' = (.*?);\n', HTML, re.S)
    assert m, f'{name} не найден в smuta.html'
    return json.loads(m.group(1))


STORY = js_const('STORY')
COURT = js_const('COURT_MOVE')
INTRO = js_const('INTRO_TEXT')

# --- эталон из md ---
SCENE_RE = re.compile(r'^### (\d{1,2})\. (.+?) — «(.+?)»\n\n(.+?)\n\n\*\*(.+?)\*\*\n', re.M)
ROW_RE = re.compile(r'^\| (\d{1,2}[ABC]) \| (.+?) \| `([^`]+)` \| (.+?) \|$', re.M)
scenes = list(SCENE_RE.finditer(MD))
rows = {m.group(1): m for m in ROW_RE.finditer(MD)}
defaults = re.findall(r'^\| \d{1,2} \| `(\d{1,2}[ABC])` \|', MD, re.M)
intro_md = re.search(r'## Вступление\n\n> (.+)\n', MD).group(1).strip()

check('число сцен', len(STORY), 10)
check('число сцен в md', len(scenes), 10)
check('число вариантов в md', len(rows), 30)

for i, sm in enumerate(scenes):
    rnd = int(sm.group(1))
    card = STORY[i]
    tag = f'сцена {rnd}'
    check(tag + ' round', card['round'], rnd)
    check(tag + ' act', card['act'], (rnd - 1) // 5 + 1)
    check(tag + ' название', card['scene'], sm.group(2))
    check(tag + ' вопрос', card['q'], sm.group(3))
    check(tag + ' вопрос=жирная строка', sm.group(3), sm.group(5))
    check(tag + ' подводка', card['lead'], sm.group(4))
    check(tag + ' art', card['art'], f'assets/projector/r{rnd}.svg')
    check(tag + ' число вариантов', len(card['opts']), 3)
    for j, letter in enumerate('ABC'):
        oid = f'{rnd}{letter}'
        opt = card['opts'][j]
        row = rows[oid]
        otag = f'вариант {oid}'
        check(otag + ' id', opt['id'], oid)
        check(otag + ' текст ответа', opt['n'], row.group(2))
        check(otag + ' реплика последствия', opt['c'], row.group(4))
        e = {}
        for token in row.group(3).split():
            if token == 'D=1':
                e['D'] = 1
            else:
                km = re.fullmatch(r'([NEWKL])([+-]\d+)', token)
                assert km, token
                e[km.group(1)] = int(km.group(2))
        check(otag + ' эффекты', opt['e'], e)

check('COURT_MOVE (ход двора)', COURT, ['ABC'.index(o[-1]) for o in defaults])
check('дефолтов в md', len(defaults), 10)
check('INTRO_TEXT', INTRO, intro_md)

# --- стартовые stats и маппинг ключей ---
m = re.search(r'const START_STATS = (\{[^}]+\});', HTML)
start = {k: int(v) for k, v in re.findall(r'(\w+):(\d+)', m.group(1))}
check('START_STATS', start,
      dict(people=50, elite=50, army=50, treasury=45, pretender=20, depend=0))
m = re.search(r'const KEYMAP = (\{[^}]+\});', HTML)
keymap = dict(re.findall(r"(\w+):'(\w+)'", m.group(1)))
check('KEYMAP', keymap,
      dict(N='people', E='elite', W='army', K='treasury', L='pretender', D='depend'))
m = re.search(r'const METERS = \[(.*?)\];', HTML, re.S)
meter_keys = re.findall(r"key:'(\w+)'", m.group(1))
check('METERS (ровно 4 в HUD)', meter_keys, ['people', 'elite', 'army', 'treasury'])

# --- приоритет финалов: endingKind дословно по условиям md ---
m = re.search(r'function endingKind\(s\)\{(.*?)\}', HTML, re.S)
body = re.sub(r'\s+', ' ', m.group(1)).strip()
expected = ("if(s.pretender >= 45 && (s.elite < 45 || s.army < 45)) return 'coup'; "
            "if(s.depend === 1) return 'debt'; "
            "if(s.elite < 45) return 'bells'; "
            "return 'freedom';")
check('endingKind приоритет', body, expected)

# --- правило долга 3B удалено, число раундов 10 ---
check('правило долга 3B отсутствует', ("opt.id === '3B'" in HTML), False)
check('TOTAL_ROUNDS', js_const('TOTAL_ROUNDS'), 10)

# --- акты (2 по 5), названия актов, контракт story-10 ---
m = re.search(r"const ACT_NAMES = (\[.*?\]);", HTML)
check('ACT_NAMES', json.loads(m.group(1).replace("'", '"')),
      ['Хлеб и казна', 'Власть и чужие печати'])
m = re.search(r"const ACTS = (\[.*?\]);", HTML)
check('ACTS', json.loads(m.group(1).replace("'", '"')), ['I', 'II'])
check("story id = story-10", ("id:'story-10'" in HTML), True)
check("story total = TOTAL_ROUNDS", ("total:TOTAL_ROUNDS" in HTML), True)


print(f'Сверка STORY (smuta.html) ↔ story-decisions-10.md')
print(f'Проверок выполнено: {checked}')
print(f'Сцен: {len(STORY)}, вариантов: {sum(len(c["opts"]) for c in STORY)}, '
      f'реплик последствий: {sum(len(c["opts"]) for c in STORY)}')
print(f'Ход двора: {" ".join(defaults)}')
if errors:
    print(f'РАСХОЖДЕНИЙ: {len(errors)}')
    for e in errors:
        print('---')
        print(e)
    sys.exit(1)
print('Расхождений: 0 — все тексты, эффекты, дефолты, вступление и финалы совпадают дословно.')