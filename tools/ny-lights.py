"""Вечерняя кухня с гирляндой: прозрачный слой поверх фото для первого экрана.
Ложится на любой цвет фасадов, потому что размер кадра тот же (1125×1362).

Запуск:  python3 tools/ny-lights.py
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "assets/img/ny/kitchen-lights.webp"
W, H = 1125, 1362
K = 2
# точки крепления под карнизом: дальняя стена, угол, правая стена
HOOKS = [(212, 398), (322, 410), (434, 424), (548, 438), (664, 450), (746, 424), (824, 400)]
wire = Image.new("L", (W * K, H * K))
dr = ImageDraw.Draw(wire)
bulbs = []
for (x0, y0), (x1, y1) in zip(HOOKS, HOOKS[1:]):
    n = 40
    drop = 46 if x1 - x0 > 90 else 36
    pts = [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n + drop * (1 - (2 * i / n - 1) ** 2)) for i in range(n + 1)]
    dr.line([(x * K, y * K) for x, y in pts], fill=255, width=3)
    m = 5 if x1 - x0 > 90 else 4
    bulbs += [pts[round((i + .5) * n / m)] for i in range(m)]


def dots(r, blur):
    im = Image.new("L", (W * K, H * K))
    q = ImageDraw.Draw(im)
    for x, y in bulbs:
        y += 5
        q.ellipse([(x - r) * K, (y - r * 1.25) * K, (x + r) * K, (y + r * 1.25) * K], fill=255)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(blur * K))
    a = np.asarray(im.resize((W, H), Image.LANCZOS)).astype(float) / 255
    return a / a.max() if blur else a


core, halo, wash = dots(3.6, 0), dots(5, 7), dots(8, 60)
line = np.asarray(wire.resize((W, H), Image.LANCZOS)).astype(float) / 255

# сумерки: темнее к краям, у гирлянды почти нет
yy, xx = np.mgrid[0:H, 0:W]
far = np.clip(np.hypot((xx - 520) / 700, (yy - 560) / 760), 0, 1)
dusk = (.16 + .30 * far) * (1 - .8 * wash)

rgb = np.zeros((H, W, 3))
alpha = np.zeros((H, W))


def over(color, a):
    """слой поверх уже собранного"""
    global rgb, alpha
    na = a + alpha * (1 - a)
    c = np.array(color, float)
    rgb = np.where(na[..., None] > 0, (c * a[..., None] + rgb * (alpha * (1 - a))[..., None]) / np.maximum(na, 1e-6)[..., None], 0)
    alpha = na


over((14, 22, 48), dusk)
over((255, 178, 84), wash * .30)
over((34, 44, 40), line * .8)
over((255, 176, 78), halo * .62)
over((255, 240, 205), core)
OUT.parent.mkdir(exist_ok=True)
Image.fromarray(np.dstack([rgb, alpha * 255]).clip(0, 255).astype("uint8"), "RGBA").save(OUT, quality=94, method=6)
print(OUT.stat().st_size // 1024, "KB")
