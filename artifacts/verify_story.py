"""Exhaustive check of the story proposal, not of the live game."""

from collections import Counter
from itertools import product
from pathlib import Path
import re

ROOT = Path(__file__).parent
TEXT = (ROOT / 'story-decisions.md').read_text(encoding='utf-8')
START = dict(N=50, B=50, C=50, W=50, F=35, K=45, L=20, D=0)
ROWS = dict(re.findall(r'^\| ([1-5][ABC]) \| [^|]+\| `([^`]+)` \|', TEXT, re.M))
DEFAULT = ('1C', '2B', '3C', '4C', '5C')
ENDINGS = ('Переворот', 'Хлеб в долг', 'Колокола молчат', 'Выход из Смуты')


def apply(state: dict[str, int], option: str) -> dict[str, int]:
    new = state.copy()
    for token in ROWS[option].split():
        if token == 'D=1':
            new['D'] = 1
            continue
        match = re.fullmatch(r'([NBCWFKL])([+-]\d+)', token)
        assert match is not None, token
        key, delta = match.groups()
        new[key] = max(0, min(100, new[key] + int(delta)))
    return new


def ending(s: dict[str, int]) -> str:
    if s['L'] >= 45 and (s['B'] < 45 or s['W'] < 45):
        return ENDINGS[0]
    if s['D']:
        return ENDINGS[1]
    if s['C'] < 45:
        return ENDINGS[2]
    return ENDINGS[3]


def main() -> None:
    rounds = [[f'{i}{c}' for c in 'ABC'] for i in range(1, 6)]
    assert set(ROWS) == {option for row in rounds for option in row}
    paths = Counter()
    examples = {}
    zero_after_round = set()
    for path in product(*rounds):
        s = START.copy()
        for i, option in enumerate(path, 1):
            before = s
            s = apply(s, option)
            assert all(0 <= v <= 100 for v in s.values())
            assert s['D'] >= before['D']
            if i < 5 and min(v for k, v in s.items() if k != 'D') == 0:
                zero_after_round.add(i)
        result = ending(s)
        paths[result] += 1
        examples.setdefault(result, path)
        if path == DEFAULT:
            print('Нет голосов ни в одном раунде:', ' '.join(path), '→', result)
    assert sum(paths.values()) == 3 ** 5 and set(paths) == set(ENDINGS)
    assert zero_after_round, 'Нет проверки продолжения после нулевого показателя'
    print('Проверено полных маршрутов:', sum(paths.values()))
    print('Нулевой показатель встречался до финала после раундов:', sorted(zero_after_round))
    for result in ENDINGS:
        print(f'{result}: {paths[result]} маршрутов; пример: {" ".join(examples[result])}')


if __name__ == '__main__':
    main()
