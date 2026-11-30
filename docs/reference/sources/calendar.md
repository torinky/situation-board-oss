---
status: active
type: reference
owner: torinky
updated: 2026-11-25
applies_to: v0.1.43
supersedes: []
superseded_by: null
---

# 予定の取得

Outlook Classic の予定表を、読み取りだけ行う。
決定は [design-decisions.md](../../design-decisions.md) の方針に沿う。

## 1. 読む範囲

- 今日の 0 時から `sources.outlook_calendar.days_ahead` 日先まで。
- 既定は 7 日先、上限は 31 日先。
- 繰り返しの予定は、Outlook が展開した1回分ずつを読む。
- 予定の状態が「空き」のものは出さない。仮、予定あり、外出は出す。
- キャンセルされた予定は出さない。

## 2. 読む項目と保存する項目

読むのは、開始、終了、件名、場所、終日、非公開・機密、仮の別、Teams の参加 URL、件名の明示番号。
本文は Teams の参加 URL を抽出するためだけに読む。参加者、主催者、添付は読まない。

保存するのは、予定 ID のハッシュ、開始、終了、件名、場所、終日・仮・非公開の別、
Teams の参加プロバイダーと URL、件名の明示番号。
生の予定 ID と本文は保存しない。

Teams の参加 URL を直接返す COM のプロパティは無い。
`AppointmentItem.Body` に埋め込まれた URL を探し、`https` と許可ホストだけを採用する。
URL は明示クリックで開く。自動では開かない。

## 3. 非公開・機密の扱い

Outlook の機密区分が Private または Confidential の予定は、ワーカーの時点で次にする。

- 件名を「予定あり」にする。
- 場所を `null` にする。
- Teams の参加 URL と件名の明示番号を `null` にする。
- 本文を読まない。
- 元の件名と場所を、アプリ本体の応答に含めない。

件数だけは診断に残す。元の件名、場所、主催者、URL をログに残さない。

## 4. 失敗したとき

次の3つを分けて扱う。

| 状態 | 表示 | 保存 |
|---|---|---|
| 無効 | 予定は使っていません | 読まない |
| 失敗 | 理由と `as of` を出す | 前回の予定を残す |
| 0件 | 予定はありません | 空を保存する |

Outlook が落ちている、COM が応答しない、Object Model Guard が出た場合は、
どれも失敗として扱い、理由の種類だけを残す。

## 5. 診断と環境確認

取得のたびに `outlook-diagnostics.jsonl` へ `calendar` を1行足す。
残すのは、取得時刻、予定の件数、非公開の件数、終日の件数、仮の件数、場所ありの件数、
Teams の参加 URL がある件数だけにする。

`doctor` の `calendar` は、有効なときだけ予定を最大1件読む。
読めなければ `nogo`、無効または Windows 以外なら `skip` にする。

## 6. dummy

`sources.outlook_calendar.mode` が `dummy`、または Windows 以外の `auto` のときは、
`fixtures/mock/normal.json` の `schedule.today.events` を読む。
デモとテストはこの経路を使い、実データを使わない。

## 7. Teams の参加 URL（C5、未確認）

- COM の `AppointmentItem` に、Teams の参加 URL を直接返すプロパティは無い。
- `Body` の文字列から URL を探す。HTML は描画しない。
- 許可ホストは `teams.microsoft.com`、`teams.live.com`、`teams.cloud.microsoft`、
  `*.teams.microsoft.us` を既定にする。
- URL は `https` だけを採用する。`http`、許可外のホスト、壊れた URL は捨てる。
- 実機の Outlook Classic で、HTML と plain の予定、繰り返し、終日、共有予定表を確認する。
  確認できるまで、URL が取れない予定があっても失敗にしない。
