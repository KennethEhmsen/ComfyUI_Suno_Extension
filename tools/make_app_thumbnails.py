"""Template-browser pictures for the App Mode workflows (run: python tools/make_app_thumbnails.py).

Draws a SongForge-styled preview of each app (its form fields and players) from the
workflow's own linearData, into example_workflows/<name>.jpg. Needs Pillow and the Inter font
(falls back to DejaVu Sans).
"""
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
import sys  # noqa: E402
sys.path.insert(0, str(ROOT))
from suno_ext.nodes import NODE_CLASS_MAPPINGS as M  # noqa: E402
DIR = ROOT / "example_workflows"
W, H = 1200, 840
BG = (17, 19, 25)
PANEL = (27, 30, 39)
FIELD = (36, 40, 52)
TEXT = (236, 238, 243)
MUTED = (150, 156, 172)
ORANGE, MAGENTA = (255, 122, 26), (226, 51, 140)

FONT_DIRS = ("/usr/share/fonts/opentype/inter", "C:/Windows/Fonts")


def font(weight: str, size: int):
    for d in FONT_DIRS:
        p = Path(d) / f"Inter-{weight}.otf"
        if p.exists():
            return ImageFont.truetype(str(p), size)
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if weight == "Bold" else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default()


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def waveform(img, box, glow=True):
    x0, y0, x1, y1 = box
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    mid, amp, n = (y0 + y1) / 2, (y1 - y0) / 2, 90
    pts = []
    for i in range(n + 1):
        t = i / n
        env = math.sin(math.pi * t) ** 1.5
        pts.append((x0 + (x1 - x0) * t, mid - amp * env * math.sin(t * math.pi * 7) * (0.6 + 0.4 * math.sin(t * 13))))
    for i in range(n):
        d.line([pts[i], pts[i + 1]], fill=lerp(ORANGE, MAGENTA, i / n) + (255,), width=7)
    if glow:
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(10)))
    img.alpha_composite(layer)


def bars(d, box, seed):
    x0, y0, x1, y1 = box
    n = 46
    bw = (x1 - x0) / n
    for i in range(n):
        h = (0.25 + 0.75 * abs(math.sin(i * 0.7 + seed) * math.cos(i * 0.23 + seed * 2))) * (y1 - y0)
        c = lerp(ORANGE, MAGENTA, i / n)
        cy = (y0 + y1) / 2
        d.rounded_rectangle([x0 + i * bw + 2, cy - h / 2, x0 + (i + 1) * bw - 2, cy + h / 2], radius=3, fill=c)


def widget_values(node):
    """Widget name -> value, skipping the hidden control_after_generate entries."""
    names = []
    for group in ("required", "optional"):
        for name, (typ, *rest) in M[node["type"]].INPUT_TYPES().get(group, {}).items():
            opts = rest[0] if rest else {}
            if opts.get("forceInput"):
                continue
            names.append(name)
            if opts.get("control_after_generate"):
                names.append(name + "__control")
    return dict(zip(names, node["widgets_values"]))


def label_of(name):
    return name.replace("_", " ").capitalize()


def draw(path: Path):
    wf = json.loads(path.read_text(encoding="utf-8"))
    nodes = {n["id"]: n for n in wf["nodes"]}
    lin = wf["extra"]["linearData"]
    backend = "Suno" if path.name.startswith("suno") else "Mozart"
    title = " ".join(path.stem.split("-")[3:]).title().replace("Api", "API")

    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    # soft color wash top-left
    wash = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(wash).ellipse([-300, -380, 700, 380], fill=ORANGE + (40,))
    ImageDraw.Draw(wash).ellipse([500, -420, 1500, 300], fill=MAGENTA + (30,))
    img.alpha_composite(wash.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(img)

    waveform(img, (48, 46, 188, 116))
    d = ImageDraw.Draw(img)
    d.text((212, 40), title, font=font("Bold", 52), fill=TEXT)
    d.text((214, 104), f"SongForge  ·  {backend} app", font=font("Medium", 26), fill=MUTED)

    # form panel
    px0, py0, px1, py1 = 48, 170, 610, 800
    d.rounded_rectangle([px0, py0, px1, py1], radius=22, fill=PANEL)
    y = py0 + 26
    fields = lin["inputs"]
    small, lab = font("Medium", 20), font("SemiBold", 22)
    for nid, widget, *_ in fields:
        value = widget_values(nodes[nid]).get(widget, "")
        if y + 32 + (44 if isinstance(value, bool) else 50) > py1 - 96:
            break
        d.text((px0 + 26, y), label_of(widget), font=lab, fill=TEXT)
        y += 32
        if isinstance(value, bool):
            on = value
            d.rounded_rectangle([px0 + 26, y, px0 + 86, y + 30], radius=15, fill=lerp(ORANGE, MAGENTA, .5) if on else FIELD)
            cx = px0 + 71 if on else px0 + 41
            d.ellipse([cx - 11, y + 4, cx + 11, y + 26], fill=TEXT)
            y += 44
        else:
            text = str(value).replace("\n", " ")
            text = text if len(text) < 44 else text[:42] + "…"
            d.rounded_rectangle([px0 + 26, y, px1 - 26, y + 36], radius=10, fill=FIELD)
            d.text((px0 + 40, y + 7), text, font=small, fill=MUTED)
            y += 50
    # run button
    by = py1 - 76
    grad = Image.new("RGBA", (px1 - px0 - 52, 52))
    gd = ImageDraw.Draw(grad)
    for x in range(grad.width):
        gd.line([(x, 0), (x, 52)], fill=lerp(ORANGE, MAGENTA, x / grad.width) + (255,))
    mask = Image.new("L", grad.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, grad.width - 1, 51], radius=14, fill=255)
    img.paste(grad, (px0 + 26, by), mask)
    d = ImageDraw.Draw(img)
    f = font("Bold", 26)
    tw = d.textlength("Run", font=f)
    d.text((px0 + 26 + (grad.width - tw) / 2, by + 10), "Run", font=f, fill=(255, 255, 255))

    # players
    outs = [nodes[o] for o in lin["outputs"] if nodes[o]["type"].endswith(("LoadAudio", "LoadStem"))]
    qx0, qx1 = 650, 1152
    y = 170
    for k, node in enumerate(outs[:3]):
        d.rounded_rectangle([qx0, y, qx1, y + 170], radius=22, fill=PANEL)
        d.ellipse([qx0 + 26, y + 26, qx0 + 82, y + 82], fill=lerp(ORANGE, MAGENTA, .4))
        d.polygon([(qx0 + 47, y + 40), (qx0 + 47, y + 68), (qx0 + 70, y + 54)], fill=(255, 255, 255))
        vals = widget_values(node)
        name = vals.get("label") or f"Song {vals.get('song', k + 1)}"
        d.text((qx0 + 100, y + 30), str(name).capitalize(), font=font("SemiBold", 26), fill=TEXT)
        d.text((qx0 + 100, y + 62), str(vals.get("format", "audio")), font=font("Medium", 20), fill=MUTED)
        bars(d, (qx0 + 26, y + 100, qx1 - 26, y + 150), k * 1.7 + len(title))
        y += 190
    if not outs:
        d.rounded_rectangle([qx0, y, qx1, y + 300], radius=22, fill=PANEL)
        for i, line in enumerate(("Signed in", "Credits left", "Plan")):
            d.text((qx0 + 30, y + 30 + i * 80), line, font=font("Medium", 22), fill=MUTED)
            d.rounded_rectangle([qx0 + 30, y + 62 + i * 80, qx1 - 30 - i * 90, y + 80 + i * 80], radius=9,
                                fill=lerp(ORANGE, MAGENTA, i / 3))
    img.convert("RGB").save(path.with_suffix(".jpg"), quality=88)
    print("wrote", path.with_suffix(".jpg").name)


if __name__ == "__main__":
    for p in sorted(DIR.glob("*-app-*.json")):
        draw(p)
