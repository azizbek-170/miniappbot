"""Logo va tovar rasmlarini PIL bilan generatsiya qiladi (internet kerak emas)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

LIME = (209, 254, 23)


def _font(size):
    for n in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default()


def logo(path: Path):
    im = Image.new("RGB", (512, 512), (10, 10, 11))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((24, 24, 488, 488), 110, fill=LIME)
    f = _font(330)
    d.text((256, 236), "S", font=f, fill=(10, 10, 11), anchor="mm")
    d.polygon([(330, 96), (400, 96), (292, 420), (222, 420)], fill=LIME)  # diagonal kesim
    d.text((256, 440), "SOTUVK", font=_font(44), fill=(10, 10, 11), anchor="mm")
    im.save(path)


SHAPES = {
    "shirt": [[(30, 28), (42, 22), (50, 30), (58, 22), (70, 28), (88, 46), (80, 56), (72, 48), (72, 88), (28, 88), (28, 48), (20, 56), (12, 46)]],
    "suit": [[(30, 24), (42, 18), (50, 28), (58, 18), (70, 24), (88, 50), (82, 60), (72, 52), (72, 90), (28, 90), (28, 52), (18, 60), (12, 50)]],
    "coat": [[(30, 20), (42, 14), (50, 24), (58, 14), (70, 20), (88, 52), (82, 88), (74, 88), (74, 96), (26, 96), (26, 88), (18, 88), (12, 52)]],
    "pants": [[(32, 12), (68, 12), (72, 92), (54, 92), (50, 42), (46, 92), (28, 92)]],
    "shoe": [[(10, 62), (10, 46), (30, 44), (40, 56), (62, 58), (90, 70), (90, 80), (10, 80)]],
    "belt": [[(6, 44), (94, 44), (94, 56), (6, 56)]],
    "wallet": [[(16, 30), (84, 30), (84, 72), (16, 72)]],
    "scarf": [[(24, 14), (76, 14), (76, 66), (68, 92), (56, 70), (46, 70), (40, 92), (24, 66)]],
    "watch": [[(42, 6), (58, 6), (58, 94), (42, 94)]],
}


def product(kind: str, color, path: Path, label=""):
    S = 8
    im = Image.new("RGB", (800, 800))
    d = ImageDraw.Draw(im)
    for y in range(800):  # qorong'i gradient fon
        k = y / 800
        d.line([(0, y), (800, y)], fill=(int(24 - 10 * k), int(24 - 10 * k), int(27 - 10 * k)))
    d.ellipse((120, 120, 680, 680), fill=(30, 30, 34))
    sc = lambda pts: [(x * S, y * S) for x, y in pts]
    dark = tuple(max(0, c - 40) for c in color)
    light = tuple(min(255, c + 45) for c in color)
    for poly in SHAPES[kind]:
        d.polygon(sc(poly), fill=color, outline=dark)
    if kind == "shirt":
        d.polygon(sc([(42, 22), (50, 36), (58, 22), (50, 27)]), fill=(235, 235, 235))
        for y in (44, 56, 68, 80):
            d.ellipse((49 * S, y * S, 51 * S, (y + 2) * S), fill=light)
    elif kind in ("suit", "coat"):
        d.polygon(sc([(42, 18), (50, 64), (58, 18), (50, 28)]), fill=(232, 232, 232) if kind == "suit" else dark)
        d.line(sc([(42, 18), (47, 52), (50, 64)]), fill=dark, width=5)
        d.line(sc([(58, 18), (53, 52), (50, 64)]), fill=dark, width=5)
        if kind == "suit":
            d.polygon(sc([(48, 30), (52, 30), (54, 58), (50, 64), (46, 58)]), fill=LIME)
        for y in (68, 78):
            d.ellipse((49 * S, y * S, 52 * S, (y + 3) * S), fill=light)
    elif kind == "pants":
        d.rectangle((32 * S, 12 * S, 68 * S, 18 * S), fill=dark)
        d.line(sc([(50, 42), (50, 92)]), fill=dark, width=3)
    elif kind == "shoe":
        d.rectangle((10 * S, 78 * S, 90 * S, 86 * S), fill=(235, 235, 235))
        for x in (20, 26, 32):
            d.line(sc([(x, 47), (x + 8, 57)]), fill=light, width=4)
    elif kind == "belt":
        d.rounded_rectangle((42 * S, 36 * S, 58 * S, 64 * S), 14, outline=(212, 175, 55), width=10)
    elif kind == "wallet":
        d.line(sc([(20, 36), (80, 36), (80, 68), (20, 68), (20, 36)]), fill=light, width=3)
        d.polygon(sc([(16, 30), (84, 30), (50, 52)]), fill=dark)
        d.ellipse((47 * S, 49 * S, 53 * S, 55 * S), fill=(212, 175, 55))
    elif kind == "scarf":
        for x in range(30, 74, 8):
            d.line(sc([(x, 14), (x, 66)]), fill=dark, width=4)
    elif kind == "watch":
        d.ellipse((26 * S, 26 * S, 74 * S, 74 * S), fill=(212, 175, 55))
        d.ellipse((30 * S, 30 * S, 70 * S, 70 * S), fill=(18, 18, 20))
        d.line(sc([(50, 50), (50, 36)]), fill=LIME, width=6)
        d.line(sc([(50, 50), (60, 54)]), fill=(240, 240, 240), width=5)
    d.text((400, 760), label or "SOTUVK", font=_font(26), fill=(120, 120, 126), anchor="mm")
    im.save(path)
