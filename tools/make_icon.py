from __future__ import annotations
from pathlib import Path
from PIL import Image, ImageDraw

PINK = (236, 72, 153)
PINK_DARK = (190, 24, 93)
WHITE = (255, 255, 255)
GREY = (251, 207, 232)

def draw(size):
    scale = 8
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22), fill=PINK)
    d.rounded_rectangle([int(s * 0.035)] * 2 + [s - int(s * 0.035)] * 2,
                        radius=int(s * 0.19), outline=PINK_DARK, width=int(s * 0.012))
    # note sheet
    d.rounded_rectangle([int(s*0.24), int(s*0.20), int(s*0.70), int(s*0.76)],
                        radius=int(s*0.04), fill=WHITE)
    # folded corner
    d.polygon([(int(s*0.58), int(s*0.20)), (int(s*0.70), int(s*0.32)), (int(s*0.58), int(s*0.32))],
              fill=GREY)
    # lines
    d.rectangle([int(s*0.32), int(s*0.42), int(s*0.62), int(s*0.47)], fill=PINK)
    d.rectangle([int(s*0.32), int(s*0.53), int(s*0.56), int(s*0.58)], fill=GREY)
    d.rectangle([int(s*0.32), int(s*0.64), int(s*0.50), int(s*0.69)], fill=GREY)
    # pencil
    d.rectangle([int(s*0.66), int(s*0.44), int(s*0.82), int(s*0.54)], fill=PINK_DARK)
    d.polygon([(int(s*0.66), int(s*0.44)), (int(s*0.58), int(s*0.58)),
               (int(s*0.66), int(s*0.54))], fill=GREY)
    return img.resize((size, size), Image.LANCZOS)

def main():
    root = Path(__file__).resolve().parent.parent
    assets = root / "assets"
    assets.mkdir(exist_ok=True)
    master = draw(1024)
    master.save(assets / "quicknote.ico", sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
    (root / "docs").mkdir(exist_ok=True)
    master.resize((256,256), Image.LANCZOS).save(root / "docs" / "icon.png")
    print("icon written")

if __name__ == "__main__":
    main()
