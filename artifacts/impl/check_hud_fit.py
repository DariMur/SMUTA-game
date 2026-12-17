#!/usr/bin/env python3
"""Расчётная проверка HUD и новой компоновки игрового экрана (без браузера).

Компоновка после перестройки вида: пергаментная карточка .chp убрана,
вся левая область — арт-панель .artpane (680px) с гравюрой на всю высоту
от низа qband до низа экрана; название сцены (.qscene) и подводка (.qlead)
переехали в qband второй/третьей строкой меньшим шрифтом; метаданные
раунда — плашка .artmeta поверх картинки.

Проверяет при stage 1920×1080 (экран 1280×720 → scale≈0.667), fscale=1.0 и 1.6:
  1. ширина HUD: brand + stats(4×мин. содержимое) + печать D + hudr + gaps ≤ 1920;
  2. высота HUD: каждый блок ≤ 146px (при fscale 1.6);
  3. qband: вопрос (58×fscale, ≤2 строк) + название (24×fscale, 1 строка)
     + подводка (clamp 17..20, 1 строка) — блок не раздувается;
  4. сумма высот: padding-top(HUD+tline) + qband + gap + gamerow + padding-bot ≤ 1080;
     варианты (padding 8/16, gap 12, k 44 — не менялись) + bar помещаются,
     арт-панель получает всю оставшуюся высоту (заметен издалека);
  5. ширина: арт-панель 680 + gap 40 + колонка вариантов ≤ 1812;
     строка .bar (явка+dots+endbtn+подсказка) не переполняется.

Метрики — реальные шрифты с засечками (DejaVu Serif Bold / Liberation Serif),
консервативно шире Palatino/Georgia. letter-spacing учитывается на символ.
Запуск: python3 -B artifacts/impl/check_hud_fit.py
"""
import json
import re
import sys
from pathlib import Path
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'smuta.html').read_text(encoding='utf-8')
STORY = json.loads(re.search(r'const STORY = (\[.*?\n\]);', HTML, re.S).group(1))

BOLD = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', 1000)
SERIF = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf', 1000)
BOLDS = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf', 1000)

errors = []


def text_w(font, size, s, ls=0.0, upper=False):
    if upper:
        s = s.upper()
    return font.getlength(s) / 1000 * size + ls * size * len(s)


def lines(font, size, s, width, ls=0.0, upper=False):
    n, cur = 1, ''
    for word in s.split():
        trial = (cur + ' ' + word).strip()
        if text_w(font, size, trial, ls, upper) <= width:
            cur = trial
        else:
            if cur:
                n += 1
            cur = word
            assert text_w(font, size, word, ls, upper) <= width, f'слово шире блока: {word}'
    return n


# ══ 1. ШИРИНА HUD (fscale=1.6 — худший случай) ══
FS = 1.6
HUD_INNER = 1920 - 56
HUD_GAP = 18
N_GAPS = 3                                   # печать D включена — худший случай
brand_w = max(text_w(SERIF, 22, 'СМУТА', .22),
              text_w(SERIF, 10, 'Акт II · сцена 10/10', .14, upper=True))
dep_w = 130                                  # max-width печати
ppl_w = max(text_w(SERIF, 34, '100'), text_w(SERIF, 10, 'участников', .16, upper=True))
tbox_w = 108                                 # min-width / кольцо
fsw_w = text_w(SERIF, 11, 'Аа') + 6 + 90 + 6 + text_w(SERIF, 16, 'Аа')
btn_w = lambda s: text_w(SERIF, 10.5, s, .12, upper=True) + 24 + 2
ctrlbtns_w = btn_w('Держать итоги') + 8 + max(btn_w('Завершить'), btn_w('Сброс участников'),
                                             btn_w('Точно сбросить?'))
ctrl_w = max(fsw_w, ctrlbtns_w, text_w(SERIF, 9, 'Размер текста', .18, upper=True))
hudr_w = ppl_w + tbox_w + ctrl_w + 2 * HUD_GAP
stats_avail = HUD_INNER - brand_w - dep_w - hudr_w - N_GAPS * HUD_GAP
stat_avail = (stats_avail - 3 * 18) / 4      # gap 18 между показателями

val_size = 32 * FS
worst_lbl = max(text_w(SERIF, 12.5, w, .1, upper=True) for w in ('Народ', 'Знать', 'Войско', 'Казна'))
stat_top_need = 30 + 7 + worst_lbl + 7 + text_w(SERIF, val_size, '100') + 2 + text_w(SERIF, 15, '−14')
stat_st_need = max(text_w(SERIF, 14, w, .12, upper=True) for w in ('критично', 'средне', 'высоко'))
print(f'HUD ширина: brand {brand_w:.0f} + stats {stats_avail:.0f} (по {stat_avail:.0f} на показатель) '
      f'+ печать {dep_w} + hudr {hudr_w:.0f} + gaps {N_GAPS*HUD_GAP} = {HUD_INNER} из {HUD_INNER}')
if stat_avail < stat_top_need:
    errors.append(f'показателю мало ширины: {stat_avail:.0f} < {stat_top_need:.0f}')
if stat_avail < stat_st_need:
    errors.append(f'подпись уровня не влезает: {stat_avail:.0f} < {stat_st_need:.0f}')

# ══ 2. ВЫСОТА HUD (146px) ══
HUD_H = 146
stat_h = max(30, val_size * 1.1) + 6 + 9 + 4 + 14 * 1.2
tbox_h = 108 + 2 + 9 * 1.2
ppl_h = 34 * 1.2 + 10 * 1.2
btn_h = 10.5 * 1.2 + 16 + 2
ctrl_h = (9 * 1.2 + 2 + 22) + 7 + btn_h
print(f'HUD высота {HUD_H}: stat при 1.6 ≈{stat_h:.0f}, таймер ≈{tbox_h:.0f}, '
      f'участники ≈{ppl_h:.0f}, .ctrl ≈{ctrl_h:.0f}')
for name, h in (('stat', stat_h), ('tbox', tbox_h), ('ppl', ppl_h), ('ctrl', ctrl_h)):
    if h > HUD_H:
        errors.append(f'{name} выше HUD: {h:.0f} > {HUD_H}')

# ══ 3–5. ИГРОВОЙ ЭКРАН при fscale=1.0 и 1.6 ══
TLINE_H = 16
PAD_TOP = 172                                # s-game padding-top (HUD+tline+зазор 10)
PAD_BOT = 32
GAME_GAP = 18
GAME_W = 1920 - 108
Q_W = GAME_W - 88 - 2 - 6                    # паддинги 44×2, бордер, акцентная полоса
ART_W = 680                                  # .artpane flex-basis
ROW_GAP = 40
COL_W = GAME_W - ART_W - ROW_GAP
OPT_TEXT_W = COL_W - 32 - 12 - 44 - 12 - 86 - 2   # padding 16×2, gap 12×2, k 44, pv 86, border 2
BAR_H = 52 + 12 + 12                         # min-height 52 + padding-top 12 + margin-top 12
OPT_GAP = 14
NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}

if ART_W + ROW_GAP + COL_W > GAME_W:
    errors.append('арт-панель + варианты шире игрового поля')

for FS in (1.0, 1.6):
    print(f'\n── fscale={FS} ──')
    Q_SIZE = 58 * FS
    SC_SIZE = 24 * FS                        # .qscene
    LEAD_SIZE = min(20, max(17, 18 * FS))    # .qlead clamp(17, 18×fs, 20)
    worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q'], .015))
    q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W, .015)
    # qband: padding 14+16, border 2, qk 13×1.2, h3 mt6, qscene mt8 lh1.2, qlead mt6 lh1.4
    q_h = 14 + 16 + 6 + q_lines * Q_SIZE * 1.14 + 8 + SC_SIZE * 1.2 + 6 + LEAD_SIZE * 1.4 + 16 + 2
    for c in STORY:
        ln = lines(BOLD, Q_SIZE, c['q'], Q_W, .015)
        if ln > 2:
            errors.append(f'fs{FS}: вопрос сцены {c["round"]}: {ln} строк')
        sl = lines(BOLDS, SC_SIZE, c['scene'], Q_W, .1, upper=True)
        if sl > 1:
            errors.append(f'fs{FS}: название сцены {c["round"]}: {sl} строк в qband')
        ll = lines(SERIF, LEAD_SIZE, c['lead'], Q_W)
        if ll > 1:
            q_h_c = q_h + (ll - 1) * LEAD_SIZE * 1.4
            errors.append(f'fs{FS}: подводка сцены {c["round"]}: {ll} строк (qband {q_h_c:.0f}px)')
    print(f'qband: вопрос «{worst_q["q"]}» {q_lines} строк + название {SC_SIZE:.0f}px '
          f'+ подводка {LEAD_SIZE:.0f}px → блок {q_h:.0f}px')

    row_avail = 1080 - PAD_TOP - q_h - GAME_GAP - PAD_BOT
    # варианты: 3×(min 104 / содержимое) + 2 gap + bar
    need_max = 0
    for c in STORY:
        for o in c['opts']:
            n_lines = lines(SERIF, 24 * FS, o['n'], OPT_TEXT_W)
            parts = [f'{NAMES[k]} {"+" if v>0 else "−"}{abs(v)}' for k, v in o['e'].items() if k != 'D']
            if 'D' in o['e']:
                parts.append('внешняя зависимость')
            fx_lines = lines(SERIF, 15 * FS, ', '.join(parts), OPT_TEXT_W)
            need = 16 + n_lines * 24 * FS * 1.25 + 6 + fx_lines * 15 * FS * 1.35 + 2
            need_max = max(need_max, need)
    opt_h_avail = (row_avail - BAR_H - 2 * OPT_GAP) / 3
    opts_need = 3 * max(104, need_max) + 2 * OPT_GAP + BAR_H
    # арт-панель: паддинги 14×2, гравюра contain во всю область
    art_inner_w = ART_W - 28
    art_inner_h = row_avail - 28
    art_shown = min(art_inner_w, art_inner_h)   # квадратная гравюра, contain
    total = PAD_TOP + q_h + GAME_GAP + max(opts_need, 0) + PAD_BOT
    print(f'Ширина: арт {ART_W} + gap {ROW_GAP} + варианты {COL_W} = {GAME_W} из {GAME_W}; '
          f'текст варианта {OPT_TEXT_W:.0f}px')
    print(f'Варианты: максимум требуется {need_max:.0f}px (min 104), доступно {opt_h_avail:.0f}px на вариант; '
          f'opts+bar ≥{opts_need:.0f}px из строки {row_avail:.0f}px')
    print(f'Арт-панель: область {art_inner_w:.0f}×{art_inner_h:.0f}, гравюра показана {art_shown:.0f}px '
          f'(contain, без обрезки; было ≤340px)')
    print(f'СУММА: {PAD_TOP} + qband {q_h:.0f} + gap {GAME_GAP} + row {row_avail:.0f} + низ {PAD_BOT} '
          f'= 1080; контент вариантов {total:.0f}px (запас {1080-total:.0f}px)')
    if row_avail <= 0:
        errors.append(f'fs{FS}: qband съел всю строку')
    if need_max > opt_h_avail:
        errors.append(f'fs{FS}: варианту нужно {need_max:.0f}px, доступно {opt_h_avail:.0f}px')
    if opt_h_avail > 210:
        pass  # max-height 210 у .opt — лишнее место уходит в justify-content:center
    if art_shown < 400:
        errors.append(f'fs{FS}: гравюра сжата до {art_shown:.0f}px — не заметна издалека')
    if PAD_TOP < HUD_H + TLINE_H:
        errors.append('контент залезает под HUD+tline')
    # строка .bar: явка + dots(24) + endbtn + подсказка, gap 20×2
    dots_w = 24 * 9 + 23 * 6
    l_w = text_w(SERIF, 15, 'Явка', .14, upper=True) + 14 + text_w(SERIF, 15, '100 / 100') + 14 + dots_w
    end_w = text_w(SERIF, 11.5, 'Завершить голосование', .18, upper=True) + 36 + 2
    r_w = max(text_w(SERIF, 15, 'идёт голосование · раунд 10', .14, upper=True),
              text_w(SERIF, 13, 'проценты — от всех участников', .14))
    bar_need = l_w + end_w + r_w + 2 * 20
    if bar_need > COL_W:
        errors.append(f'fs{FS}: строка .bar переполнена: {bar_need:.0f} > {COL_W}')
    print(f'.bar: явка+dots {l_w:.0f} + endbtn {end_w:.0f} + подсказка {r_w:.0f} + gaps 40 '
          f'= {bar_need:.0f}px из {COL_W}')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: HUD без налезаний; при 1280×720 и fscale=1.0/1.6 qband (вопрос+название+подводка), '
      'арт-панель на всю строку и варианты+bar помещаются в 1080 без обрезания; '
      'гравюра заметно крупнее прежней ниши.')