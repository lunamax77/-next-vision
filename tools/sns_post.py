#!/usr/bin/env python3
"""SNS投稿画像ジェネレーター（Instagram / TikTok 用、Pillow のみ）。

使い方:  python3 tools/sns_post.py <spec.json> <outdir>

spec.json は投稿の配列。各要素のフィールド:
  name       出力ファイル名（拡張子なし）。省略時は連番
  kind       "feed"(1080×1350) | "story"(1080×1920)
  photo      site/images/ 以下のパス（例 "images/game-gacha.jpg"）。object-fit: cover で角丸カードに収める
  kicker     小見出しピル（例 "NEW ゲーム遊具"）
  title      見出し。1行14文字以内×最大2行を目安。空白または長い場合は自動改行・自動縮小
  sub        補足。1〜2行。"／" 区切りで折り返し位置を決める（文字列 or 文字列の配列）
  price_was  旧価格（取り消し線）        price_now  新価格（コーラル・大きく）
  badge      斜めのコーラル帯（例 "NEW" / "年内発注キャンペーン"）
  footer     フッター文言（既定 "nextvision.fun ｜ 大阪発・全国対応"）
  photo_note 写真の左下に重ねる小さな注記（例 "※AIで作成したイメージです"）
  photo_max  写真カードの高さの上限（既定 feed 560 / story 700）
  safe_top / safe_bottom  上下に空ける余白px。ストーリーは 250 / 270 で Instagram の表示に隠れない
  format     "jpg" で JPEG 出力（Instagram の自動投稿は JPEG のみ対応）。既定 png
  cta        ストーリー下部のピル文言（既定 "プロフィールのリンクから相談"、feed では非表示）

フォント: Zen Maru Gothic（HP と同じ丸ゴシック）。以下の順で探す:
  $SNS_FONT_DIR, <scratchpad>/fonts, ~/.fonts, /usr/share/fonts 配下の ZenMaruGothic-{Regular,Bold,Black}.ttf
  無ければ Noto Sans CJK / WenQuanYi にフォールバック（見た目は劣る）。
  Zen Maru Gothic は Google Fonts から取得できる:
    https://fonts.gstatic.com/s/zenmarugothic/v20/o-0SIpIxzW5b-RxT-6A8jWAtCp-k7Q.ttf      (Regular)
    https://fonts.gstatic.com/s/zenmarugothic/v20/o-0XIpIxzW5b-RxT-6A8jWAtCp-cUW1CPA.ttf  (Bold)
    https://fonts.gstatic.com/s/zenmarugothic/v20/o-0XIpIxzW5b-RxT-6A8jWAtCp-caW9CPA.ttf  (Black)

色は site/index.html の :root 変数に合わせている。
"""
import glob
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

# ---- brand colours (site/index.html :root) ----
PAPER = "#FFFBEF"
CREAM = "#FFF3E0"
CARD = "#FFFFFF"
INK = "#22384F"
INK_SOFT = "#4E6274"
SUB = "#7E8A96"
BLUE = "#3E9BD8"
BLUE_D = "#2C7CBF"
NAVY = "#26576E"
ORANGE = "#F5A623"
CORAL = "#E5624C"
PINK = "#FBC9B2"
PINK_SOFT = "#FEE9DC"
BLOB_BLUE = "#DCEBF3"
LINE = "#EFE2CF"

SIZES = {"feed": (1080, 1350), "story": (1080, 1920)}
DEFAULT_FOOTER = "nextvision.fun ｜ 大阪発・全国対応"
DEFAULT_CTA = "プロフィールのリンクから相談"
BRAND = "NextVision"
BRAND_SUB = "キッズ体験イベントの企画・運営"

# 行頭に来てはいけない文字（簡易禁則）
KINSOKU_HEAD = set("、。，．・：；！？）」』】〕〉》ー〜～!?,.:;)]}％%」")


# ------------------------------------------------------------------ fonts
def _font_dirs():
    dirs = []
    if os.environ.get("SNS_FONT_DIR"):
        dirs.append(os.environ["SNS_FONT_DIR"])
    dirs += glob.glob("/tmp/claude-*/s/*/scratchpad/fonts")
    dirs += [os.path.expanduser("~/.fonts"), os.path.join(ROOT, "fonts"), "/usr/share/fonts", "/usr/local/share/fonts"]
    return dirs


def _find(names):
    for d in _font_dirs():
        if not os.path.isdir(d):
            continue
        for n in names:
            hits = glob.glob(os.path.join(d, "**", n), recursive=True)
            if hits:
                return hits[0]
    return None


def load_fonts():
    reg = _find(["ZenMaruGothic-Regular.ttf"])
    bold = _find(["ZenMaruGothic-Bold.ttf"])
    black = _find(["ZenMaruGothic-Black.ttf"])
    if reg and bold and black:
        return {"regular": reg, "bold": bold, "black": black, "name": "Zen Maru Gothic"}
    fb = _find(["NotoSansCJKjp-Bold.otf", "NotoSansCJK-Bold.ttc", "NotoSansJP-Bold.ttf", "NotoSansJP-Bold.otf"]) or \
        _find(["NotoSansCJKjp-Regular.otf", "NotoSansCJK-Regular.ttc", "NotoSansJP-Regular.ttf", "wqy-zenhei.ttc"])
    if not fb:
        sys.exit("日本語フォントが見つかりません。Zen Maru Gothic を取得して SNS_FONT_DIR に置いてください（ファイル冒頭のURL参照）。")
    print(f"[warn] Zen Maru Gothic が無いので {os.path.basename(fb)} で代用します", file=sys.stderr)
    return {"regular": fb, "bold": fb, "black": fb, "name": os.path.basename(fb)}


FONTS = None
_cache = {}


def font(weight, size):
    key = (weight, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(FONTS[weight], size)
    return _cache[key]


# ------------------------------------------------------------------ text helpers
def text_w(s, f):
    return f.getlength(s)


def line_h(f):
    a, d = f.getmetrics()
    return a + d


def wrap_chars(s, f, max_w):
    """幅で文字単位折り返し（簡易禁則つき）"""
    lines, cur = [], ""
    for ch in s:
        if text_w(cur + ch, f) <= max_w or not cur:
            cur += ch
        else:
            if ch in KINSOKU_HEAD and len(cur) > 1:
                lines.append(cur[:-1])
                cur = cur[-1] + ch
            else:
                lines.append(cur)
                cur = ch
    if cur:
        lines.append(cur)
    return lines


_PARTICLES = ("がもらえる", "から", "まで", "の", "が", "を", "に", "で", "と", "は", "へ", "も", "や")


def _script(ch):
    o = ord(ch)
    if 0x3040 <= o <= 0x309F:
        return "hira"
    if 0x30A0 <= o <= 0x30FF or ch == "ー":
        return "kata"
    if 0x4E00 <= o <= 0x9FFF:
        return "kanji"
    if ch.isascii():
        return "latin"
    return "other"


def split_title(title, f, max_w):
    """見出しを最大2行に。空白があればそこで、無ければ助詞・文字種の境目で、見た目が釣り合う位置を選ぶ"""
    title = title.strip()
    if text_w(title, f) <= max_w:
        return [title]
    if " " in title or "　" in title:
        parts = [p for p in title.replace("　", " ").split(" ") if p]
        if len(parts) >= 2:
            a, b = parts[0], " ".join(parts[1:])
            return [a, b]
    n = len(title)
    cands = []  # (score, idx)  idx = 分割位置（2行目の先頭index）
    for i in range(2, n - 1):
        if title[i] in KINSOKU_HEAD:
            continue
        pre = title[:i]
        score = abs(i - n / 2) * 1.0  # 中央に近いほど良い
        bonus = 0
        for p in _PARTICLES:
            if pre.endswith(p):
                bonus = 3
                break
        if bonus == 0 and _script(title[i - 1]) != _script(title[i]) and "other" not in (_script(title[i - 1]), _script(title[i])):
            bonus = 1.5
        cands.append((score - bonus, i))
    cands.sort()
    for _, i in cands:
        a, b = title[:i], title[i:]
        if text_w(a, f) <= max_w and text_w(b, f) <= max_w:
            return [a, b]
    return wrap_chars(title, f, max_w)


def fit_title(title, max_w, start, minimum, weight="black"):
    """2行以内・幅内に収まるまで縮小"""
    size = start
    while True:
        f = font(weight, size)
        lines = split_title(title, f, max_w)
        if len(lines) <= 2 and all(text_w(l, f) <= max_w for l in lines):
            return f, lines
        if size <= minimum:
            # それでも溢れるなら文字折り返しで3行まで許容
            return f, wrap_chars(title, f, max_w)[:3]
        size -= 4


def layout_sub(sub, f, max_w):
    """"／" 区切りのかたまり単位で詰める。収まらなければ文字折り返し"""
    if isinstance(sub, list):
        segs = []
        for s in sub:
            segs += [x for x in str(s).split("／") if x]
    else:
        segs = [x for x in str(sub).split("／") if x]
    lines, cur = [], ""
    for seg in segs:
        trial = seg if not cur else cur + "／" + seg
        if text_w(trial, f) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            if text_w(seg, f) <= max_w:
                cur = seg
            else:
                parts = wrap_chars(seg, f, max_w)
                lines += parts[:-1]
                cur = parts[-1]
    if cur:
        lines.append(cur)
    return lines


def fit_sub(sub, max_w, start, minimum, max_lines=2):
    size = start
    while True:
        f = font("bold", size)
        lines = layout_sub(sub, f, max_w)
        if len(lines) <= max_lines or size <= minimum:
            return f, lines
        size -= 2


# ------------------------------------------------------------------ drawing helpers
def shadow_card(base, box, radius, fill=CARD, blur=22, offset=(0, 10), alpha=38):
    x0, y0, x1, y1 = box
    pad = blur * 3
    sh = Image.new("RGBA", (x1 - x0 + pad * 2, y1 - y0 + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.rounded_rectangle((pad, pad, pad + x1 - x0, pad + y1 - y0), radius, fill=(34, 87, 110, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(sh, (x0 - pad + offset[0], y0 - pad + offset[1]))
    ImageDraw.Draw(base).rounded_rectangle(box, radius, fill=fill)


def paste_cover(base, photo_path, box, radius):
    """object-fit: cover で角丸に貼る。元画像より大きく拡大することは極力避ける（顔を拡大しない）"""
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    im = Image.open(photo_path).convert("RGB")
    sw, sh_ = im.size
    scale = max(w / sw, h / sh_)
    if scale > 1.0:
        print(f"[note] {os.path.basename(photo_path)} を {scale:.2f}倍に拡大しています（元 {sw}×{sh_}）", file=sys.stderr)
    nw, nh = max(w, round(sw * scale)), max(h, round(sh_ * scale))
    im = im.resize((nw, nh), Image.LANCZOS)
    left = (nw - w) // 2
    top = (nh - h) // 2
    im = im.crop((left, top, left + w, top + h))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=255)
    base.paste(im, (x0, y0), mask)


def pill(base, xy, text, f, fill=None, outline=None, color=INK, padx=26, pady=12, width=3):
    d = ImageDraw.Draw(base)
    x, y = xy
    tw = text_w(text, f)
    lh = line_h(f)
    box = (x, y, x + tw + padx * 2, y + lh + pady * 2)
    d.rounded_rectangle(box, radius=(lh + pady * 2) // 2, fill=fill, outline=outline, width=width)
    d.text((x + padx, y + pady), text, font=f, fill=color)
    return box


def rotated_badge(base, center, text, f, angle=-7, fill=CORAL):
    tw = int(text_w(text, f))
    lh = line_h(f)
    padx, pady = 34, 14
    w, h = tw + padx * 2, lh + pady * 2
    tag = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(tag)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), radius=18, fill=fill)
    d.text((20 + padx, 20 + pady), text, font=f, fill="#FFFFFF")
    tag = tag.rotate(angle, resample=Image.BICUBIC, expand=True)
    # soft shadow
    sh = Image.new("RGBA", tag.size, (0, 0, 0, 0))
    sh.paste((34, 87, 110, 70), (0, 0), tag.split()[3])
    sh = sh.filter(ImageFilter.GaussianBlur(10))
    cx, cy = center
    pos = (int(cx - tag.width / 2), int(cy - tag.height / 2))
    base.alpha_composite(sh, (pos[0], pos[1] + 8))
    base.alpha_composite(tag, pos)


def blob(base, center, r, color, alpha=255):
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = center
    rgb = Image.new("RGB", (1, 1), color).getpixel((0, 0))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=rgb + (alpha,))
    base.alpha_composite(layer)


def draw_header(base, y, scale=1.0):
    logo = Image.open(os.path.join(SITE, "images", "logo.png")).convert("RGBA")
    lh = int(78 * scale)
    logo = logo.resize((int(logo.width * lh / logo.height), lh), Image.LANCZOS)
    base.alpha_composite(logo, (72, y))
    d = ImageDraw.Draw(base)
    fb = font("black", int(38 * scale))
    fs = font("bold", int(19 * scale))
    x = 72 + logo.width + 18
    d.text((x, y + 2), BRAND, font=fb, fill=INK)
    d.text((x, y + 2 + line_h(fb) - 4), BRAND_SUB, font=fs, fill=INK_SOFT)
    return y + lh


def draw_mascot(base, box_right, box_bottom, h):
    m = Image.open(os.path.join(SITE, "images", "mascot.png")).convert("RGBA")
    m = m.resize((int(m.width * h / m.height), h), Image.LANCZOS)
    base.alpha_composite(m, (box_right - m.width, box_bottom - m.height))


def draw_text_block(base, y, post, story, cw, margin, dry=False):
    """kicker / title / sub / price を縦に積む。dry=True なら描かずに高さだけ返す"""
    d = ImageDraw.Draw(base)
    y0 = y
    if post.get("kicker"):
        fk = font("bold", 30 if story else 28)
        if not dry:
            pill(base, (margin, y), post["kicker"], fk, fill=None, outline=BLUE, color=BLUE_D)
        y += line_h(fk) + 24 + (26 if story else 20)

    title = post.get("title", "")
    if title:
        ft, tlines = fit_title(title, cw, 86 if story else 78, 54)
        lh = int(line_h(ft) * 1.04)
        for ln in tlines:
            if not dry:
                d.text((margin - 2, y), ln, font=ft, fill=INK)
            y += lh
        y += 10 if story else 6

    if post.get("sub"):
        fs, slines = fit_sub(post["sub"], cw, 36 if story else 33, 26)
        lh = int(line_h(fs) * 1.3)
        for ln in slines:
            if not dry:
                d.text((margin, y), ln, font=fs, fill=INK_SOFT)
            y += lh
        y += 10

    if post.get("price_now"):
        y += 10 if story else 6
        fnow = font("black", 66 if story else 60)
        fwas = font("bold", 34 if story else 32)
        x = margin
        if not dry:
            if post.get("price_was"):
                was = post["price_was"]
                ww = text_w(was, fwas)
                wy = y + line_h(fnow) - line_h(fwas) - 10
                d.text((x, wy), was, font=fwas, fill=SUB)
                d.line((x, wy + line_h(fwas) * 0.55, x + ww, wy + line_h(fwas) * 0.55), fill=SUB, width=3)
                x += ww + 22
                ay = wy + line_h(fwas) * 0.55
                d.line((x, ay, x + 34, ay), fill=ORANGE, width=6)
                d.polygon([(x + 34, ay - 12), (x + 50, ay), (x + 34, ay + 12)], fill=ORANGE)
                x += 72
            d.text((x, y), post["price_now"], font=fnow, fill=CORAL)
        y += line_h(fnow) + 4
    return (y - y0) if dry else y


# ------------------------------------------------------------------ main render
def render(post, outdir, idx):
    kind = post.get("kind", "feed")
    W, H = SIZES[kind]
    story = kind == "story"
    base = Image.new("RGBA", (W, H), PAPER)
    # background blobs (same motif as launch assets)
    blob(base, (120, -40 if not story else 60), 420 if not story else 470, CREAM)
    blob(base, (W + 80, int(H * 0.42)), 230, PINK_SOFT)
    blob(base, (W - 110, H + 20), 330 if not story else 380, BLOB_BLUE)

    margin = 60
    cw = W - margin * 2
    d = ImageDraw.Draw(base)

    # ---- header
    y = draw_header(base, post.get("safe_top", 120 if story else 56))

    # ---- footer geometry (needed to size the photo)
    footer = post.get("footer", DEFAULT_FOOTER)
    cta = post.get("cta", DEFAULT_CTA) if story else None
    fh = 112
    cta_h = (88 + 40) if cta else 0
    fbot = H - post.get("safe_bottom", 80 if story else 64) - cta_h
    ftop = fbot - fh

    # ---- text block: measure first, then size the photo to what is left
    gap_top = 64 if story else 44      # header -> photo
    gap_mid = 56 if story else 40      # photo -> text
    gap_bot = 36 if story else 28      # text -> footer
    text_h = draw_text_block(base, 0, post, story, cw, margin, dry=True)
    avail = ftop - y - gap_top - gap_mid - gap_bot - text_h
    photo_max = post.get("photo_max", 700 if story else 560)
    photo_min = 440 if story else 380
    photo_h = max(photo_min, min(photo_max, avail))
    extra = max(0, avail - photo_h)
    gap_top += int(extra * 0.15)
    gap_mid += int(extra * 0.35)   # 余白は写真の上・写真と本文の間・フッター上に分ける
    if avail < photo_min:
        print(f"[warn] {post.get('name', idx)}: 本文が長すぎます（{photo_min - avail}px 不足）。sub を短くしてください", file=sys.stderr)

    # ---- photo card
    top = y + gap_top
    pbox = (margin, top, margin + cw, top + photo_h)
    shadow_card(base, pbox, 34)
    if post.get("photo"):
        ppath = os.path.join(SITE, post["photo"])
        inner = (pbox[0] + 10, pbox[1] + 10, pbox[2] - 10, pbox[3] - 10)
        paste_cover(base, ppath, inner, 28)
        if post.get("photo_note"):
            fn = font("bold", 22)
            nh = line_h(fn) + 12
            tag = Image.new("RGBA", base.size, (0, 0, 0, 0))
            ImageDraw.Draw(tag).rounded_rectangle(
                (inner[0] + 16, inner[3] - nh - 16, inner[0] + 16 + text_w(post["photo_note"], fn) + 28, inner[3] - 16),
                12, fill=(255, 255, 255, 215))
            base.alpha_composite(tag)
            d.text((inner[0] + 30, inner[3] - nh - 10), post["photo_note"], font=fn, fill=INK)
    if post.get("badge"):
        rotated_badge(base, (pbox[2] - 150 - 6 * len(post["badge"]), pbox[1] + 8), post["badge"], font("black", 34 if story else 32))

    # ---- text block (real draw)
    y = pbox[3] + gap_mid
    y = draw_text_block(base, y, post, story, cw, margin)

    # ---- footer card
    fbox = (margin, ftop, margin + cw, fbot)
    shadow_card(base, fbox, 28, blur=18, alpha=30)
    ff = font("black", 40)
    site, _, rest = footer.partition("｜")
    tx = margin + 36
    ty = ftop + (fh - line_h(ff)) // 2
    d.text((tx, ty), site.strip(), font=ff, fill=BLUE)
    if rest:
        fr = font("bold", 26)
        d.text((tx + text_w(site.strip(), ff) + 22, ty + line_h(ff) - line_h(fr) - 7), "｜ " + rest.strip(), font=fr, fill=INK_SOFT)
    # mascot peeking from the footer's right edge
    draw_mascot(base, fbox[2] - 22, fbox[3] - 6, 128 if story else 118)

    if cta:
        fc = font("bold", 34)
        txt = "▼ " + cta
        tw = text_w(txt, fc)
        pill(base, (int((W - tw) / 2) - 36, fbot + 40), txt, fc, fill=BLUE, color="#FFFFFF", padx=36, pady=18)

    name = post.get("name") or f"{kind}-{idx:02d}"
    if post.get("format") == "jpg":
        out = os.path.join(outdir, name + ".jpg")
        base.convert("RGB").save(out, quality=92)
    else:
        out = os.path.join(outdir, name + ".png")
        base.convert("RGB").save(out, optimize=True)
    return out


def main():
    global FONTS
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    spec_path, outdir = sys.argv[1], sys.argv[2]
    FONTS = load_fonts()
    with open(spec_path, encoding="utf-8") as fp:
        spec = json.load(fp)
    posts = spec["posts"] if isinstance(spec, dict) else spec
    os.makedirs(outdir, exist_ok=True)
    print(f"font: {FONTS['name']}")
    for i, post in enumerate(posts, 1):
        out = render(post, outdir, i)
        print("wrote", os.path.relpath(out, ROOT))


if __name__ == "__main__":
    main()
