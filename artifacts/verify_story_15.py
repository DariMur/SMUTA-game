"""Проверка сценария на 15 раундов (story-decisions-15.md), не живой игры.

Полный перебор 3^15 = 14 348 907 путей в наивном Python слишком долог,
поэтому: 200 000 случайных путей (фиксированный seed) + дефолтный ход
двора + witness-пути на каждый из 4 финалов (случайный поиск, при
неудаче — направленный поиск со смещёнными вероятностями).
"""

from collections import Counter
from pathlib import Path
import random
import re

ROOT = Path(__file__).parent
TEXT = (ROOT / 'story-decisions-15.md').read_text(encoding='utf-8')
N_ROUNDS = 15
N_RANDOM = 200_000
SEED = 20261218

START = dict(N=50, E=50, W=50, K=45, L=20, D=0)
KEYS = ('N', 'E', 'W', 'K', 'L')
ENDINGS = ('Дворцовый переворот', 'Хлеб в долг', 'Колокола молчат', 'Выход из Смуты')

# --- парсинг md: ID двузначные (10A..15C) ---
ROWS = dict(re.findall(r'^\| (\d{1,2}[ABC]) \| [^|]+\| `([^`]+)` \|', TEXT, re.M))
DEFAULT = tuple(re.findall(r'^\| \d{1,2} \| `(\d{1,2}[ABC])` \|', TEXT, re.M))
assert len(DEFAULT) == N_ROUNDS, f'Дефолтов {len(DEFAULT)}, нужно {N_ROUNDS}'

# эффекты в компактном виде: список (индекс_ключа, delta) + флаг D
EFFECTS: dict[str, tuple[tuple[tuple[int, int], ...], bool]] = {}
for option, tokens in ROWS.items():
    parsed, dflag = [], False
    for token in tokens.split():
        if token == 'D=1':
            dflag = True
            continue
        m = re.fullmatch(r'([NEWKL])([+-]\d+)', token)
        assert m is not None, token
        key, delta = m.groups()
        parsed.append((KEYS.index(key), int(delta)))
    EFFECTS[option] = (tuple(parsed), dflag)

ROUNDS = [[f'{i}{c}' for c in 'ABC'] for i in range(1, N_ROUNDS + 1)]
assert set(ROWS) == {o for row in ROUNDS for o in row}, 'Таблицы покрывают не все 45 вариантов'


def play(choices):
    """Прогнать путь (индексы 0..2 по раундам). Возвращает финальное
    состояние и признак 'ноль после какого-то раунда'. Прерываний нет:
    все 15 раундов применяются всегда."""
    s = [START[k] for k in KEYS]
    d = 0
    had_zero = False
    for i, c in enumerate(choices):
        deltas, dflag = EFFECTS[ROUNDS[i][c]]
        for idx, delta in deltas:
            v = s[idx] + delta
            s[idx] = 0 if v < 0 else (100 if v > 100 else v)
        if dflag:
            d = 1
        assert d >= 0 and all(0 <= v <= 100 for v in s), 'Кламп нарушен'
        if min(s) == 0:
            had_zero = True
    return s, d, had_zero


def ending(s, d):
    n, e, w, k, l = s
    if l >= 45 and (e < 45 or w < 45):
        return 0
    if d == 1:
        return 1
    if e < 45:
        return 2
    return 3


def path_str(choices):
    return ' '.join(ROUNDS[i][c] for i, c in enumerate(choices))


def main():
    rng = random.Random(SEED)

    # --- 200 000 случайных путей ---
    counts = Counter()
    witnesses: dict[int, tuple] = {}
    zero_paths = 0
    finals_min = [100] * 5
    finals_max = [0] * 5
    for _ in range(N_RANDOM):
        choices = tuple(rng.randrange(3) for _ in range(N_ROUNDS))
        s, d, had_zero = play(choices)
        e = ending(s, d)
        counts[e] += 1
        witnesses.setdefault(e, choices)
        zero_paths += had_zero
        for j in range(5):
            finals_min[j] = min(finals_min[j], s[j])
            finals_max[j] = max(finals_max[j], s[j])

    # --- направленный поиск недостающих witness ---
    # смещения вероятностей выбора A/Б/В по раундам для каждого финала
    bias = {
        0: {1: (1, 1, 6), 4: (1, 1, 5), 5: (1, 1, 5), 6: (1, 6, 1), 7: (1, 1, 6),
            8: (4, 1, 2), 9: (1, 5, 2), 10: (2, 1, 5), 11: (6, 1, 1), 12: (1, 4, 4),
            13: (1, 2, 4), 14: (1, 3, 3), 15: (1, 1, 6)},   # переворот: L вверх, E/W вниз, без D
        1: {3: (1, 1, 8), 13: (8, 1, 1), 15: (1, 8, 1)},     # хлеб в долг: явные уступки
        2: {2: (1, 6, 1), 4: (6, 1, 1), 8: (1, 1, 5), 9: (1, 1, 5), 10: (6, 1, 1),
            11: (6, 1, 1), 15: (1, 1, 6)},                   # колокола: E вниз, L держать <45
        3: {1: (5, 2, 1), 2: (5, 1, 2), 3: (1, 6, 1), 6: (6, 1, 1), 7: (5, 3, 1),
            9: (6, 1, 1), 11: (1, 6, 1), 13: (1, 3, 5), 14: (6, 1, 1), 15: (8, 1, 1)},
    }
    for target in range(4):
        if target in witnesses:
            continue
        weights = [bias[target].get(i, (1, 1, 1)) for i in range(1, N_ROUNDS + 1)]
        for _ in range(200_000):
            choices = tuple(rng.choices((0, 1, 2), weights=w)[0] for w in weights)
            s, d, _ = play(choices)
            if ending(s, d) == target:
                witnesses[target] = choices
                break

    # --- дефолтный ход двора ---
    default_choices = tuple('ABC'.index(opt[-1]) for opt in DEFAULT)
    ds, dd, dz = play(default_choices)
    de = ending(ds, dd)

    # --- проверки ---
    assert set(counts) == set(range(4)), 'Не все финалы встречаются на случайных путях'
    assert set(witnesses) == set(range(4)), 'Не найден witness хотя бы на один финал'
    assert 0 < zero_paths < N_RANDOM, 'Нули либо невозможны, либо тотальны'
    top_share = max(counts.values()) / N_RANDOM
    assert top_share <= 0.85, f'Баланс вырожден: один финал у {top_share:.1%} путей'
    for target, choices in witnesses.items():
        s, d, _ = play(choices)  # повторный прогон: прерываний нет по построению play()
        assert ending(s, d) == target, 'Witness не подтверждается при повторном прогоне'

    # --- вывод ---
    print(f'Сценарий: story-decisions-15.md, раундов {N_ROUNDS}, вариантов {len(ROWS)}')
    print(f'Случайных путей: {N_RANDOM} (seed={SEED})')
    print()
    print('Распределение финалов:')
    for i, name in enumerate(ENDINGS):
        print(f'  {name}: {counts[i]} ({counts[i] / N_RANDOM:.1%})')
    print(f'Максимальная доля одного финала: {top_share:.1%} (порог 85%)')
    print()
    print(f'Путей, где параметр упирался в 0 после какого-то раунда: '
          f'{zero_paths} ({zero_paths / N_RANDOM:.1%}) — игра при этом не прерывалась')
    print('Мин/макс финальных значений:')
    for j, key in enumerate(KEYS):
        print(f'  {key}: {finals_min[j]}..{finals_max[j]}')
    print()
    print('Ход двора (ноль голосов во всех раундах):', path_str(default_choices))
    print(f'  → {ENDINGS[de]}; финал: ' + ' '.join(f'{k}={v}' for k, v in zip(KEYS, ds)) + f' D={dd}')
    print()
    print('Witness-пути на все 4 финала (повторно проверены):')
    for i, name in enumerate(ENDINGS):
        choices = witnesses[i]
        s, d, _ = play(choices)
        state = ' '.join(f'{k}={v}' for k, v in zip(KEYS, s)) + f' D={d}'
        print(f'  {name}:')
        print(f'    {path_str(choices)}')
        print(f'    {state}')
    print()
    print('Все проверки пройдены: кламп 0–100, D необратим, 15 раундов без прерываний,')
    print('все 4 финала достижимы, дефолтный путь доходит до финала, баланс не вырожден.')


if __name__ == '__main__':
    main()
