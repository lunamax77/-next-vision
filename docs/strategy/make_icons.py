"""資料用のフラットアイコンを生成する。 python3 make_icons.py"""
from PIL import Image, ImageDraw
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
S = 400; W = (255, 255, 255, 255)


def canvas(bg):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((0, 0, S - 1, S - 1), fill=bg); return im, d


def phone(bg):
    im, d = canvas(bg)
    d.rounded_rectangle((135, 70, 265, 330), 22, fill=W)
    d.rectangle((150, 100, 250, 280), fill=bg); d.ellipse((188, 293, 212, 317), fill=bg)
    for r in (40, 70):
        d.arc((265 - r, 90 - r, 265 + r, 90 + r), 290, 360, fill=W, width=12)
    return im


def car(bg):
    im, d = canvas(bg)
    d.polygon([(130, 200), (165, 135), (245, 135), (285, 200)], fill=W)
    d.rounded_rectangle((80, 195, 320, 265), 25, fill=W)
    d.polygon([(178, 150), (200, 150), (200, 195), (152, 195)], fill=bg)
    d.polygon([(212, 150), (238, 150), (265, 195), (212, 195)], fill=bg)
    for cx in (135, 265):
        d.ellipse((cx - 32, 235, cx + 32, 299), fill=W); d.ellipse((cx - 18, 249, cx + 18, 285), fill=bg)
    return im


def house(bg):
    im, d = canvas(bg)
    d.polygon([(200, 80), (320, 190), (80, 190)], fill=W)
    d.rectangle((110, 185, 290, 310), fill=W)
    d.rectangle((180, 230, 220, 310), fill=bg); d.rectangle((240, 210, 275, 245), fill=bg)
    d.rectangle((255, 95, 280, 150), fill=W)
    return im


def mall(bg):
    im, d = canvas(bg)
    d.rectangle((85, 150, 315, 300), fill=W)
    d.polygon([(70, 155), (330, 155), (305, 110), (95, 110)], fill=W)
    for x in range(85, 315, 46):
        d.pieslice((x, 130, x + 46, 176), 0, 180, fill=bg)
    d.rectangle((170, 220, 230, 300), fill=bg)
    d.rectangle((105, 210, 150, 250), fill=bg); d.rectangle((250, 210, 295, 250), fill=bg)
    return im


def person(bg, fg=W):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.ellipse((140, 30, 260, 150), fill=fg)
    d.rounded_rectangle((95, 170, 305, 390), 70, fill=fg)
    return im


def target(bg):
    im, d = canvas(bg)
    for i, r in enumerate((130, 95, 60, 25)):
        d.ellipse((200 - r, 200 - r, 200 + r, 200 + r), fill=W if i % 2 == 0 else bg)
    d.line((200, 200, 320, 80), fill=W, width=14)
    d.polygon([(320, 80), (290, 82), (318, 110)], fill=W)
    return im


def flag(bg):
    im, d = canvas(bg)
    d.rectangle((130, 80, 145, 320), fill=W)
    d.polygon([(145, 85), (290, 125), (145, 170)], fill=W)
    d.rounded_rectangle((95, 305, 185, 330), 8, fill=W)
    return im


def yen(bg):
    im, d = canvas(bg)
    d.line((140, 90, 200, 190), fill=W, width=24); d.line((260, 90, 200, 190), fill=W, width=24)
    d.line((200, 185, 200, 315), fill=W, width=24)
    d.line((140, 210, 260, 210), fill=W, width=18); d.line((140, 255, 260, 255), fill=W, width=18)
    return im


def chart(bg):
    im, d = canvas(bg)
    for i, h in enumerate((70, 120, 180)):
        d.rectangle((105 + i * 70, 300 - h, 150 + i * 70, 300), fill=W)
    d.line((100, 210, 180, 160, 230, 175, 310, 95), fill=W, width=12)
    return im


def team(bg):
    im, d = canvas(bg)
    for cx, cy, r in ((120, 175, 32), (280, 175, 32), (200, 150, 42)):
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=W)
        d.pieslice((cx - r * 1.9, cy + r * 1.2, cx + r * 1.9, cy + r * 5), 180, 360, fill=W)
    return im


def bulb(bg):
    im, d = canvas(bg)
    d.ellipse((120, 70, 280, 230), fill=W)
    d.rectangle((160, 200, 240, 270), fill=W)
    d.rectangle((165, 280, 235, 298), fill=W); d.rectangle((175, 305, 225, 322), fill=W)
    return im


NAVY = (38, 87, 110, 255); ORANGE = (245, 166, 35, 255); CORAL = (229, 98, 76, 255)
BLUE = (62, 155, 216, 255); GRAY = (190, 198, 205, 255)
os.makedirs(OUT, exist_ok=True)
items = {"phone": phone(NAVY), "car": car(ORANGE), "house": house(CORAL), "mall": mall(BLUE),
         "target": target(CORAL), "flag": flag(ORANGE), "yen": yen(NAVY), "chart": chart(BLUE),
         "team": team(NAVY), "bulb": bulb(ORANGE),
         "person_on": person(None, ORANGE), "person_off": person(None, GRAY)}
for k, im in items.items():
    im.save(os.path.join(OUT, f"{k}.png"))
print("ok", len(items))
