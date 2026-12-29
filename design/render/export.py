"""Renders -> WebP do site. Uso: python export.py <pasta dos renders> <frontend/src/assets>"""
import os, sys
from PIL import Image

SRC, DST = sys.argv[1], sys.argv[2]
GREEN = (16, 37, 30)  # --green
LAYERS = ["monitor", "notebook", "teclado", "smartphone", "headset"]


WARM = {"smartphone", "headset"}  # cenas claras: o fundo cinza vira bege
GAIN = (1.10, 1.035, 0.915)


def warm(image):
    return Image.merge("RGB", [c.point(lambda v, g=g: min(255, round(v * g))) for c, g in zip(image.split(), GAIN)])


def save(image, path, quality):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    image.save(path, "WEBP", quality=quality, method=6, alpha_quality=95)


for kind in LAYERS:
    for suffix, name in (("", kind), ("-c", f"{kind}-contact")):
        source = f"{SRC}/k-{kind}{suffix}.png"
        if os.path.exists(source):
            save(Image.open(source), f"{DST}/stack/{name}.webp", 86)

for kind in LAYERS:
    source = f"{SRC}/s-{kind}.png"
    if not os.path.exists(source):
        continue
    image = Image.open(source).convert("RGB")
    if kind in WARM:
        image = warm(image)
    width, height = image.size
    save(image, f"{DST}/stage/{kind}.webp", 82)
    save(image.resize((width // 2, height // 2), Image.LANCZOS), f"{DST}/stage/{kind}-sm.webp", 80)

# film/000..055 são posições iguais no percurso; extra/xNNNNN já trazem a posição u no nome.
frames = {}
for name in sorted(os.listdir(f"{SRC}/film")):
    frames[round(int(name[:3]) / 55 * 10000)] = f"{SRC}/film/{name}"
if os.path.isdir(f"{SRC}/extra"):
    for name in sorted(os.listdir(f"{SRC}/extra")):
        frames[int(name[1:6])] = f"{SRC}/extra/{name}"

# Celular: recorte vertical com o mesmo foco de PORTRAIT em HeadsetFilm.tsx.
FOCUS = [0.48, 0.54, 0.63, 0.5]
CROP = 0.62


def focus(u):
    stop = min(2, int(u * 3))
    t = u * 3 - stop
    t = t * t * (3 - 2 * t)
    return FOCUS[stop] + (FOCUS[stop + 1] - FOCUS[stop]) * t


for position in sorted(frames):
    frame = Image.open(frames[position]).convert("RGBA")
    flat = Image.new("RGBA", frame.size, GREEN + (255,))
    flat.alpha_composite(frame)
    flat = flat.convert("RGB")
    save(flat, f"{DST}/film/{position:05d}.webp", 78)
    left = round((focus(position / 10000) - CROP / 2) * flat.width)
    save(flat.crop((left, 0, left + round(CROP * flat.width), flat.height)), f"{DST}/film/sm-{position:05d}.webp", 72)
