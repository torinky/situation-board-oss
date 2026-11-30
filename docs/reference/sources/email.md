---
status: active
type: reference
owner: torinky
updated: 2026-11-12
applies_to: v0.1.1
supersedes: []
superseded_by: null
---

# メール情報源

## 1. なぜメールを最初にするか

エアギャップ先の Office には Copilot がない。
メールは、仕事の変化が最初に現れる場所である。
受信、送信、返信待ち、期限、重要の変化をスレッド単位で整理できれば、
Outlook を開く前に、その日の対応順を決められる。

メールは、他の情報源よりも次の点で難しい。

- 本文が機密である。
- 安定した URL がない。
- スレッドの切り方が難しい。
- HTML と引用と署名のノイズが多い。
- COM がハングすることがある。

だからこそ、最初にここを解く。
ここが安定すれば、Redmine、GitLab、別の業務アプリは同じ枠組みに足すだけになる。

## 2. 取得方式の決定

### 2.1 MCP 経由にしない

MCP はエアギャップ先で動くことを確認済みである。
ただし、デイリーダッシュボードの取得経路には使わない。

理由は次の4つ。

1. MCP は stdio のプロセスを常に起動しておく必要がある。画面を閉じても残る。
2. ツール呼び出しのたびにハンドシェイクと JSON の往復が入る。デバッグが難しい。
3. MCP サーバの都合で、取得のタイムアウトや中断を制御しにくい。
4. ほしいのは「ツール」ではなく「データ」である。プロトコル層を挟む理由がない。

MCP は、AI にその場でメールを調べさせるときの入口として残す。
SituationBoard の取得は、MCP サーバが内部で使っているライブラリを直接使う。

### 2.2 使うライブラリ

- `outlook_mcp` 0.1.1（MIT）。MCP サーバの本体。
- `pywin32`。Outlook の COM を扱う。
- どちらもキットの site-packages に入っている。

基本は `outlook_mcp` が公開している読み取り関数を再利用する。
公開 API が不安定、または用途に合わない場合は、`connectors/outlook_com.py` に
COM の呼び出しを切り出す。その場合も、`outlook_mcp` の実装を参考にし、出典とライセンスを明記する。

**版を固定する。** `outlook_mcp` は 0.1.1 を前提にする。
キットの更新で壊れたときに、原因を特定できるようにする。

## 3. 前提

- Outlook Classic がインストールされ、起動している。
- 新 Outlook（`olk.exe`）は対象外。
- 既定のプロファイルに、対象のアカウントがある。
- COM は STA。取得プロセスのスレッドで `CoInitialize` する。
- 取得は別プロセス。サーバから COM を呼ばない。
- 1回の取得に上限を設ける。件数、時間、本文を読む件数。

## 4. 取得範囲

| 対象 | 既定 | 備考 |
|---|---|---|
| 受信トレイ | 有効 | `GetDefaultFolder(6)` |
| 送信済みアイテム | 有効 | `GetDefaultFolder(5)` |
| 下書き | 無効 | 送信前の内容は機密。必要なら後で |
| 削除済み | 無効 | 対象外 |
| アーカイブ | 無効 | 必要なら設定で追加 |
| 共有メールボックス | 未確認 | 権限がある場合だけ |
| パブリックフォルダ | 無効 | 対象外 |

フォルダ名は日本語表示で変わる。
`送信済みアイテム` のような名前を決め打ちせず、既定フォルダの定数を使う。

## 5. 取得の流れ

1. `Outlook.Application` を Dispatch する。
2. `GetNamespace("MAPI")` を取る。
3. 既定の受信トレイと送信済みを取る。
4. 前回の成功時刻から2日戻った時刻を cutoff にする。
5. `Items.Sort("[ReceivedTime]", True)` で新しい順に並べる。
6. `GetFirst` / `GetNext` で cutoff まで読む。上限で止める。
7. メール以外（会議招待、配信レポート）は `Class` で分ける。
8. メタデータを読む。本文はまだ読まない。
9. 変更があったスレッドだけ、後で本文の抜粋を読む。
10. SQLite に upsert する。

**日付フィルタの注意。**
`Restrict` の日付書式はロケールに依存する。
最初は `Sort` と cutoff の比較で実装し、`Restrict` は使わない。
件数が多い場合は、日付でページを切り、同じ方法で読む。

**更新の取得。**
受信時刻または送信時刻が cutoff 以降のものに加えて、
`LastModificationTime` が cutoff 以降のものも取得する。
後から付けたフラグの期限を反映するためである。
`LastModificationTime` の絞り込みが失敗したときは、従来どおり受信時刻と送信時刻だけで取得する。

**上限。**
1フォルダあたり500件、1回の取得で最大1,000件を目安にする。
超えたら、次回に持ち越す。取りこぼしを防ぐため、cutoff は前回の成功時刻から2日戻す。

## 6. 読む項目

### 6.1 メタデータ

| 項目 | COM の値 | 用途 |
|---|---|---|
| `EntryID` | `item.EntryID` | 開くためのキー。移動で変わる |
| `StoreID` | `item.Parent.StoreID` | ストアの特定 |
| `ConversationID` | `item.ConversationID` | スレッド |
| `ConversationTopic` | `item.ConversationTopic` | スレッドの件名 |
| `InternetMessageID` | `PropertyAccessor` の `0x1035001F` | 安定した同一性。保存はハッシュだけ。取れないときだけ `item.InternetMessageID` |
| `Subject` | `item.Subject` | 表示 |
| `SenderName` | `item.SenderName` | 表示 |
| `SenderEmailAddress` | `item.SenderEmailAddress` | 送信者の判定 |
| `To` / `CC` | `item.Recipients` の `Recipient.Type` | 宛先。`1` が To、`2` と `3` は CC |
| `Recipient SMTP` | `PropertyAccessor` の `0x39FE001F` | 宛先の SMTP。取れなければ Exchange、Address、Name の順 |
| `ReceivedTime` | `item.ReceivedTime` | 受信時刻 |
| `SentOn` | `item.SentOn` | 送信時刻 |
| `Unread` | `item.Unread` | 未読 |
| `IsMarkedAsTask` | `item.IsMarkedAsTask` | フラグの期限を使うかの判定 |
| `TaskDueDate` | `item.TaskDueDate` | 期限。フラグがなければ Null |
| `TaskCompletedDate` | `item.TaskCompletedDate` | 完了したフラグを期限から外す判定 |
| `Importance` | `item.Importance` | 重要度 |
| `Sensitivity` | `item.Sensitivity` | 機密区分 |
| `Categories` | `item.Categories` | タグ |
| `LastModificationTime` | `item.LastModificationTime` | 更新検知 |
| `Attachments.Count` | `item.Attachments.Count` | 添付の有無。名前は保存しない |
| `Size` | `item.Size` | 目安 |

`SenderEmailAddress` は Exchange の DN になることがある。
`Sender.GetExchangeUser().PrimarySmtpAddress` が取れるならそれを使う。
取れなければ、表示用の値として扱い、厳密な照合には使わない。

宛先は `item.To` / `item.CC` の文字列ではなく、`item.Recipients` を走査する。
`Recipient.Type` が `1` なら To、`2` と `3` は CC にする。
SMTP は `PropertyAccessor` の `0x39FE001F`、次に `AddressEntry.GetExchangeUser().PrimarySmtpAddress`、
次に `Address`、最後に `Name` の順で取る。
`Name <smtp>` の形で保持し、チーム判定では SMTP と表示名の両方を使う。
`Recipients` が取れないときだけ、`item.To` / `item.CC` の文字列に戻す。

### 6.2 本文

本文は、変更があったスレッドの上位N件だけ読む。

- `item.Body`（プレーンテキスト）を使う。`HTMLBody` は使わない。
- 引用、署名、区切り線を簡易に除去する。
- 1件あたり2,000文字まで。スレッドあたり最新3件まで。
- 保存するのは抜粋だけ。全文は保存しない。
- 添付は保存しない。`saveAttachments` を使わない。

**HTML を描画しない。**
メールの HTML には、追跡画像、スクリプト、外部参照が含まれる。
画面にはプレーンテキストだけを出す。画像は取得しない。

### 6.3 機密区分

`Sensitivity` が `Private`（2）または `Confidential`（3）のメールは、
既定で取得対象から外す。設定で含める場合も、本文は読まず、件名と時刻だけにする。

## 7. 同一性とスレッド

### 7.1 同一性

優先順位は次のとおり。

1. `PR_INTERNET_MESSAGE_ID`。メッセージ固有で、移動しても変わらない。
2. `(StoreID, EntryID)`。InternetMessageID が取れない場合。
3. `(ConversationID, ReceivedTime, Subject)`。最後の手段。

`EntryID` は移動で変わるため、同一性の主キーにしない。
`StoreID` は `item.Parent.StoreID` から読む。取れないときだけ `item.StoreID` に戻す。
`InternetMessageID` は `PropertyAccessor` の `0x1035001F` から読む。
取れないときだけ `item.InternetMessageID` に戻す。
保存する ID は、`InternetMessageID` または `StoreID + EntryID` の SHA-1 の先頭16文字にする。
`InternetMessageID` の生値は保存しない。
開くときは最新の `EntryID` を使う。

### 7.2 スレッド

- `ConversationID` があれば、それでまとめる。
- なければ、正規化した件名と関係者でまとめる。
  - `Re:`, `RE:`, `Fwd:`, `FW:`, `AW:`, `件名:` を除去する。
  - 空白と全角半角を正規化する。
  - 同じ件名でも、関係者が大きく違う場合は別スレッドにする。
  - 30日以上離れたメッセージは別スレッドにする。

## 8. 差分のルール

差分は決定的なルールで計算する。AI はその後で注釈を付ける。

| 状態 | 判定 | 初期優先度 |
|---|---|---|
| 要返信 | 最後のメッセージが自分以外。自分が To/CC に入っている。自分からの返信がその後ない | 100 |
| 期限 | フラグの期限が今日以前。または件名・本文に「期限」「本日中」「まで」と日付がある | 90 |
| 返信待ち | 最後のメッセージが自分。相手の返信が N 日ない | 70 |
| 重要 | `Importance=2`、フラグあり、重要カテゴリ | 60 |
| 新着 | 前回の成功以降に始まったスレッド | 40 |
| 更新 | 既存スレッドに新しいメッセージ | 30 |
| FYI | 上記以外 | 10 |

- 優先度は、経過時間と未読で微調整する。
- 「要返信」は推定である。断定しない。画面では「要返信（推定）」と書く。
- 「期限」は本文の自然言語から取るため、誤検知がある。確信度を付ける。
- 期限は、最新メッセージの引用と署名を除いた本文からだけ拾う。
  引用した昔のメールや署名の日付を期限にしない。
- 日付の近くに「期限」「締切」「まで」「必着」「厳守」「中」があるものだけを期限にする。
  会議の日時や、本文中の何気ない日付は期限にしない。
- 「今日」「明日」「今週金曜」「月末」などの相対の日付は、ビルドした日ではなく、
  そのメッセージの送信日または受信日を基準にする。古いメールの「明日」が、毎朝「明日」に変わらないようにする。
- 年がない日付は、基準日にいちばん近い年で解釈する。
  基準日より180日を超えて古い日付と、400日を超えて先の日付は期限にしない。
- フラグの期限は `FlagDueBy` ではなく `IsMarkedAsTask` と `TaskDueDate` を使う。
  `IsMarkedAsTask` が偽なら期限なしとする。`TaskDueDate` が Null のときも期限なしとする。
  `1/1/4501` は Outlook の空の日付であり、期限として表示しない。
  `TaskCompletedDate` が入っているフラグは、完了済みとして期限にしない。
  `FlagDueBy` は Outlook の資料で非推奨とされている。
  この読み取りは Windows 実機で未確認である。
- AI が返した期限は、`due_basis` に引用した件名・本文の部分文字列を、
  メッセージの日付で再計算して一致するものだけを採用する。入力にない日付は捨てる。
- AI の期限とルールの期限が一致すれば1つにまとめる。食い違えばルールを使う。
  AI だけが期限を出し、検査を通った場合は、その期限を `TODAY` の順位に使い、
  画面に「AI 推定」と根拠を出す。
- 自分が To か CC かは、`Recipients` を走査し、自分の SMTP アドレスと照合する。
  取れない場合は、`To` の表示文字列に自分の名前が含まれるかで近似する。近似は「推定」と書く。

### 8.1 差分の単位

- スレッド単位で1件の `Diff` を作る。
- 新着メッセージがないスレッドは差分にしない。
- ただし、返信待ちの日数が閾値を超えた場合は、状態変化として差分にする。
- 既読、フラグ、カテゴリの変更は、状態変化として記録する。優先度は低い。

### 8.2 外部チケット番号の解析

メールの件名と本文から、外部チケット番号を拾う。
これは差分とは別の、決定的な処理である。

```text
\[?\s*(REDMINE-\d+|GITLAB-\d+|SUPPORT-[A-Za-z0-9_-]+)\s*\]?
\[#(\d+)\]
```

- 大文字小文字を無視する。
- 全角括弧と半角括弧を受ける。
- 件名を正規化するとき、外部チケット番号は除去しない。
  `Re:` や `Fwd:` は除去してよいが、`[REDMINE-12345]` は残す。
- 番号が見つかったら、そのメールを該当チケットに自動で紐づける。
- 番号が複数ある場合は、すべてに紐づける。
- 番号が見つからない場合は、スレッド、送信者、日付から候補を出す。自動紐づけはしない。
- 本文の先頭に `チケット: REDMINE-12345` の形式があれば、これも拾う。
- 裸の `#12345` は、`ticket_system` が `redmine` なら Redmine、`gitlab` なら GitLab とみなす。

解析結果は `mail_item.external_ticket_refs_json` に保存する。
外部チケット側の `work_item_link` には `reply` または `update` として記録する。
ローカル番号は発行しない。

## 9. AI 要約

この情報源の取得結果を、AI がどう要約するかは [../ai.md](../ai.md) を正本とする。
ここではメール固有の入力だけを決める。

- 対象は、差分の上位N件（既定15件）のスレッドだけ。新着メッセージがないスレッドは対象外。
- 機密区分が Private / Confidential のメールは対象外。
- 渡すのは、件名、関係者の名前、新着メッセージの時刻・送信者・抜粋（最大3件、各2,000文字）、スレッドの状態、前回の要約だけ。
- 添付、全文、他のスレッド、メールボックス全体、認証情報は渡さない。
- 出力は JSON とし、`what_changed`、`why_it_matters`、`next_action`、`deadline`、`confidence`、`tags`、`quotes` を受ける。検証と失敗時の扱いは [../ai.md](../ai.md) に従う。
- プロンプトの版を `prompt_version` に残す。プロンプト本文の正本は `src/situation_board/prompts/` に置く。

## 10. Outlook で開く

メールには安定した URL がない。
Outlook Classic の `EntryID` はプロファイル依存で、Web の URL とは違う。

**方式。**

1. 画面の「Outlook で開く」が `POST /api/open/mail` を呼ぶ。
2. サーバが `open_mail` プロセスを起動する。
3. `open_mail` が `Namespace.GetItemFromID(entry_id, store_id)` を取る。
4. `item.Display()` を呼ぶ。
5. 5秒で終わらなければタイムアウトし、画面にエラーを出す。

`EntryID` が古い場合は、`InternetMessageID` で再検索する。
再検索も失敗したら、「Outlook で見つかりません。件名をコピーして検索してください」と出す。
偽のリンクや、別のメールを開くことをしない。

### 10.1 返信の下書きを開く

最初のデモでは下書きを作らない。ここはデモ後の設計である。

返信の下書きは、アプリ内で表示するだけでは終わらない。
Outlook に下書きを作り、ユーザーが送信できる状態にする。

**方式。**

1. 画面の「Outlook の下書きを作成」が `POST /api/draft/open` を呼ぶ。
2. サーバが、外部チケット番号、元メール ID、件名、本文、宛先を検証する。番号がない下書きは作らない。
3. `open_draft` プロセスが `Namespace.GetItemFromID(entry_id, store_id)` で元メールを取る。
4. `item.Reply()` で返信の下書きを作る。`ReplyAll()` は使わない。既定は送信者だけ。
5. `draft.Subject` の先頭に `[REDMINE-12345]` または `[GITLAB-45]` を付ける。既にあれば付けない。
6. `draft.Body` の先頭に `チケット: REDMINE-12345` と次アクションを置く。
7. `draft.Display()` を呼ぶ。`Send()` は呼ばない。
8. 5秒で終わらなければタイムアウトし、本文をクリップボードに残す。

**宛先の扱い。**
`Reply()` は送信者だけを宛先にする。
関係者全員に返す場合は、ユーザーが Outlook で追加する。
アプリが `ReplyAll()` を勝手に選ばない。
社外の相手を巻き込む事故を防ぐためである。

**下書きの保存。**
`Display()` は下書きを開くだけで、送信済みにしない。
ユーザーが閉じた場合は、Outlook の下書きに残るか、破棄されるかを Outlook の設定に従う。
アプリは `Save()` を呼ばない。二重の下書きを作らないためである。

**失敗時。**
COM が失敗したら、件名と本文をアプリ内に残し、コピーできるようにする。
「Outlook で手動で返信を作成してください」と出す。
下書きの本文をログに残さない。

## 11. データとプライバシー

- 既定で保存するのはメタデータと短い抜粋だけ。
- 本文の全文は保存しない。
- 添付は保存しない。添付名も既定では保存しない。
- ログに件名、本文、宛先、添付名を残さない。
- 保持期間は既定90日。抜粋は14日。AI の要約は30日。
- 期間を過ぎたレコードは、取得のたびに削除する。
- DB は `%LOCALAPPDATA%\SituationBoard\data` に置く。OneDrive に置かない。

## 12. 失敗時の分類

| 症状 | 原因の候補 | 画面 | 対応 |
|---|---|---|---|
| `Outlook: 未起動` | Outlook が閉じている | 最後の `as of` | Outlook を起動して再取得 |
| `Outlook: 応答なし` | COM のハング、アドイン | 最後の `as of` | プロセスを殺し、再試行 |
| `Outlook: 許可が必要` | Object Model Guard | 許可の案内 | 利用者が許可し、再取得 |
| `Outlook: プロファイル不一致` | 別プロファイル、OST 再構築 | 最後の `as of` | Outlook を確認 |
| `Outlook: 権限なし` | 共有メールボックス | 対象外の表示 | 設定から外す |
| `Outlook: 項目なし` | 移動、削除、EntryID の変更 | 件名のコピー案内 | 再取得 |

エラーコードは記録する。本文は記録しない。

取得に失敗したときは、前回の `mail-cache.json` を `as of` 付きで出す。
キャッシュが無いときは 0 件のまま `NO-GO` とし、demo fixture は出さない。
fixture を出すのは `mode=dummy` か `--dummy` のときだけである。

`com_timeout` の制限時間は `sources.outlook.timeout_seconds`（既定120秒）で決める。
ワーカーは `progress.jsonl` に段階、フォルダ、走査件数、経過ミリ秒を残す。
時間切れのときは、その最後の記録を `collect_error` に残す。
Outlook のコレクションは、全件を `Sort` してから `Restrict` しない。
期間で絞ってから並べる。全件の並べ替えは、大きいメールボックスで時間切れの原因になる。

## 13. テスト

### 13.1 自動テスト（実データなし）

- 件名の正規化。外部チケット番号が残ること。
- 外部チケット番号の解析。`REDMINE-12345`、`GITLAB-45`、`#12345`、全角括弧、複数番号、本文だけの番号。
- スレッドのまとめ方。
- 差分のルール（要返信、返信待ち、期限、重要、新着、更新）。
- 優先度の計算。
- AI 出力のバリデーションとフォールバック。
- 下書きの件名に外部チケット番号が入ること。二重に付かないこと。
- `data.json` のスキーマ。
- 描画のエスケープ（件名に `<script>` を入れても実行されない）。

### 13.2 実機テスト（Windows）

1. Outlook を起動し、受信トレイの直近10件を取る。件名、時刻、送信者が合っている。
2. 送信済みの直近10件を取る。
3. 1件の本文を読み、引用と署名が過度に混ざらないことを確認する。
4. 「Outlook で開く」で、正しいメールが開く。
5. 「Outlook の下書きを作成」で、返信の下書きが開く。送信されないこと。
6. 下書きの件名に外部チケット番号が入り、二重に付かないこと。
7. Outlook を閉じた状態で取得し、エラー表示と最後のスナップショットを確認する。
8. Object Model Guard が出るか確認し、出たら表示内容を記録する。
9. 5回連続で取得し、所要時間と例外を記録する。
10. 500件の受信トレイで、30秒以内にメタデータ取得が終わるか確認する。

### 13.3 合格の目安

- 取得の成功率が5回中5回。
- 1回の取得が `sources.outlook.timeout_seconds`（既定120秒）以内。
- 要返信の取りこぼしが、1日1件以下。
- 「Outlook で開く」の成功率が10回中10回。
- 本文の抜粋に、引用や署名が半分以上残らない。

## 14. 実装の擬似コード

```python
import pythoncom
import win32com.client

def crawl_inbox(cutoff, limit=500):
    pythoncom.CoInitialize()
    try:
        app = win32com.client.Dispatch("Outlook.Application")
        ns = app.GetNamespace("MAPI")
        folder = ns.GetDefaultFolder(6)  # Inbox
        items = folder.Items
        items.Sort("[ReceivedTime]", True)
        item = items.GetFirst()
        count = 0
        while item and count < limit:
            received = item.ReceivedTime
            if received and received.replace(tzinfo=None) < cutoff:
                break
            if item.Class == 43:  # olMail
                yield read_metadata(item)
            item = items.GetNext()
            count += 1
    finally:
        pythoncom.CoUninitialize()
```

`read_metadata` は、本文を読まずにメタデータだけを返す。
本文は、差分の対象になったスレッドだけ、別の関数で読む。

## 15. 未決事項

- `outlook_mcp` のどの関数を再利用するか。公開 API の範囲を確認する。
- `Body` の読み取りで Guard が出るか。出た場合の運用。
- 複数アカウントと共有メールボックスを対象にするか。
- 「要返信」の判定を、どこまで推定で許容するか。
- 期限の自然言語抽出を、MVP に入れるか。フラグの期限だけにするか。
- AI に渡す抜粋の長さと、保持期間。
- 外部チケット番号の件名規約を、社外の相手にも適用するか。
- `Reply()` の既定を送信者だけにしてよいか。関係者全員が必要な場面の見分け方。
- Outlook の下書き作成で、Object Model Guard が出るか。
- 下書きを `Display()` だけにするか、`Save()` して下書きフォルダに残すか。
