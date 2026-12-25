---
status: active
type: reference
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# ログファイルの仕様

## 1. 目的

ログは二つの目的で残す。

1. 実装の妥当性を確認する。COM、MCP、AI が使えたか、分類はどこで失敗したか、処理時間は足りているか。
2. 今後の計画に使う。どの機能が使われたか、AI とルールのどちらが使われたか、どの分類に偏りがあるか、どんな失敗が続いているか。

メールの件名、本文、宛先、下書き、`view.json`、`digests.json`、`mail-cache.json` の中身はログに残さない。
残すのは件数、分類、時間、状態、失敗理由である。

## 2. 最初の起動で起きること

`serve` または `demo` を起動すると、次を行う。

1. 表示データを作る。
2. 環境確認を実行する。
3. ログを `logs/` に書く。
4. 初回だけ、持ち帰り用の zip を作る。
5. 画面の上に「初回ログを作成しました」と zip のパスを出す。
6. コンソール付きで起動したときは、コンソールにも zip のパスと、持ち帰るファイル名を出す。

初回バンドルは `logs/bundles/situation-board-first-run-<日時>.zip` にできる。
画面の `ログ` ボタン、または `python -m situation_board logs --bundle` で、いつでも作り直せる。

## 3. 持ち帰るファイル

初回バンドルには次を入れる。

| ファイル | 何が分かるか | 妥当性 | 計画 |
|---|---|---|---|
| `last-run.json` | 直近の件数、分類、処理時間、AI の使用、失敗理由 | ○ | ○ |
| `run-history.jsonl` | 実行ごとの推移。分類の偏り、AI とルールの一致、失敗の継続 | ○ | ○ |
| `events.jsonl` | 起動、更新、環境確認、ログ作成、メールを開く操作 | ○ | ○ |
| `events.jsonl` の `lock_wait` | 状態ロックとビルドロックの待ち時間。1秒以上だけ残す | ○ | ○ |
| `events.jsonl` の `browser` | 画面を開いたブラウザの UA と、`fetch`、`Promise`、`URLSearchParams` の有無、端末が動きの抑制を求めているか（`reduced_motion`）、ボードの動きが有効か（`animations_enabled`、旧版では不明） | ○ | ○ |
| `events.jsonl` の `client_error` | 画面の未捕捉例外。メッセージ、発生元、行、列だけ | ○ | ○ |
| `events.jsonl` の `thread_effort` | 工数の修正。スレッド ID、型の ID、分、戻したかだけ | ○ | ○ |
| `events.jsonl` の `settings` | 設定画面の保存。分類の数、勤務時間の開始・終了、接続ポート、再起動が必要な変更か、フォルダの選択方式（`all` / `selected`）と選択数、フォルダ設定を終えたか、工数モデルの数、自動整理の有効・間隔・件数・表示方法 | ○ | ○ |
| `events.jsonl` の `update_check` | 画面からの更新確認。強制確認か、成功したか、新しい版があるか、配布先を設定済みか、現在と最新の版、理由コード、所要時間 | ○ | ○ |
| `events.jsonl` の `update_apply` | 画面からの更新開始。成否、拒否理由、版、現在の版、画面から開始したこと、所要時間 | ○ | ○ |
| `events.jsonl` の `update_notice` | 更新の知らせ。`prompted`、`snoozed`、`skipped`、`opened`、`apply_clicked` の別、版、必須更新か、出した場所 | ○ | ○ |
| `events.jsonl` の `settings_open` | 設定画面を開いた理由（初回、利用者、更新、このアプリについて）とタブ、更新があるか | ○ | ○ |
| `events.jsonl` の `about` | 公開情報のリンクを開いたこと。`home`、`releases`、`issues`、`license` の別 | ○ | ○ |
| `events.jsonl` の `refresh_start` | 更新ジョブの開始。ジョブ ID、理由、利用者の操作か | ○ | ○ |
| `events.jsonl` の `refresh` | 更新ジョブの終了。ジョブ ID、理由、利用者の操作か、表示方法、所要時間、件数 | ○ | ○ |
| `events.jsonl` の `open_mail` | メールを開く操作。成否、理由コード、試行回数、各試行の段階と所要時間、ID のハッシュ、種別 | ○ | ○ |
| `events.jsonl` の `open_event` | 予定を開く操作。項目は `open_mail` と同じで、イベント名だけが違う | ○ | ○ |
| `events.jsonl` の `settings_apply` | 設定保存の適用結果。適用したか、理由、分類が変わったか、要約の再作成（`started`、`unavailable`、`not_needed`）、一致方式の件数（`internal`、`customer`、`partner` の `domain` と `email` の数だけ） | ○ | ○ |
| `events.jsonl` の `classify` | 分類の結果。チームのメール数・表示名数、チームに分類した件数、分類元（`rule`、`llm`）の件数、SMTP を解決できた送信者数。アドレス、表示名、件名は出さない | ○ | ○ |
| `events.jsonl` の `summary` | 要約の様式と理由。`status`、`brief_status`、`weekly_status`、`notice_cause`、`ai_available`、`fallback_reasons`。本文、件名、宛先は出さない | ○ | ○ |
| `events.jsonl` の `search` / `search_filter` / `search_ime` | 検索の件数、索引の状態と検索方式、段階別の所要時間、保管の検索方式、並び順、パネルごとの表示件数と0件のパネル数、変換中に検索を止めたかと回数。検索語、件名、本文、宛先は出さない | ○ | ○ |
| `doctor-latest.json` | COM、MCP、AI、共有フォルダ、権限の可否 | ○ | ○ |
| `usage.json` | 操作回数。試用の継続判断 |  | ○ |
| `app.log` | 警告とエラー。ZIP には重大度ごとの件数だけを含める | ○ | ○ |
| `outlook-diagnostics.jsonl` | Outlook の取得形式と分類の判断材料。ハッシュ、長さ、件数、理由コードだけ | ○ | ○ |
| `airgap-setup.json` | 直近のセットアップまたは更新の結果。版、profile、自己テスト、切り替えの有無 | ○ | ○ |
| `airgap-latest.json` | 直近の起動環境と、画面、メール、AI、設定、更新の最後の結果 | ○ | ○ |
| `airgap-history.jsonl` | セットアップ、更新、起動、画面、メール、AI、設定、環境確認、終了の時系列 | ○ | ○ |
| `lifecycle-history.jsonl` | 起動中の版の判定、停止、再起動、画面の開閉、終了時の後始末。版、理由、方法、待ち時間、真偽値だけ | ○ | ○ |
| `view-summary.json` | 表示データの件数、メタ情報、取得監査の要約。フォルダ監査は件数と `path_hash` に減らし、実パスと表示名は入れない | ○ | ○ |
| `manifest.json` | 各ファイルの SHA-256 とサイズ | ○ |  |
| `README.txt` | このバンドルの説明と注意 |  |  |
`view.json`、`digests.json`、`mail-cache.json`、`site/config.json`、`ai-cache.json`、メールの実データは入れない。
`error.txt` は利用者が確認用に置くもので、アプリのバンドル対象にしない。
インストール記録の `selftest` には、`warnings`、`doctor_ok`、`build_ok`、`doctor_error_detail` を残す。
`doctor_error_detail` は例外の種類、メッセージ、ファイル名、行、関数だけを持ち、標準出力・標準エラーの中身は持たない。
`logs/` を丸ごと共有せず、`logs/bundles/*.zip` だけを渡す。

## 4. 何を見て判断するか

### 4.1 実装の妥当性

- `doctor-latest.json` の `summary` と `checks`。NO-GO が COM、MCP、AI のどこか。
- `last-run.json` の `stages`。読み込み、分類、要約、分割のどこが遅いか。
  `load` の内訳は表示用の連続取得に入るまでの待機 `load_wait`、
  メール取得 `load_mail`、併合または復元 `load_mail_cache`、予定の取得・保存または
  復元 `load_calendar`。単位はミリ秒。内訳は合計に加算しない。
  連続取得がないときは `load_wait` を出さず、単独の取得時間に待機を含む。
  省いた工程と旧ログには内訳がない。
- `last-run.json` の `quality.unknown_rate`。分類できないものが多すぎないか。
- `last-run.json` の `ai.agreement_rate`。AI とルールがどの程度一致したか。
- `last-run.json` の `ai.fallback_reasons`。`reasoning_only`、`truncated`、`prompt_too_long`、`invalid_json`、`timeout`、HTTP エラーを分ける。
- `last-run.json` の `ai.context_window`、`ai.token_factor`、`ai.finish_reasons`。予算とモデルの相性を見る。
- `last-run.json` の `ai.continuations`。reasoning を assistant に入れて最終 JSON を求めた回数。
- `run-history.jsonl` の連続する失敗。単発か、環境の問題か。

### 4.2 今後の計画

- `usage.json` の `startup`、`refresh`、`doctor`、`open_mail`、`open_event`、`logs_bundle`、`effort`、`settings`。使われている機能。
- `run-history.jsonl` の `counts` と `quality` の推移。対象が増えているか、偏っているか。
- `ai.calls` と `ai.cache_hits`。AI を毎回呼ぶ必要があるか。
- `features`。チケット、予定、下書き、埋め込みのどれが有効か。
- `errors`。実装前に潰すべき失敗が残っていないか。

## 5. コマンドと画面

```bash
# 一覧
PYTHONPATH=src python3 -m situation_board logs

# バンドルを作る
PYTHONPATH=src python3 -m situation_board logs --bundle

# 環境確認（同時に doctor-latest.json を更新）
PYTHONPATH=src python3 -m situation_board doctor
```
画面右上の `ログ` は、バンドルを作ってパスを表示する。
`環境` は環境確認を実行し、`doctor-latest.json` を更新する。
初回バナーは、同じバンドルを閉じた後は `localStorage` で再表示しない。

## 6. 保存場所と保持

- 既定は `app_data_dir()/logs`。
  - Windows: `%LOCALAPPDATA%\SituationBoard\data\logs`
  - Linux: `~/.local/share/situation-board/logs`
- `logging.dir` で変更できる。
- `app.log` は 1 MB でローテーションし、3 世代残す。
- `events.jsonl` と `run-history.jsonl` は 1 MB で 1 世代だけ退避する。
- `app.log` と履歴の保持期間は `logging.retention_days`（既定 30 日）を目安に手動で整理する。v0.1 は自動削除しない。
- バンドルは `logs/bundles/` に残る。共有後もローカルに残るため、機密扱いにする。

## 7. プライバシー

- `logging_util._scrub` は `subject`、`body`、`excerpt`、`sender`、`to`、`cc`、`draft`、`evidence` などのキーを落とす。
- `api_key`、`embed_api_key`、`authorization` も落とす。API キーは `last-run.json` と `run-history.jsonl` に残さない。
- `logging_util._redact` は `%USERPROFILE%`、`%LOCALAPPDATA%`、`%APPDATA%`、`C:\Users\<name>` を置換する。
- `install-history.jsonl` はバンドルに入れない。共有するなら `_redact` を通す。
- エラーは例外クラス名や短いコードだけにし、メール内容を入れない。
- `open_mail` の EntryID と StoreID は生で書かず、インストールごとの salt を使ったハッシュだけを書く。
- `open_event` も同じく、EntryID と StoreID のハッシュだけを書く。件名、場所、本文、参加者、主催者は書かない。
  例外の文面（`detail`）も書かず、例外クラス名と HRESULT だけにする。
- サーバのアクセスログはメソッド、パス、ステータスだけ。クエリ文字列は残さない。
- `ai-cache.json` は AI の応答を、`mail-cache.json` はメールの抜粋を含むため、どちらもバンドルに入れない。
- `split_chain` の入力と出力はログに残さない。残すのはタスク別の回数、成功、失敗理由だけである。
  入力には件名、宛先、添付、メールアドレスを含めない。
- `install-history.jsonl` に Windows のユーザー名を含む実パスを残さない。書く時点で伏せる。
  `error.txt` は利用者が確認用に置いたもので、アプリのログではない。

## 7.1 Outlook 診断ログ

`logs/outlook-diagnostics.jsonl` は、Outlook の取得形式を調べるための別ファイル。
メールの内容は残さず、次の形だけを1行1イベントで書く。

```json
{"ts":"...","event":"collect","message_count":15,"messages":[{"id":"<hash>","thread_id":"<hash>","subject_hash":"<hash>","subject_len":24,"sender_hash":"<hash>","sender_len":12,"to_count":2,"cc_count":0,"body_hash":"<hash>","body_len":1834,"line_count":42,"has_original_message":true,"has_from_header":true,"has_sent_header":false,"has_japanese_header":false,"has_on_wrote":false,"has_gt_quote":true,"has_signature":true,"has_forwarded":false,"body_format":1,"attachment_count":1,"has_entry_id":true,"has_store_id":true,"has_conversation_id":true,"has_internet_message_id":true,"internet_message_id_hash":"<hash>","in_reply_to_hash":"<hash>","references_hashes":["<hash>"],"conversation_id_hash":"<hash>","store_id_hash":"<hash>","folder":"inbox","from_me":false,"received_at":"..."}]}
```

- ハッシュはインストールごとの salt（`data/outlook-diagnostics.salt`）を使う。
- 件名、送信者、宛先、本文、添付名の生値は入れない。
- `collect` の `internet_message_id_hash`、`in_reply_to_hash`、`references_hashes` は
  返信の親子を後から照合するためのハッシュ。生の Message-ID は書かない。
  `conversation_id_hash`、`store_id_hash` も salt 付きハッシュだけを書く。
- `collect` の `audit` には、フォルダごとに `role`、`path_hash`、日数、上限、件数だけを書く。
  `path`、`name`、件名、本文、宛先、生の ID は書かない。
  `scope` は役割の一覧だけ、`window_days_by_role` は役割ごとの日数だけを書く。
  `cap_reason` は `kept` / `scan` / `time` / `none` の列挙だけを書く。
  `time_capped` と `elapsed_ms` で、フォルダの時間切れと処理時間を書く。
  `collect` には開始位置 `offset`、次回位置 `next_offset`、全体のフォルダ数
  `total_folders`、処理数 `processed`、次回へ送った数 `deferred`、
  途中終了 `partial` だけを書く。

```json
{"audit":{"window_days":7,"max_items_per_folder":500,"scope":{"declared":["inbox","sent","archive"],"read":["inbox","sent"],"unsupported":["archive"]},"window_days_by_role":{"inbox":7,"sent":21},"folders":[{"role":"inbox","path_hash":"<hash>","window_days":7,"max_items":500,"max_scanned":1000,"total":123,"restricted":80,"window_out":43,"scanned":80,"kept":75,"cap_hit":false,"cap_reason":"none","non_mail":2,"sensitivity":1,"item_error":0,"missing_entry_id":0,"missing_conversation_id":5,"missing_body":0,"duplicates":0,"sort_skipped":false}],"totals":{"total":123,"restricted":80,"window_out":43,"scanned":80,"kept":75,"cap_hit":false,"non_mail":2,"sensitivity":1,"item_error":0,"missing_entry_id":0,"missing_conversation_id":5,"missing_body":0,"duplicates":0}}}
```
- スレッド単位では、メッセージ数、話題数、`source_counts`、`has_quote`、`latest_unit`、`action_count` を書く。
- 予定を読んだときは `calendar` イベントに、`as_of`、`event_count`、`private_count`、
  `all_day_count`、`tentative_count`、`with_location_count` を書く。
  件名、場所、主催者、参加者は書かない。
- `cpu_sample` は約60秒ごとに `elapsed_ms` と `server_cpu_ms` をミリ秒で記録する。
  サーバー内の全スレッドを含む。起動管理、子プロセス、Outlook 本体は含まない。
  `stages` の `thread_cpu_ms` はスレッド組み立ての CPU 時間。
  `load_wait`、`load_mail`、`load_mail_cache`、`load_calendar` は経過時間。
- `collect`、`calendar`、`archive_collect` の `worker_cpu_ms` は応答したワーカーの CPU 時間。
  取得不能なら省く。いずれも単位はミリ秒で、端末全体の使用率ではない。
- 検索用の保管を進めたときは `archive_collect` に、`ok`、`done`、`stored`、`scanned`、
  `folders`、`partial`、`folder_index`、`item_offset`、`total_folders`、`cycle`、保留件数 `pending`、
  `duration_ms`、`error` を書く。フォルダ設定を待つ間は `waiting` と
  `reason: folder_setup_pending` を書く。件名、本文、宛先、実パスは書かない。
- 取得に失敗したときは、`collect_error` と例外コードだけを書く。
  `com_timeout` のときは `timeout_seconds` と、ワーカーが残した `progress` の
  `last`（段階、フォルダ、走査件数、経過ミリ秒）を書く。件名と本文は書かない。
- メール取得が `nogo` の実行は、`last-run.json` の `status` を `warn` にし、
  `errors` に `{"stage":"mail","code":"..."}` を残す。`source` は `outlook` のままにする。
  取得できた前回のキャッシュを出した場合は `as_of` をその保存時刻にする。
- このファイルも持ち帰り zip に含める。salt と `site/config.json` は含めない。

## 7.2 メールを開く操作のログ

`events.jsonl` に `open_mail` を1操作1件だけ書く。
成功しても失敗しても同じ形にし、失敗の段階を理由コードで分ける。

```json
{"ts":"...","session":"...","event":"open_mail","ok":false,"reason":"item_not_found","subreason":"deleted_or_moved","attempt_count":2,"attempts":[{"stage":"item_resolve","has_store_id":true,"ok":false,"error":"item_not_found","recovered":false,"elapsed_ms":12,"exception":"com_error","com_hresult":"0x8004010F"},{"stage":"item_resolve","has_store_id":false,"ok":false,"error":"item_not_found","recovered":false,"elapsed_ms":9,"com_hresult":"0x8004010F"}],"has_entry_id":true,"has_store_id":true,"entry_hash":"<hash>","store_hash":"<hash>","worker_elapsed_ms":145,"message_class":"note","folder":"inbox"}
```

理由コードは次のとおり。

| コード | 意味 |
|---|---|
| `unsupported_platform` | Windows 以外で操作した |
| `dummy_data` | デモデータを開こうとした |
| `bad_request` | `entry_id` がない、または本文が JSON でない |
| `worker_start` | ワーカープロセスを起動できなかった |
| `worker_timeout` | ワーカーが 20 秒以内に返らなかった |
| `worker_output` | ワーカーの標準出力を JSON として読めなかった |
| `outlook_not_running` | Outlook の COM オブジェクトを取得できなかった |
| `item_not_found` | アイテムを解決できなかった。`subreason` は `deleted_or_moved` |
| `store_mismatch` | `store_id` 付きの解決に失敗し、`store_id` なしの再試行で成功した |
| `display_denied` | `Display()` がアクセス拒否または操作キャンセルで失敗した |
| `com_error` | 上記以外の COM 失敗 |
| `unknown` | ワーカーが返した未知の理由 |

- `item_not_found` は削除と移動を区別しない。COM から区別できないため、`deleted_or_moved` とだけ書く。
- `attempts` は古い順。`stage` は `outlook`、`item_resolve`、`display` のいずれか。
  `has_store_id` はその試行が `store_id` を渡したか、`recovered` はその試行の失敗が後続の再試行で回復したか。
- `store_id` 付きの試行が失敗し、`store_id` なしの再試行で成功したときは、
  最初の試行を `error=store_mismatch`、`recovered=true` として残す。画面にはエラーを出さない。
- `entry_hash` と `store_hash` は `outlook_diag.diag_hash` と `data/outlook-diagnostics.salt` を使う。
  生の EntryID、StoreID、件名、本文、宛先は書かない。
- `message_class` は `IPM.Note` の2段目だけに丸める。独自フォーム名は `other` にする。
- `folder` は既定フォルダとの EntryID 比較で `inbox`、`sent`、`drafts`、`outbox`、`deleted`、`other` のどれかにする。
  フォルダ名は書かない。
- `timeout_seconds` は `worker_timeout` のときだけ書く。

## 7.3 予定を開く操作のログ
`events.jsonl` に `open_event` を1操作1件だけ書く。項目は `open_mail` と同じで、`event` の値だけが `open_event` になる。
```json
{"ts":"...","session":"...","event":"open_event","ok":true,"attempt_count":2,"attempts":[{"stage":"item_resolve","has_store_id":true,"ok":true,"recovered":false,"elapsed_ms":5},{"stage":"display","has_store_id":true,"ok":true,"recovered":false,"elapsed_ms":6}],"has_entry_id":true,"has_store_id":true,"entry_hash":"<hash>","store_hash":"<hash>","worker_elapsed_ms":132,"message_class":"appointment","folder":"other"}
```
- 理由コードと `attempts` の形は `open_mail` と同じにする。
- 予定の件名、場所、本文、参加者、主催者は書かず、予定表への書き込みもしない。解決した予定1件を表示するだけである。

## 7.4 分類の判断ログ

`outlook-diagnostics.jsonl` に、AI と分類キャッシュを適用した後の表示スレッドだけを
`thread_decision` として最大50件書く。
続けて `thread_decisions_summary` に件数だけを書く。

```json
{"ts":"...","event":"thread_decision","thread_id":"<hash>","first_at":"...","last_at":"...","first_age_days":3,"last_age_days":1,"message_count":3,"inbound_count":2,"outbound_count":1,"unread_count":0,"last_direction":"out","last_time_source":"sent_at","latest_inbound_age_days":1,"latest_inbound_present":true,"latest_inbound_index":1,"latest_outbound_age_days":1,"latest_outbound_present":true,"latest_outbound_index":2,"conversation_key_kind":"conversation_id","thread_signal":"conversation_id","reference_depth":0,"has_in_reply_to":false,"has_references":false,"has_conversation_index":false,"headers_used_count":0,"list_id_present":false,"auto_submitted":false,"ticket_conflict":false,"manual_override":false,"conversation_topic_present":true,"merged_by_topic":false,"merge_guard":null,"conversation_id_presence":"all","conversation_id_distinct_count":1,"folders_present":["inbox","sent"],"folder_message_counts":{"inbox":2,"sent":1},"window_days":7,"addressed":"to","me_email_count":1,"me_name_count":1,"reply_raw_len":120,"reply_stripped_len":20,"reply_empty":false,"rule_category":"read","rule_reason_code":"closing_inbound_ack_outbound","rule_closed":true,"rule_answered":false,"request_body":false,"request_subject":false,"sent_last_intent":"informational","open_inbound_requests":0,"open_outbound_promises":0,"open_outbound_requests":0,"unresolved_owner":"none","notice_source":null,"notice_role":null,"direction_guard_applied":false,"completion_direction":"inbound","answer_block_reason":null,"latest_inbound_closed":true,"latest_outbound_closed":false,"excerpt_source":"last","excerpt_from_me":true,"excerpt_len":20,"ai_enabled":true,"ai_applied":false,"ai_skip_reason":null,"prompt_version":"classify-v8","cache_hit":true,"final_category":"read","final_source":"llm","ui_completion_candidate":false,"source_status":"go"}
```

- `ui_completion_candidate` は、UI の完了候補と同じ条件にする。
  完了または回答の候補で、最後の送信者が自分でないときだけ `true` にする。
  受信側の完了の後に自分の相づちだけが続くスレッドは、`rule_closed` が `true` でも
  最後の送信者が自分なので `ui_completion_candidate` は `false` になる。
- `answer_block_reason` は、回答候補にしなかった理由コード。
  `outbound_last`、`no_outbound`、`cc`、`not_to_me`、`noise`、`auto_reply`、
  `empty`、`closing`、`blocker`、`request_body`、`pending`、`notice`、`unknown` のどれか。
  回答候補になったときは `null`。本文、件名、宛先、引用は書かない。

- スレッド ID は `outlook_diag.diag_hash` と `data/outlook-diagnostics.salt` でハッシュする。
  生の EntryID、ConversationID、件名、本文、宛先、表示名は書かない。
- `rule_reason_code` は `noise`、`closing_outbound`、`closing_inbound`、
  `closing_inbound_ack_outbound`、`sent_promise`、`sent_request`、
  `sent_informational`、`sent_unknown`、`open_inbound_request`、
  `open_outbound_promise`、`open_commitment`、`open_outbound_request`、
  `to_unanswered`、`to_latest_reply`、`to_no_request`、`cc_action`、`cc_share`、
  `not_to_me`、`unknown_addressed`、`no_messages`、
  `ticket_notice_watched`、`ticket_notice_own_activity` のどれか。
  日本語の理由文は書かない。
- `sent_last_intent` は `promise`、`request`、`informational`、`unknown`、
  最後が自分でないときは `null` のどれか。
- `open_inbound_requests`、`open_outbound_promises`、`open_outbound_requests` は
  スレッド全体で開いた項目の数だけを書く。件名、本文、宛先は書かない。
- `unresolved_owner` は `me`、`other`、`none` のどれか。
- `notice_source` は `redmine`、`gitlab`、`github`、通知でなければ `null`。
  `notice_role` は `me`、`other`、`own`、`unknown` のどれか。
  ログイン、担当者名、ヘッダの値は書かない。
- `direction_guard_applied` は、AI とキャッシュの後の向きの補正で分類が変わったときだけ `true`。
  このとき `reason_code` は `ai_direction_promise`、`ai_direction_request`、
  `ai_direction_informational`、`ai_direction_unknown`、`ai_direction_open_item` のどれか。
  `rule_reason_code` はルールの値を残す。
- `folder_message_counts` と `folders_present` は `inbox`、`sent`、`draft`、`outbox`、`deleted`、`other` の役割だけを使い、実際のフォルダ名を書かない。
- `conversation_key_kind` は `conversation_id`、`conversation_topic`、`subject`、`message_id`、`merged_conversation_topic`、`reference`、`manual` のどれか。
- `thread_signal` は `manual`、`reference`、`conversation_id`、`conversation_topic`、`subject_reply`、`message_id`、`merged_conversation_topic` のどれか。`reference_depth` は取得範囲内で返信ヘッダの親をたどった最大の深さ（0〜20）である。
- `has_in_reply_to`、`has_references`、`has_conversation_index`、`list_id_present`、`auto_submitted`、`ticket_conflict`、`manual_override` は真偽値だけを持つ。`headers_used_count` は使われたヘッダ種別の数（0〜7）で、ヘッダの値、件名、本文、アドレスは書かない。
- `conversation_topic_present`、`merged_by_topic`、`merge_guard` は、話題の有無、異なる ID を話題でまとめたか、まとめたときの検査名だけを持つ。話題、件名、本文、宛先は書かない。
- `conversation_id_presence` は `all`、`some`、`none` のどれか。モデルの `has_conversation_id` は真偽値のままにする。
- `reply_raw_len` と `reply_stripped_len` は本文の長さだけで、内容は書かない。
- `ai_skip_reason` は `disabled`、`skip_ai`、`error`、`not_selected` のどれか。
- `prompt_version` は実効プロンプトの版。`latest_inbound_present` と `latest_outbound_present` は方向別の最新メールの有無だけを持ち、内容は持たない。
- `thread_decisions_summary` は `visible`、`emitted`、`categories`、`reason_codes`、
  `answer_block_reasons`、`cache_hits`、`ai_applied`、`ai_enabled`、`window_days` と、
  取得できたときの `source_status`、`source_error_code` を持つ。
- 取得件数（走査数、上限切れ、フォルダ総数）は、このイベントに含めない。
  まだ数えていない値を 0 として偽らない。

非表示のスレッドは `thread_decision` に出ない。新着が来ても隠れたままかを確かめるため、
`thread_hidden` を最大50件と、続けて `thread_hidden_summary` を書く。
```json
{"ts":"...","event":"thread_hidden","thread_id":"<hash>","message_count":2,"inbound_count":2,"outbound_count":0,"latest_inbound_present":true,"latest_inbound_age_days":0,"latest_outbound_present":false,"latest_outbound_age_days":null,"hidden_reason_code":"done","hidden_at":"2026-12-09T09:30:00+09:00","new_inbound_after_hidden":true,"category":"read","addressed":"to","answer_block_reason":"closing","ui_completion_candidate":true}
```
- `hidden_reason_code` は `done`、`spam`、`null` のどれか。
- `new_inbound_after_hidden` は、最後の受信が非表示にした時刻より後のときだけ `true`。
  件名、本文、宛先、非表示の理由文は書かない。
- `thread_hidden_summary` は `hidden`、`emitted`、`hidden_with_new_inbound`、
  `hidden_reason_codes` を持つ。
- `thread_decision` と `thread_hidden` の `topic_hash` は、`ConversationTopic` を
  salt 付きでハッシュした値。件名そのものは書かない。
同じ話題なのに別スレッドのまま残った組を調べるため、`thread_link` を最大50件と、
続けて `thread_link_summary` を書く。`thread_link` は診断専用で、スレッドの結合、
分類、表示には使わない。
```json
{"ts":"...","event":"thread_link","topic_hash":"<hash>","left_id":"mail:thread:...","right_id":"mail:thread:...","left_direction":"out","right_direction":"in","left_message_count":1,"right_message_count":1,"left_inbound_age_days":null,"right_inbound_age_days":0,"left_outbound_age_days":0,"right_outbound_age_days":null,"left_category":"wait","right_category":"act","left_hidden":false,"right_hidden":false,"same_counterpart":true,"reason":"single_opposite_unmerged"}
```
- `reason` は `same_direction`、`single_opposite_unmerged`、`out_before_in_unmerged`、
  `topic_shared_unmerged`、`hidden_peer` のどれか。
- 件名、本文、宛先、表示名、生の `ConversationTopic` は書かない。
- `thread_link_summary` は `pairs`、`scanned_threads`、`capped`、`reasons` を持つ。
  `scanned_threads` は比較したスレッド数、`capped` は50組で打ち切ったかである。
受信した返信の親が、同じスレッド・別スレッド・取得外のどれかを調べるため、
`reply_link` を最大100件と、続けて `reply_link_summary` を書く。
```json
{"ts":"...","event":"reply_link","reply_thread_id":"mail:thread:...","reply_category":"act","reply_hidden":false,"reply_age_days":0,"has_in_reply_to":true,"reference_count":1,"parent_found":true,"parent_thread_id":"mail:thread:...","parent_category":"wait","parent_hidden":false,"parent_age_days":0,"same_thread":false,"same_topic":true,"same_counterpart":true,"conversation_id_match":false,"reference_kind":"in_reply_to","reason":"parent_other_thread"}
```
- `reason` は `same_thread`、`parent_other_thread`、`parent_hidden`、`reply_hidden`、
  `parent_missing` のどれか。
- `parent_missing` は、返信ヘッダの親が取得したメールの中にないことを示す。
  取得期間の外、別フォルダ、別アカウントのどれかは、このログだけでは決めない。
- `reply_link_summary` は `links`、`same_thread`、`parent_other_thread`、`parent_hidden`、
  `reply_hidden`、`parent_missing`、`same_topic`、`conversation_id_match` を持つ。
- 件名、本文、宛先、表示名、生の Message-ID は書かない。
SPLIT が最新の受信を材料にしているかを調べるため、`split_diag` を最大50件と、
続けて `split_summary` を書く。
```json
{"ts":"...","event":"split_diag","thread_id":"mail:thread:...","topic_count":2,"latest_message_total":6,"latest_message_index":5,"latest_is_from_me":true,"latest_inbound_present":true,"latest_inbound_age_days":1,"latest_inbound_is_latest":false,"latest_topic_present":true,"latest_topic_index":0,"latest_topic_in_first3":true,"latest_topic_is_quote":false,"category":"wait"}
```
- `latest_inbound_is_latest` が `false` で `latest_is_from_me` が `true` なら、
  SPLIT の最新が自分の送信で、相手の最新回答より後である。
- `latest_topic_present` は最新メールが SPLIT の話題に残っているか。
  `latest_topic_in_first3` は画面が先頭3件だけを出すときに最新が見えるか。
  `latest_topic_is_quote` は最新の話題が引用部分かどうか。
- `split_summary` は `splits`、`latest_outbound`、`missing_latest_inbound`、
  `latest_topic_missing`、`latest_topic_not_in_first3` を持つ。

## 7.5 起動と更新のログ

`logs/lifecycle-history.jsonl` は、起動中の版の判定、停止、再起動、画面の開閉、終了時の後始末を1行1件で残す。

```json
{"ts":"2026-12-07T09:00:00+09:00","event":"startup_prepare","result":"stopped","reason":"version_mismatch","method":"api","from_version":"0.1.51","to_version":"0.1.52","waited_ms":120}
{"ts":"2026-12-23T09:05:00+09:00","event":"launcher_exit","result":"clean","reason":"window_closed","cleanup_ok":true,"child_exited":true,"orphan_replaced":false,"instance_present":false,"instance_lock_present":false,"shutdown_request_present":false,"launcher_lock_present":false,"from_version":"0.1.90","to_version":"0.1.90"}
```

- `event` は `startup_prepare`、`stop`、`start`、`window`、`launcher_exit` のどれか。
- `launcher_exit` は、ランチャーがロックを取ったあとの終了時に、後始末の結果を1件残す。後始末に失敗したときも残す。
- `result` は `stopped`、`started`、`opened`、`closed`、`skip`、`fail`、`clean`、`leftover` のどれか。
- `method` は `api`、`pid`、`app`、`browser`、空のどれか。`app` と `browser` は画面を開いた方法を表す。
- `reason` は `same_version`、`version_mismatch`、`version_unknown`、`not_running`、`stale_instance`、`shutdown_failed`、`restart_failed`、`window_opened`、`window_closed`、`heartbeat_timeout`、`shutdown_requested`、`server_stopped`、`window_failed`、`launcher_busy`、`storage_failed`、`server_start_failed`、`stop_failed`、`launcher_exception` のどれか。PID の確認に失敗したときは `pid_mismatch` か `pid_terminate_failed` を使う。
- `launcher_exit` の真偽値は、`child_exited` が子サーバの終了、`orphan_replaced` が管理外の同じ版のサーバを止めて起動し直したこと、`instance_present` が `instance.json`、`instance_lock_present` が `instance.lock`、`shutdown_request_present` が `shutdown.requested`、`launcher_lock_present` が `launcher.lock` の後始末後も残っていることを表す。
- `cleanup_ok` は、子プロセスが終了し、Windows では上の4つのファイルが残っていないことを表す。POSIX のロックファイルは残る前提なので判定に含めない。
- `from_version` と `to_version` は版だけを持つ。
- URL、起動トークン、実パス、件名、本文、宛先は書かない。
- 同じ内容を `airgap-history.jsonl` に重ねて書かない。古い記録で `launcher_exit` がない場合は未確認として扱う。

## 8. 実装

- `src/situation_board/logging_util.py`
  - `RunRecorder`: 実行の開始、ステージ、件数、品質、AI、機能、エラーを `last-run.json` と `run-history.jsonl` に書く。
  - `EventLogger`: `events.jsonl` に操作を書く。内容キーは落とす。
  - `save_doctor`: `doctor-latest.json` と `doctor-history.jsonl` を書く。
  - `bundle_logs`: zip を作り、`manifest.json` と `README.txt` を入れる。
  - `complete_first_run`: `first-run.json` を作る。
- `src/situation_board/server.py`
  - 起動時に環境確認、初回バンドル、`first-run.json` を作る。
  - `/api/logs/bundle`、`/api/logs`、`/api/first-run` を提供する。
  - `/api/open-mail` は失敗段階を理由コードに分け、`message` とハッシュ付きの `open_mail` を返す。
  - `/api/open-event` は同じ経路で予定を開き、`message` とハッシュ付きの `open_event` を返す。
- `src/situation_board/outlook_worker.py`
  - `open_mail` は `store_id` 付きで解決し、失敗したら `store_id` なしで1回だけ再試行する。
  - 予定も `open_mail` モードで開く。`GetItemFromID` はメールと予定で共通である。
- `packaging/app_control.py`
  - 起動中の版の判定、停止、再起動を行い、`lifecycle-history.jsonl` に版と理由、終了時の後始末の真偽値だけを書く。
- `packaging/launcher.py`
  - サーバとアプリウィンドウの寿命を持ち、画面を開いたときと閉じたとき、終了時の後始末の結果を `lifecycle-history.jsonl` に書く。
- `src/situation_board/__main__.py`
  - `logs`、`logs --bundle`、`doctor`、`build` を提供する。
- `src/situation_board/web/app.js`
  - `ログ` ボタン、初回バナー、パスのコピー。

## 9. テスト

`tests/test_logging.py` で次を確認する。

- `last-run.json` に件数と品質が入り、件名と本文が入らない。
- `events.jsonl` が内容キーを落とす。
- バンドルに必要なファイルが入り、`view.json` が入らない。
- `view-summary.json` に件名と本文が入らない。
- パスが `%USERPROFILE%` に置換される。
- 初回情報と一覧が動く。
- `tests/test_open_mail.py` で、ワーカーの起動、時間切れ、不正な出力、Outlook 未起動、
  アイテム未解決、表示拒否、COM 失敗、store_id 再試行を偽の値で確かめる。
  `open_mail` のログに生の EntryID/StoreID と例外の文面が入らないことも確かめる。
  `open_event` は同じ理由コードと短文を持ち、ログのイベント名が `open_event` になること、
  生の ID、件名、本文が入らないことも確かめる。

## 10. 限界と次の改善

- 分類の正解ラベルはまだ取っていない。`unknown_rate` と AI とルールの一致率まで。
- ACT 0 は品質の失敗として扱う。`act_ratio` だけでは、行動できるか分からない。
- 画面のパネル単位の閲覧時間は取っていない。操作回数まで。
- 試用の感想はログではなく、別の短いフォームで集める。
- ラベル付き評価を始めるときは、`logs/labels.jsonl` に匿名 ID と正解だけを置き、件名と本文を入れない。
- ログの自動削除、暗号化、共有フォルダへの自動送信は v0.1 では行わない。

## 11. 既知のログ不足

0.1.4 までのログ形式で、まだ調べにくい点。

- AIの失敗がタスク別（classify/daily/weekly/split_action）に分かれていない。
  `fallback_reasons` は全体集計なので、どの処理で起きたか分からない。
- AI調整の `context_source`、`thinking_control`、`json_mode`、`probed_at`、
  `exact_tokenizer` が `last-run.json` にない。`ai-profile.json` を見ないと分からない。
- SPLITの各話題の `source`、`message_index`、`received_at`、送信者ハッシュ、
  抜粋長、引用フラグ、`kind`、`who_acts`、`is_latest` が診断にない。
- split候補の全スレッド数、複数メッセージ数、候補数、表示件数、落ちた理由がない。
次の追加候補:

- `last-run.json` の `ai.tasks` に、タスク別の calls/success/failure/
  fallback/finish/truncated/reasoning_only を出す。
- `last-run.json` の `ai.profile` に、AI調整で使った値の出所を出す。
- `outlook-diagnostics.jsonl` の `thread_decision` は分類の判断材料までを出す。
  SPLIT の単位ごとのハッシュとメタデータはまだ出さない。
- split イベントに、候補数と表示件数を出す。

これらは本文、件名、送受信者、EntryID/StoreID の生値を含めない。

## 12. 補足の項目

`last-run.json` と `run-history.jsonl` は次の項目を持つ。古いキーも残す。

```json
{
  "app_version": "<version>",
  "release": "<release-id>",
  "started_from": "launcher",
  "config_hash": "<hash>",
  "prompt_versions": {
    "classify": "classify-v8",
    "daily": "daily-v7",
    "weekly": "weekly-v8",
    "split": "split-v1",
    "split_action": "split-action-v2",
    "split_chain": "split-chain-v1"
  },
  "stages": {
    "load": 0,
    "thread": 0,
    "classify": 0,
    "digest": 0,
    "split": 0,
    "total": 0
  },
  "ai": {
    "logical_calls": 0,
    "attempts": 0,
    "success": 0,
    "failure": 0,
    "truncated": 0,
    "truncated_retries": 0,
    "max_tokens_sent": null,
    "prompt_tokens_est_max": null,
    "tasks": {
      "classify": {"logical_calls": 0, "attempts": 0, "cache_hits": 0, "success": 0, "failure": 0},
      "daily": {"logical_calls": 0, "attempts": 0, "cache_hits": 0, "success": 0, "failure": 0},
      "weekly": {"logical_calls": 0, "attempts": 0, "cache_hits": 0, "success": 0, "failure": 0},
      "split_action": {"logical_calls": 0, "attempts": 0, "cache_hits": 0, "success": 0, "failure": 0},
      "split_chain": {"logical_calls": 0, "attempts": 0, "cache_hits": 0, "success": 0, "failure": 0}
    }
  },
  "features": {
    "ai_enabled": true,
    "ai_used": false,
    "ai_fallback": true,
    "ai_classify_applied": 0,
    "ai_classify_cached": 0,
    "ai_classify_error": null
  }
}
```

- `logical_calls` はタスクを依頼した回数。`calls` と `attempts` はキャッシュの利用を含む。
  `ai.tasks.<task>.cache_hits` はタスク別の再利用回数。旧ログで項目がない場合は不明。
  `attempts - cache_hits` で送信処理に進んだ回数が分かる。通信層の再試行は含まない。
- `truncated_retries` は、`finish_reason=length` で上限を増やして再試行した回数。
- `max_tokens_sent` は、その実行で送った出力上限の最大値。`prompt_tokens_est_max` は、
  送信前に見積もった入力トークンの最大値。どちらも予算の余りを見るために使う。
  値が無いときは `null` にする。
- `ai.diagnostics` は、失敗の切り分け用に本文を含めない数値と理由コードだけを直近16件ずつ残す。
  `rejections` は `task`、`reason`（`input_cap` か `context_overflow`）、`prompt_est`、`input_cap`、
  `context_window`、`margin`、`max_tokens`、`token_factor` を持つ。
  `summary_plans` は `task`、`plan_index`、`plan_count`、`thread_count`、`case_count`、`day_count`、
  `excerpt_chars`、`day_mode`、`days_keep`、`has_schedule`、`estimate`、`target`、`budget`、
  `max_tokens`、`input_cap`、`context_window`、`margin`、`ok`、`error`、`prompt_tokens`、
  `completion_tokens` を持つ。プロンプト本文、件名、本文は入らない。
- `quality` に `act_zero` と `act_candidates` を足す。ACT 0 の候補が何件出たかを見る。
- `doctor-latest.json` に `quick` と `skipped` を足す。`skipped` は見なかったチェックの ID。
- `usage.json` の更新に失敗したら、`events.jsonl` に `usage_write_failed` を残す。
- `outlook-diagnostics.jsonl` の thread に、単位ごとの `source`、`action_needed`、`is_latest` を足す。
- `error.txt` はアプリのバンドル対象にしない。利用者が確認用に置く場合だけ、共有前に伏せる。

## 13. エアギャップ検証ログ

エアギャップ先の検証ログの設計は [airgap-log.md](airgap-log.md) に置く。決定は ADR-0116 に記録した。

## 操作の時系列

activity.jsonl は1行1件の JSON とする。
session は起動ごとの乱数、seq は連番、elapsed_ms は開始からの経過時間とする。
flag は操作、競合、再確認、希望との一致、完了の状態を残す。
ref は起動ごとに変わる照合用ハッシュである。
検索は画面の経路とサーバーの処理を分ける。
search は実行結果、索引の同期範囲と変更件数、処理時間を記録する。
処理時間は `lock_wait_ms`（検索の排他待ち）、`prepare_ms`（準備全体）、`index_sync_ms`（索引同期）、`index_search_ms`（索引検索）、`archive_search_ms`（保管検索）、`archive_mode`（保管の方式。`none`、`fts5`、`like`、`skipped`、失敗時は `error`）に分ける。失敗時も、そこまで進んだ段階の値を残す。検索語、件名、本文、宛先は含めない。
仕事の件数、取得成否、共有、比較、確認と投稿、ヘルプや表示期間の操作も区別する。
回答の追記 `comment` の `count` は既に記録されたとして除いた文の数、`matches` は近いコメントの件数。
原文、根拠の文、追記案、送信者名、メールアドレスは含めない。

仕事一覧の `todo_view` は状態、件数、理由コード、所要時間だけを記録する。
ビューの条件、各行の件名と識別子は記録しない。
連携設定では `ticket_check` にサーバーの取得結果と所要時間を記録する。
`project_list` は候補が画面に出た件数、`project_selection` は利用者が選んだ件数、
`project_probe` は接続確認を始めた件数を表す。プロジェクト名、番号、絞り込みの語は記録しない。
起動履歴は版数、終了理由と待ち時間を残す。起動要求だけでは再起動の成功としない。
件名、本文、日時の実値、検索語、外部番号、URL、認証情報は入力に使わない。
現行ファイルと直前の1世代を集計し、先頭や途中に欠落があれば集計に示す。
