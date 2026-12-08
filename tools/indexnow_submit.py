#!/usr/bin/env python3
"""IndexNow: sitemap.xml の全URLを Bing / Yandex / Naver 等に即時通知する（ChatGPT 検索は Bing の索引を使う）。
使い方: python3 tools/indexnow_submit.py site/sitemap.xml
鍵は site/<key>.txt に置いてあり、docs/setup/indexnow-key.txt にも控えがある。"""
import sys, re, json, glob, pathlib, urllib.request

sitemap = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'site/sitemap.xml')
site_dir = sitemap.parent
keyfiles = [p for p in site_dir.glob('*.txt') if re.fullmatch(r'[0-9a-f]{32}', p.stem) and p.read_text().strip() == p.stem]
if not keyfiles:
    print('IndexNow key file not found in', site_dir); sys.exit(1)
key = keyfiles[0].stem
urls = re.findall(r'<loc>(https://nextvision\.fun/[^<]*)</loc>', sitemap.read_text())
urls += ['https://nextvision.fun/llms.txt', 'https://nextvision.fun/robots.txt']
body = json.dumps({"host": "nextvision.fun", "key": key, "keyLocation": f"https://nextvision.fun/{key}.txt", "urlList": urls}).encode()
req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body, headers={'Content-Type': 'application/json; charset=utf-8'})
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        print('IndexNow', r.status, len(urls), 'urls')
except urllib.error.HTTPError as e:
    print('IndexNow HTTP', e.code, e.read()[:200]); sys.exit(0 if e.code in (200, 202) else 1)
