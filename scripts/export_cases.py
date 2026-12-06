"""Выгружает кейсы из content.PORTFOLIO в Mini App: webapp/cases.json + картинки.

Зачем: Mini App — статичный сайт на Netlify, Python-код бота ему недоступен.
Поэтому кейсы храним в одном месте (content.py), а для сайта делаем копию.

Запуск из папки бота:  python scripts/export_cases.py
После запуска заново загрузите папку webapp в Netlify.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from content import PORTFOLIO  # noqa: E402

WEBAPP_DIR = BASE_DIR / "webapp"
CASES_JSON = WEBAPP_DIR / "cases.json"
# Картинки кладём прямо в корень webapp, без подпапок: при загрузке через сайт
# Netlify папки могут «сплющиться», и пути img/... перестают работать.
IMG_PREFIX = "case-"
MAX_WIDTH = 1000  # для экрана телефона больше не нужно, а файл легче в 2–3 раза


def web_path(photo: str) -> str:
    """media/cases/x.jpg → case-x.jpg"""
    return IMG_PREFIX + Path(photo).name


def build_cases() -> List[Dict[str, Any]]:
    """Те же кейсы, но только поля, нужные Mini App, и пути к картинкам на сайте."""
    cases = []
    for case in PORTFOLIO:
        item = {
            "title": case["title"],
            "category": case["category"],
            "tagline": case.get("tagline", ""),
            "task": case.get("task", ""),
            "description": case["description"],
            "features": case.get("features", []),
            "result": case.get("result", ""),
            "stack": case.get("stack", ""),
            "url": case.get("url", ""),
            "calc_type": case.get("calc_type", ""),
            "cover": web_path(case["photo"]) if case.get("photo") else "",
            "gallery": [web_path(p) for p in case.get("gallery", [])],
            "gallery_label": case.get("gallery_label", ""),
        }
        cases.append(item)
    return cases


def copy_image(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if shutil.which("sips"):  # на macOS уменьшаем встроенной утилитой
        subprocess.run(
            ["sips", "--resampleWidth", str(MAX_WIDTH), "-s", "formatOptions", "75",
             str(src), "--out", str(dst)],
            check=True, capture_output=True,
        )
    else:  # на других системах просто копируем
        shutil.copyfile(src, dst)


def main() -> None:
    for case in PORTFOLIO:
        for photo in [case.get("photo"), *case.get("gallery", [])]:
            if photo:
                copy_image(BASE_DIR / photo, WEBAPP_DIR / web_path(photo))
    CASES_JSON.write_text(
        json.dumps(build_cases(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Готово: {len(PORTFOLIO)} кейсов → {CASES_JSON.relative_to(BASE_DIR)}")


if __name__ == "__main__":
    main()
