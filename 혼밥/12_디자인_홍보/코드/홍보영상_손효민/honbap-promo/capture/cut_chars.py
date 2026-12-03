"""포스터 그림(사용자가 준 12-02 포스터)에서 밥톨이 10마리를 오려 public/chars/lvNN.png 로 쓴다.

배경(크림색)과 발밑 그림자(연주황)를 테두리에서부터 채워 지우고, 캐릭터만 남긴다.
쓰는 법: python cut_chars.py <포스터1(레벨 표)> <포스터2(사용 가이드, 큰 삼김이)>
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

OUT = Path(__file__).resolve().parent.parent / "public" / "chars"
p1 = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.int32)
p2 = np.asarray(Image.open(sys.argv[2]).convert("RGB")).astype(np.int32)

# 포스터1 칸 (x0, y0, x1, y1): 위 줄 Lv1~5, 아래 줄 Lv6~10. 글자 "Lv.N" 위에서 자른다
ROW1 = (512, 728)
ROW2 = (782, 978)
X1 = [0, 267, 457, 658, 865, 1122]
X2 = [0, 252, 447, 668, 866, 1122]
BOX = {i + 1: (X1[i], ROW1[0], X1[i + 1], ROW1[1]) for i in range(5)}
BOX.update({i + 6: (X2[i], ROW2[0], X2[i + 1], ROW2[1]) for i in range(5)})


def cut(a: np.ndarray) -> Image.Image:
    h, w, _ = a.shape
    # 테두리 색들 = 배경 후보 (크림, 그림자, 주황 언덕)
    edge = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    q = np.unique((edge // 6) * 6 + 3, axis=0)
    shadow = np.array([[253, 207, 138], [254, 170, 77], [242, 131, 34]])  # 발밑 그림자, 포스터2 주황 언덕과 그 그림자
    bgc = np.concatenate([q, shadow])
    d = np.full((h, w), 1e9)
    for c in bgc:
        d = np.minimum(d, np.sqrt(((a - c) ** 2).sum(-1)))
    # 흰 밥·그릇은 배경색과 가까워서 색만으론 못 가른다. 진한 테두리 선을 2px 두껍게 해 틈을 막고,
    # 그 선 바깥에서만 배경을 채운다. (선이 없는 곳은 색으로)
    lum = a @ np.array([0.299, 0.587, 0.114])
    wall = ndimage.binary_dilation(lum < 150, iterations=2)
    passable = (d < 34) & ~wall
    lab, _ = ndimage.label(passable)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    # 두껍게 한 선 바깥쪽 2px 도 배경이면 지운다 (선 바깥 가장자리 복구)
    grow = ndimage.binary_dilation(bg, iterations=3) & (d < 34)
    bg |= grow
    # (몸 안에 갇힌 배경색 조각을 지우던 단계는 뺌: 밥 그늘·스테이크 테두리까지 구멍이 났다)
    fg = ~bg
    # 가장 큰 덩어리와 붙은 것만 (옆 칸 조각, 반짝이 선 빼기)
    lab3, n3 = ndimage.label(ndimage.binary_dilation(fg, iterations=2))
    sizes = ndimage.sum(np.ones_like(lab3), lab3, range(1, n3 + 1))
    fg &= lab3 == (int(np.argmax(sizes)) + 1)
    alpha = Image.fromarray((fg * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    im = Image.fromarray(a.astype(np.uint8)).convert("RGBA")
    im.putalpha(alpha)
    bb = im.getbbox()
    return im.crop((max(0, bb[0] - 4), max(0, bb[1] - 4), min(w, bb[2] + 4), min(h, bb[3] + 4)))


OUT.mkdir(parents=True, exist_ok=True)
for lv, (x0, y0, x1, y1) in BOX.items():
    im = cut(p1[y0:y1, x0:x1])
    if lv == 1:
        # 포스터2 아래쪽의 큰 삼김이 (크게 쓰는 장면이 있어서 더 큰 그림으로)
        big = cut(p2[1075:1398, 300:780])
        im = big
    # 영상에서 크게 쓰니 2배로 (Lv1은 원본이 커서 그대로)
    if lv != 1:
        im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    im.save(OUT / f"lv{lv:02d}.png")
    print(lv, im.size)
