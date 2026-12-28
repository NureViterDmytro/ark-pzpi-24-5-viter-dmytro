import json
import os
import random
import statistics
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Dict, List, Tuple

CONFIG_FILE = "iot_config.json"

DEFAULT_CONFIG: Dict = {
    "server_url": "http://127.0.0.1:8000",
    "device_id": 1,
    "telemetry_interval_sec": 3.0,
    "presence_threshold_cm": 12.0,
    "servo_min_angle": 0,
    "servo_max_angle": 180,
    "cells_count": 6,
    "simulation_mode": True,
}

def load_config() -> Dict:
    """Завантажує конфігурацію пристрою з JSON-файлу або створює дефолтну."""
    if not os.path.exists(CONFIG_FILE):
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    merged = DEFAULT_CONFIG.copy()
    merged.update(data)
    return merged


def save_config(config: Dict) -> None:
    """Зберігає поточну конфігурацію пристрою в JSON-файл."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def update_setting(config: Dict, key: str, raw_value: str) -> Tuple[bool, str]:
    """Валідує та оновлює окремий параметр налаштувань IoT-клієнта."""
    if key not in DEFAULT_CONFIG:
        return False, f"Невідомий параметр: '{key}'."

    try:
        if key in ("device_id", "servo_min_angle", "servo_max_angle", "cells_count"):
            val = int(raw_value)
            if key == "cells_count" and val < 2:
                return False, "Кількість комірок має бути не менше 2."
            if key == "device_id" and val < 1:
                return False, "device_id має бути >= 1."
        elif key in ("telemetry_interval_sec", "presence_threshold_cm"):
            val = float(raw_value)
            if val <= 0:
                return False, "Значення має бути більшим за 0."
        elif key == "simulation_mode":
            val = raw_value.lower() in ("true", "1", "yes", "так")
        else:
            val = raw_value.rstrip("/")
    except ValueError:
        return False, f"Некоректний тип значення для параметра '{key}'."

    config[key] = val
    save_config(config)
    return True, f"Параметр '{key}' оновлено: {val}"


def reset_config() -> Dict:
    """Скидає налаштування до заводських значень."""
    cfg = DEFAULT_CONFIG.copy()
    save_config(cfg)
    return cfg


def calculate_servo_angle(cell_index: int, config: Dict) -> int:
    """
    Розраховує цільовий кут повороту сервоприводу покажчика для обраної комірки.
    Формула лінійної інтерполяції між servo_min_angle та servo_max_angle.
    """
    cells = config["cells_count"]
    min_a = config["servo_min_angle"]
    max_a = config["servo_max_angle"]

    clamped_cell = max(1, min(cell_index, cells))
    step = (max_a - min_a) / (cells - 1)
    return round(min_a + (clamped_cell - 1) * step)


def filter_sensor_readings(readings: List[float]) -> Dict:
    """
    Фільтрує сирі показники ультразвукового датчика відстані (см):
    - обчислює середнє арифметичне (ковзне середнє);
    - обчислює медіану для відсікання викидів;
    - оцінює стандартне відхилення (рівень шуму).
    """
    if not readings:
        return {"mean_cm": 0.0, "median_cm": 0.0, "noise_std": 0.0}

    mean_val = round(sum(readings) / len(readings), 2)
    median_val = round(statistics.median(readings), 2)
    std_val = round(statistics.pstdev(readings), 2) if len(readings) > 1 else 0.0
    return {
        "mean_cm": mean_val,
        "median_cm": median_val,
        "noise_std": std_val,
    }


def detect_item_presence(readings: List[float], threshold_cm: float) -> Tuple[bool, Dict]:
    """Визначає наявність предмета у комірці за відфільтрованою медіаною."""
    stats = filter_sensor_readings(readings)
    is_present = stats["median_cm"] <= threshold_cm
    return is_present, stats


def generate_sensor_sample(present: bool = True, count: int = 5) -> List[float]:
    """Генерує серію сирих показників датчика з реалістичним шумом."""
    base = 7.5 if present else 24.0
    samples = [round(base + random.uniform(-1.5, 1.5), 2) for _ in range(count)]
    # Додаємо один випадковий шумний викид, щоб показати роботу медіанного фільтра
    samples[random.randint(0, count - 1)] = round(base + random.choice([-6.0, 14.0]), 2)
    return samples

def http_request(method: str, url: str, payload: Dict = None) -> Tuple[int, str]:
    data = None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")
    except Exception as e:
        return 0, f"Помилка з'єднання із сервером: {e}"


def send_device_state(config: Dict, new_state: str, is_online: bool = True) -> None:
    url = f"{config['server_url']}/api/v1/devices/{config['device_id']}/state"
    code, body = http_request("PATCH", url, {"current_state": new_state, "is_online": is_online})
    print(f"  [API PATCH state -> {new_state}] HTTP {code}: {body}")


def send_telemetry(config: Dict, event_type: str, payload_data: Dict) -> None:
    url = f"{config['server_url']}/api/v1/telemetry/"
    body = {
        "device_id": config["device_id"],
        "run_id": None,
        "event_type": event_type,
        "payload_json": json.dumps(payload_data, ensure_ascii=False),
    }
    code, resp = http_request("POST", url, body)
    print(f"  [API POST telemetry ({event_type})] HTTP {code}: {resp}")

def print_menu():
    print("\n=== SyncBot IoT Client (ESP32 Simulator) ===")
    print("1. Показати поточні налаштування")
    print("2. Змінити параметр налаштувань")
    print("3. Скинути налаштування до заводських")
    print("4. Тест бізнес-логіки: розрахунок кута сервоприводу для комірки")
    print("5. Тест бізнес-логіки: фільтрація датчика та детекція предмета")
    print("6. Запустити цикл наведення та відправки телеметрії на сервер")
    print("0. Вихід")


def main():
    config = load_config()
    while True:
        print_menu()
        choice = input("Оберіть дію: ").strip()

        if choice == "1":
            print("\nПоточна конфігурація (iot_config.json):")
            print(json.dumps(config, ensure_ascii=False, indent=2))

        elif choice == "2":
            print("Доступні ключі:", ", ".join(DEFAULT_CONFIG.keys()))
            key = input("Введіть назву параметра: ").strip()
            val = input("Введіть нове значення: ").strip()
            ok, msg = update_setting(config, key, val)
            print(("OK: " if ok else "ПОМИЛКА: ") + msg)

        elif choice == "3":
            config = reset_config()
            print("Налаштування скинуто до заводських значень.")

        elif choice == "4":
            try:
                cell = int(input(f"Введіть номер комірки (1..{config['cells_count']}): ").strip())
                angle = calculate_servo_angle(cell, config)
                print(f"-> Комірка #{cell} відповідає куту сервоприводу: {angle}°")
            except ValueError:
                print("Помилка: введіть ціле число.")

        elif choice == "5":
            mode = input("Імітувати предмет у комірці? (1 - так, 0 - ні): ").strip()
            present_flag = mode != "0"
            raw = generate_sensor_sample(present=present_flag, count=5)
            is_present, stats = detect_item_presence(raw, config["presence_threshold_cm"])
            print(f"Сирі показники (см): {raw}")
            print(f"Відфільтровані метрики: {stats}")
            print(f"Поріг спрацювання: {config['presence_threshold_cm']} см")
            print(f"Результат детекції: {'ПРЕДМЕТ ПРИСУТНІЙ' if is_present else 'КОМІРКА ПОРОЖНЯ'}")

        elif choice == "6":
            try:
                cell = int(input(f"Цільова комірка (1..{config['cells_count']}): ").strip())
            except ValueError:
                cell = 1
            angle = calculate_servo_angle(cell, config)
            raw = generate_sensor_sample(present=True, count=5)
            is_present, stats = detect_item_presence(raw, config["presence_threshold_cm"])

            print(f"\n[IoT] Старт виконання: комірка #{cell}, кут сервоприводу = {angle}°")
            send_device_state(config, "pointing")
            time.sleep(0.5)
            send_telemetry(
                config,
                event_type="position_update",
                payload_data={
                    "cell": cell,
                    "servo_angle_deg": angle,
                    "sensor_stats": stats,
                    "item_present": is_present,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            )
            time.sleep(0.5)
            send_device_state(config, "idle")
            send_telemetry(
                config,
                event_type="completed",
                payload_data={"cell": cell, "status": "ok"},
            )

        elif choice == "0":
            print("Роботу IoT-клієнта завершено.")
            break
        else:
            print("Невідома команда, спробуйте ще раз.")


if __name__ == "__main__":
    main()