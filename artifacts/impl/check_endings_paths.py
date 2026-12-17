#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверка endings.html: каждый witness-путь со страницы действительно даёт
заявленный финал по модели verify_story_10.py; названия вариантов дословны из
story-decisions-10.md; проценты совпадают с точным полным перебором; арты на месте.

Запуск: python3 -B artifacts/impl/check_endings_paths.py
Вывод сохраняется в artifacts/impl/ENDINGS_CHECK_OUTPUT.txt.
"""
import importlib.util
import itertools
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'artifacts'

spec = importlib.util.spec_from_file_location('verify_story_10', ART / 'verify_story_10.py')
assert spec and spec.loader
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

HTML = (ROOT / 'endings.html').read_text(encoding='utf-8')
MD = (ART / 'story-decisions-10.md').read_text(encoding='utf-8')
OUT_TXT = (ART / 'impl' / 'STORY10_VERIFY_OUTPUT.txt').read_text(encoding='utf-8')

NAMES = dict(re.findall(r'^\| (\d{1,2}[ABC]) \| ([^|]+?) \| `[^`]+` \|', MD, re.M))
WIT_OUT = dict(re.findall(r'^  (.+?):\n    ([\dABC ]+)\n', OUT_TXT, re.M))

errors = []
checked = 0


def check(label, actual, expected):
    global checked
    checked += 1
    if actual != expected:
        errors.append(f'{label}: страница={actual!r} эталон={expected!r}')


def ok(label, cond):
    global checked
    checked += 1
    if not cond:
        errors.append(label)


# --- карточки ---
CARDS = re.findall(r'<article class="card" id="(\w+)">(.*?)</article>', HTML, re.S)
check('число карточек', len(CARDS), 4)
KIND2IDX = {'coup': 0, 'debt': 1, 'bells': 2, 'freedom': 3}

# точное распределение — полный перебор той же моделью
total = 3 ** V.N_ROUNDS
exact = Counter()
for choices in itertools.product(range(3), repeat=V.N_ROUNDS):
    s, d, _ = V.play(choices)
    exact[V.ending(s, d)] += 1

for kind, body in CARDS:
    idx = KIND2IDX[kind]
    name = V.ENDINGS[idx]
    tag = f'[{name}]'
    # заголовок
    title = re.search(r'<h2>(.+?)</h2>', body).group(1)
    check(tag + ' заголовок', title, name)
    # арт
    art = re.search(r'<img src="([^"]+)"', body).group(1)
    check(tag + ' арт путь', art, f'assets/projector/art/end_{kind}.webp')
    ok(tag + ' арт существует', (ROOT / art).is_file())
    # witness-путь
    m = re.search(r'<ol data-ending="(\w+)" data-path="([^"]+)">(.*?)</ol>', body, re.S)
    ok(tag + ' есть ol с data-path', m is not None)
    if not m:
        continue
    check(tag + ' data-ending', m.group(1), kind)
    path = m.group(2).split()
    check(tag + ' длина пути', len(path), 10)
    lis = re.findall(r'<li><b>(\d{1,2}[ABC])</b> (.+?)</li>', m.group(3))
    check(tag + ' число шагов li', len(lis), 10)
    for r, (oid, text) in enumerate(lis, 1):
        check(f'{tag} шаг {r} id', oid, path[r - 1])
        check(f'{tag} шаг {r} раунд', int(oid[:-1]), r)
        check(f'{tag} шаг {r} название', text.strip(), NAMES[oid])
    # путь совпадает с witness из вывода verify_story_10.py
    check(tag + ' путь == witness verify_story_10', ' '.join(path), WIT_OUT[name])
    # ПРОГОН моделью: путь даёт заявленный финал
    choices = tuple('ABC'.index(o[-1]) for o in path)
    s, d, _ = V.play(choices)
    got = V.ending(s, d)
    check(tag + ' прогон: финал', V.ENDINGS[got], name)
    # итоговое состояние на странице
    fs = re.search(r'<p class="fstate">Итог: (.+?)</p>', body).group(1)
    want_state = ' · '.join(f'{lbl} {v}' for lbl, v in
                            zip(('Народ', 'Знать', 'Войско', 'Казна'), s[:4]))
    want_state += f' · влияние самозванца {s[4]} · зависимость {"да" if d else "нет"}'
    check(tag + ' итоговое состояние', fs, want_state)
    # процент = точный перебор
    freq = re.search(r'<span class="freq">(.+?)</span>', body).group(1)
    pct = exact[idx] / total * 100
    ok(tag + f' процент {pct:.2f}% в бейдже', f'{pct:.2f}% путей' in freq)

# --- приоритет и условия (человеческий текст содержит ключевые пороги) ---
ok('приоритет: 4 пункта', len(re.findall(r'<li><b>', HTML.split('<ol class="prio">')[1].split('</ol>')[0])) == 4)
ok('порог 45 в условиях переворота', '45' in CARDS[0][1])
ok('варианты 2C/9A/10B названы в условиях долга',
   all(x in CARDS[1][1] for x in ('2C', '9A', '10B')))
ok('скрытые L и D описаны', 'Влияние Лжедмитрия' in HTML and 'Внешняя зависимость' in HTML)
ok('нет внешних ресурсов', not re.search(r'(src|href)="https?://', HTML))

print('Проверка endings.html против verify_story_10.py / story-decisions-10.md')
print(f'Проверок: {checked}')
for kind, body in CARDS:
    idx = KIND2IDX[kind]
    path = re.search(r'data-path="([^"]+)"', body).group(1)
    choices = tuple('ABC'.index(o[-1]) for o in path.split())
    s, d, _ = V.play(choices)
    state = ' '.join(f'{k}={v}' for k, v in zip(V.KEYS, s)) + f' D={d}'
    print(f'  {V.ENDINGS[idx]}: {path}')
    print(f'    прогон -> {V.ENDINGS[V.ending(s, d)]}; {state}; доля {exact[idx] / total:.2%}')
if errors:
    print(f'\nОШИБКИ ({len(errors)}):')
    for e in errors:
        print('  ' + e)
    sys.exit(1)
print('\nВсе проверки пройдены: 4 карточки, witness-пути дословны из вывода модели,')
print('каждый путь при прогоне даёт заявленный финал, проценты = полный перебор 3^10,')
print('названия вариантов дословны из md, арты на месте, внешних ресурсов нет.')