"""畫 packaging/app.ico：一台亮著綠燈的伺服器。需要 Pillow；.ico 已經進版控，要改圖案才需要重跑。

    python packaging/make_icon.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

BG, UNIT, LINE, LIGHT = (15, 110, 132, 255), (240, 248, 250, 255), (120, 160, 172, 255), (46, 190, 92, 255)
SIZES = [16, 24, 32, 48, 64, 128, 256]


def draw(size: int) -> Image.Image:
    s = size * 4  # 畫四倍大再縮小，小尺寸才不會糊
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=s * 0.2, fill=BG)
    for i in range(3 if size >= 32 else 2):
        n = 3 if size >= 32 else 2
        h, gap = (s * 0.66 - s * 0.05 * (n - 1)) / n, s * 0.05
        y = s * 0.17 + i * (h + gap)
        d.rounded_rectangle([s * 0.16, y, s * 0.84, y + h], radius=h * 0.25, fill=UNIT)
        r = h * 0.2
        d.ellipse([s * 0.70 - r, y + h / 2 - r, s * 0.70 + r, y + h / 2 + r], fill=LIGHT)
        if size >= 32:
            d.line([s * 0.25, y + h / 2, s * 0.52, y + h / 2], fill=LINE, width=max(4, int(h * 0.14)))
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    images = [draw(n) for n in SIZES]
    images[-1].save(Path(__file__).with_name("app.ico"), sizes=[(n, n) for n in SIZES], append_images=images[:-1])
