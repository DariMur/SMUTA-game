#!/usr/bin/env python3
"""Расчётная проверка: при 1280×720 и максимальном ползунке (--fscale=1.6)
текст самой длинной сцены не обрезается (сценарий на 10 раундов). Stage всегда 1920×1080 (scale≈0.667),
поэтому считаем в координатах stage. Метрика текста — реальный шрифт с засечками
(DejaVu Serif Bold для вопроса, Liberation Serif для текстов — консервативная
замена Palatino/Georgia: DejaVu шире). Перенос по словам, как в браузере.
Запуск: python3 -B artifacts/impl/check_fit10.py
"""
import re
import sys
from pathlib import Path
from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'smuta.html').read_text(encoding='utf-8')
import json
STORY = json.loads(re.search(r'const STORY = (\[.*?\n\]);', HTML, re.S).group(1))

BOLD = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', 1000)
SERIF = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf', 1000)
BOLDS = ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf', 1000)


def text_w(font, size, s):
    return font.getlength(s) / 1000 * size


def lines(font, size, s, width):
    n, cur = 1, ''
    for word in s.split():
        trial = (cur + ' ' + word).strip()
        if text_w(font, size, trial) <= width:
            cur = trial
        else:
            if cur:
                n += 1
            cur = word
            assert text_w(font, size, word) <= width, f'слово шире блока: {word}'
    return n


FS = 1.6
errors = []

# ── геометрия stage 1920×1080 ──
# s-game: padding 172 сверху (HUD 146 + tline 16 + зазор 10) / 32 снизу / 54 по бокам, gap 18
GAME_W = 1920 - 108
GAME_H = 1080 - 172 - 32
# qband: padding 16+20, qk 13px*1.2≈16, h3 margin-top 6
Q_W = GAME_W - 88 - 2 - 6          # паддинги 44×2, бордер, акцентная полоса
Q_SIZE = 58 * FS
Q_LH = 1.14
# самая длинная строка вопроса
worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q']))
q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W)
q_h = 16 + 16 + 6 + q_lines * Q_SIZE * Q_LH + 20 + 2
print(f'Вопрос (fscale=1.6): "{worst_q["q"]}" — {q_lines} строк(и), '
      f'ширина текста {text_w(BOLD, Q_SIZE, worst_q["q"]):.0f}px из {Q_W}px, блок {q_h:.0f}px')
for c in STORY:
    ln = lines(BOLD, Q_SIZE, c['q'], Q_W)
    if ln > 2:
        errors.append(f'вопрос сцены {c["round"]} занимает {ln} строк при 1.6')

ROW_H = GAME_H - q_h - 18
# chp: padding 26+32, top ~18+8, who b 23*1.6, quote 19*1.6 lh1.42, отступы
CHP_W = 620 - 76 - 2
worst_lead = max(STORY, key=lambda c: len(c['lead']))
lead_lines = lines(SERIF, 19 * FS, worst_lead['lead'], CHP_W)
worst_scene = max(STORY, key=lambda c: text_w(BOLDS, 23 * FS, c['scene'].upper()))
scene_lines = lines(BOLDS, 23 * FS, worst_scene['scene'].upper(), CHP_W)
who_h = 14 + scene_lines * 23 * FS * 1.2
quote_h = 12 + lead_lines * 19 * FS * 1.42
art_avail = ROW_H - 26 - 32 - 26 - who_h - quote_h
# webp-гравюра: квадрат aspect-ratio 1/1, height 100% ниши (max 340, min 96),
# object-fit contain — вписывается целиком, без обрезки фигур у краёв.
art_box_h = max(96, art_avail - 24)
art_shown = min(340, art_box_h)
print(f'Карточка: подводка сцены {worst_lead["round"]} — {lead_lines} строк ({quote_h:.0f}px), '
      f'название {scene_lines} строк; ниша {art_avail:.0f}px, webp показан {art_shown:.0f}px '
      f'(contain, без обрезки; было img 250px)')
if art_avail < 120:
    errors.append(f'иллюстрация сжата до {art_avail-24:.0f}px — карточка переполнена')
if lead_lines * 19 * FS * 1.42 > ROW_H * 0.45:
    errors.append('подводка занимает слишком много карточки')

# col: opts + bar(52+12+12) ; opt padding 8×2/16×2, gap 12, k 44, n 24*1.6 lh1.25, fx 15*1.6 lh1.35 +6
COL_W = GAME_W - 620 - 40
OPT_TEXT_W = COL_W - 32 - 12 - 44 - 12 - 86 - 2
BAR_H = 52 + 12 + 12
OPTS_H = ROW_H - BAR_H
GAP = 14
opt_h_avail = (OPTS_H - 2 * GAP) / 3
need_max = 0
for c in STORY:
    for o in c['opts']:
        n_lines = lines(SERIF, 24 * FS, o['n'], OPT_TEXT_W)
        # эффекты: считаем строку «Народ +10, Знать +8, Казна −12, ...»保守 как текст
        NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}
        parts = [f'{NAMES[k]} {"+" if v>0 else "−"}{abs(v)}' for k, v in o['e'].items() if k != 'D']
        if 'D' in o['e']:
            parts.append('внешняя зависимость')
        fx_lines = lines(SERIF, 15 * FS, ', '.join(parts), OPT_TEXT_W)
        need = 16 + n_lines * 24 * FS * 1.25 + 6 + fx_lines * 15 * FS * 1.35 + 2
        need_max = max(need_max, need)
        if need > opt_h_avail:
            errors.append(f'{o["id"]}: нужно {need:.0f}px, доступно {opt_h_avail:.0f}px')
print(f'Варианты: доступно {opt_h_avail:.0f}px на вариант, максимум требуется {need_max:.0f}px '
      f'(ширина текста {OPT_TEXT_W:.0f}px)')

# ── вступление при 1.6: p clamp(26, 30*1.6=48, 38)=38, max-width 1400, padding 166/50 ──
# intro.webp: 220px + margin 20; flex-shrink только у картинки — при переполнении
# сжимается она, текст и кнопка «Продолжить» не вытесняются
INTRO = json.loads(re.search(r'const INTRO_TEXT = (".*?");\n', HTML, re.S).group(1))
intro_size = min(38, 30 * FS)
intro_lines = lines(SERIF, intro_size, INTRO, 1400)
intro_text_h = 166 + 50 + 15 * 1.2 + 26 + 64 * 1.2 + 36 + 1 + 36 + intro_lines * intro_size * 1.55 + 34 + 14 * 1.2 + 40 + 61
intro_art_nominal = 220 + 20
intro_h = intro_text_h + intro_art_nominal
intro_shown = min(intro_art_nominal, max(0, 1080 - intro_text_h))
print(f'Вступление при 1.6: {intro_lines} строк × {intro_size}px, текст+кнопка {intro_text_h:.0f}px, '
      f'с артом 220px ≈{intro_h:.0f}px; картинка показана {intro_shown-20:.0f}px '
      f'(flex-shrink только у img), кнопка на месте')
if intro_text_h > 1080:
    errors.append(f'вступление без арта не помещается: {intro_text_h:.0f}px')
if intro_shown - 20 < 60:
    errors.append(f'арт вступления сжат до {intro_shown-20:.0f}px — почти не виден')

# ── карточка последствий при 1.6 (clamp): h3≤44, ctext≤30, chip≤26; concard max 940 ──
worst_c = max((o for c in STORY for o in c['opts']), key=lambda o: len(o['c']))
ct_size = min(30, 25 * FS)
ct_lines = lines(SERIF, ct_size, worst_c['c'], 1180 - 128)
h3_size = min(44, 36 * FS)
worst_n = max((o for c in STORY for o in c['opts']), key=lambda o: len(o['n']))
h3_lines = lines(BOLDS, h3_size, 'А ' + worst_n['n'], 1180 - 128)
cons_h = 44 + 38 + 16 + 26 + 18 + h3_lines * h3_size * 1.25 + 18 + ct_lines * ct_size * 1.5 + 26 + 16 + 12 + 40 + 30 + 48
print(f'Последствия при 1.6: реплика {ct_lines} строк, заголовок {h3_lines} строк, '
      f'карточка ≈{cons_h:.0f}px из max 940')
if cons_h > 940:
    errors.append(f'карточка последствий переполнена: {cons_h:.0f}px')

# ── финал при 1.6: арт 220px по kind + заголовок/эпилог/хроника/кнопка ──
# padding s-final 154/30; тексты концовок из finale() smuta.html (худшие ветки)
FINAL_TXT = {
    'coup': 'Уступки самозванцу и скрытые грамоты взрастили его влияние, а раскол элиты или надлом войска открыли ему двери: сторонники Лжедмитрия сменили власть.',
    'debt': 'Чужие обозы и печати дали передышку, но пошлины или наместники теперь зависят от внешнего покровителя. Хлеб есть в столице, но разорённые уезды ещё не оправились, а самостоятельность страны продана в рассрочку.',
    'bells': 'Бояре и духовенство не признают государя: он остаётся на престоле, но не может объединить города и сословия. Указы пишутся, а исполнять их некому.',
    'freedom': 'Страна сохраняет самостоятельность и получает возможность укреплять её. Но пустые житницы и озлобленный город не лечатся одним соборным словом: впереди трудное восстановление.'}
FINAL_TITLE = {'coup': 'Дворцовый переворот', 'debt': 'Хлеб в долг',
               'bells': 'Колокола молчат', 'freedom': 'Выход из Смуты'}
ft_size = min(30, 23 * FS)
fe_size = min(24, 19 * FS)
btn_h = 16 * 1.2 + 40 + 2
worst_opt = max((o['n'] for c in STORY for o in c['opts']), key=len)
epi_line_h = fe_size * 1.45 + 6
chron_col_w = (1460 - 72) / 3 - 16
chron_rows = 4                               # 10 раундов, grid 3 колонки
chron_worst_lines = lines(SERIF, 14, f'Раунд 10 — {worst_opt} (ход двора)', chron_col_w)
chron_h = min(210, 14 * 2 + chron_rows * chron_worst_lines * 14 * 1.4 + (chron_rows - 1) * 5)
final_worst = 0
for k in FINAL_TXT:
    t_lines = lines(SERIF, ft_size, FINAL_TXT[k], 1240)
    h_lines = 1 if text_w(SERIF, 54, FINAL_TITLE[k]) + .1 * 54 * len(FINAL_TITLE[k]) <= 1720 else 2
    n_epi = 4 if k == 'coup' else 3          # coup: 3 picks + строка про договор
    epi_h = 13 + 13 * 1.2 + 10 + n_epi * epi_line_h + 14
    h = (154 + 30 + 14 * 1.2 + 14 + h_lines * 54 * 1.1 + 10 + 15 * 1.2 + 14
         + t_lines * ft_size * 1.5 + 18 + epi_h + chron_h + 18 + btn_h)
    shown = min(236, max(0, 1080 - h))       # 220 img + 16 margin, flex-shrink у img
    final_worst = max(final_worst, h)
    print(f'Финал {k}: текст {t_lines} строк, эпилог {n_epi}, хроника {chron_rows}×{chron_worst_lines}; '
          f'без арта {h:.0f}px, арт показан {shown-16:.0f}px из 220 (кнопка на месте)')
    if h > 1080:
        errors.append(f'финал {k} без арта не помещается: {h:.0f}px')
    if shown - 16 < 60:
        errors.append(f'арт финала {k} сжат до {shown-16:.0f}px — почти не виден')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: при 1280×720 и fscale=1.6 все блоки помещаются без обрезания '
      '(расчёт по реальным метрикам шрифта, консервативно).')