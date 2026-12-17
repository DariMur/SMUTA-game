#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генерация иллюстраций «Смута. Хлеб и меч» через PlusVibe API (nano-banana-pro:white).

Ключ берётся из окружения HERMES_CUSTOM_PLUSVIBEAPI_RU_API_KEY (или PLUSVIBE_API_KEY).
Промпты — из artifacts/card-art-prompts.md (английские Prompt-блоки + общий суффикс).
Результат — assets/projector/art/{intro,r01..r10,end_coup,end_debt,end_bells,end_freedom}.png

Запуск:
  python3 artifacts/impl/gen_art.py --list            # что будет генерироваться
  python3 artifacts/impl/gen_art.py --only intro      # одна картинка (проба стиля)
  python3 artifacts/impl/gen_art.py                   # все 15
  python3 artifacts/impl/gen_art.py --resolution 2K   # 2K (та же цена 4.06 ₽)

Асинхронный контракт: POST /api/media/generate → {jobId}; GET /api/media/jobs/{id}
опрос каждые 3 с до 180 с; готовые URL скачиваются локально (проектор офлайн).
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROMPTS_MD = ROOT / "artifacts" / "card-art-prompts.md"
OUT_DIR = ROOT / "assets" / "projector" / "art"
API = "https://plusvibeapi.ru"
MODEL = "nano-banana-pro:white"

# порядок блоков «Prompt:» в md → имена файлов
NAMES = ["intro", "r01", "r02", "r03", "r04", "r05", "r06", "r07", "r08", "r09", "r10",
         "end_coup", "end_debt", "end_bells", "end_freedom"]


def api_key() -> str:
    k = os.environ.get("HERMES_CUSTOM_PLUSVIBEAPI_RU_API_KEY") or os.environ.get("PLUSVIBE_API_KEY")
    if not k:
        sys.exit("Нет ключа: задайте HERMES_CUSTOM_PLUSVIBEAPI_RU_API_KEY или PLUSVIBE_API_KEY")
    return k


def http_json(url: str, payload=None, key: str = ""):
    req = urllib.request.Request(url, data=json.dumps(payload).encode() if payload else None,
                                 headers={"Authorization": f"Bearer {key}",
                                          "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def parse_prompts() -> dict[str, str]:
    text = PROMPTS_MD.read_text(encoding="utf-8")
    suffix_m = re.search(r"Общий суффикс.*?:\s*\n`(.*?)`", text, re.S)
    suffix = " ".join(suffix_m.group(1).split()) if suffix_m else ""
    blocks = re.findall(r"Prompt:\s*`(.*?)`\s*\+\s*общий суффикс", text, re.S)
    if len(blocks) != len(NAMES):
        sys.exit(f"Ожидалось {len(NAMES)} Prompt-блоков в md, найдено {len(blocks)}")
    return {name: " ".join(b.split()) + ", " + suffix for name, b in zip(NAMES, blocks)}


def find_urls(obj) -> list[str]:
    """Достать URL картинок из произвольной формы ответа job."""
    urls = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, str) and re.match(r"https?://", v) and (
                    re.search(r"\.(png|jpe?g|webp)(\?|$)", v, re.I) or
                    "/media/" in v or "/results/" in v or
                    any(s in k.lower() for s in ("image", "url", "output", "result"))):
                urls.append(v)
            else:
                urls.extend(find_urls(v))
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, str) and re.match(r"https?://", v):
                urls.append(v)
            else:
                urls.extend(find_urls(v))
    return urls


def generate(name: str, prompt: str, key: str, resolution: str) -> Path:
    job = http_json(API + "/api/media/generate", {
        "model": MODEL, "prompt": prompt,
        "opts": {"mode": "text-to-image", "aspect_ratio": "1:1", "resolution": resolution},
    }, key)
    job_id = job.get("jobId") or job.get("job_id") or job.get("id")
    if not job_id:
        raise RuntimeError(f"{name}: нет jobId в ответе: {json.dumps(job, ensure_ascii=False)[:300]}")
    print(f"{name}: job {job_id}", flush=True)
    deadline = time.time() + 300
    last = None
    while time.time() < deadline:
        time.sleep(3)
        st = http_json(f"{API}/api/media/jobs/{job_id}", key=key)
        last = st
        status = str(st.get("status", "")).lower()
        if status in ("failed", "error", "cancelled"):
            raise RuntimeError(f"{name}: job failed: {json.dumps(st, ensure_ascii=False)[:300]}")
        urls = find_urls(st)
        if urls and status in ("succeeded", "success", "completed", "done", "finished", ""):
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            out = OUT_DIR / f"{name}.png"
            urllib.request.urlretrieve(urls[0], out)
            price = st.get("priceRub") or st.get("price_rub")
            print(f"{name}: сохранено {out} ({out.stat().st_size} байт" +
                  (f", {price} ₽" if price else "") + ")", flush=True)
            return out
    raise RuntimeError(f"{name}: таймаут 300 с, последний статус: {json.dumps(last, ensure_ascii=False)[:300]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="генерировать только эту картинку (имя из --list)")
    ap.add_argument("--resolution", default="2K", choices=["1K", "2K", "4K"])
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    prompts = parse_prompts()
    if args.list:
        for n, p in prompts.items():
            print(f"{n}: {p[:100]}…")
        return
    key = api_key()
    todo = [args.only] if args.only else list(prompts)
    failed = []
    for n in todo:
        if n not in prompts:
            sys.exit(f"Неизвестное имя: {n}")
        try:
            generate(n, prompts[n], key, args.resolution)
        except Exception as e:
            print(f"ОШИБКА {n}: {e}", flush=True)
            failed.append(n)
    if failed:
        sys.exit(f"Не сгенерировано: {', '.join(failed)}")
    print("Готово:", len(todo), "изображений в", OUT_DIR)


if __name__ == "__main__":
    main()