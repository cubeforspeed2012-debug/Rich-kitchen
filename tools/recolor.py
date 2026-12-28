#!/usr/bin/env python3
"""Готовит картинки для примерки цвета: перекрашивает фасады на фото
реальной кухни и корпус решётки. Свет и тени фото сохраняются.

Запуск:  python3 tools/recolor.py
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "assets/img"
OUT = IMG / "v2"
OUT.mkdir(exist_ok=True)

lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - .055)
hexrgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
LUM = np.array([.2126, .7152, .0722])


def mask(size, polys, holes=(), blur=.8):
    S = 3
    m = Image.new("L", (size[0] * S, size[1] * S), 0)
    d = ImageDraw.Draw(m)
    for p in polys:
        d.polygon([(x * S, y * S) for x, y in p], fill=255)
    for p in holes:
        d.polygon([(x * S, y * S) for x, y in p], fill=0)
    m = m.resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(m, float)[..., None] / 255


def recolor(a, m, target, ref, keep=.25, gain=1.0):
    """a — фото в линейном свете; ref — яркость, при которой виден чистый цвет."""
    lum = (a @ LUM)[..., None]
    tint = a / np.maximum(lum, 1e-4)
    tint = tint / np.maximum((tint @ LUM)[..., None], 1e-4)
    shade = (lum / ref) ** .82 * gain
    # мягкое плечо: светлые фасады под подсветкой не выбиваются в белое
    top = 1 / float(lin(target).max())
    lim = max(1.12, min(top * .93, 1.9))
    knee = lim * .72
    over = np.clip(shade - knee, 0, None)
    shade = np.where(shade > knee, knee + (lim - knee) * (1 - np.exp(-over / (lim - knee))), shade)
    new = lin(target)[None, None] * shade * (1 - keep + keep * tint)
    return a * (1 - m) + new * m


def save(a, path, width, q=80):
    im = Image.fromarray((np.clip(srgb(np.clip(a, 0, 1)), 0, 1) * 255 + .5).astype("uint8"))
    if width and im.width > width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.save(path, quality=q, method=6)


# ---------- кухня ----------
FACADES = {
    "teseya": "#C6BBA9", "mokkachino": "#A98A70", "teseya-mokka": "#6B5142",
    "kashemir": "#DBCDB8", "kapuchino": "#B99B7B", "glina": "#8D847A",
}


def kitchen():
    im = Image.open(IMG / "projects/kitchen-corner-led.jpg").convert("RGB")
    size = im.size
    # с варочной панели и ручки духовки ещё не сняли плёнку: закрываем её
    d = ImageDraw.Draw(im)
    patch = Image.new("L", size, 0)
    ImageDraw.Draw(patch).polygon([(223, 846), (384, 834), (428, 866), (226, 894)], fill=255)
    film = Image.new("L", size, 0)
    ImageDraw.Draw(film).polygon([(290, 822), (360, 820), (430, 850), (428, 872), (226, 897), (222, 845)], fill=255)
    a = np.asarray(im, float) / 255
    # столешница вокруг панели
    top = np.array([.70, .72, .69])
    fm = np.asarray(film.filter(ImageFilter.GaussianBlur(2)), float)[..., None] / 255
    yy = np.linspace(0, 1, size[1])[:, None, None]
    back = a[790:812, 300:420].mean((0, 1))
    cnt = np.where(np.arange(size[1])[:, None, None] < 838, back, top)
    a = a * (1 - fm) + cnt * fm
    pm = np.asarray(patch.filter(ImageFilter.GaussianBlur(1)), float)[..., None] / 255
    xx = np.arange(size[0])[None, :, None]
    glass = np.array([.055, .058, .062]) + .05 * np.clip((xx - 300) / 130, 0, 1)
    a = a * (1 - pm) + glass * pm
    hm = Image.new("L", size, 0)
    ImageDraw.Draw(hm).polygon([(0, 884), (186, 868), (187, 896), (0, 914)], fill=255)
    hm = np.asarray(hm.filter(ImageFilter.GaussianBlur(1.5)), float)[..., None] / 255
    y = np.arange(size[1])[:, None, None]
    line = np.where(abs(y - (900 - xx * .085)) < 5, .33, .05)
    a = a * (1 - hm) + line * hm

    # в стекле духовки отражается фотограф: гасим
    gl = Image.new("L", size, 0)
    ImageDraw.Draw(gl).polygon([(20, 912), (188, 896), (190, 1022), (20, 1040)], fill=255)
    gl = np.asarray(gl.filter(ImageFilter.GaussianBlur(9)), float)[..., None] / 255
    a = a * (1 - gl * .85) + np.array([.05, .05, .055]) * gl * .85

    a = lin(a)
    # фото тёмное: поднимаем экспозицию, света прижимаем
    a = a * 2.15
    a = a * (1 + a / 2.4) / (1 + a)

    polys = [
        [(0, 72), (203, 128), (211, 497), (0, 480)],
        [(0, 667), (216, 667), (220, 815), (0, 829)],
        [(0, 1098), (225, 1055), (232, 1216), (223, 1264), (0, 1330)],
        [(205, 179), (656, 288), (833, 181), (829, 357), (657, 420), (208, 353)],
        [(208, 353), (657, 420), (829, 357), (828, 373), (660, 431), (208, 366)],
        [(210, 385), (672, 447), (828, 402), (817, 694), (668, 685), (408, 687), (376, 677), (217, 675), (214, 572)],
        [(221, 914), (638, 868), (643, 1078), (647, 1106), (228, 1190)],
        [(636, 868), (652, 868), (809, 930), (800, 1224), (643, 1106)],
        [(834, 158), (1100, 0), (1125, 0), (1125, 1362), (1040, 1362), (799, 1232), (808, 916), (826, 417)],
    ]
    holes = [[(213, 571), (424, 580), (424, 603), (213, 600)]]
    m = mask(size, polys, holes)
    lum = a @ LUM
    ref = np.median(lum[m[..., 0] > .9]) * 1.06
    save(a, OUT / "kitchen-original.webp", 1125)
    for k, h in FACADES.items():
        save(recolor(a, m, hexrgb(h), ref, keep=.12), OUT / f"kitchen-{k}.webp", 1125)


# ---------- решётка: белый корпус перекрашиваем целиком ----------
GRILLE = {"white": None, "blue": "#3F6BAF", "navy": "#0E2447", "steel": "#98A6BC", "graphite": "#33363B", "bronze": "#7A5A40"}


def grille():
    im = Image.open(IMG / "grille-single.jpg").convert("RGB")
    a = lin(np.asarray(im, float) / 255)
    body = [(134, 86), (147, 80), (912, 155), (915, 165), (915, 560), (905, 574), (156, 660), (134, 655)]
    save(a, OUT / "grille-white.webp", 1000)
    m = mask(im.size, [body], blur=.7)
    ref = .80
    for k, h in GRILLE.items():
        if h:
            save(recolor(a, m, hexrgb(h), ref, keep=.1), OUT / f"grille-{k}.webp", 1000)


if __name__ == "__main__":
    kitchen()
    grille()
