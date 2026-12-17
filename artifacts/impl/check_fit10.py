#!/usr/bin/env python3
"""Расчётная проверка компоновки (без браузера), сценарий на 10 раундов.

При 1280×720 stage всегда 1920×1080 (scale≈0.667), считаем в координатах stage
при fscale=1.0, 1.6 и 2.2 (ползунок расширен до 2.2, T = дефолт ↔ 2.0).
Метрика текста — реальный шрифт с засечками (DejaVu Serif Bold для вопроса,
Liberation Serif для текстов — консервативная замена Palatino/Georgia).
Перенос по словам, как в браузере.

Компоновка:
  игра — qband (вопрос clamp(49, 58×fs, 110) + подводка 24×fs БЕЗ потолка;
    название сцены — жирное в .qk clamp(22,26×fs,40), рядом номер акта/сцены
    clamp(13,13×fs,16); вопрос крупнее названия и подводки), ниже строка:
    арт-панель 680px (гравюра contain, метаданные плашкой clamp(15,15×fs,22)
    поверх) + колонка вариантов + bar. Кегли вариантов — от НЕЗАВИСИМОГО
    второго ползунка --oscale «Ответы» (0.85..2.2, O/Щ): n clamp(20,24×os,52),
    fx clamp(13,15×os,32), буква clamp(44,44×os,88); при fs≤1.6 и os≤1.0 три
    варианта без прокрутки, иначе .opts прокручивается (каждый целиком);
  вступление — гравюра intro.webp на половину экрана слева, текст сбоку,
    тело прокручивается при большом fscale, кнопка «Продолжить» видна всегда;
  финал — гравюра END_ART на половину экрана слева, справа kick/заголовок/
    cause/текст/эпилог «Что к этому привело». ХРОНИКА РЕШЕНИЙ УБРАНА —
    место отдано тексту концовки: .finalbody БЕЗ прокрутки, всё помещается
    целиком при fscale до 2.2; кнопка «Сыграть снова» видна всегда.
    При kind=null арт-бокс скрыт, текст на всю ширину;
  карточка последствий concard — clamp'ы не менялись, проверка при 1.6/2.2.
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


def clamp(lo, v, hi):
    return max(lo, min(hi, v))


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

# ── контракт финала: хроники на экране нет, прокрутки тела нет ──
if 'fChron' in HTML or 'class="chron"' in HTML:
    errors.append('хроника решений (fChron/.chron) всё ещё в разметке/JS финала')
if re.search(r'\.finalbody\{[^}]*overflow-y:auto', HTML):
    errors.append('.finalbody всё ещё прокручивается — текст должен влезать целиком')
if 'chronicle' not in HTML:
    errors.append('chronicle пропал из G.final — контракт с телефоном/сервером сломан')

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
OPT_MIN = 104
NAMES = {'N': 'Народ', 'E': 'Знать', 'W': 'Войско', 'K': 'Казна', 'L': 'Лжедмитрий'}

for FS in (1.0, 1.6, 2.2):
    print(f'══ fscale={FS} ══')
    Q_SIZE = clamp(49, 58 * FS, 110)
    LEAD_SIZE = 24 * FS                      # подводка увеличена 20→24, без потолка
    QK_SIZE = clamp(13, 13 * FS, 16)         # .qk: номер акта и сцены
    SCENE_SIZE = clamp(22, 26 * FS, 40)
    if not (Q_SIZE > max(LEAD_SIZE, SCENE_SIZE) and SCENE_SIZE > QK_SIZE):
        errors.append(f'fs{FS}: иерархия вопроса, подводки, названия и номера нарушена')
    worst_q = max(STORY, key=lambda c: text_w(BOLD, Q_SIZE, c['q'], .015))
    q_lines = lines(BOLD, Q_SIZE, worst_q['q'], Q_W, .015)
    # qband: padding 14+16, border 2, qk, h3 mt6 lh1.14, qlead mt6 lh1.4 (без .qscene)
    q_h_worst = 0
    for c in STORY:
        ln = lines(BOLD, Q_SIZE, c['q'], Q_W, .015)
        if ln > 3:
            errors.append(f'fs{FS}: вопрос сцены {c["round"]} занимает {ln} строк (>3)')
        qk_need = (text_w(BOLD, SCENE_SIZE, c['scene'], .04) + 20
                   + text_w(SERIF, QK_SIZE, 'АКТ II · СЦЕНА 10/10', .3))
        if qk_need > Q_W:
            errors.append(f'fs{FS}: название «{c["scene"]}» + qAct не влезают в .qk')
        ll = lines(SERIF, LEAD_SIZE, c['lead'], Q_W)
        qk_h = max(SCENE_SIZE * 1.15, QK_SIZE * 1.2)
        h_c = (14 + 16 + qk_h + 6 + ln * Q_SIZE * 1.14
               + 6 + ll * LEAD_SIZE * 1.4 + 2)
        q_h_worst = max(q_h_worst, h_c)
    q_h = q_h_worst
    print(f'Вопрос: "{worst_q["q"]}" — {q_lines} строк(и) ({Q_SIZE:.0f}px), qband с подводкой '
          f'{LEAD_SIZE:.1f}px (название {SCENE_SIZE:.1f}px, номер {QK_SIZE:.1f}px) = {q_h:.0f}px (худшая сцена)')

    ROW_H = 1080 - 172 - 32 - q_h - 18
    # арт-панель: padding 14×2, гравюра contain во всю внутреннюю область;
    # квадрат 1024² → показан min(ширина, высота). Метаданные .artmeta — плашка
    # поверх (не отъедают высоту). Fallback SVG 82% / ART-иконка 70%.
    art_w = ART_W - 28
    art_h = ROW_H - 28
    art_shown = min(art_w, art_h)
    svg_shown = min(art_w, art_h) * 0.82
    print(f'Арт-панель: строка {ROW_H:.0f}px, область {art_w:.0f}×{art_h:.0f}, '
          f'webp показан {art_shown:.0f}px (contain, без обрезки), '
          f'SVG-fallback {svg_shown:.0f}px')
    if FS <= 1.6 and art_shown < 380:
        errors.append(f'fs{FS}: гравюра {art_shown:.0f}px — не заметна издалека')
    if FS > 1.6 and art_shown < 100:
        errors.append(f'fs{FS}: гравюра {art_shown:.0f}px — панель фактически исчезла')

    # col: opts + bar; .opt flex:1 0 auto, min 104, без max-height;
    # кегли вариантов — от независимого --oscale (второй ползунок «Ответы»);
    # при переполнении .opts прокручивается — каждый вариант целиком доступен
    OPTS_H = ROW_H - BAR_H
    for OS in (0.85, 1.0, 2.2):
        N_SIZE = clamp(20, 24 * OS, 52)
        FX_SIZE = clamp(13, 15 * OS, 32)
        KW = clamp(44, 44 * OS, 88)
        opt_text_w = COL_W - 32 - 12 - KW - 12 - 86 - 2
        opt_h_avail = (OPTS_H - 2 * GAP) / 3
        need_max = 0
        opts_need_worst = 0
        for c in STORY:
            s = 0
            for o in c['opts']:
                n_lines = lines(SERIF, N_SIZE, o['n'], opt_text_w)
                parts = [f'{NAMES[k]} {"+" if v>0 else "−"}{abs(v)}' for k, v in o['e'].items() if k != 'D']
                if 'D' in o['e']:
                    parts.append('внешняя зависимость')
                fx_lines = lines(SERIF, FX_SIZE, ', '.join(parts), opt_text_w)
                need = 16 + n_lines * N_SIZE * 1.25 + 6 + fx_lines * FX_SIZE * 1.35 + 2
                need = max(need, KW + 16 + 2)
                need_max = max(need_max, need)
                s += max(OPT_MIN, need)
                if FS <= 1.6 and OS <= 1.0 and need > opt_h_avail:
                    errors.append(f'fs{FS} os{OS} {o["id"]}: нужно {need:.0f}px, доступно {opt_h_avail:.0f}px')
            opts_need_worst = max(opts_need_worst, s + 2 * GAP)
        scroll = opts_need_worst > OPTS_H
        if FS <= 1.6 and OS <= 1.0 and scroll:
            errors.append(f'fs{FS} os{OS}: варианты требуют прокрутки на прежнем диапазоне')
        if OPTS_H < OPT_MIN:
            errors.append(f'fs{FS} os{OS}: область вариантов {OPTS_H:.0f}px меньше карточки {OPT_MIN}')
        if FS == 2.2 and OS == 2.2:
            # двойной максимум: карточка может быть выше области — целиком
            # доступна последовательной прокруткой (высота по содержимому)
            if not scroll:
                errors.append('fs2.2 os2.2: ожидалась прокрутка .opts')
        elif need_max > OPTS_H:
            errors.append(f'fs{FS} os{OS}: карточка {need_max:.0f}px выше области {OPTS_H:.0f}px вне двойного максимума')
        print(f'Варианты os={OS}: n {N_SIZE:.1f}px / fx {FX_SIZE:.1f}px / буква {KW:.0f}px, '
              f'область {OPTS_H:.0f}px, максимум карточке {need_max:.0f}px, '
              f'худшая сцена {opts_need_worst:.0f}px — '
              f'{"прокрутка .opts, все варианты целиком доступны" if scroll else "без прокрутки"}; '
              f'арт {ART_W} + gap {ROW_GAP} + col {COL_W} ≤ {GAME_W}')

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
      f'(contain), текстовая колонка {INTRO_COL_W}px')
if intro_art_shown < 700:
    errors.append(f'арт вступления {intro_art_shown:.0f}px — меньше половины экрана')
for FS in (1.0, 1.6, 2.2):
    intro_size = clamp(26, 30 * FS, 38)          # clamp(26, 30×fs, 38)
    intro_lines = lines(SERIF, intro_size, INTRO, INTRO_COL_W)
    hint_lines = lines(SERIF, 14, 'Десять решений · два акта · голосуйте с телефона · ведущий продолжает',
                       INTRO_COL_W, .24)
    body_h = (15 * 1.2 + 26 + 64 * 1.2 + 30 + 1 + 30
              + intro_lines * intro_size * 1.55 + 28 + hint_lines * 14 * 1.2)
    avail = 1080 - INTRO_PAD_V - INTRO_BTN_BLOCK
    fits = body_h <= avail
    print(f'  fs{FS}: текст {intro_lines} строк × {intro_size:.0f}px, тело {body_h:.0f}px '
          f'из {avail:.0f}px — {"помещается" if fits else "прокрутка тела (кнопка видна)"}')
    if INTRO_BTN_BLOCK > 1080 - INTRO_PAD_V:
        errors.append(f'fs{FS}: кнопка вступления не помещается')

# ── карточка последствий при 1.6/2.2 (clamp): h3≤44, ctext≤30, chip≤26; concard max 940 ──
for FS in (1.6, 2.2):
    worst_c = max((o for c in STORY for o in c['opts']), key=lambda o: len(o['c']))
    ct_size = clamp(23, 25 * FS, 30)
    ct_lines = lines(SERIF, ct_size, worst_c['c'], 1180 - 128)
    h3_size = clamp(32, 36 * FS, 44)
    worst_n = max((o for c in STORY for o in c['opts']), key=lambda o: len(o['n']))
    h3_lines = lines(BOLDS, h3_size, 'А ' + worst_n['n'], 1180 - 128)
    cons_h = 44 + 38 + 16 + 26 + 18 + h3_lines * h3_size * 1.25 + 18 + ct_lines * ct_size * 1.5 + 26 + 16 + 12 + 40 + 30 + 48
    print(f'\nПоследствия при {FS}: реплика {ct_lines} строк, заголовок {h3_lines} строк, '
          f'карточка ≈{cons_h:.0f}px из max 940')
    if cons_h > 940:
        errors.append(f'fs{FS}: карточка последствий переполнена: {cons_h:.0f}px')

# ── финал: арт-бокс 900px слева, справа текстовая колонка БЕЗ прокрутки ──
# padding 154/30, gap 52; хроника УБРАНА; .finalbody без overflow — текст
# концовки (kick/заголовок/cause/текст/эпилог) должен влезать ЦЕЛИКОМ при 2.2;
# .foot (кнопка «Сыграть снова») снаружи тела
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
print(f'\nФинал (БЕЗ хроники, .finalbody без прокрутки): арт-бокс 900×{fin_art_h}, '
      f'гравюра показана {fin_art_shown:.0f}px (contain), текстовая колонка {FIN_COL_W}px')
if fin_art_shown < 700:
    errors.append(f'арт финала {fin_art_shown:.0f}px — меньше половины экрана')
worst_opt = max((o['n'] for c in STORY for o in c['opts']), key=len)
epi_texts = [f'Раунд 10, «{worst_opt}» (ход двора — совет не решил)',
             'Договор с внешним покровителем уже был заключён — новая власть досталась вместе с чужими условиями.']
for FS in (1.0, 1.6, 2.2):
    ft_size = clamp(21, 23 * FS, 30)              # clamp(21, 23×fs, 30)
    fe_size = clamp(17, 19 * FS, 24)              # clamp(17, 19×fs, 24)
    avail = 1080 - FIN_PAD_V - FIN_BTN_BLOCK
    for k in FINAL_TXT:
        t_lines = lines(SERIF, ft_size, FINAL_TXT[k], FIN_COL_W)
        h_lines = lines(SERIF, 54, FINAL_TITLE[k], FIN_COL_W, .1)
        cause_lines = lines(SERIF, 15, FINAL_CAUSE[k], FIN_COL_W, .2)
        n_epi = 4 if k == 'coup' else 3           # coup: 3 picks + строка про договор
        epi_line_max = max(lines(SERIF, fe_size, e, FIN_COL_W - 22) for e in epi_texts)
        epi_h = 13 * 1.2 + 10 + n_epi * (epi_line_max * fe_size * 1.45 + 6) + 14
        # kick 14×1.2+14, h2 54×1.1+10, cause 15×1.2+14, txt lh1.5+18, epi; хроники нет
        body_h = (14 * 1.2 + 14 + h_lines * 54 * 1.1 + 10 + cause_lines * 15 * 1.2 + 14
                  + t_lines * ft_size * 1.5 + 18 + epi_h)
        fits = body_h <= avail
        print(f'  fs{FS} финал {k}: заголовок {h_lines} строк, текст {t_lines}, эпилог {n_epi}; '
              f'тело {body_h:.0f}px из {avail:.0f}px — '
              f'{"помещается ЦЕЛИКОМ (без прокрутки)" if fits else "НЕ ПОМЕЩАЕТСЯ"}')
        if not fits:
            errors.append(f'fs{FS}: финал {k} не помещается без прокрутки: {body_h:.0f} > {avail:.0f}')
        if FIN_BTN_BLOCK > 1080 - FIN_PAD_V:
            errors.append(f'fs{FS}: кнопка финала {k} не помещается')
    # kind=null: арт-бокс скрыт, текстовая колонка на всю ширину
    null_col_w = 1920 - 88
    null_body = (14 * 1.2 + 14 + lines(SERIF, 54, 'Правление прервано', null_col_w, .1) * 54 * 1.1 + 10
                 + 15 * 1.2 + 14
                 + lines(SERIF, ft_size, 'Государь встал и ушёл, не дождавшись конца. В летописи на этом месте оставлена клякса.', null_col_w) * ft_size * 1.5
                 + 18)
    print(f'  fs{FS} досрочный выход (kind=null): без арта, колонка {null_col_w}px, '
          f'тело {null_body:.0f}px из {avail:.0f}px — '
          f'{"помещается целиком" if null_body <= avail else "НЕ ПОМЕЩАЕТСЯ"}')
    if null_body > avail:
        errors.append(f'fs{FS}: досрочный финал не помещается: {null_body:.0f} > {avail:.0f}')

print()
if errors:
    print('ПРОБЛЕМЫ:')
    for e in errors:
        print(' -', e)
    sys.exit(1)
print('ИТОГ: при 1280×720 и fscale=1.0/1.6/2.2 все блоки помещаются без обрезания: '
      'qband (вопрос ≤3 строк при 2.2, название в .qk без дубля и не пересекается с номером), '
      'арт на всю строку, варианты+bar '
      '(кегли от независимого oscale; при больших fs/os — прокрутка .opts, текст читаем); '
      'вступление — картинка на половину экрана, кнопка видна всегда; '
      'финалы БЕЗ хроники и БЕЗ прокрутки — текст концовки целиком при всех fscale, '
      'кнопка «Сыграть снова» видна всегда (расчёт по реальным метрикам шрифта, консервативно).')