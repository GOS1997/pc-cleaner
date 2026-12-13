"""Draw the app icon (assets/icon.ico, icon.icns for the Mac, icon.png): blue rounded square, white broom and sparkle.
Run once: python tools\\make_icon.py"""
import os

from PIL import Image, ImageDraw

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
S = 1024


def draw():
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # vertical blue gradient in a rounded square
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    for y in range(S):
        f = y / S
        gd.line([(0, y), (S, y)], fill=(int(11 + 0 * f), int(92 - 50 * f), int(255 - 120 * f), 255))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([40, 40, S - 40, S - 40], radius=220, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    w = (255, 255, 255, 255)
    # broom handle
    d.line([(600, 200), (470, 500)], fill=w, width=70)
    # broom head
    d.polygon([(300, 520), (680, 520), (720, 640), (260, 640)], fill=w)
    d.polygon([(260, 660), (720, 660), (760, 840), (220, 840)], fill=(255, 255, 255, 235))
    for x in (330, 420, 510, 600, 690):
        d.line([(x - 20, 700), (x - 30, 840)], fill=(30, 90, 230, 255), width=14)
    # sparkle
    cx, cy, r = 770, 300, 95
    d.polygon([(cx, cy - r), (cx + 25, cy - 25), (cx + r, cy), (cx + 25, cy + 25), (cx, cy + r),
               (cx - 25, cy + 25), (cx - r, cy), (cx - 25, cy - 25)], fill=w)
    return img


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    im = draw()
    im.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT, "icon.png"))
    im.save(os.path.join(OUT, "icon.ico"), sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    im.save(os.path.join(OUT, "icon.icns"))
    print("wrote", OUT)
