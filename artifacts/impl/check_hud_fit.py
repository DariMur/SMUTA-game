#!/usr/bin/env python3
"""Расчётная проверка HUD и компоновки игрового экрана (без браузера).

Диапазон ползунка расширен до 0.85..2.2 (T = дефолт ↔ 2.0). Информация о
вопросе (.qscene 26×fs, .qlead 20×fs) растёт БЕЗ потолка, но всегда мельче
вопроса. Вопрос ограничен потолком 110px (clamp 49..58×fs..110): без него
3-строчный вопрос при 2.2 занял бы ~705px и вытеснил арт с вариантами.
Кегли вариантов на верхнем диапазоне clamp'ятся (n≤44, fx≤26, cnt≤52,
pct≤28), список .opts прокручивается (overflow-y:auto, justify:flex-start,
.opt flex:1 0 auto без max-height) — ничего не обрезается. HUD-числа
ограничены min(fscale,1.6) (51.2px), таймер clamp(44,50×fs,64) — HUD 146px
не раздувается. Плашка .artmeta clamp(15,15×fs,22).

Проверяет при stage 1920×1080 (экран 1280×720 → scale≈0.667), fscale=1.0/1.6/2.2:
  1. ширина HUD: brand + stats(4×мин. содержимое) + печать D + hudr + gaps ≤ 1920;
  2. высота HUD: каждый блок ≤ 146px (HUD-множитель min(fs,1.6));
  3. qband: вопрос (≤3 строк при 2.2 — допустимо) + название (1 строка)
     + подводка; qscene < вопроса и qlead < qscene на ВСЕХ fscale;
  4. сумма высот: padding-top(HUD+tline) + qband + gap + gamerow + padding-bot ≤ 1080;
     при fscale≤1.6 варианты+bar помещаются без прокрутки; при 2.0/2.2 —
     прокрутка .opts, каждый вариант целиком доступен (высота = содержимому);
  5. ширина: арт-панель 680 + gap 40 + колонка вариантов ≤ 1812;
     строка .bar не переполняется; .artmeta влезает в плашку.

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


def clamp(lo, v, hi):
    return max(lo, min(hi, v))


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


# ══ 0. КОНТРАКТ ПОЛЗУНКА ══
m = re.search(r'id="fsRange" min="([\d.]+)" max="([\d.]+)" step="([\d.]+)"', HTML)
if not m or (m.group(1), m.group(2), m.group(3)) != ('0.85', '2.2', '0.05'):
    errors.append(f'атрибуты fsRange не 0.85/2.2/0.05: {m.groups() if m else None}')
if 'v <= 2.2' not in HTML or 'Math.min(2.2' not in HTML:
    errors.append('валидация G.fscale не расширена до 2.2')
if '? 1.0 : 2.0' not in HTML:
    errors.append('клавиша T не переключает на 2.0')

# ══ 1. ШИРИНА HUD (fscale=2.2 — худший случай; val capped 1.6) ══
FS = 2.2
HUD_FS = min(FS, 1.6)                        # .stat .val: min(fscale,1.6)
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

val_size = 32 * HUD_FS
worst_lbl = max(text_w(SERIF, 12.5, w, .1, upper=True) for w in ('Народ', 'Знать', 'Войско', 'Казна'))
stat_top_need = 30 + 7 + worst_lbl + 7 + text_w(SERIF, val_size, '100') + 2 + text_w(SERIF, 15, '−14')
stat_st_need = max(text_w(SERIF, 14, w, .12, upper=True) for w in ('критично', 'средне', 'высоко'))
print(f'HUD ширина (fs={FS}, val capped {HUD_FS}): brand {brand_w:.0f} + stats {stats_avail:.0f} '
      f'(по {stat_avail:.0f} на показатель) + печать {dep_w} + hudr {hudr_w:.0f} '
      f'+ gaps {N_GAPS*HUD_GAP} = {HUD_INNER} из {HUD_INNER}')
if stat_avail < stat_top_need:
    errors.append(f'показателю мало ширины: {stat_avail:.0f} < {stat_top_need:.0f}')
if stat_avail < stat_st_need:
    errors.append(f'подпись уровня не влезает: {stat_avail:.0f} < {stat_st_need:.0f}')

# ══ 2. ВЫСОТА HUD (146px) ══
HUD_H = 146
stat_h = max(30, val_size * 1.1) + 6 + 9 + 4 + 14 * 1.2
timer_size = clamp(44, 50 * FS, 64)          # .timer clamp — потолок 64
tbox_h = 108 + 2 + 9 * 1.2
ppl_h = 34 * 1.2 + 10 * 1.2
btn_h = 10.5 * 1.2 + 16 + 2
ctrl_h = (9 * 1.2 + 2 + 22) + 7 + btn_h
print(f'HUD высота {HUD_H}: stat при fs={FS} (val {val_size:.1f}px) ≈{stat_h:.0f}, '
      f'таймер {timer_size:.0f}px в кольце ≈{tbox_h:.0f}, участники ≈{ppl_h:.0f}, .ctrl ≈{ctrl_h:.0f}')
for name, h in (('stat', stat_h), ('tbox', tbox_h), ('ppl', ppl_h), ('ctrl', ctrl_h)):
    if h > HUD_H:
        errors.append(f'{name} выше HUD: {h:.0f} > {HUD_H}')
if timer_size > 108:
    errors.append(f'таймер {timer_size:.0f}px шире кольца 108px')

# ══ 3–5. ИГРОВОЙ ЭКРАН при fscale=1.0, 1.6 и 2.2 ══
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
OPT_MIN = 104                                # .opt min-height (max-height убран)
NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}

if ART_W + ROW_GAP + COL_W > GAME_W:
    errors.append('арт-панель + варианты шире игрового поля')

for FS in (1.0, 1.6, 2.2):
    print(f'\n── fscale={FS} ──')
    Q_SIZE = clamp(49, 58 * FS, 110)         # .qband h3 clamp(49, 58×fs, 110)
    SC_SIZE = 26 * FS                        # .qscene — без потолка
    LEAD_SIZE = 20 * FS                      # .qlead — без потолка (clamp снят)
    QK_SIZE = clamp(13, 13 * FS, 16)         # .qk clamp(13, 13×fs, 16)
    N_SIZE = clamp(20, 24 * FS, 44)          # .opt .n clamp
    FX_SIZE = clamp(13, 15 * FS, 26)         # .opt .fx clamp
    META_SIZE = clamp(15, 15 * FS, 22)       # .artmeta clamp
    # пропорции: информация о вопросе всегда мельче вопроса
    if not (SC_SIZE < Q_SIZE and LEAD_SIZE < SC_SIZE):
        errors.append(f'fs{FS}: нарушена иерархия вопрос {Q_SIZE:.0f} > название {SC_SIZE:.0f} > подводка {LEAD_SIZE:.0f}')
    worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q'], .015))
    q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W, .015)
    # qband: padding 14+16, border 2, qk, h3 mt6, qscene mt8 lh1.2, qlead mt6 lh1.4
    q_h = 14 + 16 + QK_SIZE * 1.2 + 6 + q_lines * Q_SIZE * 1.14 + 8 + SC_SIZE * 1.2 + 6 + LEAD_SIZE * 1.4 + 2
    q_h_worst = q_h
    for c in STORY:
        ln = lines(BOLD, Q_SIZE, c['q'], Q_W, .015)
        if ln > 3:
            errors.append(f'fs{FS}: вопрос сцены {c["round"]}: {ln} строк (>3)')
        sl = lines(BOLDS, SC_SIZE, c['scene'], Q_W, .1, upper=True)
        if sl > 1:
            errors.append(f'fs{FS}: название сцены {c["round"]}: {sl} строк в qband')
        ll = lines(SERIF, LEAD_SIZE, c['lead'], Q_W)
        h_c = 14 + 16 + QK_SIZE * 1.2 + 6 + ln * Q_SIZE * 1.14 + 8 + SC_SIZE * 1.2 + 6 + ll * LEAD_SIZE * 1.4 + 2
        q_h_worst = max(q_h_worst, h_c)
    q_h = q_h_worst
    print(f'qband: вопрос «{worst_q["q"]}» {q_lines} строк ({Q_SIZE:.0f}px) + название {SC_SIZE:.1f}px '
          f'+ подводка {LEAD_SIZE:.1f}px → худший блок {q_h:.0f}px')

    row_avail = 1080 - PAD_TOP - q_h - GAME_GAP - PAD_BOT
    # варианты: 3×max(min 104, содержимое) + 2 gap + bar; .opt flex:1 0 auto
    need_max = 0
    opts_need_worst = 0
    for c in STORY:
        s = 0
        for o in c['opts']:
            n_lines = lines(SERIF, N_SIZE, o['n'], OPT_TEXT_W)
            parts = [f'{NAMES[k]} {"+" if v>0 else "−"}{abs(v)}' for k, v in o['e'].items() if k != 'D']
            if 'D' in o['e']:
                parts.append('внешняя зависимость')
            fx_lines = lines(SERIF, FX_SIZE, ', '.join(parts), OPT_TEXT_W)
            need = 16 + n_lines * N_SIZE * 1.25 + 6 + fx_lines * FX_SIZE * 1.35 + 2
            need_max = max(need_max, need)
            s += max(OPT_MIN, need)
        opts_need_worst = max(opts_need_worst, s + 2 * OPT_GAP)
    opts_area = row_avail - BAR_H
    opt_h_avail = (opts_area - 2 * OPT_GAP) / 3
    scroll = opts_need_worst > opts_area
    # арт-панель: паддинги 14×2, гравюра contain во всю область
    art_inner_w = ART_W - 28
    art_inner_h = row_avail - 28
    art_shown = min(art_inner_w, art_inner_h)   # квадратная гравюра, contain
    total = PAD_TOP + q_h + GAME_GAP + row_avail + PAD_BOT
    print(f'Ширина: арт {ART_W} + gap {ROW_GAP} + варианты {COL_W} = {GAME_W} из {GAME_W}; '
          f'текст варианта {OPT_TEXT_W:.0f}px')
    print(f'Варианты: n {N_SIZE:.1f}px / fx {FX_SIZE:.1f}px, максимум требуется {need_max:.0f}px '
          f'(min {OPT_MIN}), сумма худшей сцены {opts_need_worst:.0f}px, область {opts_area:.0f}px '
          f'({opt_h_avail:.0f}px на вариант) — '
          f'{"ПРОКРУТКА .opts (все варианты целиком доступны)" if scroll else "помещаются без прокрутки"}')
    print(f'Арт-панель: область {art_inner_w:.0f}×{art_inner_h:.0f}, гравюра показана {art_shown:.0f}px '
          f'(contain, без обрезки)')
    print(f'СУММА: {PAD_TOP} + qband {q_h:.0f} + gap {GAME_GAP} + row {row_avail:.0f} + низ {PAD_BOT} '
          f'= {total:.0f} ≤ 1080')
    if row_avail <= 0:
        errors.append(f'fs{FS}: qband съел всю строку')
    if total > 1080:
        errors.append(f'fs{FS}: сумма высот {total:.0f} > 1080')
    if FS <= 1.6:
        # на прежнем диапазоне прокрутки быть не должно (поведение не регрессировало)
        if scroll:
            errors.append(f'fs{FS}: варианты требуют прокрутки на прежнем диапазоне')
        if need_max > opt_h_avail:
            errors.append(f'fs{FS}: варианту нужно {need_max:.0f}px, доступно {opt_h_avail:.0f}px')
        if art_shown < 380:
            errors.append(f'fs{FS}: гравюра сжата до {art_shown:.0f}px — не заметна издалека')
    else:
        # верхний диапазон: прокрутка допустима, но каждый вариант должен быть
        # целиком доступен (высота по содержимому) и область — не нулевая
        if opts_area < OPT_MIN:
            errors.append(f'fs{FS}: область вариантов {opts_area:.0f}px меньше минимальной карточки {OPT_MIN}')
        if not scroll:
            errors.append(f'fs{FS}: ожидалась прокрутка .opts (проверить модель)')
        if need_max < 120:
            errors.append(f'fs{FS}: вариант подозрительно мал ({need_max:.0f}px) — текст unreadable?')
        if art_shown < 100:
            errors.append(f'fs{FS}: гравюра {art_shown:.0f}px — панель фактически исчезла')
    if PAD_TOP < HUD_H + TLINE_H:
        errors.append('контент залезает под HUD+tline')
    # плашка .artmeta поверх картинки
    meta_need = (text_w(SERIF, META_SIZE, 'Раунд 10', .22, upper=True)
                 + text_w(SERIF, META_SIZE, 'Сцена 10/10 · Акт II', .16) + 16 + 36 + 2)
    if meta_need > art_inner_w:
        errors.append(f'fs{FS}: .artmeta {meta_need:.0f}px шире панели {art_inner_w}')
    print(f'.artmeta: {meta_need:.0f}px из {art_inner_w} (кегль {META_SIZE:.1f}px)')
    # строка .bar: явка + dots(24) + endbtn + подсказка, gap 20×2 (фикс. кегли)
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

# иерархия кеглей на всей сетке ползунка (шаг 0.05)
fs = 0.85
while fs <= 2.2001:
    q = clamp(49, 58 * fs, 110)
    sc = 26 * fs
    le = 20 * fs
    if not (sc < q and le < sc):
        errors.append(f'fs{fs:.2f}: иерархия нарушена (q {q:.1f}, scene {sc:.1f}, lead {le:.1f})')
    fs += 0.05
print('\nИерархия вопрос > название > подводка проверена на всей сетке 0.85..2.2 (шаг 0.05)')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: ползунок 0.85..2.2 (T→2.0); HUD без налезаний (val capped min(fs,1.6), '
      'таймер ≤64px в кольце 108); при 1280×720 и fscale=1.0/1.6 qband+арт+варианты+bar '
      'помещаются в 1080 без прокрутки; при 2.2 вопрос ≤3 строк (потолок 110px), '
      'название/подводка растут без потолка и мельче вопроса, варианты читаемы '
      '(n 44px/fx 26px) и целиком доступны через прокрутку .opts; .artmeta и .bar не переполнены.')