#!/usr/bin/env python3
"""Расчётная проверка перестроенного HUD и ужато .opt (без браузера).

Проверяет при stage 1920×1080 (экран 1280×720 → scale≈0.667) и fscale=1.6:
  1. ширина HUD: brand + stats(4×мин. содержимое) + печать D + hudr + gaps ≤ 1920;
  2. высота HUD: каждый блок (stat при fscale 1.6, кольцо 108+подпись,
     счётчик участников, двухэтажная группа .ctrl) ≤ 146px;
  3. сумма высот HUD + tline + зазор + qband + gamerow(карточка/варианты+bar)
     + нижний padding ≤ 1080 при fscale=1.6 — самый длинный вариант 10 сцен
     не обрезается, иллюстрация не сжата;
  4. .opt: ширина текста варианта после сжатия padding/gap (16/12/44).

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

FS = 1.6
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


# ══ 1. ШИРИНА HUD ══
# .hud padding 0 28, gap 18; дети: brand | stats(flex:1) | depstamp(on) | hudr
HUD_INNER = 1920 - 56
HUD_GAP = 18
N_GAPS = 3                                   # печать D включена — худший случай
brand_w = max(text_w(SERIF, 22, 'СМУТА', .22),
              text_w(SERIF, 10, 'Акт II · сцена 10/10', .14, upper=True))
dep_w = 130                                  # max-width печати
# hudr = ppl + tbox + ctrl, gap 18×2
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

# минимальное содержимое .top при fscale=1.6: иконка 30 + lbl + val(100) + d(−14)
val_size = 32 * FS
worst_lbl = max(text_w(SERIF, 12.5, w, .1, upper=True) for w in ('Народ', 'Знать', 'Войско', 'Казна'))
stat_top_need = 30 + 7 + worst_lbl + 7 + text_w(SERIF, val_size, '100') + 2 + text_w(SERIF, 15, '−14')
stat_st_need = max(text_w(SERIF, 14, w, .12, upper=True) for w in ('критично', 'средне', 'высоко'))
print(f'HUD ширина: brand {brand_w:.0f} + stats {stats_avail:.0f} (по {stat_avail:.0f} на показатель) '
      f'+ печать {dep_w} + hudr {hudr_w:.0f} + gaps {N_GAPS*HUD_GAP} = {HUD_INNER} из {HUD_INNER}')
print(f'  hudr: участники {ppl_w:.0f} + таймер {tbox_w} + служебная группа {ctrl_w:.0f}; '
      f'.top показателя требует ≥{stat_top_need:.0f}px, подпись уровня ≥{stat_st_need:.0f}px')
if stat_avail < stat_top_need:
    errors.append(f'показателю мало ширины: {stat_avail:.0f} < {stat_top_need:.0f}')
if stat_avail < stat_st_need:
    errors.append(f'подпись уровня не влезает: {stat_avail:.0f} < {stat_st_need:.0f}')

# ══ 2. ВЫСОТА HUD (146px, вертикальных паддингов нет) ══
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

# ══ 3. СУММА ВЫСОТ ИГРОВОГО ЭКРАНА при fscale=1.6 ══
TLINE_H = 16
PAD_TOP = 172                                # s-game padding-top (HUD+tline+зазор 10)
PAD_BOT = 32
GAME_GAP = 18
GAME_W = 1920 - 108
Q_W = GAME_W - 88 - 2 - 6
Q_SIZE = 58 * FS
worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q'], .015))
q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W, .015)
q_h = 16 + 16 + 6 + q_lines * Q_SIZE * 1.14 + 20 + 2
for c in STORY:
    ln = lines(BOLD, Q_SIZE, c['q'], Q_W, .015)
    if ln > 2:
        errors.append(f'вопрос сцены {c["round"]}: {ln} строк при 1.6')

COL_W = GAME_W - 620 - 40
OPT_TEXT_W = COL_W - 32 - 12 - 44 - 12 - 86 - 2   # padding 16×2, gap 12×2, k 44, pv 86, border 2
BAR_H = 52 + 12 + 12
OPT_GAP = 14
NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}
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
opts_need = 3 * max(104, need_max) + 2 * OPT_GAP
row_opts_need = opts_need + BAR_H

# карточка: паддинги 26+32, chp-top ≈26, ниша арта ≥120 (img min 96 + padding 24), who+quote
CHP_W = 620 - 76 - 2
worst_lead = max(STORY, key=lambda c: len(c['lead']))
lead_lines = lines(SERIF, 19 * FS, worst_lead['lead'], CHP_W)
worst_scene = max(STORY, key=lambda c: text_w(BOLDS, 23 * FS, c['scene'], .12, upper=True))
scene_lines = lines(BOLDS, 23 * FS, worst_scene['scene'], CHP_W, .12, upper=True)
who_h = 14 + scene_lines * 23 * FS * 1.2 + 1     # +1 border-top .who
quote_h = 12 + lead_lines * 19 * FS * 1.42
row_chp_need = 26 + 32 + 26 + 120 + who_h + quote_h
row_need = max(row_opts_need, row_chp_need)

total = PAD_TOP + q_h + GAME_GAP + row_need + PAD_BOT
print(f'Вопрос: «{worst_q["q"]}» — {q_lines} строк, qband {q_h:.0f}px')
print(f'Варианты (padding 8/16, gap 12, k 44): ширина текста {OPT_TEXT_W:.0f}px, '
      f'максимум варианта {need_max:.0f}px (min-height 104), opts+bar ≥{row_opts_need:.0f}px')
print(f'Карточка: needs ≥{row_chp_need:.0f}px (подводка {lead_lines} строк)')
print(f'СУММА: HUD {HUD_H} + tline {TLINE_H} ⊂ padding-top {PAD_TOP}; '
      f'{PAD_TOP} + qband {q_h:.0f} + gap {GAME_GAP} + row {row_need:.0f} + низ {PAD_BOT} '
      f'= {total:.0f}px из 1080 (запас {1080-total:.0f}px)')
if total > 1080:
    errors.append(f'игровой экран не помещается при 1.6: {total:.0f} > 1080')
if PAD_TOP < HUD_H + TLINE_H:
    errors.append('контент залезает под HUD+tline')
# фактическая высота варианта при равномерном распределении
row_avail = 1080 - PAD_TOP - q_h - GAME_GAP - PAD_BOT
opt_h_avail = (row_avail - BAR_H - 2 * OPT_GAP) / 3
if need_max > opt_h_avail:
    errors.append(f'варианту нужно {need_max:.0f}px, доступно {opt_h_avail:.0f}px')
print(f'Проверка распределения: вариант получает {opt_h_avail:.0f}px, требует ≤{need_max:.0f}px')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: HUD перестроен без налезаний (ширина и высота), при 1280×720 и fscale=1.6 '
      'HUD+tline+qband+карточка/варианты+bar помещаются в 1080 без обрезания.')