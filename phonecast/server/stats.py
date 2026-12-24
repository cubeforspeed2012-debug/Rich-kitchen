"""Сбор телеметрии: GPU (NVIDIA), CPU, память, диск, сеть, температуры.

Главный принцип — ничего не делать дорого. GPU читается через NVML
(это прямой вызов в драйвер, без запуска процессов), CPU — через psutil
в неблокирующем режиме. Опрос раз в секунду стоит доли процента ядра.
"""

from __future__ import annotations

import logging
import platform
import shutil
import subprocess
import threading
import time
from typing import Any, Optional

log = logging.getLogger("phonecast.stats")

try:
    import psutil

    HAVE_PSUTIL = True
except ImportError:  # pragma: no cover
    psutil = None  # type: ignore[assignment]
    HAVE_PSUTIL = False

try:
    import pynvml

    HAVE_NVML = True
except ImportError:  # pragma: no cover
    pynvml = None  # type: ignore[assignment]
    HAVE_NVML = False


def _text(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


class GpuReader:
    """NVIDIA GPU. Сначала пробуем NVML, при неудаче — nvidia-smi."""

    def __init__(self) -> None:
        self.available = False
        self.backend = "none"
        self.name = "—"
        self._handle = None
        self._smi: Optional[str] = None
        self._init()

    def _init(self) -> None:
        if HAVE_NVML:
            try:
                pynvml.nvmlInit()
                if pynvml.nvmlDeviceGetCount() > 0:
                    self._handle = pynvml.nvmlDeviceGetHandleByIndex(0)
                    self.name = _text(pynvml.nvmlDeviceGetName(self._handle))
                    self.available = True
                    self.backend = "nvml"
                    log.info("GPU через NVML: %s", self.name)
                    return
            except Exception as exc:
                log.info("NVML недоступен (%s), пробую nvidia-smi", exc)

        smi = shutil.which("nvidia-smi")
        if smi:
            self._smi = smi
            self.available = True
            self.backend = "nvidia-smi"
            self.name = self._smi_query("name") or "NVIDIA GPU"
            log.info("GPU через nvidia-smi: %s", self.name)

    # ------------------------------------------------------------------
    def _smi_query(self, fields: str) -> Optional[str]:
        if not self._smi:
            return None
        try:
            out = subprocess.run(
                [
                    self._smi,
                    f"--query-gpu={fields}",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=4,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            if out.returncode == 0:
                return out.stdout.strip().splitlines()[0].strip()
        except Exception as exc:  # pragma: no cover
            log.debug("nvidia-smi failed: %s", exc)
        return None

    def read(self) -> dict:
        if not self.available:
            return {"available": False, "name": "GPU не найден"}

        if self.backend == "nvml":
            return self._read_nvml()
        return self._read_smi()

    def _read_nvml(self) -> dict:
        h = self._handle
        data: dict[str, Any] = {"available": True, "name": self.name, "backend": "nvml"}

        def safe(fn, default=None):
            try:
                return fn()
            except Exception:
                return default

        util = safe(lambda: pynvml.nvmlDeviceGetUtilizationRates(h))
        if util is not None:
            data["load"] = float(util.gpu)
            data["memLoad"] = float(util.memory)

        mem = safe(lambda: pynvml.nvmlDeviceGetMemoryInfo(h))
        if mem is not None:
            data["memUsedMB"] = round(mem.used / 1048576)
            data["memTotalMB"] = round(mem.total / 1048576)

        data["tempC"] = safe(
            lambda: float(pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU))
        )
        power = safe(lambda: pynvml.nvmlDeviceGetPowerUsage(h))
        if power is not None:
            data["powerW"] = round(power / 1000.0, 1)
        limit = safe(lambda: pynvml.nvmlDeviceGetEnforcedPowerLimit(h))
        if limit is not None:
            data["powerLimitW"] = round(limit / 1000.0, 1)

        data["clockMHz"] = safe(
            lambda: float(pynvml.nvmlDeviceGetClockInfo(h, pynvml.NVML_CLOCK_GRAPHICS))
        )
        data["memClockMHz"] = safe(
            lambda: float(pynvml.nvmlDeviceGetClockInfo(h, pynvml.NVML_CLOCK_MEM))
        )
        data["fanPercent"] = safe(lambda: float(pynvml.nvmlDeviceGetFanSpeed(h)))

        # Почему карта сбрасывает частоты: это самое полезное поле
        # для ответа на вопрос «у меня всё нормально?».
        reasons = safe(lambda: pynvml.nvmlDeviceGetCurrentClocksThrottleReasons(h))
        if reasons is not None:
            data["throttle"] = self._throttle_names(int(reasons))

        return data

    @staticmethod
    def _throttle_names(mask: int) -> list[str]:
        if not mask or mask == getattr(pynvml, "nvmlClocksThrottleReasonGpuIdle", 1):
            return []
        table = [
            ("nvmlClocksThrottleReasonSwPowerCap", "лимит мощности"),
            ("nvmlClocksThrottleReasonHwSlowdown", "аппаратный сброс"),
            ("nvmlClocksThrottleReasonHwThermalSlowdown", "перегрев"),
            ("nvmlClocksThrottleReasonSwThermalSlowdown", "тепловой лимит"),
            ("nvmlClocksThrottleReasonHwPowerBrakeSlowdown", "просадка питания"),
            ("nvmlClocksThrottleReasonSyncBoost", "sync boost"),
        ]
        found = []
        for attr, label in table:
            bit = getattr(pynvml, attr, None)
            if bit and mask & bit:
                found.append(label)
        return found

    def _read_smi(self) -> dict:
        fields = (
            "utilization.gpu,utilization.memory,memory.used,memory.total,"
            "temperature.gpu,power.draw,power.limit,clocks.gr,clocks.mem,fan.speed"
        )
        raw = self._smi_query(fields)
        data: dict[str, Any] = {
            "available": True,
            "name": self.name,
            "backend": "nvidia-smi",
        }
        if not raw:
            return data

        parts = [p.strip() for p in raw.split(",")]
        keys = [
            "load",
            "memLoad",
            "memUsedMB",
            "memTotalMB",
            "tempC",
            "powerW",
            "powerLimitW",
            "clockMHz",
            "memClockMHz",
            "fanPercent",
        ]
        for key, value in zip(keys, parts):
            try:
                data[key] = float(value)
            except ValueError:
                data[key] = None
        return data


class LhmReader:
    """Температуры CPU/материнки из LibreHardwareMonitor, если он запущен.

    Windows не отдаёт температуру процессора обычным программам — её знает
    только драйвер. LibreHardwareMonitor публикует свои данные в WMI,
    и если он открыт, мы их просто читаем. Нет — показываем прочерк.
    """

    NAMESPACE = "root/LibreHardwareMonitor"

    def __init__(self, enabled: bool) -> None:
        self.available = False
        self._conn = None
        if not enabled or platform.system() != "Windows":
            return
        try:
            import wmi  # type: ignore[import-not-found]

            self._conn = wmi.WMI(namespace=self.NAMESPACE)
            self._conn.Sensor()  # проверочный запрос
            self.available = True
            log.info("LibreHardwareMonitor подключён — температуры CPU доступны")
        except Exception as exc:
            log.debug("LHM недоступен: %s", exc)

    def read(self) -> dict:
        if not self.available or self._conn is None:
            return {}
        try:
            result: dict[str, Any] = {}
            for sensor in self._conn.Sensor():
                if sensor.SensorType != "Temperature":
                    continue
                name = (sensor.Name or "").lower()
                value = float(sensor.Value)
                if "package" in name or "cpu" in name:
                    result.setdefault("cpuTempC", round(value, 1))
                elif "motherboard" in name or "system" in name:
                    result.setdefault("boardTempC", round(value, 1))
            return result
        except Exception:  # pragma: no cover
            self.available = False
            return {}


class StatsCollector:
    """Фоновый сборщик. Держит последний снимок, отдаёт его по запросу."""

    def __init__(self, interval_ms: int = 1000, use_lhm: bool = True) -> None:
        self._interval = max(0.2, interval_ms / 1000.0)
        self._gpu = GpuReader()
        self._lhm = LhmReader(use_lhm)
        self._snapshot: dict[str, Any] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._last_net: Optional[tuple[float, int, int]] = None
        self._last_disk: Optional[tuple[float, int, int]] = None

        self.machine = self._describe_machine()

    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._thread is not None:
            return
        if HAVE_PSUTIL:
            psutil.cpu_percent(percpu=True)  # «прогрев» счётчика
        self._thread = threading.Thread(
            target=self._run, name="phonecast-stats", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None

    def latest(self) -> dict:
        with self._lock:
            return dict(self._snapshot)

    # ------------------------------------------------------------------
    def _run(self) -> None:
        while not self._stop.is_set():
            started = time.monotonic()
            try:
                snapshot = self._collect()
            except Exception:  # pragma: no cover
                log.exception("Сбой сбора телеметрии")
                snapshot = {"error": "сбой сбора телеметрии"}
            with self._lock:
                self._snapshot = snapshot
            elapsed = time.monotonic() - started
            self._stop.wait(max(0.05, self._interval - elapsed))

    def _collect(self) -> dict:
        now = time.time()
        data: dict[str, Any] = {"ts": now, "gpu": self._gpu.read()}

        if not HAVE_PSUTIL:
            data["cpu"] = {"available": False}
            return data

        cores = psutil.cpu_percent(percpu=True)
        freq = psutil.cpu_freq()
        cpu: dict[str, Any] = {
            "available": True,
            "load": round(sum(cores) / len(cores), 1) if cores else 0.0,
            "cores": [round(c, 1) for c in cores],
            "freqMHz": round(freq.current) if freq else None,
            "freqMaxMHz": round(freq.max) if freq and freq.max else None,
        }
        cpu.update(self._lhm.read())
        data["cpu"] = cpu

        vm = psutil.virtual_memory()
        data["ram"] = {
            "usedMB": round(vm.used / 1048576),
            "totalMB": round(vm.total / 1048576),
            "load": round(vm.percent, 1),
        }

        try:
            net = psutil.net_io_counters()
            if self._last_net is not None:
                t0, rx0, tx0 = self._last_net
                dt = max(1e-3, now - t0)
                data["net"] = {
                    "downMbps": round((net.bytes_recv - rx0) * 8 / dt / 1e6, 2),
                    "upMbps": round((net.bytes_sent - tx0) * 8 / dt / 1e6, 2),
                }
            self._last_net = (now, net.bytes_recv, net.bytes_sent)
        except Exception:  # pragma: no cover
            pass

        try:
            disk = psutil.disk_io_counters()
            if disk is not None:
                if self._last_disk is not None:
                    t0, r0, w0 = self._last_disk
                    dt = max(1e-3, now - t0)
                    data["disk"] = {
                        "readMBps": round((disk.read_bytes - r0) / dt / 1048576, 1),
                        "writeMBps": round((disk.write_bytes - w0) / dt / 1048576, 1),
                    }
                self._last_disk = (now, disk.read_bytes, disk.write_bytes)
        except Exception:  # pragma: no cover
            pass

        try:
            battery = psutil.sensors_battery()
            if battery is not None:
                data["battery"] = {
                    "percent": round(battery.percent),
                    "plugged": bool(battery.power_plugged),
                }
        except Exception:  # pragma: no cover
            pass

        data["uptimeSec"] = round(now - psutil.boot_time())
        return data

    # ------------------------------------------------------------------
    def _describe_machine(self) -> dict:
        info: dict[str, Any] = {
            "os": f"{platform.system()} {platform.release()}",
            "hostname": platform.node(),
            "cpuName": platform.processor() or platform.machine(),
            "gpuName": self._gpu.name,
            "gpuBackend": self._gpu.backend,
            "cpuTempSource": "LibreHardwareMonitor" if self._lhm.available else None,
        }
        if HAVE_PSUTIL:
            info["cpuCores"] = psutil.cpu_count(logical=False)
            info["cpuThreads"] = psutil.cpu_count(logical=True)
            info["ramTotalMB"] = round(psutil.virtual_memory().total / 1048576)
        return info
