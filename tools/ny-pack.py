"""Готовит рендер гирлянды для сайта: свечение лампочек и сжатие в webp.

Запуск:  python3 tools/ny-pack.py рендер.png assets/img/ny/имя.webp
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

src, dst = sys.argv[1:3]
im = Image.open(src).convert("RGBA")
W, H = im.size
r = int(sys.argv[3]) if len(sys.argv) > 3 else 9
dots = Image.new("L", (W, H))
q = ImageDraw.Draw(dots)
for x, y in json.load(open(src + ".json")):
    q.ellipse([x * W - r, y * H - r, x * W + r, y * H + r], fill=255)
g = np.asarray(dots.filter(ImageFilter.GaussianBlur(r * 1.7))).astype(float) / 255
g = np.clip(g / max(g.max(), 1e-6), 0, 1)[..., None] * .6
a = np.asarray(im).astype(float) / 255
rgb, al = a[..., :3], a[..., 3:]
warm = np.array([1, .66, .28])
pre = rgb * al
pre = pre + warm * g * (1 - pre)          # осветление, как от настоящей лампы
al2 = al + g * (1 - al)
out = np.where(al2 > 0, pre / np.maximum(al2, 1e-6), 0)
Image.fromarray((np.dstack([out, al2]).clip(0, 1) * 255).round().astype("uint8"), "RGBA").save(dst, quality=84, alpha_quality=90, method=6)
print(dst, W, H)
