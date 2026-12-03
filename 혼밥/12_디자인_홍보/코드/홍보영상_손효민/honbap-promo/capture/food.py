"""혼밥일기 예시 사진: 이모지 음식 그림 (실제 가게 사진이 아님)"""
import math, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont
FOODS = {"gukbap": ("🍲", "#f6d2b0", "#c9662e"), "ramen": ("🍜", "#fbe6b4", "#d98a2b"), "bento": ("🍱", "#e8f0cf", "#8db04a"), "mine": ("🍲", "#f3c9a0", "#d7743a")}
font = ImageFont.truetype("C:/Windows/Fonts/seguiemj.ttf", 360)
for name, (emo, c1, c2) in FOODS.items():
    W, H = 720, 900
    im = Image.new("RGB", (W, H))
    a, b = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (c1, c2)]
    px = im.load()
    for y in range(H):
        for x in range(0, W):
            t = (x / W + y / H) / 2
            px[x, y] = tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))
    d = ImageDraw.Draw(im, "RGBA")
    random.seed(name)
    for _ in range(9):
        r = random.randint(40, 110); x = random.randint(0, W); y = random.randint(0, H)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 30))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); ImageDraw.Draw(sh).ellipse((170, 540, 550, 630), fill=(60, 20, 0, 80))
    im.paste(sh.filter(ImageFilter.GaussianBlur(18)), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    em = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(em).text((W / 2, H * 0.47), emo, font=font, embedded_color=True, anchor="mm")
    im.paste(em, (0, 0), em)
    im.save(f"food/{name}.jpg", quality=86)
print("ok")
