#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тесты сервера СМУТА: server.py + projector_qr.py.

Запуск:  python3 -B -m unittest test_projector_server -v
Сервер поднимается на эфемерном loopback-порту, живые порты не трогаются.
"""
import json
import os
import shutil
import subprocess
import threading
import unittest
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

import server
import projector_qr

ROOT = os.path.dirname(os.path.abspath(__file__))


def _fresh_db():
    server.DB.clear()
    server.DB.update({
        "phase": "lobby", "round": 0, "card": None, "options": [],
        "stats": {}, "deadline": 0, "results": None,
        "story": None, "consequence": None, "final": None,
        "rev": 0, "players": {}, "votes": {},
    })


class ServerTest(unittest.TestCase):
    def setUp(self):
        _fresh_db()
        self.httpd = server.Server(("127.0.0.1", 0), server.Handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)

    # ── helpers ──────────────────────────────────────────────────
    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def get(self, path):
        with urllib.request.urlopen(self.url(path), timeout=5) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()

    def get_json(self, path):
        code, _, body = self.get(path)
        return code, json.loads(body)

    def post(self, path, obj):
        req = urllib.request.Request(
            self.url(path), data=json.dumps(obj).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def register(self, name):
        code, out = self.post("/api/register", {"name": name})
        self.assertEqual(code, 200)
        return out["id"]

    def start_voting(self, rnd=1, nopts=3):
        code, out = self.post("/api/host", {
            "phase": "voting", "round": rnd,
            "options": [{"n": f"вариант {i}"} for i in range(nopts)],
            "deadline": 9999999999,
        })
        self.assertEqual(code, 200)
        self.assertTrue(out["ok"])

    # ── голоса ───────────────────────────────────────────────────
    def test_register_and_vote(self):
        pid = self.register("Пётр")
        self.start_voting()
        code, out = self.post("/api/vote", {"pid": pid, "round": 1, "choice": 1})
        self.assertEqual(code, 200)
        self.assertTrue(out["ok"])
        _, st = self.get_json(f"/api/state?pid={pid}")
        self.assertEqual(st["my_vote"], 1)
        self.assertEqual(st["votes"][pid], 1)

    def test_duplicate_vote_rejected_and_unchanged(self):
        pid = self.register("Пётр")
        self.start_voting()
        code, out = self.post("/api/vote", {"pid": pid, "round": 1, "choice": 1})
        self.assertEqual((code, out["ok"]), (200, True))
        # тот же вариант
        code, out = self.post("/api/vote", {"pid": pid, "round": 1, "choice": 1})
        self.assertEqual(code, 409)
        self.assertFalse(out["ok"])
        self.assertEqual(out["err"], "голос уже принят")
        # изменённый вариант
        code, out = self.post("/api/vote", {"pid": pid, "round": 1, "choice": 2})
        self.assertEqual(code, 409)
        self.assertEqual(out["err"], "голос уже принят")
        _, st = self.get_json(f"/api/state?pid={pid}")
        self.assertEqual(st["my_vote"], 1)

    def test_second_player_vote_ok(self):
        p1 = self.register("Пётр")
        p2 = self.register("Марфа")
        self.start_voting()
        self.assertEqual(self.post("/api/vote", {"pid": p1, "round": 1, "choice": 0})[0], 200)
        code, out = self.post("/api/vote", {"pid": p2, "round": 1, "choice": 2})
        self.assertEqual((code, out["ok"]), (200, True))
        _, st = self.get_json("/api/state")
        self.assertEqual(st["votes"], {p1: 0, p2: 2})

    def test_vote_new_round_allowed_after_change(self):
        pid = self.register("Пётр")
        self.start_voting(rnd=1)
        self.post("/api/vote", {"pid": pid, "round": 1, "choice": 0})
        self.start_voting(rnd=2)
        code, out = self.post("/api/vote", {"pid": pid, "round": 2, "choice": 2})
        self.assertEqual((code, out["ok"]), (200, True))
        _, st = self.get_json(f"/api/state?pid={pid}")
        self.assertEqual(st["my_vote"], 2)

    # ── reset_participants ───────────────────────────────────────
    def test_reset_participants_keeps_game_state(self):
        pid = self.register("Пётр")
        story = {"title": "Пустые торги", "intro": "На торгу хлеба нет."}
        cons = {"text": "Хлеб пришёл", "delta": {"F": 18}}
        final = {"kind": "exit", "epilogue": "Россия окрепла"}
        self.post("/api/host", {
            "phase": "consequence", "round": 3,
            "card": {"ch": 1, "text": "Чем накормить город?"},
            "options": [{"n": "A"}, {"n": "B"}, {"n": "C"}],
            "stats": {"people": 58, "boyars": 50, "church": 65, "army": 50},
            "story": story, "consequence": cons, "final": final,
        })
        # голос в раунде 3
        self.post("/api/host", {"phase": "voting", "round": 3})
        self.post("/api/vote", {"pid": pid, "round": 3, "choice": 1})
        self.post("/api/host", {"phase": "consequence"})
        _, before = self.get_json("/api/state")
        self.assertEqual(len(before["players"]), 1)

        code, out = self.post("/api/reset_participants", {})
        self.assertEqual((code, out["ok"]), (200, True))
        _, st = self.get_json("/api/state")
        self.assertEqual(st["players"], [])
        self.assertEqual(st["votes"], {})
        self.assertEqual(st["phase"], "consequence")
        self.assertEqual(st["round"], 3)
        self.assertEqual(st["stats"], before["stats"])
        self.assertEqual(st["card"], before["card"])
        self.assertEqual(st["story"], story)
        self.assertEqual(st["consequence"], cons)
        self.assertEqual(st["final"], final)
        self.assertGreater(st["rev"], before["rev"])
        # повторный вход работает
        pid2 = self.register("Новый")
        _, st = self.get_json("/api/state")
        self.assertEqual(len(st["players"]), 1)
        self.assertEqual(st["players"][0]["id"], pid2)

    # ── host / state: story, consequence, final, фазы ────────────
    def test_host_story_consequence_final_roundtrip(self):
        story = {"round": 1, "title": "Пустые торги", "effects": [{"F": 18}]}
        cons = {"chosen": 0, "text": "Житницы открыли", "delta": {"N": 8}}
        final = {"ending": "bells", "decisions": ["1C", "4C"]}
        code, out = self.post("/api/host", {"story": story, "consequence": cons, "final": final})
        self.assertEqual((code, out["ok"]), (200, True))
        _, st = self.get_json("/api/state")
        self.assertEqual(st["story"], story)
        self.assertEqual(st["consequence"], cons)
        self.assertEqual(st["final"], final)
        # merge: ключ не передан — значение сохраняется; null затирает
        self.post("/api/host", {"story": None})
        _, st = self.get_json("/api/state")
        self.assertIsNone(st["story"])
        self.assertEqual(st["consequence"], cons)
        self.assertEqual(st["final"], final)

    def test_phases_intro_consequence_accepted(self):
        for phase in ("intro", "consequence", "coin", "lobby", "voting", "results", "finale"):
            code, out = self.post("/api/host", {"phase": phase})
            self.assertEqual((code, out["ok"]), (200, True))
            _, st = self.get_json("/api/state")
            self.assertEqual(st["phase"], phase)

    def test_voting_phase_creates_round_basket(self):
        self.post("/api/host", {"phase": "voting", "round": 2, "options": [{"n": "A"}]})
        _, st = self.get_json("/api/state")
        self.assertEqual(st["phase"], "voting")
        self.assertEqual(st["votes"], {})
        self.assertIn("2", server.DB["votes"])

    def test_my_vote_in_state(self):
        pid = self.register("Пётр")
        _, st = self.get_json(f"/api/state?pid={pid}")
        self.assertIsNone(st["my_vote"])
        self.start_voting()
        self.post("/api/vote", {"pid": pid, "round": 1, "choice": 2})
        _, st = self.get_json(f"/api/state?pid={pid}")
        self.assertEqual(st["my_vote"], 2)

    # ── QR endpoint ──────────────────────────────────────────────
    def test_qr_svg_endpoint(self):
        from urllib.parse import quote
        data = f"http://127.0.0.1:{self.port}/play"
        code, ctype, body = self.get("/api/qr.svg?data=" + quote(data, safe=""))
        self.assertEqual(code, 200)
        self.assertTrue(ctype.startswith("image/svg+xml"))
        root = ET.fromstring(body)  # валидный XML
        self.assertTrue(root.tag.endswith("svg"))
        self.assertGreater(len(body), 500)
        self.assertLess(len(body), 200000)
        # размер разумный: viewBox квадратный, тихая зона 4 модуля
        vb = [int(x) for x in root.get("viewBox").split()]
        self.assertEqual(vb[0], 0)
        self.assertEqual(vb[1], 0)
        self.assertEqual(vb[2], vb[3])
        self.assertGreaterEqual(vb[2], 21 + 8)

    def test_qr_svg_no_data_400(self):
        try:
            self.get("/api/qr.svg")
            self.fail("ожидался 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

    def test_qr_svg_too_long_400(self):
        from urllib.parse import quote
        try:
            self.get("/api/qr.svg?data=" + quote("x" * 500, safe=""))
            self.fail("ожидался 400")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 400)

    # ── ip / статика ─────────────────────────────────────────────
    def test_api_ip(self):
        code, out = self.get_json("/api/ip")
        self.assertEqual(code, 200)
        self.assertIn("ip", out)
        self.assertEqual(out["port"], self.port)
        self.assertTrue(out["ip"])

    def test_static_svg_content_type(self):
        rel = "assets/projector/_test_card.svg"
        path = os.path.join(ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        created = not os.path.exists(path)
        if created:
            with open(path, "w", encoding="utf-8") as f:
                f.write('<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>')
        try:
            code, ctype, body = self.get("/" + rel)
            self.assertEqual(code, 200)
            self.assertTrue(ctype.startswith("image/svg+xml"))
            ET.fromstring(body)
        finally:
            if created:
                os.remove(path)


# ── QR: структурные проверки (без декодера) ──────────────────────
class QrEncoderTest(unittest.TestCase):
    def test_version_selection(self):
        self.assertEqual(projector_qr.pick_version(1), 1)
        self.assertEqual(projector_qr.pick_version(17), 1)
        self.assertEqual(projector_qr.pick_version(18), 2)
        self.assertEqual(projector_qr.pick_version(50), 3)
        self.assertEqual(projector_qr.pick_version(271), 10)
        with self.assertRaises(ValueError):
            projector_qr.pick_version(272)

    def test_rs_codeword_syndromes(self):
        # валидное кодовое слово RS обращается в 0 в alpha^0..alpha^(deg-1)
        def mul(a, b):
            r = 0
            while b:
                if b & 1:
                    r ^= a
                b >>= 1
                a <<= 1
                if a & 0x100:
                    a ^= 0x11D
            return r

        for v in range(1, 11):
            payload = b"A" * min(20, projector_qr._data_capacity(v) - 4)
            cw = projector_qr._encode_codewords(payload, v)
            deg = projector_qr._ECC_L[v][0]
            # раз-перемежение: поток собран из блоков, синдромы — на блок
            groups = projector_qr._ECC_L[v][1]
            sizes = [k for n, k in groups for _ in range(n)]
            nb = len(sizes)
            blocks = [[] for _ in range(nb)]
            pos = 0
            for i in range(max(sizes)):
                for b in range(nb):
                    if i < sizes[b]:
                        blocks[b].append(cw[pos])
                        pos += 1
            ecs = [[] for _ in range(nb)]
            for i in range(deg):
                for b in range(nb):
                    ecs[b].append(cw[pos])
                    pos += 1
            self.assertEqual(pos, len(cw))
            for b in range(nb):
                word = blocks[b] + ecs[b]
                for i in range(deg):
                    x = 1
                    for _ in range(i):
                        x = mul(x, 2)
                    acc = 0
                    for c in word:
                        acc = mul(acc, x) ^ c
                    self.assertEqual(acc, 0, f"v{v} block{b} syndrome {i}")

    def test_matrix_size_and_finders(self):
        for text in ("http://10.0.0.5:8000/play", "x" * 80, "y" * 200):
            m = projector_qr.qr_matrix(text)
            n = len(m)
            self.assertEqual(n, len(m[0]))
            for cx, cy in ((0, 0), (n - 7, 0), (0, n - 7)):
                self.assertTrue(m[cy][cx])          # угол finder
                self.assertTrue(m[cy + 3][cx + 3])  # центр
                self.assertFalse(m[cy + 1][cx + 1]) # белое кольцо

    def test_svg_quiet_zone(self):
        svg = projector_qr.qr_svg("http://192.168.1.42:8000/play", quiet=4)
        root = ET.fromstring(svg)
        vb = int(root.get("viewBox").split()[2])
        n = len(projector_qr.qr_matrix("http://192.168.1.42:8000/play"))
        self.assertEqual(vb, n + 8)


# ── QR: РЕАЛЬНОЕ декодирование (skipUnless доступен zbarimg) ─────
def _find_zbar():
    exe = shutil.which("zbarimg")
    env = dict(os.environ)
    if exe:
        return exe, env
    home = os.path.expanduser("~/.local/zbar/root")
    exe = os.path.join(home, "usr/bin/zbarimg")
    if os.path.isfile(exe):
        env["LD_LIBRARY_PATH"] = os.path.join(home, "usr/lib/x86_64-linux-gnu")
        return exe, env
    return None, env


_ZBAR, _ZBAR_ENV = _find_zbar()


@unittest.skipUnless(_ZBAR, "zbarimg недоступен — декодирование пропущено")
class QrDecodeTest(unittest.TestCase):
    """SVG -> PGM (stdlib-растеризатор) -> zbarimg (независимый libzbar)."""

    @staticmethod
    def _raster_pgm(svg, path):
        # наш SVG: белый фон + path из модулей "M{x} {y}h1v1h-1z"
        import re
        n = int(re.search(r'viewBox="0 0 (\d+) (\d+)"', svg).group(1))
        sc = 8
        size = n * sc
        rows = [bytearray(b"\xff" * size) for _ in range(size)]
        for cmd in re.finditer(r"M(\d+) (\d+)h1v1h-1z", svg):
            x, y = int(cmd.group(1)) * sc, int(cmd.group(2)) * sc
            block = b"\x00" * sc
            for yy in range(y, y + sc):
                rows[yy][x:x + sc] = block
        with open(path, "wb") as f:
            f.write(f"P5\n{size} {size}\n255\n".encode())
            for row in rows:
                f.write(row)

    def _decode(self, text):
        import tempfile
        svg = projector_qr.qr_svg(text)
        with tempfile.TemporaryDirectory() as td:
            pgm = os.path.join(td, "qr.pgm")
            self._raster_pgm(svg, pgm)
            r = subprocess.run([_ZBAR, "--raw", "-q", pgm], env=_ZBAR_ENV,
                               capture_output=True, timeout=30)
        self.assertEqual(r.returncode, 0, f"zbarimg не распознал QR: {r.stderr!r}")
        return r.stdout.rstrip(b"\n")

    def test_decode_short_url(self):
        url = "http://10.0.0.5:8000/play"
        self.assertEqual(self._decode(url), url.encode())

    def test_decode_40char_url(self):
        url = "http://192.168.100.217:8000/play?src=qr&room=smuta"
        self.assertGreaterEqual(len(url), 40)
        self.assertEqual(self._decode(url), url.encode())

    def test_decode_80char_url(self):
        url = "http://192.168.100.217:8000/play?src=projector-qr&session=smuta-2026&lang=ru&round=5"
        self.assertGreaterEqual(len(url), 80)
        self.assertEqual(self._decode(url), url.encode())

    def test_decode_long_v10(self):
        url = "https://example.org/" + "x" * 240
        self.assertEqual(self._decode(url), url.encode())

    def test_decode_utf8(self):
        text = "http://192.168.1.42:8000/play?имя=Пётр"
        self.assertEqual(self._decode(text), text.encode("utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)