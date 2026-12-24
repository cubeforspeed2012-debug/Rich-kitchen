"""Захват системного звука Windows через WASAPI loopback.

Берём то, что прямо сейчас играет в наушники/колонки по умолчанию,
и отдаём сырым PCM 16-bit — без кодека, без пережатия, без артефактов.

Сервер намеренно не делает со звуком ничего, кроме (при необходимости)
сведения многоканалки в стерео: вся обработка — эквалайзер, стерео-расширение,
ночной режим — живёт на телефоне, где её слышно и где её можно крутить вживую.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np

log = logging.getLogger("phonecast.audio")

try:  # pragma: no cover - зависит от платформы
    import pyaudiowpatch as pyaudio

    HAVE_PYAUDIO = True
except ImportError:  # pragma: no cover
    pyaudio = None  # type: ignore[assignment]
    HAVE_PYAUDIO = False


@dataclass
class StreamFormat:
    """Формат потока, который получает телефон."""

    sample_rate: int
    channels: int
    bytes_per_frame: int

    def as_dict(self) -> dict:
        return {
            "sampleRate": self.sample_rate,
            "channels": self.channels,
            "format": "pcm_s16le",
        }


class AudioCapture:
    """Поток захвата. Пишет готовые PCM-пакеты в колбэк `on_chunk`.

    Сам следит за устройством вывода: если переключить наушники на колонки
    (или наоборот), поток переоткроется на новом устройстве автоматически.
    """

    def __init__(
        self,
        on_chunk: Callable[[bytes], None],
        on_format: Callable[[StreamFormat], None],
        chunk_ms: int = 10,
        force_mono: bool = False,
    ) -> None:
        self._on_chunk = on_chunk
        self._on_format = on_format
        self._chunk_ms = max(2, chunk_ms)
        self._force_mono = force_mono

        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._pa = None
        self._stream = None
        self._device_key: Optional[str] = None

        self.fmt: Optional[StreamFormat] = None
        self.device_name: str = "—"
        self.error: Optional[str] = None

        # Диагностика: сколько пакетов ушло и сколько раз PortAudio
        # сообщил о переполнении своего входного буфера.
        self.chunks_sent = 0
        self.overflows = 0
        self.peak_left = 0.0
        self.peak_right = 0.0

    # ------------------------------------------------------------------
    # Жизненный цикл
    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._thread is not None:
            return
        self._thread = threading.Thread(
            target=self._run, name="phonecast-capture", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
            self._thread = None
        self._close_stream()
        if self._pa is not None:
            try:
                self._pa.terminate()
            except Exception:  # pragma: no cover
                pass
            self._pa = None

    # ------------------------------------------------------------------
    def _run(self) -> None:
        if not HAVE_PYAUDIO:
            self.error = (
                "Не установлен PyAudioWPatch. Выполни: pip install -r requirements.txt"
            )
            log.error(self.error)
            return

        try:
            self._pa = pyaudio.PyAudio()
        except Exception as exc:  # pragma: no cover
            self.error = f"Не удалось инициализировать аудио: {exc}"
            log.exception("PyAudio init failed")
            return

        while not self._stop.is_set():
            try:
                device = self._find_loopback_device()
            except Exception as exc:
                self.error = f"Не найдено устройство вывода: {exc}"
                log.warning(self.error)
                self._stop.wait(2.0)
                continue

            key = f"{device['index']}:{device['name']}"
            if key != self._device_key or self._stream is None:
                self._close_stream()
                try:
                    self._open_stream(device)
                    self._device_key = key
                    self.error = None
                except Exception as exc:
                    self.error = f"Не удалось открыть поток: {exc}"
                    log.exception("open stream failed")
                    self._stop.wait(2.0)
                    continue

            # Поток живёт в колбэке PortAudio; здесь только присматриваем
            # за тем, что он не умер и что устройство вывода не сменилось.
            self._stop.wait(1.0)
            if self._stream is not None and not self._stream.is_active():
                log.warning("Поток захвата встал — переоткрываю")
                self._close_stream()

        self._close_stream()

    # ------------------------------------------------------------------
    def _find_loopback_device(self) -> dict:
        assert self._pa is not None
        api = self._pa.get_host_api_info_by_type(pyaudio.paWASAPI)
        speakers = self._pa.get_device_info_by_index(api["defaultOutputDevice"])

        if speakers.get("isLoopbackDevice"):
            return speakers

        # У WASAPI для каждого выхода есть парное loopback-устройство
        # с тем же именем — ищем его.
        for loopback in self._pa.get_loopback_device_info_generator():
            if speakers["name"] in loopback["name"]:
                return loopback

        raise RuntimeError(
            f"нет loopback для устройства «{speakers['name']}»"
        )

    def _open_stream(self, device: dict) -> None:
        assert self._pa is not None

        rate = int(device["defaultSampleRate"])
        in_channels = int(device["maxInputChannels"])
        out_channels = 1 if self._force_mono else min(2, in_channels)

        frames = max(32, int(rate * self._chunk_ms / 1000))

        self._in_channels = in_channels
        self._out_channels = out_channels

        self.fmt = StreamFormat(
            sample_rate=rate,
            channels=out_channels,
            bytes_per_frame=2 * out_channels,
        )
        self.device_name = str(device["name"])

        self._stream = self._pa.open(
            format=pyaudio.paInt16,
            channels=in_channels,
            rate=rate,
            frames_per_buffer=frames,
            input=True,
            input_device_index=int(device["index"]),
            stream_callback=self._callback,
        )

        log.info(
            "Захват: %s | %d Гц | %d→%d кан. | пакет %d кадров (%d мс)",
            self.device_name,
            rate,
            in_channels,
            out_channels,
            frames,
            self._chunk_ms,
        )
        self._on_format(self.fmt)

    def _close_stream(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop_stream()
                self._stream.close()
            except Exception:  # pragma: no cover
                pass
            self._stream = None
        self._device_key = None

    # ------------------------------------------------------------------
    def _callback(self, in_data, frame_count, time_info, status):  # noqa: ANN001
        if status:
            self.overflows += 1

        try:
            payload = self._shape(in_data)
        except Exception:  # pragma: no cover
            log.exception("Ошибка обработки пакета")
            return (None, pyaudio.paContinue)

        self.chunks_sent += 1
        self._on_chunk(payload)
        return (None, pyaudio.paContinue)

    def _shape(self, raw: bytes) -> bytes:
        """Привести пакет к стерео (или моно) 16-bit без лишних копий."""
        src = self._in_channels
        dst = self._out_channels

        if src == dst:
            self._measure(raw, dst)
            return raw

        samples = np.frombuffer(raw, dtype=np.int16)
        frames = samples.reshape(-1, src)

        if dst == 1:
            # Среднее по всем каналам: считаем в int32, чтобы не улететь
            # за границы int16 при сложении.
            mixed = frames.astype(np.int32).mean(axis=1)
            out = mixed.astype(np.int16)
        elif src > 2:
            # Многоканалка (5.1 / 7.1) → стерео по стандартной схеме ITU:
            # L = FL + 0.707·C + 0.707·SL, R = FR + 0.707·C + 0.707·SR.
            f = frames.astype(np.float32)
            left = f[:, 0]
            right = f[:, 1]
            if src >= 3:
                left = left + 0.707 * f[:, 2]
                right = right + 0.707 * f[:, 2]
            if src >= 5:
                left = left + 0.707 * f[:, 4]
                right = right + 0.707 * f[:, min(5, src - 1)]
            stacked = np.stack([left, right], axis=1) * 0.6
            out = np.clip(stacked, -32768, 32767).astype(np.int16)
        else:  # src == 1, dst == 2
            out = np.repeat(frames, 2, axis=1).astype(np.int16)

        data = out.tobytes()
        self._measure(data, dst)
        return data

    def _measure(self, data: bytes, channels: int) -> None:
        """Пиковый уровень для индикатора на телефоне. Считаем дёшево:
        только модуль максимума, и только по одному пакету из четырёх."""
        if self.chunks_sent % 4:
            return
        samples = np.frombuffer(data, dtype=np.int16)
        if samples.size == 0:
            return
        if channels == 2 and samples.size >= 2:
            frames = samples.reshape(-1, 2)
            self.peak_left = float(np.abs(frames[:, 0]).max()) / 32768.0
            self.peak_right = float(np.abs(frames[:, 1]).max()) / 32768.0
        else:
            peak = float(np.abs(samples).max()) / 32768.0
            self.peak_left = self.peak_right = peak


class AsyncFanout:
    """Раздача пакетов подписчикам с защитой от «медленного» клиента.

    Аудио-колбэк PortAudio живёт в своём потоке, а сокеты — в цикле asyncio.
    Мост между ними — `loop.call_soon_threadsafe`: колбэк не блокируется
    ни на миллисекунду, а в цикле пакет раскладывается по очередям клиентов.

    У каждого клиента очередь своя. Если он не успевает — выбрасываем самые
    старые пакеты, а не копим задержку: лучше один щелчок, чем звук, уехавший
    на три секунды от картинки.
    """

    def __init__(self, loop: "asyncio.AbstractEventLoop", max_chunks: int) -> None:
        self._loop = loop
        self._max = max(2, max_chunks)
        self._subs: dict[int, "asyncio.Queue[bytes]"] = {}
        self._dropped: dict[int, int] = {}
        self._next_id = 1

    # -- сторона клиента (цикл asyncio) --------------------------------
    def subscribe(self) -> tuple[int, "asyncio.Queue[bytes]"]:
        sid = self._next_id
        self._next_id += 1
        queue: "asyncio.Queue[bytes]" = asyncio.Queue()
        self._subs[sid] = queue
        self._dropped[sid] = 0
        return sid, queue

    def unsubscribe(self, sid: int) -> None:
        self._subs.pop(sid, None)
        self._dropped.pop(sid, None)

    def dropped(self, sid: int) -> int:
        return self._dropped.get(sid, 0)

    @property
    def listener_count(self) -> int:
        return len(self._subs)

    # -- сторона аудио-потока ------------------------------------------
    def publish(self, chunk: bytes) -> None:
        if not self._subs:
            return
        try:
            self._loop.call_soon_threadsafe(self._deliver, chunk)
        except RuntimeError:
            # Цикл уже закрыт — сервер выключается.
            pass

    def _deliver(self, chunk: bytes) -> None:
        for sid, queue in self._subs.items():
            overflow = queue.qsize() - self._max
            if overflow >= 0:
                for _ in range(overflow + 1):
                    try:
                        queue.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                self._dropped[sid] += overflow + 1
            queue.put_nowait(chunk)
