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
    lines = [x for l in lines for x in l.split("\n")]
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


# ================================================================ 02 全体像（2系統×2軸）
s = new_slide("提案の全体像：2系統 × 2軸のパッケージ",
              "「汎用」と「ワークショップ専用」の2系統を、それぞれ「基本（中小規模）」と「大型」の2軸で用意します",
              "SUMMARY")
# 列見出し
box(s, 6.6, 3.0, 12.8, 1.0, fill=GRAY, body="基本（中小規模・机1〜3台）", size=13, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 20.0, 3.0, 12.8, 1.0, fill=DARK, body="大型（1F広場・150㎡〜）", size=13, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
rows_def = [("汎用\nパッケージ", "どんなイベントにも", [("basic.jpg", "基本パッケージ", "1ケース／2名・15分／クロス／タペストリー／のぼり／POP什器"),
                                               ("large_p.jpg", "大型パッケージ", "基本パッケージ＋／A ビッグバナー／B 入口アーチ／C 足あと誘導")]),
            ("WS専用\nパッケージ", "ぷにラボ・スノードーム", [("sq_booth.jpg", "WS基本パッケージ", "基本パッケージ＋／作業台6席／見本棚・WS用POP／材料キットだけ入替"),
                                                    ("sq_large.jpg", "WS大型パッケージ", "大型パッケージ＋／WS島2つ（24席）／フォトスポット／保護者待ち")])]
for r, (lab, sub, cells) in enumerate(rows_def):
    y = 4.3 + r * 6.75
    box(s, 1.0, y, 5.3, 6.4, fill=RED if r == 0 else DARKRED, head=lab, body=sub, size=10,
        color=WHITE, head_size=15, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    for c, (img, t, d) in enumerate(cells):
        x = 6.6 + c * 13.4
        box(s, x, y, 12.8, 6.4, fill=PINK if r else LIGHT)
        picture(s, img, x + 0.2, y + 0.2, h=6.0, caption=False)
        text(s, x + 9.3, y + 0.4, 3.4, 1.8, t.replace("パッケージ", "\nパッケージ"), size=12, bold=True, color=RED)
        text(s, x + 9.3, y + 2.4, 3.4, 3.9, d.replace("\n", "／").split("／"), size=9, spacing=2)
box(s, 1.0, 17.55, 31.8, 0.5, fill=None)
text(s, 1.0, 17.45, 31.8, 0.6, "どの組み合わせも土台は基本パッケージ。会場が決まったら「系統（汎用／WS）」と「規模（基本／大型）」を選ぶだけです。画像はイメージ（AI生成）。",
     size=10, bold=True, color=RED, align=PP_ALIGN.CENTER)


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


# ================================================================ ラフ図用ヘルパー
KA = RGBColor(0xE8, 0x62, 0x8F)  # キット用カラー（キャリア色を使わない）
KB = RGBColor(0x7E, 0x6B, 0xB8)


def plan_area(slide, x0, y0, sc, mw, md, title=None, aisle="通路側"):
    """上から見た図の枠（1mグリッド）。sc=1mあたりのcm."""
    box(slide, x0, y0, mw * sc, md * sc, fill=WHITE, line=MID, lw=1)
    for i in range(1, int(mw)):
        ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, cm(x0 + i * sc), cm(y0), cm(x0 + i * sc), cm(y0 + md * sc))
        ln.line.color.rgb = RGBColor(0xEE, 0xEE, 0xEE)
        ln.line.width = Pt(0.5)
    for j in range(1, int(md)):
        ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, cm(x0), cm(y0 + j * sc), cm(x0 + mw * sc), cm(y0 + j * sc))
        ln.line.color.rgb = RGBColor(0xEE, 0xEE, 0xEE)
        ln.line.width = Pt(0.5)
    ll = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, cm(x0), cm(y0), cm(mw * sc), cm(md * sc))
    ll.fill.background(); ll.line.color.rgb = KA; ll.line.width = Pt(1.5); ll.line.dash_style = 4
    ll.shadow.inherit = False
    # 寸法
    text(slide, x0, y0 - 0.65, mw * sc, 0.6, f"← {mw:g}m →", size=9, color=GRAY, align=PP_ALIGN.CENTER)
    text(slide, x0 + mw * sc + 0.1, y0 + md * sc / 2 - 0.3, 1.6, 0.6, f"{md:g}m", size=9, color=GRAY)
    box(slide, x0, y0 + md * sc + 0.1, mw * sc, 0.6, fill=LIGHT, body=f"{aisle}（通路はふさがない）", size=8,
        color=GRAY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def item(slide, x0, y0, sc, mx, my, mw, md, label="", fill=KA, color=WHITE, shape=MSO_SHAPE.RECTANGLE,
         size=7, line=None):
    return box(slide, x0 + mx * sc, y0 + my * sc, mw * sc, md * sc, fill=fill, line=line, shape=shape,
               body=label if label else None, size=size, color=color, bold=True, align=PP_ALIGN.CENTER,
               anchor=MSO_ANCHOR.MIDDLE, lw=1)


def num(slide, x, y, n, d=0.6):
    box(slide, x, y, d, d, fill=DARK, shape=MSO_SHAPE.OVAL, body=str(n), size=7, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def legend_list(slide, x, y, w, entries, size=10, row=0.78):
    for i, (n, t) in enumerate(entries):
        num(slide, x, y + i * row + 0.05, n, 0.55)
        text(slide, x + 0.75, y + i * row - 0.05, w - 0.8, 0.75, t, size=size)


def feet(slide, x, y, n, dx, dy, size=0.35):
    for i in range(n):
        box(slide, x + i * dx, y + i * dy, size, size * 0.6, fill=KA, shape=MSO_SHAPE.OVAL)



# ================================================================ 展開ラフ：基本パッケージ
s = new_slide("展開ラフ案①：基本パッケージ（中小規模）",
              "W4.5m×D3.0mの区画を想定。上から見た配置と、正面から見た高さのイメージ", "ROUGH PLAN｜BASIC")
x0, y0, sc = 1.6, 4.0, 3.0
plan_area(s, x0, y0, sc, 4.5, 3.0)
item(s, x0, y0, sc, 0.5, 0.15, 0.9, 0.18, fill=DARK)
item(s, x0, y0, sc, 3.1, 0.15, 0.9, 0.18, fill=DARK)
item(s, x0, y0, sc, 0.05, 0.1, 0.3, 0.3, fill=KA, shape=MSO_SHAPE.OVAL)
item(s, x0, y0, sc, 4.15, 0.1, 0.3, 0.3, fill=KA, shape=MSO_SHAPE.OVAL)
item(s, x0, y0, sc, 0.45, 1.0, 1.8, 0.6, "机＋クロス", size=8)
item(s, x0, y0, sc, 2.25, 1.0, 1.8, 0.6, "机＋クロス", size=8)
item(s, x0, y0, sc, 0.1, 2.25, 0.5, 0.35, "POP", fill=WHITE, color=KA, line=KA)
item(s, x0, y0, sc, 3.9, 2.25, 0.5, 0.35, "POP", fill=WHITE, color=KA, line=KA)
item(s, x0, y0, sc, 1.6, 2.55, 1.3, 0.3, "待機サイン", fill=PINK, color=KA, size=6)
for (n, mx, my) in [(1, 0.5, 0.45), (2, 0.0, 0.45), (3, 1.2, 1.65), (4, 0.65, 2.25), (5, 2.95, 2.5)]:
    num(s, x0 + mx * sc, y0 + my * sc, n, 0.5)
legend_list(s, 1.6, 14.4, 15, [(1, "タペストリー（W900×H2000）2本：背景"), (2, "のぼり 2本：通路からの目印"),
                               (3, "机＋ストレッチクロス 2台：相談・体験の土台"), (4, "POP差込什器 2台：差し込むPOPで中身を表示"),
                               ], size=9, row=0.72)
text(s, 1.6, 17.3, 15, 0.6, "5：待機・受付サイン（列は区画内）", size=9)
# 正面図
text(s, 18.0, 3.1, 14.8, 0.7, "正面から見た図（高さのイメージ）", size=12, bold=True, color=KA)
gx, gy, gs = 18.3, 12.8, 3.0  # 床の位置、1m=3cm
ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, cm(gx - 0.2), cm(gy), cm(gx + 4.6 * gs * 1.0), cm(gy))
ln.line.color.rgb = DARK; ln.line.width = Pt(1.5)


def elev(mx, mw, mh, fill=KA, label="", color=WHITE, shape=MSO_SHAPE.RECTANGLE, size=7):
    box(s, gx + mx * gs, gy - mh * gs, mw * gs, mh * gs, fill=fill, shape=shape, body=label or None, size=size,
        color=color, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


elev(0.0, 0.35, 2.6, fill=KA, shape=MSO_SHAPE.FLOWCHART_DELAY)
elev(4.15, 0.35, 2.6, fill=KA, shape=MSO_SHAPE.FLOWCHART_DELAY)
elev(0.5, 0.9, 2.0, fill=WHITE, label="", color=KA)
elev(3.1, 0.9, 2.0, fill=WHITE, label="", color=KA)
for mx in (0.5, 3.1):
    box(s, gx + mx * gs, gy - 2.0 * gs, 0.9 * gs, 2.0 * gs, fill=None, line=KA, lw=1)
    box(s, gx + mx * gs, gy - 1.0 * gs, 0.9 * gs, 1.0 * gs, fill=KA)
    text(s, gx + mx * gs, gy - 1.8 * gs, 0.9 * gs, 1.6, ["ワーク", "ショップ"], size=8, bold=True, color=KA,
         align=PP_ALIGN.CENTER)
elev(0.45, 1.8, 0.7, fill=KA, label="クロス", size=8)
elev(2.25, 1.8, 0.7, fill=KA, label="クロス", size=8)
elev(1.55, 0.5, 1.2, fill=WHITE, label="", color=KA)
box(s, gx + 1.55 * gs, gy - 1.2 * gs, 0.5 * gs, 1.2 * gs, fill=WHITE, line=KA, lw=1)
box(s, gx + 1.55 * gs, gy - 1.2 * gs, 0.5 * gs, 0.45 * gs, fill=KA, body="POP", size=7, color=WHITE,
    bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
for h, lab in [(2.6, "2.6m"), (2.0, "2.0m"), (0.7, "0.7m")]:
    text(s, gx + 4.6 * gs, gy - h * gs - 0.3, 1.8, 0.6, f"─ {lab}", size=8, color=GRAY)
rows = [["項目", "目安"], ["区画", "W4.5m×D3.0m（約13.5㎡）"], ["最大の高さ", "のぼり 約2.6m"],
        ["設営", "2名・15分（目標）"], ["使う施設備品", "机2台（クロスで統一）"]]
table(s, rows, 18.0, 13.6, [4.6, 10.2], row_h=0.8, size=10)


# ================================================================ 12 大型会場
s = new_slide("大型会場では、基本パッケージに「A・B・C」を追加",
              "1F広場・センターコート（150〜200㎡）向け。遠くから見つけてもらい、入口から相談席まで一方通行で流します",
              "LARGE VENUE")
picture(s, "large_p.jpg", 1.0, 3.1, w=16.0)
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
        picture(s, "bigbanner_p.jpg", 28.15, y, h=3.1, caption=False)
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
              "記者会見や展示会で使われる大判のバナースタンド。会場のどこからでも「ここでイベントをやっている」と分かる背景をつくります",
              "LARGE VENUE｜BIG BANNER")
picture(s, "bigbanner_p.jpg", 1.0, 3.1, w=17.0)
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
picture(s, "footprints_p.jpg", 1.0, 3.1, w=15.0)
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


# ================================================================ 展開ラフ：大型パッケージ
s = new_slide("展開ラフ案②：大型パッケージ（1F広場）",
              "W12m×D12mの区画を想定。足あと→入口アーチ→体験→出口→相談席の一方通行で流します", "ROUGH PLAN｜LARGE")
x0, y0, sc = 2.9, 3.6, 1.1
plan_area(s, x0, y0, sc, 12, 12, aisle="メイン通路側")
item(s, x0, y0, sc, 3.0, 0.15, 6.0, 0.6, "A ビッグバナー（W6m）", fill=DARK, size=7)
item(s, x0, y0, sc, 3.5, 1.2, 5.0, 2.4, "フォトスポット／ステージ", fill=PINK, color=KA, size=8)
item(s, x0, y0, sc, 2.5, 4.6, 7.0, 3.4, "体験エリア\n（型パッケージを展開）", fill=KA, size=9)
item(s, x0, y0, sc, 9.6, 8.6, 2.2, 2.8, "相談席\n×4", fill=DARK, size=8)
item(s, x0, y0, sc, 0.3, 4.6, 1.6, 6.0, "待機列", fill=LIGHT, color=GRAY, size=8, line=MID)
item(s, x0, y0, sc, 0.4, 10.9, 2.2, 0.9, "B アーチ", fill=KA, size=8, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
item(s, x0, y0, sc, 2.9, 10.6, 2.6, 1.0, "受付（基本P）", fill=WHITE, color=KA, line=KA, size=7)
item(s, x0, y0, sc, 7.4, 10.9, 1.8, 0.9, "出口", fill=GRAY, size=8)
for mx in (0.1, 11.6):
    for my in (0.2, 3.5, 7.0):
        item(s, x0, y0, sc, mx, my, 0.3, 0.3, fill=KA, shape=MSO_SHAPE.OVAL)
feet(s, x0 - 1.9, y0 + 12 * sc + 0.2, 5, 0.45, -0.42)
text(s, x0 - 2.1, y0 + 12 * sc - 4.4, 2.0, 2.0, ["C", "足あと", "誘導"], size=8, bold=True, color=KA)
arrow(s, x0 + 8.0 * sc, y0 + 9.2 * sc, 1.4, 0.6)
legend_list(s, 17.8, 3.6, 15.0, [
    (1, "C 足あとマーク：メイン通路から入口アーチまで約10m誘導"),
    (2, "B 入口アーチ：入口を示し、出口と分ける（事前承認制）"),
    (3, "受付：基本パッケージで受付・待機の見た目をつくる"),
    (4, "待機列：ポールとサインで区画内に収める"),
    (5, "体験エリア：ワークショップ・抽選会など型パッケージ"),
    (6, "フォトスポット：ビッグバナー前で完成品・家族写真"),
    (7, "出口→相談席：体験後すぐにヒアリング・提案"),
], size=10, row=0.85)
rows = [["項目", "目安"], ["区画", "W12m×D12m（約144㎡）"], ["人数・設営", "3〜4名・45〜60分（目標）"],
        ["ケース数", "3〜4（基本＋型＋A・B・C）"], ["事前確認", "床貼り・アーチ高さ・電源"]]
table(s, rows, 17.8, 10.2, [4.6, 10.4], row_h=0.85, size=10)
box(s, 17.8, 14.8, 15.0, 2.8, fill=PINK, head="ポイント", body=[
    "入口と出口を分けて一方通行にし、体験後の家族を必ず相談席の前に通す。",
    "待機列・保護者の待ち位置もすべて区画内に収める。"], size=10, head_size=12, head_color=KA)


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


# ================================================================ WS専用パッケージ（2軸）
s = new_slide("ワークショップ専用パッケージ：WS基本／WS大型の2軸",
              "ぷにラボ・スノードームなどのWSは、規模に合わせて2つのパッケージから選びます", "WORKSHOP PACKAGE")
picture(s, "sq_booth.jpg", 1.0, 3.1, w=15.4)
picture(s, "sq_large.jpg", 17.4, 3.1, w=15.4)
box(s, 1.0, 13.45, 15.4, 1.0, fill=RED, body="WS基本パッケージ（中小規模）", size=14, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 17.4, 13.45, 15.4, 1.0, fill=DARKRED, body="WS大型パッケージ（1F広場）", size=14, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 1.0, 14.45, 15.4, 3.2, fill=LIGHT, body=[
    "構成：基本パッケージ＋WSセット（作業台6席・見本棚・WS用POP）",
    "区画：W6m×D4m程度／運営：WS1〜2名＋販売スタッフ",
    "設営：2名・25分（目標）／1日の参加：約100名（1回15分×6席の場合）"], size=10, spacing=2)
box(s, 17.4, 14.45, 15.4, 3.2, fill=PINK, body=[
    "構成：大型パッケージ（A・B・C）＋WSセット×2島（24席）",
    "区画：W12m×D12m程度／運営：WS3〜4名＋販売スタッフ",
    "設営：4名・60分（目標）／フォトスポット・保護者待ち・相談席4卓"], size=10, spacing=2)


# ================================================================ ぷにラボ
s = new_slide("WSイメージ①：ぷにラボ（スクイーズづくり）",
              "色を選んで、型からはがして、パウダーをつけて持ち帰る。ぷにぷにの手ざわりで、親子の会話が自然に生まれます",
              "WORKSHOP｜PUNI LAB")
picture(s, "puni_p.jpg", 1.0, 3.1, w=19.5)
steps = [("1", "色を選ぶ", "ピンク・ミント・ラベンダーなど\n好きな色を選ぶ"), ("2", "型からはがす", "肉球・ハートなどの型から\nそっとはがす"),
         ("3", "パウダーをつける", "ベタつかないように\nパウダーをまぶす"), ("4", "袋に入れて完成", "袋に入れて\nそのまま持ち帰り")]
for i, (n, t, d) in enumerate(steps):
    y = 3.1 + i * 2.85
    box(s, 21.1, y, 1.8, 2.5, fill=RED, body=n, size=22, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE)
    box(s, 22.9, y, 9.9, 2.5, fill=PINK if i % 2 == 0 else LIGHT, head=t, body=d.split("\n"), size=10,
        head_size=13, head_color=RED, anchor=MSO_ANCHOR.MIDDLE)
kp = [("約15分", "1回の体験"), ("6席", "WS基本の作業台"), ("持ち帰り", "完成品はその場で"), ("大型肉球", "成約特典・景品にも")]
for i, (v, l) in enumerate(kp):
    x = 1.0 + i * 8.0
    box(s, x, 16.3, 7.6, 1.5, fill=RED if i == 0 else LIGHT, body=f"{v}｜{l}", size=12, bold=True,
        color=WHITE if i == 0 else RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(s, 21.1, 14.6, 11.7, 1.4, ["子どもが作っている間に、保護者へ", "困りごと・スマホの相談をうかがいます"],
     size=10, bold=True, color=RED)


# ================================================================ スノードーム
s = new_slide("WSイメージ②：スノードームづくり",
              "ミニフィギュアとラメ雪を選んで、自分だけの雪景色に。冬〜春の季節演出にぴったりのワークショップです",
              "WORKSHOP｜SNOW DOME")
picture(s, "snowdome_p.jpg", 1.0, 3.1, w=19.5)
steps = [("1", "ドームを選ぶ", "透明ドームと台座を\n受け取る"), ("2", "飾りを置く", "雪だるま・ツリーなど\nミニフィギュアを配置"),
         ("3", "ラメ雪を入れる", "シルバー・ホワイトの\nラメ雪を選んで入れる"), ("4", "ふたを閉めて完成", "ふたを閉めて\nそのまま持ち帰り")]
for i, (n, t, d) in enumerate(steps):
    y = 3.1 + i * 2.85
    box(s, 21.1, y, 1.8, 2.5, fill=RED, body=n, size=22, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE)
    box(s, 22.9, y, 9.9, 2.5, fill=PINK if i % 2 == 0 else LIGHT, head=t, body=d.split("\n"), size=10,
        head_size=13, head_color=RED, anchor=MSO_ANCHOR.MIDDLE)
kp = [("15〜20分", "1回の体験"), ("6席", "WS基本の作業台"), ("持ち帰り", "飾れる完成品"), ("冬〜春", "季節の演出に")]
for i, (v, l) in enumerate(kp):
    x = 1.0 + i * 8.0
    box(s, x, 16.3, 7.6, 1.5, fill=RED if i == 0 else LIGHT, body=f"{v}｜{l}", size=12, bold=True,
        color=WHITE if i == 0 else RED, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(s, 21.1, 14.6, 11.7, 1.4, ["ぷにラボと同じ作業台・POP・レイアウトで、", "材料キットを入れ替えるだけで展開できます"],
     size=10, bold=True, color=RED)


# ================================================================ 10 ワークショップ型パッケージ
s = new_slide("ワークショップ型パッケージ：WSはすべてこの形で展開",
              "POP・作業台・見本棚・レイアウトは全WS共通。変えるのは「材料キット」だけです", "WORKSHOP PACKAGE")
picture(s, "squeeze_p.jpg", 1.0, 3.1, w=16.0)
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


# ================================================================ 展開ラフ：ぷにラボWS基本
PPINK = RGBColor(0xF9, 0xC9, 0xD6)
MINT = RGBColor(0xBD, 0xEB, 0xD9)
LAV = RGBColor(0xD9, 0xCC, 0xF2)
LEMON = RGBColor(0xFF, 0xF0, 0xA8)


def paw(slide, x, y, sz, color=KA, body=None, size=9, tcolor=WHITE):
    """肉球アイコン（幅・高さ sz cm）。body は大きい肉球の上に載せる文字."""
    for tx, ty in [(0.02, 0.24), (0.25, 0.03), (0.49, 0.03), (0.72, 0.24)]:
        box(slide, x + tx * sz, y + ty * sz, 0.26 * sz, 0.32 * sz, fill=color, shape=MSO_SHAPE.OVAL)
    box(slide, x + 0.14 * sz, y + 0.44 * sz, 0.72 * sz, 0.54 * sz, fill=color, shape=MSO_SHAPE.OVAL)
    if body:
        t = box(slide, x, y + 0.44 * sz, sz, 0.54 * sz, fill=None, body=body, size=size, color=tcolor, bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        tf = t.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0


s = new_slide("展開ラフ案③：ぷにラボWS基本（スクイーズづくり・中小規模）",
              "W6m×D4m。受付→色えらび→型はがし→パウダー→袋詰め→相談席と、左から右へ流れる配置です",
              "ROUGH PLAN｜PUNI LAB BASIC")
x0, y0, sc = 1.4, 4.0, 2.5
plan_area(s, x0, y0, sc, 6.0, 4.0)
item(s, x0, y0, sc, 0.35, 0.1, 0.9, 0.18, fill=DARK)
item(s, x0, y0, sc, 4.75, 0.1, 0.9, 0.18, fill=DARK)
item(s, x0, y0, sc, 1.9, 0.15, 2.2, 0.55, "見本棚・ジャンボ肉球", fill=KB, size=7)
item(s, x0, y0, sc, 0.15, 0.95, 0.75, 1.9, "色\nえらび", fill=PPINK, color=KA, size=7)
item(s, x0, y0, sc, 1.3, 1.05, 3.0, 0.85, "型はがし作業台（6席）", fill=KA, size=8)
for k in range(6):
    item(s, x0, y0, sc, 1.42 + k * 0.48, 2.0, 0.3, 0.3, fill=PPINK, shape=MSO_SHAPE.OVAL, line=KA)
item(s, x0, y0, sc, 1.3, 2.5, 3.0, 0.45, "保護者の待ち位置", fill=PINK, color=KA, size=7)
item(s, x0, y0, sc, 4.55, 0.95, 0.95, 0.7, "パウダー", fill=WHITE, color=KA, line=KA, size=7)
item(s, x0, y0, sc, 4.55, 1.75, 0.95, 0.7, "袋詰め", fill=WHITE, color=KA, line=KA, size=7)
item(s, x0, y0, sc, 4.4, 2.75, 1.5, 1.05, "相談席", fill=DARK, size=8)
item(s, x0, y0, sc, 0.15, 3.1, 2.3, 0.75, "受付・待機列", fill=LIGHT, color=GRAY, line=MID, size=7)
for (n, mx, my) in [(1, 2.5, 3.2), (2, 0.95, 0.95), (3, 1.05, 1.1), (4, 5.55, 0.95), (5, 5.55, 1.75), (6, 4.15, 2.8),
                    (7, 1.65, 0.15)]:
    num(s, x0 + mx * sc, y0 + my * sc, n, 0.5)
box(s, 1.4, 15.0, 15.0, 2.6, fill=LIGHT, body=[
    "区画：W6m×D4m（約24㎡）／運営：WS1〜2名＋販売スタッフ",
    "設営：2名・25分（目標）／参加：1回15分×6席＝1時間に最大24名",
    "使う品目：基本パッケージ＋ぷにラボセット（作業台マット・色カップ・型・パウダー台・袋）"], size=9, spacing=2)
picture(s, "sq_sketch.jpg", 17.4, 3.1, w=15.4)
text(s, 17.4, 13.45, 15.4, 0.6, "通路から見たラフパース", size=10, bold=True, color=KA)
legend_list(s, 17.4, 14.15, 7.6, [(1, "受付・アンケート"), (2, "色えらび（4色）"), (3, "型はがし作業台 6席"),
                                 (4, "パウダー台")], size=9, row=0.85)
legend_list(s, 25.2, 14.15, 7.6, [(5, "袋詰め・お持ち帰り"), (6, "相談席（体験中に保護者へ）"),
                                 (7, "見本棚・ジャンボ肉球")], size=9, row=0.85)


# ================================================================ 展開ラフ：ぷにラボWS大型
s = new_slide("展開ラフ案④：ぷにラボWS大型（1F広場）",
              "W12m×D12m。肉球の足あとで通路から誘導し、2つの作業島（計24席）とジャンボ肉球フォトスポットで集客します",
              "ROUGH PLAN｜PUNI LAB LARGE")
x0, y0, sc = 2.7, 3.6, 1.05
plan_area(s, x0, y0, sc, 12, 12, aisle="メイン通路側")
item(s, x0, y0, sc, 3.0, 0.1, 6.0, 0.6, "A ビッグバナー", fill=DARK, size=7)
item(s, x0, y0, sc, 4.0, 0.9, 4.0, 1.8, "ジャンボ肉球\nフォトスポット", fill=PPINK, color=KA, size=7)
item(s, x0, y0, sc, 2.0, 3.2, 1.35, 3.9, "色\nえらび", fill=PPINK, color=KA, size=7)
item(s, x0, y0, sc, 3.55, 3.2, 2.75, 3.0, "作業島A\n12席", fill=KA, size=8)
item(s, x0, y0, sc, 6.5, 3.2, 2.75, 3.0, "作業島B\n12席", fill=KA, size=8)
item(s, x0, y0, sc, 9.45, 3.2, 1.6, 3.9, "パウダー\n袋詰め", fill=WHITE, color=KA, line=KA, size=7)
item(s, x0, y0, sc, 3.6, 6.4, 5.8, 0.7, "保護者の待ち位置", fill=PINK, color=KA, size=7)
item(s, x0, y0, sc, 0.3, 3.2, 1.5, 7.0, "待機列", fill=LIGHT, color=GRAY, line=MID, size=7)
item(s, x0, y0, sc, 9.6, 8.0, 2.2, 3.2, "相談席\n×4", fill=DARK, size=8)
item(s, x0, y0, sc, 0.4, 10.9, 2.2, 0.9, "B アーチ", fill=KA, size=7, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
item(s, x0, y0, sc, 2.9, 10.5, 2.8, 1.0, "受付・アンケート", fill=WHITE, color=KA, line=KA, size=7)
item(s, x0, y0, sc, 7.2, 10.9, 1.8, 0.9, "出口", fill=GRAY, size=7)
for mx in (0.1, 11.6):
    for my in (0.2, 3.5, 7.0):
        item(s, x0, y0, sc, mx, my, 0.3, 0.3, fill=KA, shape=MSO_SHAPE.OVAL)
for k in range(4):
    paw(s, x0 - 2.3 + k * 0.55, y0 + 12 * sc + 0.15 - k * 0.55, 0.5, color=KA if k % 2 == 0 else KB)
text(s, x0 - 2.5, y0 + 12 * sc - 4.6, 2.2, 2.2, ["C", "肉球の", "足あと"], size=8, bold=True, color=KA)
picture(s, "sq_large.jpg", 17.4, 3.1, w=15.4)
rows = [["項目", "目安"], ["区画", "W12m×D12m（約144㎡）"], ["席数", "作業島2つ×12席＝24席"],
        ["人数", "WS3〜4名＋販売スタッフ"], ["設営", "4名・60分（目標）"], ["参加の目安", "1時間に最大96名（1回15分）"],
        ["他のWS", "島ごとにスノードーム等へ入替可"]]
table(s, rows, 17.4, 13.55, [4.4, 11.0], row_h=0.6, size=9)


# ================================================================ POPデザイン①：汎用
s = new_slide("POPデザイン案①：ぷにラボ 共通POP（ファミリー集客）",
              "ぷにラボの世界観で、通りがかった親子が「足を止める→並ぶ→また来る」POP。売り込みは載せません", "POP DESIGN｜BASIC")
BROWN = RGBColor(0x5B, 0x46, 0x36)


def logo(slide, x, y, w, h, light=False):
    lb = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, cm(x), cm(y), cm(w), cm(h))
    lb.fill.background(); lb.shadow.inherit = False
    lb.line.color.rgb = WHITE if light else KA; lb.line.width = Pt(0.75); lb.line.dash_style = 4
    tf = lb.text_frame; tf.margin_left = tf.margin_right = cm(0.02)
    fill_tf(tf, "ロゴ", 6, WHITE if light else KA, False, PP_ALIGN.CENTER)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE


def caption(slide, x, y, w, t, sub):
    text(slide, x, y, w, 0.6, t, size=10, bold=True, align=PP_ALIGN.CENTER)
    text(slide, x, y + 0.55, w, 0.6, sub, size=8, color=GRAY, align=PP_ALIGN.CENTER)


def star(slide, x, y, d, c):
    box(slide, x, y, d, d, fill=c, shape=MSO_SHAPE.STAR_5_POINT)


RR = MSO_SHAPE.ROUNDED_RECTANGLE
# タペストリー
tx, ty, tw, th = 1.2, 3.2, 4.6, 9.4
box(s, tx, ty, tw, th, fill=PPINK)
logo(s, tx + 1.3, ty + 0.3, 2.0, 0.7)
text(s, tx, ty + 1.2, tw, 0.7, "ぷにぷに", size=12, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
text(s, tx, ty + 1.9, tw, 3.4, ["ぷに", "ラボ"], size=24, bold=True, color=KA, align=PP_ALIGN.CENTER)
for (sx_, sy_, c) in [(0.3, 5.3, LEMON), (1.8, 5.8, MINT), (3.3, 5.3, LAV)]:
    paw(s, tx + sx_, ty + sy_, 1.0, color=c)
box(s, tx + 0.4, ty + 7.1, tw - 0.8, 1.4, fill=WHITE, shape=RR, body="きょう開催！", size=14, color=KA, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
text(s, tx, ty + 8.6, tw, 0.6, "さんかは こちら →", size=8, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
caption(s, tx - 0.3, 12.8, tw + 0.6, "タペストリー", "W900×H2000mm")
# のぼり
nx, ny, nw, nh = 6.3, 3.2, 3.0, 9.4
box(s, nx, ny, nw, nh, fill=MINT)
box(s, nx, ny, nw, 0.4, fill=WHITE)
text(s, nx, ny + 0.7, nw, 7.0, ["ぷ", "に", "ラ", "ボ", "開", "催", "中"], size=16, bold=True, color=BROWN,
     align=PP_ALIGN.CENTER)
paw(s, nx + 0.7, ny + 7.9, 1.6, color=WHITE)
caption(s, nx - 0.5, 12.8, nw + 1.0, "のぼり", "W600×H1800mm")
# 卓上POP：きょうのスケジュール
px, py, pw, ph = 9.9, 3.2, 5.8, 8.2
box(s, px, py, pw, ph, fill=WHITE, line=MID, lw=0.75, shape=RR)
box(s, px + 0.3, py + 0.3, pw - 0.6, 1.0, fill=KA, shape=RR, body="ぷにラボ きょうの回", size=10, color=WHITE,
    bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
for i, (t, c) in enumerate([("10:00", PPINK), ("11:30", MINT), ("13:00", LAV), ("14:30", LEMON), ("16:00", PPINK)]):
    y = py + 1.6 + i * 1.05
    box(s, px + 0.3, y, 1.7, 0.85, fill=c, shape=RR, body=t, size=8, color=BROWN, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    text(s, px + 2.1, y + 0.05, 2.2, 0.8, "スクイーズ", size=8, bold=True, color=BROWN)
    text(s, px + 4.2, y + 0.05, 1.4, 0.8, "あと○席", size=7, color=KA)
text(s, px, py + 7.0, pw, 0.8, "整理券は受付でくばっています", size=7, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
caption(s, px, 11.6, pw, "卓上POP（スケジュール）", "A4縦／受付・机上")
# ヘッダー差し替え
text(s, 16.3, 3.1, 16.5, 0.6, "POP差込什器のヘッダー（差し替え）", size=11, bold=True, color=KA)
for i, (t, c) in enumerate([("ぷにラボ 開催中！", PPINK), ("スクイーズづくり 体験中！", MINT), ("ジャンボ肉球 抽選会！", LAV)]):
    box(s, 16.3, 3.8 + i * 1.5, 9.4, 1.25, fill=c, shape=RR, body=t, size=13, color=BROWN, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    paw(s, 16.5, 3.95 + i * 1.5, 0.9, color=WHITE)
text(s, 26.0, 3.8, 6.8, 4.2, ["W600×H200mm", "マグネットで差し替え", "什器本体は全イベント共通"], size=9, color=GRAY)
# 床サイン
text(s, 16.3, 8.6, 16.5, 0.6, "床サイン（子どもの目線で誘導）", size=11, bold=True, color=KA)
paw(s, 16.4, 9.2, 3.4, color=PPINK, body=["さいごは", "ここ！"], size=10, tcolor=BROWN)
box(s, 20.4, 9.5, 3.2, 3.2, fill=MINT, shape=MSO_SHAPE.OVAL, body=["ここで", "まってね"], size=10, color=BROWN,
    bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 24.2, 9.3, 3.6, 3.6, fill=LEMON, shape=MSO_SHAPE.STAR_5_POINT)
text(s, 24.2, 10.85, 3.6, 0.8, "スタート", size=9, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
for k in range(4):
    paw(s, 28.4 + k * 1.05, 11.9 - k * 0.7, 0.85, color=[PPINK, MINT, LAV, LEMON][k])
caption(s, 16.3, 12.9, 16.5, "最後尾・待ち位置・スタート・足あと", "φ450mm程度／再剥離・防滑ラミネート")
box(s, 1.0, 14.3, 31.8, 3.3, fill=LIGHT, head="ぷにラボ 集客POPのデザインルール（案）", body=[
    "・目的は「足を止める→並ぶ→また来る」。商品・料金などの売り込みは載せず、親子が楽しめる情報だけを載せる",
    "・色：キャリアカラーを使わず、スクイーズと同じパステル4色／モチーフ：肉球／形：角の丸い、やさしいデザイン",
    "・文字：子どもが読めるひらがなを多めに。床や低い位置にも案内を置き、子どもが親を連れてくる流れをつくる"],
    size=10, head_size=12)


# ================================================================ POPデザイン②：ぷにラボ 看板・案内
s = new_slide("POPデザイン案②：ぷにラボ（スクイーズ）— 呼び込み・案内",
              "キャリアカラーは使わず、パステルの肉球モチーフで「ぷにぷに感」を前面に出します", "POP DESIGN｜PUNI LAB")
# A型看板（B1）
ax, ay, aw, ah = 1.2, 3.2, 6.6, 9.3
box(s, ax, ay, aw, ah, fill=WHITE, line=MID, lw=0.75)
box(s, ax, ay, aw, 1.3, fill=PPINK)
text(s, ax + 0.2, ay + 0.3, aw - 2.0, 0.8, "親子でつくろう！", size=12, bold=True, color=KA)
logo(s, ax + aw - 1.6, ay + 0.3, 1.3, 0.7)
text(s, ax, ay + 1.4, aw, 1.3, "ぷにラボ", size=26, bold=True, color=KA, align=PP_ALIGN.CENTER)
text(s, ax, ay + 2.65, aw, 0.6, "ぷにぷにスクイーズをつくろう！", size=9, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
s.shapes.add_picture(IMG + "sq_items.jpg", cm(ax + 0.6), cm(ay + 3.35), width=cm(aw - 1.2))
for i, (t, f) in enumerate([("約15分", PPINK), ("持ち帰り", MINT), ("○歳〜", LAV)]):
    box(s, ax + 0.3 + i * 2.05, ay + 7.2, 1.9, 0.8, fill=f, body=t, size=8, color=KA, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
box(s, ax, ay + 8.3, aw, 1.0, fill=KA, body="参加条件はイベントごとに記入", size=8, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
caption(s, ax, 12.7, aw, "A型看板", "B1縦／区画の入口に1台")
# タペストリー（WS用）
tx, ty, tw, th = 8.4, 3.2, 4.4, 9.3
box(s, tx, ty, tw, th, fill=PPINK)
logo(s, tx + 1.2, ty + 0.4, 2.0, 0.7)
text(s, tx, ty + 1.3, tw, 1.8, ["スクイーズ", "づくり"], size=14, bold=True, color=KA, align=PP_ALIGN.CENTER)
paw(s, tx + 0.9, ty + 3.3, 2.6, color=WHITE)
for (px_, py_, c) in [(0.3, 6.1, MINT), (3.2, 2.9, LAV), (3.3, 6.0, LEMON)]:
    paw(s, tx + px_, ty + py_, 0.8, color=c)
box(s, tx, ty + 7.0, tw, 2.3, fill=KA, body="開催中", size=20, color=WHITE, bold=True, align=PP_ALIGN.CENTER,
    anchor=MSO_ANCHOR.MIDDLE)
caption(s, tx - 0.3, 12.7, tw + 0.6, "タペストリー（WS用）", "W900×H2000mm／背面に2本")
# 色えらびPOP
cx, cy, cw, ch = 13.6, 3.2, 9.2, 4.9
box(s, cx, cy, cw, ch, fill=WHITE, line=MID, lw=0.75)
box(s, cx, cy, cw, 1.0, fill=KA, body="① すきな色をえらんでね", size=12, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
for i, (t, c) in enumerate([("ピンク", PPINK), ("ミント", MINT), ("ラベンダー", LAV), ("レモン", LEMON)]):
    paw(s, cx + 0.45 + i * 2.2, cy + 1.3, 1.8, color=c)
    text(s, cx + 0.15 + i * 2.2, cy + 3.25, 2.4, 0.6, t, size=9, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
text(s, cx, cy + 3.95, cw, 0.6, "まぜてもかわいいよ！", size=8, color=GRAY, align=PP_ALIGN.CENTER)
caption(s, cx, 8.25, cw, "色えらびPOP", "A4横／色カウンターに設置")
# 手順POP
sx, sy, sw, sh_ = 23.4, 3.2, 9.4, 4.9
box(s, sx, sy, sw, sh_, fill=WHITE, line=MID, lw=0.75)
box(s, sx, sy, sw, 1.0, fill=KA, body="ぷにラボのつくりかた", size=12, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
for i, (t, c) in enumerate([("色を\nえらぶ", PPINK), ("型から\nはがす", MINT), ("パウダーを\nつける", LAV),
                            ("ふくろに\nいれる", LEMON)]):
    paw(s, sx + 0.5 + i * 2.25, sy + 1.25, 1.7, color=c, body=str(i + 1), size=11, tcolor=KA)
    text(s, sx + 0.1 + i * 2.25, sy + 3.0, 2.5, 1.4, t.split("\n"), size=8, bold=True, align=PP_ALIGN.CENTER)
caption(s, sx, 8.25, sw, "手順POP", "A4横／作業台の各席に設置")
# 待機まわり
paw(s, 13.8, 9.4, 3.2, color=KA, body=["最後尾", "こちら"], size=10)
for k in range(5):
    paw(s, 17.6 + k * 1.05, 11.6 - k * 0.45, 0.8, color=[PPINK, MINT, LAV, LEMON, PPINK][k])
box(s, 23.4, 9.6, 9.4, 2.6, fill=LEMON, body=["整理券 くばってます！", "まち時間は おかいものへ"], size=12, color=BROWN,
    bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, shape=MSO_SHAPE.ROUNDED_RECTANGLE)
caption(s, 13.6, 12.7, 9.2, "床サイン（肉球型）・足あと", "最後尾 約W450mm／足あと 約W150mm")
caption(s, 23.4, 12.7, 9.4, "整理券POP", "A3横／受付・待機列の先頭")
box(s, 1.0, 14.3, 31.8, 3.3, fill=LIGHT, head="ぷにラボPOPのデザインルール（案）", body=[
    "・色：キャリアカラーは使わず、スクイーズと同じパステル4色（ピンク・ミント・ラベンダー・レモン）／モチーフ：肉球・ハート",
    "・写真：実際のスクイーズ見本を使用（ここでの写真はAI生成イメージ）／対象年齢・参加条件は空欄に記入",
    "・整理券で待ち時間はモール内を回遊してもらい、施設にも喜ばれる集客に。他のWSも色・写真の差し替えで同じ型を使用"], size=10, head_size=12)


# ================================================================ POPデザイン③：ぷにラボ 作業台・特典
s = new_slide("POPデザイン案③：ぷにラボ — 作業台・お持ち帰り・また来てね",
              "スタンプカードと次回予告で「また来たい」をつくり、ファミリーを次のイベントへつなげます", "POP DESIGN｜PUNI LAB")
for k, (hd, l1, l2, c) in enumerate([("④ パウダーをつけよう", "ベタベタしないように", "まんべんなくポンポン", LAV),
                                     ("⑤ ふくろに入れて完成！", "おなまえシールを", "はってね", LEMON)]):
    px_ = 1.2 + k * 7.9
    box(s, px_, 3.2, 7.4, 4.2, fill=WHITE, line=MID, lw=0.75, shape=RR)
    box(s, px_ + 0.2, 3.4, 7.0, 0.9, fill=c, shape=RR, body=hd, size=11, color=BROWN, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    paw(s, px_ + 0.4, 4.6, 2.0, color=c)
    text(s, px_ + 2.6, 4.7, 4.6, 1.6, [l1, l2], size=10, bold=True, color=BROWN)
    text(s, px_ + 2.6, 6.4, 4.6, 0.7, "※ お口に入れないでね" if k == 0 else "※ 袋はお持ち帰りください", size=8,
         color=GRAY)
caption(s, 1.2, 7.6, 7.4, "パウダー台POP", "A5横／パウダー台")
caption(s, 9.1, 7.6, 7.4, "袋詰めPOP", "A5横／袋詰め台")
box(s, 17.2, 3.2, 4.2, 4.2, fill=PPINK, shape=MSO_SHAPE.OVAL)
paw(s, 18.4, 3.6, 1.8, color=WHITE)
text(s, 17.2, 5.45, 4.2, 1.4, ["ぷにラボで", "つくったよ！"], size=9, bold=True, color=KA, align=PP_ALIGN.CENTER)
caption(s, 16.6, 7.6, 5.4, "袋ステッカー", "φ60mm／持ち帰り袋に貼付")
paw(s, 23.2, 2.9, 4.6, color=KA, body=["ただいま満席", "次の回", "○○:○○〜"], size=9)
caption(s, 22.6, 7.6, 5.8, "満席札（肉球型）", "時間を書き込める仕様")
box(s, 29.2, 3.2, 3.6, 4.2, fill=WHITE, line=KA, lw=2, shape=RR, body=["整理券", "No.○○", "○○:○○〜"], size=10,
    color=KA, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
caption(s, 28.8, 7.6, 4.4, "整理券", "名刺大／待ち時間はお買い物へ")
# スタンプカード
box(s, 1.2, 8.9, 15.4, 4.5, fill=WHITE, line=MID, lw=0.75, shape=RR)
box(s, 1.6, 9.25, 7.4, 3.8, fill=LEMON, shape=RR)
text(s, 1.6, 9.4, 7.4, 0.7, "ぷにラボ スタンプカード", size=10, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
for i in range(3):
    cx_ = 2.0 + i * 2.35
    box(s, cx_, 10.3, 1.9, 1.9, fill=WHITE, shape=MSO_SHAPE.OVAL)
    if i == 0:
        paw(s, cx_ + 0.35, 10.6, 1.2, color=KA)
    text(s, cx_ - 0.2, 12.3, 2.3, 0.6, f"{i + 1}かいめ", size=8, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
text(s, 9.4, 9.3, 7.0, 0.8, "3かい あつめると", size=12, bold=True, color=BROWN)
text(s, 9.4, 10.1, 7.0, 1.8, ["ジャンボ肉球", "プレゼント！"], size=14, bold=True, color=KA)
text(s, 9.4, 12.0, 7.0, 1.2, ["※特典の内容・条件はイベントごとに設定し、", "景品表示法・施設ルールに沿って表示"], size=7, color=GRAY)
caption(s, 1.2, 13.55, 15.4, "スタンプカード＋特典POP", "カードは名刺大／POPはA4横・受付")
# 次回予告POP
box(s, 17.2, 8.9, 15.6, 4.5, fill=MINT, shape=RR)
for (px_, py_, c) in [(17.6, 9.2, WHITE), (31.2, 9.3, PPINK), (31.4, 11.9, LAV), (17.8, 12.0, LEMON)]:
    paw(s, px_, py_, 1.1, color=c)
text(s, 18.8, 9.25, 12.4, 0.9, "つぎは なにを つくる？", size=13, bold=True, color=BROWN, align=PP_ALIGN.CENTER)
text(s, 18.8, 10.25, 12.4, 1.0, "○月○日（○）スノードームづくり", size=15, bold=True, color=KA, align=PP_ALIGN.CENTER)
box(s, 20.5, 11.65, 9.0, 0.95, fill=WHITE, shape=RR, body="スタンプカードを もってきてね！", size=10, color=KA, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
caption(s, 17.2, 13.55, 15.6, "次回予告POP", "A3横／出口・袋詰め台の横")
# 囲い込みの流れ
flow = [("来る", "看板・のぼり"), ("並ぶ", "整理券・床サイン"), ("つくる", "手順POP"), ("持ち帰る", "袋ステッカー"),
        ("また来る", "スタンプ・次回予告")]
for i, (a, b) in enumerate(flow):
    x = 1.0 + i * 6.45
    box(s, x, 15.1, 5.6, 2.5, fill=[PPINK, MINT, LAV, LEMON, KA][i], shape=RR, head=a, body=b, size=9,
        head_size=13, color=WHITE if i == 4 else BROWN, head_color=WHITE if i == 4 else BROWN,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < 4:
        arrow(s, x + 5.65, 16.05, 0.75, 0.6, color=KA)


# ================================================================ POPデザイン④：ぷにラボ大型
s = new_slide("POPデザイン案④：ぷにラボ大型（ビッグバナー・入口・肉球誘導）",
              "ビッグバナーはジャンボ肉球と並ぶフォトスポット。床の足あとも肉球にして、誘導そのものを楽しくします",
              "POP DESIGN｜PUNI LAB LARGE")
bx, by, bw, bh = 1.2, 3.3, 20.0, 8.0
box(s, bx, by, bw, bh, fill=WHITE, line=MID, lw=0.75)
wv = s.shapes.add_shape(MSO_SHAPE.WAVE, cm(bx), cm(by + 4.6), cm(bw), cm(2.0))
wv.fill.solid(); wv.fill.fore_color.rgb = KA; wv.line.fill.background(); wv.shadow.inherit = False
box(s, bx, by + 5.9, bw, bh - 5.9, fill=KA)
logo(s, bx + 0.7, by + 0.5, 2.6, 0.9)
text(s, bx + 0.7, by + 1.5, 11, 1.6, "ぷにラボ", size=30, bold=True, color=KA)
text(s, bx + 0.7, by + 3.0, 11, 0.9, "ぷにぷにスクイーズ工房", size=15, bold=True, color=BROWN)
text(s, bx + 0.7, by + 3.9, 11, 0.7, "親子でつくって、あそんで、思い出に。", size=10, bold=True, color=KA)
s.shapes.add_picture(IMG + "sq_items.jpg", cm(bx + 12.0), cm(by + 0.4), height=cm(4.6))
for (px_, py_, c) in [(0.8, 6.3, PPINK), (5.0, 6.6, WHITE), (16.5, 6.4, LAV), (18.4, 6.7, MINT)]:
    paw(s, bx + px_, by + py_, 0.9, color=c)
text(s, bx + 6.4, by + 6.45, 9.5, 1.0, "ファミリーワークショップ（仮）", size=13, bold=True, color=WHITE)
caption(s, bx, 11.5, bw, "A ビッグバナー（スクリーン）", "W6000×H2250mm想定／前にジャンボ肉球を置いてフォトスポットに")
text(s, 22.2, 3.2, 10.6, 0.6, "B 入口・出口の表示", size=11, bold=True, color=KA)
box(s, 22.2, 3.9, 5.0, 2.4, fill=KA, body=["ぷにラボ", "入口"], size=14, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
paw(s, 22.4, 4.1, 0.8, color=PPINK)
box(s, 27.8, 3.9, 5.0, 2.4, fill=GRAY, body=["出口", "→ 次回予告"], size=14, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
caption(s, 22.2, 6.4, 10.6, "アーチ上部・出口ポール用", "W600×H300mm")
text(s, 22.2, 7.7, 10.6, 0.6, "C 床の肉球サイン・足あと", size=11, bold=True, color=KA)
paw(s, 22.2, 8.4, 3.9, color=KA, body=["この先", "ぷにラボ"], size=10)
for k in range(5):
    paw(s, 26.5 + k * 1.2, 11.6 - k * 0.65, 0.9, color=[PPINK, KA, MINT, KA, LAV][k])
caption(s, 22.2, 12.5, 10.6, "床サイン 約W450mm／肉球足あと 約W150mm", "再剥離・防滑ラミネート")
box(s, 1.0, 14.0, 31.8, 3.6, fill=LIGHT, head="大型POPの考え方", body=[
    "・ビッグバナー＋ジャンボ肉球で「遠くから見える」「写真に残る」。完成品を持った家族写真がSNSでも広がる",
    "・足あとは肉球型にして、通路から入口までの誘導そのものを体験の一部にする",
    "・出口には次回予告とスタンプカードを置き、「また来たい」で終わる導線に（コピーは仮。最終版は承認後に制作）"],
    size=10, head_size=12)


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
