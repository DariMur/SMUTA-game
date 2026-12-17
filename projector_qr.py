#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""projector_qr — минимальный офлайн QR-энкодер (только stdlib).

Byte mode, ECC level L, версии 1–10 (до 271 байта данных).
Генерирует SVG с тихой зоной 4 модуля. Интернет и pip-пакеты не нужны.

Использование:
    from projector_qr import qr_svg, qr_matrix
    svg = qr_svg("http://192.168.1.10:8000/play")
"""

# ── Таблицы спецификации QR (ISO/IEC 18004), ECC level L, версии 1–10 ──
# (ec_codewords_per_block, [(num_blocks, data_codewords_per_block), ...])
_ECC_L = {
    1: (7, [(1, 19)]),
    2: (10, [(1, 34)]),
    3: (15, [(1, 55)]),
    4: (20, [(1, 80)]),
    5: (26, [(1, 108)]),
    6: (18, [(2, 68)]),
    7: (20, [(2, 78)]),
    8: (24, [(2, 97)]),
    9: (30, [(2, 116)]),
    10: (18, [(2, 68), (2, 69)]),
}
_ALIGN = {
    1: [], 2: [6, 18], 3: [6, 22], 4: [6, 26], 5: [6, 30],
    6: [6, 34], 7: [6, 22, 38], 8: [6, 24, 42], 9: [6, 26, 46],
    10: [6, 28, 50],
}
_ECL_BITS_L = 0b01  # индикатор уровня коррекции L в format info


def _data_capacity(version: int) -> int:
    return sum(n * k for n, k in _ECC_L[version][1])


def pick_version(nbytes: int) -> int:
    """Минимальная версия 1–10, вмещающая nbytes байт в byte mode / ECC L."""
    for v in range(1, 11):
        cc_bits = 8 if v <= 9 else 16
        need_bits = 4 + cc_bits + nbytes * 8
        if need_bits <= _data_capacity(v) * 8:
            return v
    raise ValueError("данные слишком длинные для QR версии 10 (макс. 271 байт)")


# ── Арифметика GF(256), полином 0x11D ──────────────────────────────────
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> list:
    """Порождающий полином Рида–Соломона степени degree (старший член первым)."""
    poly = [1]
    for i in range(degree):
        # умножение на (x - alpha^i)
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, _GF_EXP[i])
        poly = nxt
    return poly


def _rs_remainder(data: list, degree: int) -> list:
    # Остаток от деления message*x^degree на порождающий полином.
    # gen[0] == 1 (старший член), в остаток входят gen[1..degree].
    gen = _rs_generator(degree)
    rem = [0] * degree
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        for j in range(degree):
            rem[j] ^= _gf_mul(gen[j + 1], factor)
    return rem


# ── Кодирование данных ─────────────────────────────────────────────────
def _encode_codewords(payload: bytes, version: int) -> list:
    capacity = _data_capacity(version)
    cc_bits = 8 if version <= 9 else 16
    bits = []

    def put(val, n):
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    put(0b0100, 4)               # byte mode
    put(len(payload), cc_bits)   # счётчик символов
    for b in payload:
        put(b, 8)
    put(0, min(4, capacity * 8 - len(bits)))   # терминатор
    while len(bits) % 8:
        bits.append(0)
    data = []
    for i in range(0, len(bits), 8):
        byte = 0
        for b in bits[i:i + 8]:
            byte = (byte << 1) | b
        data.append(byte)
    pad = [0xEC, 0x11]
    i = 0
    while len(data) < capacity:
        data.append(pad[i % 2])
        i += 1

    # блоки + ECC + перемежение
    ec_len, groups = _ECC_L[version]
    blocks, ecs, pos = [], [], 0
    for num, k in groups:
        for _ in range(num):
            blk = data[pos:pos + k]
            pos += k
            blocks.append(blk)
            ecs.append(_rs_remainder(blk, ec_len))
    out = []
    maxk = max(len(b) for b in blocks)
    for i in range(maxk):
        for b in blocks:
            if i < len(b):
                out.append(b[i])
    for i in range(ec_len):
        for e in ecs:
            out.append(e[i])
    return out


# ── Построение матрицы ─────────────────────────────────────────────────
class _Matrix:
    def __init__(self, version):
        self.version = version
        self.size = 17 + 4 * version
        n = self.size
        self.mod = [[False] * n for _ in range(n)]
        self.fun = [[False] * n for _ in range(n)]

    def set(self, x, y, dark):
        self.mod[y][x] = bool(dark)
        self.fun[y][x] = True

    def draw_patterns(self):
        n = self.size
        # тайминги
        for i in range(n):
            self.set(6, i, i % 2 == 0)
            self.set(i, 6, i % 2 == 0)
        # finder + разделители
        for cx, cy in ((3, 3), (n - 4, 3), (3, n - 4)):
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    x, y = cx + dx, cy + dy
                    if 0 <= x < n and 0 <= y < n:
                        d = max(abs(dx), abs(dy))
                        self.set(x, y, d != 2 and d != 4)
        # выравнивающие узоры
        pos = _ALIGN[self.version]
        last = len(pos) - 1
        for i, cy in enumerate(pos):
            for j, cx in enumerate(pos):
                if (i, j) in ((0, 0), (0, last), (last, 0)):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        self.set(cx + dx, cy + dy,
                                 max(abs(dx), abs(dy)) != 1)
        # format info (заглушка, mask 0) + тёмный модуль
        self.draw_format(0)
        # version info для v>=7
        if self.version >= 7:
            rem = self.version
            for _ in range(12):
                rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
            bits = (self.version << 12) | rem
            for i in range(18):
                bit = (bits >> i) & 1
                a, b = n - 11 + i % 3, i // 3
                self.set(a, b, bit)
                self.set(b, a, bit)

    def draw_format(self, mask):
        data = (_ECL_BITS_L << 3) | mask
        rem = data
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        bits = ((data << 10) | rem) ^ 0x5412
        n = self.size

        def bit(i):
            return (bits >> i) & 1

        for i in range(6):
            self.set(8, i, bit(i))
        self.set(8, 7, bit(6))
        self.set(8, 8, bit(7))
        self.set(7, 8, bit(8))
        for i in range(9, 15):
            self.set(14 - i, 8, bit(i))
        for i in range(8):
            self.set(n - 1 - i, 8, bit(i))
        for i in range(8, 15):
            self.set(8, n - 15 + i, bit(i))
        self.set(8, n - 8, True)  # тёмный модуль

    def draw_codewords(self, data):
        n = self.size
        i = 0
        total = len(data) * 8
        for right in range(n - 1, 0, -2):
            if right <= 6:
                right -= 1  # пропуск вертикального тайминга (столбец 6)
            for vert in range(n):
                for j in range(2):
                    x = right - j
                    upward = ((right + 1) & 2) == 0
                    y = (n - 1 - vert) if upward else vert
                    if not self.fun[y][x] and i < total:
                        self.mod[y][x] = ((data[i >> 3] >> (7 - (i & 7))) & 1) == 1
                        i += 1

    def apply_mask(self, mask):
        n = self.size
        for y in range(n):
            for x in range(n):
                if self.fun[y][x]:
                    continue
                if mask == 0:
                    inv = (x + y) % 2 == 0
                elif mask == 1:
                    inv = y % 2 == 0
                elif mask == 2:
                    inv = x % 3 == 0
                elif mask == 3:
                    inv = (x + y) % 3 == 0
                elif mask == 4:
                    inv = (x // 3 + y // 2) % 2 == 0
                elif mask == 5:
                    inv = (x * y) % 2 + (x * y) % 3 == 0
                elif mask == 6:
                    inv = ((x * y) % 2 + (x * y) % 3) % 2 == 0
                else:
                    inv = ((x + y) % 2 + (x * y) % 3) % 2 == 0
                if inv:
                    self.mod[y][x] = not self.mod[y][x]

    def penalty(self):
        n = self.size
        m = self.mod
        score = 0
        # N1: серии >= 5
        for line in list(m) + [list(col) for col in zip(*m)]:
            run = 1
            for i in range(1, n):
                if line[i] == line[i - 1]:
                    run += 1
                else:
                    if run >= 5:
                        score += 3 + (run - 5)
                    run = 1
            if run >= 5:
                score += 3 + (run - 5)
        # N2: блоки 2x2
        for y in range(n - 1):
            for x in range(n - 1):
                c = m[y][x]
                if c == m[y][x + 1] == m[y + 1][x] == m[y + 1][x + 1]:
                    score += 3
        # N3: паттерны, похожие на finder
        p1 = [True, False, True, True, True, False, True, False, False, False, False]
        p2 = list(reversed(p1))
        for line in list(m) + [list(col) for col in zip(*m)]:
            for i in range(n - 10):
                seg = line[i:i + 11]
                if seg == p1 or seg == p2:
                    score += 40
        # N4: доля тёмных
        dark = sum(sum(row) for row in m)
        pct = dark * 100 // (n * n)
        score += 10 * (abs(pct - 50) // 5)
        return score


def qr_matrix(text: str) -> list:
    """Матрица модулей (list[list[bool]], True = тёмный) для текста (UTF-8)."""
    payload = text.encode("utf-8")
    version = pick_version(len(payload))
    data = _encode_codewords(payload, version)
    best, best_score = None, None
    for mask in range(8):
        mtx = _Matrix(version)
        mtx.draw_patterns()
        mtx.draw_codewords(data)
        mtx.apply_mask(mask)
        mtx.draw_format(mask)
        score = mtx.penalty()
        if best_score is None or score < best_score:
            best, best_score = mtx, score
    assert best is not None
    return best.mod


def qr_svg(text: str, scale: int = 8, quiet: int = 4) -> str:
    """SVG-строка QR-кода: тихая зона quiet модулей, модули размером scale px."""
    m = qr_matrix(text)
    n = len(m)
    size = n + 2 * quiet
    parts = []
    for y, row in enumerate(m):
        for x, dark in enumerate(row):
            if dark:
                parts.append(f"M{x + quiet} {y + quiet}h1v1h-1z")
    px = size * scale
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{px}" height="{px}" '
        f'viewBox="0 0 {size} {size}" shape-rendering="crispEdges">'
        f'<rect width="{size}" height="{size}" fill="#fff"/>'
        f'<path d="{"".join(parts)}" fill="#000"/></svg>'
    )


if __name__ == "__main__":
    import sys
    print(qr_svg(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/play"))