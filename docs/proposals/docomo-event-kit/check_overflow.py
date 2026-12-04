"""pptx の文字あふれチェッカー（メイリオ相当の文字幅で概算）.

日本語はNoto Sans CJK JP、英数字はDejaVu Sans（メイリオの英字に近い幅）で測り、
行の高さはメイリオの行送り（約1.5em）で計算する。はみ出す枠を一覧にする。
使い方: python3 check_overflow.py <file.pptx>
"""
import sys
from PIL import ImageFont
from pptx import Presentation
from pptx.util import Emu

EMU_PER_PT = 12700
LINE = 1.55  # メイリオの行送り（安全側）
CJK = {False: "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
       True: "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"}
LAT = {False: "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
       True: "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"}
_cache = {}


def font(path, size):
    k = (path, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(path, size)
    return _cache[k]


def char_w(ch, size_pt, bold):
    # 100倍で測ってから戻す（精度確保）
    if ord(ch) < 0x2000:
        f = font(LAT[bold], 100)
    else:
        f = font(CJK[bold], 100)
    return f.getlength(ch) / 100 * size_pt


def para_lines(runs, avail_pt):
    """1段落が何行になるか（文字単位で折り返し）."""
    lines, cur = 1, 0.0
    for text, size, bold in runs:
        for ch in text:
            w = char_w(ch, size, bold)
            if cur + w > avail_pt and cur > 0:
                lines += 1
                cur = w
            else:
                cur += w
    return lines


def need_height(tf, width_emu, ml, mr, mt, mb):
    avail = (width_emu - ml - mr) / EMU_PER_PT
    total = 0.0
    need_height.max_size = 0
    for p in tf.paragraphs:
        runs = []
        size_max = 0
        for r in p.runs:
            sz = r.font.size.pt if r.font.size else 18
            runs.append((r.text, sz, bool(r.font.bold)))
            size_max = max(size_max, sz)
        if not runs:
            size_max = 12
            n = 1
        else:
            n = para_lines(runs, avail)
        need_height.max_size = max(need_height.max_size, size_max)
        sa = p.space_after.pt if p.space_after is not None else 0
        total += n * size_max * LINE + sa
    return total + (mt + mb) / EMU_PER_PT


def check(path):
    prs = Presentation(path)
    issues = []
    for si, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip():
                tf = sh.text_frame
                ml, mr = tf.margin_left, tf.margin_right
                mt, mb = tf.margin_top, tf.margin_bottom
                need = need_height(tf, sh.width, ml, mr, mt, mb)
                have = sh.height / EMU_PER_PT
                if (need - have) > 0.6 * need_height.max_size * LINE:
                    issues.append((si, "枠", tf.text.replace("\n", "／")[:40], round(have), round(need)))
            if sh.has_table:
                tbl = sh.table
                grow = 0.0
                for ri, row in enumerate(tbl.rows):
                    row_need = row.height / EMU_PER_PT
                    for ci, col in enumerate(tbl.columns):
                        c = tbl.cell(ri, ci)
                        n = need_height(c.text_frame, col.width, c.margin_left, c.margin_right,
                                        c.margin_top, c.margin_bottom)
                        if n > row_need:
                            if (n - row.height / EMU_PER_PT) > 0.6 * need_height.max_size * LINE:
                                issues.append((si, f"表{ri}行{ci}列", c.text_frame.text.replace("\n", "／")[:40],
                                               round(row.height / EMU_PER_PT), round(n)))
                            row_need = n
                    grow += row_need - row.height / EMU_PER_PT
                if grow > 14:
                    issues.append((si, "表全体", f"表が{grow / 28.35:.1f}cm伸びる", 0, 0))
    return issues


if __name__ == "__main__":
    res = check(sys.argv[1])
    for i in res:
        print(f"p{i[0]:02d} {i[1]:8s} 枠{i[3]}pt→必要{i[4]}pt  {i[2]}")
    print(f"計 {len(res)} 件")
