#!/usr/bin/env python3
"""Расчётная проверка новой компоновки (без браузера), сценарий на 10 раундов.

При 1280×720 stage всегда 1920×1080 (scale≈0.667), считаем в координатах stage
при fscale=1.0 и 1.6. Метрика текста — реальный шрифт с засечками
(DejaVu Serif Bold для вопроса, Liberation Serif для текстов — консервативная
замена Palatino/Georgia: DejaVu шире). Перенос по словам, как в браузере.

Компоновка:
  игра — qband (вопрос 58×fs + название 24×fs + подводка clamp 17..20),
    ниже строка: арт-панель 680px (гравюра contain на всю высоту, метаданные
    плашкой поверх) + колонка вариантов (padding 8/16, gap 12, k 44) + bar;
  вступление — гравюра intro.webp на половину экрана слева (~850px высотой),
    текст сбоку, тело прокручивается при 1.6, кнопка «Продолжить» видна всегда;
  финал — гравюра END_ART на половину экрана слева, справа kick/заголовок/
    cause/текст/эпилог/хроника (прокрутка), кнопка «Сыграть снова» видна всегда;
    при kind=null арт-бокс скрыт, текст на всю ширину;
  карточка последствий concard — компоновка не менялась, проверка сохранена.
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


def text_w(font, size, s, ls=0.0):
    return font.getlength(s) / 1000 * size + ls * size * len(s)


def lines(font, size, s, width, ls=0.0):
    n, cur = 1, ''
    for word in s.split():
        trial = (cur + ' ' + word).strip()
        if text_w(font, size, trial, ls) <= width:
            cur = trial
        else:
            if cur:
                n += 1
            cur = word
            assert text_w(font, size, word, ls) <= width, f'слово шире блока: {word}'
    return n


errors = []

# ── геометрия stage 1920×1080 ──
# s-game: padding 172 сверху (HUD 146 + tline 16 + зазор 10) / 32 снизу / 54 по бокам, gap 18
GAME_W = 1920 - 108
Q_W = GAME_W - 88 - 2 - 6          # паддинги 44×2, бордер, акцентная полоса
ART_W = 680                        # .artpane
ROW_GAP = 40
COL_W = GAME_W - ART_W - ROW_GAP
OPT_TEXT_W = COL_W - 32 - 12 - 44 - 12 - 86 - 2
BAR_H = 52 + 12 + 12
GAP = 14
NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}

for FS in (1.0, 1.6):
    print(f'══ fscale={FS} ══')
    Q_SIZE = 58 * FS
    SC_SIZE = 24 * FS
    LEAD_SIZE = min(20, max(17, 18 * FS))
    worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q'], .015))
    q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W, .015)
    # qband: padding 14+16, border 2, qk 13×1.2≈16, h3 mt6 lh1.14,
    # qscene mt8 lh1.2, qlead mt6 lh1.4 (все сцены: название/подводка в 1 строку)
    q_h = 14 + 16 + 6 + q_lines * Q_SIZE * 1.14 + 8 + SC_SIZE * 1.2 + 6 + LEAD_SIZE * 1.4 + 16 + 2
    print(f'Вопрос: "{worst_q["q"]}" — {q_lines} строк(и), qband с названием '
          f'{SC_SIZE:.0f}px и подводкой {LEAD_SIZE:.0f}px = {q_h:.0f}px')
    for c in STORY:
        ln = lines(BOLD, Q_SIZE, c['q'], Q_W, .015)
        if ln > 2:
            errors.append(f'fs{FS}: вопрос сцены {c["round"]} занимает {ln} строк')
        if lines(BOLDS, SC_SIZE, c['scene'].upper(), Q_W, .1) > 1:
            errors.append(f'fs{FS}: название сцены {c["round"]} переносится в qband')
        if lines(SERIF, LEAD_SIZE, c['lead'], Q_W) > 1:
            errors.append(f'fs{FS}: подводка сцены {c["round"]} переносится в qband')

    ROW_H = 1080 - 172 - 32 - q_h - 18
    # арт-панель: padding 14×2, гравюра contain во всю внутреннюю область;
    # квадрат 1024² → показан min(ширина, высота). Метаданные .artmeta — плашка
    # поверх (не отъедают высоту). Fallback SVG 82% / ART-иконка 70% — тоже крупные.
    art_w = ART_W - 28
    art_h = ROW_H - 28
    art_shown = min(art_w, art_h)
    svg_shown = min(art_w, art_h) * 0.82
    print(f'Арт-панель: строка {ROW_H:.0f}px, область {art_w:.0f}×{art_h:.0f}, '
          f'webp показан {art_shown:.0f}px (contain, без обрезки; было ≤340px), '
          f'SVG-fallback {svg_shown:.0f}px (было 250px)')
    if art_shown < 400:
        errors.append(f'fs{FS}: гравюра {art_shown:.0f}px — не заметна издалека')

    # col: opts + bar; opt padding 8×2, gap 12, k 44, n 24×fs lh1.25, fx 15×fs lh1.35 +6
    OPTS_H = ROW_H - BAR_H
    opt_h_avail = (OPTS_H - 2 * GAP) / 3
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
            if need > opt_h_avail:
                errors.append(f'fs{FS} {o["id"]}: нужно {need:.0f}px, доступно {opt_h_avail:.0f}px')
    print(f'Варианты: доступно {opt_h_avail:.0f}px на вариант, максимум требуется {need_max:.0f}px '
          f'(ширина текста {OPT_TEXT_W:.0f}px); арт {ART_W} + gap {ROW_GAP} + col {COL_W} ≤ {GAME_W}')

# ── вступление: две колонки, арт-бокс 900px слева, текст справа ──
# padding 166/40, gap 52; тело .introbody прокручивается, кнопка снаружи (61px + mt26)
INTRO = json.loads(re.search(r'const INTRO_TEXT = (".*?");\n', HTML, re.S).group(1))
INTRO_PAD_V = 166 + 40
INTRO_COL_W = 1920 - 88 - 900 - 52
BTN_H = 16 * 1.2 + 40 + 2
INTRO_BTN_BLOCK = BTN_H + 26
intro_art_h = 1080 - INTRO_PAD_V                 # align-items:stretch — во всю высоту
intro_art_shown = min(900 - 28, intro_art_h - 28)
print(f'\nВступление: арт-бокс 900×{intro_art_h}, гравюра показана {intro_art_shown:.0f}px '
      f'(contain; было 220px), текстовая колонка {INTRO_COL_W}px')
if intro_art_shown < 700:
    errors.append(f'арт вступления {intro_art_shown:.0f}px — меньше половины экрана')
for FS in (1.0, 1.6):
    intro_size = min(38, max(26, 30 * FS))       # clamp(26, 30×fs, 38)
    intro_lines = lines(SERIF, intro_size, INTRO, INTRO_COL_W)
    # kick 15×1.2+26, h2 64×1.2+30, rule 1+30, p, hint mt28 + 14×1.2 (может переноситься)
    hint_lines = lines(SERIF, 14, 'Десять решений · два акта · голосуйте с телефона · ведущий продолжает',
                       INTRO_COL_W, .24)
    body_h = (15 * 1.2 + 26 + 64 * 1.2 + 30 + 1 + 30
              + intro_lines * intro_size * 1.55 + 28 + hint_lines * 14 * 1.2)
    avail = 1080 - INTRO_PAD_V - INTRO_BTN_BLOCK
    fits = body_h <= avail
    print(f'  fs{FS}: текст {intro_lines} строк × {intro_size:.0f}px, тело {body_h:.0f}px '
          f'из {avail:.0f}px — {"помещается" if fits else "прокрутка тела (кнопка видна)"}')
    # кнопка видна всегда: она вне прокручиваемого тела
    if INTRO_BTN_BLOCK > 1080 - INTRO_PAD_V:
        errors.append(f'fs{FS}: кнопка вступления не помещается')

# ── карточка последствий при 1.6 (clamp): h3≤44, ctext≤30, chip≤26; concard max 940 ──
FS = 1.6
worst_c = max((o for c in STORY for o in c['opts']), key=lambda o: len(o['c']))
ct_size = min(30, 25 * FS)
ct_lines = lines(SERIF, ct_size, worst_c['c'], 1180 - 128)
h3_size = min(44, 36 * FS)
worst_n = max((o for c in STORY for o in c['opts']), key=lambda o: len(o['n']))
h3_lines = lines(BOLDS, h3_size, 'А ' + worst_n['n'], 1180 - 128)
cons_h = 44 + 38 + 16 + 26 + 18 + h3_lines * h3_size * 1.25 + 18 + ct_lines * ct_size * 1.5 + 26 + 16 + 12 + 40 + 30 + 48
print(f'\nПоследствия при 1.6: реплика {ct_lines} строк, заголовок {h3_lines} строк, '
      f'карточка ≈{cons_h:.0f}px из max 940 (компоновка не менялась)')
if cons_h > 940:
    errors.append(f'карточка последствий переполнена: {cons_h:.0f}px')

# ── финал: арт-бокс 900px слева, справа текстовая колонка с прокруткой ──
# padding 154/30, gap 52; .finalbody прокручивается, .foot (кнопка) снаружи
FINAL_TXT = {
    'coup': 'Уступки самозванцу и скрытые грамоты взрастили его влияние, а раскол элиты или надлом войска открыли ему двери: сторонники Лжедмитрия сменили власть.',
    'debt': 'Чужие обозы и печати дали передышку, но пошлины или наместники теперь зависят от внешнего покровителя. Хлеб есть в столице, но разорённые уезды ещё не оправились, а самостоятельность страны продана в рассрочку.',
    'bells': 'Бояре и духовенство не признают государя: он остаётся на престоле, но не может объединить города и сословия. Указы пишутся, а исполнять их некому.',
    'freedom': 'Страна сохраняет самостоятельность и получает возможность укреплять её. Но пустые житницы и озлобленный город не лечатся одним соборным словом: впереди трудное восстановление.'}
FINAL_TITLE = {'coup': 'Дворцовый переворот', 'debt': 'Хлеб в долг',
               'bells': 'Колокола молчат', 'freedom': 'Выход из Смуты'}
FINAL_CAUSE = {'coup': 'Влияние самозванца 100 · знать 100 · войско 100',
               'debt': 'Внешняя зависимость установлена',
               'bells': 'Знать 100 — ниже порога признания',
               'freedom': 'Самостоятельность сохранена'}
FIN_PAD_V = 154 + 30
FIN_COL_W = 1920 - 88 - 900 - 52
FIN_BTN_BLOCK = BTN_H + 18                        # .foot margin-top 18
fin_art_h = 1080 - FIN_PAD_V
fin_art_shown = min(900 - 28, fin_art_h - 28)
print(f'\nФинал: арт-бокс 900×{fin_art_h}, гравюра показана {fin_art_shown:.0f}px '
      f'(contain; было 220px), текстовая колонка {FIN_COL_W}px')
if fin_art_shown < 700:
    errors.append(f'арт финала {fin_art_shown:.0f}px — меньше половины экрана')
worst_opt = max((o['n'] for c in STORY for o in c['opts']), key=len)
epi_texts = [f'Раунд 10, «{worst_opt}» (ход двора — совет не решил)',
             'Договор с внешним покровителем уже был заключён — новая власть досталась вместе с чужими условиями.']
for FS in (1.0, 1.6):
    ft_size = min(30, max(21, 23 * FS))           # clamp(21, 23×fs, 30)
    fe_size = min(24, max(17, 19 * FS))           # clamp(17, 19×fs, 24)
    chron_line_w = FIN_COL_W - 16
    chron_lines_each = lines(SERIF, 14, f'Раунд 10 — {worst_opt} (ход двора)', chron_line_w)
    chron_h = min(230, 14 * 2 + 10 * chron_lines_each * 14 * 1.4 + 9 * 5 + 2)  # 1 колонка, своя прокрутка
    avail = 1080 - FIN_PAD_V - FIN_BTN_BLOCK
    for k in FINAL_TXT:
        t_lines = lines(SERIF, ft_size, FINAL_TXT[k], FIN_COL_W)
        h_lines = lines(SERIF, 54, FINAL_TITLE[k], FIN_COL_W, .1)
        cause_lines = lines(SERIF, 15, FINAL_CAUSE[k], FIN_COL_W, .2)
        n_epi = 4 if k == 'coup' else 3           # coup: 3 picks + строка про договор
        epi_line_max = max(lines(SERIF, fe_size, e, FIN_COL_W - 22) for e in epi_texts)
        epi_h = 13 * 1.2 + 10 + n_epi * (epi_line_max * fe_size * 1.45 + 6) + 14
        body_h = (14 * 1.2 + 14 + h_lines * 54 * 1.1 + 10 + cause_lines * 15 * 1.2 + 14
                  + t_lines * ft_size * 1.5 + 18 + epi_h + chron_h + 18)
        fits = body_h <= avail
        print(f'  fs{FS} финал {k}: заголовок {h_lines} строк, текст {t_lines}, эпилог {n_epi}, '
              f'хроника {chron_h:.0f}px; тело {body_h:.0f}px из {avail:.0f}px — '
              f'{"помещается" if fits else "прокрутка тела (кнопка видна)"}')
        if FIN_BTN_BLOCK > 1080 - FIN_PAD_V:
            errors.append(f'fs{FS}: кнопка финала {k} не помещается')
    # kind=null: арт-бокс скрыт, текстовая колонка на всю ширину
    null_col_w = 1920 - 88
    null_body = (14 * 1.2 + 14 + lines(SERIF, 54, 'Правление прервано', null_col_w, .1) * 54 * 1.1 + 10
                 + 15 * 1.2 + 14
                 + lines(SERIF, ft_size, 'Государь встал и ушёл, не дождавшись конца. В летописи на этом месте оставлена клякса.', null_col_w) * ft_size * 1.5
                 + 18 + chron_h + 18)
    print(f'  fs{FS} досрочный выход (kind=null): без арта, колонка {null_col_w}px, '
          f'тело {null_body:.0f}px из {avail:.0f}px — {"помещается" if null_body <= avail else "прокрутка"}')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: при 1280×720 и fscale=1.0/1.6 все блоки помещаются без обрезания: '
      'qband с названием+подводкой, арт на всю строку (заметен издалека), варианты+bar; '
      'вступление и 4 финала — картинка на половину экрана, текст сбоку, кнопки видны всегда '
      '(расчёт по реальным метрикам шрифта, консервативно).')