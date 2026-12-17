# ENDINGS — страница всех концовок + кнопка в финале

Дата: 2026-12-18. Ветка new-version. Логика игры не менялась (STORY, таймеры,
финалы, ползунки, HUD — без правок; server.py не тронут).

## Что сделано

1. **endings.html** (корень репо) — самодостаточная офлайн-страница, без CDN,
   внешних шрифтов и скриптов. Стиль игры: тёмный фон #070605/#120d0a,
   пергамент #efe4c9 (паспарту артов, mix-blend multiply), сепия/золото #c89b4a,
   киноварь #b33a2b, serif Iowan Old Style/Palatino/Georgia, uppercase+трекинг.
   - Вверху: 4 видимых параметра (N/E/W/K) + 2 скрытых (L, D) со стартами,
     приоритет финалов 1–4, пояснение про необратимость D и отсутствие
     досрочных прерываний.
   - 4 карточки: арт assets/projector/art/end_{coup,debt,bells,freedom}.webp
     (1024×1024), название, условие человеческим языком, witness-путь из
     вывода verify_story_10.py (10 шагов с дословными названиями вариантов из
     story-decisions-10.md), итоговое состояние, бейдж частоты.
   - Статистика — ТОЧНЫЙ полный перебор 3^10 = 59 049 путей (verify_story_10.py):
     переворот 17.40%, хлеб в долг 57.45% (самый частый), колокола 6.50%
     (самый редкий), выход 18.65%.
   - Witness-пути (дословно из STORY10_VERIFY_OUTPUT.txt, повторно прогнаны):
     - Переворот: 1A 2C 3C 4A 5A 6B 7C 8C 9B 10C → N=53 E=32 W=75 K=27 L=55 D=1
       (зависимость заключена, но переворот приоритетнее — отмечено на странице)
     - Хлеб в долг: 1B 2A 3C 4B 5B 6A 7B 8B 9C 10B → N=18 E=88 W=52 K=50 L=13 D=1
       (флаг ставит 10B)
     - Колокола: 1C 2A 3C 4A 5C 6A 7B 8C 9C 10C → N=0 E=42 W=81 K=74 L=31 D=0
     - Выход: 1B 2B 3A 4B 5B 6B 7B 8C 9B 10A → N=78 E=76 W=51 K=0 L=25 D=0
       (казна 0 — эпилог о трудном восстановлении, отмечено)
   - Адаптив: 2 колонки карточек на десктопе, 1 колонка ≤1080px, вертикальная
     карточка (арт сверху) ≤640px; на 320px scrollWidth=320, переполнения нет.
   - Генератор: artifacts/impl/gen_endings_page.py (данные парсятся из md и
     вывода модели, каждый witness прогоняется через play()/ending() перед
     записью; проценты считаются полным перебором).

2. **Кнопка в финале проектора** (smuta.html, #s-final .foot): рядом с
   «Сыграть снова» добавлена `<a class="btn ghost small" id="bEndings"
   href="endings.html" target="_blank" title="Открыть страницу всех концовок
   в новой вкладке — партия не потеряется">Все концовки</a>`. Видна на всех
   финалах, включая досрочный («Правление прервано», kind=null) — foot общий.

3. **Ссылка на телефоне** (play.html, #v-end): после «Ещё раз» добавлена
   `<a class="btn" id="endEndings" href="endings.html" target="_blank" …>`
   с приглушённой рамкой (inline-стиль, CSS не тронут). Больше в play.html
   ничего не менялось.

## Проверки (все пройдены)

- Тестовый сервер: `SMUTA_PORT=8137 python3 -B server.py` (одноразовый
  loopback-порт, не 3000/8000), остановлен после проверок.
- GET /endings.html → 200 text/html (SimpleHTTPRequestHandler сам отдаёт
  .html как text/html — правка server.py не потребовалась, маршрут /endings
  не добавлялся). Все 4 арта → 200 image/webp; в браузере naturalWidth=1024
  у всех четырёх (loading=lazy — грузятся при прокрутке).
- Браузер 1280×900: 4 карточки, 2 колонки, пути и бейджи на месте;
  скриншоты artifacts/impl/shots-endings/endings_1280_{top,cards,bottom}.*.
- Браузер 320×640 (mobile, dpr2): 1 колонка 292px, scrollWidth=320=innerWidth,
  гравюра целиком, текст читается; endings_320_{top,card}.*.
- Проектор 1280×720: finale() через JS с witness-состоянием переворота —
  кнопка видна (132×31, во viewport), клик открыл endings.html в НОВОЙ
  вкладке, партия осталась на финале (G.phase='finale'). Досрочный
  finale(true) — кнопка тоже видна. Скриншоты projector_final_button.png,
  projector_final_interrupted.png.
- Телефон 320×640: /api/register + /api/host phase=finale → v-end показан,
  ссылка «Все концовки» видна (193×50), клик → новая вкладка endings.html,
  телефон остался на v-end. Скриншот phone_final_link.png.
- Программная сверка: artifacts/impl/check_endings_paths.py — 170 проверок,
  0 ошибок: каждый путь со страницы прогнан моделью verify_story_10.py и дал
  заявленный финал; пути дословно равны witness из вывода модели; названия
  вариантов дословны из md; проценты = полный перебор; арты существуют;
  внешних ресурсов нет. Вывод: artifacts/impl/ENDINGS_CHECK_OUTPUT.txt.
- node --check извлечённых <script>: smuta.html OK, play.html OK,
  endings.html OK (скриптов нет — пустой блок).
- check_story10_sync.py: 216 проверок, расхождений 0.
- unittest test_projector_server: 23/23 OK.

## Файлы

- Новые: endings.html, artifacts/impl/gen_endings_page.py,
  artifacts/impl/check_endings_paths.py, artifacts/impl/ENDINGS_CHECK_OUTPUT.txt,
  artifacts/impl/shots-endings/ (10 скриншотов), этот файл.
- Изменены: smuta.html (+3 строки в .foot финала), play.html (+3 строки в v-end).
- server.py, STORY, таймеры, ползунки, HUD — без изменений. Git не коммитился.

## Заметки

- Скриншоты браузера: Page.captureScreenshot через демон периодически
  таймаутится (5–60s) — помогали ретраи с паузой 3s и format=jpeg/png без
  captureBeyondViewport; огромный viewport под full-page скриншот вешал
  демон надолго — не использовать, снимать сегментами обычного viewport.
- Vision-анализ JPEG 320px однажды ошибочно описал сетку 2×2; DOM-геометрия
  (x=14, w=292, одна колонка) и повторный PNG-скриншот подтвердили корректную
  одноколоночную вёрстку.