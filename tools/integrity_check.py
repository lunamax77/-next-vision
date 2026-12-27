#!/usr/bin/env python3
"""公開中の HP が改ざんされていないかを確認する（改ざん検知 v2）。

リポジトリから作った正本（dist/）と、実際に配信されている内容を 1 ファイルずつ比べる。

v1 からの改善点
- 誤検知を減らす: 取得失敗は自動で再試行。不一致・取得失敗は時間を空けて再確認し、
  毎回同じ結果になったものだけを異常として扱う（一時的な通信不調では失敗にしない）
- 原因を分けて報告: 「改ざんの疑い」「サイトに接続できない」「デプロイ未反映」を別々に判定
- 見落としを減らす: HTML だけでなく画像・動画・SVG・テキストなど配信ファイルをすべて照合。
  検索エンジンにだけ別の内容を見せる改ざん（クローキング）、存在しない URL の乗っ取り、
  PHP ソースの露出も確認
- 何が違うかを表示: 不一致のときは差分の先頭と、不審なコードの有無をログに出す

終了コード
  0 = 問題なし（デプロイ未反映のみの場合も 0。警告を表示）
  1 = 改ざんの疑い（正本と違う内容が配信されている）
  2 = 監視不能（サイトに接続できない、またはサーバーのボット対策の確認画面に阻まれて照合できない。
      改ざんとは限らないが「問題なし」とも言えないので、緑にはしない）

使い方
  python3 tools/cache_bust.py site dist
  python3 tools/integrity_check.py dist https://nextvision.fun [--prev dist_prev] [--strict]

  --prev DIR  1 つ前の版の正本。公開中の内容がこれと一致する場合は「デプロイ未反映」と判定する
  --strict    デプロイ未反映も失敗（終了コード 1）にする。デプロイ直後の確認用
  --save-dir DIR  正本と違った公開中の内容を保存する（調査用。GitHub Actions では成果物として残す）
"""
import argparse
import difflib
import hashlib
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
import uuid

# 照合しないファイル（サーバー側で実行される／公開されない／サーバー上で本番値を持つもの）
SKIP_SUFFIX = ('.php', '.ini', '.htaccess', '.htpasswd', '.zip', '.DS_Store')
TEXT_SUFFIX = ('.html', '.js', '.css', '.txt', '.xml', '.svg', '.json')

UA_NORMAL = 'nextvision-integrity-check'
UA_BROWSER = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
              '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
UA_GOOGLEBOT = 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'

SUSPICIOUS = re.compile(
    r'<script[^>]*src="(?!https://www\.googletagmanager\.com/|https://cdnjs\.cloudflare\.com/|assets/|\.\./assets/)[^"]*"'
    r'|eval\(|base64_decode|atob\(|document\.write\(unescape|<iframe|fromCharCode\('
    r'|<meta[^>]+http-equiv=["\']?refresh',
    re.I)

RETRY_WAITS = (5, 15)            # 1 回の取得の中での再試行（秒）
DEFAULT_CONFIRM_WAITS = (60, 120)  # 異常が出たファイルを再確認するまでの待ち時間（秒）

CHALLENGE_EXTRA_WAIT = 180       # 確認画面が残っているときに追加で待つ時間（秒）
CHALLENGE_STREAK = 5             # 確認画面がこの件数続いたら、その回の残りは取りに行かない

# サーバーのボット対策の確認画面（One moment, please...）。タイトルだけでは偽装できるため、
# スクリプトの中身と nonce を除いた HTML 全体のハッシュで判定する（2026-12-26 の実物 20 件で同一）。
# サーバー側で画面が変わると一致しなくなり、従来どおり「改ざんの疑い」になる（安全側）
CHALLENGE_SHELLS = {'861a33da949cbca331ab258dcdd17d37d88fe0202ed6a195a87d8f3133242893'}

CTX = ssl.create_default_context()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX))
OPENER_NOREDIR = urllib.request.build_opener(urllib.request.HTTPSHandler(context=CTX), NoRedirect)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch(url, ua=UA_NORMAL, referer=None, retries=True, follow=True):
    """戻り値: (status, body, final_url, error)。接続そのものの失敗は status=None。"""
    headers = {'User-Agent': ua, 'Cache-Control': 'no-cache', 'Pragma': 'no-cache'}
    if referer:
        headers['Referer'] = referer
    waits = RETRY_WAITS if retries else ()
    err = None
    for attempt in range(len(waits) + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with (OPENER if follow else OPENER_NOREDIR).open(req, timeout=30) as r:
                return r.status, r.read(), r.geturl(), None
        except urllib.error.HTTPError as e:
            # 5xx / 429 は一時的な不調の可能性があるので再試行。それ以外はそのまま結果として返す
            if e.code >= 500 or e.code == 429:
                err = f'HTTP {e.code}'
            else:
                try:
                    body = e.read()
                except Exception:
                    body = b''
                return e.code, body, e.geturl() or url, None
        except Exception as e:  # タイムアウト、DNS、TLS、接続切断など
            err = f'{type(e).__name__}: {e}'
        if attempt < len(waits):
            time.sleep(waits[attempt])
    return None, b'', url, err


def is_challenge(body):
    """サーバーのボット対策の確認画面か。骨格が既知の画面と完全に一致する場合だけ True。"""
    if not body or len(body) > 20000 or b'One moment, please...' not in body:
        return False
    text = body.decode('utf-8', 'replace')
    scripts = re.findall(r'<script[^>]*>(.*?)</script>', text, re.S)
    if len(scripts) != 2 or 'window.location.reload()' not in scripts[0]:
        return False
    if any(re.search(r'https?:|//[\w-]+\.', c) for c in scripts):  # 外部の URL を含むものは認めない
        return False
    shell = re.sub(r'(<script[^>]*>).*?(</script>)', r'\1\2', text, flags=re.S)
    shell = re.sub(r'nonce="[^"]*"', 'nonce=""', shell)
    return sha(shell.encode('utf-8')) in CHALLENGE_SHELLS


def list_targets(dist):
    out = []
    for root, _dirs, files in os.walk(dist):
        for name in files:
            if name.endswith(SKIP_SUFFIX) or name.startswith('.'):
                continue
            out.append(os.path.relpath(os.path.join(root, name), dist).replace(os.sep, '/'))
    return sorted(out)


def check_file(rel, dist, base, prev):
    """1 ファイルを照合。戻り値: (種別, 説明, 公開中の内容)
    種別: ok / unreachable / challenged（確認画面で照合できない）/ stale（1つ前の版と一致）/ tampered"""
    url = f'{base}/{rel}'
    local = open(os.path.join(dist, rel), 'rb').read()
    status, live, final, err = fetch(url)
    if status is None:
        return 'unreachable', f'取得できません（{err}）', None
    if not final.startswith(base):
        return 'tampered', f'別の場所へ転送されています -> {final}', live
    if is_challenge(live):
        return 'challenged', 'サーバーのボット対策の確認画面が返され、照合できません', None
    if status != 200:
        if prev and not os.path.isfile(os.path.join(prev, rel)) and status == 404:
            return 'stale', '新しく追加したファイルがまだ公開されていません（HTTP 404）', live
        return 'tampered', f'HTTP {status} が返されました（正本には存在するファイルです）', live
    if sha(live) == sha(local):
        return 'ok', '', live
    if prev:
        p = os.path.join(prev, rel)
        if os.path.isfile(p) and sha(open(p, 'rb').read()) == sha(live):
            return 'stale', '1 つ前の版が配信されています（デプロイ未反映）', live
    return 'tampered', f'内容が正本と一致しません（サイズ 正本 {len(local)} / 公開中 {len(live)}）', live


def check_many(rels, dist, base, prev):
    """順に照合する。確認画面が続いたら、サーバーに負担をかけないよう残りは「照合できず」とする。"""
    out, streak = {}, 0
    for rel in rels:
        if streak >= CHALLENGE_STREAK:
            out[rel] = ('challenged', 'サーバーのボット対策の確認画面が続いたため、取得を見送りました', None)
            continue
        out[rel] = check_file(rel, dist, base, prev)
        streak = streak + 1 if out[rel][0] == 'challenged' else 0
    return out


def describe_diff(rel, dist, live):
    """不一致の中身を人が読める形で返す（差分の先頭と不審なコード）。"""
    lines = []
    if not rel.endswith(TEXT_SUFFIX) or live is None:
        return lines
    local = open(os.path.join(dist, rel), 'rb').read().decode('utf-8', 'replace')
    text = live.decode('utf-8', 'replace')
    found = sorted({m.group(0)[:120] for m in SUSPICIOUS.finditer(text)} -
                   {m.group(0)[:120] for m in SUSPICIOUS.finditer(local)})
    for f in found[:5]:
        lines.append(f'    不審なコードの可能性: {f}')
    diff = list(difflib.unified_diff(local.splitlines(), text.splitlines(),
                                     '正本', '公開中', lineterm='', n=0))
    shown = 0
    for d in diff[2:]:
        if d.startswith('@@'):
            continue
        lines.append('    ' + d[:200])
        shown += 1
        if shown >= 12:
            lines.append(f'    …（差分は全 {sum(1 for x in diff[2:] if not x.startswith("@@"))} 行）')
            break
    return lines


def describe_page(live):
    """配信されているページの正体を知るための要約（タイトルと本文の先頭）。"""
    text = live.decode('utf-8', 'replace')
    m = re.search(r'<title[^>]*>(.*?)</title>', text, re.I | re.S)
    title = re.sub(r'\s+', ' ', m.group(1)).strip()[:120] if m else '（タイトルなし）'
    body = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', text, flags=re.I | re.S)
    body = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', body)).strip()[:300]
    return title, body


def extra_checks(dist, base, html_files):
    """ファイル照合では見つけられない改ざんの確認。戻り値: (異常リスト, 注意リスト)"""
    bad, notes = [], []

    # 1) 存在しない URL は 404 になるはず（全 URL を乗っ取る改ざん・不正転送の検知）
    probe = f'{base}/integrity-probe-{uuid.uuid4().hex}.html'
    status, body, final, err = fetch(probe, follow=False)
    if status is None:
        notes.append(f'存在しない URL の確認ができませんでした（{err}）')
    elif is_challenge(body):
        notes.append('存在しない URL の確認は、ボット対策の確認画面が返されたためできませんでした')
    elif status in (301, 302, 303, 307, 308):
        bad.append('存在しない URL が別の場所へ転送されます（不正な転送設定の疑い）')
    elif status == 200:
        bad.append('存在しない URL に対して内容が返されます（HTTP 200。不正な書き換え設定の疑い）')

    # 2) クローキング: 検索エンジン経由・検索エンジンのクローラーにだけ別の内容を見せていないか
    profiles = (('スマホのブラウザ＋Google 検索経由', UA_BROWSER, 'https://www.google.com/'),
                ('Googlebot', UA_GOOGLEBOT, None))
    for rel in html_files:
        local = open(os.path.join(dist, rel), 'rb').read()
        for label, ua, ref in profiles:
            status, live, final, err = fetch(f'{base}/{rel}', ua=ua, referer=ref, follow=True)
            if status is None or status in (403, 406, 429):
                # サーバー側の防御（WAF）が偽 Googlebot を止めることがあるため、異常にはしない
                notes.append(f'{rel}: {label} としての確認はスキップ（{err or "HTTP " + str(status)}）')
                break
            if final.startswith(base) and is_challenge(live):
                notes.append(f'{rel}: {label} としての確認は、ボット対策の確認画面が返されたためできませんでした')
                continue
            if not final.startswith(base):
                bad.append(f'{rel}: {label} でアクセスすると別の場所へ転送されます -> {final}')
            elif status == 200 and sha(live) != sha(local):
                # 通常アクセスでも不一致なら通常の照合側で報告済み。ここは「相手によって内容が変わる」場合だけ
                s2, live2, _f, _e = fetch(f'{base}/{rel}')
                if s2 == 200 and sha(live2) == sha(local):
                    bad.append(f'{rel}: {label} でアクセスしたときだけ内容が変わります（クローキングの疑い）')

    # 3) PHP のソースがそのまま見えていないか（PHP が無効化されると設定値が漏れる）
    if os.path.isfile(os.path.join(dist, 'config.php')):
        status, body, final, err = fetch(f'{base}/config.php')
        if status == 200 and b'<?php' in body:
            bad.append('config.php のソースがそのまま公開されています（PHP が動いていません。設定値の漏えい）')
    return bad, notes


def gh_annotate(level, title, message):
    if os.environ.get('GITHUB_ACTIONS'):
        esc = message.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
        print(f'::{level} title={title}::{esc}')


def gh_summary(text):
    path = os.environ.get('GITHUB_STEP_SUMMARY')
    if path:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(text + '\n')


def gh_output(key, value):
    path = os.environ.get('GITHUB_OUTPUT')
    if path:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(f'{key}={value}\n')


def main():
    ap = argparse.ArgumentParser(description='公開中の HP と正本を照合する（改ざん検知）')
    ap.add_argument('dist', nargs='?', default='dist')
    ap.add_argument('base', nargs='?', default='https://nextvision.fun')
    ap.add_argument('--prev', help='1 つ前の版の正本ディレクトリ')
    ap.add_argument('--strict', action='store_true', help='デプロイ未反映も失敗にする')
    ap.add_argument('--confirm-waits', default=','.join(map(str, DEFAULT_CONFIRM_WAITS)),
                    help='異常時の再確認までの待ち時間（秒、カンマ区切り）')
    ap.add_argument('--save-dir', help='正本と違った公開中の内容を保存するディレクトリ（調査用）')
    a = ap.parse_args()
    dist, base = a.dist, a.base.rstrip('/')
    prev = a.prev if a.prev and os.path.isdir(a.prev) else None
    waits = [int(x) for x in a.confirm_waits.split(',') if x.strip()]

    targets = list_targets(dist)
    results = check_many(targets, dist, base, prev)

    # 異常が出たファイルだけ、時間を空けて再確認する。途中で一致すれば一時的な不調として扱う
    recovered = []
    if waits and any(v[0] == 'challenged' for v in results.values()):
        waits.append(CHALLENGE_EXTRA_WAIT)
    for w in waits:
        pending = [r for r, v in results.items() if v[0] != 'ok']
        if not pending:
            break
        print(f'再確認: {len(pending)} 件に異常。{w} 秒待って取り直します')
        time.sleep(w)
        rechecked = check_many(pending, dist, base, prev)
        for rel in pending:
            before = results[rel][0]
            if rechecked[rel][0] == 'challenged' and before in ('tampered', 'stale'):
                continue  # 一度見つかった不一致を、確認画面で打ち消さない
            results[rel] = rechecked[rel]
            if results[rel][0] == 'ok':
                recovered.append((rel, before))

    by = {'ok': [], 'unreachable': [], 'challenged': [], 'stale': [], 'tampered': []}
    for rel, (kind, msg, _live) in results.items():
        by[kind].append(rel)

    extra_bad, notes = [], []
    if len(by['unreachable']) + len(by['challenged']) < len(targets):  # 全体を取得できないときは追加確認を省く
        html = [r for r in targets if r.endswith('.html') and results[r][0] == 'ok']
        extra_bad, notes = extra_checks(dist, base, html)

    # ---- 報告 ----
    print(f'一致: {len(by["ok"])}/{len(targets)} ファイル')
    for rel, before in recovered:
        label = {'unreachable': '取得失敗', 'challenged': '確認画面', 'stale': '旧版', 'tampered': '不一致'}[before]
        print(f'INFO {rel}: 1 回目は{label}でしたが、再確認で一致しました（一時的な不調）')
    for n in notes[:10]:
        print(f'INFO {n}')
    for rel in by['stale']:
        print(f'WARN {rel}: {results[rel][1]}')
    for rel in by['unreachable']:
        print(f'DOWN {rel}: {results[rel][1]}')
    if by['challenged']:
        print(f'SKIP {len(by["challenged"])} 件: サーバーのボット対策の確認画面に阻まれ、照合できませんでした')
    for rel in by['tampered']:
        print(f'NG   {rel}: {results[rel][1]}')
        for line in describe_diff(rel, dist, results[rel][2]):
            print(line)
    for b in extra_bad:
        print(f'NG   {b}')

    # すべてのファイルが同じような別ページに差し替わっている場合（サーバーの制限・障害ページ、
    # アクセス制御、またはサイト全体の改ざん）。正体が分かるようにページの中身を表示する
    replaced = ''
    if len(by['tampered']) >= max(3, len(targets) * 0.8):
        sample = next((results[r][2] for r in by['tampered'] if results[r][2]), None)
        if sample:
            ptitle, pbody = describe_page(sample)
            replaced = (f'ほぼ全ファイル（{len(by["tampered"])}/{len(targets)}）が同じ別ページに差し替わっています。\n'
                        f'ページのタイトル: {ptitle}\nページの本文: {pbody}')
            print('\n' + replaced)

    if a.save_dir and by['tampered']:
        os.makedirs(a.save_dir, exist_ok=True)
        for rel in by['tampered'][:20]:
            if results[rel][2] is not None:
                with open(os.path.join(a.save_dir, rel.replace('/', '__')), 'wb') as f:
                    f.write(results[rel][2])

    tampered = bool(by['tampered'] or extra_bad) or (a.strict and bool(by['stale']))
    if tampered:
        items = [f'{r}: {results[r][1]}' for r in by['tampered']] + extra_bad
        if a.strict:
            items += [f'{r}: {results[r][1]}' for r in by['stale']]
        verdict, code = 'tampered', 1
        title = '改ざんの疑い: 公開中の HP が正本と一致しません'
        detail = (replaced + '\n' if replaced else '') + '\n'.join(items[:20])
        gh_annotate('error', title, detail)
    elif by['unreachable']:
        verdict, code = 'unreachable', 2
        title = 'サイトに接続できません（改ざんとは限りません）'
        detail = (f'{len(by["unreachable"])}/{len(targets)} ファイルが、再試行しても取得できませんでした。\n'
                  + '\n'.join(f'{r}: {results[r][1]}' for r in by['unreachable'][:5]))
        gh_annotate('error', title, detail)
    elif by['challenged']:
        # integrity.yml（デフォルトブランチ側も含む）は unreachable を「改ざんではない失敗」として扱う
        verdict, code = 'unreachable', 2
        title = '確認できず: サーバーのボット対策の確認画面に阻まれました（改ざんとは限りません）'
        detail = (f'{len(by["challenged"])}/{len(targets)} ファイルを照合できませんでした。'
                  f'照合できた {len(by["ok"])} ファイルは正本と一致しています。\n'
                  '時間を空けて再実行しても続く場合は、サーバー会社に確認してください。')
        gh_annotate('error', title, detail)
    elif by['stale']:
        verdict, code = 'stale', 0
        title = 'デプロイ未反映: 1 つ前の版が配信されています（改ざんではありません）'
        detail = '\n'.join(f'{r}: {results[r][1]}' for r in by['stale'][:20])
        gh_annotate('warning', title, detail)
    else:
        verdict, code = 'ok', 0
        title = '改ざんは検知されませんでした'
        detail = f'{len(targets)} ファイルすべてが正本と一致しました。'
        if recovered:
            detail += f'（うち {len(recovered)} 件は再確認で一致。一時的な通信不調）'
            gh_annotate('notice', '一時的な不調から回復', detail)

    print(f'\n判定: {title}')
    gh_summary(f'### {title}\n\n```\n{detail}\n```\n\n一致 {len(by["ok"])}/{len(targets)} ファイル')
    gh_output('verdict', verdict)
    sys.exit(code)


if __name__ == '__main__':
    main()
