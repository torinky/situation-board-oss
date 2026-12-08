---
status: active
type: guide
owner: torinky
updated: 2026-12-09
applies_to: v0.1.54
supersedes: []
superseded_by: null
---

# 予定表の有効化と確認

この文書は、エアギャップ先で予定表の読み取り（C1）を有効にし、ログで確認する手順を書く。
設定キーの正本は [../reference/config.md](../reference/config.md)、読み取りの設計は
[../reference/sources/calendar.md](../reference/sources/calendar.md) である。

## 1. 前提

- Outlook Classic が起動している。
- アプリは 0.1.54 以降である。取得、保存、診断に加え、`SCHEDULE` パネルで今日の空きと作業時間の見積りを表示する。
- 設定は起動時に 1 回だけ読む。変更したら `launcher.cmd` で再起動する。
- 秘密は `site/config.json` に置かない。環境変数に置く。

## 2. 有効化

1. `site/config.json` をバックアップする。
2. `sources` の中に `outlook_calendar` を足す。`sources` の中に入れないと有効にならない。

```json
"outlook_calendar": {
  "enabled": true
}
```

   他のキー（`days_ahead`、`max_items`、`retention_days`、`workday`、`mode`、
   `count_tentative`、`min_block_minutes`）は既定のままでよい。
   既定値は [../reference/config.md](../reference/config.md) を見る。
   0.1.41 からは、初期設定（`configure.cmd`）でも予定を読むかを聞く。
   空きは出席確定だけを数える（`count_tentative: false`）。
3. `launcher.cmd` で再起動する。

## 3. 確認（1セット）

1. メニューの環境確認（全項目）を実行する。`calendar` が go なら、1 件読めている。
   「無効」と出たら、設定の階層が違う。2 に戻る。
2. リフレッシュを 1 回以上実行する。環境確認は最大 1 件しか読まない。
   保存と診断はリフレッシュでしか動かない。
3. 画面の見た目は朝と午後の両方で確認する。0.1.41 から、過ぎた予定は薄く、
   「次の会議」は今以降、空きは今からの残りで出る。
   朝だけの確認では「今」の反映が見えない。

## 4. 持ち帰り

- ログバンドルを作る。zip 1 個で足りる。実行履歴、環境確認、診断、イベントが入る。
- zip のファイル名に作成時刻が入る。今回の時刻かを確かめてから取り外す。
- logs フォルダをコピーするときは、`doctor-latest.json` の更新日時が
  今回の環境確認以降かを確かめる。古いコピーを持ち帰ない。

## 5. ログでの判定

| 見るもの | 場所 | 判定 |
|---|---|---|
| `config_hash` の変化 | `run-history.jsonl` の新しい行 | 変わっていれば設定が読まれた |
| `calendar: true` | 同じ行の `features` | リフレッシュ経路が通った |
| `calendar` イベント | `outlook-diagnostics.jsonl` | `event_count`（0 でも読めた証拠）、`private_count`、`all_day_count`、`tentative_count`、`with_location_count` |
| `calendar` go | `doctor-latest.json` | 環境確認が通った |

## 6. 失敗したとき

- 無効、失敗、0件の3状態と、失敗時に前回の予定と `as of` が残る扱いは
  [../reference/sources/calendar.md](../reference/sources/calendar.md) に書いた。
- Object Model Guard が出たら、[troubleshooting.md](troubleshooting.md) の
  「Outlook: 許可が必要」を見る。

## 7. 未確認のもの

- 繰り返し予定、終日予定、共有予定表、タイムゾーンは実機で未確認である。
- 終日と繰り返しは、実機に手動でテスト予定を作り、診断の
  `all_day_count` などの件数で確認できる。アプリは予定を作らない。
- Teams の参加 URL を予定の本文から取れるかは未確認である。
  実機で HTML と plain の予定を確認する。URL は保存するが、本文は保存しない。
