"""PhoneCast — сервер.

Один процесс делает три вещи:
  1. отдаёт телефону веб-приложение (это и есть «приложение» на телефоне);
  2. гонит системный звук ПК сырым PCM по WebSocket;
  3. раз в секунду шлёт телеметрию GPU/CPU/памяти.

Запуск:  python -m server.app
"""

from __future__ import annotations

import argparse
import asyncio
import ipaddress
import json
import logging
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

from aiohttp import WSMsgType, web

from .audio import AsyncFanout, AudioCapture, StreamFormat
from .config import CONFIG, Config
from .stats import StatsCollector

log = logging.getLogger("phonecast")

WEB_ROOT = Path(__file__).resolve().parent.parent / "web"

# Эти файлы лежат в корне web/, но должны отдаваться с корня сайта,
# иначе браузер не признает PWA.
ROOT_FILES = {
    "manifest.webmanifest": "application/manifest+json",
    "sw.js": "application/javascript",
    "favicon.ico": "image/x-icon",
}


# ----------------------------------------------------------------------
# Сетевые помощники
# ----------------------------------------------------------------------
def primary_lan_ip() -> str:
    """IP, по которому машину видно в локальной сети."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("8.8.8.8", 80))  # пакет никуда не уходит, это UDP
        return probe.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        probe.close()


def all_lan_ips() -> list[str]:
    found: list[str] = []
    try:
        import psutil

        for addrs in psutil.net_if_addrs().values():
            for addr in addrs:
                if addr.family != socket.AF_INET:
                    continue
                try:
                    ip = ipaddress.ip_address(addr.address)
                except ValueError:
                    continue
                if ip.is_loopback or ip.is_link_local:
                    continue
                found.append(str(ip))
    except Exception:
        pass

    main = primary_lan_ip()
    if main not in found and main != "127.0.0.1":
        found.insert(0, main)
    elif main in found:
        found.remove(main)
        found.insert(0, main)
    return found


def setup_usb_mode(port: int) -> tuple[bool, str]:
    """`adb reverse` — телефон стучится на 127.0.0.1 и попадает на ПК по кабелю.

    Это и есть проводной режим: трафик идёт по USB, Wi-Fi не участвует вообще.
    """
    adb = shutil.which("adb")
    if not adb:
        return False, "adb не найден в PATH — проводной режим недоступен"

    kwargs = {
        "capture_output": True,
        "text": True,
        "timeout": 10,
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
    }
    try:
        devices = subprocess.run([adb, "devices"], **kwargs)  # type: ignore[arg-type]
        lines = [
            ln for ln in devices.stdout.splitlines()[1:] if ln.strip().endswith("device")
        ]
        if not lines:
            return False, "телефон не подключён (нужна отладка по USB)"

        result = subprocess.run(
            [adb, "reverse", f"tcp:{port}", f"tcp:{port}"], **kwargs  # type: ignore[arg-type]
        )
        if result.returncode != 0:
            return False, (result.stderr or result.stdout).strip()
        return True, f"кабель готов: на телефоне открой http://127.0.0.1:{port}"
    except Exception as exc:
        return False, str(exc)


# ----------------------------------------------------------------------
# HTTP / WebSocket
# ----------------------------------------------------------------------
async def handle_index(request: web.Request) -> web.StreamResponse:
    response = web.FileResponse(WEB_ROOT / "index.html")
    response.headers["Cache-Control"] = "no-cache"
    return response


async def handle_root_file(request: web.Request) -> web.StreamResponse:
    name = request.match_info["name"]
    if name not in ROOT_FILES:
        raise web.HTTPNotFound()
    path = WEB_ROOT / name
    if not path.exists():
        raise web.HTTPNotFound()
    return web.FileResponse(path, headers={"Content-Type": ROOT_FILES[name]})


def looks_like_same_machine(request: web.Request) -> bool:
    """Открыта ли страница в браузере на самом компьютере-источнике.

    Если да, звук пойдёт по кругу: сервер захватывает то, что играет на
    ПК, браузер это же играет обратно в ПК — и получается нарастающий вой.

    Отличить такой браузер от телефона, подключённого кабелем, по адресу
    нельзя: из-за `adb reverse` телефон тоже приходит с 127.0.0.1.
    Поэтому дополнительно смотрим на User-Agent — у мобильного браузера
    там всегда есть Android или Mobile.
    """
    remote = (request.remote or "").strip()
    if remote not in {"127.0.0.1", "::1", "localhost"}:
        return False
    agent = request.headers.get("User-Agent", "")
    return "Android" not in agent and "Mobile" not in agent


async def handle_info(request: web.Request) -> web.Response:
    app = request.app
    capture: AudioCapture = app["capture"]
    stats: StatsCollector = app["stats"]
    cfg: Config = app["config"]

    return web.json_response(
        {
            "server": {
                "version": "1.0.0",
                "startedAt": app["started_at"],
                "port": cfg.port,
                "chunkMs": cfg.chunk_ms,
                "addresses": all_lan_ips(),
                "sameMachine": looks_like_same_machine(request),
            },
            "machine": stats.machine,
            "audio": {
                "device": capture.device_name,
                "error": capture.error,
                "format": capture.fmt.as_dict() if capture.fmt else None,
                "listeners": app["fanout"].listener_count,
            },
        }
    )


async def handle_audio_ws(request: web.Request) -> web.WebSocketResponse:
    app = request.app
    capture: AudioCapture = app["capture"]
    fanout: AsyncFanout = app["fanout"]

    ws = web.WebSocketResponse(
        heartbeat=20.0,
        max_msg_size=0,
        compress=False,  # сжимать PCM бессмысленно и только добавит задержку
        autoping=True,
    )
    await ws.prepare(request)

    peer = request.remote
    if capture.fmt is None:
        await ws.send_json({"t": "error", "message": capture.error or "звук ещё не готов"})
        await ws.close()
        return ws

    await ws.send_json(
        {
            "t": "format",
            **capture.fmt.as_dict(),
            "chunkMs": app["config"].chunk_ms,
            "device": capture.device_name,
        }
    )

    sid, queue = fanout.subscribe()
    log.info("Слушатель подключён: %s (всего %d)", peer, fanout.listener_count)

    reader = asyncio.create_task(_drain_ws(ws))
    sent = 0
    try:
        while not ws.closed:
            chunk = await queue.get()
            await ws.send_bytes(chunk)
            sent += 1
    except (ConnectionResetError, asyncio.CancelledError):
        pass
    except Exception as exc:
        log.info("Слушатель %s отвалился: %s", peer, exc)
    finally:
        reader.cancel()
        fanout.unsubscribe(sid)
        log.info(
            "Слушатель отключён: %s (пакетов %d, выброшено %d, осталось %d)",
            peer,
            sent,
            fanout.dropped(sid),
            fanout.listener_count,
        )
    return ws


async def _drain_ws(ws: web.WebSocketResponse) -> None:
    """Вычитываем входящие сообщения, чтобы aiohttp замечал закрытие сокета."""
    try:
        async for msg in ws:
            if msg.type in (WSMsgType.CLOSE, WSMsgType.ERROR):
                break
    except Exception:
        pass


async def handle_stats_ws(request: web.Request) -> web.WebSocketResponse:
    app = request.app
    stats: StatsCollector = app["stats"]
    capture: AudioCapture = app["capture"]
    fanout: AsyncFanout = app["fanout"]
    cfg: Config = app["config"]

    ws = web.WebSocketResponse(heartbeat=25.0)
    await ws.prepare(request)

    await ws.send_json({"t": "machine", "machine": stats.machine})

    async def pump() -> None:
        interval = cfg.stats_interval_ms / 1000.0
        while not ws.closed:
            payload = stats.latest()
            payload["t"] = "stats"
            payload["audio"] = {
                "device": capture.device_name,
                "error": capture.error,
                "listeners": fanout.listener_count,
                "peakL": round(capture.peak_left, 3),
                "peakR": round(capture.peak_right, 3),
                "overflows": capture.overflows,
            }
            try:
                await ws.send_json(payload)
            except Exception:
                break
            await asyncio.sleep(interval)

    pumping = asyncio.create_task(pump())
    try:
        async for msg in ws:
            if msg.type is not WSMsgType.TEXT:
                continue
            try:
                data = json.loads(msg.data)
            except json.JSONDecodeError:
                continue
            # Замер круговой задержки: телефон шлёт свою метку, мы её
            # возвращаем как есть плюс своё время.
            if data.get("t") == "ping":
                await ws.send_json(
                    {"t": "pong", "id": data.get("id"), "serverMs": time.time() * 1000.0}
                )
    except Exception:
        pass
    finally:
        pumping.cancel()
    return ws


# ----------------------------------------------------------------------
# Сборка приложения
# ----------------------------------------------------------------------
def build_app(cfg: Config) -> web.Application:
    app = web.Application()
    app["config"] = cfg
    app["started_at"] = time.time()

    app.router.add_get("/", handle_index)
    app.router.add_get("/api/info", handle_info)
    app.router.add_get("/ws/audio", handle_audio_ws)
    app.router.add_get("/ws/stats", handle_stats_ws)
    app.router.add_get(
        "/{name:manifest.webmanifest|sw.js|favicon.ico}", handle_root_file
    )
    for folder in ("css", "js", "icons"):
        target = WEB_ROOT / folder
        if target.exists():
            app.router.add_static(f"/{folder}/", target, show_index=False)

    async def on_startup(application: web.Application) -> None:
        loop = asyncio.get_running_loop()
        fanout = AsyncFanout(loop, cfg.max_queue_chunks)
        application["fanout"] = fanout

        def on_format(fmt: StreamFormat) -> None:
            log.info("Формат потока: %s", fmt.as_dict())

        capture = AudioCapture(
            on_chunk=fanout.publish,
            on_format=on_format,
            chunk_ms=cfg.chunk_ms,
            force_mono=cfg.force_mono,
        )
        stats = StatsCollector(cfg.stats_interval_ms, cfg.use_lhm)
        application["capture"] = capture
        application["stats"] = stats

        capture.start()
        stats.start()

    async def on_cleanup(application: web.Application) -> None:
        application["capture"].stop()
        application["stats"].stop()

    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    return app


def print_banner(cfg: Config, usb: tuple[bool, str]) -> None:
    addresses = all_lan_ips()
    line = "─" * 58
    print()
    print(f"  ┌{line}┐")
    print("  │  PhoneCast — телефон как колонка и монитор железа        │")
    print(f"  └{line}┘")
    print()
    print("  По Wi-Fi (телефон в той же сети) открой на телефоне:")
    if addresses:
        for ip in addresses:
            print(f"      http://{ip}:{cfg.port}")
    else:
        print("      сетевых адресов не найдено — проверь, что Wi-Fi включён")
    print()
    ok, message = usb
    print(f"  По кабелю (USB): {'✓' if ok else '×'} {message}")
    print()
    print(f"  Размер пакета: {cfg.chunk_ms} мс · остановить: Ctrl+C")
    print()

    try:
        import qrcode  # ставится опционально

        if addresses:
            qr = qrcode.QRCode(border=1)
            qr.add_data(f"http://{addresses[0]}:{cfg.port}")
            qr.make(fit=True)
            qr.print_ascii(invert=True)
    except ImportError:
        print("  (поставь `pip install qrcode` — и адрес будет показан QR-кодом)")
        print()


def parse_args(argv: list[str]) -> Config:
    parser = argparse.ArgumentParser(
        prog="phonecast", description="Телефон как аудиовыход и монитор железа ПК"
    )
    parser.add_argument("--port", type=int, default=CONFIG.port, help="порт сервера")
    parser.add_argument("--host", default=CONFIG.host, help="интерфейс для прослушивания")
    parser.add_argument(
        "--chunk-ms",
        type=int,
        default=CONFIG.chunk_ms,
        help="длина аудиопакета в мс: 5 — минимум задержки, 20 — максимум стабильности",
    )
    parser.add_argument(
        "--queue",
        type=int,
        default=CONFIG.max_queue_chunks,
        help="глубина серверной очереди в пакетах",
    )
    parser.add_argument(
        "--mono", action="store_true", default=CONFIG.force_mono, help="слать моно"
    )
    parser.add_argument(
        "--no-usb",
        action="store_true",
        help="не настраивать adb reverse при старте",
    )
    parser.add_argument(
        "--no-lhm",
        action="store_true",
        help="не читать температуры из LibreHardwareMonitor",
    )
    parser.add_argument("--verbose", action="store_true", help="подробный лог")
    args = parser.parse_args(argv)

    cfg = Config(
        host=args.host,
        port=args.port,
        chunk_ms=args.chunk_ms,
        max_queue_chunks=args.queue,
        force_mono=args.mono,
        stats_interval_ms=CONFIG.stats_interval_ms,
        use_lhm=not args.no_lhm,
    )
    cfg.no_usb = args.no_usb  # type: ignore[attr-defined]
    cfg.verbose = args.verbose  # type: ignore[attr-defined]
    return cfg


def main(argv: list[str] | None = None) -> int:
    cfg = parse_args(sys.argv[1:] if argv is None else argv)

    logging.basicConfig(
        level=logging.DEBUG if getattr(cfg, "verbose", False) else logging.INFO,
        format="%(asctime)s  %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)

    usb = (False, "пропущено (--no-usb)")
    if not getattr(cfg, "no_usb", False):
        usb = setup_usb_mode(cfg.port)

    print_banner(cfg, usb)

    app = build_app(cfg)
    try:
        web.run_app(app, host=cfg.host, port=cfg.port, print=None, access_log=None)
    except OSError as exc:
        print(f"\n  Не удалось занять порт {cfg.port}: {exc}")
        print("  Запусти с другим портом:  python -m server.app --port 8900\n")
        return 1
    except KeyboardInterrupt:
        pass
    print("\n  PhoneCast остановлен.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
