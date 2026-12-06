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


# 1. 表紙 -------------------------------------------------------------
s = prs.slides.add_slide(BLANK); page[0] += 1
rect(s, 0, 0, 13.333, 7.5, NAVY, shape=MSO_SHAPE.RECTANGLE)
rect(s, 0.8, 2.2, 0.12, 2.4, ORANGE, shape=MSO_SHAPE.RECTANGLE)
tb(s, 1.2, 1.6, 11, 0.5, "社内会議資料｜2026年12月", 16, True, ORANGE)
tb(s, 1.2, 2.2, 11, 1.2, "ネクストビジョン 成長戦略と目標設定", 44, True, WHITE)
tb(s, 1.2, 3.3, 11, 1.4, ["4期目決算 年商 目標5億円／最低3億円",
                           "イベントコンテンツ市場のシェアを取りに行く"], 24, False, WHITE)
tb(s, 1.2, 5.6, 11, 0.5, "株式会社ネクストビジョン｜社外秘", 14, False, RGBColor(0xCB, 0xD6, 0xDE))

# 2. 結論サマリー --------------------------------------------------------
s = slide("本日決めたいこと(結論)", "EXECUTIVE SUMMARY")
cards = [
    ("目標", ["4期 年商5億円", "最低ライン 3億円"], NAVY),
    ("ポジション", ["イベントコンテンツ会社", "として本格参入"], BLUE),
    ("市場目標", ["売上シェア 3%", "ターゲット認知 20%"], ORANGE),
    ("戦い方", ["ランチェスター戦略", "関西×重点業界に集中"], CORAL),
]
for i, (h, body, col) in enumerate(cards):
    rect(s, 0.6 + i * 3.08, 1.55, 2.9, 1.6, col, [h] + body, 19)
bullets(s, 0.6, 3.45, 12.2, 3.4, [
    "売上は「既存ライン拡大(通信キャリア)」と「新規重点市場(ランチェスター)」の2本柱で構成する",
    "  4期目標5億 = 既存 2.0億 + 新規 3.0億 / 最低3億 = 既存 1.4億 + 新規 1.6億",
    "新規の第1重点市場は「自動車ディーラーの来場イベント」。看板商品キッズライセンスパークが直結",
    "  第2重点:住宅展示場・ハウスメーカー/第3:商業施設(既存実績の延長)",
    "通信会社1本足からの脱却 = 1業界依存のリスクを下げ、同時にシェアを取りに行く",
    "本日の決裁事項:①目標数値 ②重点市場の順位 ③3期上期の検証アクション(13ページ)",
], 17)

# 3. 現状認識 ----------------------------------------------------------
s = slide("現状認識:強みはある、売り先が1つしかない", "WHERE WE ARE")
rect(s, 0.6, 1.55, 5.9, 0.55, NAVY, "強み(持っているもの)", 18)
bullets(s, 0.7, 2.2, 5.8, 4.5, [
    "看板コンテンツ「キッズライセンスパーク」",
    "  EVカー運転体験+こども免許証をその場で発行",
    "工作ワークショップ(ぷにラボ・シールデコ)",
    "  省スペース・着座20分=商談時間をつくれる",
    "企画〜運営まで一社完結(運営代行)",
    "大手との開催実績",
    "  NTTドコモ/楽天モバイル/ヨドバシカメラ/イオンモール",
], 16)
rect(s, 6.85, 1.55, 5.9, 0.55, CORAL, "課題(足りないもの)", 18)
bullets(s, 6.95, 2.2, 5.8, 4.5, [
    "営業先が通信キャリア関連に集中",
    "  1業界の予算方針で売上が大きく振れる",
    "「機材レンタル会社」に見られやすい",
    "  コンテンツ会社としての認知がない",
    "攻める市場が定義されていない",
    "  営業が分散し、どこでも勝ち切れない",
    "現状の売上規模(2期見込):【要記入】",
], 16)

# 4. ポジション宣言 -------------------------------------------------------
s = slide("ネクストビジョンは「イベントコンテンツ会社」になる", "POSITIONING")
rect(s, 0.6, 1.6, 12.1, 1.3, NAVY,
     ["本格的に事業として、イベントコンテンツの市場シェアを取りに行く",
      "機材を貸す会社ではなく、「人を呼ぶ体験」を企画・運営するコンテンツ会社として市場に位置付ける"], 24)
cols = [("Before", ["遊具・機材のレンタル", "単発・受け身の受注", "通信キャリア中心"], GRAY),
        ("After", ["集客成果を売る体験コンテンツ", "年間契約・シリーズ開催", "複数業界で指名される"], ORANGE)]
for i, (h, body, col) in enumerate(cols):
    rect(s, 0.6 + i * 6.25, 3.25, 5.85, 0.6, col, h, 20)
    bullets(s, 0.8 + i * 6.25, 4.0, 5.6, 2.0, body, 18)
tb(s, 0.6, 6.25, 12, 0.6, "→ 自社コンテンツ(KLP・ワークショップ)のブランド化と、集客効果データの蓄積を事業の資産にする", 16, True, NAVY)

# 5. 目標設定(売上推移) ---------------------------------------------------
s = slide("目標設定:4期決算で年商5億円(最低3億円)", "TARGET")
cd = CategoryChartData()
cd.categories = ["2期(見込)", "3期", "4期"]
cd.add_series("最低ライン", (None, 1.3, 3.0))
cd.add_series("目標", (None, 2.0, 5.0))
ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(1.5), Inches(7.2), Inches(5.3), cd).chart
ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.TOP; ch.legend.include_in_layout = False
ch.legend.font.size = Pt(13); ch.legend.font.name = FONT
for ser, col in zip(ch.series, (BLUE, ORANGE)):
    ser.format.fill.solid(); ser.format.fill.fore_color.rgb = col
    ser.data_labels.show_value = True; ser.data_labels.number_format = '0.0"億"'
    ser.data_labels.number_format_is_linked = False; ser.data_labels.font.size = Pt(14)
    ser.data_labels.font.bold = True; ser.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
ch.value_axis.has_major_gridlines = False; ch.value_axis.visible = False
ch.category_axis.tick_labels.font.size = Pt(14); ch.category_axis.tick_labels.font.name = FONT
table(s, 8.2, 1.6, 4.55, 2.2, [
    ["", "最低", "目標"],
    ["3期", "1.3億", "2.0億"],
    ["4期", "3.0億", "5.0億"],
    ["市場シェア(4期)", "1.9%", "3.1%"],
], [1.75, 1.4, 1.4], 14, highlight_rows=(2,))
bullets(s, 8.2, 4.1, 4.6, 2.8, [
    "2期見込の実績値は【要記入】",
    "3期は「勝ち筋の検証と型化」の年",
    "4期は「重点市場で量を取る」年",
    "3期数値は仮置き。2期実績確定後に再設定",
], 14)

# 6. 市場分析 ----------------------------------------------------------
s = slide("市場分析:狙う市場は約160億円、その3%=約5億円", "MARKET")
levels = [("TAM", "イベント・展示・映像ほか 広告費", "4,748億円", "電通「2025年 日本の広告費」", NAVY, 12.1),
          ("SAM", "集客・販促イベント向け 体験コンテンツ", "約160億円", "仮推計:TAM×販促集客型 約3割×体験コンテンツ費 約1割", BLUE, 9.6),
          ("SOM", "4期のNV売上", "3〜5億円", "SAMの1.9〜3.1%", ORANGE, 7.1)]
for i, (k, name, val, src, col, w) in enumerate(levels):
    x = 0.6 + (12.1 - w) / 2; y = 1.55 + i * 1.32
    rect(s, x, y, w, 1.15, col, [f"{k}｜{name}　{val}", src], 18)
bullets(s, 0.6, 5.65, 12.2, 1.3, [
    "SAM約160億は仮説値。3期上期に業界別の開催数×単価で検証し、精緻化する",
    "参考:こども関連ビジネス市場 約10.9兆円(矢野経済研究所・2024年度)=ファミリー集客の需要は底堅い",
], 14)

# 7. 市場目標(シェア3%・認知20%) -------------------------------------------
s = slide("市場目標:売上シェア3%/ターゲット認知20%", "MARKET GOALS")
rect(s, 0.6, 1.55, 5.9, 2.2, ORANGE, ["売上シェア 3%", "SAM約160億 × 3% ≒ 4.8億円", "= 4期目標5億円と一致"], 24)
rect(s, 6.85, 1.55, 5.9, 2.2, NAVY, ["ターゲット認知 20%", "発注決裁者 約3,000社 × 20%", "= 約600社が「キッズ体験ならNV」"], 24)
tb(s, 0.6, 3.95, 12, 0.4, "認知 → 受注の目標ファネル(4期)", 16, True, NAVY)
funnel = [("認知", "600社"), ("商談", "300社"), ("提案・見積", "200社"), ("取引先", "100社"), ("年商", "5億円")]
for i, (k, v) in enumerate(funnel):
    rect(s, 0.6 + i * 2.45, 4.45, 2.25, 1.1, [BLUE, BLUE, BLUE, ORANGE, CORAL][i], [k, v], 18)
tb(s, 0.6, 5.75, 12.2, 1.1, ["取引先100社 × 平均年間発注 約500万円 = 5億円(1開催日あたり平均25万円 × 約2,000開催日)",
                              "認知率は年1回、ターゲット企業への簡易調査で測定(調査の実施は対外行為のため代表承認後)"], 13, color=GRAY)

# 8. ランチェスター戦略の考え方 ----------------------------------------------
s = slide("ランチェスター戦略:弱者は「狭く・深く・一番」を取る", "LANCHESTER")
pr = [("差別化", "KLP・こども免許証など\n他社にない体験で勝負"),
      ("局地戦", "関西(大阪)に地域集中\n移動コストも最小"),
      ("一騎打ち", "競合の少ない業界\n(ディーラー・住宅)を選ぶ"),
      ("接近戦", "代理店任せにせず\n決裁者へ直接営業"),
      ("一点集中", "重点市場を1つ決め\n営業資源の7割を投下")]
for i, (k, v) in enumerate(pr):
    rect(s, 0.6 + i * 2.45, 1.6, 2.25, 0.6, NAVY, k, 18)
    tb(s, 0.6 + i * 2.45, 2.3, 2.25, 1.2, v.split("\n"), 14, align=PP_ALIGN.CENTER)
tb(s, 0.6, 3.7, 12, 0.4, "シェア目標値で見るゴール", 16, True, NAVY)
table(s, 0.6, 4.15, 12.1, 2.4, [
    ["目標値(クープマン)", "シェア", "意味", "ネクストビジョンの対応"],
    ["拠点目標値", "2.8%", "市場に足場を築いた状態", "全体市場(SAM)で 3% を取る"],
    ["影響目標値", "10.9%", "市場に影響を与え始める", "既存:通信キャリア関西エリア"],
    ["優位目標値", "26.1%", "トップの座が見える", "重点:関西ディーラー来場イベント"],
], [2.6, 1.3, 3.6, 4.6], 14, highlight_rows=(3,))

# 9. 攻める市場の選定 ---------------------------------------------------------
s = slide("攻める市場の選定:第1重点は「自動車ディーラー」", "TARGET MARKET")
table(s, 0.6, 1.5, 12.1, 4.3, [
    ["市場セグメント", "市場規模", "競合の少なさ", "自社適合", "横展開性", "単価・継続", "合計", "判定"],
    ["自動車ディーラー来場イベント", "4", "4", "5", "5", "4", "22", "第1重点"],
    ["通信キャリア店頭(既存)", "3", "3", "5", "4", "4", "19", "既存拡大"],
    ["住宅展示場・ハウスメーカー", "3", "4", "4", "4", "4", "19", "第2重点"],
    ["商業施設(SC・モール)", "5", "2", "4", "3", "3", "17", "第3/補完"],
    ["家電量販店(直取引)", "3", "3", "4", "4", "3", "17", "既存と併走"],
    ["金融・保険 店頭", "2", "4", "3", "3", "3", "15", "様子見"],
    ["自治体・地域イベント", "3", "3", "3", "2", "2", "13", "対象外"],
], [3.5, 1.15, 1.35, 1.15, 1.15, 1.25, 0.95, 1.6], 13, highlight_rows=(1, 3))
tb(s, 0.6, 5.95, 12.2, 1.0, ["評価は5点満点の仮評価(社内の知見ベース)。3期上期のヒアリングで検証・修正する",
                              "ディーラーの決め手:運転体験=クルマの世界観に直結/週末来場イベントが定例/1系列を取れば複数店舗へ横展開"], 13, color=GRAY)

# 10. 売上構成(既存 vs 新規) ------------------------------------------------
s = slide("4期の売上構成:既存ライン拡大 × 新規ランチェスター", "REVENUE MIX")
cd = CategoryChartData()
cd.categories = ["最低 3.0億", "目標 5.0億"]
for name, vals in [("既存:通信キャリア", (1.4, 2.0)), ("新規①ディーラー", (0.8, 1.5)),
                   ("新規②住宅展示場", (0.45, 0.8)), ("新規③商業施設ほか", (0.35, 0.7))]:
    cd.add_series(name, vals)
ch = s.shapes.add_chart(XL_CHART_TYPE.BAR_STACKED, Inches(0.6), Inches(1.5), Inches(12.1), Inches(2.9), cd).chart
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
table(s, 0.6, 4.6, 12.1, 2.2, [
    ["区分", "目標", "最低", "比率(目標)", "役割"],
    ["既存ライン拡大(通信キャリア)", "2.0億", "1.4億", "40%", "安定収益の土台・実績の看板"],
    ["新規ランチェスター(重点3市場)", "3.0億", "1.6億", "60%", "成長エンジン・シェア獲得"],
    ["合計", "5.0億", "3.0億", "100%", ""],
], [3.8, 1.4, 1.4, 1.6, 3.9], 14, highlight_rows=(3,))

# 11. 既存ライン拡大の構成 ----------------------------------------------------
s = slide("構成①既存ライン拡大(通信キャリア):2.0億円", "EXISTING LINE")
steps = [("深耕", "既存先の開催回数UP", ["ドコモ・楽天モバイルの開催店舗・頻度を拡大", "年間シリーズ開催の提案(単発→年契約)"]),
         ("横展開", "他キャリア・代理店へ", ["au・ソフトバンク系の販売代理店", "量販店キャリアコーナー経由で新規開拓"]),
         ("エリア拡大", "関西→北陸・中部", ["実績のある関西・北陸を起点に隣接エリアへ", "首都圏は代理店経由で検証"]),
         ("単価UP", "運営込みパッケージ", ["機材レンタル→運営込みの標準プラン化", "KLP+ワークショップのセット販売"])]
for i, (h, sub, body) in enumerate(steps):
    x = 0.6 + i * 3.08
    rect(s, x, 1.55, 2.9, 0.95, NAVY, [h, sub], 18)
    bullets(s, x, 2.65, 2.95, 2.2, body, 14)
table(s, 0.6, 4.95, 12.1, 1.85, [
    ["", "平均単価/開催日", "開催日数/年", "売上"],
    ["4期 目標", "25万円", "800日", "2.0億円"],
    ["4期 最低", "22万円", "640日", "1.4億円"],
], [3.1, 3.0, 3.0, 3.0], 14, highlight_rows=(1,))

# 12. 新規ランチェスター戦略の構成 ---------------------------------------------
s = slide("構成②新規ランチェスター戦略:3.0億円", "NEW MARKETS")
mk = [("第1重点", "自動車ディーラー", "1.5億", ORANGE,
       ["関西の新車ディーラー店舗を全数リスト化", "大手系列の本部・販社に直接提案", "週末来場フェアの定番コンテンツ化", "1系列で実績→同系列他店へ横展開"]),
      ("第2重点", "住宅展示場・ハウスメーカー", "0.8億", CORAL,
       ["関西の総合住宅展示場の運営会社に提案", "来場予約特典としてKLP・工作を提供", "着座ワークショップ=商談時間の確保を訴求"]),
      ("第3/補完", "商業施設(SC・モール)", "0.7億", BLUE,
       ["イオンモール実績を起点に関西SCへ", "季節イベント(GW・夏休み・年末)を年間提案", "エア遊具の月額レンタルで継続収益"])]
for i, (tag, name, amt, col, body) in enumerate(mk):
    x = 0.6 + i * 4.1
    rect(s, x, 1.55, 3.9, 1.2, col, [f"{tag}｜{amt}", name], 20)
    bullets(s, x, 2.9, 3.95, 2.6, body, 14)
rect(s, 0.6, 5.6, 12.1, 1.2, LIGHT,
     ["営業資源の配分:第1重点 70% / 第2重点 20% / 第3 10%",
      "第1重点で関西No.1(優位目標26.1%)が見えるまで、他市場に資源を広げない"], 18, color=NAVY)

# 13. ロードマップ -----------------------------------------------------------
s = slide("ロードマップと3期上期のアクション", "ROADMAP")
phases = [("3期 上期", "検証・型化", NAVY,
           ["ディーラー・住宅展示場 各10社にヒアリング", "SAM・セグメント評価の検証", "業界別パッケージと提案資料の作成", "関西ディーラー全数リスト作成"]),
          ("3期 下期", "初受注・実績化", BLUE,
           ["ディーラー1〜2系列で年間契約", "住宅展示場でテスト開催", "集客効果データの取得・事例化", "既存キャリアの年間シリーズ化"]),
          ("4期", "量の獲得", ORANGE,
           ["系列内の横展開で開催数を拡大", "隣接エリア(中部・北陸)へ展開", "機材・運営スタッフ体制の増強", "認知20%の達成と測定"])]
for i, (h, sub, col, body) in enumerate(phases):
    x = 0.6 + i * 4.1
    rect(s, x, 1.55, 3.9, 1.0, col, [h, sub], 22)
    bullets(s, x, 2.7, 3.95, 3.0, body, 15)
tb(s, 0.6, 5.9, 12.2, 1.0, ["※ヒアリング・営業アプローチ・調査・広告出稿など社外への働きかけは、実行前に代表承認を取る",
                             "体制面の論点:2,000開催日/年は週末に約20チーム同時稼働の規模 → 機材・人員計画を3期中に立てる"], 13, color=GRAY)

# 14. KPI ------------------------------------------------------------------
s = slide("追いかけるKPI", "KPI")
table(s, 0.6, 1.5, 12.1, 4.6, [
    ["KPI", "3期 目標", "4期 目標", "測り方"],
    ["年商", "2.0億円(最低1.3億)", "5.0億円(最低3.0億)", "月次決算"],
    ["売上構成(既存:新規)", "70:30", "40:60", "案件管理表"],
    ["SAMシェア", "1.3%", "3%", "売上÷SAM推計"],
    ["ターゲット認知率", "8%", "20%", "年1回の簡易調査"],
    ["取引先数", "40社", "100社", "案件管理表"],
    ["重点市場の取引系列/社数", "ディーラー2系列", "ディーラー6系列以上", "案件管理表"],
    ["年間開催日数", "800日", "2,000日", "案件管理表"],
], [3.6, 2.9, 2.9, 2.7], 14)
tb(s, 0.6, 6.25, 12, 0.6, "3期の数値はすべて仮置き。2期実績の確定後に再設定する", 13, color=GRAY)

# 15. リスクと決裁事項 ----------------------------------------------------------
s = slide("リスクと本日の決裁事項", "DECISIONS")
rect(s, 0.6, 1.55, 5.9, 0.55, CORAL, "主なリスクと打ち手", 18)
bullets(s, 0.7, 2.2, 5.8, 4.6, [
    "通信キャリアの販促予算縮小",
    "  新規比率を4期に60%まで引き上げ分散",
    "ディーラー市場で刺さらない",
    "  3期上期の検証で第2重点と入替判断",
    "週末に開催が集中し、人手・機材が不足",
    "  運営スタッフの外部パートナー網を構築",
    "SAM推計のズレ",
    "  開催数×単価で業界別に再積算",
], 15)
rect(s, 6.85, 1.55, 5.9, 0.55, NAVY, "代表に決めていただくこと", 18)
bullets(s, 6.95, 2.2, 5.8, 4.6, [
    "① 4期目標:年商5億円/最低3億円",
    "② ポジション:イベントコンテンツ会社として本格参入",
    "③ 市場目標:売上シェア3%・認知20%",
    "④ 重点市場の順位",
    "  第1 ディーラー/第2 住宅展示場/第3 商業施設",
    "⑤ 3期上期アクションの着手",
    "  ヒアリング先リストアップまで社内で進め、",
    "  実際の接触は個別に承認",
], 15)

# 16. 出典 -------------------------------------------------------------------
s = slide("出典・前提", "APPENDIX")
bullets(s, 0.6, 1.5, 12.2, 5.3, [
    "電通「2025年 日本の広告費」:総広告費 8兆623億円/イベント・展示・映像ほか 4,748億円(前年比111.2%)",
    "  https://www.travelvoice.jp/20260306-159373",
    "矢野経済研究所:こども関連ビジネス市場 2024年度 約10兆9,059億円(前年度比2.2%増)",
    "  https://netshop.impress.co.jp/node/14643",
    "SAM約160億円・認知母集団約3,000社・セグメント評価は社内仮説。3期上期に検証する",
    "シェア目標値:クープマン目標値(ランチェスター戦略で一般に使われる指標)",
    "単価・開催日数:HP掲載の機材費(9万円〜/日)+運営代行を加味した平均値の仮置き",
    "2期の売上見込・現状の取引先数は【要記入】",
], 15)

out = __file__.replace("build_deck.py", "ネクストビジョン_成長戦略_4期目標.pptx")
prs.save(out); print(out)
