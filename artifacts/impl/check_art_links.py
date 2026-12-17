#!/usr/bin/env python3
"""Проверка подключения webp-иллюстраций в smuta.html (без браузера).

1. Все 15 webp существуют в assets/projector/art/ (intro, r01..r10, end_*).
2. Все ссылки на арты в smuta.html (атрибуты src + JS-константы ROUND_ART/END_ART)
   ведут на существующие файлы; PNG-оригиналы не подключены.
3. Цепочка fallback раунда: webp → SVG (STORY art) → ART-иконка — присутствует в коде.
4. Маппинг финалов покрывает все kind из endingKind (coup/debt/bells/freedom).
Запуск: python3 -B artifacts/impl/check_art_links.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'smuta.html').read_text(encoding='utf-8')
errors = []
checks = 0

def ok(cond, msg):
    global checks
    checks += 1
    if not cond:
        errors.append(msg)

# ── 1. файлы на диске ──
expected = ['intro'] + [f'r{i:02d}' for i in range(1, 11)] + \
           ['end_coup', 'end_debt', 'end_bells', 'end_freedom']
for name in expected:
    p = ROOT / 'assets/projector/art' / f'{name}.webp'
    ok(p.is_file(), f'нет файла {p.relative_to(ROOT)}')
    if p.is_file():
        ok(p.stat().st_size < 1_500_000, f'{name}.webp подозрительно тяжёлый: {p.stat().st_size}')
print(f'Файлы: 15 webp проверены ({len(expected)} имён)')

# ── 2. ссылки в HTML ──
# статические src в разметке
static = re.findall(r'src="(assets/projector/[^"]+)"', HTML)
for s in static:
    ok((ROOT / s).is_file(), f'битая ссылка src="{s}"')
# JS-шаблон ROUND_ART и словарь END_ART
ok("assets/projector/art/r${String(i+1).padStart(2,'0')}.webp" in HTML,
   'нет генерации ROUND_ART с ведущим нулём')
ends = re.findall(r"(coup|debt|bells|freedom):'(assets/projector/art/end_\w+\.webp)'", HTML)
ok({k for k, _ in ends} == {'coup', 'debt', 'bells', 'freedom'},
   f'END_ART покрывает не все kind: {[k for k, _ in ends]}')
for k, s in ends:
    ok((ROOT / s).is_file(), f'END_ART[{k}] → нет файла {s}')
    ok(s == f'assets/projector/art/end_{k}.webp', f'END_ART[{k}] ведёт не на end_{k}.webp')
# STORY fallback-и: старые SVG должны существовать
svgs = re.findall(r'"art": "(assets/projector/[^"]+)"', HTML)
ok(len(svgs) == 10, f'ожидалось 10 art-полей STORY, найдено {len(svgs)}')
for s in svgs:
    ok((ROOT / s).is_file(), f'STORY fallback → нет файла {s}')
# PNG не подключены
ok(not re.search(r'assets/projector/art/[\w]+\.png', HTML), 'в HTML подключён PNG-оригинал')
# внешних ресурсов нет (http-ссылки на арты/шрифты/скрипты)
ok(not re.search(r'(src|href)="https?://', HTML), 'в HTML есть внешний ресурс')
print(f'Ссылки: статических src {len(static)}, END_ART {len(ends)}, SVG-fallback {len(svgs)} — все локальные')

# ── 3. цепочка fallback и предзагрузка в renderCard ──
m = re.search(r'function renderCard\(card\)\{(.*?)\n\}', HTML, re.S)
ok(m is not None, 'renderCard не найден')
body = m.group(1) if m else ''
ok('ROUND_ART[card.round-1]' in body, 'renderCard не использует webp первым звеном')
ok('svg.src = card.art' in body, 'нет второго звена fallback (SVG)')
ok('ART[card.fallback]' in body, 'нет третьего звена fallback (ART-иконка)')
ok('preloadArt(ROUND_ART[card.round])' in body, 'нет предзагрузки следующего арта')
ok('Object.values(END_ART).forEach(preloadArt)' in body, 'нет предзагрузки финалов после r10')
ok("preloadArt(ROUND_ART[0])" in HTML, 'нет прогрева арта r01 во вступлении')
# intro img + onerror скрытие; final img по kind
ok('id="introArt"' in HTML and 'art/intro.webp' in HTML, 'нет intro.webp в разметке')
ok(re.search(r'id="fArt"[^>]*onerror="this\.style\.display=\'none\'"', HTML),
   'fArt без onerror-скрытия')
ok("if(kind && END_ART[kind])" in HTML, 'finale не выбирает арт по kind')
print('Код: цепочка webp→SVG→ART, предзагрузка, intro/final по kind — на месте')

print(f'\nПроверок: {checks}')
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: все 15 webp на диске, все ссылки в smuta.html ведут на существующие файлы, '
      'fallback-цепочка и предзагрузка присутствуют, PNG/внешние ресурсы не подключены.')