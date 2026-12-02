"""
Extract: скачивает землетрясения из USGS API и сохраняет ответ в файл.

Что делает скрипт по шагам:
1. Читает настройки из config.json (регион, даты).
2. Спрашивает у USGS, сколько событий подходит (счётчик).
3. Если событий больше лимита — останавливается с понятной ошибкой.
4. Скачивает сами данные.
5. Сохраняет ответ как есть в папку data/raw/.

Запуск (из папки проекта, с включённым .venv):
    python src/extract.py
"""

import json                      # чтобы читать и записывать JSON-файлы
from datetime import datetime    # чтобы поставить время в имя файла
from pathlib import Path         # удобная работа с путями к файлам

import requests                  # библиотека для запросов в интернет


# ---------- Пути ----------
# __file__ — это путь к этому файлу (src/extract.py).
# .parent.parent — поднимаемся на две ступеньки вверх: к папке проекта.
PROJECT_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = PROJECT_DIR / "config.json"
RAW_DIR = PROJECT_DIR / "data" / "raw"

# ---------- Адреса USGS ----------
BASE_URL = "https://earthquake.usgs.gov/fdsnws/event/1"
COUNT_URL = f"{BASE_URL}/count"   # только считает события
QUERY_URL = f"{BASE_URL}/query"   # отдаёт сами события

MAX_EVENTS = 20000     # больше этого USGS за один запрос не отдаёт
TIMEOUT_SECONDS = 60   # сколько ждать ответа, прежде чем сдаться


def load_config() -> dict:
    """Читает настройки из config.json и возвращает их как словарь."""
    with open(CONFIG_FILE, encoding="utf-8") as f:
        return json.load(f)


def build_params(config: dict) -> dict:
    """Собирает параметры запроса — то, что раньше стояло в ссылке после '?'."""
    params = {
        "format": "geojson",
        "starttime": config["start_time"],
        "endtime": config["end_time"],
        "minlatitude": config["min_latitude"],
        "maxlatitude": config["max_latitude"],
        "minlongitude": config["min_longitude"],
        "maxlongitude": config["max_longitude"],
    }
    # Фильтр по силе добавляем, только если он задан (не null в config.json).
    if config.get("min_magnitude") is not None:
        params["minmagnitude"] = config["min_magnitude"]
    return params


def count_events(params: dict) -> int:
    """Спрашивает у USGS, сколько событий подходит под параметры."""
    response = requests.get(COUNT_URL, params=params, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()           # если ошибка (например 400 или 500) — остановиться
    return response.json()["count"]


def fetch_events(params: dict) -> dict:
    """Скачивает сами события. Возвращает ответ целиком (GeoJSON как словарь)."""
    response = requests.get(QUERY_URL, params=params, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def save_raw(data: dict, config: dict) -> Path:
    """Сохраняет ответ как есть в data/raw/ и возвращает путь к файлу."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)   # создать папку, если её нет

    # Имя файла: какие даты скачали + когда скачали.
    # Пример: earthquakes_2025-08-23_2025-12-01_20261203-013000.json
    downloaded_at = datetime.now().strftime("%Y%m%d-%H%M%S")
    filename = f"earthquakes_{config['start_time']}_{config['end_time']}_{downloaded_at}.json"
    path = RAW_DIR / filename

    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return path


def main() -> None:
    config = load_config()
    params = build_params(config)

    print("Считаю события...")
    total = count_events(params)
    print(f"Подходит событий: {total}")

    if total >= MAX_EVENTS:
        # Ровно 20000 тоже опасно: непонятно, всё ли пришло.
        raise SystemExit(
            f"Событий {total}, а лимит USGS {MAX_EVENTS}. "
            "Уменьши период в config.json или качай порциями."
        )

    print("Скачиваю данные...")
    data = fetch_events(params)
    received = len(data["features"])
    print(f"Получено событий: {received}")

    path = save_raw(data, config)
    print(f"Сохранено в файл: {path}")


# Этот блок запускает main(), только когда файл запущен напрямую
# (python src/extract.py), а не когда его импортируют из другого файла.
if __name__ == "__main__":
    main()