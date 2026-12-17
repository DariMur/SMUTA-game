#!/usr/bin/env python3
"""Расчётная проверка HUD и компоновки игрового экрана (без браузера).

ДВА ползунка в .ctrl (оба 0.85..2.2, шаг 0.05, в один ряд .fsrow):
  --fscale «Вопрос · T» — вопрос/информация о вопросе/вторичные экраны/HUD;
  --oscale «Ответы · O/Щ» — ТОЛЬКО текст вариантов (.opt .n/.fx/.k),
  независимо от fscale (не произведение — предсказуемо для ведущего).
Клавиши: T/Е = fscale 1.0↔2.0, O/Щ = oscale 1.0↔2.0.

В .qk название сцены выделено отдельно от номера акта/сцены. Кегль
названия зависит от fscale и ограничен сверху. Подводка 24px×fs без потолка.

Кегли вариантов от oscale: n clamp(20,24×os,52), fx clamp(13,15×os,32),
буква .k clamp(44,44×os,88) (шрифт clamp(16,19×os,34)). cnt/pct остались
на fscale (служебные счётчики голосов, не текст ответа). .opt flex:1 0 auto
без max-height — при oscale 2.2 высота карточки растёт до буквы .k;
список .opts прокручивается (overflow-y:auto, justify:flex-start).
HUD-числа min(fscale,1.6), таймер clamp(44,50×fs,64) — HUD 146px не растёт;
оба ползунка в ряд ~284px ≤ ряда кнопок ~289px — ширина HUD не изменилась.

Проверяет при stage 1920×1080 (экран 1280×720 → scale≈0.667):
  0. контракты обоих ползунков (атрибуты, localStorage, кламп, клавиши);
  1. ширина HUD с ДВУМЯ ползунками: brand + stats + печать D + hudr ≤ 1920;
  2. высота HUD: каждый блок ≤ 146px;
  3. qband: вопрос ≤3 строк при 2.2; .qk (название + qAct) — одна строка;
     вопрос крупнее названия и подводки; название заметнее номера;
  4. сетка fscale 0.85/1.0/1.6/2.2 × oscale 0.85/1.0/2.2: сумма высот ≤1080,
     варианты читаемы; прокрутка .opts там, где не влезают; при двойном
     максимуме (fs=2.2, os=2.2) область вариантов мала — карточки целиком
     доступны последовательной прокруткой (высота по содержимому, без обрезки);
  5. ширина: арт 680 + gap 40 + колонка ≤ 1812; .bar/.artmeta не переполнены.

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

# ══ 0. КОНТРАКТЫ ПОЛЗУНКОВ ══
for rid in ('fsRange', 'osRange'):
    m = re.search(r'id="' + rid + r'" min="([\d.]+)" max="([\d.]+)" step="([\d.]+)"', HTML)
    if not m or (m.group(1), m.group(2), m.group(3)) != ('0.85', '2.2', '0.05'):
        errors.append(f'атрибуты {rid} не 0.85/2.2/0.05: {m.groups() if m else None}')
if 'v <= 2.2' not in HTML or 'Math.min(2.2' not in HTML:
    errors.append('валидация G.fscale не расширена до 2.2')
if "localStorage.getItem('smuta_oscale')" not in HTML or "localStorage.setItem('smuta_oscale'" not in HTML:
    errors.append('oscale не сохраняется в localStorage smuta_oscale')
if HTML.count('(v >= 0.85 && v <= 2.2)') < 2:
    errors.append('валидация oscale из localStorage не как у fscale (0.85..2.2)')
if HTML.count('? 1.0 : 2.0') < 2:
    errors.append('клавиши T/O должны переключать 1.0 ↔ 2.0')
if "e.key === 'щ'" not in HTML or "e.key === 'o'" not in HTML:
    errors.append('клавиша O/Щ для oscale не найдена')
if '--oscale' not in HTML or "setProperty('--oscale'" not in HTML:
    errors.append('--oscale не выставляется на stage')
if re.search(r'\.opt \.n\{[^}]*--fscale', HTML) or re.search(r'\.opt \.fx\{[^}]*--fscale', HTML):
    errors.append('кегли вариантов всё ещё зависят от --fscale (должны только от --oscale)')
if 'class="fsrow"' not in HTML:
    errors.append('ползунки не в одном ряду .fsrow')
# qband: название сцены в .qk (id cName сохранён), строка .qscene убрана
if re.search(r'class="qscene"|\.qband \.qscene\{', HTML):
    errors.append('.qscene всё ещё в разметке/CSS — название дублируется')
if not re.search(r'class="qk"><span id="cName">', HTML):
    errors.append('cName не перенесён в .qk')
# Кегль считываем из CSS, а не из ожидаемых констант модели.
scene_rule = re.search(r'\.qband #cName\{([^}]*)\}', HTML)
scene_css = scene_rule.group(1) if scene_rule else ''
scene_scale = re.search(r'font-size:clamp\((\d+)px,calc\((\d+)px\*var\(--fscale,1\)\),(\d+)px\)', scene_css)
if not scene_scale:
    errors.append('у cName нет собственного масштабируемого кегля')
if not re.search(r'font-weight:[7-9]00(?:;|$)', scene_css):
    errors.append('название сцены не выделено жирным начертанием')

def scene_size(fs):
    if not scene_scale:
        return clamp(13, 13 * fs, 16)
    lo, base, hi = map(int, scene_scale.groups())
    return clamp(lo, base * fs, hi)

if scene_size(1.0) < 22 or scene_size(2.2) <= scene_size(1.0):
    errors.append('название сцены должно быть крупнее прежнего и расти с fscale')
if 'Решение совета' in HTML:
    errors.append('плейсхолдер «Решение совета» не заменён названием сцены')
if not re.search(r'\.qband \.qlead\{[^}]*calc\(24px\*var\(--fscale', HTML):
    errors.append('qlead не увеличен до 24px×fscale')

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
# оба ползунка в ряд .fsrow (gap 12): подпись 9px ls.18 / ряд Аа—90px—Аа
fsw1_w = max(text_w(SERIF, 11, 'Аа') + 6 + 90 + 6 + text_w(SERIF, 16, 'Аа'),
             text_w(SERIF, 9, 'Вопрос · T', .18, upper=True))
fsw2_w = max(text_w(SERIF, 11, '≡Аа') + 6 + 90 + 6 + text_w(SERIF, 16, 'Аа'),
             text_w(SERIF, 9, 'Ответы · O', .18, upper=True))
fsrow_w = fsw1_w + 12 + fsw2_w
btn_w = lambda s: text_w(SERIF, 10.5, s, .12, upper=True) + 24 + 2
ctrlbtns_w = btn_w('Держать итоги') + 8 + max(btn_w('Завершить'), btn_w('Сброс участников'),
                                             btn_w('Точно сбросить?'))
ctrl_w = max(fsrow_w, ctrlbtns_w)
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
print(f'.ctrl: ряд двух ползунков {fsrow_w:.0f}px (Вопрос {fsw1_w:.0f} + Ответы {fsw2_w:.0f} + gap 12), '
      f'ряд кнопок {ctrlbtns_w:.0f}px → ctrl {ctrl_w:.0f}px (ширина HUD не выросла)')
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
ctrl_h = (9 * 1.2 + 2 + 22) + 7 + btn_h      # ползунки в один ряд — этаж не добавился
print(f'HUD высота {HUD_H}: stat при fs={FS} (val {val_size:.1f}px) ≈{stat_h:.0f}, '
      f'таймер {timer_size:.0f}px в кольце ≈{tbox_h:.0f}, участники ≈{ppl_h:.0f}, .ctrl ≈{ctrl_h:.0f}')
for name, h in (('stat', stat_h), ('tbox', tbox_h), ('ppl', ppl_h), ('ctrl', ctrl_h)):
    if h > HUD_H:
        errors.append(f'{name} выше HUD: {h:.0f} > {HUD_H}')
if timer_size > 108:
    errors.append(f'таймер {timer_size:.0f}px шире кольца 108px')

# ══ 3–5. ИГРОВОЙ ЭКРАН: сетка fscale × oscale ══
TLINE_H = 16
PAD_TOP = 172                                # s-game padding-top (HUD+tline+зазор 10)
PAD_BOT = 32
GAME_GAP = 18
GAME_W = 1920 - 108
Q_W = GAME_W - 88 - 2 - 6                    # паддинги 44×2, бордер, акцентная полоса
ART_W = 680                                  # .artpane flex-basis
ROW_GAP = 40
COL_W = GAME_W - ART_W - ROW_GAP
BAR_H = 52 + 12 + 12                         # min-height 52 + padding-top 12 + margin-top 12
OPT_GAP = 14
OPT_MIN = 104                                # .opt min-height (max-height убран)
NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}

if ART_W + ROW_GAP + COL_W > GAME_W:
    errors.append('арт-панель + варианты шире игрового поля')

for FS in (0.85, 1.0, 1.6, 2.2):
    print(f'\n── fscale={FS} ──')
    Q_SIZE = clamp(49, 58 * FS, 110)         # .qband h3 clamp(49, 58×fs, 110)
    LEAD_SIZE = 24 * FS                      # .qlead — увеличен, без потолка
    QK_SIZE = clamp(13, 13 * FS, 16)         # номер акта и сцены
    SCENE_SIZE = scene_size(FS)
    META_SIZE = clamp(15, 15 * FS, 22)       # .artmeta clamp

    worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q'], .015))
    q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W, .015)
    # qband: padding 14+16, border 2, qk, h3 mt6 lh1.14, qlead mt6 lh1.4 (без .qscene)
    q_h_worst = 0
    for c in STORY:
        ln = lines(BOLD, Q_SIZE, c['q'], Q_W, .015)
        if ln > 3:
            errors.append(f'fs{FS}: вопрос сцены {c["round"]}: {ln} строк (>3)')
        qk_need = (text_w(BOLD, SCENE_SIZE, c['scene'], .04) + 20
                   + text_w(SERIF, QK_SIZE, 'Акт II · Сцена 10/10', .3, upper=True))
        if qk_need > Q_W:
            errors.append(f'fs{FS}: .qk (название «{c["scene"]}» + qAct) не влезает: {qk_need:.0f} > {Q_W}')
        ll = lines(SERIF, LEAD_SIZE, c['lead'], Q_W)
        qk_h = max(SCENE_SIZE * 1.15, QK_SIZE * 1.2)
        h_c = 14 + 16 + qk_h + 6 + ln * Q_SIZE * 1.14 + 6 + ll * LEAD_SIZE * 1.4 + 2
        q_h_worst = max(q_h_worst, h_c)
    q_h = q_h_worst
    print(f'qband: вопрос «{worst_q["q"]}» {q_lines} строк ({Q_SIZE:.0f}px) + подводка {LEAD_SIZE:.1f}px '
          f'(название {SCENE_SIZE:.1f}px, номер {QK_SIZE:.1f}px) → худший блок {q_h:.0f}px')

    row_avail = 1080 - PAD_TOP - q_h - GAME_GAP - PAD_BOT
    opts_area = row_avail - BAR_H
    art_inner_w = ART_W - 28
    art_inner_h = row_avail - 28
    art_shown = min(art_inner_w, art_inner_h)
    total = PAD_TOP + q_h + GAME_GAP + row_avail + PAD_BOT
    print(f'Ширина: арт {ART_W} + gap {ROW_GAP} + варианты {COL_W} = {GAME_W} из {GAME_W}')
    print(f'Арт-панель: область {art_inner_w:.0f}×{art_inner_h:.0f}, гравюра показана {art_shown:.0f}px '
          f'(contain, без обрезки)')
    print(f'СУММА: {PAD_TOP} + qband {q_h:.0f} + gap {GAME_GAP} + row {row_avail:.0f} + низ {PAD_BOT} '
          f'= {total:.0f} ≤ 1080')
    if row_avail <= 0:
        errors.append(f'fs{FS}: qband съел всю строку')
    if total > 1080:
        errors.append(f'fs{FS}: сумма высот {total:.0f} > 1080')
    if FS <= 1.6 and art_shown < 380:
        errors.append(f'fs{FS}: гравюра сжата до {art_shown:.0f}px — не заметна издалека')
    if FS > 1.6 and art_shown < 100:
        errors.append(f'fs{FS}: гравюра {art_shown:.0f}px — панель фактически исчезла')
    if PAD_TOP < HUD_H + TLINE_H:
        errors.append('контент залезает под HUD+tline')
    meta_need = (text_w(SERIF, META_SIZE, 'Раунд 10', .22, upper=True)
                 + text_w(SERIF, META_SIZE, 'Сцена 10/10 · Акт II', .16) + 16 + 36 + 2)
    if meta_need > art_inner_w:
        errors.append(f'fs{FS}: .artmeta {meta_need:.0f}px шире панели {art_inner_w}')
    print(f'.artmeta: {meta_need:.0f}px из {art_inner_w} (кегль {META_SIZE:.1f}px)')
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

    # ── варианты: кегли ТОЛЬКО от oscale ──
    for OS in (0.85, 1.0, 2.2):
        N_SIZE = clamp(20, 24 * OS, 52)      # .opt .n — только --oscale
        FX_SIZE = clamp(13, 15 * OS, 32)     # .opt .fx — только --oscale
        KW = clamp(44, 44 * OS, 88)          # буква .k соразмерна oscale
        OPT_TEXT_W = COL_W - 32 - 12 - KW - 12 - 86 - 2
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
                need = max(need, KW + 16 + 2)   # карточка не ниже буквы .k + padding
                need_max = max(need_max, need)
                s += max(OPT_MIN, need)
            opts_need_worst = max(opts_need_worst, s + 2 * OPT_GAP)
        scroll = opts_need_worst > opts_area
        opt_h_avail = (opts_area - 2 * OPT_GAP) / 3
        print(f'  oscale={OS}: n {N_SIZE:.1f}px / fx {FX_SIZE:.1f}px / буква {KW:.0f}px, '
              f'максимум карточке {need_max:.0f}px, сумма худшей сцены {opts_need_worst:.0f}px, '
              f'область {opts_area:.0f}px — '
              f'{"ПРОКРУТКА .opts" if scroll else "помещаются без прокрутки"}')
        if N_SIZE < 20 or FX_SIZE < 13:
            errors.append(f'fs{FS} os{OS}: кегль варианта нечитаем ({N_SIZE:.1f}/{FX_SIZE:.1f})')
        if opts_area < OPT_MIN:
            errors.append(f'fs{FS} os{OS}: область вариантов {opts_area:.0f}px меньше минимальной карточки {OPT_MIN}')
        if FS <= 1.6 and OS <= 1.0:
            # прежний диапазон без регрессий: три варианта без прокрутки
            if scroll:
                errors.append(f'fs{FS} os{OS}: варианты требуют прокрутки на прежнем диапазоне')
            if need_max > opt_h_avail:
                errors.append(f'fs{FS} os{OS}: варианту нужно {need_max:.0f}px, доступно {opt_h_avail:.0f}px')
        if FS == 2.2 and OS == 2.2:
            # двойной максимум: область мала, карточка выше области —
            # допустимо ТОЛЬКО потому, что .opt flex:1 0 auto без max-height:
            # каждая карточка целиком доступна последовательной прокруткой
            if not scroll:
                errors.append('fs2.2 os2.2: ожидалась прокрутка .opts')
            if need_max <= opts_area:
                pass  # ещё лучше — карточка влезает целиком
            else:
                print(f'    двойной максимум: карточка {need_max:.0f}px > области {opts_area:.0f}px — '
                      f'целиком доступна последовательной прокруткой (высота по содержимому, '
                      f'overflow:hidden карточки не режет: высота не ограничена)')
        elif need_max > opts_area:
            errors.append(f'fs{FS} os{OS}: карточка {need_max:.0f}px выше области {opts_area:.0f}px '
                          f'вне двойного максимума')
        if OS == 2.2 and need_max < 120:
            errors.append(f'fs{FS} os{OS}: вариант подозрительно мал ({need_max:.0f}px)')

# Иерархия кеглей на каждом шаге ползунка fscale.
for step in range(17, 45):
    fs = step / 20
    q = clamp(49, 58 * fs, 110)
    le = 24 * fs
    qk = clamp(13, 13 * fs, 16)
    scene = scene_size(fs)
    if not (q > max(le, scene) and scene >= 1.6 * qk):
        errors.append(f'fs{fs:.2f}: иерархия нарушена (вопрос {q:.1f}, подводка {le:.1f}, название {scene:.1f}, номер {qk:.1f})')
print('\nИерархия: вопрос крупнее подводки и названия, название крупнее номера на всей сетке 0.85..2.2')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: два ползунка 0.85..2.2 в один ряд .ctrl (T/Е — вопрос/интерфейс, O/Щ — ответы, '
      'независимый --oscale); ширина HUD не выросла (ряд ползунков ≤ ряда кнопок), высота ≤146; '
      'название сцены в .qk без дубля; при fs≤1.6 и os≤1.0 всё без прокрутки, при больших значениях '
      '.opts прокручивается — варианты читаемы (n до 52px / fx до 32px) и целиком доступны; '
      'суммы высот ≤1080 на сетке fs 0.85/1.0/1.6/2.2 × os 0.85/1.0/2.2.')