#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""СМУТА — локальный сервер для игры на проекторе.

Запуск:  python server.py    (или двойной клик по start.bat)
Экран:   http://localhost:8000/
Игроки:  http://<ваш-ip>:8000/play

Только стандартная библиотека, интернет не нужен — достаточно Wi-Fi роутера.
"""
import json
import os
import socket
import sys
import threading
import time
import uuid
import webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

from projector_qr import qr_svg

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.abspath(__file__))
STATIC_ROOT = os.environ.get("SMUTA_STATIC_ROOT", ROOT)
LOCK = threading.Lock()

DB = {
    "phase": "lobby",       # lobby | intro | voting | coin | results | consequence | finale
    "round": 0,
    "card": None,           # {ch, year, t, text}
    "options": [],          # [{n}]
    "stats": {},            # {people, boyars, church, army}
    "deadline": 0,          # unix ts
    "results": None,        # {counts:[], total:int, win:int}
    "story": None,          # произвольный JSON: сюжетный контекст раунда
    "consequence": None,    # произвольный JSON: карточка последствий
    "final": None,          # произвольный JSON: финал/эпилог
    "rev": 0,
    "players": {},          # pid -> {"name": str, "t": ts}
    "votes": {},            # "round" -> {pid: choice}
}


def lan_ip() -> str:
    configured_ip = os.environ.get("SMUTA_LAN_IP", "").strip()
    if configured_ip:
        return configured_ip
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        try:
            s.close()
        except Exception:
            pass


class Handler(SimpleHTTPRequestHandler):
    # корректный Content-Type для статики (assets/projector/*.svg и др.)
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".svg": "image/svg+xml",
        ".webp": "image/webp",
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".css": "text/css",
        ".json": "application/json",
    }

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=STATIC_ROOT, **kw)

    # тише в консоли
    def log_message(self, fmt, *args):
        pass

    # ── служебное ────────────────────────────────────────────────
    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _body(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def _file(self, name: str):
        path = os.path.join(STATIC_ROOT, name)
        if not os.path.isfile(path):
            return self._send(404, "не найдено".encode("utf-8"), "text/plain; charset=utf-8")
        with open(path, "rb") as f:
            data = f.read()
        if name.endswith(".html"):
            ctype = "text/html; charset=utf-8"
        elif name.endswith(".svg"):
            ctype = "image/svg+xml"
        else:
            ctype = "application/octet-stream"
        self._send(200, data, ctype)

    # ── GET ──────────────────────────────────────────────────────
    def do_GET(self):
        u = urlparse(self.path)
        p = u.path.rstrip("/") or "/"
        q = parse_qs(u.query)

        if p in ("/", "/index.html"):
            return self._file("smuta.html")
        if p in ("/play", "/play.html"):
            return self._file("play.html")

        if p == "/api/state":
            pid = (q.get("pid") or [""])[0]
            with LOCK:
                rnd = str(DB["round"])
                votes = dict(DB["votes"].get(rnd, {}))
                players = [
                    {"id": k, "name": v["name"], "voted": k in votes}
                    for k, v in DB["players"].items()
                ]
                out = {
                    "phase": DB["phase"],
                    "round": DB["round"],
                    "card": DB["card"],
                    "options": DB["options"],
                    "stats": DB["stats"],
                    "deadline": DB["deadline"],
                    "results": DB["results"],
                    "story": DB["story"],
                    "consequence": DB["consequence"],
                    "final": DB["final"],
                    "rev": DB["rev"],
                    "players": players,
                    "votes": votes,
                    "my_vote": votes.get(pid) if pid else None,
                }
            return self._json(out)

        if p == "/api/ip":
            return self._json({"ip": lan_ip(), "port": self.server.server_address[1]})

        if p == "/api/qr.svg":
            data = (q.get("data") or [""])[0]
            if not data:
                return self._send(400, "нет параметра data".encode("utf-8"),
                                  "text/plain; charset=utf-8")
            try:
                svg = qr_svg(data)
            except ValueError:
                return self._send(400, "data слишком длинная для QR".encode("utf-8"),
                                  "text/plain; charset=utf-8")
            return self._send(200, svg.encode("utf-8"), "image/svg+xml")

        return super().do_GET()

    # ── POST ─────────────────────────────────────────────────────
    def do_POST(self):
        p = urlparse(self.path).path.rstrip("/") or "/"
        data = self._body()

        if p == "/api/register":
            name = str(data.get("name", "")).strip()[:18] or "Безымянный"
            pid = uuid.uuid4().hex[:8]
            with LOCK:
                # не даём двоим одинаковое имя
                base, i = name, 2
                names = {v["name"] for v in DB["players"].values()}
                while name in names:
                    suffix = f" {i}"
                    name = base[:18 - len(suffix)] + suffix
                    i += 1
                DB["players"][pid] = {"name": name, "t": time.time()}
                DB["rev"] += 1
            return self._json({"id": pid, "name": name})

        if p == "/api/vote":
            pid = str(data.get("pid", ""))
            rnd = str(data.get("round", ""))
            choice = data.get("choice")
            with LOCK:
                if not pid or pid not in DB["players"]:
                    return self._json({"ok": False, "err": "нет игрока"}, 403)
                if rnd != str(DB["round"]) or DB["phase"] != "voting":
                    return self._json({"ok": False, "err": "голосование закрыто"}, 409)
                if type(choice) is not int or not (0 <= choice < len(DB["options"])):
                    return self._json({"ok": False, "err": "неверный вариант"}, 400)
                if pid in DB["votes"].get(rnd, {}):
                    return self._json({"ok": False, "err": "голос уже принят"}, 409)
                DB["votes"].setdefault(rnd, {})[pid] = choice
                DB["players"][pid]["t"] = time.time()
                DB["rev"] += 1
            return self._json({"ok": True})

        if p == "/api/host":
            with LOCK:
                if data.get("reset"):
                    DB["votes"] = {}
                    DB["results"] = None
                for k in ("phase", "round", "card", "options", "stats", "deadline",
                          "results", "story", "consequence", "final"):
                    if k in data:
                        DB[k] = data[k]
                if "phase" in data and data["phase"] == "voting":
                    DB["votes"].setdefault(str(DB["round"]), {})
                    DB["results"] = None
                if "round" in data:
                    DB["votes"].setdefault(str(data["round"]), {})
                DB["rev"] += 1
            return self._json({"ok": True, "rev": DB["rev"]})

        if p == "/api/reset":
            with LOCK:
                DB["phase"] = "lobby"
                DB["round"] = 0
                DB["card"] = None
                DB["options"] = []
                DB["stats"] = {}
                DB["deadline"] = 0
                DB["results"] = None
                DB["votes"] = {}
                DB["players"] = {}
                DB["story"] = None
                DB["consequence"] = None
                DB["final"] = None
                DB["rev"] += 1
            return self._json({"ok": True})

        if p == "/api/reset_participants":
            # только участники и их голоса; ход игры (phase/round/card/stats/
            # story/consequence/final) не трогаем
            with LOCK:
                DB["players"] = {}
                DB["votes"] = {}
                DB["rev"] += 1
            return self._json({"ok": True})

        if p == "/api/leave":
            pid = str(data.get("pid", ""))
            with LOCK:
                DB["players"].pop(pid, None)
                for v in DB["votes"].values():
                    v.pop(pid, None)
                DB["rev"] += 1
            return self._json({"ok": True})

        if p == "/api/kick":
            pid = str(data.get("pid", ""))
            with LOCK:
                DB["players"].pop(pid, None)
                for v in DB["votes"].values():
                    v.pop(pid, None)
                DB["rev"] += 1
            return self._json({"ok": True})

        return self._json({"err": "нет такого метода"}, 404)


class Server(ThreadingHTTPServer):
    # на Windows SO_REUSEADDR позволяет двум серверам занять один порт —
    # это ломает игру при повторном запуске start.bat
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


def main():
    port = int(os.environ.get("SMUTA_PORT", "8000"))
    httpd = None
    for p in range(port, port + 20):
        try:
            httpd = Server(("0.0.0.0", p), Handler)
            port = p
            break
        except OSError:
            continue
    if httpd is None:
        print("Не удалось занять порт. Закройте старый сервер и попробуйте снова.")
        return

    ip = lan_ip()
    line = "=" * 58
    print(line)
    print("  СМУТА — сервер запущен")
    print(line)
    print(f"  Экран (проектор):  http://localhost:{port}/")
    print(f"  Игроки (телефоны): http://{ip}:{port}/play")
    print(line)
    print("  Телефоны должны быть в той же Wi-Fi сети.")
    print("  Остановить: Ctrl+C")
    print(line)

    if os.environ.get("SMUTA_OPEN_BROWSER", "1") != "0":
        threading.Timer(0.8, lambda: webbrowser.open(f"http://localhost:{port}/")).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
