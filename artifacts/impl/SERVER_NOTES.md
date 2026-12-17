# Сервер СМУТА: заметки по реализации (P-01, P-06, U-01)

Дата: 2026-12-17. Зона: `server.py`, новый `projector_qr.py`, новый `test_projector_server.py`.
`smuta.html` / `play.html` не трогались (их правят другие агенты). Живые порты 3000/8000 и контейнеры не трогались; тестовые серверы поднимались на эфемерных loopback-портах и остановлены.

## Что сделано в server.py

1. **Новые поля DB и API**: `story`, `consequence`, `final` (произвольный JSON или `null`).
   - `POST /api/host` мержит их как остальные ключи: ключ передан — записать (в т.ч. `null`), не передан — сохранить.
   - `GET /api/state` отдаёт все три поля; `my_vote` сохранён без изменений.
2. **Фазы**: `phase` теперь `lobby | intro | voting | coin | results | consequence | finale`. Сервер принимает любую строку от хоста (как и раньше), корзина голосов раунда по-прежнему создаётся при `phase='voting'` и при смене `round`.
3. **Запрет смены голоса (P-06)**: `POST /api/vote` отклоняет повторный голос того же pid в текущем раунде — `409 {ok:false, err:"голос уже принят"}`; голос не меняется. В новом раунде голосовать снова можно. Проверка стоит после валидации игрока/раунда/варианта.
4. **`POST /api/reset_participants` (U-01)**: очищает только `players` и `votes` (все раунды), `rev++`, ответ `{ok:true}`. `phase/round/card/options/stats/deadline/results/story/consequence/final` не трогаются. Полный `/api/reset` остался как был.
5. **`GET /api/qr.svg?data=<url>` (P-01)**: QR генерируется локально модулем `projector_qr.py`, ответ `image/svg+xml`, `Cache-Control: no-store` (общий `_send`). Пустой `data` → 400; длиннее 271 байта (лимит версии 10) → 400.
6. **Content-Type статики**: в `Handler.extensions_map` добавлены `.svg → image/svg+xml`, `.js/.mjs → text/javascript`, `.css`, `.json`; `_file` тоже отдаёт `.svg` как `image/svg+xml`. `assets/projector/*.svg` раздаётся базовым `SimpleHTTPRequestHandler` из ROOT (проверено тестом на временном файле). Наружу ничего нового не открыто.

## projector_qr.py — офлайн QR-энкодер (только stdlib)

- Byte mode, ECC level **L**, версии **1–10** (до 271 байта UTF-8; типовой LAN-URL ~30–50 символов → версии 2–3).
- Полный конвейер: битовый поток (mode + count + данные + терминатор + padding 0xEC/0x11), блоки и перемежение по таблицам ISO 18004, Reed–Solomon в GF(256) (полином 0x11D), finder/разделители/тайминги/alignment, format info (BCH 15,5 + XOR 0x5412), version info для v≥7 (BCH 18,6), зигзаг-размещение с пропуском столбца тайминга, все 8 масок с выбором по штрафам N1–N4.
- SVG: белый rect + один path из модулей 1×1, тихая зона 4 модуля, `shape-rendering="crispEdges"`, размер модуля 8 px (параметры `scale`, `quiet`).
- Отладочная находка: первая версия зигзага пропускала столбец тайминга неверно (`if right == 6: right = 5` вместо `if right <= 6: right -= 1`) — мелкие версии (1–4) не декодировались, крупные «спасал» RS. Исправлено; сверялось с эталонными матрицами `qrencode` и независимой проверкой синдромов RS.

## Как проверялся QR — РЕАЛЬНОЕ декодирование

В системе не было ни zbarimg, ни cv2. Установлено **без root**: `apt-get download zbar-tools libzbar0t64` + `dpkg-deb -x` в `~/.local/zbar/root` (принятый на машине паттерн). Декодер — независимый **libzbar 0.23.93** (`zbarimg`), не наш код.

Конвейер проверки: наш SVG → растр (простой stdlib-растеризатор rect/path → PGM/PNG, 8 px/модуль) → `zbarimg --raw -q` → сравнение **байт-в-байт**.

Результат standalone-прогона (`artifacts/impl/QR_DECODE_OUTPUT.txt`): **6/6 URL декодированы байт-в-байт**, включая короткий (25 симв., v2), ~50 симв. (v3), ~76–84 симв. (v4–5) и 200 симв. (v9). В unittest дополнительно: URL ≥80 симв. и UTF-8 URL (кириллица в query), v10 (260 симв.) — все ok. stderr zbarimg про D-Bus («org.linuxtv.Zbar») — безвредное предупреждение о недоступности D-Bus в сессии, на декодирование не влияет.

Дополнительно корректность кодирования проверена математически: синдромы RS каждого блока равны нулю для всех версий 1–10 (тест `test_rs_codeword_syndromes`).

## Тесты

Запуск из корня репозитория:

```
python3 -B -m unittest test_projector_server -v
```

**23 теста, все OK** (вывод сохранён в `artifacts/impl/SERVER_TESTS_OUTPUT.txt`). Покрыто:
- register → vote ok; повторный/изменённый голос того же pid → 409 «голос уже принят», голос не изменился; голос другого pid ok; голос в новом раунде ok;
- reset_participants чистит players/votes, сохраняет phase/round/card/stats/story/consequence/final, rev растёт, повторный вход работает;
- host со story/consequence/final → state возвращает их; merge и затирание null;
- my_vote в state до/после голоса; фазы intro/consequence/coin и все прежние принимаются; корзина голосов при voting;
- /api/qr.svg: 200, image/svg+xml, валидный XML (xml.etree), разумный размер и viewBox с тихой зоной; 400 без data и при переполнении;
- /api/ip отдаёт ip/port; статический .svg отдаётся с image/svg+xml;
- QR-энкодер: выбор версии, синдромы RS по блокам v1–10, finder-узоры, тихая зона;
- QR-декодирование через zbarimg (класс `QrDecodeTest`, `skipUnless` — если декодера нет, эти тесты пропускаются, остальные выполняются как обычно).

Тестовый сервер — `server.Server(("127.0.0.1", 0))` в setUp, shutdown/server_close в tearDown; порты 3000/8000 не используются.

## Файлы

- изменён: `server.py`
- новые: `projector_qr.py`, `test_projector_server.py`
- артефакты: `artifacts/impl/SERVER_NOTES.md`, `artifacts/impl/SERVER_TESTS_OUTPUT.txt`, `artifacts/impl/QR_DECODE_OUTPUT.txt`

git commit не делался.