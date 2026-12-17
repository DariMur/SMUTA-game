#!/usr/bin/env python3
"""Проверка галереи концовок: python3 -B artifacts/impl/check_endings_paths.py.

Требуется Node.js для выполнения скрипта страницы без браузера.
"""
import importlib.util
import itertools
import re
import subprocess
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HTML = (ROOT / 'endings.html').read_text(encoding='utf-8')
SPEC = importlib.util.spec_from_file_location('verify_story_10', ROOT / 'artifacts/verify_story_10.py')
assert SPEC and SPEC.loader
V = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(V)
KINDS = ('coup', 'debt', 'bells', 'freedom')
CARDS = re.findall(r'<article class="card" id="(\w+)">(.*?)</article>', HTML, re.S)


class EndingsGallery(unittest.TestCase):
    def test_four_cards_with_correct_titles_local_art_and_conditions(self):
        self.assertEqual(tuple(kind for kind, _ in CARDS), KINDS)
        cues = (
            ('самозванц', '45 и выше', 'знать или войско', 'ниже 45', 'приоритет'),
            ('2C', '9A', '10B', 'необратим', 'переворот'),
            ('знати', 'ниже 45', 'переворот', 'зависимост'),
            ('45 и выше', 'переворот', 'чужие печати', 'трудном восстановлении'),
        )
        for (kind, body), title, expected in zip(CARDS, V.ENDINGS, cues):
            with self.subTest(kind=kind):
                path = f'assets/projector/art/end_{kind}.webp'
                self.assertIn(f'<h2>{title}</h2>', body)
                self.assertIn(f'<img src="{path}"', body)
                self.assertTrue((ROOT / path).is_file())
                condition = re.search(r'<p class="cond">(.+?)</p>', body, re.S)
                if condition is None:
                    self.fail('В карточке нет условия финала')
                for cue in expected:
                    self.assertIn(cue.casefold(), condition[1].casefold())

    def test_frequencies_match_exhaustive_model(self):
        total = 3 ** V.N_ROUNDS
        exact = Counter(V.ending(s, d) for s, d, _ in
                        map(V.play, itertools.product(range(3), repeat=V.N_ROUNDS)))
        self.assertEqual(len(CARDS), len(exact))
        for idx, (kind, body) in enumerate(CARDS):
            pct = exact[idx] / total * 100
            self.assertRegex(body, rf'<span class="freq">{re.escape(f"{pct:.2f}")}% путей\b')

    def test_priority_and_hidden_parameters_are_preserved(self):
        priority = re.search(r'<ol class="prio">(.*?)</ol>', HTML, re.S)
        if priority is None:
            self.fail('Нет списка приоритетов финалов')
        self.assertEqual(tuple(re.findall(r'<li><b>(.*?)</b>', priority[1])), V.ENDINGS)
        self.assertIn('Влияние Лжедмитрия', HTML)
        self.assertIn('Внешняя зависимость', HTML)

    def test_no_example_routes_or_example_scores(self):
        self.assertNotRegex(HTML, r'(?i)пример\s+пути|data-path|data-ending|\bwitness\b|\bfstate\b|\bwnote\b|<li><b>\d{1,2}[ABC]</b>')

    def test_no_external_dependencies(self):
        self.assertNotRegex(HTML, r'''(?i)\b(?:src|href)=["'](?:https?:)?//|@import|url\(\s*["']?(?:https?:)?//''')

    def test_carousel_buttons_counter_and_keyboard(self):
        self.assertRegex(HTML, r'<button\b[^>]*\bid="prevEnding"')
        self.assertRegex(HTML, r'<button\b[^>]*\bid="nextEnding"')
        self.assertRegex(HTML, r'<[^>]+\bid="endingCount"[^>]+\baria-live="polite"')
        script = re.search(r'<script>(.*?)</script>', HTML, re.S)
        if script is None:
            self.fail('Нет скрипта галереи')
        harness = r'''
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
function element(props = {}) {
  const events = {};
  return Object.assign({hidden: false, textContent: '',
    addEventListener(type, cb) { events[type] = cb; },
    fire(type, event) { events[type](event); }
  }, props);
}
const cards = Array.from({length: 4}, () => element());
const els = {prevEnding: element(), nextEnding: element(), endingCount: element(),
  endingNav: element({hidden: true})};
const document = element({
  querySelectorAll(selector) { assert.equal(selector, '.card'); return cards; },
  getElementById(id) { return els[id]; }
});
vm.runInNewContext(fs.readFileSync(0, 'utf8'), {document});
function shown(index) {
  assert.deepEqual(cards.map(card => !card.hidden), cards.map((_, n) => n === index));
  assert.equal(els.endingCount.textContent, `${index + 1} / 4`);
}
function press(key, mods = {}) {
  let prevented = false;
  document.fire('keydown', {key, ...mods, preventDefault() { prevented = true; }});
  return prevented;
}
assert.equal(els.endingNav.hidden, false);
shown(0);
for (const index of [1, 2, 3, 0]) { els.nextEnding.fire('click'); shown(index); }
for (const index of [3, 2, 1, 0]) { els.prevEnding.fire('click'); shown(index); }
assert.equal(press('ArrowLeft'), true); shown(3);
assert.equal(press('ArrowRight'), true); shown(0);
assert.equal(press('ArrowLeft', {altKey: true}), false); shown(0);
assert.equal(press('Enter'), false); shown(0);
'''
        result = subprocess.run(['node', '-e', harness], input=script[1], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
