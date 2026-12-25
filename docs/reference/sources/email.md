---
status: active
type: reference
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# メール情報源

## 1. なぜメールを最初にするか

エアギャップ先の Office には Copilot がない。メールは仕事の変化が最初に現れる場所である。
受信、送信、返信待ち、期限、重要の変化をスレッド単位で整理できれば、
Outlook を開く前にその日の対応順を決められる。
本文が機密であること、安定した URL がないこと、スレッドと引用の切り分けが難しいこと、
COM がハングすることがあることを先に解く。
ここが安定すれば、Redmine、GitLab、別の業務アプリは同じ枠組みに足すだけになる。

## 2. 取得方式

取得は `outlook_mcp` 0.1.1 と `pywin32` を直接使う。MCP は AI がその場で調べる入口に残し、
取得経路には使わない。公開の読み取り関数を優先し、合わない場合だけ `connectors/outlook_com.py` に
COM の呼び出しを切り出し、出典とライセンスを明記する。版は 0.1.1 に固定する。
理由と見直し条件は ADR-0003 にある。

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
| 仕分け先のサブフォルダ | `all` のとき有効 | 既定メールボックスのルートから再帰的に読む |
| アーカイブ | `all` のとき有効 | 既定メールボックス配下だけ |
| 共有メールボックス | 未確認 | 権限がある場合だけ。`all` でも自動では広げない |
| パブリックフォルダ | 無効 | 対象外 |

フォルダ名は日本語表示で変わる。
`送信済みアイテム` のような名前を決め打ちせず、既定フォルダの定数を使う。

読んだフォルダの実際の名前とパス（`Name`、`FolderPath`）は、メッセージごとに
`folder_name`、`folder_path` として保持する。`folder` の役割（`inbox` / `sent`）は
取得の互換のために残す。フォルダ名とパスは表示用のメタデータであり、ログには残さない。

読むフォルダは `sources.outlook.folders` の役割で指定する。
受け付けるのは `inbox`、`sent`、`all` である。
セットアップと更新は `sources.outlook.folders` に `["all"]` を書く。
設定が無いときのフォールバックは `inbox` と `sent` を読む。
`all` は既定メールボックスのルートから、サブフォルダを再帰的に読む。
仕分けルールで返信をサブフォルダへ移している場合も、`all` で読む。
`all` と `inbox` を同時に指定しても、同じフォルダは一度だけ読む。
未対応の役割は読まず、監査の `scope.unsupported` に数える。
共有メールボックスとパブリックフォルダは、`all` でも自動では広げない。
`all` 以外では、これまでどおりサブフォルダを自動で広げない。

設定画面の「取得するフォルダ」で、フォルダを単位に選べる。
選んだパスは `sources.outlook.folder_paths` に保存し、空なら `folders` の役割どおりに読む。
初回は `sources.outlook.folder_setup_done` が `false` のため、起動後に設定画面を開く。
設定を保存すると `true` になる。

`all` は全フォルダを一度に読まない。
受信トレイと送信済みを先に読み、残りは次の回へ送る。
1回の取得は `collect_budget_seconds`（既定80秒）で区切り、1フォルダは
`folder_time_budget_seconds`（既定20秒）で区切る。
時間切れのフォルダは `cap_reason=time` として監査に残し、次の位置から再開する。
再開位置は `data/outlook-collect-cursor.json` に件数と位置だけを保存する。
削除済み、迷惑メール、同期の問題、RSS、下書きなどの既定フォルダは
`skip_system_folders`（既定 `true`）で飛ばす。
仕分け先のサブフォルダは飛ばさない。

送信済みから仕分けで移したメールは、フォルダの役割が `sent` でなくなる。
そのため、送信者アドレスが `identity.me_emails` と一致するとき、
または送信者名が `identity.me_names` と一致するときは、自分の送信として扱う。
どちらも一致しないときは、フォルダの役割が `sent` なら自分の送信として扱う。

### 4.1 抽出の監査

取得のたびに、フォルダごとの件数を監査として返す。省略を見えなくしない。

| 項目 | 意味 |
|---|---|
| `window_days` | このフォルダを読んだ日数。受信、送信、その他で決める |
| `max_items` | このフォルダで採用する件数の上限。受信、送信、その他で決める |
| `max_scanned` | このフォルダで走査する件数の上限。メール以外と除外も数える |
| `total` | `Restrict` の前の `folder.Items.Count`。取れなければ `null` |
| `restricted` | `Restrict` の後の件数。取れなければ `null` |
| `window_out` | `total - restricted`。両方が取れたときだけ数 |
| `scanned` | 走査した件数。メール以外と除外を含む。`max_scanned` で止まる |
| `kept` | このフォルダで採用した件数。メール以外と除外は数えない |
| `cap_hit` | 上限で止まり、まだ次の項目が残っているか。ちょうど上限の件数で終わったときは `false` |
| `cap_reason` | 止まった理由。`kept`、`scan`、`time`、`none` のどれか |
| `non_mail` | `Class` が 43 以外だった件数 |
| `sensitivity` | `exclude_sensitivity` で外した件数 |
| `item_error` | 1件の読み取りで例外になった件数 |
| `missing_entry_id` | 採用したが `EntryID` が空だった件数 |
| `missing_conversation_id` | 採用したが `ConversationID` が空だった件数 |
| `missing_body` | 採用したが本文の抜粋が空だった件数。本文の抽出が無効（`body_excerpt_chars` が 0）のときは `null` |
| `duplicates` | 同じメッセージ ID をこのフォルダで二度見た件数。2件目は足さない |
| `sort_skipped` | `Sort` を省いたか。件数が多い、または `Sort` に失敗したとき |
| `time_capped` | 1フォルダの時間上限で止めたか |
| `elapsed_ms` | このフォルダの処理時間（ミリ秒） |

本文が空なのは、機密区分で本文を読まないときもある。
その場合も `missing_body` に数え、0 と偽らない。
本文の抽出が無効なときは、すべてのメールが空になるので `missing_body` を `null` にする。

`totals` は、どれか1つのフォルダで取れなかった数があれば、その項目を `null` にする。
知らない数を 0 で埋めない。`cap_hit` だけは、どれかのフォルダで `true` なら `true` にする。

監査の `scope` は、宣言した役割 `declared`、実際に読んだ役割 `read`、読まなかった役割
`unsupported` を持つ。`window_days_by_role` は、読んだ役割ごとの日数を持つ。
`collect` は、今回の開始位置 `offset`、次回の開始位置 `next_offset`、
全体のフォルダ数 `total_folders`、処理した数 `processed`、次回へ送った数 `deferred`、
途中で終わったか `partial` を持つ。
監査は `view.json` の `sources` の `mail` に載せ、診断ログには `path_hash` と件数だけを残す。設計は ADR-0119、ADR-0123、ADR-0148 にある。

## 5. 取得の流れ

1. `Outlook.Application` を Dispatch する。
2. `GetNamespace("MAPI")` を取る。
3. `sources.outlook.folders` の役割のうち、`inbox`、`sent`、`all` を取る。
   `all` のときは既定メールボックスのルートからサブフォルダを再帰的に取る。
   同じ EntryID のフォルダは一度だけ読む。受信トレイと送信済みを先に並べる。
4. 受信と送信で別々の日数を使い、それぞれの cutoff を決める。
5. 前回の再開位置から読み、1回の時間上限で区切る。
6. `Items.Restrict` で cutoff まで絞り、`Items.Sort("[ReceivedTime]", True)` で
   新しい順に並べる。件数が多いフォルダは `Sort` を省く。
7. `GetFirst` / `GetNext` で cutoff まで読む。フォルダの時間上限で止める。
8. メール以外（会議招待、配信レポート）は `Class` で分ける。
9. メタデータを読む。本文はまだ読まない。
10. 変更があったスレッドだけ、後で本文の抜粋を読む。
11. フォルダごとの監査（件数、除外、重複、取得できなかった項目）をまとめる。
12. SQLite に upsert する。

**日付フィルタの注意。**
`Restrict` の日付書式はロケールに依存する。
まず受信日時または送信日時だけで絞る。これで失敗したときだけ
`LastModificationTime` も含める。大きいフォルダで OR を使うと索引が効かず、
時間切れになるためである。

**取得の日数。**
受信は `sources.outlook.overlap_days`（既定7日）を使う。
送信は `sources.outlook.sent_overlap_days`（既定0は自動）を使う。
自動のときは、受信の日数、`app.display_days`、`ai.organize_days` のうち最も長い日数にする。
送信の日数は、`sources.outlook.cache_days` を30日で頭打ちにした日数を超えない。理由は ADR-0123 にある。
**上限。**
受信は `sources.outlook.inbox_max_items`、送信は `sources.outlook.sent_max_items` で決める。
未設定なら `sources.outlook.max_items_per_folder`（既定500件）を使う。
`kept` の上限は、メール以外と機密区分で外した項目を数えない。
走査は `sources.outlook.max_scanned_per_folder` で止める。0は自動で、`kept` の上限の2倍にする。
超えたら、次回に持ち越す。取りこぼしを防ぐため、cutoff は前回の成功時刻から設定日数だけ戻す。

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
| `task_flag` | `IsMarkedAsTask`、`TaskCompletedDate`、`FlagStatus` | フラグあり、なし、完了、取得不能を区別する |
| `due_hint` | `TaskDueDate` | フラグがある場合の期限。期限なしと未設定は `task_flag` で区別する |
| `Name` | `folder.Name` | フォルダの表示名。`folder_name` に保持 |
| `FolderPath` | `folder.FolderPath` | フォルダのパス。`folder_path` に保持。ログはハッシュだけ |
| `Attachments.Count` | `item.Attachments.Count` | 添付の有無。名前は保存しない |
| `Size` | `item.Size` | 目安 |

`TaskDueDate` へ書き込むときは、`YYYY-MM-DD` の日付を UTC のラベルを付けた datetime にして渡す。
ラベルのない現地時刻の datetime を渡すと、pywin32 が UTC に変換し、Outlook がその時刻を現地の壁時計として保存するため、日本時間では前日になる。
読み取りは `TaskDueDate` の年月日をそのまま使い、ラベル付きの値でも日付をずらさない。

`SenderEmailAddress` は Exchange の DN になることがある。
送信者も `Sender` から SMTP を優先して取る。`Sender.GetExchangeUser().PrimarySmtpAddress` が取れなければ、
`SenderEmailAddress` を表示用の値として扱い、厳密な照合には使わない。

宛先は `item.To` / `item.CC` ではなく `item.Recipients` を走査し、`Recipient.Type` が `1` なら To、`2` と `3` は CC にする。
SMTP は `0x39FE001F`、`GetExchangeUser().PrimarySmtpAddress`、`Address`、`Name` の順で取る。
`Name <smtp>` の形で保持し、チーム判定では SMTP と表示名の両方を使う。`Recipients` が取れないときだけ `item.To` / `item.CC` に戻す。

### 6.2 本文

本文は、変更があったスレッドの上位N件だけ読む。

- `item.Body`（プレーンテキスト）を使う。`HTMLBody` は使わない。
- `item.Body` はメッセージ本文である。返信の引用に現れる `From:` などの見出しも、
  Outlook が本文へ入れた文字列として `Body` に含まれる。
  転送ヘッダ `PR_TRANSPORT_MESSAGE_HEADERS` とは別に扱う。
- `Subject` は本文ではない。回答本文の切り出しに使わない。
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

表示用キャッシュの併合では、同一性のキーから候補を引く。
旧データにインターネット ID がなく、新着側で取得できたときだけ、
時刻、件名、送信者の一致でも置き換える。照合用の索引は保存しない。
同じフォルダの同じ ID を再度検出したら、本文と宛先を読む前に重複を数える。

### 7.2 スレッド

まとめる順は、手動の指定、`In-Reply-To`、`References`、`ConversationID`、
返信の印がある `ConversationTopic`、返信の印がある正規化件名、メッセージ ID である。
`ConversationID` があれば同じ ID を1つにする。ない場合は、生の件名が返信の印（`Re:`、`Re[2]:`、`返信:` など）を持つときだけ、`ConversationTopic` か正規化件名で既存に付ける。
付けるときは、自分以外の参加者の重なり、相手の一致、14日以内（設定可）の時間、向き、StoreID、チケット番号、`List-Id` の一致を検査する。片方にチケット番号がないときは、ほかの検査で決める。
`ConversationTopic` がないときは、接頭辞とチケット表記を除いた正規化件名で同じ検査をする。件名も話題もないメールはメッセージ ID ごとに分ける。
`ConversationID` が異なる場合は、同じ `ConversationTopic` と返信の印か2通以上があり、上の検査を通るときだけまとめる。返信の印がないメール、転送だけのメール、自動返信は、返信ヘッダがない限り件名でまとめない。日付がないメールは、返信ヘッダがあっても時間を確認できないため別スレッドにする。
件名が同じでも、相手が違う場合、転送で宛先が変わった場合、14日を超えて離れた場合は別スレッドにする。
スレッド ID は、`ConversationID` と正規化件名は従来と同じハッシュ、`ConversationTopic` は `topic:`、返信ヘッダでつないだスレッドは `reference:` を付けたハッシュにする。生の件名と話題は ID に入れない。
`In-Reply-To`、`References`、`ConversationIndex`、`List-Id` の取得と統合への利用は 7.3 と上の順序に従う。取得はコード上で実装済みで、Windows 実機のタグ確認は未確認である。手動の分割・統合は #77 で扱う。

### 7.3 返信ヘッダ

`In-Reply-To`、`References`、`ConversationIndex` は `PropertyAccessor`、`List-Id`、`Auto-Submitted`、`Precedence` は転送ヘッダ `0x007D001F` から読む。取れない項目があっても取得は止めない。タグの仕様は Microsoft Learn で確認済みである。Windows 実機での読み取り結果は未確認である。
`In-Reply-To` と `References` は山括弧を外し、`InternetMessageID` と同じ SHA-1 の先頭16文字にする。山括弧の有無はハッシュの前にならす。`References` は RFC の古い順を反転し、新しい順に最大20件を保存する。
`ConversationIndex` と `List-Id` もハッシュだけを保存する。`Auto-Submitted` は `no` 以外を真、`Precedence` は `bulk`、`list`、`junk` を一括配信とする。転送ヘッダの名前とコロンは ASCII だけを区切りにする。
`Fwd:`、`FW:`、`転送:` で始まる件名は転送として記録する。転送の判定は件名だけの推定である。生のヘッダは保存もログも画面も出さない。

### 7.4 チケット通知の役割

チケット管理ツールの通知は、依頼の語を含んでいても自分宛の依頼とは限らない。
ワーカーは通知の出所と自分の役割を、次のヘッダから列挙値だけで決める。

- Redmine は `X-Redmine-Issue-Assignee` と `X-Redmine-Sender` を読む。
  送信者が自分なら `own`、担当が自分なら `me`、担当が他人なら `other` にする。
  フォーラム投稿の通知は担当者ヘッダを持たず、`X-Redmine-Topic-Id` と `X-Redmine-Sender` を持つ。
  プロジェクトのメール通知を受けるメンバーと、トピック・掲示板のウォッチャーに届く。
  送信者が自分なら `own`、他人なら `other` とし、理由を `forum_posted` にする。
- GitLab は `X-GitLab-NotificationReason` を読む。
  `assigned`、`review_requested`、`mentioned` は `me`、`subscribed` は `other`、`own_activity` は `own` にする。
- GitHub は `List-Id` と `Cc` の `<理由>@noreply.github.com` を読む。
  `assign`、`review_requested`、`mention`、`team_mention` は `me`、`manual` と `subscribed` は `other`、`push` と `ci_activity` は `own` にする。

照合には `identity.tracker_accounts` のユーザー名を使う。
Redmine の URL と API キーが設定されていれば、起動時に `/users/current.json` から取得して保存する。
取得できないときは `identity.me_emails` の `@` より前を候補として使う。
どちらもないときは担当を決められないため、役割を `unknown` にする。
保存するのは `notice_source`、`notice_role`、`notice_reason` の列挙値だけで、ログイン、担当者名、生のヘッダは保存もログも画面も出さない。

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
- フラグの期限は `IsMarkedAsTask` と `TaskDueDate` を使う。`IsMarkedAsTask` が偽か `TaskDueDate` が Null なら期限なしとする。
  `1/1/4501` は Outlook の空の日付であり、`TaskCompletedDate` が入っているフラグは完了済みとして期限にしない。`FlagDueBy` は非推奨である。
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
- 番号ごとに [対象を照合する](redmine-gitlab.md)。明示番号からプロジェクトと課題が確定したものだけを自動で結ぶ。
- GitLab の表示番号だけではプロジェクトを特定できない。本人が候補から選ぶ。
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

1. 画面の「Outlook で開く」が `POST /api/open-mail` を呼ぶ。
2. サーバが `open_mail` プロセスを起動する。
3. `open_mail` が `Namespace.GetItemFromID(entry_id, store_id)` を取り、失敗したら
   `GetItemFromID(entry_id)` で1回だけ再試行する。
4. `item.Display()` を呼ぶ。
5. 20 秒で終わらなければタイムアウトし、理由コード付きの短文を画面に出す。

失敗の理由コードは `docs/reference/log-schema.md` の `open_mail` に従う。
`item_not_found` のときは、削除と移動を区別せず「削除または移動された可能性」と書く。

`EntryID` が古い場合は、`InternetMessageID` で再検索する。
再検索も失敗したら、「Outlook で見つかりません。件名をコピーして検索してください」と出す。
偽のリンクや、別のメールを開くことをしない。

### 10.1 返信の下書きを開く

最初のデモでは下書きを作らない。ここはデモ後の設計である。

画面の「Outlook の下書きを作成」が `POST /api/draft/open` を呼び、サーバが外部チケット番号、
元メール ID、件名、本文、宛先を検証する。番号がない下書きは作らない。
`open_draft` が元メールを `GetItemFromID` で取り、`Reply()` で下書きを作る。
`ReplyAll()` は使わず、既定は送信者だけにする。件名の先頭に `[REDMINE-12345]` などを付け、
本文の先頭に `チケット: ...` と次アクションを置き、`Display()` を呼ぶ。`Send()` は呼ばない。
5秒で終わらなければタイムアウトし、本文をクリップボードに残す。
`Display()` は下書きを開くだけで送信済みにせず、アプリは `Save()` も呼ばない。
COM が失敗したら、件名と本文をアプリ内に残してコピーできるようにし、
「Outlook で手動で返信を作成してください」と出す。下書きの本文をログに残さない。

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
全フォルダ取得は `collect_budget_seconds` と `folder_time_budget_seconds` で先に区切る。
Outlook のコレクションは、全件を `Sort` してから `Restrict` しない。
期間で絞ってから並べる。全件の並べ替えは、大きいメールボックスで時間切れの原因になる。
期間で絞った後も件数が多いフォルダは `Sort` を省く。

## 12.1 検索用の保管

表示窓の外のメールは、`data/mail-archive.sqlite3` に別に保管する。
保管は表示用の取得とは別のスレッドで、少しずつ進める。
表示用のメールと予定を両方 Outlook から読むときは、2つの取得の間に
保管ワーカーを起動しない。実行中の保管は中断しない。

| 項目 | 意味 |
|---|---|
| `archive_message` | メッセージ ID を主キーにした本文とヘッダ |
| `archive_fts` | 件名、本文、送信者、宛先、フォルダの FTS5（3文字以上の語は trigram） |
| `archive_fts_short` | 3文字未満の語、項目指定、除外語を調べる1文字トークンの補助索引 |
| `archive_cursor` | フォルダ位置とフォルダ内の位置 |

- 件数の上限は置かない。
- 1回の処理は `sources.outlook.archive_budget_seconds`（既定80秒）で区切る。
- フォルダ位置とフォルダ内の位置を保存し、次回はその位置から読む。
- 50件ごとに DB へ書く。同じ ID は上書きする。
- アーカイブ、削除済み、迷惑メール、同期の問題、RSS、下書きは除く。
- 本文は最大50,000文字。ログには件数と時間だけを残す。
- 検索結果の種類は `mail_archive`。表示用の枠には混ぜない。
- 検索では、索引の一致を先に、保管の一致を後に続ける。索引の一致に出たメッセージは保管側から除き、総件数と表示件数を合わせる。
- ページは `limit` と `offset` で、索引と保管を合わせた並びに対して切り出す。
- 保管メールは Outlook を読み取り専用で開く。アプリ内の全文表示は未実装。
- 補助索引は、サーバの起動後にバックグラウンドで1回だけ作る。作成中は検索を待たせず、補助索引がまだ無い検索は `LIKE` で応答する。以後は書き込みと削除に合わせて更新する。

## 13. テスト

自動テストは、件名の正規化、外部チケット番号の解析、スレッドのまとめ方、差分のルール、
優先度、AI 出力の検証とフォールバック、下書きの件名の番号、`data.json` のスキーマ、
描画のエスケープを確認する。実データは使わない。

実機では、受信トレイと送信済みの直近10件、本文の引用と署名、`Outlook で開く`、
下書きの作成と番号、Outlook を閉じたときのエラーと最後のスナップショット、
Object Model Guard、5回連続の取得、500件で30秒以内のメタデータ取得を確認する。

合格の目安は、取得の成功率5回中5回、1回の取得が既定120秒以内、
要返信の取りこぼしが1日1件以下、`Outlook で開く` が10回中10回、
本文の抜粋に引用や署名が半分以上残らないことである。

## 15. 未決事項

- `outlook_mcp` のどの関数を再利用するか。公開 API の範囲を確認する。
- `Body` の読み取りで Guard が出るか。出た場合の運用。
- 複数アカウントと共有メールボックスを対象にするか。
- 「要返信」の判定を、どこまで推定で許容するか。
- 期限の自然言語抽出を、MVP に入れるか。フラグの期限だけにするか。
- AI に渡す抜粋の長さと、保持期間。
- 外部チケット番号の件名規約を、社外の相手にも適用するか。
- `Reply()` の既定を送信者だけにしてよいか。関係者全員が必要な場面の見分け方。
- Outlook の下書き作成で、Object Model Guard が出るか。下書きを `Display()` だけにするか、`Save()` して下書きフォルダに残すか。

## 個人のフラグ

Outlook ワーカーの `read_task_flag` は対象の確認だけを行う。
`set_task_flag` は両方の識別子と前回の確認値、本人が選んだ印と日付を受け取る。
期待値と違えば変更しない。保存後にも再取得し、値を照合する。結果不明なら再確認する。
Outlook 停止、無応答、アクセス拒否は別の理由で返す。アクセス確認画面の表示自体は推測しない。
