"""ドコモ本社向け「イベント即展開キット」企画書 pptx 生成スクリプト（v2）.

基本パッケージを軸に、コンテンツ型パッケージ（WS型・抽選会型など）と
大型会場の追加セットA/B/Cを、画像・表・グラフで見せる構成。
文字はすべてメイリオ（latin / 東アジア / complex の3系統とも指定）。
"""
import copy
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.oxml.ns import qn

RED = RGBColor(0xCC, 0x00, 0x33)
DARKRED = RGBColor(0x99, 0x00, 0x26)
DARK = RGBColor(0x22, 0x22, 0x22)
GRAY = RGBColor(0x6B, 0x6B, 0x6B)
MID = RGBColor(0xBB, 0xBB, 0xBB)
LIGHT = RGBColor(0xF4, 0xF4, 0xF4)
PINK = RGBColor(0xFB, 0xE9, 0xED)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
FONT = "メイリオ"
IMG = "img/"

prs = Presentation()
prs.slide_width = Emu(12192000)
prs.slide_height = Emu(6858000)
BLANK = prs.slide_layouts[6]
CM = 360000


def cm(v):
    return Emu(int(v * CM))


def meiryo_rpr(rPr):
    """rPr要素に latin / ea / cs すべてメイリオを指定する."""
    for tag in ("a:latin", "a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = rPr.makeelement(qn(tag), {})
            rPr.append(el)
        el.set("typeface", FONT)


def style_run(r, size, color=DARK, bold=False):
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    meiryo_rpr(r._r.get_or_add_rPr())


def fill_tf(tf, lines, size, color=DARK, bold=False, align=PP_ALIGN.LEFT,
            first_bold=None, first_size=None, first_color=None, spacing=None):
    lines = lines if isinstance(lines, list) else [lines]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        if spacing:
            p.space_after = Pt(spacing)
        r = p.add_run()
        r.text = line
        if i == 0 and first_bold is not None:
            style_run(r, first_size or size, first_color or color, first_bold)
        else:
            style_run(r, size, color, bold)
        # 段落の終端記号にもフォントを指定
        meiryo_rpr(p._p.get_or_add_endParaRPr())


def text(slide, x, y, w, h, body, size=14, color=DARK, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=None):
    tb = slide.shapes.add_textbox(cm(x), cm(y), cm(w), cm(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = cm(0.1)
    fill_tf(tf, body, size, color, bold, align, spacing=spacing)
    return tb


def box(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.RECTANGLE,
        body=None, size=12, color=DARK, bold=False, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP, head=None, head_size=None, head_color=None,
        spacing=None, lw=1.25):
    s = slide.shapes.add_shape(shape, cm(x), cm(y), cm(w), cm(h))
    s.shadow.inherit = False
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(lw)
    if body is not None or head is not None:
        tf = s.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = cm(0.3)
        tf.margin_top = tf.margin_bottom = cm(0.15)
        lines = body if isinstance(body, list) else ([body] if body is not None else [])
        if head is not None:
            fill_tf(tf, [head] + lines, size, color, bold, align, first_bold=True,
                    first_size=head_size or size + 1, first_color=head_color or color,
                    spacing=spacing)
        else:
            fill_tf(tf, lines, size, color, bold, align, spacing=spacing)
    return s


def arrow(slide, x, y, w=1.0, h=0.8, color=RED, shape=MSO_SHAPE.RIGHT_ARROW):
    a = slide.shapes.add_shape(shape, cm(x), cm(y), cm(w), cm(h))
    a.fill.solid()
    a.fill.fore_color.rgb = color
    a.line.fill.background()
    a.shadow.inherit = False


def picture(slide, name, x, y, w=None, h=None, caption=True):
    kw = {}
    if w is not None:
        kw["width"] = cm(w)
    if h is not None:
        kw["height"] = cm(h)
    pic = slide.shapes.add_picture(IMG + name, cm(x), cm(y), **kw)
    if caption:
        pw = pic.width / CM
        ph = pic.height / CM
        box(slide, x + pw - 3.6, y + ph - 0.75, 3.5, 0.65, fill=WHITE,
            body="イメージ（AI生成）", size=8, color=GRAY, align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE)
    return pic


def table(slide, rows, x, y, widths, row_h=0.9, size=11, head_fill=RED,
          first_col_bold=True, zebra=True, aligns=None, highlight_rows=()):
    nr, nc = len(rows), len(rows[0])
    shp = slide.shapes.add_table(nr, nc, cm(x), cm(y), cm(sum(widths)), cm(row_h * nr))
    tbl = shp.table
    for j, w in enumerate(widths):
        tbl.columns[j].width = cm(w)
    for i in range(nr):
        tbl.rows[i].height = cm(row_h)
        for j in range(nc):
            c = tbl.cell(i, j)
            c.margin_left = c.margin_right = cm(0.15)
            c.margin_top = c.margin_bottom = cm(0.05)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            if i == 0:
                c.fill.fore_color.rgb = head_fill
            elif i in highlight_rows:
                c.fill.fore_color.rgb = PINK
            else:
                c.fill.fore_color.rgb = LIGHT if (zebra and i % 2) else WHITE
            tf = c.text_frame
            tf.word_wrap = True
            al = PP_ALIGN.LEFT
            if aligns:
                al = aligns[j]
            if i == 0:
                al = PP_ALIGN.CENTER
            fill_tf(tf, str(rows[i][j]).split("\n"), size,
                    WHITE if i == 0 else (RED if rows[i][j] in ("◎",) else DARK),
                    bold=(i == 0 or (j == 0 and first_col_bold) or rows[i][j] == "◎"),
                    align=al)
    return tbl


def chart_fonts(chart, size=11):
    chart.font.size = Pt(size)
    chart.font.color.rgb = DARK
    meiryo_rpr(chart.font._rPr)


page = {"n": 0}


def new_slide(title, lead=None, section=None):
    page["n"] += 1
    s = prs.slides.add_slide(BLANK)
    box(s, 0, 0, 0.35, 2.3, fill=RED)
    if section:
        text(s, 1.0, 0.4, 20, 0.6, section, size=10, color=RED, bold=True)
    text(s, 1.0, 0.8, 32, 1.2, title, size=22, bold=True)
    if lead:
        text(s, 1.0, 2.0, 32, 0.9, lead, size=12, color=GRAY)
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, cm(1.0), cm(18.1), cm(32.8), cm(18.1))
    ln.line.color.rgb = RGBColor(0xDD, 0xDD, 0xDD)
    text(s, 1.0, 18.25, 20, 0.6, "株式会社DreamCreation｜イベント即展開キットのご提案",
         size=8, color=GRAY)
    text(s, 24, 18.25, 8.8, 0.6, f"NTT DOCOMO Confidential   {page['n']:02d}",
         size=8, color=GRAY, align=PP_ALIGN.RIGHT)
    return s


def badge(slide, x, y, label, w=3.2, fill=RED):
    box(slide, x, y, w, 0.8, fill=fill, shape=MSO_SHAPE.ROUNDED_RECTANGLE, body=label,
        size=10, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


# ================================================================ 01 表紙
page["n"] += 1
s = prs.slides.add_slide(BLANK)
picture(s, "basic.jpg", 16.9, 0, h=19.05, caption=False)
box(s, 0, 0, 17.4, 19.05, fill=WHITE)
box(s, 0, 0, 0.9, 19.05, fill=RED)
text(s, 2.2, 2.3, 15, 1.4, ["株式会社NTTドコモ", "チャネル統括部 イベントマネジメント担当 御中"],
     size=12, color=GRAY)
text(s, 2.2, 5.0, 15, 1.2, "イオンモール向け", size=24, bold=True)
text(s, 2.2, 6.3, 15, 4.3, ["イベント即展開キット", "のご提案"], size=36, bold=True, color=RED)
text(s, 2.2, 10.7, 14.8, 3.2,
     ["基本パッケージ1ケースで、どの会場でも", "15分でイベント感のある売り場をつくる。",
      "中身は型パッケージで、WSにも抽選会にも。"], size=14, spacing=4)
bx = 2.2
for t, bw in [("基本パッケージ", 3.7), ("＋コンテンツ型パッケージ", 5.7), ("＋大型セットA/B/C", 4.8)]:
    badge(s, bx, 14.3, t, w=bw)
    bx += bw + 0.25
text(s, 2.2, 16.5, 14, 0.8, "株式会社DreamCreation｜2026年12月", size=12, color=GRAY)
box(s, 29.9, 17.9, 3.6, 0.7, fill=WHITE, body="イメージ（AI生成）", size=8, color=GRAY,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 02 全体像
s = new_slide("提案の全体像：基本パッケージを軸に「足していく」",
              "どの会場・どのイベントでも基本パッケージは同じ。コンテンツと会場規模に合わせて足すだけです",
              "SUMMARY")
cols = [("STEP1", "基本パッケージ", "basic.jpg", ["1ケース・2名・15分で展開", "クロス／タペストリー／のぼり", "POP差込什器／区画サイン",
                                              "どの会場でもイベント感"]),
        ("STEP2", "＋コンテンツ型パッケージ", "squeeze.jpg", ["型ごとに企画・制作物・展開を統一", "ワークショップ型／抽選会型", "遊具型／ゲーム型",
                                                  "追加の設営は10分程度"]),
        ("STEP3", "＋大型セット A／B／C", "large.jpg", ["大型会場だけ追加", "A ビッグバナー", "B 入口アーチ",
                                                 "C 導線・装飾（足あと誘導）"])]
for i, (st, t, img, items) in enumerate(cols):
    x = 1.0 + i * 11.0
    box(s, x, 3.2, 10.0, 1.2, fill=RED if i == 0 else DARKRED, body=f"{st}　{t}", size=15,
        color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    picture(s, img, x, 4.4, w=10.0)
    box(s, x, 11.15, 10.0, 4.4, fill=PINK if i == 0 else LIGHT,
        body=["・" + it for it in items], size=13, bold=False, spacing=3)
    if i < 2:
        text(s, x + 10.05, 8.0, 0.9, 1.2, "＋", size=28, color=RED, bold=True, align=PP_ALIGN.CENTER)
box(s, 1.0, 15.9, 31.8, 1.8, fill=WHITE, line=RED,
    body="会場が決まったら選ぶのは2つだけ ──「コンテンツの型（WS／抽選会／遊具／ゲーム）」と「会場規模（中小／大型）」",
    size=14, bold=True, color=RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 03 課題
s = new_slide("提案背景：イオンモールのイベント現場で起きていること",
              "九州エリアのドコモイベント運営（2026年度3Q〜4Q）で当社が見てきた課題", "BACKGROUND")
issues = [
    ("01", "会場ごとに規模がバラバラ", "1F大型広場（150〜200㎡）から、ブリッジのテーブル2〜3台まで。毎回レイアウトと持ち物を組み直している。"),
    ("02", "設営時間が短い", "初日8:30搬入→10:00開始が基本。施設ごとの備品ルールもあり、準備に手間取ると初動が遅れる。"),
    ("03", "見た目・告知の品質がバラつく", "代理店によって掲出が弱い会場がある。ドコモとしての見え方が統一されにくい。"),
    ("04", "イベントが日常化し、素通りされる", "来館者がイベントに慣れている。フリーキャッチだけでは足が止まらず、コンテンツと演出が要る。"),
    ("05", "規制が厳しく、指摘が制限に直結", "リースライン・通路確保・掲出物のルールが施設ごとに違う。指摘が重なると施設との関係が悪化する。"),
    ("06", "コンテンツを変えるたびに作り直し", "WS・抽選会・ゲームと中身が変わるたびに、POPや什器を個別に手配している。"),
]
for i, (n, t, d) in enumerate(issues):
    col, row = i % 3, i // 3
    x = 1.0 + col * 10.65
    y = 3.3 + row * 6.0
    box(s, x, y, 10.2, 5.5, fill=LIGHT)
    box(s, x, y, 10.2, 0.2, fill=RED)
    text(s, x + 0.4, y + 0.5, 2.5, 1.4, n, size=26, color=RED, bold=True)
    text(s, x + 0.4, y + 1.9, 9.4, 1.0, t, size=14, bold=True)
    text(s, x + 0.4, y + 3.0, 9.4, 2.4, d, size=11, color=GRAY)
box(s, 1.0, 15.5, 31.8, 2.1, fill=PINK,
    body="→ 「会場ごとに毎回つくる」をやめ、どこでも使える土台＝基本パッケージを標準化することが解決の近道です",
    size=14, bold=True, color=RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 04 なぜこの組み合わせか
s = new_slide("なぜ基本パッケージを「この組み合わせ」にしたのか",
              "イベント部隊が使う前提で、3つの条件をすべて満たす品目だけを選びました", "WHY BASIC PACKAGE")
reqs = [("条件1", "2名・15分以内で展開", "工具なし・組立て式の品目だけ。\n撤収は10分以内が目標"),
        ("条件2", "1ケースで配送・返送", "キャスター付き1ケースに全部収まる。\n重さは30kg以内が目標"),
        ("条件3", "どの会場でもイベント感", "遠くから見える高さ・ブランドの色・\n区画づくりを、狭い会場でも出せる")]
for i, (n, t, d) in enumerate(reqs):
    x = 1.0 + i * 10.65
    box(s, x, 3.1, 10.2, 2.9, fill=RED, head=f"{n}｜{t}", body=d.split("\n"), size=11,
        color=WHITE, head_size=15, anchor=MSO_ANCHOR.MIDDLE)
rows = [["品目", "遠くから\n見える", "ブランド\n統一", "区画\nづくり", "コンテンツ\nの土台", "設営\n目安", "重さ\n目安", "選んだ理由"],
        ["ストレッチ式テーブルクロス", "○", "◎", "○", "○", "2分", "1.5kg", "施設の机に被せるだけで売り場の色が変わる。シワになりにくい"],
        ["ロールアップ式タペストリー", "◎", "◎", "○", "−", "3分", "6kg", "引き上げるだけで高さ2mの背景に。どの会場でも背景をつくれる"],
        ["のぼり（折りたたみベース）", "◎", "○", "○", "−", "5分", "4kg", "通路側からの目印。ベースは注水式で、空にして運べる"],
        ["POP差込什器（折りたたみ）", "○", "◎", "−", "◎", "4分", "4kg", "POPを挿し替えるだけでWS・抽選会に変わる、キットの要"],
        ["区画・待機列サイン", "−", "○", "◎", "○", "3分", "1kg", "リースライン内で完結させ、通路をふさがない"],
        ["卓上POPスタンド・告知物", "−", "◎", "−", "◎", "2分", "1.5kg", "料金相談・光・dカードなど訴求の差し替え用"]]
table(s, rows, 1.0, 6.4, [6.4, 2.2, 2.2, 2.2, 2.4, 2.0, 2.0, 12.4], row_h=1.05, size=10,
      aligns=[PP_ALIGN.LEFT] + [PP_ALIGN.CENTER] * 6 + [PP_ALIGN.LEFT])
box(s, 1.0, 14.0, 31.8, 3.6, fill=LIGHT, head="あえて入れなかった物", body=[
    "・テント・大型パネル：重く、施設の高さ制限・掲出ルールに当たりやすい → 大型会場だけの追加セットへ",
    "・照明・音響：電源と施設の許可が必要 → 会場ごとの判断にする",
    "・机・椅子：施設備品を使う会場が多く、運ぶと重くなる → クロスで見た目をそろえる"],
    size=11, head_size=13)
text(s, 1.0, 17.55, 31.8, 0.5, "※設営・重さは目安（試作で実測して確定）。◎＝特に効く　○＝効く　−＝対象外",
     size=8, color=GRAY)

# ================================================================ 05 基本パッケージの中身
s = new_slide("基本パッケージの中身：キャスター付き1ケースに全部入る",
              "ケースの蓋の裏に「収納図」と「チェックリスト」。入れる場所が決まっているので、戻すときも迷いません",
              "BASIC PACKAGE")
picture(s, "flatlay.jpg", 1.0, 3.1, w=14.6)
rows = [["品目", "数量", "収納時サイズ（目安）", "重さ（目安）"],
        ["ストレッチ式テーブルクロス", "3枚", "たたんでA4程度", "1.5kg"],
        ["ロールアップ式タペストリー", "2本", "W900×φ100の筒", "6.0kg"],
        ["のぼり（折りたたみベース）", "2本", "ポールは90cmに分割", "4.0kg"],
        ["POP差込什器（折りたたみ）", "2台", "平らに折りたたみ", "4.0kg"],
        ["区画・待機列サイン", "1式", "床サイン・受付札", "1.0kg"],
        ["卓上POPスタンド・告知物", "6点", "A4〜B0対応", "1.5kg"],
        ["工具・消耗品・マニュアル", "1式", "養生・結束バンド等", "1.5kg"],
        ["キャスター付きハードケース", "1台", "W1000×D450×H450", "8.0kg"],
        ["合計", "", "", "約27.5kg"]]
table(s, rows, 16.2, 3.1, [7.0, 1.6, 5.4, 2.6], row_h=0.92, size=10, highlight_rows=(9,),
      aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.RIGHT])
box(s, 1.0, 13.2, 10.2, 4.4, fill=PINK, head="1名で運べる",
    body=["キャスター付き・30kg以内を目標。", "搬入口から会場まで1人で移動できます"], size=11, head_size=14,
    head_color=RED)
box(s, 11.8, 13.2, 10.2, 4.4, fill=PINK, head="1ケースで発送・返送",
    body=["ケース単位で発送。返送伝票を同梱し、", "撤収後はそのまま送り返すだけ"], size=11, head_size=14,
    head_color=RED)
box(s, 22.6, 13.2, 10.2, 4.4, fill=PINK, head="なくさない・忘れない",
    body=["蓋裏の収納図とチェックリストで確認。", "返却時は写真1枚で報告"], size=11, head_size=14,
    head_color=RED)

# ================================================================ 06 15分で展開
s = new_slide("基本パッケージだけで、2名・15分でこの売り場に",
              "工具を使わない品目だけなので、初めてのスタッフでもマニュアルどおりに組めば同じ完成形になります",
              "BASIC PACKAGE")
picture(s, "basic.jpg", 1.0, 3.1, w=13.6)
# ガントチャート
steps = [("開梱・配置決め", 0, 2), ("クロス掛け", 2, 2), ("タペストリー", 4, 3), ("POP什器組立て", 7, 4),
         ("POP差し込み", 11, 2), ("最終確認", 13, 2),
         ("のぼり（注水）", 2, 5), ("区画・待機列サイン", 7, 3), ("卓上POP・告知物", 10, 3)]
labels = ["Aさん｜" + st[0] if i < 6 else "Bさん｜" + st[0] for i, st in enumerate(steps)]
cd = CategoryChartData()
cd.categories = labels[::-1]
cd.add_series("開始", [st[1] for st in steps][::-1])
cd.add_series("所要（分）", [st[2] for st in steps][::-1])
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED, cm(15.2), cm(3.0), cm(17.6), cm(10.4), cd)
ch = gf.chart
chart_fonts(ch, 10)
ch.has_legend = False
ser0, ser1 = ch.plots[0].series
ser0.format.fill.background()
ser0.format.line.fill.background()
ser1.format.fill.solid()
ser1.format.fill.fore_color.rgb = RED
ch.plots[0].gap_width = 45
ser1.data_labels.show_value = True
ser1.data_labels.number_format = '0"分"'
ser1.data_labels.number_format_is_linked = False
ser1.data_labels.position = XL_LABEL_POSITION.CENTER
ser1.data_labels.font.color.rgb = WHITE
ser1.data_labels.font.size = Pt(9)
meiryo_rpr(ser1.data_labels.font._rPr)
va = ch.value_axis
va.minimum_scale = 0
va.maximum_scale = 15
va.major_unit = 5
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = MID
va.tick_labels.number_format = '0"分"'
va.tick_labels.number_format_is_linked = False
ch.category_axis.tick_labels.font.size = Pt(9)
text(s, 15.2, 13.3, 17.6, 0.6, "設営タイムライン（2名・目標）　Aさん：背景と土台／Bさん：外まわりと区画",
     size=9, color=GRAY, align=PP_ALIGN.CENTER)
kp = [("15分", "設営（2名）"), ("10分", "撤収（2名）"), ("1ケース", "配送・返送"), ("0本", "使う工具")]
for i, (v, l) in enumerate(kp):
    x = 1.0 + i * 8.0
    box(s, x, 14.3, 7.6, 3.3, fill=PINK if i else RED)
    text(s, x, 14.5, 7.6, 1.8, v, size=30, bold=True, color=WHITE if i == 0 else RED, align=PP_ALIGN.CENTER)
    text(s, x, 16.3, 7.6, 0.9, l + "（目標）", size=12, color=WHITE if i == 0 else DARK,
         align=PP_ALIGN.CENTER, bold=True)

# ================================================================ 07 配送・返送
s = new_slide("配送も、戻すときも簡単に：ケースが「行って帰ってくる」運用",
              "大阪拠点から発送し、撤収後はそのまま返送。検品・補充してから次の会場へ回します", "LOGISTICS")
picture(s, "case.jpg", 1.0, 3.1, w=13.0)
flow = [("発注", "1ヶ月前まで\n規模とコンテンツを選ぶ"), ("発送", "大阪拠点から\nケース単位で発送"),
        ("受取・設営", "会場で受け取り\n2名・15分で展開"), ("撤収", "収納図どおりに\n10分で片付け"),
        ("返送", "同梱の伝票で\nそのまま送り返す"), ("検品・補充", "大阪で点検・補充\n次の会場へ")]
for i, (t, d) in enumerate(flow):
    row, col = i // 3, (i % 3 if i < 3 else 2 - i % 3)
    x = 14.8 + col * 6.1
    y = 3.1 + row * 4.2
    box(s, x, y, 5.3, 3.5, fill=RED if i in (2, 3) else LIGHT, head=t, body=d.split("\n"), size=10,
        head_size=13, color=WHITE if i in (2, 3) else DARK, align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE)
    if i in (0, 1):
        arrow(s, x + 5.35, y + 1.4, 0.7, 0.7)
    if i in (3, 4):
        arrow(s, x - 0.75, y + 1.4, 0.7, 0.7, shape=MSO_SHAPE.LEFT_ARROW)
arrow(s, 29.65, 6.65, 0.8, 0.6, shape=MSO_SHAPE.DOWN_ARROW)
text(s, 14.8, 11.4, 18, 0.6, "検品・補充が済んだケースは、そのまま次の会場へ発送します。",
     size=9, color=GRAY)
rows = [["戻すときの仕組み", "内容"],
        ["収納図", "蓋の裏に「どこに何を入れるか」を写真で表示"],
        ["チェックリスト", "品目と数を指差し確認。足りない物はその場で報告"],
        ["返送伝票", "ケースに同梱。撤収後すぐ発送できる"],
        ["写真報告", "収納後のケースを撮って送るだけで返却完了"],
        ["ケース番号", "どの会場にどのケースが行ったかを台帳で管理"]]
table(s, rows, 14.8, 12.2, [5.0, 13.0], row_h=0.9, size=10)
box(s, 1.0, 12.0, 13.0, 5.6, fill=PINK, head="配送の考え方", body=[
    "・発送は大阪拠点から（10月30日ご提案の運用と共通）",
    "・会場規模・コンテンツが違っても、基本パッケージのケースは同じ",
    "・沖縄・北海道など遠方は、早めにパッケージを確定して発送",
    "・配送料は地域・物量に応じて別途お見積り"], size=11, head_size=13, head_color=RED)

# ================================================================ 08 どんな会場でも
s = new_slide("どんな会場でも、基本パッケージだけで「イベント感」が出せる",
              "同じ1ケースを、会場の広さに合わせて並べ方を変えるだけ（上から見た配置の一例）", "ANY VENUE")


def floorplan(slide, x, y, w, h, title, sub, layout):
    box(slide, x, y, w, 1.0, fill=RED, body=title, size=13, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(slide, x, y + 1.0, w, h, fill=WHITE, line=MID)
    # 通路
    box(slide, x + 0.2, y + 1.0 + h - 1.5, w - 0.4, 1.3, fill=LIGHT, body="通路（ふさがない）", size=9,
        color=GRAY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    # リースライン
    ll = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, cm(x + 0.5), cm(y + 1.4), cm(w - 1.0), cm(h - 3.2))
    ll.fill.background()
    ll.line.color.rgb = RED
    ll.line.width = Pt(1.5)
    ll.line.dash_style = 4
    ll.shadow.inherit = False
    for kind, ox, oy, ow, oh in layout:
        if kind == "T":
            box(slide, x + ox, y + oy, ow, oh, fill=RED, body="机", size=8, color=WHITE,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        elif kind == "P":
            box(slide, x + ox, y + oy, ow, oh, fill=DARK, body="", size=7)
        elif kind == "F":
            box(slide, x + ox, y + oy, ow, oh, fill=RED, shape=MSO_SHAPE.OVAL)
        elif kind == "S":
            box(slide, x + ox, y + oy, ow, oh, fill=WHITE, line=RED, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
                body="POP", size=7, color=RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, lw=1)
    text(slide, x, y + 1.15 + h, w, 1.6, sub, size=10, color=DARK)


P = 0.35  # タペストリーの厚み
floorplan(s, 1.0, 3.1, 10.2, 7.6, "ブリッジ・小規模（机1〜2台）",
          ["机1〜2台＋タペストリー2本＋のぼり1本", "POP什器は1台を正面に。区画は最小限"],
          [("P", 2.2, 1.8, 2.2, P), ("P", 5.8, 1.8, 2.2, P), ("T", 2.4, 3.2, 2.6, 1.2), ("T", 5.3, 3.2, 2.6, 1.2),
           ("F", 0.8, 1.9, 0.6, 0.6), ("S", 8.2, 3.2, 1.3, 1.2)])
floorplan(s, 11.8, 3.1, 10.2, 7.6, "メイン導線・中規模（机2〜3台）",
          ["机3台＋タペストリー2本＋のぼり2本", "POP什器2台を左右に。待機列サインで列を区画内に"],
          [("P", 1.8, 1.8, 2.2, P), ("P", 6.2, 1.8, 2.2, P), ("T", 1.3, 3.0, 2.4, 1.2), ("T", 3.9, 3.0, 2.4, 1.2),
           ("T", 6.5, 3.0, 2.4, 1.2), ("F", 0.8, 1.9, 0.6, 0.6), ("F", 8.8, 1.9, 0.6, 0.6),
           ("S", 1.3, 4.6, 1.3, 1.0), ("S", 7.6, 4.6, 1.3, 1.0)])
floorplan(s, 22.6, 3.1, 10.2, 7.6, "広場・大型（150㎡〜）",
          ["基本パッケージで受付と相談席をつくり、", "大型セットA/B/Cを足して空間全体を演出"],
          [("P", 1.5, 1.8, 2.2, P), ("P", 6.5, 1.8, 2.2, P), ("T", 1.2, 3.0, 2.4, 1.2), ("T", 3.9, 3.0, 2.4, 1.2),
           ("T", 6.6, 3.0, 2.4, 1.2), ("F", 0.8, 1.9, 0.6, 0.6), ("F", 8.8, 1.9, 0.6, 0.6),
           ("S", 4.45, 4.6, 1.3, 1.0)])
# 凡例
lg = [(RED, MSO_SHAPE.RECTANGLE, "机＋クロス"), (DARK, MSO_SHAPE.RECTANGLE, "タペストリー"),
      (RED, MSO_SHAPE.OVAL, "のぼり"), (WHITE, MSO_SHAPE.ROUNDED_RECTANGLE, "POP什器")]
for i, (c, shp, l) in enumerate(lg):
    box(s, 1.0 + i * 5.0, 13.9, 0.6, 0.5, fill=c, line=RED if c == WHITE else None, shape=shp)
    text(s, 1.8 + i * 5.0, 13.8, 4.0, 0.7, l, size=10)
box(s, 21.0, 13.8, 0.9, 0.6, fill=None, line=RED, lw=1.5)
text(s, 22.0, 13.8, 6.0, 0.7, "リースライン（区画）", size=10)
box(s, 1.0, 14.8, 31.8, 2.8, fill=PINK, head="狭い会場でも「イベント感」が出る理由", body=[
    "高さ2mのタペストリーとのぼりで遠くから見つけてもらい、クロスの色で売り場をそろえ、区画サインで「何かやっている場所」をつくる。",
    "この3つは会場の広さに関係なく出せる演出なので、基本パッケージに入れています。"], size=11,
    head_size=13, head_color=RED)

# ================================================================ 09 型で統一する
s = new_slide("コンテンツは「型」で統一する：コンテンツ型パッケージ",
              "個々のコンテンツごとに考えず、「ワークショップ」「抽選会」などの型ごとに、企画・制作物・展開方法を1つに決めます",
              "CONTENT PACKAGE")
box(s, 1.0, 3.1, 31.8, 1.4, fill=PINK,
    body="他キャリアでも、人気コンテンツは「企画・制作物・展開方法」を全国で統一したパッケージとして運用されています。これを、コンテンツの「型」単位で取り入れます。",
    size=11, bold=True, color=RED, anchor=MSO_ANCHOR.MIDDLE)
rows = [["統一するもの", "ワークショップ型", "抽選会型", "遊具型", "ゲーム型"],
        ["企画（狙い・客層）", "親子の滞在時間をつくり\n保護者と会話する", "参加のハードルを下げ\n家族・年配層を集める", "遠くから人を集め\n大きな集客をつくる", "短時間で足を止め\n会話のきっかけに"],
        ["統一物（POP・什器・小物）", "WS用POP・作業台セット\n見本棚・持ち帰り袋", "抽選会POP・抽選機\n景品棚・抽選券", "遊具POP・注意書き\n待機列サイン", "ゲームPOP・ゲーム機\n記録ボード"],
        ["入れ替えるもの", "材料キットだけ\n（スクイーズ等）", "景品だけ", "遊具本体だけ", "ゲーム機だけ"],
        ["レイアウト", "受付→待機→作業台\n→展示→相談席", "受付→抽選→景品\n→相談席", "入口→遊具→出口\n→相談席", "ゲーム台→結果発表\n→相談席"],
        ["運営人員（目安）", "1〜2名", "1名〜", "安全管理1名", "0〜1名"],
        ["追加設営（目標）", "＋10分", "＋10分", "＋20分", "＋5分"]]
table(s, rows, 1.0, 4.9, [6.6, 6.3, 6.3, 6.3, 6.3], row_h=1.5, size=10,
      aligns=[PP_ALIGN.LEFT] + [PP_ALIGN.CENTER] * 4, highlight_rows=(3,))
text(s, 1.0, 15.6, 31.8, 2.0,
     ["・新しいワークショップを始めるときも、材料キットを1つ作るだけ。POP・什器・レイアウト・運営フローはそのまま使えます",
      "・どの代理店・どの会場でも、型ごとに同じ見た目・同じ流れで展開できます（教育・引き継ぎも型単位でできる）"],
     size=11, spacing=3)

# ================================================================ 10 ワークショップ型パッケージ
s = new_slide("ワークショップ型パッケージ：WSはすべてこの形で展開",
              "POP・作業台・見本棚・レイアウトは全WS共通。変えるのは「材料キット」だけです", "WORKSHOP PACKAGE")
picture(s, "squeeze.jpg", 1.0, 3.1, w=16.0)
rows = [["統一物（全WS共通・毎回同じ）", "数量"],
        ["WS用POP（体験案内・所要時間・料金相談）", "4枚"],
        ["作業台セット（作業マット・トレー）", "6席分"],
        ["見本・完成品の展示棚", "1台"],
        ["受付・待機列サイン（定員表示つき）", "1式"],
        ["体験前ヒアリング用 簡易アンケート", "1式"],
        ["持ち帰り袋（ブランドデザイン）", "50枚〜"]]
table(s, rows, 17.6, 3.1, [12.0, 3.2], row_h=0.88, size=10,
      aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER])
box(s, 17.6, 9.6, 15.2, 1.0, fill=DARKRED, body="入れ替えるのは「材料キット」だけ", size=13,
    color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
kits = [("スクイーズ", "色・型を選んで\n持ち帰れる"), ("スノードーム", "冬〜春の\n季節演出に"), ("目印チャーム", "スマホに付けられ\n会話につながる")]
for i, (t, d) in enumerate(kits):
    box(s, 17.6 + i * 5.1, 10.8, 4.9, 3.0, fill=PINK, head=t, body=d.split("\n"), size=10, head_size=13,
        head_color=RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
kp = [("全WS共通", "POP・什器・レイアウト"), ("＋10分", "追加の設営（目標）"), ("1〜2名", "WS運営の人員"), ("6席", "作業台の標準定員")]
for i, (v, l) in enumerate(kp):
    x = 1.0 + i * 8.0
    box(s, x, 14.4, 7.6, 3.2, fill=RED if i == 0 else LIGHT)
    text(s, x, 14.6, 7.6, 1.6, v, size=24, bold=True, color=WHITE if i == 0 else RED, align=PP_ALIGN.CENTER)
    text(s, x, 16.3, 7.6, 0.9, l, size=11, bold=True, color=WHITE if i == 0 else DARK, align=PP_ALIGN.CENTER)

# ================================================================ 11 ワークショップ型の展開ルール
s = new_slide("ワークショップ型の「展開の仕方」も統一する",
              "配置・流れ・役割を型として決めておけば、どの代理店・どの会場でも同じ品質で回せます", "WORKSHOP PACKAGE")
# 配置図（上から見た図）
box(s, 1.0, 3.1, 15.6, 1.0, fill=RED, body="統一レイアウト（上から見た図・中規模の例）", size=12, color=WHITE,
    bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 1.0, 4.1, 15.6, 9.4, fill=WHITE, line=MID)
ll = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, cm(1.5), cm(4.5), cm(14.6), cm(7.0))
ll.fill.background(); ll.line.color.rgb = RED; ll.line.width = Pt(1.5); ll.line.dash_style = 4
ll.shadow.inherit = False
box(s, 1.5, 11.8, 14.6, 1.4, fill=LIGHT, body="通路（ふさがない）", size=9, color=GRAY,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
zones = [("①受付", 2.0, 8.6, 2.8, 2.4, RED), ("②待機", 2.0, 5.0, 2.8, 3.2, GRAY),
         ("③作業台（6席）", 5.4, 6.6, 5.4, 2.6, RED), ("④見本・展示", 5.4, 4.9, 5.4, 1.3, DARKRED),
         ("⑤相談席", 11.4, 6.6, 4.2, 4.4, DARK)]
for t, x, y, w, h, c in zones:
    box(s, x, y, w, h, fill=c, body=t, size=10, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE)
box(s, 5.4, 9.6, 5.4, 1.4, fill=PINK, body="保護者の待ち位置", size=9, color=RED, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
# 流れと役割
rows = [["流れ", "やること", "担当"],
        ["①受付", "体験前に簡易アンケートで困りごと・相談意向を伺う", "販売スタッフ"],
        ["②待機", "列は区画内。待ち時間に料金相談POPを案内", "販売スタッフ"],
        ["③体験", "1回15分程度。子どもが作る間に保護者と会話", "WS運営"],
        ["④展示", "見本で興味を引き、完成品を撮影", "WS運営"],
        ["⑤相談", "相談意向のある方を着座・提案へ", "クローザー"]]
table(s, rows, 17.2, 3.1, [3.0, 9.4, 3.2], row_h=1.0, size=10)
box(s, 17.2, 9.4, 15.6, 4.1, fill=PINK, head="型として決めておくルール", body=[
    "・体験の前に話を伺う（A型）。体験後の声掛けだけにしない",
    "・待機列・保護者の待ち位置はすべてリースライン内",
    "・定員6席。満席時は「次は○分後」札で案内",
    "・朝礼でトーク・役割・注意事項を読み合わせ"], size=10, head_size=12, head_color=RED, spacing=2)
box(s, 1.0, 14.1, 31.8, 3.5, fill=LIGHT, head="型パッケージに同梱するもの（運用の統一）", body=[
    "写真付き設営マニュアル／統一レイアウト図（中小・大型）／受付トーク例／役割表／朝礼チェックシート／日報の記録項目（参加数・着座数・相談意向）"],
    size=11, head_size=13)

# ================================================================ 12 抽選会型パッケージ
s = new_slide("抽選会型パッケージ：同じ基本パッケージの上に",
              "抽選機・POP・景品棚・流れは全抽選会で共通。変えるのは「景品」だけです", "LOTTERY PACKAGE")
picture(s, "lottery.jpg", 1.0, 3.1, w=16.0)
rows = [["統一物（全抽選会共通）", "数量"],
        ["抽選会POP（参加方法・景品案内）", "4枚"],
        ["エア抽選機（送風機付き）", "1台"],
        ["抽選券・抽選ボール", "1式"],
        ["景品棚・景品POP", "1台"],
        ["受付・待機列サイン", "1式"],
        ["当選記録シート・簡易アンケート", "1式"]]
table(s, rows, 17.6, 3.1, [12.0, 3.2], row_h=0.88, size=10,
      aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER])
flow = ["受付・\nアンケート", "抽選", "景品の\nお渡し", "相談席"]
for i, t in enumerate(flow):
    x = 17.6 + i * 3.9
    box(s, x, 9.6, 3.3, 2.0, fill=RED if i == 0 else LIGHT, body=t.split("\n"), size=10, bold=True,
        color=WHITE if i == 0 else DARK, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 3:
        arrow(s, x + 3.33, 10.3, 0.55, 0.6)
text(s, 17.6, 11.9, 15.2, 2.2,
     ["・受付のアンケートで、キャリア・困りごとを伺ってから抽選", "・年配層の多い平日にも参加しやすい",
      "・景品の上限・参加条件は景品表示法とドコモ様のルールに沿って設定"], size=10, spacing=2)
kp = [("全抽選会共通", "抽選機・POP・流れ"), ("＋10分", "追加の設営（目標）"), ("1名〜", "運営の人員"), ("景品だけ", "入れ替えるもの")]
for i, (v, l) in enumerate(kp):
    x = 1.0 + i * 8.0
    box(s, x, 14.4, 7.6, 3.2, fill=RED if i == 0 else LIGHT)
    text(s, x, 14.6, 7.6, 1.6, v, size=24, bold=True, color=WHITE if i == 0 else RED, align=PP_ALIGN.CENTER)
    text(s, x, 16.3, 7.6, 0.9, l, size=11, bold=True, color=WHITE if i == 0 else DARK, align=PP_ALIGN.CENTER)

# ================================================================ 13 遊具型・ゲーム型
s = new_slide("遊具型・ゲーム型パッケージ", "同じ考え方で、型ごとに統一物・入れ替えるもの・展開ルールを決めます",
              "OTHER PACKAGES")
rows = [["", "遊具型パッケージ", "ゲーム型パッケージ"],
        ["狙い", "遠くから人を集め、大きな集客をつくる", "短時間で足を止め、会話のきっかけをつくる"],
        ["統一物", "遊具POP・注意書き・待機列サイン・靴置き・マット", "ゲームPOP・記録ボード・景品カゴ"],
        ["入れ替えるもの", "遊具本体（エアトランポリン等）", "ゲーム機（モグラ叩き・ストップウォッチ・イライラ棒等）"],
        ["統一レイアウト", "入口→遊具→出口→相談席（一方通行）", "ゲーム台→結果発表→相談席"],
        ["展開ルール", "身長・人数制限を掲示。安全管理者が常時付く", "1回1分程度。結果を話題に声を掛ける"],
        ["運営人員（目安）", "安全管理1名", "0〜1名"],
        ["追加設営（目標）", "＋20分（電源・送風機の確認含む）", "＋5分"],
        ["合う会場", "大型（広さ・高さ・電源が必要）", "中小・大型"]]
table(s, rows, 1.0, 3.1, [6.0, 12.9, 12.9], row_h=1.3, size=11)
box(s, 1.0, 15.2, 31.8, 2.4, fill=PINK,
    body=["どの型も「基本パッケージ＋型パッケージ」の組み合わせ。反応が弱ければ、当日中に別の型へ入れ替えられます。",
          "※運営人員・設営時間は目安です（10月30日ご提案のコンテンツ運営条件と整合）"],
    size=11, bold=True, color=RED, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 12 大型会場
s = new_slide("大型会場では、基本パッケージに「A・B・C」を追加",
              "1F広場・センターコート（150〜200㎡）向け。遠くから見つけてもらい、入口から相談席まで一方通行で流します",
              "LARGE VENUE")
picture(s, "large.jpg", 1.0, 3.1, w=16.0)
adds = [("A", "ビッグバナー", "アルミフレーム＋布スクリーン\nつなぎ目なし・防炎\nバッグで持ち運び・繰り返し使用", "2名・15分"),
        ("B", "入口アーチ", "W3000×H2500程度のエアアーチ\n入口を示し、出口と分ける（事前承認制）", "2名・10分"),
        ("C", "足あと誘導・装飾セット", "足あとマーク・矢印で通路から入口へ誘導\nポール・バルーンで待機列と通路を区切る", "2名・15分")]
for i, (k, t, d, tm) in enumerate(adds):
    y = 3.1 + i * 3.45
    box(s, 18.6, y, 2.4, 3.1, fill=RED, body=k, size=30, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, 21.0, y, 11.8, 3.1, fill=LIGHT, head=f"{t}　（{tm}）" if i else f"{t}（{tm}）",
        body=d.split("\n"), size=10, head_size=13, head_color=RED, anchor=MSO_ANCHOR.MIDDLE)
    if i == 0:
        picture(s, "bigbanner.jpg", 28.15, y, h=3.1, caption=False)
# 構成の足し算
parts = [("基本パッケージ", "ケース1", RED), ("型パッケージ", "例：WS型", DARKRED), ("A", "ビッグバナー", GRAY),
         ("B", "入口アーチ", GRAY), ("C", "足あと誘導・装飾", GRAY)]
for i, (t, d, c) in enumerate(parts):
    x = 1.0 + i * 6.45
    box(s, x, 14.1, 5.4, 1.9, fill=c, head=t, body=d, size=10, color=WHITE, head_size=13,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        text(s, x + 5.4, 14.3, 1.05, 1.4, "＋", size=22, bold=True, color=RED, align=PP_ALIGN.CENTER)
box(s, 1.0, 16.3, 31.8, 1.3, fill=PINK,
    body="設営の目標：3〜4名で45〜60分（基本15分と並行してA・B・Cを組む）／入口アーチは施設の高さ制限・掲出ルールを事前に確認",
    size=11, bold=True, color=RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# ================================================================ 12a ビッグバナー
s = new_slide("大型セットA：ビッグバナー（大判バナースタンド）",
              "記者会見や展示会で使われる大判のバナースタンド。会場のどこからでも「ドコモのイベント」と分かる背景をつくります",
              "LARGE VENUE｜BIG BANNER")
picture(s, "bigbanner.jpg", 1.0, 3.1, w=17.0)
rows = [["項目", "仕様の目安"],
        ["構造", "アルミ製フレーム＋布製スクリーン"],
        ["サイズ", "W3000〜6000×H2250程度（会場に合わせて選択）"],
        ["スクリーン", "つなぎ目なしの一枚布・防炎加工"],
        ["運搬", "ハンドバッグ付きで持ち運べる"],
        ["設営・撤収", "2名・15分／10分（目標）"],
        ["繰り返し使用", "フレームは共通、スクリーンだけ季節・商材で差し替え"]]
table(s, rows, 18.6, 3.1, [4.2, 10.0], row_h=1.15, size=10)
pts = [("遠くから見える", "高さ2m超の背景で、広い1F広場でも埋もれない"),
       ("写真に残る", "WSの完成品や抽選の当選を、背景の前で撮影できる"),
       ("差し替えで使い回し", "スクリーンだけ替えれば、季節・キャンペーンごとに更新")]
for i, (t, d) in enumerate(pts):
    x = 1.0 + i * 10.65
    box(s, x, 14.8, 10.2, 2.8, fill=PINK, head=t, body=d, size=11, head_size=14, head_color=RED,
        anchor=MSO_ANCHOR.MIDDLE)
text(s, 18.6, 11.4, 14.2, 2.6,
     ["※仕様・サイズは市販の大判バナースタンドを想定した目安です。",
      "　会場の高さ制限・掲出ルールを会場カルテで確認してから手配します。"], size=9, color=GRAY)

# ================================================================ 12b 足あと誘導
s = new_slide("1Fの広い会場には「足あとマーク」で導線をつくる（大型セットC）",
              "広い広場では会場が人の流れから離れがち。床の足あとで、通路の人を入口まで自然に連れてきます",
              "LARGE VENUE｜FLOOR GUIDE")
picture(s, "footprints.jpg", 1.0, 3.1, w=15.0)
rows = [["床誘導ツール", "仕様の目安", "数量"],
        ["足あとマーク", "片足 約W120×H280mm／再剥離・防滑ラミネート", "40枚（20歩分）"],
        ["矢印マーク", "φ300mm 丸型／曲がり角・分岐に", "6枚"],
        ["案内サイン（床）", "φ450mm「この先 体験受付」等", "2枚"],
        ["入口・出口マーク", "W600×H300mm／入口と出口を分ける", "各1枚"],
        ["貼付キット", "メジャー・貼付位置シート・剥がしヘラ", "1式"]]
table(s, rows, 17.6, 3.1, [4.4, 7.6, 3.2], row_h=1.0, size=10,
      aligns=[PP_ALIGN.LEFT, PP_ALIGN.LEFT, PP_ALIGN.CENTER])
# 導線図
box(s, 17.6, 9.4, 15.2, 0.9, fill=RED, body="足あとの導線（一例）", size=11, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
steps = [("メイン通路", LIGHT, DARK), ("足あと\n約10m", PINK, RED), ("入口アーチ", RED, WHITE),
         ("体験", LIGHT, DARK), ("出口→\n相談席", DARK, WHITE)]
for i, (t, f, c) in enumerate(steps):
    x = 17.6 + i * 3.1
    box(s, x, 10.5, 2.6, 1.9, fill=f, body=t.split("\n"), size=9, color=c, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        arrow(s, x + 2.62, 11.15, 0.45, 0.55)
text(s, 17.6, 12.6, 15.2, 1.6,
     ["・入口までは足あと、体験後は出口マークで相談席へ（一方通行）",
      "・50cm間隔の貼付位置シートで、誰が貼っても同じ間隔に"], size=10, spacing=2)
kp = [("2名・10分", "貼り付け（目標）"), ("5分", "剥がし（目標）"), ("約1kg", "重さ（Cに同梱）"), ("事前承認", "施設の床貼り許可")]
for i, (v, l) in enumerate(kp):
    x = 1.0 + i * 8.0
    box(s, x, 14.4, 7.6, 3.2, fill=RED if i == 3 else LIGHT)
    text(s, x, 14.6, 7.6, 1.6, v, size=22, bold=True, color=WHITE if i == 3 else RED, align=PP_ALIGN.CENTER)
    text(s, x, 16.3, 7.6, 0.9, l, size=11, bold=True, color=WHITE if i == 3 else DARK, align=PP_ALIGN.CENTER)
text(s, 1.0, 13.25, 16.0, 1.0,
     "※区画（リースライン）の外の床に貼る場合は、施設の許可が必要です。許可が出ない会場では区画内だけで使います。",
     size=9, color=GRAY)

# ================================================================ 13 規模別比較
s = new_slide("会場規模別の構成・人数・時間の比較", "どの規模でも基本パッケージが土台。差は「足すもの」だけです",
              "COMPARISON")
rows = [["", "基本のみ", "中小規模", "大型"],
        ["想定会場", "ブリッジ・エスカレーター前", "メイン導線・通路沿いコート", "1F広場・センターコート"],
        ["広さの目安", "机1〜2台", "机2〜3台", "150〜200㎡"],
        ["構成", "基本パッケージ", "基本＋型パッケージ", "基本＋型＋A・B・C"],
        ["ケース数", "1", "2", "3〜4"],
        ["設営人数", "2名", "2名", "3〜4名"],
        ["設営時間（目標）", "15分", "25分", "45〜60分"],
        ["撤収時間（目標）", "10分", "15分", "30〜40分"]]
table(s, rows, 1.0, 3.1, [4.6, 5.6, 5.6, 6.2], row_h=1.12, size=10,
      aligns=[PP_ALIGN.LEFT, PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.CENTER], highlight_rows=(6,))
cd = CategoryChartData()
cd.categories = ["基本のみ", "中小規模", "大型"]
cd.add_series("設営", (15, 25, 60))
cd.add_series("撤収", (10, 15, 40))
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, cm(23.4), cm(3.0), cm(9.4), cm(9.2), cd)
ch = gf.chart
chart_fonts(ch, 10)
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.plots[0].gap_width = 60
for ser, c in zip(ch.plots[0].series, (RED, MID)):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = c
    ser.data_labels.show_value = True
    ser.data_labels.number_format = '0"分"'
    ser.data_labels.number_format_is_linked = False
    ser.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
    ser.data_labels.font.size = Pt(9)
    meiryo_rpr(ser.data_labels.font._rPr)
va = ch.value_axis
va.maximum_scale = 70
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = LIGHT
va.tick_labels.number_format = '0"分"'
va.tick_labels.number_format_is_linked = False
ch.has_title = True
ch.chart_title.text_frame.text = "設営・撤収時間（目標・上限値）"
for p in ch.chart_title.text_frame.paragraphs:
    for r in p.runs:
        style_run(r, 10, DARK, True)
box(s, 1.0, 12.6, 31.8, 3.6, fill=LIGHT, head="数字の扱い", body=[
    "・時間はすべて目標値です。トライアルで規模ごとに実測し、マニュアルと合わせて確定します",
    "・初回は当社スタッフが立ち会い、設営手順を現場に定着させます。重い物は2名以上で扱います",
    "・ケース数は型パッケージ1つの場合。遊具型など大きいものは別送になります"],
    size=11, head_size=13)

# ================================================================ 14 会場カルテ
s = new_slide("企画書・ロケハン資料から「会場カルテ」をつくり、構成を決める",
              "過去資料に眠っている会場情報を整理し、どの規模・どの型パッケージを送るかを事前に決めます", "SYSTEM")
steps = [("STEP1", "資料から抜き出す", ["Google Drive内の企画書", "ロケハン記録・定例資料", "会場写真・配置図",
                                  "→ 面積・搬入条件・掲出ルール", "　 客層・前回の実施内容"]),
         ("STEP2", "会場カルテにまとめる", ["規模判定（基本／中小／大型）", "WS・抽選会・遊具の可否", "掲出できる物・NG事項",
                                    "前回の配置と、その理由", "情報の更新日・確認者"]),
         ("STEP3", "送るものを決める", ["基本パッケージ＋型パッケージ", "大型ならA・B・Cの要否", "配置図のたたき台",
                                 "積載（ケース）リスト", "告知物の掲出案"])]
for i, (n, t, items) in enumerate(steps):
    x = 1.0 + i * 10.9
    box(s, x, 3.1, 9.8, 1.1, fill=RED, body=f"{n}　{t}", size=14, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 4.2, 9.8, 5.6, fill=LIGHT, body=items, size=11, spacing=2)
    if i < 2:
        arrow(s, x + 9.9, 6.5, 0.9, 0.9)
rows = [["会場カルテ（記入イメージ）", "内容"],
        ["会場・場所", "イオンモール○○　1F○○コート"],
        ["面積・規模判定", "約150㎡ → 大型"],
        ["掲出ルール", "ガラス面は実施店舗名・委託先名入りの物のみ可／備品は指定階の物を使用"],
        ["動線", "○○側から人が流れる → 入口をこちら側、相談席は出口側"],
        ["送るもの", "基本パッケージ＋ワークショップ型パッケージ＋A・C（Bは高さ制限のため不可）"]]
table(s, rows, 1.0, 10.3, [7.0, 24.8], row_h=0.95, size=10)
text(s, 1.0, 16.2, 31.8, 1.5,
     ["・資料の読み込みと整理はAIで効率化し、最終判断は人が行います。お客様の個人情報はカルテに載せません",
      "・参照する資料の範囲・閲覧権限・AIの利用範囲は、ドコモ様の基準に合わせて事前に取り決めます"], size=10, color=GRAY)

# ================================================================ 15 KPI
s = new_slide("効果の測り方：トライアルで「導入前／導入後」を比べます",
              "数値はトライアルで実測します。現時点で効果を約束するものではありません", "KPI")
rows = [["見る項目", "測り方", "目標の考え方"],
        ["設営・撤収時間", "規模ごとに実測（ストップウォッチ）", "基本15分／中小25分／大型60分以内"],
        ["準備の手間", "企画〜手配の時間、新しく作った制作物の数", "導入前より減らす"],
        ["見た目の統一", "本社デザインの使用率、掲出不足・掲出ミスの件数", "使用率100％・掲出ミス0件"],
        ["集客・商談", "立ち寄り・体験参加・着座（有効／その他）・PI・純新規", "同じ会場・近い曜日の前回と比べる"],
        ["施設との関係", "リースライン逸脱・通路や掲出への指摘件数", "指摘0件"],
        ["配送・返送", "欠品・破損・返送遅れの件数", "0件"]]
table(s, rows, 1.0, 3.1, [6.4, 14.4, 11.0], row_h=1.2, size=11)
box(s, 1.0, 12.0, 31.8, 4.2, fill=PINK, head="比べ方", body=[
    "・同じ会場・近い曜日で、キット導入前の実施回と比べます",
    "・着座は「有効／その他」に分けて記録し、数だけでなく質も比べます（4Q企画書でご提案した共通定義）",
    "・型パッケージごとに、誘引・参加・着座・成約までを同じ項目で記録し、型同士を比べられるようにします"],
    size=12, head_size=14, head_color=RED)

# ================================================================ 16 リスク
s = new_slide("想定されるリスクと対策", None, "RISK")
rows = [["リスク", "対策"],
        ["施設ごとに掲出・造作ルールが違う", "会場カルテにNG事項を記載。大型セット（特に入口アーチ）は事前承認制"],
        ["ブランドの見え方が崩れる", "本社承認済みのデザインのみ使用。代理店・現場での改変は不可"],
        ["輸送中の破損・紛失", "ケース番号で管理。チェックリストと返却時の写真報告"],
        ["15分で組めない", "写真付きマニュアル＋動画。初回は当社が立ち会い、トライアルで手順を見直す"],
        ["コンテンツが飽きられる", "型は固定し、材料キット・景品など中身だけを季節・商材に合わせて更新"],
        ["段ボール什器の耐久性", "試作は段ボールで検証し、本格導入時は耐久素材への切替を判断"],
        ["社内資料の取り扱い", "参照範囲・閲覧権限・AIの利用範囲をドコモ様の基準で事前に取り決め"]]
table(s, rows, 1.0, 2.9, [11.0, 20.8], row_h=1.75, size=12)

# ================================================================ 17 進め方
s = new_slide("進め方と次のステップ", "小さく試して、測って、広げる", "SCHEDULE")
phases = [("STEP1", "仕様のすり合わせ", ["基本パッケージの品目・デザイン", "型パッケージの種類と統一ルール", "トライアル会場の選定"]),
          ("STEP2", "試作", ["基本パッケージ 1ケース", "型パッケージ 2種（WS型・抽選会型）", "大型セットA・B・C", "マニュアル・動画"]),
          ("STEP3", "トライアル", ["九州のイオンモール3会場", "基本／中小／大型で設営時間を実測", "導入前後のKPI比較"]),
          ("STEP4", "全国展開の判断", ["結果のご報告", "仕様・数量・費用の確定", "全国の配送運用へ"])]
for i, (n, t, items) in enumerate(phases):
    x = 1.0 + i * 8.0
    box(s, x, 3.1, 7.6, 1.5, fill=RED, shape=MSO_SHAPE.PENTAGON if i < 3 else MSO_SHAPE.RECTANGLE,
        body=[n, t], size=13, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 4.8, 7.6, 4.8, fill=LIGHT, body=["・" + it for it in items], size=11, spacing=2)
box(s, 1.0, 10.2, 15.6, 7.4, fill=WHITE, line=GRAY, head="費用の考え方（詳細は別途お見積り）", body=[
    "・初期制作費（基本パッケージ・型パッケージ・大型セット）",
    "・利用料（イベント単位／月額）",
    "・配送料（地域・物量に応じて別途）",
    "・設営立ち会い・運営（必要な場合）",
    "※10月30日ご提案の料金体系と整合させます"], size=12, head_size=14, spacing=2)
box(s, 17.2, 10.2, 15.6, 7.4, fill=PINK, head="本日ご相談したいこと", body=[
    "・基本パッケージの品目と、15分・1ケースという条件",
    "・型パッケージの優先順（WS型・抽選会型・遊具型・ゲーム型）",
    "・大型セットA・B・Cの要否と、施設への確認の流れ",
    "・トライアル会場と時期",
    "・会場カルテで参照してよい資料の範囲"], size=12, head_size=14, head_color=RED, spacing=2)

# テーマフォントもメイリオに（未指定の箇所が出ても揃うように）
for slide_master in prs.slide_masters:
    theme_part = None
    for rel in slide_master.part.rels.values():
        if rel.reltype.endswith("/theme"):
            theme_part = rel.target_part
    if theme_part is not None:
        xml = theme_part.blob.decode("utf-8")
        import re
        xml = re.sub(r'(<a:(?:majorFont|minorFont)>\s*<a:latin typeface=")[^"]*(")', r"\1" + FONT + r"\2", xml)
        xml = re.sub(r'(<a:(?:majorFont|minorFont)>\s*<a:latin[^>]*/>\s*<a:ea typeface=")[^"]*(")',
                     r"\1" + FONT + r"\2", xml)
        theme_part._blob = xml.encode("utf-8")

prs.save("イベント即展開キット企画書_ドコモ様_DreamCreation_案.pptx")
print("saved", page["n"], "slides")
