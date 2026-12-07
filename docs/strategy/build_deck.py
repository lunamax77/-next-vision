"""ネクストビジョン 成長戦略(4期目標) 社内会議資料を生成する。 python3 build_deck.py"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

NAVY = RGBColor(0x26, 0x57, 0x6E); INK = RGBColor(0x22, 0x38, 0x4F)
ORANGE = RGBColor(0xF5, 0xA6, 0x23); CORAL = RGBColor(0xE5, 0x62, 0x4C)
BLUE = RGBColor(0x3E, 0x9B, 0xD8); GRAY = RGBColor(0x7E, 0x8A, 0x96)
LIGHT = RGBColor(0xFF, 0xF3, 0xE0); WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xEF, 0xE2, 0xCF)
FONT = "Yu Gothic"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
page = [0]


def tb(s, x, y, w, h, text, size=16, bold=False, color=INK, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame; tf.word_wrap = True; tf.vertical_anchor = anchor
    lines = text if isinstance(text, list) else [text]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = ln
        r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color; r.font.name = FONT
        p.alignment = align; p.space_after = Pt(4)
    return box


def bullets(s, x, y, w, h, items, size=16):
    box = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame; tf.word_wrap = True
    for i, it in enumerate(items):
        sub = it.startswith("  ")
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = ("– " if sub else "● ") + it.strip()
        r.font.size = Pt(size - 2 if sub else size); r.font.name = FONT
        r.font.color.rgb = GRAY if sub else INK
        p.level = 1 if sub else 0; p.space_after = Pt(6)
    return box


def rect(s, x, y, w, h, fill, text="", size=14, color=WHITE, bold=True, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    sh = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = fill; sh.line.fill.background()
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = 0.08
    tf = sh.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    lines = text if isinstance(text, list) else [text]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = ln; r.font.size = Pt(size if i == 0 else size - 3)
        r.font.bold = bold if i == 0 else False; r.font.color.rgb = color; r.font.name = FONT
        p.alignment = PP_ALIGN.CENTER
    return sh


def slide(title, kicker=""):
    s = prs.slides.add_slide(BLANK); page[0] += 1
    rect(s, 0, 0, 13.333, 0.12, ORANGE, shape=MSO_SHAPE.RECTANGLE)
    if kicker:
        tb(s, 0.6, 0.35, 12, 0.4, kicker, 12, True, ORANGE)
    tb(s, 0.6, 0.62, 12.2, 0.8, title, 28, True, NAVY)
    tb(s, 0.6, 7.0, 9, 0.35, "株式会社ネクストビジョン｜社内会議資料｜社外秘", 10, color=GRAY)
    tb(s, 12.0, 7.0, 0.8, 0.35, str(page[0]), 10, color=GRAY, align=PP_ALIGN.RIGHT)
    return s


def table(s, x, y, w, h, rows, col_w=None, size=13, highlight_rows=()):
    t = s.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h)).table
    if col_w:
        for i, cw in enumerate(col_w):
            t.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            cell = t.cell(r, c); cell.text = str(val) if val != "" else " "
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            f = p.runs[0].font; f.size = Pt(size); f.name = FONT
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = NAVY; f.color.rgb = WHITE; f.bold = True
            elif r in highlight_rows:
                cell.fill.fore_color.rgb = LIGHT; f.color.rgb = INK; f.bold = True
            else:
                cell.fill.fore_color.rgb = WHITE; f.color.rgb = INK
    return t


import os
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "..", "..", "site", "images")
ICON = os.path.join(HERE, "assets")


def icon(s, name, x, y, size):
    return s.shapes.add_picture(os.path.join(ICON, name + ".png"), Inches(x), Inches(y), Inches(size), Inches(size))


def photo(s, name, x, y, w, h):
    """枠(w×h)に合わせて中央トリミングして配置"""
    path = os.path.join(IMG, name)
    iw, ih = Image.open(path).size
    pic = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))
    box, img = w / h, iw / ih
    if img > box:
        c = (1 - box / img) / 2; pic.crop_left = pic.crop_right = c
    else:
        c = (1 - img / box) / 2; pic.crop_top = pic.crop_bottom = c
    pic.line.color.rgb = WHITE; pic.line.width = Pt(3)
    return pic


def arrow(s, x, y, w, h, col=ORANGE, shape=MSO_SHAPE.RIGHT_ARROW, text="", size=14):
    return rect(s, x, y, w, h, col, text, size, shape=shape)


def bubble(s, x, y, w, h, text, size=14):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGULAR_CALLOUT, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = WHITE; sh.line.color.rgb = ORANGE; sh.line.width = Pt(2)
    sh.adjustments[0] = 0.62; sh.adjustments[1] = 0.85
    tf = sh.text_frame; tf.word_wrap = True; tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    lines = text if isinstance(text, list) else [text]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = ln; r.font.size = Pt(size); r.font.bold = True
        r.font.color.rgb = NAVY; r.font.name = FONT; p.alignment = PP_ALIGN.CENTER
    return sh


def mascot(s, x, y, h, say=None, bw=3.0, bh=0.9):
    s.shapes.add_picture(os.path.join(IMG, "mascot.png"), Inches(x), Inches(y), height=Inches(h))
    if say:
        bubble(s, x - bw - 0.05, y - bh * 0.55, bw, bh, say, 13)


def oval(s, x, y, w, h, fill, text="", size=14, color=WHITE, line=None):
    sh = rect(s, x, y, w, h, fill, text, size, color, shape=MSO_SHAPE.OVAL)
    if line:
        sh.line.color.rgb = line; sh.line.width = Pt(2)
    return sh


def donut(s, x, y, size, cats, vals, cols, label=None, label_size=26):
    cd = CategoryChartData(); cd.categories = cats; cd.add_series("s", vals)
    ch = s.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT, Inches(x), Inches(y), Inches(size), Inches(size), cd).chart
    ch.has_legend = False; ch.has_title = False
    plot = ch.plots[0]
    for i, c in enumerate(cols):
        pt = plot.series[0].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
        pt.format.line.color.rgb = WHITE
    if label:
        tb(s, x, y + size / 2 - 0.4, size, 0.8, label, label_size, True, NAVY, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    return ch


# 1. 表紙 -------------------------------------------------------------
s = prs.slides.add_slide(BLANK); page[0] += 1
rect(s, 0, 0, 13.333, 7.5, NAVY, shape=MSO_SHAPE.RECTANGLE)
photo(s, "klp-event1.jpg", 7.4, 0.9, 5.3, 3.6)
photo(s, "squeeze-event.jpg", 7.4, 4.75, 2.55, 1.9)
photo(s, "license.jpg", 10.15, 4.75, 2.55, 1.9)
rect(s, 0.8, 2.2, 0.12, 2.4, ORANGE, shape=MSO_SHAPE.RECTANGLE)
tb(s, 1.2, 1.6, 6, 0.5, "社内会議資料｜2026年12月", 16, True, ORANGE)
tb(s, 1.2, 2.15, 6.1, 1.6, ["ネクストビジョン", "成長戦略と目標設定"], 38, True, WHITE)
tb(s, 1.2, 3.75, 6.1, 1.2, ["4期 年商 目標5億円／最低3億円", "イベントコンテンツ市場のシェアを取りに行く"], 18, False, WHITE)
tb(s, 1.2, 5.9, 6, 0.5, "株式会社ネクストビジョン｜社外秘", 14, False, RGBColor(0xCB, 0xD6, 0xDE))

# 2. 結論サマリー --------------------------------------------------------
s = slide("本日決めたいこと(結論)", "EXECUTIVE SUMMARY")
cards = [("目標", ["4期 年商5億円", "最低ライン 3億円"], NAVY, "flag"),
         ("ポジション", ["コンテンツ会社として", "本格参入"], BLUE, "bulb"),
         ("市場目標", ["売上シェア 3%", "ターゲット認知 20%"], ORANGE, "chart"),
         ("戦い方", ["ランチェスター戦略", "関西×重点業界に集中"], CORAL, "target")]
for i, (h, body, col, ic) in enumerate(cards):
    x = 0.6 + i * 3.08
    c = rect(s, x, 2.0, 2.9, 1.55, col, [h] + body, 19)
    c.text_frame.margin_top = Inches(0.3)
    oval(s, x + 1.0, 1.4, 0.9, 0.9, WHITE); icon(s, ic, x + 1.05, 1.45, 0.8)
tb(s, 0.6, 3.7, 8, 0.4, "売上の組み立て(4期)", 16, True, NAVY)
rect(s, 0.6, 4.05, 2.6, 1.6, GRAY, ["いま", "通信キャリア", "1本足"], 20)
arrow(s, 3.3, 4.55, 0.7, 0.6)
rect(s, 4.1, 4.05, 2.15, 1.6, NAVY, ["既存拡大", "2.0億", "(最低1.4億)"], 20)
tb(s, 6.25, 4.45, 0.5, 0.8, "+", 36, True, NAVY, PP_ALIGN.CENTER)
rect(s, 6.75, 4.05, 2.15, 1.6, ORANGE, ["新規重点", "3.0億", "(最低1.6億)"], 20)
arrow(s, 9.0, 4.55, 0.7, 0.6)
rect(s, 9.8, 4.05, 2.9, 1.6, CORAL, ["4期 年商", "5.0億円", "(最低3.0億円)"], 22)
tb(s, 0.6, 5.85, 12.2, 1.0, ["新規の第1重点は「自動車ディーラーの来場イベント」/第2 住宅展示場/第3 商業施設",
                              "本日の決裁事項:①目標数値 ②重点市場の順位 ③3期上期の検証アクション"], 15, True, INK)

# 3. 現状認識 ----------------------------------------------------------
s = slide("現状認識:強みはある、売り先が1つしかない", "WHERE WE ARE")
rect(s, 0.6, 1.5, 6.0, 0.5, NAVY, "強み:人を呼べる体験コンテンツと実績", 16)
photo(s, "klp-event2.jpg", 0.6, 2.15, 2.9, 2.0)
photo(s, "squeeze-event.jpg", 3.6, 2.15, 1.45, 2.0)
photo(s, "license.jpg", 5.15, 2.15, 1.45, 2.0)
bullets(s, 0.6, 4.3, 6.1, 2.6, [
    "キッズライセンスパーク:EVカー運転+こども免許証",
    "工作ワークショップ:着座20分=商談時間をつくれる",
    "企画〜運営まで一社完結",
    "実績:NTTドコモ/楽天モバイル/ヨドバシカメラ/イオンモール",
], 14)
rect(s, 6.9, 1.5, 5.85, 0.5, CORAL, "課題:売上を支える柱が1本", 16)
# いま:1本柱
rect(s, 7.0, 2.35, 2.4, 0.45, GRAY, "売上", 14, shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
rect(s, 7.0, 2.8, 2.4, 0.15, GRAY, shape=MSO_SHAPE.RECTANGLE)
rect(s, 7.95, 2.95, 0.5, 1.55, CORAL, "", shape=MSO_SHAPE.RECTANGLE)
tb(s, 7.0, 4.55, 2.4, 0.4, "いま:通信キャリアのみ", 12, True, CORAL, PP_ALIGN.CENTER)
arrow(s, 9.55, 3.3, 0.65, 0.5)
# 4期:4本柱
rect(s, 10.3, 2.35, 2.4, 0.45, NAVY, "売上", 14, shape=MSO_SHAPE.ISOSCELES_TRIANGLE)
rect(s, 10.3, 2.8, 2.4, 0.15, NAVY, shape=MSO_SHAPE.RECTANGLE)
for j, c in enumerate((NAVY, ORANGE, CORAL, BLUE)):
    rect(s, 10.4 + j * 0.6, 2.95, 0.38, 1.55, c, "", shape=MSO_SHAPE.RECTANGLE)
tb(s, 10.3, 4.55, 2.4, 0.4, "4期:4本柱で支える", 12, True, NAVY, PP_ALIGN.CENTER)
bullets(s, 6.9, 5.0, 5.9, 1.9, [
    "1業界の予算方針で売上が大きく振れる",
    "「機材レンタル会社」に見られ、指名されにくい",
    "攻める市場が未定義 → 営業が分散",
    "2期の売上見込:【要記入】",
], 14)

# 4. ポジション宣言 -------------------------------------------------------
s = slide("ネクストビジョンは「イベントコンテンツ会社」になる", "POSITIONING")
rect(s, 0.6, 1.5, 12.1, 0.95, NAVY, ["本格的に事業として、イベントコンテンツの市場シェアを取りに行く",
                                      "機材を貸す会社ではなく、「人を呼ぶ体験」を企画・運営するコンテンツ会社へ"], 22)
rect(s, 0.6, 2.7, 5.3, 0.5, GRAY, "Before:機材レンタル会社", 17)
photo(s, "airizm.jpg", 0.6, 3.3, 2.4, 1.8)
photo(s, "carnival-a.jpg", 3.1, 3.3, 2.8, 1.8)
bullets(s, 0.7, 5.25, 5.2, 1.6, ["遊具・機材を貸すだけ", "単発・受け身の受注", "通信キャリア中心"], 15)
arrow(s, 6.05, 3.85, 1.15, 0.8, ORANGE, text="転換", size=14)
rect(s, 7.35, 2.7, 5.35, 0.5, ORANGE, "After:イベントコンテンツ会社", 17)
photo(s, "klp-event1.jpg", 7.35, 3.3, 2.75, 1.8)
photo(s, "seal-event.jpg", 10.2, 3.3, 1.2, 1.8)
photo(s, "license.jpg", 11.5, 3.3, 1.2, 1.8)
bullets(s, 7.45, 5.25, 5.3, 1.6, ["「集客成果」を売る体験コンテンツ", "年間契約・シリーズ開催", "複数業界から指名される"], 15)

# 5. 目標設定 -----------------------------------------------------------
s = slide("目標設定:4期決算で年商5億円(最低3億円)", "TARGET")
cd = CategoryChartData()
cd.categories = ["2期(見込)", "3期", "4期"]
cd.add_series("最低ライン", (None, 1.3, 3.0))
cd.add_series("目標", (None, 2.0, 5.0))
ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.5), Inches(6.6), Inches(5.3), cd).chart
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(13); ch.legend.font.name = FONT
for ser, col in zip(ch.series, (BLUE, ORANGE)):
    ser.format.fill.solid(); ser.format.fill.fore_color.rgb = col
    ser.data_labels.show_value = True; ser.data_labels.number_format = '0.0"億"'
    ser.data_labels.number_format_is_linked = False; ser.data_labels.font.size = Pt(14)
    ser.data_labels.font.bold = True; ser.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
ch.value_axis.has_major_gridlines = False; ch.value_axis.visible = False
ch.category_axis.tick_labels.font.size = Pt(14); ch.category_axis.tick_labels.font.name = FONT
tb(s, 1.1, 5.2, 1.8, 0.8, ["実績", "【要記入】"], 12, True, GRAY, PP_ALIGN.CENTER)
# 階段の図解
steps = [("2期", "土台づくり", GRAY, 1.0), ("3期", "検証・型化", BLUE, 1.9), ("4期", "量の獲得", ORANGE, 2.9)]
for i, (k, v, col, h) in enumerate(steps):
    x = 7.6 + i * 1.75
    rect(s, x, 6.3 - h, 1.65, h, col, [k, v], 16, shape=MSO_SHAPE.RECTANGLE)
icon(s, "flag", 11.3, 2.25, 0.9)
mascot(s, 7.7, 1.6, 1.4, ["4期で", "5億円へ!"], 1.3, 0.75)
tb(s, 7.6, 6.4, 5.2, 0.5, "3期数値は仮置き。2期実績の確定後に再設定", 12, color=GRAY)

# 6. 市場分析 ----------------------------------------------------------
s = slide("市場分析:狙う市場は約160億円、その3%=約5億円", "MARKET")
oval(s, 0.6, 1.5, 5.4, 5.3, NAVY, "", 14)
oval(s, 1.55, 2.95, 3.5, 3.75, BLUE)
oval(s, 2.45, 4.6, 1.7, 1.9, ORANGE, ["SOM", "3〜5億"], 15)
tb(s, 0.6, 1.75, 5.4, 0.9, ["TAM 4,748億円", "イベント・展示・映像ほか"], 15, True, WHITE, PP_ALIGN.CENTER)
tb(s, 1.55, 3.15, 3.5, 0.9, ["SAM 約160億円", "集客・販促向け体験コンテンツ"], 13, True, WHITE, PP_ALIGN.CENTER)
tb(s, 6.4, 1.5, 6.3, 0.4, "市場規模の積み上げ(仮推計)", 16, True, NAVY)
chain = [("4,748億円", "イベント・展示・映像ほか広告費(電通 2025年)", NAVY),
         ("約1,400億円", "うち店頭・施設の集客/販促型 約3割", BLUE),
         ("約160億円", "うち体験コンテンツ(機材+運営)約1割 = SAM", BLUE),
         ("約4.8億円", "SAMの3% = 4期目標5億円", ORANGE)]
for i, (v, d, col) in enumerate(chain):
    y = 2.0 + i * 1.12
    rect(s, 6.4, y, 2.1, 0.8, col, v, 17)
    tb(s, 8.65, y + 0.12, 4.1, 0.7, d, 14, False, INK, anchor=MSO_ANCHOR.MIDDLE)
    if i < 3:
        arrow(s, 7.25, y + 0.83, 0.4, 0.27, GRAY, MSO_SHAPE.DOWN_ARROW)
tb(s, 6.4, 6.45, 6.4, 0.5, "SAMは仮説値。3期上期に業界別の開催数×単価で検証する", 12, color=GRAY)

# 7. 市場目標 ----------------------------------------------------------
s = slide("市場目標:売上シェア3%/ターゲット認知20%", "MARKET GOALS")
rect(s, 0.6, 1.5, 5.9, 0.5, ORANGE, "売上シェア 3%", 18)
donut(s, 0.7, 2.1, 2.6, ["NV", "その他"], (3, 97), (ORANGE, LINE), "3%")
tb(s, 3.4, 2.5, 3.1, 1.8, ["SAM 約160億円", "× 3%", "≒ 4.8億円", "= 4期目標と一致"], 16, True, INK)
rect(s, 6.85, 1.5, 5.9, 0.5, NAVY, "ターゲット認知 20%", 18)
for i in range(10):
    icon(s, "person_on" if i < 2 else "person_off", 7.0 + (i % 5) * 0.62, 2.2 + (i // 5) * 1.0, 0.85)
tb(s, 10.2, 2.3, 2.6, 1.9, ["10社に2社が", "「キッズ体験なら", "NV」と想起", "(約600社/3,000社)"], 14, True, NAVY)
tb(s, 0.6, 4.45, 12, 0.4, "認知 → 受注の目標ファネル(4期)", 16, True, NAVY)
funnel = [("認知", "600社"), ("商談", "300社"), ("提案・見積", "200社"), ("取引先", "100社"), ("年商", "5億円")]
for i, (k, v) in enumerate(funnel):
    h = 1.35 - i * 0.15
    rect(s, 0.6 + i * 2.45, 4.9 + (1.35 - h) / 2, 2.35, h, [BLUE, BLUE, BLUE, ORANGE, CORAL][i], [k, v], 17,
         shape=MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON)
tb(s, 0.6, 6.35, 12.2, 0.6, "取引先100社 × 平均年間発注 約500万円 = 5億円 ／ 認知率は年1回の簡易調査で測定(実施は代表承認後)", 12, color=GRAY)

# 8. ランチェスター ------------------------------------------------------
s = slide("ランチェスター戦略:弱者は「狭く・深く・一番」を取る", "LANCHESTER")
pr = [("差別化", "KLP・こども免許証など\n他社にない体験", "bulb"),
      ("局地戦", "関西(大阪)に\n地域集中", "flag"),
      ("一騎打ち", "競合の少ない\nディーラー・住宅", "target"),
      ("接近戦", "決裁者へ\n直接営業", "team"),
      ("一点集中", "重点市場に\n営業資源の7割", "chart")]
for i, (k, v, ic) in enumerate(pr):
    x = 0.6 + i * 2.45
    icon(s, ic, x + 0.6, 1.45, 1.05)
    rect(s, x, 2.6, 2.25, 0.5, NAVY, k, 17)
    tb(s, x, 3.15, 2.25, 0.9, v.split("\n"), 13, align=PP_ALIGN.CENTER)
tb(s, 0.6, 4.15, 12, 0.4, "シェア目標値(クープマン)で見るゴール", 16, True, NAVY)
gx, gw, gmax = 0.9, 11.6, 30.0
rect(s, gx, 5.0, gw, 0.35, LINE, shape=MSO_SHAPE.RECTANGLE)
rect(s, gx, 5.0, gw * 26.1 / gmax, 0.35, RGBColor(0xFD, 0xE3, 0xB5), shape=MSO_SHAPE.RECTANGLE)
marks = [(2.8, "拠点 2.8%", "全体市場で3%を取る", BLUE),
         (10.9, "影響 10.9%", "既存:関西の通信キャリア", NAVY),
         (26.1, "優位 26.1%", "重点:関西ディーラーでNo.1", ORANGE)]
for v, k, d, col in marks:
    cx = gx + gw * v / gmax
    rect(s, cx - 0.06, 4.75, 0.12, 0.85, col, shape=MSO_SHAPE.RECTANGLE)
    oval(s, cx - 0.18, 4.6, 0.36, 0.36, col)
    tb(s, cx - 1.4, 5.7, 2.8, 0.9, [k, d], 14, True, col, PP_ALIGN.CENTER)
tb(s, gx, 6.5, 2, 0.3, "0%", 11, color=GRAY); tb(s, gx + gw - 1, 6.5, 1, 0.3, "30%", 11, color=GRAY, align=PP_ALIGN.RIGHT)

# 9. 攻める市場 ----------------------------------------------------------
s = slide("攻める市場の選定:第1重点は「自動車ディーラー」", "TARGET MARKET")
table(s, 0.6, 1.5, 6.6, 4.3, [
    ["市場セグメント", "規模", "競合少", "適合", "横展開", "単価", "計"],
    ["自動車ディーラー", "4", "4", "5", "5", "4", "22"],
    ["通信キャリア(既存)", "3", "3", "5", "4", "4", "19"],
    ["住宅展示場", "3", "4", "4", "4", "4", "19"],
    ["商業施設(SC)", "5", "2", "4", "3", "3", "17"],
    ["家電量販店(直)", "3", "3", "4", "4", "3", "17"],
    ["金融・保険 店頭", "2", "4", "3", "3", "3", "15"],
    ["自治体・地域", "3", "3", "3", "2", "2", "13"],
], [2.3, 0.7, 0.75, 0.7, 0.75, 0.7, 0.7], 12, highlight_rows=(1, 3))
# ポジショニングマップ
mx, my, mw, mh = 7.75, 1.55, 4.9, 4.2
rect(s, mx, my, mw, mh, WHITE, shape=MSO_SHAPE.RECTANGLE).line.color.rgb = LINE
rect(s, mx + mw / 2, my, mw / 2, mh / 2, LIGHT, shape=MSO_SHAPE.RECTANGLE)
tb(s, mx + mw / 2, my + mh / 2 - 0.4, mw / 2 - 0.1, 0.4, "攻める領域", 12, True, ORANGE, PP_ALIGN.RIGHT)
tb(s, mx, my + mh + 0.02, mw, 0.3, "自社適合+横展開性 →", 11, True, GRAY, PP_ALIGN.RIGHT)
tb(s, mx - 0.6, my, 0.55, mh, ["勝", "ち", "や", "す", "さ", "↑"], 11, True, GRAY, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
pts = [("ディーラー", 10, 8, 4, ORANGE), ("通信", 9, 7, 3, NAVY), ("住宅", 8, 8, 3, CORAL),
       ("SC", 7, 5, 5, BLUE), ("量販店", 8, 6, 3, GRAY), ("金融", 6, 7, 2, GRAY), ("自治体", 5, 5, 3, GRAY)]
for name, xv, yv, sz, col in pts:
    d = 0.35 + sz * 0.17
    cx = mx + (xv - 4.0) / 7.0 * mw; cy = my + mh - (yv - 4.0) / 4.8 * mh
    o = oval(s, cx - d / 2, cy - d / 2, d, d, col, name, 10 if d < 0.9 else 11)
tb(s, 7.75, 5.85, 5, 0.3, "円の大きさ=市場規模(仮評価)", 11, color=GRAY)
tb(s, 0.6, 6.0, 7, 0.9, ["5点満点の仮評価。3期上期のヒアリングで検証",
                          "決め手:運転体験=クルマの世界観/週末来場イベントが定例/1系列で複数店舗へ横展開"], 12, color=GRAY)

# 10. 売上構成 ---------------------------------------------------------
s = slide("4期の売上構成:既存ライン拡大 × 新規ランチェスター", "REVENUE MIX")
cd = CategoryChartData()
cd.categories = ["最低 3.0億", "目標 5.0億"]
for name, vals in [("既存:通信キャリア", (1.4, 2.0)), ("新規①ディーラー", (0.8, 1.5)),
                   ("新規②住宅展示場", (0.45, 0.8)), ("新規③商業施設ほか", (0.35, 0.7))]:
    cd.add_series(name, vals)
ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED, Inches(0.6), Inches(1.5), Inches(12.1), Inches(2.7), cd).chart
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(13); ch.legend.font.name = FONT
for ser, col in zip(ch.series, (NAVY, ORANGE, CORAL, BLUE)):
    ser.format.fill.solid(); ser.format.fill.fore_color.rgb = col
    ser.data_labels.show_value = True; ser.data_labels.number_format = '0.0#"億"'
    ser.data_labels.number_format_is_linked = False; ser.data_labels.font.size = Pt(13)
    ser.data_labels.font.color.rgb = WHITE; ser.data_labels.font.bold = True
ch.value_axis.visible = False; ch.value_axis.has_major_gridlines = False
ch.category_axis.tick_labels.font.size = Pt(14); ch.category_axis.tick_labels.font.name = FONT
ch.plots[0].gap_width = 50
for i, (ic, h, v, d, col) in enumerate([
        ("phone", "既存ライン拡大", "2.0億(最低1.4億)・40%", "安定収益の土台/実績の看板", NAVY),
        ("target", "新規ランチェスター", "3.0億(最低1.6億)・60%", "成長エンジン/シェア獲得", ORANGE)]):
    x = 0.6 + i * 6.25
    rect(s, x, 4.45, 5.85, 2.35, LIGHT, "", shape=MSO_SHAPE.ROUNDED_RECTANGLE)
    icon(s, ic, x + 0.3, 4.75, 1.6)
    tb(s, x + 2.1, 4.65, 3.7, 2.0, [h, v, d], 17, True, col, anchor=MSO_ANCHOR.MIDDLE)

# 11. 既存ライン ---------------------------------------------------------
s = slide("構成①既存ライン拡大(通信キャリア):2.0億円", "EXISTING LINE")
tb(s, 0.6, 1.5, 7, 0.5, "既存顧客の売上を4つのレバーで積み上げる", 16, True, NAVY)
levers = [("深耕", "既存先の開催回数UP", "年間シリーズ開催を提案(単発→年契約)"),
          ("横展開", "他キャリア・代理店へ", "au・ソフトバンク系代理店、量販店キャリアコーナー"),
          ("エリア拡大", "関西→北陸・中部", "実績エリアを起点に隣接へ。首都圏は代理店経由"),
          ("単価UP", "運営込みパッケージ", "レンタル→運営代行込みの標準プラン/KLP+工作セット")]
for i, (h, sub, d) in enumerate(levers):
    x = 0.6 + i * 3.08; y = 2.9 - i * 0.4
    rect(s, x, y, 2.9, 0.95, [BLUE, BLUE, NAVY, NAVY][i], [h, sub], 18)
    tb(s, x, y + 1.0, 2.9, 1.0, d, 13, align=PP_ALIGN.CENTER)
photo(s, "klp-event2.jpg", 0.6, 4.9, 2.6, 1.85)
for i, (v, k, col) in enumerate([("25万円", "単価/開催日", BLUE), ("800日", "開催日数/年", BLUE), ("2.0億円", "4期 目標", ORANGE)]):
    x = 3.6 + i * 3.1
    rect(s, x, 5.0, 2.5, 1.35, col, [v, k], 22)
    if i < 2:
        tb(s, x + 2.5, 5.25, 0.6, 0.8, "×" if i == 0 else "=", 30, True, NAVY, PP_ALIGN.CENTER)
tb(s, 3.6, 6.45, 9, 0.4, "最低ライン:22万円 × 640日 = 1.4億円", 13, True, GRAY)

# 12. 新規ランチェスター ---------------------------------------------------
s = slide("構成②新規ランチェスター戦略:3.0億円", "NEW MARKETS")
mk = [("第1重点", "自動車ディーラー", "1.5億", ORANGE, "car",
       ["関西の新車ディーラーを全数リスト化", "大手系列の本部・販社へ直接提案", "週末来場フェアの定番コンテンツに", "1系列の実績→同系列他店へ"]),
      ("第2重点", "住宅展示場", "0.8億", CORAL, "house",
       ["関西の総合住宅展示場の運営会社へ", "来場予約特典にKLP・工作", "着座工作=商談時間の確保"]),
      ("第3/補完", "商業施設(SC)", "0.7億", BLUE, "mall",
       ["イオンモール実績を起点に", "GW・夏休み・年末の年間提案", "エア遊具の月額レンタル"])]
for i, (tag, name, amt, col, ic, body) in enumerate(mk):
    x = 0.6 + i * 3.05
    icon(s, ic, x + 0.95, 1.45, 1.0)
    rect(s, x, 2.55, 2.9, 0.95, col, [f"{tag}｜{amt}", name], 18)
    bullets(s, x, 3.6, 2.95, 2.0, body, 12)
tb(s, 9.85, 1.45, 2.9, 0.4, "営業資源の配分", 15, True, NAVY, PP_ALIGN.CENTER)
donut(s, 9.95, 1.85, 2.7, ["第1", "第2", "第3"], (70, 20, 10), (ORANGE, CORAL, BLUE), "70%", 24)
tb(s, 9.85, 4.55, 2.9, 0.9, ["第1重点 70%", "第2 20%/第3 10%"], 13, True, INK, PP_ALIGN.CENTER)
photo(s, "klp.jpg", 0.6, 5.55, 2.9, 1.35)
rect(s, 3.65, 5.55, 9.1, 1.35, LIGHT,
     ["第1重点で関西No.1(優位目標26.1%)が見えるまで、他市場に資源を広げない",
      "キッズライセンスパークの車種はクルマの世界観そのもの → ディーラーと最も相性が良い"], 16, color=NAVY)

# 13. ロードマップ -------------------------------------------------------
s = slide("ロードマップと3期上期のアクション", "ROADMAP")
phases = [("3期 上期", "検証・型化", NAVY, "bulb",
           ["ディーラー・住宅展示場 各10社にヒアリング", "SAM・セグメント評価の検証", "業界別パッケージと提案資料", "関西ディーラー全数リスト"]),
          ("3期 下期", "初受注・実績化", BLUE, "team",
           ["ディーラー1〜2系列で年間契約", "住宅展示場でテスト開催", "集客効果データを事例化", "既存キャリアの年間シリーズ化"]),
          ("4期", "量の獲得", ORANGE, "flag",
           ["系列内の横展開で開催数拡大", "中部・北陸へ展開", "機材・運営スタッフ増強", "認知20%の達成と測定"])]
for i, (h, sub, col, ic, body) in enumerate(phases):
    x = 0.6 + i * 4.1
    rect(s, x, 2.3, 4.2, 1.0, col, [h, sub], 20, shape=MSO_SHAPE.CHEVRON if i else MSO_SHAPE.PENTAGON)
    icon(s, ic, x + 1.55, 1.25, 0.95)
    bullets(s, x + 0.1, 3.55, 3.85, 2.3, body, 16)
rect(s, 0.6, 5.85, 12.1, 1.0, LIGHT,
     ["社外への働きかけ(ヒアリング・営業・調査・広告)は実行前に代表承認",
      "体制の論点:2,000開催日/年=週末に約20チーム同時稼働 → 機材・人員計画を3期中に"], 14, color=NAVY)

# 14. KPI -----------------------------------------------------------------
s = slide("追いかけるKPI", "KPI")
tiles = [("yen", "年商", "2.0億", "5.0億", NAVY), ("chart", "SAMシェア", "1.3%", "3%", BLUE),
         ("person_on", "ターゲット認知", "8%", "20%", ORANGE), ("team", "取引先数", "40社", "100社", CORAL)]
for i, (ic, k, a, b, col) in enumerate(tiles):
    x = 0.6 + i * 3.08
    rect(s, x, 1.5, 2.9, 2.5, LIGHT, "")
    icon(s, ic, x + 0.15, 1.65, 0.8)
    tb(s, x + 1.0, 1.75, 1.85, 0.6, k, 16, True, col, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, x + 0.15, 2.6, 2.6, 0.4, f"3期 {a}", 14, False, GRAY, PP_ALIGN.CENTER)
    tb(s, x + 0.15, 2.95, 2.6, 0.9, f"4期 {b}", 30, True, col, PP_ALIGN.CENTER)
table(s, 0.6, 4.3, 12.1, 2.0, [
    ["KPI", "3期 目標", "4期 目標", "測り方"],
    ["売上構成(既存:新規)", "70:30", "40:60", "案件管理表"],
    ["重点市場の取引系列", "ディーラー2系列", "ディーラー6系列以上", "案件管理表"],
    ["年間開催日数", "800日", "2,000日", "案件管理表"],
], [3.6, 2.9, 2.9, 2.7], 14)
tb(s, 0.6, 6.45, 12, 0.4, "年商の最低ライン:3期1.3億/4期3.0億。3期の数値は仮置き(2期実績確定後に再設定)", 12, color=GRAY)

out = os.path.join(HERE, "ネクストビジョン_成長戦略_4期目標.pptx")
prs.save(out); print(out)
