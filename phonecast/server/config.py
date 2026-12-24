"""Настройки PhoneCast-сервера.

Менять можно либо прямо здесь, либо через аргументы командной строки
(`python -m server.app --help`), либо через переменные окружения PHONECAST_*.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ[name])
    except (KeyError, ValueError):
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "да"}


@dataclass
class Config:
    # --- Сеть ---------------------------------------------------------
    host: str = os.environ.get("PHONECAST_HOST", "0.0.0.0")
    port: int = _env_int("PHONECAST_PORT", 8777)

    # --- Аудио --------------------------------------------------------
    # Длина одного пакета в миллисекундах. Меньше = ниже задержка,
    # но больше пакетов в секунду. 5 мс — агрессивно (USB),
    # 10 мс — универсально, 20 мс — для слабого Wi-Fi.
    chunk_ms: int = _env_int("PHONECAST_CHUNK_MS", 10)

    # Сколько пакетов держать в очереди на сервере, если клиент не успевает.
    # При переполнении выбрасываются самые старые — звук «догоняет» реальное
    # время вместо того, чтобы копить задержку.
    max_queue_chunks: int = _env_int("PHONECAST_QUEUE", 24)

    # Отправлять моно вместо стерео (вдвое меньше трафика).
    force_mono: bool = _env_bool("PHONECAST_MONO", False)

    # --- Телеметрия ---------------------------------------------------
    stats_interval_ms: int = _env_int("PHONECAST_STATS_MS", 1000)

    # Пытаться читать температуру CPU/материнки из LibreHardwareMonitor,
    # если он запущен (Windows не отдаёт эти данные никак иначе).
    use_lhm: bool = _env_bool("PHONECAST_LHM", True)


CONFIG = Config()
