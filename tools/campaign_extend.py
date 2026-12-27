#!/usr/bin/env python3
"""年内発注キャンペーンの期限を延長する（HP と SNS 画像 spec の文言を一括置換）。

使い方: python3 tools/campaign_extend.py YYYY-MM-DD [--root リポジトリ]
価格は変えない。1か所でも旧文言が残る場合は、何も書き込まずに終了する。
実行後、SNS 画像は tools/sns_post.py で再生成する。
"""
import argparse, datetime, pathlib, re, sys

ap = argparse.ArgumentParser()
ap.add_argument("until")
ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
a = ap.parse_args()
d = datetime.date.fromisoformat(a.until)
if d <= datetime.date(2026, 12, 31):
    sys.exit("2026-12-31 より後の日付を指定してください")
full = f"{d.year}年{d.month}月{d.day}日"
RULES = [
    ("年内発注キャンペーン", "早期発注キャンペーン"),
    ("2026年12月31日", full),
    ("<b>12月31日まで", f"<b>{full}まで"),
    ("開催日は年明けでもOK", "開催日は期限より後でもOK"),
    ("開催は年明けOK", "開催は期限後もOK"),
    ("12/31まで", f"{d.month}/{d.day}まで"),
]
root = pathlib.Path(a.root)
files = [p for p in (root / "site").rglob("*") if p.suffix in (".html", ".txt")]
files.append(root / "docs/marketing/sns-pilot-assets/spec.json")
out, left = {}, []
for p in files:
    s = new = p.read_text(encoding="utf-8")
    for old, rep in RULES:
        new = new.replace(old, rep)
    left += [f"{p}: {m}" for m in re.findall(r"年内発注|年明けでもOK|(?<!\d)12/31|12月31日", new)
             if d.strftime("%m%d") != "1231"]
    if new != s:
        out[p] = new
if left:
    sys.exit("旧文言が残ります:\n" + "\n".join(left))
for p, s in out.items():
    p.write_text(s, encoding="utf-8")
    print("更新:", p.relative_to(root))
