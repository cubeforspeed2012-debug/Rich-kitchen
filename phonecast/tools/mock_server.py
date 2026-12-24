"""Тестовый сервер без железа.

Поднимает PhoneCast с поддельным источником звука (чистый тон 440 Гц,
левый канал громче правого) и поддельной телеметрией. Нужен, чтобы
проверять интерфейс и аудиотракт где угодно — хоть на Linux, хоть с
ноутбука без NVIDIA.

Запуск:  python -m tools.mock_server
"""

from __future__ import annotations

import asyncio
import logging
import math
import struct
import threading
import time

from aiohttp import web

from server import app as app_module
from server.audio import AsyncFanout, StreamFormat
from server.config import Config

SAMPLE_RATE = 48000
CHANNELS = 2


class MockCapture:
    """Подделка AudioCapture: тот же интерфейс, синтезированный звук."""

    def __init__(self, on_chunk, chunk_ms: int = 10) -> None:
        self._on_chunk = on_chunk
        self._chunk_ms = chunk_ms
        self._frames = int(SAMPLE_RATE * chunk_ms / 1000)
        self._phase = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

        self.fmt = StreamFormat(SAMPLE_RATE, CHANNELS, 2 * CHANNELS)
        self.device_name = "Тестовый источник (тон 440 Гц)"
        self.error = None
        self.chunks_sent = 0
        self.overflows = 0
        self.peak_left = 0.0
        self.peak_right = 0.0

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        step = 2 * math.pi * 440.0 / SAMPLE_RATE
        period = self._chunk_ms / 1000.0
        next_at = time.perf_counter()

        while not self._stop.is_set():
            samples = []
            for _ in range(self._frames):
                value = math.sin(self._phase)
                self._phase += step
                if self._phase > 2 * math.pi:
                    self._phase -= 2 * math.pi
                samples.append(int(value * 9000))
                samples.append(int(value * 4500))

            chunk = struct.pack(f"<{len(samples)}h", *samples)
            self.chunks_sent += 1
            self.peak_left = 9000 / 32768
            self.peak_right = 4500 / 32768
            self._on_chunk(chunk)

            next_at += period
            delay = next_at - time.perf_counter()
            if delay > 0:
                self._stop.wait(delay)
            else:
                next_at = time.perf_counter()


class MockStats:
    """Подделка StatsCollector с правдоподобно «дышащими» числами."""

    def __init__(self) -> None:
        self.machine = {
            "os": "Windows 11",
            "hostname": "TEST-PC",
            "cpuName": "Intel64 Family 6 Model 183",
            "gpuName": "NVIDIA GeForce RTX 4070 Ti",
            "gpuBackend": "nvml",
            "cpuCores": 8,
            "cpuThreads": 16,
            "ramTotalMB": 32768,
            "cpuTempSource": "LibreHardwareMonitor",
        }
        self._t0 = time.time()

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass

    def latest(self) -> dict:
        t = time.time() - self._t0
        wave = (math.sin(t / 3) + 1) / 2
        load = 20 + wave * 70
        return {
            "ts": time.time(),
            "gpu": {
                "available": True,
                "name": self.machine["gpuName"],
                "backend": "nvml",
                "load": round(load, 1),
                "memLoad": round(load * 0.6, 1),
                "memUsedMB": round(2200 + wave * 6000),
                "memTotalMB": 12282,
                "tempC": round(45 + wave * 32, 1),
                "powerW": round(60 + wave * 190, 1),
                "powerLimitW": 285.0,
                "clockMHz": round(900 + wave * 1700),
                "memClockMHz": 10501,
                "fanPercent": round(30 + wave * 55),
                "throttle": ["лимит мощности"] if wave > 0.85 else [],
            },
            "cpu": {
                "available": True,
                "load": round(load * 0.8, 1),
                "cores": [
                    round(min(100, max(0, load * 0.8 + 30 * math.sin(t + i))), 1)
                    for i in range(16)
                ],
                "freqMHz": round(3000 + wave * 2200),
                "freqMaxMHz": 5400,
                "cpuTempC": round(42 + wave * 38, 1),
            },
            "ram": {
                "usedMB": round(12000 + wave * 9000),
                "totalMB": 32768,
                "load": round((12000 + wave * 9000) / 32768 * 100, 1),
            },
            "net": {"downMbps": round(wave * 420, 2), "upMbps": round(wave * 38, 2)},
            "disk": {"readMBps": round(wave * 900, 1), "writeMBps": round(wave * 310, 1)},
            "uptimeSec": round(93_600 + t),
        }


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    cfg = Config(port=8777, chunk_ms=10)

    application = app_module.build_app(cfg)
    application.on_startup.clear()
    application.on_cleanup.clear()

    async def on_startup(app: web.Application) -> None:
        loop = asyncio.get_running_loop()
        fanout = AsyncFanout(loop, cfg.max_queue_chunks)
        capture = MockCapture(fanout.publish, cfg.chunk_ms)
        app["fanout"] = fanout
        app["capture"] = capture
        app["stats"] = MockStats()
        capture.start()

    async def on_cleanup(app: web.Application) -> None:
        app["capture"].stop()

    application.on_startup.append(on_startup)
    application.on_cleanup.append(on_cleanup)

    print(f"Тестовый PhoneCast: http://127.0.0.1:{cfg.port}")
    web.run_app(application, host="0.0.0.0", port=cfg.port, print=None, access_log=None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
