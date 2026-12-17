#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор endings.html — офлайн-страницы всех 4 концовок «Смута. Хлеб и меч».

Данные не выдумываются: witness-пути берутся из вывода verify_story_10.py
(artifacts/impl/STORY10_VERIFY_OUTPUT.txt) и повторно прогоняются моделью,
названия вариантов — дословно из artifacts/story-decisions-10.md,
проценты — точный полный перебор 3^10 путей той же моделью.

Запуск: python3 -B artifacts/impl/gen_endings_page.py
"""
import importlib.util
import itertools
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'artifacts'

spec = importlib.util.spec_from_file_location('verify_story_10', ART / 'verify_story_10.py')
assert spec and spec.loader
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

MD = (ART / 'story-decisions-10.md').read_text(encoding='utf-8')
OUT = (ART / 'impl' / 'STORY10_VERIFY_OUTPUT.txt').read_text(encoding='utf-8')

# названия вариантов дословно из md
NAMES = dict(re.findall(r'^\| (\d{1,2}[ABC]) \| ([^|]+?) \| `[^`]+` \|', MD, re.M))
assert len(NAMES) == 30, f'вариантов {len(NAMES)}, нужно 30'

# witness-пути из вывода verify_story_10.py
WIT = {}
for m in re.finditer(r'^  (.+?):\n    ([\dABC ]+)\n    (N=\d+ E=\d+ W=\d+ K=\d+ L=\d+ D=\d)\n',
                     OUT, re.M):
    WIT[m.group(1)] = (m.group(2).split(), m.group(3))
assert set(WIT) == set(V.ENDINGS), f'witness не на все финалы: {list(WIT)}'

# повторный прогон каждого witness моделью
STATES = {}
for i, name in enumerate(V.ENDINGS):
    opts, state_line = WIT[name]
    choices = tuple('ABC'.index(o[-1]) for o in opts)
    s, d, _ = V.play(choices)
    assert V.ending(s, d) == i, f'{name}: witness даёт не тот финал'
    got = ' '.join(f'{k}={v}' for k, v in zip(V.KEYS, s)) + f' D={d}'
    assert got == state_line, f'{name}: состояние {got} != {state_line}'
    STATES[name] = (opts, s, d)

# точное распределение (полный перебор)
total = 3 ** V.N_ROUNDS
exact = Counter()
for choices in itertools.product(range(3), repeat=V.N_ROUNDS):
    s, d, _ = V.play(choices)
    exact[V.ending(s, d)] += 1
assert sum(exact.values()) == total

KINDS = ['coup', 'debt', 'bells', 'freedom']
FREQ_NOTE = {
    0: '',
    1: 'самый частый финал',
    2: 'самый редкий финал',
    3: '',
}
COND = {
    0: ('Влияние Лжедмитрия доросло до 45 и выше, а знать или войско упали ниже 45. '
        'Уступки самозванцу — затянутые переговоры, скрытая грамота, прощённая измена — '
        'взрастили его влияние, а раскол элиты или надлом войска открыли ему двери. '
        'Переворот имеет приоритет над всеми остальными финалами: даже уже заключённая '
        'внешняя зависимость его не отменяет — она лишь упоминается в эпилоге.'),
    1: ('Принят хотя бы один из трёх вариантов с чужими печатями: 2C — отдать сбор пошлин '
        'на откуп иноземным купцам, 9A — принять обозы покровителя, 10B — внешнее '
        'поручительство престола. Флаг «внешняя зависимость» необратим: ни одно позднее '
        'решение его не снимает. Если переворота не случилось, этот финал гарантирован.'),
    2: ('Доверие знати упало ниже 45 к финалу, но самозванец не дорос до переворота '
        'и страна не попала во внешнюю зависимость. Указная цена на хлеб, казни купцов, '
        'скрытая грамота, показательная казнь воеводы и правление указами без совета '
        'разрушают поддержку бояр и духовенства. Государь остаётся на престоле, '
        'но указы пишутся, а исполнять их некому.'),
    3: ('Знать удержана на 45 и выше, переворот не допущен (влияние самозванца ниже 45 '
        'или элита и войско крепки), чужие печати не приняты. Помогают открытый совет (6A), '
        'огласка тайной грамоты (7A) и соборное соглашение всех сословий (10A). '
        'Если народ или казна ниже 45 — эпилог о трудном восстановлении: пустые житницы '
        'и озлобленный город не лечатся одним соборным словом.'),
}
WIT_NOTE = {
    0: 'Обратите внимание: зависимость здесь уже заключена (2C), но переворот приоритетнее.',
    1: '',
    2: 'Народ упал до нуля, но игра не прервалась: ноль не останавливает партию, а лишь меняет финал.',
    3: 'Казна на нуле — финал всё равно «Выход из Смуты», но с эпилогом о трудном восстановлении.',
}
# примечание к debt-witness: флаг ставит 10B (9C — отказ). проверим программно ниже
d_opts = STATES[V.ENDINGS[1]][0]
d_setters = [o for o in d_opts if o in ('2C', '9A', '10B')]
WIT_NOTE[1] = ('Флаг зависимости в этом пути ставит вариант ' + ', '.join(d_setters) +
               ' — достаточно было любого одного из 2C / 9A / 10B.')

STAT_LBL = [('N', 'Народ'), ('E', 'Знать'), ('W', 'Войско'), ('K', 'Казна')]


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


cards = []
for i, name in enumerate(V.ENDINGS):
    opts, s, d = STATES[name]
    pct = exact[i] / total * 100
    freq = f'{pct:.2f}% путей'
    if FREQ_NOTE[i]:
        freq += ' · ' + FREQ_NOTE[i]
    lis = '\n'.join(
        f'          <li><b>{o}</b> {esc(NAMES[o])}</li>' for o in opts)
    state = ' · '.join(f'{lbl} {v}' for (k, lbl), v in zip(STAT_LBL, s[:4]))
    state += f' · влияние самозванца {s[4]} · зависимость {"да" if d else "нет"}'
    cards.append(f'''    <article class="card" id="{KINDS[i]}">
      <div class="artbox"><img src="assets/projector/art/end_{KINDS[i]}.webp"
        alt="Гравюра: {esc(name)}" width="1024" height="1024" loading="lazy"></div>
      <div class="cbody">
        <div class="chead">
          <h2>{esc(name)}</h2>
          <span class="freq">{freq}</span>
        </div>
        <p class="cond">{esc(COND[i])}</p>
        <div class="witness">
          <h3>Пример пути: десять решений</h3>
          <ol data-ending="{KINDS[i]}" data-path="{' '.join(opts)}">
{lis}
          </ol>
          <p class="fstate">Итог: {state}</p>
          <p class="wnote">{esc(WIT_NOTE[i])}</p>
        </div>
      </div>
    </article>''')

HTML = '''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#070605">
<title>Все концовки · Смута. Хлеб и меч</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  html{background:#070605}
  body{min-height:100%;color:#e9dcc0;
    font-family:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
    background:radial-gradient(120% 90% at 50% 0%,#241a14 0%,#120d0a 52%,#080605 100%);
    background-attachment:fixed;line-height:1.5}
  .page{max-width:1240px;margin:0 auto;padding:44px 28px 60px}
  .kick{font-size:13px;letter-spacing:.42em;text-transform:uppercase;color:#8a7a60;margin-bottom:14px}
  h1{font-size:clamp(30px,5vw,52px);font-weight:500;letter-spacing:.14em;text-transform:uppercase;
     line-height:1.15;color:#e9dcc0;text-shadow:0 0 60px rgba(179,58,43,.25)}
  .rule{width:280px;max-width:70%;height:1px;margin:22px 0 20px;
    background:linear-gradient(90deg,rgba(179,58,43,.75),transparent)}
  .lead{font-size:17px;color:#c9b99b;max-width:860px}
  .back{display:inline-block;margin-top:18px;padding:12px 26px;border:1px solid rgba(233,220,192,.22);
    color:#a8946f;font-size:12px;letter-spacing:.22em;text-transform:uppercase;text-decoration:none;
    border-radius:1px;transition:all .18s}
  .back:hover{background:rgba(233,220,192,.09);border-color:#e9dcc0;color:#e9dcc0}

  .rules{margin-top:38px;border:1px solid rgba(200,155,74,.22);background:rgba(233,220,192,.03);
    padding:26px 26px 22px;border-radius:2px}
  .rules h2,.card h2{font-weight:500}
  .rules h2{font-size:14px;letter-spacing:.3em;text-transform:uppercase;color:#c89b4a;margin-bottom:14px}
  .params{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:10px 22px;margin-bottom:20px}
  .param{font-size:14.5px;color:#c9b99b}
  .param b{color:#e9dcc0;font-weight:600}
  .param .code{color:#c89b4a;font-weight:600}
  .param.hidden .code{color:#e0796a}
  .prio{list-style:none;counter-reset:p;margin:0 0 14px}
  .prio li{counter-increment:p;position:relative;padding:6px 0 6px 40px;font-size:15px;color:#c9b99b;
    border-bottom:1px solid rgba(233,220,192,.08)}
  .prio li:last-child{border-bottom:none}
  .prio li::before{content:counter(p);position:absolute;left:0;top:7px;width:26px;height:26px;
    border:1px solid rgba(200,155,74,.55);color:#c89b4a;display:flex;align-items:center;
    justify-content:center;font-size:13px;border-radius:2px}
  .prio b{color:#e9dcc0}
  .note{font-size:13px;color:#8a7a60}

  .cards{display:grid;grid-template-columns:1fr 1fr;gap:26px;margin-top:34px}
  .card{display:flex;gap:22px;border:1px solid rgba(200,155,74,.25);background:rgba(18,13,10,.72);
    padding:22px;border-radius:2px;box-shadow:0 18px 44px rgba(0,0,0,.45)}
  .artbox{flex:0 0 216px;align-self:flex-start;position:relative;overflow:hidden;isolation:isolate;
    padding:10px;display:flex;align-items:center;justify-content:center;
    background:linear-gradient(168deg,#efe4c9,#ddcba6);border-radius:3px;
    box-shadow:0 14px 34px rgba(0,0,0,.55),inset 0 2px 0 rgba(255,255,255,.4)}
  .artbox img{display:block;width:100%;height:auto;mix-blend-mode:multiply;opacity:.97}
  .cbody{flex:1;min-width:0}
  .chead{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 14px;margin-bottom:10px}
  .card h2{font-size:23px;letter-spacing:.08em;text-transform:uppercase;line-height:1.2;color:#e9dcc0}
  .freq{font-size:11.5px;letter-spacing:.16em;text-transform:uppercase;color:#c89b4a;
    border:1px solid rgba(200,155,74,.4);padding:4px 9px;border-radius:2px;white-space:nowrap}
  #bells .freq{color:#e0796a;border-color:rgba(179,58,43,.55)}
  .cond{font-size:14.5px;color:#c9b99b;margin-bottom:14px}
  .witness h3{font-size:12px;letter-spacing:.28em;text-transform:uppercase;color:#8a7a60;
    font-weight:400;margin-bottom:8px}
  .witness ol{list-style:none;margin-bottom:10px}
  .witness li{font-size:13px;color:#d8c9a8;padding:3px 0;border-bottom:1px solid rgba(233,220,192,.07)}
  .witness li:last-child{border-bottom:none}
  .witness li b{color:#c89b4a;font-weight:600;margin-right:8px;font-variant-numeric:tabular-nums}
  .fstate{font-size:12.5px;color:#a8946f;margin-bottom:6px}
  .wnote{font-size:12.5px;color:#8a7a60;font-style:italic}

  footer{margin-top:40px;padding-top:18px;border-top:1px solid rgba(200,155,74,.16);
    font-size:12.5px;color:#6d6047;letter-spacing:.06em}

  @media (max-width:1080px){
    .cards{grid-template-columns:1fr}
  }
  @media (max-width:640px){
    .page{padding:28px 14px 44px}
    .card{flex-direction:column;padding:16px}
    .artbox{flex:none;width:100%;max-width:320px;margin:0 auto}
    .rules{padding:18px 14px 14px}
    .card h2{font-size:20px}
    .freq{white-space:normal}
  }
</style>
</head>
<body>
<div class="page">
  <header>
    <div class="kick">Смута · Хлеб и меч</div>
    <h1>Все концовки</h1>
    <div class="rule"></div>
    <p class="lead">Десять решений совета — четыре исхода. Ниже: что нужно было сделать,
      чтобы получить каждый финал, пример пути из десяти выборов и то, как часто он встречается.
      Проценты — точный полный перебор всех 59&nbsp;049 путей (3<sup>10</sup>),
      а не оценка: каждый пример пути проверен моделью сценария.</p>
    <a class="back" href="/">← Вернуться к игре</a>
  </header>

  <section class="rules">
    <h2>От чего зависит финал</h2>
    <div class="params">
      <div class="param"><span class="code">N</span> — <b>Народ</b>: довольство городов и посадов. Видимый, 0–100, старт 50.</div>
      <div class="param"><span class="code">E</span> — <b>Знать</b>: доверие бояр и духовенства. Видимый, 0–100, старт 50.</div>
      <div class="param"><span class="code">W</span> — <b>Войско</b>: верность и боеспособность полков. Видимый, 0–100, старт 50.</div>
      <div class="param"><span class="code">K</span> — <b>Казна</b>: деньги и хлебные запасы. Видимый, 0–100, старт 45.</div>
      <div class="param hidden"><span class="code">L</span> — <b>Влияние Лжедмитрия</b>: скрытый счётчик, 0–100, старт 20. Растёт от уступок самозванцу.</div>
      <div class="param hidden"><span class="code">D</span> — <b>Внешняя зависимость</b>: скрытый флаг 0/1, необратим. Ставится вариантами 2C, 9A, 10B.</div>
    </div>
    <h2>Приоритет финалов</h2>
    <ol class="prio">
      <li><b>Дворцовый переворот</b> — влияние самозванца ≥ 45, а знать или войско &lt; 45. Проверяется первым и перекрывает всё остальное.</li>
      <li><b>Хлеб в долг</b> — заключена внешняя зависимость (флаг необратим).</li>
      <li><b>Колокола молчат</b> — знать &lt; 45, но без переворота и зависимости.</li>
      <li><b>Выход из Смуты</b> — все остальные случаи. При народе или казне &lt; 45 — трудное восстановление.</li>
    </ol>
    <p class="note">Партия всегда доходит до десятого раунда: нулевые показатели не прерывают игру,
      а меняют финал. Скрытые параметры не показываются в HUD — о них говорят подводки и последствия.</p>
  </section>

  <main class="cards">
__CARDS__
  </main>

  <footer>Смута. Хлеб и меч · альтернативная история, не пересказ реальных событий.
    Сценарий: story-decisions-10.md · проверка путей: verify_story_10.py (полный перебор 3¹⁰).</footer>
</div>
</body>
</html>
'''
HTML = HTML.replace('__CARDS__', '\n'.join(cards))
(ROOT / 'endings.html').write_text(HTML, encoding='utf-8')
print('endings.html записан:', len(HTML), 'символов')
for i, name in enumerate(V.ENDINGS):
    opts, s, d = STATES[name]
    print(f'  {name}: {" ".join(opts)} -> {exact[i] / total:.2%}')