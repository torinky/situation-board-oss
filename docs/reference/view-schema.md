---
status: active
type: reference
owner: torinky
updated: 2026-12-24
applies_to: v0.1.91
supersedes: []
superseded_by: null
---

# 画面の契約（schema_version 20）

この契約は、1枚の画面が読む表示用データの形を決める。
v0.1 の実装が書き、画面が読む `view.json` の正本である。
計器の帯の内訳（相手別、経過日数別）は、画面が `threads` から数える。契約に集計の項目を足さない。
相手の種別と要約の種類は、画面では日本語とアイコンで出す。略語は使わない。

## 1. 共通の規則

- 形式は JSON。文字コードは UTF-8。
- 時刻は、タイムゾーン付きの ISO 8601（例 `2026-11-11T09:10:00+09:00`）。日付だけの項目は `YYYY-MM-DD`。
- **取れない値は `null`。** 画面は `—` を出す。空文字にしない。
- **判断できない値は、文字列 `"unknown"`。** 画面は `不明` を出す。`category` と `counterpart` だけが持つ。
- **0 は数の 0。** 画面は `0` を出す。`null` と区別する。
- 配列の順序が、画面の表示順である。画面は並べ替えない。順位は、データを作る側が決定的に決める。
- この契約にない項目を足さない。画面は知らない項目を無視し、必須項目が欠けても `—` を出して落ちない。

## 2. 最上位

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `schema_version` | 数 | 必須 | `20` |
| `generated_at` | 時刻 | 必須 | このデータを作った時刻 |
| `as_of` | 時刻または `null` | 必須 | メールの取得に最後に成功した時刻。無ければ `null`。画面の上部に `as of` として出す |
| `period` | オブジェクト | 必須 | `start` と `end`。対象期間。どちらも時刻または `null` |
| `scope` | オブジェクト | 必須 | 表示範囲。2.1章 |
| `sources` | 配列 | 必須 | 3章 |
| `brief` | オブジェクト | 必須 | 4章 |
| `weekly` | オブジェクト | 必須 | 4章と同じ形。週間要約 |
| `range_summaries` | オブジェクト | 必須 | 日数ごとの `brief` と `weekly`。2.2章 |
| `counts` | オブジェクト | 必須 | 5章。非表示を除く |
| `categories` | 配列 | 必須 | 5.1章。分類の定義。既定の4つを必ず含む |
| `threads` | 配列 | 必須 | 6章。0件でもよい |
| `cases` | 配列 | 必須 | 6.1章。進行中の案件だけ |
| `actions` | 配列 | 必須 | 6.2章。今日の3手 |
| `report_lines` | 配列 | 必須 | 6.3章。週報の3行 |
| `hidden` | オブジェクト | 必須 | 6.4章。非表示にした案件と送信者指定のスレッド |
| `splits` | 配列 | 必須 | 7章。0件でもよい |
| `schedule` | オブジェクト | 必須 | 8章。今日の予定と空き時間 |
| `effort_models` | 配列 | 必須 | 6.5章。工数の型。0件でもよい |
| `default_effort_model` | 文字列または `null` | 必須 | 6.5章。既定の型の id |
| `meta` | オブジェクト | 必須 | 9章 |

検索の再利用には任意の `search_revision` と `archive_revision` を使う。
前者は表示範囲を絞る前の検索対象のハッシュ、後者は検索用保管庫の内容の版である。
サーバーは `search_revision` に課題の検索対象と可視範囲を含める。
`base_search_revision` と `issue_search_revision` で課題以外と課題だけの変更を区別する。
取得確認の時刻だけが変わっても検索し直さない。

### 2.1 `scope`

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `days` | 数 | 必須 | `1`、`3`、`7`、`14`、`30` |
| `label` | 文字列 | 必須 | `今日`、`3日`、`7日`、`14日`、`30日` |
| `start` | 時刻 | 必須 | 表示初日の0時。取得基準日を含む暦日で計算する |
| `end` | 時刻 | 必須 | 対象の終了。`as_of` と同じ |
| `options` | 数の配列 | 必須 | `[1, 3, 7, 14, 30]` |
| `summaries_days` | 数 | 必須 | 週次要約の対象日数。AI の週次要約を保持するときは一覧の日数と区別する |

### 2.2 `range_summaries`

キーは日数の文字列（`"1"`、`"3"`、`"7"`、`"14"`、`"30"`）。
値は `{ "brief": {...}, "weekly": {...} }` で、どちらも4章と同じ形である。
`brief` は日次、`weekly` は週次として読む。1日は `brief`、7日は `weekly` を優先する。

## 3. `sources`（状態行）

要素の順序は `mail`、`ai`、`embed`、`ticket` に固定する。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `name` | 文字列 | 必須 | `mail`、`ai`、`embed`、`ticket` |
| `status` | 文字列 | 必須 | `go`、`nogo`、`na` |
| `as_of` | 時刻または `null` | 必須 | 最後に成功した時刻 |
| `error_code` | 文字列または `null` | 必須 | 失敗の種類。本文や URL を入れない |
| `audit` | オブジェクトまたは `null` | 任意 | 抽出の監査。`mail` だけが持ち、他は持たない。無ければ `null` |

`audit` は、役割の許可リストのうち受信トレイと送信済みから何を読み、何を落としたかを件数で示す。フォルダ名とパスは表示用のメタデータであり、ログには `path_hash` だけを残す。

`folders[]` は `role`、`name`、`path`、`path_hash`、`window_days`、`max_items`、`max_scanned`、
`total`、`restricted`、`window_out`、`scanned`、`kept`、`cap_hit`、`cap_reason`、`non_mail`、
`sensitivity`、`item_error`、`missing_entry_id`、`missing_conversation_id`、`missing_body`、
`duplicates`、`sort_skipped` を持つ。`totals` は件数の項目を合計し、日数と上限は持たない。
監査の直下は `scope` と `window_days_by_role` を持つ。`scope` は `declared`、`read`、`unsupported` の役割一覧で、`window_days_by_role` は読んだ役割ごとの日数である。

- `total` と `restricted` は取れなければ `null`。`window_out` は両方が取れたときだけ数になる。
  `scanned` は `Class` 違いや除外を含む走査件数で、上限で止まり次が残るときだけ `cap_hit` が `true`。
  `cap_reason` は止まった理由で、`kept`、`scan`、`none` のどれか。
- `window_days`、`max_items`、`max_scanned`、`cap_reason`、`scope`、`window_days_by_role` は
  追加の任意項目である。古い `view.json` に無くても読める。この追加では `schema_version` を上げない。
- `missing_body` は本文の抽出が有効なときだけ数え、`body_excerpt_chars` が 0 なら `null`。
  取れなかった項目は 0 と区別し、`totals` は1つでも `null` なら `null` にする（`cap_hit` だけ OR）。
- 監査の数は取得の診断にだけ使い、画面の判定には使わない。

- `go` は `[GO]`、`nogo` は `[NO-GO]`、`na` は `[—]` と出す。`ticket` は MVP では取得せず常に `na`。
- `mail` が `nogo` のとき、前回の実メールがあれば画面は全体に「前回の内容」と出し、
  最上位の `as_of` を注意色で出す。前回が無ければ 0 件のまま「メールを取得できませんでした」と出し、
  `as_of` は `null` にする。demo fixture は出さない。

`error_code` に使う値は次のとおり。
`outlook_not_running`、`com_timeout`、`object_model_guard`、`unreachable`、`timeout`、`auth`、`bad_response`。

## 4. `brief`（BRIEF 区画）

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `status` | 文字列 | 必須 | `ok`（AI の要約）、`fallback`（AI を使わない要約）、`stale`（前回の要約） |
| `headline` | 文字列または `null` | 必須 | 見出し1行。40文字以内 |
| `overview` | オブジェクト | 必須 | セクションごとの1文要約。下の表 |
| `activity` | 配列 | 必須 | 自分が送った・決めた・進めたこと。0〜5個 |
| `report` | 配列 | 必須 | 上長に共有できる1文。0〜3個 |
| `insights` | 配列 | 必須 | 偏り、停滞、見落としの気づき。0〜4個 |
| `work` | オブジェクト | 必須 | やった・受けた・進行中・詰まりの4状態。下の表 |
| `bullets` | 配列 | 必須 | 下の表。0〜7個 |
| `unknowns` | 文字列の配列 | 必須 | AI が判断できなかったこと。0件でもよい |
| `notice` | 文字列または `null` | 必須 | 区画の上に出す理由。様式はヘッダに出し、ここには理由だけを出す。例 `AI: unavailable` |

`overview` の要素。各値は1文、120文字以内で、入力にない事実を足さない。判断できないときは `null`。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `activity` | 文字列または `null` | 必須 | 自分の動きの要約 |
| `report` | 文字列または `null` | 必須 | 上長に先に伝える1文 |
| `insights` | 文字列または `null` | 必須 | 最も重要な気づき1文 |
| `work` | オブジェクト | 必須 | `done`、`received`、`doing`、`blocked` の各1文。値は文字列または `null` |

`activity`、`report`、`insights` の要素。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `text` | 文字列 | 必須 | 1文。180文字以内 |
| `thread_id` | 文字列または `null` | 必須 | 根拠のスレッド。`threads` にある `id` |
| `evidence` | 文字列または `null` | 必須 | そのスレッドの `excerpt` の部分文字列 |
| `confidence` | 文字列または `null` | 必須 | `high`、`mid`、`low` |
| `importance` | 文字列 | 必須 | `high`、`mid`、`low`。下の重要度の条件で付ける |

- `report` は複数のスレッドをまとめてよい。そのとき `thread_id` と `evidence` は `null` にする。
- 要素の順序が表示順である。重要度の高いものを先に置く。
- 画面は `overview` を1文で出し、詳細の配列は最初に2件だけ出す。
  残りは「もっと見る（残り N 件）」で開き、「閉じる」で戻す。
- WEEK は `activity` を画面に出さない。`work` の4状態と重なるためである。
- WEEK の `report` と `insights` は節ごとに扱う。要旨と詳細がともに空なら、その節だけを省く。
  片方だけあれば表示し、ほかの節やパネルの描画を続ける。
- `weekly` も同じ形を使う。`bullets` は0〜8個。

`work` の4状態。各配列は0〜5個で、要素は上の注記と同じ形である。

| キー | 内容 |
|---|---|
| `done` | 今週やったこと。送信済み、完了が確認できるもの |
| `received` | 受けた依頼、質問、共有 |
| `doing` | 返信、判断、作業の途中にあるもの |
| `blocked` | 返信待ち、期限超過、相手待ち、止まっているもの |

- 週次は、保存した日次要約の `work` を7日分まとめて作る。
- 同じ話題は1つにまとめる。日次をそのまま並べない。
- 日次が7日分そろっていないときは、`unknowns` に「日次が n/7 日分」と書く。
- `done` は入力から完了が確認できるものだけ。推測で完了にしない。

`bullets` の要素。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `kind` | 文字列 | 必須 | `change`、`decision`、`waiting`、`risk`、`done`、`count` |
| `text` | 文字列 | 必須 | 1文 |
| `thread_id` | 文字列または `null` | 必須 | 根拠のスレッド。`threads` にある `id` |
| `evidence` | 文字列または `null` | 必須 | 根拠の引用。そのスレッドの `excerpt` の部分文字列 |
| `confidence` | 文字列または `null` | 必須 | `high`、`mid`、`low` |
| `importance` | 文字列 | 必須 | `high`、`mid`、`low` |

- `importance` の付け方は [ai/summaries.md](ai/summaries.md) を正本とする。
- `confidence` は3本のメーターで示す。`high`、`mid`、`low` の文字は画面に出さず、ツールチップと読み上げ名にだけ使う。
- AI の判定は `AI` と短く表示する。詳しい説明はツールチップに置く。
- `status` が `fallback` のとき、`kind` は `count` だけを使う。`evidence` と `confidence` は `null` である。
- `kind` が `count` の bullet は、`thread_id` が `null` でよい。

## 5. `counts`（下部の件数）

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `threads` | 数 | 必須 | `threads` の要素数 |
| `new` | 数 | 必須 | 前回の起動時の基準になかったスレッドの数 |
| `updated` | 数 | 必須 | 前回の起動時の基準から最終日時またはメッセージ数が進んだスレッドの数 |
| 分類の id | 数 | 必須 | その分類の `category` を持つスレッドの数。既定の4つは必ず入る |

`categories` にあるすべての分類 id の合計は、`threads` と一致する。
既定の `act`、`wait`、`read`、`unknown` は必ずキーを持つ。

### 5.1 `categories`

利用者が追加した分類を含む、分類の定義。既定の4つは消せない。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `id` | 文字列 | 必須 | 分類の id。`act`、`wait`、`read`、`unknown`、または追加した id |
| `label` | 文字列 | 必須 | 画面に出す名前 |
| `role` | 文字列 | 必須 | `act`、`wait`、`read`、`unknown`。順位と TODAY の扱いを決める |
| `builtin` | 真偽 | 必須 | 既定の4つなら `true` |

画面は `categories` の順に列を出す。既定の ACT、WAIT、READ の後ろに追加分を出し、
`unknown` は READ の下に分けて出す。

## 6. `threads`（カード）

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `id` | 文字列 | 必須 | `mail:thread:001` の形 |
| `category` | 文字列 | 必須 | `categories` にある分類の id |
| `counterpart` | 文字列 | 必須 | `customer`、`internal`、`team`、`partner`、`external`、`unknown` |
| `addressed` | 文字列または `null` | 必須 | 最新の受信メールが自分宛なら `to`、CC なら `cc`。受信メールがない送信のみのスレッドは `null`。送信先は `last_to` と `last_cc` を使う |
| `subject` | 文字列 | 必須 | 件名。先頭の `RE:`、`FW:`、`返信:`、`転送:` とチケット札を除いた表示用の件名 |
| `folder_path` | 文字列または `null` | 必須 | 最新のメッセージがある Outlook フォルダのパス。例 `\\受信トレイ`。取れなければ `null` |
| `folder_name` | 文字列または `null` | 必須 | 最新のメッセージがある Outlook フォルダの名前。取れなければ `null` |
| `last_from` | 文字列または `null` | 必須 | 最後の送信者の表示名。自分のときは `自分` |
| `last_to` | 文字列の配列 | 必須 | 最後に自分が送ったメールの TO の表示名。`Name <addr>` は `Name` にし、名前がなければアドレスを残す。重複を除く。自分が最後の送信者でなければ空配列 |
| `last_cc` | 文字列の配列 | 必須 | 最後に自分が送ったメールの CC の表示名。`last_to` と同じ規則。自分が最後の送信者でなければ空配列 |
| `last_to_emails` | 文字列の配列 | 必須 | `last_to` と同じ並びのアドレス。小文字にする。アドレスが取れない要素は空文字。自分が最後の送信者でなければ空配列 |
| `last_cc_emails` | 文字列の配列 | 必須 | `last_cc` と同じ並びのアドレス。規則は `last_to_emails` と同じ |
| `latest_received_at` | 時刻または `null` | 必須 | 最新の受信メールの日時。受信がなければ `null` |
| `latest_received_from` | 文字列または `null` | 必須 | 最新の受信メールの送信者の表示名。名前がなければアドレス。受信がなければ `null` |
| `latest_received_excerpt` | 文字列または `null` | 必須 | 最新の受信メールの本文の抜粋。引用と署名を除き、400文字以内。空または受信がなければ `null` |
| `message_count` | 数 | 必須 | スレッドのメッセージ数 |
| `messages` | 配列 | 必須 | 分割の選択に使うメール一覧。各要素は `id`（`mail:<hash>`）、`at`、`from_me`、`from_name`、`subject`。生の EntryID、StoreID、Message-ID は出さない |
| `unread` | 真偽 | 必須 | 未読があるか |
| `new` | 真偽 | 必須 | 前回の起動時の基準になかったスレッドか |
| `updated` | 真偽 | 必須 | 前回の起動時の基準から最終日時またはメッセージ数が進んだか |
| `changed` | 真偽 | 必須 | `new` または `updated` か |
| `elapsed_days` | 数または `null` | 必須 | `act` は待たせている日数、`wait` は待っている日数。それ以外は `null` |
| `due` | 日付または `null` | 必須 | 本文の期限、または検査済みの AI 推定の期限 |
| `due_source` | 文字列または `null` | 必須 | `rule`、`rule+ai`、`ai`。`rule` は Outlook のフラグ期限を含む。期限がなければ `null` |
| `due_basis` | 文字列または `null` | 必須 | AI が期限の根拠にした本文の部分文字列 |
| `closed_by_reply` | 真偽 | 必須 | 完了・感謝の返信で `read` にしたか。案件の完了や非表示とは別 |
| `request_body` | 真偽 | 必須 | 直近の本文が依頼の形を含むか。分類キャッシュの署名に使う。件名の依頼語では変わらない |
| `answered_by_reply` | 真偽 | 必須 | 相手の返信が依頼への回答になっているか。分類は変えず、ACT に残す |
| `answer_source` | 文字列または `null` | 必須 | `rule`、`rule+ai`、`ai`。回答でなければ `null` |
| `answer_basis` | 文字列または `null` | 必須 | 回答の根拠にした、引用を除いた本文の最初の1文。120文字以内。回答でなければ `null` |
| `effort_minutes` | 数または `null` | 必須 | 作業見積りの工数（分、内部）。工数モデルの分を入れる。画面は時間に直して出す。モデルも既定も無いときは `null`（画面は `—`） |
| `effort_model` | 文字列または `null` | 必須 | 工数モデルの id。モデルが無いまたは不明なときは `null` |
| `effort_model_label` | 文字列または `null` | 必須 | 工数モデルの型の名前。「見積り」の札に添える。モデルが無いときは `null` |
| `effort_source` | 文字列 | 必須 | `model`、`default`、`manual`、`none`。人が直したときは `manual` |
| `completion_source` | 文字列または `null` | 必須 | `rule`、`rule+ai`、`ai`。完了でなければ `null` |
| `completion_basis` | 文字列または `null` | 必須 | AI が完了の根拠にした本文の部分文字列。ルールだけなら `null` |
| `ticket_refs` | 文字列の配列 | 必須 | 明示された外部チケット番号。0件でもよい |
| `decided_by` | 文字列または `null` | 必須 | `rule`、`knn`、`llm` |
| `confidence` | 文字列または `null` | 必須 | `high`、`mid`、`low`。`decided_by` が `rule` のときは `null` |
| `reason` | 文字列または `null` | 必須 | 「なぜ」に出す理由。1文 |
| `evidence` | 文字列または `null` | 必須 | 「なぜ」に出す引用。`excerpt` の部分文字列 |
| `excerpt` | 文字列 | 必須 | 直近の本文の抜粋。引用と署名を除いたもの。400文字以内 |
| `last_at` | 日時または `null` | 必須 | 最後のメッセージの日時。表示期間の絞り込みに使う |
| `sender_email` | 文字列または `null` | 必須 | 直近の受信メールの送信者アドレス。送信者の指定に使う |
| `sender_name` | 文字列または `null` | 必須 | 直近の受信メールの送信者名 |
| `counterpart_base` | 文字列または `null` | 必須 | 送信者指定の前の相手種別。指定を外したとき戻す先 |
| `counterpart_rule` | 文字列または `null` | 必須 | 送信者に付けた相手指定。`partner` のときだけ入る |
| `rule_status` | 文字列または `null` | 必須 | 送信者に付けたスパム指定。`spam` のときだけ入る |
| `rule_reason` | 文字列または `null` | 必須 | 送信者指定の理由。日本語 |
| `case_ids` | 文字列の配列 | 必須 | 属する案件。1件以上 |
| `case_labels` | 文字列の配列 | 必須 | 案件名 |
| `hidden` | 真偽 | 必須 | 非表示か |
| `hidden_reason` | 文字列または `null` | 必須 | 非表示の理由。日本語 |
| `hidden_reason_code` | 文字列または `null` | 必須 | `done`、`spam`、`manual` |
| `hidden_by_rule` | 真偽 | 必須 | 送信者のスパム指定で非表示になったか |
| `thread_done` | 真偽 | 必須 | このメール単体を完了にしたか |
| `thread_hidden_at` | 時刻または `null` | 必須 | このメール単体を非表示にした時刻 |
| `new_inbound_after_hidden` | 真偽 | 必須 | 非表示にした時刻より後に受信メールが届いたか |
| `returned_from_hidden` | 文字列または `null` | 必須 | `new_inbound` のとき、完了後の新着で表示に戻した |
| `mixed` | 真偽 | 必須 | 完了案件と進行中案件が混ざるか |
| `spam_candidate` | 真偽 | 必須 | 自動配信として分類されたか。非表示はまだではない |

`folder_path` と `folder_name` は最新メッセージのフォルダを出し、古いものは使わない。`folder` の役割（`inbox` か `sent`）は取得の互換のために残す。

画面での扱い、ページング、絞り込み、完了とスパムの操作は
[view-schema/panels.md](view-schema/panels.md) を参照する。

### 6.1 `cases`

進行中の案件だけを入れる。完了とスパムは `hidden` に入れる。
同じ案件のスレッドは、チケット番号、件名の案件名、手動のまとめ、単一スレッドの順で決める。
類似度だけで自動でまとめない。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `id` | 文字列 | 必須 | `name:A案件`、`ticket:REDMINE-10001`、`thread:...` |
| `name` | 文字列 | 必須 | 案件名 |
| `title` | 文字列 | 必須 | 表示用の案件名。`name` と同じ |
| `status` | 文字列 | 必須 | `active`、`done`、`spam` |
| `state` | 文字列 | 必須 | `status` と同じ |
| `thread_ids` | 文字列の配列 | 必須 | 表示するスレッド。非表示の ID を含めない |
| `thread_count` | 数 | 必須 | `thread_ids` の数 |
| `visible_thread_ids` | 文字列の配列 | 必須 | 表示するスレッド |
| `hidden_thread_ids` | 文字列の配列 | 必須 | 非表示にしたスレッド。混在の判定だけに使う |
| `hidden_thread_count` | 数 | 必須 | 非表示にしたスレッドの数 |
| `mixed` | 真偽 | 必須 | 表示と非表示が混ざるか |
| `next_action` | オブジェクトまたは `null` | 必須 | `text`、`why`、`due`、`thread_id` |
| `due` | 日付または `null` | 必須 | 最も近い期限 |
| `ticket_refs` | 文字列の配列 | 必須 | 案件のチケット番号 |
| `source` | 文字列 | 必須 | `ticket`、`subject`、`manual`、`single` |
| `confidence` | 文字列または `null` | 必須 | `high`、`mid`、`low` |
| `hidden_at` | 時刻または `null` | 必須 | 非表示にした時刻 |
| `reason` | 文字列または `null` | 必須 | 非表示の理由 |
| `spam_candidate` | 真偽 | 必須 | 自動配信として分類されたか |

### 6.2 `actions`

表示用 API では、`work` がある場合に `work.items` が仕事の一覧、`work.today` が3件ずつ表示する全候補となる。
各仕事は表示用の `key`、担当区分 `role`、期限 `due`、表示番号 `ref`、プロジェクト名 `project`、関連するスレッドの ID を持つ。
`mail_reply` が真なら、その仕事のメールに回答が届いている。外部の履歴への反映は示さない。
番号待ちはスレッドの `pending_share` に登録先の識別、担当の方針、照合の可否を出す。
課題の `owner_kind` は本人、他の人、未確認を区別する。`check_at` はこの端末の確認時刻で、外部の期限とは別に出す。
スレッドの `mail_reply_key` はその回答に対応する仕事のキー。ほかの関連メールに回答の案内を出さない。
`task_flags` はメールごとのハッシュ、明示番号、フラグ、期限、最新かどうかを持つ。
回答時の `reply_parent` は返信ヘッダーでたどれる元のメールを指す。ヘッダーがない場合だけ同じ会話 ID で補う。
この情報は表示時の照合に限り、番号のない返信に新しい紐づけを保存しない。
取得状態は `work.projects` に分ける。未取得や拒否の件数は不明とし、一時的な失敗で残す値には `as_of` を付ける。
`work.revision` は検索の版とは独立させる。外部データは保存するメールの表示用 JSON、AI 入力、検索索引に追加しない。
スレッドの `task_flags` は明示フラグを持つメールの端末用ハッシュと期限を持つ。推定期限とは区別する。

今日の3手。順位はコードが決める。AI に順位そのものを決めさせない。
AI が推定した期限を順位に使う場合は、`due_source` を `ai` にし、画面に「AI 推定」と `due_basis` を出す。
AI がないときは機械の期限だけで順位を決める。候補しかないときは `candidate` が `true` である。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `id` | 文字列 | 必須 | `action:...` |
| `thread_id` | 文字列 | 必須 | 根拠のスレッド |
| `case_id` | 文字列または `null` | 必須 | 根拠の案件 |
| `title` | 文字列 | 必須 | 短い見出し |
| `text` | 文字列 | 必須 | 次にする1手。120文字以内 |
| `subject` | 文字列 | 必須 | 件名 |
| `reason` | 文字列 | 必須 | なぜ今か |
| `why` | 文字列 | 必須 | `reason` と同じ |
| `due` | 日付または `null` | 必須 | 期限。AI 推定を含む |
| `due_source` | 文字列または `null` | 必須 | `rule`、`rule+ai`、`ai` |
| `due_basis` | 文字列または `null` | 必須 | AI が期限の根拠にした本文の部分文字列 |
| `rank` | 数 | 必須 | 0 が最も強い |
| `urgency` | 文字列 | 必須 | `today`、`soon`、`waiting`、`later` |
| `candidate` | 真偽 | 必須 | ACT 0 の候補か |
| `category` | 文字列 | 必須 | `categories` にある分類の id |
| `counterpart` | 文字列 | 必須 | 相手の種別 |
| `counterpart_label` | 文字列 | 必須 | 相手の表示名 |
| `evidence` | 文字列または `null` | 必須 | `excerpt` の部分文字列 |
| `confidence` | 文字列 | 必須 | `high`、`mid`、`low` |

### 6.3 `report_lines`

週報の3行。`kind` は `done`（成果）、`decision`（判断してほしいこと）、`risk`（リスク）である。
人別の件数、順位、評価を入れない。完了案件は `done` の材料にする。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `kind` | 文字列 | 必須 | `done`、`decision`、`risk` |
| `text` | 文字列 | 必須 | 1文。180文字以内 |
| `case_ids` | 文字列の配列 | 必須 | 根拠の案件。0件でもよい |

### 6.4 `hidden`

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `count` | 数 | 必須 | 非表示にしたスレッド数 |
| `new_spam` | 数 | 必須 | 送信者指定で非表示になり、未読または変化ありのスパムの数 |
| `cases` | 配列 | 必須 | 非表示にした案件。要素は下の表 |
| `threads` | 配列 | 必須 | 案件にまとまらず、スレッド単体の完了または送信者指定で非表示にしたスレッド |
| `updated_at` | 時刻または `null` | 必須 | 最後に状態を変えた時刻 |

`cases` の要素は `id`、`title`、`name`、`state`、`status`、`thread_count`、`reason`、`hidden_at`、`source`、`rule_hidden` を持つ。
`rule_hidden` は、送信者のスパム指定で自動的に非表示になった案件で `true` になる。
戻すと、その案件の送信者のスパム指定も消す。
`threads` の要素は `id`、`thread_id`、`title`、`name`、`reason`、`status`、`hidden_by_rule`、`thread_done`、`source`、`hidden_at`、`thread_count` を持つ。
`status` は `done` または `spam`。`hidden_by_rule` が `true` のときは送信者指定、`false` のときはスレッド単体の完了である。
案件ごと非表示にしたスレッドは `cases` 側で戻す。進行中の案件に属するスレッドでも、単体で完了したものは `threads` に出す。

### 6.5 `effort_models` と `default_effort_model`（工数の型）

工数の型は設定 `workflow.effort_models` をそのまま渡す。画面は型の選択肢に使う。

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `id` | 文字列 | 必須 | 型の id。`reply`、`review`、`consult`、`admin` のいずれか |
| `label` | 文字列 | 必須 | 画面に出す型の名前 |
| `minutes` | 数 | 必須 | その型の分。正の整数 |

`default_effort_model` は、AI の当てが無効・失敗・未設定のときに使う型の id。
設定に型が無いときは `null`。
画面は、人が入れた工数に「修正」の札を出し、`effort_source` が `manual` のときだけ
「既定に戻す」を出す。

## 7. `splits`（SPLIT 区画）

長いスレッドの分割候補。取得期間内の候補をすべて入れ、画面は1ページ5件で区切る。
`thread_id`、`topics`（2個以上）、`action_count`、`summary`、`note`、最新メールの位置、
`closed_by_reply`、`chain_*` を持つ。`topics` の各要素は話題の見出し、抜粋、種別、
誰が動くか、期限候補、チケット候補、要処置か、確信度を持つ。
項目の型と画面での扱いは [view-schema/panels.md](view-schema/panels.md) を正本とする。

## 8. `schedule`（SCHEDULE 区画）

今日の予定と空き時間。予定は読むだけで、UI の正本はモックアップである。
`status`（ok / empty / failed / disabled）、`enabled`、`as_of`、`workday`、
`min_block_minutes`、`count_tentative`、`today`、`week`、`ai_summary`、`error` を持ち、
`today` は `date`、`free_minutes`、`largest_gap_minutes`、`next_start`、`events`、`free_blocks`、
`week` は明日から7日の `date`、`meetings`、`due`、`free_minutes`、`largest_gap_minutes`、
`events`、`free_blocks`、`status` を持つ。
予定は `start_at`、`end_at`、`subject`、`all_day`、`private`、`tentative`、`location`、
`ticket_refs`、`online_meeting`、`local_action` を持つ。
非公開は件名を「予定あり」にし、場所、チケット番号、参加 URL を空にする。
空きの計算、状態の文言、レイアウト、詳細、Teams リンク、関連メールは
[view-schema/schedule.md](view-schema/schedule.md) を正本とする。

## 9. `meta`（下部）

`model`、`embed_model`、`prompt_version`、`prompt_versions`、`classify_mode`、`coverage_note`、
`organized`、`display`、`digest_days`、`triage`、`classification_context` を持つ。
`prompt_version` と `prompt_versions` は、同梱の基本版に基本プロンプトの上書き、ペルソナ、
追加指示のハッシュを足した識別子である。基本プロンプト、ペルソナ、追加指示の本文は入れない。
`organized` は AI で分類した件数、全体、未分類、保持日数、途中か、最古の日時を持ち、
`display` は表示中の期間、選べる日数、要約の対象日数を持つ。
項目の意味、画面への渡し方、fixture の決まりは [view-schema/meta.md](view-schema/meta.md) を正本とする。

## 外部の作成画面と履歴の確認

- `POST /api/work/proposal` は元スレッド、プロジェクト ID、担当方針を受け取る。自動入力、手で設定する値、重複候補、短時間だけ有効な確認用の値を返す。
- `POST /api/work` の `open` だけで新規作成 URL を返す。提案を1回だけ使い、対象変更、期限切れ、番号待ちの二重操作を拒否する。
  `confirm` は選択先・担当が一致する課題だけを受け付け、`cancel` は端末の番号待ちを取り消す。
  `follow`、`unfollow` と `ack` は端末内の確認予定と確認記録だけを変更する。
- `POST /api/work/compare` は回答と結び付いた課題だけを再取得し、近いコメントの抜粋と比較範囲を返す。
  `complete` は取得できた範囲の比較が途中で切れていないこと、`semantic` は範囲内を AI でも比較できたことを表す。
  閲覧できない履歴の有無、コメントの投稿成功を示す値ではない。

### 回答のコメント案と投稿

スレッドの `comment_status` は `posted`（履歴確認済み）、`unknown`（結果不明）、`other`（別の関連先で操作済み）、記録なしを区別する。
許可された接続では比較結果に `version` と確認した回答を返す。
`POST /api/work/comment/draft` はこの `version` で対象を再照合して案を返す。同文、途中までの取得、無効な設定なら投稿できない。
`POST /api/work/comment/review` は編集した案を照合し、短時間だけ有効な承認用の値を発行する。
`POST /api/work/comment/send` は本人の明示操作でその値を1回だけ受け付ける。投稿先や本文を変更できない。
確認画面と送信の間で課題、関連、回答、履歴が変わった場合は送らない。結果不明なら再送しない。

### Outlook のフラグ

個人タスクの `flag_sync` に対象の確認値、本人の希望、保留理由、完了、照合用の版を出す。
`POST /api/work/flag` は仕事のキー、照合用の版、操作、必要なときだけ日付を受け取る。
生の識別子や推定期限を入力に使わない。予定、チームの仕事、一覧の完了は対象外。
