---
status: active
type: reference
owner: torinky
updated: 2026-12-19
applies_to: v0.1.82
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
- 予定の状態が「空き時間」のものは出さない。予定ではないため。
- 「他の場所で作業中」は取得し、場所の帯としてだけ出す。
  予定として数えず、重複の判定、次の予定、AI の入力に使わない。
  その時間は空き時間から引く。
- 仮、予定あり、外出は予定として出す。
- キャンセルされた予定は出さない。

## 2. 読む項目と保存する項目

読むのは、開始、終了、件名、場所、終日、非公開・機密、公開方法、分類、
Teams の参加 URL、件名の明示番号。
公開方法は Outlook の `BusyStatus` を `busy` / `tentative` / `free` / `out_of_office` /
`working_elsewhere` に写す。
本文は Teams の参加 URL を抽出するためだけに読む。参加者、主催者、添付は読まない。

保存するのは、予定 ID のハッシュ、開始、終了、件名、場所、終日・仮・非公開の別、
公開方法、分類、Teams の参加プロバイダーと URL、件名の明示番号。
分類は最大5つまで、40文字で切る。
Outlook で開くための `EntryID` と `StoreID` は、ローカルの予定キャッシュにだけ保存する。
ログと `view.json` には生の値を出さず、`view.json` では `local_action` の中だけに置く。

Teams の参加 URL を直接返す COM のプロパティは無い。
`AppointmentItem.Body` に埋め込まれた URL を探し、`https` と許可ホストだけを採用する。
URL は明示クリックで開く。自動では開かない。

## 3. 非公開・機密の扱い

Outlook の機密区分が Private または Confidential の予定は、ワーカーの時点で次にする。

- 件名を「予定あり」にする。
- 場所を `null` にする。
- 分類を空にする。
- Teams の参加 URL と件名の明示番号を `null` にする。
- 本文を読まない。
- 元の件名と場所を、アプリ本体の応答に含めない。

件数だけは診断に残す。元の件名、場所、主催者、URL をログに残さない。

## 4. 失敗したとき

取得と保存に成功したら、保存した内容をメモリから表示用に変換する。
取得や書き込みに失敗した場合だけ、最後に保存できた予定を読み直す。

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
「他の場所で作業中」の件数、外出の件数、Teams の参加 URL がある件数だけにする。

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

## 8. Outlook で開く

- 予定のレコードに `EntryID` と `StoreID` を足す。値は Outlook の
  `AppointmentItem.EntryID` と、`Parent.StoreID` から読む。
- 予定の `id` は従来どおり `GlobalAppointmentID` または `EntryID` のハッシュである。
  `EntryID` と `StoreID` は表示用の ID ではない。
- 画面には、`EntryID` があるときだけ
  `local_action = {kind: "open_event", entry_id, store_id}` を出す。
  生の `entry_id` と `store_id` を別のキーで出さない。
- 開く処理はメールと同じ `open_mail` モードを使う。
  `GetItemFromID(entry_id, store_id)` で予定1件を解決し、`Display()` で表示する。
  メール用の COM 処理を複製しない。
- 予定の作成、変更、削除、招待の送信、承諾、辞退はしない。
- 非公開の予定も開ける。件名と場所は「予定あり」と `null` のままにし、ログにも出さない。
- 失敗の理由コードは `docs/reference/log-schema.md` の `open_event` に従う。
- 予定キャッシュの版は 3 とする。版が古いキャッシュは読まず、次の取得で作り直す。
