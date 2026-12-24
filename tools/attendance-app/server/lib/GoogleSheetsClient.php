<?php
/**
 * サービスアカウント(JSON鍵)を使い、外部ライブラリなしで
 * Google Sheets API に1行追記するだけの最小クライアント。
 * composer が使えない共有サーバーでも動作するよう curl + openssl のみで実装。
 *
 * Sheets の values:append は「表」の自動検出に失敗すると別の行・列に
 * ずれて書き込まれることがあるため、A列の件数を数えて次の空き行を
 * 自分で計算し、values:update でその行に直接書き込む方式にしている。
 *
 * ただしこの方式は、ほぼ同時(1〜2秒差)に2人が打刻すると同じ行番号を計算して
 * 後の書き込みが前の行を上書きしてしまうため、ファイルロックで
 * 「行番号の計算〜書き込み」を同時に1件ずつしか実行しないようにしている。
 */
class GoogleSheetsClient
{
    private string $clientEmail;
    private string $privateKey;
    private string $spreadsheetId;
    private string $sheetName;
    private string $lastColumn;
    private ?int $sheetId = null;
    private int $rowCount = 0;

    public function __construct(string $serviceAccountJsonPath, string $spreadsheetId, string $range)
    {
        if (!is_readable($serviceAccountJsonPath)) {
            throw new RuntimeException('service account json not found: ' . $serviceAccountJsonPath);
        }
        $data = json_decode(file_get_contents($serviceAccountJsonPath), true);
        if (!isset($data['client_email'], $data['private_key'])) {
            throw new RuntimeException('invalid service account json');
        }
        $this->clientEmail = $data['client_email'];
        $this->privateKey = $data['private_key'];
        $this->spreadsheetId = $spreadsheetId;

        // "シート1!A:J" のような形式から シート名 と 最終列 を取り出す
        if (!preg_match('/^(.+)!([A-Z]+):([A-Z]+)$/u', $range, $m)) {
            throw new RuntimeException('invalid sheet range: ' . $range);
        }
        $this->sheetName = $m[1];
        $this->lastColumn = $m[3];
    }

    public function appendRow(array $values): void
    {
        $this->appendRows([$values]);
    }

    /**
     * 複数行をまとめて追記する(トークン取得・行数取得は1回だけ)。
     */
    public function appendRows(array $rows): void
    {
        if (count($rows) === 0) {
            return;
        }
        $this->withSheetLock(function (string $accessToken) use ($rows): void {
            $this->writeRows($accessToken, $rows);
        });
    }

    /** 行の検索から更新・削除まで、追記と同じロックを保持する。 */
    private function withSheetLock(callable $operation)
    {
        $accessToken = $this->fetchAccessToken();
        $lock = @fopen(__DIR__ . '/../.sheets.lock', 'c');
        if (!$lock) {
            throw new RuntimeException('cannot open sheets lock');
        }
        try {
            for ($i = 0; $i < 200; $i++) {
                if (flock($lock, LOCK_EX | LOCK_NB)) {
                    $this->resolveSheetName($accessToken);
                    return $operation($accessToken);
                }
                usleep(100000);
            }
            throw new RuntimeException('sheets lock timeout');
        } finally {
            fclose($lock); // ロックも解放
        }
    }

    private function writeRows(string $accessToken, array $rows): void
    {
        $nextRow = $this->findNextRow($accessToken);
        $lastRow = $nextRow + count($rows) - 1;
        $this->ensureRows($accessToken, $lastRow);

        // 列数は実際の行の幅から決める(設定の範囲より列が増えても書けるように)
        $width = 0;
        foreach ($rows as $r) {
            $width = max($width, count($r));
        }
        $lastColumn = $this->lastColumn;
        if ($width > 0) {
            $n = $width;
            $col = '';
            while ($n > 0) {
                $n--;
                $col = chr(65 + ($n % 26)) . $col;
                $n = intdiv($n, 26);
            }
            if (strlen($col) > strlen($lastColumn) || (strlen($col) === strlen($lastColumn) && $col > $lastColumn)) {
                $lastColumn = $col;
            }
        }
        $range = sprintf('%s!A%d:%s%d', $this->sheetName, $nextRow, $lastColumn, $lastRow);
        $url = sprintf(
            'https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s?valueInputOption=USER_ENTERED',
            rawurlencode($this->spreadsheetId),
            rawurlencode($range)
        );

        $body = json_encode(['values' => array_values($rows)], JSON_UNESCAPED_UNICODE);

        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CUSTOMREQUEST => 'PUT',
            CURLOPT_POSTFIELDS => $body,
            CURLOPT_HTTPHEADER => [
                'Authorization: Bearer ' . $accessToken,
                'Content-Type: application/json',
            ],
            CURLOPT_TIMEOUT => 10,
        ]);
        $response = curl_exec($ch);
        $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $err = curl_error($ch);
        curl_close($ch);

        if ($response === false || $status >= 300) {
            throw new RuntimeException('sheets update failed: HTTP ' . $status . ' ' . $err . ' ' . $response);
        }
    }

    /**
     * 既存行を探して値を書き換える(訂正用)。A列=日時, B列=氏名, C列=種別 で一致する最後の行を対象にする。
     * 見つからなければ false。
     */
    public function updateRowByKey(string $timeJst, string $name, string $label, array $values): bool
    {
        return $this->withSheetLock(function (string $accessToken) use ($timeJst, $name, $label, $values): bool {
            $row = $this->findRowByKey($accessToken, $timeJst, $name, $label);
            if ($row === null) {
                return false;
            }
            // Sheets API は null を読み飛ばすため、訂正で空欄に戻すには空文字が必要。
            $values = array_map(static fn($value) => $value ?? '', $values);
            $n = count($values);
            $col = '';
            $k = $n;
            while ($k > 0) { $k--; $col = chr(65 + ($k % 26)) . $col; $k = intdiv($k, 26); }
            $range = sprintf('%s!A%d:%s%d', $this->sheetName, $row, $col, $row);
            $this->request('PUT', sprintf(
                'https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s?valueInputOption=USER_ENTERED',
                rawurlencode($this->spreadsheetId), rawurlencode($range)
            ), ['values' => [array_values($values)]], $accessToken);
            return true;
        });
    }

    /** 既存行を削除する(削除申請の承認用)。見つからなければ false。 */
    public function deleteRowByKey(string $timeJst, string $name, string $label): bool
    {
        return $this->withSheetLock(function (string $accessToken) use ($timeJst, $name, $label): bool {
            $row = $this->findRowByKey($accessToken, $timeJst, $name, $label);
            if ($row === null || $this->sheetId === null) {
                return false;
            }
            $this->request('POST', sprintf('https://sheets.googleapis.com/v4/spreadsheets/%s:batchUpdate', rawurlencode($this->spreadsheetId)), [
                'requests' => [[
                    'deleteDimension' => ['range' => ['sheetId' => $this->sheetId, 'dimension' => 'ROWS', 'startIndex' => $row - 1, 'endIndex' => $row]],
                ]],
            ], $accessToken);
            return true;
        });
    }

    private function findRowByKey(string $accessToken, string $timeJst, string $name, string $label): ?int
    {
        $range = $this->sheetName . '!A:C';
        $url = sprintf('https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s', rawurlencode($this->spreadsheetId), rawurlencode($range));
        $data = $this->request('GET', $url, null, $accessToken);
        $rows = $data['values'] ?? [];
        // シート上は "2026-12-04 9:15:00" のように時の0が落ちることがあるので正規化して比較する
        $norm = static function (string $v): string {
            $v = trim($v);
            if (preg_match('/^(\d{4})[\/-](\d{1,2})[\/-](\d{1,2})\s+(\d{1,2}):(\d{2})(?::(\d{2}))?$/', $v, $m)) {
                return sprintf('%04d-%02d-%02d %02d:%02d:%02d', $m[1], $m[2], $m[3], $m[4], $m[5], (int)($m[6] ?? 0));
            }
            return $v;
        };
        $target = $norm($timeJst);
        $found = null;
        foreach ($rows as $i => $r) {
            if (count($r) < 3) continue;
            if ($norm((string)$r[0]) === $target && trim((string)$r[1]) === trim($name) && trim((string)$r[2]) === trim($label)) {
                $found = $i + 1; // 最後に一致した行
            }
        }
        return $found;
    }

    private function request(string $method, string $url, ?array $body, string $accessToken): array
    {
        $ch = curl_init($url);
        $opts = [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CUSTOMREQUEST => $method,
            CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . $accessToken, 'Content-Type: application/json'],
            CURLOPT_TIMEOUT => 15,
        ];
        if ($body !== null) {
            $opts[CURLOPT_POSTFIELDS] = json_encode($body, JSON_UNESCAPED_UNICODE);
        }
        curl_setopt_array($ch, $opts);
        $response = curl_exec($ch);
        $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        $err = curl_error($ch);
        curl_close($ch);
        if ($response === false || $status >= 300) {
            throw new RuntimeException('sheets request failed: HTTP ' . $status . ' ' . $err . ' ' . $response);
        }
        $decoded = json_decode((string)$response, true);
        return is_array($decoded) ? $decoded : [];
    }

    /**
     * 設定されたシート名(タブ名)が存在しなければ、1枚目のタブ名に自動で切り替える。
     * (タブ名を変更されても同期が止まらないようにするため)
     */
    private function resolveSheetName(string $accessToken): void
    {
        $url = sprintf(
            'https://sheets.googleapis.com/v4/spreadsheets/%s?fields=sheets.properties(title,sheetId,gridProperties.rowCount)',
            rawurlencode($this->spreadsheetId)
        );
        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . $accessToken],
            CURLOPT_TIMEOUT => 10,
        ]);
        $response = curl_exec($ch);
        $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        if ($response === false || $status >= 300) {
            return; // 取得できなければ設定値のまま試す
        }
        $data = json_decode($response, true);
        $titles = [];
        $props = [];
        foreach ($data['sheets'] ?? [] as $sheet) {
            if (isset($sheet['properties']['title'])) {
                $titles[] = $sheet['properties']['title'];
                $props[$sheet['properties']['title']] = $sheet['properties'];
            }
        }
        if (count($titles) === 0) {
            return;
        }
        if (!in_array($this->sheetName, $titles, true)) {
            $this->sheetName = $titles[0];
        }
        $p = $props[$this->sheetName];
        $this->sheetId = isset($p['sheetId']) ? (int)$p['sheetId'] : null;
        $this->rowCount = (int)($p['gridProperties']['rowCount'] ?? 0);
    }

    /**
     * タブの行数(グリッド)が足りなければ追加する。
     * 行数の上限に達すると values:update が失敗して同期が止まるため(2026-12-04〜06 に発生)。
     */
    private function ensureRows(string $accessToken, int $lastRow): void
    {
        if ($this->sheetId === null || $this->rowCount <= 0 || $lastRow <= $this->rowCount) {
            return;
        }
        $add = ($lastRow - $this->rowCount) + 1000;
        $url = sprintf('https://sheets.googleapis.com/v4/spreadsheets/%s:batchUpdate', rawurlencode($this->spreadsheetId));
        $body = json_encode(['requests' => [[
            'appendDimension' => ['sheetId' => $this->sheetId, 'dimension' => 'ROWS', 'length' => $add],
        ]]]);
        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => $body,
            CURLOPT_HTTPHEADER => [
                'Authorization: Bearer ' . $accessToken,
                'Content-Type: application/json',
            ],
            CURLOPT_TIMEOUT => 10,
        ]);
        $response = curl_exec($ch);
        $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        if ($response === false || $status >= 300) {
            throw new RuntimeException('sheets appendDimension failed: HTTP ' . $status . ' ' . $response);
        }
        $this->rowCount += $add;
    }

    private function findNextRow(string $accessToken): int
    {
        $range = $this->sheetName . '!A:A';
        $url = sprintf(
            'https://sheets.googleapis.com/v4/spreadsheets/%s/values/%s',
            rawurlencode($this->spreadsheetId),
            rawurlencode($range)
        );

        $ch = curl_init($url);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_HTTPHEADER => ['Authorization: Bearer ' . $accessToken],
            CURLOPT_TIMEOUT => 10,
        ]);
        $response = curl_exec($ch);
        $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($response === false || $status >= 300) {
            throw new RuntimeException('sheets read failed: HTTP ' . $status . ' ' . $response);
        }

        $data = json_decode($response, true);
        $rowCount = isset($data['values']) ? count($data['values']) : 0;
        return $rowCount + 1;
    }

    private function fetchAccessToken(): string
    {
        $now = time();
        $header = ['alg' => 'RS256', 'typ' => 'JWT'];
        $claim = [
            'iss' => $this->clientEmail,
            'scope' => 'https://www.googleapis.com/auth/spreadsheets',
            'aud' => 'https://oauth2.googleapis.com/token',
            'iat' => $now,
            'exp' => $now + 3600,
        ];

        $segments = [
            $this->base64UrlEncode(json_encode($header)),
            $this->base64UrlEncode(json_encode($claim)),
        ];
        $signingInput = implode('.', $segments);

        $signature = '';
        $ok = openssl_sign($signingInput, $signature, $this->privateKey, 'sha256WithRSAEncryption');
        if (!$ok) {
            throw new RuntimeException('failed to sign JWT');
        }
        $segments[] = $this->base64UrlEncode($signature);
        $jwt = implode('.', $segments);

        $ch = curl_init('https://oauth2.googleapis.com/token');
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_POST => true,
            CURLOPT_POSTFIELDS => http_build_query([
                'grant_type' => 'urn:ietf:params:oauth:grant-type:jwt-bearer',
                'assertion' => $jwt,
            ]),
            CURLOPT_TIMEOUT => 10,
        ]);
        $response = curl_exec($ch);
        $status = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($response === false || $status >= 300) {
            throw new RuntimeException('failed to obtain access token: HTTP ' . $status . ' ' . $response);
        }

        $token = json_decode($response, true);
        if (!isset($token['access_token'])) {
            throw new RuntimeException('access_token missing in response');
        }
        return $token['access_token'];
    }

    private function base64UrlEncode(string $data): string
    {
        return rtrim(strtr(base64_encode($data), '+/', '-_'), '=');
    }
}
