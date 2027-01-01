"""キモかわキャラクターをプログラムで描く（外部素材なし）

キャラ：
  penta … えんぴつ。主人公の中学生。目が左右で大きさ違い
  keshi … 消しゴム。ずんぐり、いつも消しカスをまとっている
  kami  … テスト用紙のおばけ。赤ペンの×だらけ、ふわふわ浮く
表情：normal / happy / shock / panic / sad / smug
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

CW, CH = 600, 1000          # 1キャラのキャンバス（足元＝下端中央）
INK = (35, 25, 30)
SKIN = (255, 228, 210)
CHARAS = ["penta", "keshi", "kami"]
FACES = ["normal", "happy", "shock", "panic", "sad", "smug"]
NAMES = {"penta": "ペンタ", "keshi": "ケシ", "kami": "カミ"}


# ---------- 共通パーツ ----------
def wobbly_poly(d, pts, fill, rnd, amp=4, width=8):
    """輪郭を少しガタガタにして手描き感（キモかわ感）を出す"""
    j = [(x + rnd.uniform(-amp, amp), y + rnd.uniform(-amp, amp)) for x, y in pts]
    d.polygon(j, fill=fill)
    d.line(j + [j[0]], fill=INK, width=width, joint="curve")


def round_rect_pts(x0, y0, x1, y1, r, n=8):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def eye(d, x, y, r, kind, look=(0, 0), rnd=None):
    rnd = rnd or random.Random(0)
    if kind == "closed_happy":
        d.arc([x - r, y - r * .6, x + r, y + r], 200, 340, fill=INK, width=max(6, int(r * .22)))
        return
    if kind == "spiral":
        for k in (1, .66, .33):
            d.arc([x - r * k, y - r * k, x + r * k, y + r * k], 0, 320, fill=INK, width=5)
        return
    d.ellipse([x - r, y - r, x + r, y + r], fill="white", outline=INK, width=6)
    # 充血の線（キモ要素）
    for _ in range(3):
        a = rnd.uniform(0, 2 * math.pi)
        x0, y0 = x + r * .95 * math.cos(a), y + r * .95 * math.sin(a)
        x1, y1 = x + r * .55 * math.cos(a + .25), y + r * .55 * math.sin(a + .25)
        d.line([(x0, y0), ((x0 + x1) / 2 + rnd.uniform(-4, 4), (y0 + y1) / 2), (x1, y1)], fill=(230, 80, 90), width=3)
    pr = r * (.18 if kind == "tiny" else .42)
    px, py = x + look[0] * r * .35, y + look[1] * r * .35
    d.ellipse([px - pr, py - pr, px + pr, py + pr], fill=INK)
    if kind != "tiny":
        d.ellipse([px - pr * .55, py - pr * .7, px - pr * .05, py - pr * .2], fill="white")


def lids(d, x, y, r, cover):
    """まぶた（cover=0〜1で上から閉じる）"""
    if cover <= 0:
        return
    d.chord([x - r - 2, y - r - 2, x + r + 2, y + r + 2], 180, 360, fill=(250, 210, 120))
    if cover > .5:
        d.rectangle([x - r - 2, y - r - 2, x + r + 2, y - r + 2 * r * (cover - .5)], fill=(250, 210, 120))
    yy = y - r + 2 * r * cover * .5 if cover <= .5 else y - r + 2 * r * (cover - .5)
    d.line([(x - r, yy if cover > .5 else y), (x + r, yy if cover > .5 else y)], fill=INK, width=6)


def mouth(d, cx, cy, s, kind, rnd):
    if kind == "normal":
        d.chord([cx - 34 * s, cy - 18 * s, cx + 34 * s, cy + 26 * s], 0, 180, fill=(120, 30, 50), outline=INK, width=6)
        d.rectangle([cx - 4 * s, cy + 2 * s, cx + 12 * s, cy + 16 * s], fill="white", outline=INK, width=3)  # 前歯1本
    elif kind == "happy":
        d.chord([cx - 70 * s, cy - 30 * s, cx + 70 * s, cy + 60 * s], 0, 180, fill=(120, 30, 50), outline=INK, width=7)
        for i in range(-3, 4):   # ガタガタの歯
            if i == 1:
                continue
            x = cx + i * 18 * s
            d.rectangle([x - 8 * s, cy + 14 * s, x + 8 * s, cy + 30 * s], fill="white", outline=INK, width=3)
        d.ellipse([cx - 22 * s, cy + 34 * s, cx + 22 * s, cy + 58 * s], fill=(240, 110, 130))  # 舌
    elif kind == "shock":
        d.ellipse([cx - 30 * s, cy - 20 * s, cx + 30 * s, cy + 70 * s], fill=(110, 25, 45), outline=INK, width=7)
        d.ellipse([cx - 8 * s, cy - 8 * s, cx + 8 * s, cy + 14 * s], fill=(240, 110, 130))
    elif kind == "panic":
        pts = [(cx - 60 * s + i * 15 * s, cy + (10 * s if i % 2 else -10 * s)) for i in range(9)]
        d.line(pts, fill=INK, width=7)
        d.ellipse([cx + 30 * s, cy + 8 * s, cx + 44 * s, cy + 40 * s], fill=(170, 220, 255), outline=INK, width=3)  # よだれ
    elif kind == "sad":
        pts = [(cx - 40 * s + i * 10 * s, cy + 20 * s + (4 * s if i % 2 else -4 * s) - abs(i - 4) * 3 * s) for i in range(9)]
        d.line(pts, fill=INK, width=7)
    elif kind == "smug":
        d.line([(cx - 40 * s, cy + 10 * s), (cx + 10 * s, cy + 14 * s), (cx + 46 * s, cy - 12 * s)], fill=INK, width=8)
        d.rectangle([cx + 12 * s, cy + 6 * s, cx + 26 * s, cy + 22 * s], fill=(255, 215, 80), outline=INK, width=3)  # 金歯


def face(d, cx, cy, s, kind, seed):
    rnd = random.Random(seed)
    lx, rx = cx - 62 * s, cx + 58 * s
    lr, rr = 50 * s, 36 * s          # 左右で大きさが違う目
    if kind == "normal":
        eye(d, lx, cy, lr, "o", (.4, .1), rnd); eye(d, rx, cy + 6 * s, rr, "o", (-.3, .3), rnd)
    elif kind == "happy":
        eye(d, lx, cy, lr, "closed_happy"); eye(d, rx, cy, rr, "closed_happy")
    elif kind == "shock":
        eye(d, lx, cy, lr * 1.25, "tiny", (0, 0), rnd); eye(d, rx, cy, rr * 1.35, "tiny", (0, 0), rnd)
        for i in range(5):
            x = cx - 90 * s + i * 40 * s
            d.line([(x, cy - 150 * s), (x, cy - 80 * s)], fill=(90, 110, 210), width=6)
    elif kind == "panic":
        eye(d, lx, cy, lr, "spiral"); eye(d, rx, cy, rr, "tiny", (.5, -.4), rnd)
        for sx, sy in ((cx - 140 * s, cy - 60 * s), (cx + 130 * s, cy - 90 * s), (cx + 150 * s, cy)):
            d.polygon([(sx, sy - 26 * s), (sx - 15 * s, sy + 6 * s), (sx + 15 * s, sy + 6 * s)], fill=(140, 210, 255))
            d.ellipse([sx - 15 * s, sy - 6 * s, sx + 15 * s, sy + 22 * s], fill=(140, 210, 255), outline=INK, width=3)
    elif kind == "sad":
        eye(d, lx, cy, lr, "o", (0, .6), rnd); eye(d, rx, cy, rr, "o", (0, .6), rnd)
        lids(d, lx, cy, lr, .55); lids(d, rx, cy, rr, .55)
        for x, r in ((lx, lr), (rx, rr)):   # 滝のような涙
            d.rounded_rectangle([x - 9 * s, cy + r * .6, x + 9 * s, cy + r + 120 * s], 8, fill=(140, 210, 255),
                                outline=INK, width=3)
    elif kind == "smug":
        eye(d, lx, cy, lr, "o", (.5, 0), rnd); eye(d, rx, cy, rr, "o", (.5, 0), rnd)
        lids(d, lx, cy, lr, .45); lids(d, rx, cy, rr, .45)
        d.line([(lx - lr, cy - lr - 18 * s), (lx + lr, cy - lr - 34 * s)], fill=INK, width=8)  # 片眉
    mouth(d, cx, cy + 95 * s, s, kind, rnd)
    if kind in ("normal", "happy", "smug"):
        for x in (lx - 20 * s, rx + 26 * s):
            d.ellipse([x - 26 * s, cy + 50 * s, x + 26 * s, cy + 74 * s], fill=(255, 140, 150))


def noodle(d, p0, p1, bend, width=11):
    """ひょろ長いうねった手足"""
    (x0, y0), (x1, y1) = p0, p1
    mx, my = (x0 + x1) / 2 + bend, (y0 + y1) / 2
    pts = [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x1,
            (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y1) for t in [i / 12 for i in range(13)]]
    d.line(pts, fill=INK, width=width, joint="curve")


def hand(d, x, y, up):
    d.ellipse([x - 20, y - 20, x + 20, y + 20], fill=SKIN, outline=INK, width=6)
    for k in (-1, 0, 1):   # 指3本
        a = (-90 if up else 90) + k * 35
        d.line([(x, y), (x + 34 * math.cos(math.radians(a)), y + 34 * math.sin(math.radians(a)))], fill=INK, width=7)


def shoe(d, x, y, side):
    d.ellipse([x - 30 + side * 14, y - 18, x + 30 + side * 14, y + 16], fill=(230, 70, 80), outline=INK, width=6)


def arms(d, left, right, kind):
    up = kind in ("happy", "panic", "shock")
    for (sx, sy), side in ((left, -1), (right, 1)):
        ex = min(CW - 45, max(45, sx + side * (120 if up else 95)))
        ey = sy - (150 if kind == "panic" else 110) if up else sy + 150
        noodle(d, (sx, sy), (ex, ey), side * (40 if up else -30))
        hand(d, ex, ey, up)


def legs(d, left, right, ground):
    for (sx, sy), side in ((left, -1), (right, 1)):
        kx, ky = sx + side * 22, (sy + ground) / 2
        d.line([(sx, sy), (kx, ky), (sx + side * 8, ground - 14)], fill=INK, width=11, joint="curve")
        d.ellipse([kx - 10, ky - 10, kx + 10, ky + 10], fill=INK)  # ひざ
        shoe(d, sx + side * 8, ground - 8, side)


# ---------- キャラごとの体 ----------
def draw_penta(kind, seed):
    im = Image.new("RGBA", (CW, CH)); d = ImageDraw.Draw(im); rnd = random.Random(seed)
    arms(d, (180, 470), (420, 470), kind)
    legs(d, (240, 790), (360, 790), 990)
    wobbly_poly(d, round_rect_pts(170, 60, 430, 190, 50), (240, 140, 165), rnd)            # 消しゴム
    wobbly_poly(d, [(170, 170), (430, 170), (430, 245), (170, 245)], (195, 200, 212), rnd)  # 金具
    wobbly_poly(d, [(170, 245), (430, 245), (430, 720), (170, 720)], (255, 205, 55), rnd)   # 胴
    d.rectangle([340, 252, 424, 714], fill=(232, 172, 35))
    wobbly_poly(d, [(170, 720), (430, 720), (330, 880), (270, 880)], (240, 200, 150), rnd)  # 木
    wobbly_poly(d, [(270, 880), (330, 880), (300, 950)], (60, 60, 70), rnd, amp=2)          # 芯
    face(d, 268, 380, 1.0, kind, seed)
    return im


def draw_keshi(kind, seed):
    im = Image.new("RGBA", (CW, CH)); d = ImageDraw.Draw(im); rnd = random.Random(seed + 7)
    arms(d, (120, 640), (480, 640), kind)
    legs(d, (230, 860), (370, 860), 990)
    wobbly_poly(d, round_rect_pts(100, 480, 500, 870, 60), (250, 248, 240), rnd)            # 消しゴム本体
    wobbly_poly(d, [(100, 700), (500, 700), (500, 870 - 30), (100, 870 - 30)], (90, 170, 210), rnd)  # 紙スリーブ
    d.line([(100, 745), (500, 745)], fill=(255, 255, 255), width=10)
    for _ in range(9):   # 消しカス
        x, y = rnd.uniform(60, 540), rnd.uniform(440, 960)
        d.rounded_rectangle([x - 14, y - 6, x + 14, y + 6], 6, fill=(225, 220, 210), outline=INK, width=3)
    face(d, 300, 575, .9, kind, seed + 3)
    return im


def draw_kami(kind, seed):
    im = Image.new("RGBA", (CW, CH)); d = ImageDraw.Draw(im); rnd = random.Random(seed + 13)
    arms(d, (120, 560), (480, 560), kind)
    pts = [(110, 300), (490, 300), (490, 860)]
    for i in range(7):   # おばけのすそ（波）
        x = 490 - i * (380 / 6)
        pts.append((x, 860 + (40 if i % 2 else 0)))
    pts += [(110, 860)]
    wobbly_poly(d, pts, (252, 252, 246), rnd)
    for i in range(6):   # 問題文っぽい線
        y = 640 + i * 34
        if y < 830:
            d.line([(150, y), (440 - (i % 3) * 40, y)], fill=(170, 170, 180), width=8)
    for x, y in ((170, 680), (380, 750)):   # 赤ペンの×
        d.line([(x - 22, y - 22), (x + 22, y + 22)], fill=(225, 40, 50), width=9)
        d.line([(x + 22, y - 22), (x - 22, y + 22)], fill=(225, 40, 50), width=9)
    d.ellipse([370, 320, 480, 410], outline=(225, 40, 50), width=8)   # 点数の丸
    d.text((425, 365), "12", fill=(225, 40, 50), anchor="mm",
           font=_font(52))
    face(d, 280, 450, .9, kind, seed + 5)
    return im


def _font(size):
    from PIL import ImageFont
    for p in ("/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc"):
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


DRAW = {"penta": draw_penta, "keshi": draw_keshi, "kami": draw_kami}


def draw(chara="penta", kind="normal", seed=1):
    return DRAW[chara](kind, seed)


def build_all(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for c in CHARAS:
        for f in FACES:
            draw(c, f).save(out / f"{c}_{f}.png")
    return out


if __name__ == "__main__":
    import sys
    build_all(sys.argv[1] if len(sys.argv) > 1 else "chara")
