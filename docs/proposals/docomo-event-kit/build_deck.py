"""ドコモ本社向け「イベント即展開キット」企画書 pptx 生成スクリプト."""
from pptx import Presentation
from pptx.util import Emu, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

RED = RGBColor(0xCC, 0x00, 0x33)
DARK = RGBColor(0x22, 0x22, 0x22)
GRAY = RGBColor(0x6B, 0x6B, 0x6B)
LIGHT = RGBColor(0xF4, 0xF4, 0xF4)
PINK = RGBColor(0xFB, 0xE9, 0xED)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BLUE = RGBColor(0x1F, 0x5F, 0xA8)
FONT = "Meiryo"

prs = Presentation()
prs.slide_width = Emu(12192000)
prs.slide_height = Emu(6858000)
W, H = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]
CM = 360000


def cm(v):
    return Emu(int(v * CM))


def text(slide, x, y, w, h, body, size=14, color=DARK, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(cm(x), cm(y), cm(w), cm(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = cm(0.1)
    lines = body if isinstance(body, list) else [body]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size)
        r.font.name = FONT
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def box(slide, x, y, w, h, fill=LIGHT, line=None, shape=MSO_SHAPE.RECTANGLE,
        body=None, size=12, color=DARK, bold=False, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP):
    s = slide.shapes.add_shape(shape, cm(x), cm(y), cm(w), cm(h))
    s.shadow.inherit = False
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.25)
    if body is not None:
        tf = s.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        tf.margin_left = tf.margin_right = cm(0.3)
        tf.margin_top = tf.margin_bottom = cm(0.2)
        lines = body if isinstance(body, list) else [body]
        for i, line in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = line
            r.font.size = Pt(size)
            r.font.name = FONT
            r.font.color.rgb = color
            r.font.bold = bold if i == 0 else False
    return s


def arrow(slide, x, y, w=1.0, h=0.8):
    a = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, cm(x), cm(y), cm(w), cm(h))
    a.fill.solid()
    a.fill.fore_color.rgb = RED
    a.line.fill.background()
    a.shadow.inherit = False


page = {"n": 0}


def new_slide(title, lead=None, section=None):
    page["n"] += 1
    s = prs.slides.add_slide(BLANK)
    box(s, 0, 0, 0.35, 2.3, fill=RED)
    if section:
        text(s, 1.0, 0.45, 20, 0.6, section, size=10, color=RED, bold=True)
    text(s, 1.0, 0.85, 31, 1.2, title, size=24, bold=True)
    if lead:
        text(s, 1.0, 2.15, 31, 1.0, lead, size=13, color=GRAY)
    # footer
    line = s.shapes.add_connector(1, cm(1.0), cm(18.1), cm(32.8), cm(18.1))
    line.line.color.rgb = RGBColor(0xDD, 0xDD, 0xDD)
    text(s, 1.0, 18.25, 20, 0.6, "株式会社DreamCreation｜イベント即展開キットのご提案",
         size=9, color=GRAY)
    text(s, 26, 18.25, 6.8, 0.6, f"NTT DOCOMO Confidential   {page['n']:02d}",
         size=9, color=GRAY, align=PP_ALIGN.RIGHT)
    return s


# ---------------------------------------------------------------- 01 表紙
page["n"] += 1
s = prs.slides.add_slide(BLANK)
box(s, 0, 0, 33.867, 19.05, fill=WHITE)
box(s, 0, 0, 1.2, 19.05, fill=RED)
text(s, 3, 2.6, 28, 0.8, "株式会社NTTドコモ チャネル統括部 イベントマネジメント担当 御中",
     size=14, color=GRAY)
text(s, 3, 4.6, 29, 2.0, "イオンモール向け", size=28, bold=True)
text(s, 3, 6.3, 29, 2.4, "イベント即展開キット のご提案", size=40, bold=True, color=RED)
text(s, 3, 9.2, 29, 1.6,
     ["土台は共通、POPを差し替えるだけで中身が変わる。",
      "誰が・どの会場でも、同じ品質のドコモイベントをすぐ立ち上げる仕組み"],
     size=16, color=DARK)
box(s, 3, 12.6, 9, 1.0, fill=PINK, body="基本 ＋ 中小規模 ＋ 大型 の3階層",
    size=12, color=RED, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
box(s, 12.4, 12.6, 9, 1.0, fill=PINK, body="差し替えPOPでコンテンツ切替",
    size=12, color=RED, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
box(s, 21.8, 12.6, 9, 1.0, fill=PINK, body="会場カルテで選定を標準化",
    size=12, color=RED, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
text(s, 3, 16.2, 20, 0.8, "株式会社DreamCreation｜2026年12月", size=13, color=GRAY)
text(s, 22, 16.2, 9, 0.8, "NTT DOCOMO Confidential", size=11, color=GRAY,
     align=PP_ALIGN.RIGHT)

# ---------------------------------------------------------------- 02 本提案の要点
s = new_slide("本提案の要点", "イベントを「毎回つくる」から「出して、挿して、始める」へ", "SUMMARY")
pts = [
    ("01", "共通の土台キット",
     "クロス・タペストリー・のぼり・POP差込什器を1つの収納ケースに。どのイベントでも同じドコモの見た目と区画をすぐ作れます。"),
    ("02", "会場規模で3階層",
     "基本パッケージに、中小規模（テーブル2〜3台）か大型（バックパネル＋入口アーチ）を足すだけ。会場ごとの組み直しが要りません。"),
    ("03", "POP差し替えで中身を切替",
     "ワークショップ・エア抽選機の抽選会・短時間ゲームなど、差し替えPOPと小物セットを入れ替えるだけでコンテンツが変わります。"),
    ("04", "会場カルテで選定を標準化",
     "過去の企画書・ロケハン資料を会場カルテに整理し、推奨パッケージ・POP・配置図たたき台・持ち物リストを出します。"),
]
for i, (n, t, d) in enumerate(pts):
    y = 3.6 + i * 3.4
    box(s, 1.0, y, 2.2, 2.8, fill=RED, body=n, size=22, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, 3.4, y, 29.4, 2.8, fill=LIGHT,
        body=[t, d], size=13, bold=True, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 03 背景・課題
s = new_slide("提案背景：イオンモールのイベント現場で起きていること",
              "九州エリアのドコモイベント運営（2026年度3Q〜4Q）で当社が見てきた課題", "BACKGROUND")
issues = [
    ("イベントが日常化", "来館者がイベントに慣れ、素通りされやすい。フリーキャッチだけでは足が止まらず、コンテンツで足を止める必要がある。"),
    ("会場ごとに規模がバラバラ", "1F大型広場（150〜200㎡）からブリッジのテーブル2〜3台規模まで。毎回レイアウトと持ち物を組み直している。"),
    ("規制が厳しく、指摘がイベント制限に直結", "リースライン・通路確保・声掛け・掲出物のルールが施設ごとに違う。指摘が重なると施設との関係悪化につながる。"),
    ("告知・見た目の品質がバラつく", "代理店によって掲出が弱い会場がある（B0ポスター4枚程度の掲出要請）。ドコモとしての見え方が統一されにくい。"),
    ("初めての会場は立ち上がりに時間がかかる", "勝ちパターンは場所・曜日・時間で変わる。配置の意図や会場情報が共有されず、毎回試行から始まる。"),
    ("設営時間が短い", "初日8:30搬入→10:00開始などが基本。施設ごとの備品ルールもあり、準備に手間取ると初動が遅れる。"),
]
for i, (t, d) in enumerate(issues):
    col, row = i % 2, i // 2
    x = 1.0 + col * 16.1
    y = 3.5 + row * 4.65
    box(s, x, y, 15.7, 4.25, fill=LIGHT, body=[t, d], size=12, bold=True)
    box(s, x, y, 0.25, 4.25, fill=RED)

# ---------------------------------------------------------------- 04 目指す姿
s = new_slide("目指す姿：「出して、挿して、始める」イベント",
              "他キャリアでも採用が進む「コンテナ一式で即イベント化」を、ドコモ流に仕組み化します", "CONCEPT")
before = ["・会場ごとに持ち物・レイアウトを毎回検討", "・代理店ごとに制作物の見た目がバラつく",
          "・コンテンツを変えるたびに制作物も作り直し", "・初めての会場は試行錯誤から開始"]
after = ["・会場規模に合わせてパッケージを選ぶだけ", "・本社承認済みのデザインで全国統一",
         "・土台はそのまま、POPと小物の差し替えで切替", "・会場カルテで過去の配置・注意点を事前共有"]
box(s, 1.0, 3.6, 14.5, 1.0, fill=GRAY, body="これまで", size=14, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 1.0, 4.6, 14.5, 7.0, fill=LIGHT, body=before, size=13)
arrow(s, 16.0, 7.4, 1.8, 1.2)
box(s, 18.3, 3.6, 14.5, 1.0, fill=RED, body="これから", size=14, color=WHITE, bold=True,
    align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
box(s, 18.3, 4.6, 14.5, 7.0, fill=PINK, body=after, size=13)
for i, (k, v) in enumerate([("誰でも", "マニュアルどおりに組めば同じ品質"),
                            ("短時間で", "搬入から開始までに余裕を持って設営"),
                            ("同じ見え方で", "ドコモブランドを全会場で統一")]):
    box(s, 1.0 + i * 10.65, 12.6, 10.2, 4.6, fill=WHITE, line=RED,
        body=[k, v], size=14, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 05 コンセプト図
s = new_slide("コンセプト：共通の土台 ＋ 差し替えPOP のモジュール式",
              "土台（見た目・区画）は固定し、コンテンツの部分だけを入れ替えます", "CONCEPT")
# 土台
box(s, 1.0, 12.4, 31.8, 2.6, fill=RED,
    body=["土台＝基本パッケージ（全イベント共通）",
          "クロス／タペストリー／のぼり／POP差込什器／区画・待機列サイン"],
    size=14, color=WHITE, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
mods = [("ワークショップ", "WS用POP＋作業マット・見本・材料\n例：スクイーズWS"),
        ("エア抽選機の抽選会", "抽選会POP＋エア抽選機・抽選券・景品台"),
        ("短時間ゲーム", "ゲームPOP＋モグラ叩き・ストップウォッチ等"),
        ("季節・商材訴求", "季節POP＋料金相談・光・dカード訴求POP")]
for i, (t, d) in enumerate(mods):
    x = 1.0 + i * 8.0
    box(s, x, 4.0, 7.6, 5.6, fill=PINK, line=RED, body=[t] + d.split("\n"),
        size=12, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    dn = s.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, cm(x + 3.2), cm(10.0), cm(1.2), cm(2.0))
    dn.fill.solid(); dn.fill.fore_color.rgb = GRAY; dn.line.fill.background()
    dn.shadow.inherit = False
text(s, 1.0, 3.2, 20, 0.7, "差し替えモジュール（挿すだけでコンテンツが変わる）", size=12,
     color=RED, bold=True)
text(s, 1.0, 15.4, 31.8, 2.4,
     ["例）POP差込什器を土台にしておけば、WS用POPを挿せばWSブース、抽選会POPを挿せば抽選会ブースに。",
      "　　コンテンツが変わっても、クロス・タペストリー・のぼり・区画づくりはそのまま使えます。"],
     size=13)

# ---------------------------------------------------------------- 06 3階層
s = new_slide("3階層のパッケージ構成", "会場規模に合わせて「足す」だけ。基本パッケージは全会場・全イベント共通です",
              "PACKAGE")
tiers = [
    ("基本パッケージ", "全会場・全イベント共通", ["テーブルクロス", "タペストリー", "のぼり（旗）",
                                        "POP差込什器", "区画・待機列・受付サイン", "設営マニュアル・工具袋"], LIGHT),
    ("中小規模パッケージ", "メイン導線・ブリッジ等\nテーブル2〜3台", ["基本パッケージ", "＋ コンテンツ差し替えPOP",
                                                     "＋ 卓上POP・A型看板", "大型の造作なし",
                                                     "区画内で体験・待機・相談を完結"], PINK),
    ("大型パッケージ", "1F大型広場・センターコート\n150〜200㎡規模", ["基本パッケージ", "＋ コンテンツ差し替えPOP",
                                                      "＋ 大型バックパネル", "＋ 入口アーチ",
                                                      "入口・出口を統一し商談席へつなぐ"], PINK),
]
for i, (t, sub, items, fill) in enumerate(tiers):
    x = 1.0 + i * 10.65
    box(s, x, 3.5, 10.2, 1.3, fill=RED if i else GRAY, body=t, size=16, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 4.8, 10.2, 1.6, fill=WHITE, line=RED if i else GRAY, body=sub.split("\n"),
        size=11, color=GRAY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 6.6, 10.2, 8.2, fill=fill, body=["・" + it for it in items], size=13)
text(s, 1.0, 15.3, 31.8, 2.4,
     ["運用イメージ：会場が決まったら「規模（中小／大型）」と「コンテンツ（WS／抽選会／ゲーム…）」の2つを選ぶだけ。",
      "入口アーチは施設によって掲出・高さの制限があるため、大型会場での事前承認制のオプション扱いとします。"],
     size=12, color=DARK)

# ---------------------------------------------------------------- 07 基本パッケージ詳細
s = new_slide("基本パッケージの中身（案）", "キャスター付き収納ケース1台にまとめ、1名で運べる重さを目標にします", "PACKAGE")
rows = [("品目", "仕様の目安", "数量", "役割"),
        ("テーブルクロス", "W1800テーブル対応・ドコモブランド", "3枚", "商談席・体験台の見た目を統一"),
        ("タペストリー", "W900×H1800程度・自立スタンド付", "2本", "遠くからの視認性・何をしているかの告知"),
        ("のぼり（旗）", "W600×H1800程度・注水台付", "2〜4本", "通路側からのアイキャッチ（施設可否を確認）"),
        ("POP差込什器", "W450〜600×H1200程度・差込式", "2台", "差し替えPOPの土台。コンテンツを切り替える要"),
        ("区画・待機列サイン", "床サイン・受付・満席・終了札", "1式", "リースライン内で完結させ、通路をふさがない"),
        ("告知物フレーム", "B0ポスター対応", "2〜4枚", "会場告知の掲出不足を防ぐ"),
        ("消耗品・工具袋", "養生・結束バンド・クリップ・テープ等", "1式", "現場での不足・手戻りを防ぐ"),
        ("設営マニュアル", "A3写真付き・QRで動画", "1部", "初めてのスタッフでも同じ完成形に")]
tbl = s.shapes.add_table(len(rows), 4, cm(1.0), cm(3.5), cm(31.8), cm(12.0)).table
widths = [6.0, 11.0, 3.4, 11.4]
for j, w in enumerate(widths):
    tbl.columns[j].width = cm(w)
for i, r in enumerate(rows):
    for j, v in enumerate(r):
        c = tbl.cell(i, j)
        c.text = v
        c.fill.solid()
        c.fill.fore_color.rgb = RED if i == 0 else (LIGHT if i % 2 else WHITE)
        p = c.text_frame.paragraphs[0]
        p.font.size = Pt(12)
        p.font.name = FONT
        p.font.bold = i == 0
        p.font.color.rgb = WHITE if i == 0 else DARK
text(s, 1.0, 15.9, 31.8, 1.8,
     ["※サイズ・数量・重量は目安です。試作とトライアルで、施設の掲出ルールと運搬性を確認して確定します。",
      "※POP差込什器は試作では段ボール素材で検証し、本格導入時は耐久性・ブランドの見え方を踏まえて素材を選定します。"],
     size=11, color=GRAY)

# ---------------------------------------------------------------- 08 中小・大型
s = new_slide("中小規模パッケージ／大型パッケージ",
              "中小は「区画内で完結」、大型は「遠くから見つけてもらい、入口から商談席へ流す」が設計の軸", "PACKAGE")
box(s, 1.0, 3.5, 15.6, 1.2, fill=RED, body="中小規模パッケージ（テーブル2〜3台）", size=15,
    color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
box(s, 1.0, 4.7, 15.6, 6.4, fill=PINK, body=[
    "想定会場：メイン導線・ブリッジ・エスカレーター前など",
    "・基本パッケージ＋コンテンツ差し替えPOP",
    "・卓上POP・A型看板で体験前に相談意向を確認",
    "・体験台／待機／相談席を区画内に収める",
    "・大型の造作はなし。施設の机・椅子を活用",
    "・目標設営：2名で30〜45分（トライアルで実測）"], size=13)
box(s, 17.2, 3.5, 15.6, 1.2, fill=RED, body="大型パッケージ（150〜200㎡規模）", size=15,
    color=WHITE, bold=True, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
box(s, 17.2, 4.7, 15.6, 6.4, fill=PINK, body=[
    "想定会場：1F大型広場・センターコート",
    "・基本パッケージ＋差し替えPOP＋下記",
    "・大型バックパネル（W3000〜6000×H2400程度）",
    "・入口アーチ（W3000×H2500程度・事前承認制）",
    "・入口と出口を統一し、体験後すぐ商談席へ",
    "・目標設営：3〜4名で60〜90分（トライアルで実測）"], size=13)
# 動線図（大型）
text(s, 1.0, 11.6, 31.8, 0.7, "大型会場の動線イメージ（一例）", size=12, color=RED, bold=True)
flow = [("入口アーチ", "目印・受付"), ("体験エリア", "WS／抽選会／ゲーム"),
        ("出口", "入口と別・一方通行"), ("相談席", "ヒアリング・提案"), ("来店予約", "後日の来店へ")]
for i, (t, d) in enumerate(flow):
    x = 1.0 + i * 6.45
    box(s, x, 12.5, 5.3, 2.6, fill=LIGHT, line=RED, body=[t, d], size=12, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < len(flow) - 1:
        arrow(s, x + 5.4, 13.4, 0.9, 0.8)
text(s, 1.0, 15.6, 31.8, 1.8,
     "※12月の集客コンテンツ（実車展示・人間クレーン等）でも、入口と出口の統一と体験後の素早い声掛けが成果を左右するとされています。大型パッケージはこの導線をつくる道具として設計します。",
     size=11, color=GRAY)

# ---------------------------------------------------------------- 09 事例 スクイーズWS
s = new_slide("活用例①：スクイーズワークショップで組む場合",
              "基本パッケージ＋WS用の差し替えセット。小学生前後の親子を集め、保護者との会話から相談へつなげます",
              "CASE")
steps = [("1", "土台を出す", "クロスを掛け、タペストリー・のぼり・POP差込什器を立てる"),
         ("2", "WS用POPを挿す", "「スクイーズづくり体験」POP・料金相談POPを差し込む"),
         ("3", "WS小物を並べる", "作業マット・見本・材料・完成品の置き台を配置"),
         ("4", "区画をつくる", "待機列・受付サインで、列が通路に出ない配置に")]
for i, (n, t, d) in enumerate(steps):
    y = 3.6 + i * 2.6
    box(s, 1.0, y, 1.6, 2.2, fill=RED, body=n, size=20, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, 2.8, y, 14.0, 2.2, fill=LIGHT, body=[t, d], size=12, bold=True,
        anchor=MSO_ANCHOR.MIDDLE)
box(s, 17.6, 3.6, 15.2, 10.0, fill=PINK, body=[
    "スクイーズWSを例にする理由",
    "・好きな色・型を選べて、触って楽しめ、持ち帰れる",
    "・制作中に保護者と自然に会話できる",
    "・テーブル2〜3台から実施でき、中小規模にも合う",
    "・商談中の子どもの退屈しのぎにも使える",
    "",
    "体験前に困りごとを伺う流れ（A型）",
    "声掛け → 困りごと・相談意向の確認 → 体験 → 着座・提案",
    "（初スマホ・家族の追加回線などの相談につなげる）"], size=13, bold=True)
text(s, 1.0, 14.3, 31.8, 3.2,
     ["※スクイーズはあくまで一例です。企画全体をスクイーズ前提にはせず、会場規模・目的・運営条件に合わせて",
      "　ワークショップ・エア遊具・短時間ゲームから選びます。土台が共通なので、反応が弱ければその場で入れ替えられます。"],
     size=12, color=GRAY)

# ---------------------------------------------------------------- 10 他コンテンツへの切替
s = new_slide("活用例②：同じ土台で、抽選会・エア遊具・ゲームに切り替える",
              "変えるのは差し替えPOPと小物セットだけ。クロス・タペストリー・のぼり・什器はそのまま", "CASE")
cols = [("ワークショップ", "WS用POP", "作業マット・見本・材料", "1〜2名", "中小・大型"),
        ("エア抽選機の抽選会", "抽選会POP", "エア抽選機・抽選券・景品台", "1名〜", "中小・大型"),
        ("エア遊具", "遊具POP・注意書き", "エア遊具・送風機・マット", "安全管理1名", "大型"),
        ("短時間ゲーム", "ゲームPOP", "モグラ叩き・ストップウォッチ等", "なし〜1名", "中小・大型")]
hdr = ["コンテンツ", "差し替えPOP", "小物セット", "運営人員の目安", "合う規模"]
tbl = s.shapes.add_table(len(cols) + 1, 5, cm(1.0), cm(3.6), cm(31.8), cm(7.5)).table
for j, w in enumerate([6.8, 6.0, 9.0, 5.0, 5.0]):
    tbl.columns[j].width = cm(w)
for i, r in enumerate([hdr] + cols):
    for j, v in enumerate(r):
        c = tbl.cell(i, j)
        c.text = v
        c.fill.solid()
        c.fill.fore_color.rgb = RED if i == 0 else (LIGHT if i % 2 else WHITE)
        p = c.text_frame.paragraphs[0]
        p.font.size = Pt(13)
        p.font.name = FONT
        p.font.bold = i == 0 or j == 0
        p.font.color.rgb = WHITE if i == 0 else DARK
box(s, 1.0, 11.8, 15.6, 5.6, fill=PINK, body=[
    "切り替えのメリット",
    "・同じ会場でも、反応が弱ければ当日中に入れ替え可能",
    "・季節・客層（平日の年配層／休日の親子）に合わせやすい",
    "・新しいコンテンツを足すときもPOPと小物の追加だけ"], size=13, bold=True)
box(s, 17.2, 11.8, 15.6, 5.6, fill=LIGHT, body=[
    "共通で守ること",
    "・体験・待機・相談席はすべてリースライン内",
    "・入口と出口を分け、体験後すぐに相談席へ",
    "・掲出物は本社承認済みデザインのみ使用"], size=13, bold=True)

# ---------------------------------------------------------------- 11 収納・発送・設営
s = new_slide("収納・発送・設営の流れ", "ケース番号で中身を固定し、現場が迷わない・なくさない運用にします", "OPERATION")
cases = [("ケースA", "基本パッケージ", "クロス・タペストリー・のぼり・什器・サイン・工具袋"),
         ("ケースB", "差し替えセット", "コンテンツ別のPOP・小物（WS／抽選会／ゲーム…）"),
         ("ケースC", "大型オプション", "大型バックパネル・入口アーチ（大型会場のみ）")]
for i, (c, t, d) in enumerate(cases):
    box(s, 1.0 + i * 10.65, 3.5, 10.2, 3.8, fill=PINK, line=RED, body=[f"{c}｜{t}", d],
        size=12, bold=True, anchor=MSO_ANCHOR.MIDDLE)
text(s, 1.0, 7.8, 20, 0.7, "1回のイベントの流れ", size=13, color=RED, bold=True)
flow = [("発注", "1ヶ月前まで\n規模とコンテンツを選択"), ("会場カルテ確認", "掲出可否・寸法\n搬入条件"),
        ("発送", "大阪から\nケース単位で発送"), ("設営", "マニュアルどおり\n開始前に完了"),
        ("撤収・返送", "チェックリストと\n写真で返却報告"), ("メンテナンス", "大阪で検品・補充\n次の会場へ")]
for i, (t, d) in enumerate(flow):
    x = 1.0 + i * 5.38
    box(s, x, 8.7, 4.6, 3.8, fill=LIGHT, body=[t] + d.split("\n"), size=12, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < len(flow) - 1:
        arrow(s, x + 4.62, 10.2, 0.72, 0.8)
box(s, 1.0, 13.2, 31.8, 4.2, fill=WHITE, line=GRAY, body=[
    "設営時間の目標（トライアルで実測して確定）",
    "基本のみ：2名で20〜30分　／　中小規模：2名で30〜45分　／　大型：3〜4名で60〜90分",
    "初回は当社スタッフが立ち会い、設営手順を現場に定着させます。重量物は2名以上で扱います。",
    "配送・メンテナンスは10月30日にご提案した全国対応・大阪発送の運用と共通化します。"], size=13, bold=True)

# ---------------------------------------------------------------- 12 会場カルテ
s = new_slide("企画書・ロケハン資料から「会場カルテ」をつくり、構成を決める",
              "過去資料に眠っている会場情報を整理し、選定ミスと初回の試行錯誤を減らします", "SYSTEM")
steps = [("STEP1", "資料から抽出", ["Google Drive内の企画書", "ロケハン記録・定例資料", "会場写真・配置図",
                                "→ 会場名・面積・搬入条件", "　 掲出ルール・客層・過去実績"]),
         ("STEP2", "会場カルテに整理", ["大型向き／中小向き", "WS・抽選会・遊具の可否",
                                   "掲出できる物・NG事項", "前回の配置と、その理由", "情報の更新日・確認者"]),
         ("STEP3", "構成を提案", ["推奨パッケージ（中小／大型）", "推奨コンテンツと差し替えPOP",
                              "配置図のたたき台", "持ち物（積載）リスト", "告知物の掲出案"])]
for i, (n, t, items) in enumerate(steps):
    x = 1.0 + i * 10.9
    box(s, x, 3.5, 9.8, 1.2, fill=RED, body=f"{n}　{t}", size=15, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 4.7, 9.8, 7.2, fill=LIGHT, body=items, size=13)
    if i < 2:
        arrow(s, x + 9.9, 7.8, 0.9, 0.9)
box(s, 1.0, 12.4, 31.8, 5.0, fill=PINK, body=[
    "会場カルテの記入例（イメージ）",
    "会場：イオンモール○○　1F○○コート｜面積：約150㎡｜規模判定：大型",
    "掲出：ガラス面は実施店舗名と委託先名が入った物のみ可／備品は指定階の物を使用",
    "動線：○○側から人が流れる → 入口をこちら側、相談席は出口側｜前回：○○を実施、配置の意図：○○",
    "推奨：大型パッケージ＋WS差し替えセット（反応が弱ければゲームに切替）"], size=12, bold=True)

# ---------------------------------------------------------------- 13 会場カルテの運用
s = new_slide("会場カルテの運用：まずは「半自動」で、確実に",
              "資料の読み込みと整理はAIで効率化し、最終判断は人が行います", "SYSTEM")
box(s, 1.0, 3.5, 15.6, 6.6, fill=LIGHT, body=[
    "当社が行うこと",
    "・既存資料から会場情報を抽出し、カルテの下書きを作成",
    "・ディレクターがロケハン時に確認・更新",
    "・イベント後に配置図・写真・試した案と結果を追記",
    "・本社・支社・代理店が同じカルテを参照できる形で共有"], size=13, bold=True)
box(s, 17.2, 3.5, 15.6, 6.6, fill=PINK, body=[
    "本社・支社様のメリット",
    "・初めての会場でも、前回の配置と注意点から始められる",
    "・会場ごとに「何を持っていくか」を標準化できる",
    "・施設ルールの見落としによる指摘を減らせる",
    "・コンテンツごとの結果が蓄積され、選定の根拠になる"], size=13, bold=True)
box(s, 1.0, 10.7, 31.8, 6.7, fill=WHITE, line=GRAY, body=[
    "情報の取り扱い",
    "・参照する資料の範囲・閲覧権限・保存先は、事前に本社様と取り決めます",
    "・AIを使う範囲と、機密情報・個人情報の扱いは、ドコモ様の基準に合わせます",
    "・個人情報（お客様情報）はカルテに載せません。会場・施設・運営に関する情報のみ扱います",
    "・カルテは人が確認してから確定します（AIの出力をそのまま使いません）"], size=13, bold=True)

# ---------------------------------------------------------------- 14 KPI
s = new_slide("効果の測り方：トライアルで「導入前／導入後」を比べます",
              "数値はトライアルで実測します。現時点で効果を約束するものではありません", "KPI")
kpis = [("準備の手間", ["・企画〜手配にかかる時間", "・会場ごとの制作物の新規作成点数", "・発注から確定までの日数"]),
        ("設営・見え方", ["・設営にかかった時間・人数", "・本社デザインの使用率", "・掲出不足・掲出ミスの件数"]),
        ("集客・商談", ["・立ち寄り数・体験参加数", "・着座数・有効案件数", "・PI・純新規の件数（同条件比較）"]),
        ("施設との関係", ["・リースライン逸脱の件数", "・通路・音・掲出への指摘件数", "・施設からの評価コメント"])]
for i, (t, items) in enumerate(kpis):
    x = 1.0 + i * 8.0
    box(s, x, 3.6, 7.6, 1.2, fill=RED, body=t, size=15, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 4.8, 7.6, 6.4, fill=LIGHT, body=items, size=12)
box(s, 1.0, 11.8, 31.8, 5.6, fill=PINK, body=[
    "比べ方",
    "・同じ会場・近い曜日の、キット導入前の実施回と比べます",
    "・着座は「有効／その他」に分けて記録し、母数の質も比べます（4Q企画書でご提案した共通定義）",
    "・コンテンツごとに、誘引・参加・着座・成約までを記録し、入れ替えの判断材料にします"], size=13, bold=True)

# ---------------------------------------------------------------- 15 リスクと対策
s = new_slide("想定されるリスクと対策", None, "RISK")
risks = [("施設ごとに掲出・造作ルールが違う", "会場カルテにNG事項を記載。大型造作（アーチ・バックパネル）は事前承認制"),
         ("ブランドの見え方が崩れる", "本社承認済みのデザインのみ使用。代理店・現場での改変は不可"),
         ("輸送中の破損・紛失", "ケース番号で管理。チェックリストと返却時の写真報告"),
         ("設営が難しく時間がかかる", "写真付きマニュアル＋動画。初回は当社が立ち会い"),
         ("コンテンツが飽きられる", "土台は固定し、POPと小物だけを季節・商材に合わせて更新"),
         ("段ボール什器の耐久性", "試作は段ボールで検証し、本格導入時は耐久素材への切替を判断"),
         ("社内資料の取り扱い", "参照範囲・閲覧権限・AI利用範囲を本社様基準で事前に取り決め")]
for i, (r, a) in enumerate(risks):
    y = 2.7 + i * 2.15
    box(s, 1.0, y, 12.0, 1.85, fill=LIGHT, body=r, size=13, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    arrow(s, 13.2, y + 0.55, 0.9, 0.75)
    box(s, 14.3, y, 18.5, 1.85, fill=PINK, body=a, size=13, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 16 スケジュール・費用・次の一歩
s = new_slide("進め方と次のステップ", "小さく試して、測って、広げる", "SCHEDULE")
phases = [("STEP1", "仕様のすり合わせ", ["パッケージ品目・デザイン", "トライアル会場の選定", "会場カルテの対象資料"]),
          ("STEP2", "試作", ["基本＋中小＋大型を各1式", "差し替えセット2種", "マニュアル・動画"]),
          ("STEP3", "トライアル", ["九州のイオンモール3会場", "中小・大型の両方で検証", "導入前後のKPI比較"]),
          ("STEP4", "全国展開の判断", ["結果のご報告", "仕様・数量・費用の確定", "全国の配送運用へ"])]
for i, (n, t, items) in enumerate(phases):
    x = 1.0 + i * 8.0
    box(s, x, 3.5, 7.6, 1.4, fill=RED, body=[n, t], size=13, color=WHITE, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    box(s, x, 4.9, 7.6, 4.4, fill=LIGHT, body=["・" + it for it in items], size=12)
box(s, 1.0, 10.0, 15.6, 7.4, fill=WHITE, line=GRAY, body=[
    "費用の考え方（詳細は別途お見積り）",
    "・初期制作費（パッケージ・差し替えセットの制作）",
    "・利用料（イベント単位／月額）",
    "・配送料（地域・物量に応じて別途）",
    "・運営・設営立ち会い（必要な場合）",
    "※10月30日ご提案の料金体系と整合させます"], size=13, bold=True)
box(s, 17.2, 10.0, 15.6, 7.4, fill=PINK, body=[
    "本日ご相談したいこと",
    "・パッケージの方向性（3階層・差し替え式）",
    "・トライアル会場と時期",
    "・ブランドデザインのご確認の流れ",
    "・会場カルテで参照してよい資料の範囲"], size=13, bold=True)

prs.save("イベント即展開キット企画書_ドコモ様_DreamCreation_案.pptx")
print("saved", page["n"], "slides")
