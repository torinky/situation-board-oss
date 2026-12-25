---
status: active
type: reference
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# データモデル

> 状態: この文書は SQLite を正本にする方針に沿う。
> v0.1.54 の実装は JSON で保存しており、移行は段階的に行う。
> 保存先の分割は ADR-0153 に従う。

## 1. 方針

- 利用者の判断は1つの SQLite にまとめる。再作成できるキャッシュは、寿命と大きさに応じて別ファイルに分ける（ADR-0153）。
- ソース固有のテーブルと、描画用の共通 `record` を分ける。
- `record` は `build` が作る素材化ビューである。元データではない。
- `data.json` は描画の契約。`record`、`work_item`、`digest` から作る。
- 本文の全文と添付は保存しない。
- ローカルの人間向けチケット番号は持たない。番号は Redmine または GitLab のものだけ。
- スキーマの版は `PRAGMA user_version` で持つ。
- AI 応答の再利用回数は実行ごとに `ai.tasks.<task>.cache_hits` に記録する。
  [ログ仕様](log-schema.md) に従い、入力と応答はログに含めない。
- 読み込みの内訳は `stages` にミリ秒で記録する。メールの併合用の索引は
  その回のメモリだけで使い、保存済みのメールと予定の形式は変えない。

## 2. 接続設定

```sql
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;
PRAGMA synchronous = NORMAL;
```

- 書き込みは `crawl`、`classify`、`digest`、`build` の各プロセスで排他する。
- 読み取りはサーバ。
- 取得と AI の同時実行はロックファイルで制御する。

## 3. テーブル

### 3.1 `source_run`

取得の実行履歴。

```sql
CREATE TABLE source_run (
  id INTEGER PRIMARY KEY,
  source TEXT NOT NULL,              -- outlook | redmine | gitlab | calendar | organization_ai
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL,              -- running | ok | error | timeout
  items_seen INTEGER NOT NULL DEFAULT 0,
  items_new INTEGER NOT NULL DEFAULT 0,
  items_updated INTEGER NOT NULL DEFAULT 0,
  error_code TEXT,
  error_detail TEXT
);
CREATE INDEX idx_source_run_source_started
  ON source_run(source, started_at DESC);
```

`error_detail` には本文、件名、宛先、チケット本文を入れない。エラーコードと短い原因だけ。

### 3.2 `mail_account`

```sql
CREATE TABLE mail_account (
  id TEXT PRIMARY KEY,               -- store_id + account
  store_id TEXT NOT NULL,
  display_name TEXT,
  smtp_address TEXT,
  is_default INTEGER NOT NULL DEFAULT 0,
  last_seen_at TEXT
);
```

### 3.3 `mail_folder`

```sql
CREATE TABLE mail_folder (
  id TEXT PRIMARY KEY,
  store_id TEXT NOT NULL,
  folder_path TEXT NOT NULL,
  default_type INTEGER,              -- olFolderInbox=6, olFolderSentMail=5 など
  display_name TEXT,
  last_seen_at TEXT
);
```

### 3.4 `mail_item`

メール1通のメタデータと抜粋。

```sql
CREATE TABLE mail_item (
  id TEXT PRIMARY KEY,               -- InternetMessageID または store_id:entry_id のハッシュ
  store_id TEXT NOT NULL,
  entry_id TEXT NOT NULL,
  internet_message_id_hash TEXT,
  in_reply_to_hash TEXT,             -- 親メールの InternetMessageID のハッシュ
  references_hashes_json TEXT,       -- 新しい順、最大20件
  conversation_index_hash TEXT,
  list_id_hash TEXT,
  auto_submitted INTEGER NOT NULL DEFAULT 0,
  precedence_bulk INTEGER NOT NULL DEFAULT 0,
  forwarded INTEGER NOT NULL DEFAULT 0,
  notice_source TEXT,                -- redmine / gitlab / github / NULL
  notice_role TEXT,                  -- me / other / own / unknown / NULL
  notice_reason TEXT,                -- assigned / watched / own_activity / forum_posted など
  conversation_id TEXT,
  conversation_topic TEXT,
  folder_id TEXT,
  received_at TEXT,
  sent_on TEXT,
  sender_name TEXT,
  sender_smtp TEXT,
  to_json TEXT,
  cc_json TEXT,
  subject TEXT,
  unread INTEGER,
  flag_status INTEGER,
  flag_due_by TEXT,
  importance INTEGER,
  sensitivity INTEGER,
  categories_json TEXT,
  has_attachments INTEGER NOT NULL DEFAULT 0,
  attachment_count INTEGER NOT NULL DEFAULT 0,
  size INTEGER,
  last_modification_time TEXT,
  body_excerpt TEXT,
  body_hash TEXT,
  body_fetched_at TEXT,
  external_ticket_refs_json TEXT,    -- 件名・本文から拾った明示番号
  first_seen_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL,
  is_deleted INTEGER NOT NULL DEFAULT 0,
  UNIQUE(store_id, entry_id)
);
CREATE INDEX idx_mail_item_conversation ON mail_item(conversation_id);
CREATE INDEX idx_mail_item_received ON mail_item(received_at DESC);
CREATE INDEX idx_mail_item_sender ON mail_item(sender_smtp);
CREATE INDEX idx_mail_item_internet_id ON mail_item(internet_message_id_hash);
```

- `to_json` と `cc_json` は表示用。厳密な照合には `Recipients` を使う。
- `body_excerpt` は短い抜粋。全文ではない。
- `body_hash` は、本文が変わったかの検知に使う。
- 添付名は保存しない。件数だけ。
- `external_ticket_refs_json` は `["REDMINE-12345"]` のような明示番号だけ。類似度による推定は入れない。
  抽出した番号は候補であり、照合を終えた関連は `work_item_link` に分ける。

### 3.5 `mail_thread`

スレッドの集約。

```sql
CREATE TABLE mail_thread (
  id TEXT PRIMARY KEY,               -- ConversationID、返信ヘッダ、ConversationTopic、正規化件名、メッセージ ID のハッシュ
  topic TEXT,                        -- 表示用の件名
  conversation_topic TEXT,           -- Outlook の ConversationTopic。まとめ方の手掛かり
  thread_key_kind TEXT,              -- conversation_id | conversation_topic | subject | message_id | merged_conversation_topic | reference | manual
  merge_guard TEXT,                  -- まとめたときの検査。まとめていなければ NULL
  merged_from_count INTEGER NOT NULL DEFAULT 0,
  participants_json TEXT,
  first_message_at TEXT,
  last_message_at TEXT,
  message_count INTEGER NOT NULL DEFAULT 0,
  last_message_id TEXT,
  last_sender_smtp TEXT,
  status TEXT NOT NULL,              -- needs_reply | waiting | deadline | important | new | updated | fyi | done
  priority INTEGER NOT NULL DEFAULT 0,
  needs_reply INTEGER NOT NULL DEFAULT 0,
  waiting_since TEXT,
  deadline TEXT,
  importance INTEGER,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_mail_thread_status_priority
  ON mail_thread(status, priority DESC, last_message_at DESC);
```

スレッドのまとめ方は、手動の指定、`In-Reply-To`、`References`、`ConversationID`、
返信の印がある `ConversationTopic`、返信の印がある正規化件名、メッセージ ID の順である。
返信ヘッダの親が範囲にないときは、`References` の次の親を探す。
`ConversationID` が同じメールは、手動の分割指定がない限り同じスレッドにする。
返信ヘッダで別の `ConversationID` につなぐときは、参加者、相手、14日以内（設定可）、向き、
StoreID、チケット番号、`List-Id`、転送を検査する。
`ConversationTopic` と件名でまとめるときは、生の件名が返信の印を持つことを必須にする。
返信の印がないメール、転送だけのメール、自動返信は、返信ヘッダがない限り件名でまとめない。
`thread_key_kind` は `conversation_id`、`conversation_topic`、`subject`、
`message_id`、`merged_conversation_topic`、`reference`、`manual` のどれかである。
`reference` は返信ヘッダでつないだスレッド、`manual` は利用者が分割・統合したスレッドである。
`merge_guard` はまとめたときの検査名だけを持ち、件名や本文を持たない。
`merged_from_count` はまとめる前の単位の数である。
`In-Reply-To`、`References` などはコード上で取得し、生値は保存しない。Windows 実機でのプロパティタグの確認は未確認である。

### 3.5.1 手動の分割・統合と別アドレス

`triage.sqlite3` の `triage_message_thread` と `triage_thread_alias` は、利用者が確定した分割・統合だけを持つ。

```json
{
  "version": 2,
  "thread_override": {
    "messages": {"mail:<hash>": "mail:thread:<hash>"},
    "aliases": {"mail:thread:<old>": "mail:thread:<new>"}
  }
}
```

- `messages` は、メールをどのスレッドへ置くかの指定である。キーは `mail:<hash>` で、生の EntryID や Message-ID ではない。
- `aliases` は、統合前のスレッド ID から統合後の ID への別名である。
- 分割の新しいスレッド ID は、選んだメール ID を並べた文字列の SHA-1 先頭8文字から作る。
  件名、本文、アドレスは ID に入れない。
- 統合では、元スレッドのメールをすべて統合先へ割り当て、旧 ID を別名に残す。
- トリアージ、工数、ベースラインの参照は別名をたどる。下書きは未実装であり、実装時に同じ規則を使う。
- 両方に判断があり、内容が食い違うときは新しい判断を残さず、そのスレッドを未判定に戻す。
  画面には「判断が競合したため、未判定に戻しました」と出す。
- 分割・統合の直後だけ、直前の `triage.sqlite3` の状態とベースラインをメモリに保持し、取り消しに使う。
  再起動をまたぐ取り消し履歴は保存しない。
- 別アドレスは `site/config.json` の `identity.address_aliases` に `{別アドレス: 代表アドレス}` で置く。
  相手分類とスレッド統合だけに使い、`view.json` とログには出さない。

### 3.5.2 案件管理の SQLite
案件、スレッド、送信者、工数、分割・統合の状態は `data/triage.sqlite3` に置く。
`triage.json` は初回の読み取りにだけ使い、移行が終わったら `triage.json.migrated` へ改名する。
- `triage_case`: 案件 ID のハッシュ、状態、理由、更新日時。
- `triage_thread`: スレッド ID、状態、理由、更新日時。
- `triage_manual`: スレッドを案件へ手動で割り当てた記録。
- `triage_sender`: 送信者アドレスのハッシュ、スパムかパートナーかの別。
- `triage_effort`: スレッド ID、工数モデル、分、修正前の値、更新日時。
- `triage_message_thread`: メール ID からスレッド ID への手動の割り当て。
- `triage_thread_alias`: 統合前のスレッド ID から統合後の ID への別名。
- `triage_meta`: schema_version と更新日時。
件名、本文、宛先、生の EntryID、StoreID、Message-ID は保存しない。
書き込みは1つのトランザクションで行い、途中の状態を残さない。

### 3.6 `external_issue`

Redmine または GitLab の課題キャッシュ。
検討ブランチの `ticket_feed.py` は `redmine.sqlite3` に `ticket_snapshot` と `external_issue` を持つ。
`connection` はサービス、接続先、本人 ID の組をハッシュした値。主キーは `connection` と `external_id`。
照合する番号は `connection`、`project_id`、`display_no` で一意にする。
課題の表示に必要な項目は `item` に JSON でまとめる。対象ごとの時刻と取得条件は `ticket_snapshot` に持つ。
以下の SQL は列を独立させる場合の設計案である。
正本は外部システムであり、このテーブルは読み取りの写しである。

```sql
CREATE TABLE external_issue (
  id INTEGER PRIMARY KEY,
  system TEXT NOT NULL,              -- redmine | gitlab
  connection_id TEXT NOT NULL,       -- 接続先と本人の組を識別する端末内のキー
  external_id TEXT NOT NULL,         -- 課題の API id
  project_id TEXT NOT NULL,          -- プロジェクトの API id
  display_no TEXT NOT NULL,          -- Redmine の id、GitLab の iid
  project TEXT,                      -- 表示名
  subject TEXT,
  status TEXT,
  assignee TEXT,
  due_date TEXT,
  updated_on TEXT,
  url TEXT,
  tracker TEXT,
  labels_json TEXT,
  description_excerpt TEXT,
  journal_count INTEGER NOT NULL DEFAULT 0,
  last_journal_at TEXT,
  last_journal_id TEXT,
  last_seen_at TEXT NOT NULL,
  UNIQUE(system, connection_id, external_id),
  UNIQUE(system, connection_id, project_id, display_no)
);
CREATE INDEX idx_external_issue_updated
  ON external_issue(system, connection_id, project_id, updated_on DESC);
CREATE INDEX idx_external_issue_due
  ON external_issue(due_date);
```

`connection_id` は URL、認証情報や利用者名を含まない。本人と接続先を確認したときだけ再利用する。
`project_id` と `external_id` は正規化した API の ID で、名前やパスから作らない。
表示番号を入力したときは対象プロジェクトを照合し、取得した課題 ID で [作業単位](data-model/ai-and-work.md) を引く。
キャッシュの行番号 `id` で別の DB の作業単位と結ばない。
本人が承認した回答の投稿は、同じ回答の二重送信を防ぐため `work_comment` にハッシュと送信状態を残す。
`description_excerpt` は要約に必要な短い抜粋だけ。
本文全体、添付、顧客名の一覧は保存しない。

### 3.7 `record`

描画用の共通表現。

```sql
CREATE TABLE record (
  id TEXT PRIMARY KEY,               -- source:kind:source_id
  source TEXT NOT NULL,              -- outlook | redmine | gitlab | external_app | calendar | organization_ai
  kind TEXT NOT NULL,                -- mail_thread | issue | merge_request | external_record | calendar_event
  source_id TEXT NOT NULL,
  thread_id TEXT,
  title TEXT,
  status TEXT,
  priority INTEGER NOT NULL DEFAULT 0,
  updated_at TEXT,
  received_at TEXT,
  due_at TEXT,
  next_action TEXT,
  people_json TEXT,
  tags_json TEXT,
  url TEXT,
  local_action_json TEXT,
  ticket_refs_json TEXT,             -- ["REDMINE-12345"]
  excerpt TEXT,
  metadata_json TEXT,
  primary_category TEXT,
  confidence REAL,
  classification_reason TEXT,
  as_of TEXT NOT NULL
);
CREATE INDEX idx_record_priority ON record(priority DESC, updated_at DESC);
CREATE INDEX idx_record_source ON record(source, kind);
CREATE INDEX idx_record_category ON record(primary_category);
```

`record` は `build` のたびに作り直してよい。
元データは `mail_item`、`mail_thread`、`external_issue` に残る。
分類は `classification` から結合する。

## 4. AI と作業層のテーブル

分類、差分、AI キャッシュ、要約、分割候補、作業単位、下書き、予定、イベント、`app_meta` は
[data-model/ai-and-work.md](data-model/ai-and-work.md) を参照する。

## 5. 保持期間

| データ | 既定 | 備考 |
|---|---|---|
| `mail_item` のメタデータ | 90日 | 変更があれば延長 |
| `body_excerpt` | 14日 | 期限が来たら NULL にする |
| `mail_thread` | 90日 | メールと同じ |
| `external_issue` | 90日 | 外部チケットの写し |
| `classification` | 30日 | 内容が変われば再分類 |
| `diff` | 90日 | 検証用 |
| `ai_cache` | 30日 | 同じ内容の再分類・再要約を避ける |
| `digest` | 365日 | 週次の傾向を見るため。v0.1.7 の `digests.json` は暫定で14日 |
| `split_suggestion` | 30日 | 採用・却下の記録は残す |
| `work_item` | 無期限 | ユーザーが削除するまで残す |
| `work_item_link` | 作業単位と同じ | 削除でカスケード |
| `work_item_event` | 作業単位と同じ | 追跡の履歴 |
| `draft` | 90日 | `created_in_outlook` は30日 |
| `calendar_event` | 30日 | デモ後。先の予定だけ保持 |
| `event` | 180日 | 検証用 |
| `source_run` | 30日 | 障害調査用 |

削除は取得の最後に、バッチで行う。
`VACUUM` は月1回まで。頻繁に実行しない。

## 6. 表示データとの関係

v0.1 の画面が読む表示データは `view.json` の schema_version 20 であり、契約は
[view-schema.md](view-schema.md) を正本とする。
0.1.41 の実装は 12、0.1.42 は 13、0.1.43 は 14、0.1.44 は 15、0.1.45 は 16 である。
15 では、分類の定義を `workflow.categories` に持ち、`view.json` の `categories` と
分類別の `counts` に反映する。長期的な `category` テーブルの案は変えない。
16 では、回答の返信を完了とは別に示す `answered_by_reply`、`answer_source`、
`answer_basis` を `threads` に足す。
17 では、最後に送った宛先 `last_to`、`last_cc` と最新の受信 `latest_received_*` を足す。
18 では、最新メッセージの `folder_path`、`folder_name` を `threads` に、
抽出の監査 `audit` を `sources` に足す。フォルダは `mail_folder`、メッセージの所属は
`mail_item.folder_id` が受ける。
19 では、予定に Outlook で開く `local_action` を足す。予定表への書き込みは行わない。
20 では、最後に送った宛先のアドレス `last_to_emails`、`last_cc_emails` を `threads` に足す。
メール詳細から相手を分類するときに、表示名だけでなく住所も設定へ入れられるようにするためである。
住所は `mail-cache.json` にある `to` / `cc` から作り、小文字にそろえる。取れない要素は空文字にし、表示名だけの登録は残す。
学習した住所を別のファイルにためる案は、ADR-0140 で今は採らない。

いまは SQLite の `digest` テーブルをまだ作っていない。
日次要約は `data/digests.json` に日付ごとに保存し、週次はその7日分から作る。
保存するのは要約、4状態の仕事、件数、短い根拠だけである。14日分を残す。
SQLite を入れるときは、このファイルから `digest` テーブルへ移す。

期限フラグの双方向連携は本人の明示操作に限る。メール取得は期限候補 `due_hint` を読む。
候補が空でも、解除や完了を判定できない。連携時は対象のストアとメールを組にしたハッシュ、取得状態、
フラグ状態、期限、最終変更日時、本人の操作と反映状態を分ける。未確認の値を Outlook に書き戻さない。

各会話の `task_flags` はメール1通ごとに取得したフラグと期限を保持する。
仕事の組み立てには表示期間で絞る前の取得済みの会話を使う。
古いメールの更新差分はキャッシュに同じストアとメールがある場合に反映する。
本人の操作で確認したフラグと期限は `mail-flag-cache.json` に差分で保存する（ADR-0187）。
世代と元の1通を照合し、次のメール取得で統合する。取得日時は進めない。
完了の一括受付はキーと表示時の版の組を最大20件受け取り、各操作の結果を入力順で返す（ADR-0188）。
Outlook の To Do リストそのものの取得件数ではない。
メールは `data/mail-cache.json` に30日分を残す。
件名、宛先、短い本文、期限、チケット番号だけを持ち、添付と全文は持たない。
返信関係は `in_reply_to_hash`、`references_hashes`、`conversation_index_hash`、
`list_id_hash`、`auto_submitted`、`precedence_bulk`、`forwarded` を持つ。
チケット通知は `notice_source`、`notice_role`、`notice_reason` を持つ。
値は列挙した役割と理由だけで、ログイン、担当者名、生のヘッダは持たない。
ハッシュは `InternetMessageID` と同じ正規化と SHA-1 を使い、生のヘッダは持たない。
未知の新しい版のキャッシュは読まず、上書きもしない。更新を戻したときに新しい項目を失わないためである。
表示期間を広げるときは、このキャッシュから `view.json` を作り直さずに絞る。
SQLite を入れるときは、`mail_item` と `mail_thread` へ移す。

人の工数は、`data/triage.sqlite3` の `triage_effort` に置く。
キーはスレッドのハッシュ ID。値は `model_id`、`minutes`、`updated_at`、最初の修正前の値 `base` だけを持つ。
件名、本文、宛先は持たない。`work_item` を作ったとき、この記録を移す。

予定は `data/calendar-cache.json` に保持期間の分だけ残す。
`as_of`、状態、取得時刻と、予定の時刻、件名、場所、終日・仮・非公開の別、
Teams の参加 URL、件名の明示番号を持つ。
本文、参加者、主催者、添付は持たない。取得に失敗したときは前回の内容を消さない。
SQLite を入れるときは、`calendar_event` へ移す。

この文書の `record`、`diff`、`digest`、`split_suggestion` は DB 側の長期モデルである。
表示用の `data.json`（schema_version 2）の旧案は、現在の実装ではない。
現在の実装は、この旧案ではなく `view.json` を書く。

## 7. マイグレーション

- `PRAGMA user_version` を使う。現行は `2`。
- 以下は v1 から v2 への手順。複数プロジェクトに移すときは別の版で扱う。
  旧番号を API の ID とみなさず、接続先、本人、プロジェクトと課題の一致を検証する。
  特定できない参照は元の注釈とともに照合待ちに残し、自動で結ばない。
- v1 の `ticket`、`ticket_link`、`ticket_event`、`ticket_seq_*` は v2 で廃止する。
- 移行前にバックアップを取る。
- `ticket` は `work_item` へ移す。
  - `external_system`、`external_id`、`external_url` をそのまま移す。
  - `status` は `triage -> inbox`、それ以外は同じ名前を `local_status` に移す。
  - `title`、`next_action`、`due_at`、`priority`、`effort_minutes`、`source_excerpt`、`tags_json` を移す。
  - 旧 `id` は `legacy_ref` に入れる。画面には出さない。
- `ticket_link` は `work_item_link` へ移す。`ticket_id` を新しい `work_item.id` に読み替える。
- `ticket_event` は `work_item_event` へ移す。
- 移行は1つのトランザクションで行う。
- 失敗したらロールバックし、バックアップを戻す。
- 古いアプリで新しい DB を開かない。`schema_version` が高ければ起動を拒否する。
- 移行の履歴は `src/situation_board/migrations/` に置く。

## 8. 検索索引

検索専用の課題は、選択プロジェクトの閲覧可能な一覧から取得する。担当外・完了済みも含む。
取得元、プロジェクト、番号、件名、説明の抜粋、担当、状態、期限、更新日時を使う。
仕事一覧にある課題の直近コメントと添付名は維持する。キーは接続先と課題 ID から作り、同一課題は1件とする。
検索専用の課題は仕事の判定、メールの紐づけ、コメント投稿の候補に渡さない。
検索応答の `issue` 行には表示に必要な課題情報と画面用 URL だけを補う。取得失敗は0件と区別する。

検索用の保管は `archive_cursor` に確定済みフォルダ数と現在のフォルダで処理した位置を保存する。
中断した位置を再試行し、繰り返し読めない位置は同じローカル DB に保留して先へ進む。
保留がある間は完了にしない。選択フォルダの変更時やフォルダ数の変化時に位置を取り直す。

課題の検索キーは `issue:` と接続先・外部 ID から作った仕事のキーをつなぐ。
対象は本人の選択範囲と閲覧権限で絞った課題だけ。件名、短い抜粋、取得した直近のコメント、
担当、状態、期限、番号、プロジェクト名、添付のファイル名を含める。添付の中身は含めない。
対象変更時は読み取り前に差分を確定する。失敗時は前の結果を返さず次回に再試行する。

- 表示用の `view.json` とは別に `app_data_dir(config)/search.sqlite3` を作り、メール（完了・非表示を含む）、BRIEF、WEEK、分割候補、予定、課題を索引する。
- `search_document` は `id`、`search_key`、`kind`、`subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due`、`at`、`hidden`、`unread`、`message_count`、`content_hash`、`updated_at` を持つ。`id` と `search_key` は同じ値で画面の `data-search-key` と一致し、`kind` は `mail`、`brief`、`weekly`、`split`、`schedule`、`issue` のいずれか。`hidden` は完了・非表示のメールで 1 になる。`at` はメールの最終受信、分割候補の受信、予定の開始を並べるための ISO 時刻で、値が無い行は空にする。
- 索引に入れるのはメタデータと抜粋だけ。メール本文の全体と添付は保存しない。
- FTS5 の `search_fts` は `subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due` を索引する。`trigram`、`unicode61` の順に試し、使えなければ `LIKE` だけにする。3文字以上の語は `trigram` で調べ、項目を絞った検索は FTS5 の列指定で対象を限定する。
- `search_fts_short` は各文字を16進のトークンにした `unicode61` の補助索引である。3文字未満の語が混ざる検索、項目を絞った検索、除外語だけの検索はこの索引で調べ、本文全体の `LIKE` 走査をしない。除外語も補助索引の `NOT IN` で除く。FTS5 が使えない環境だけ `LIKE` に落とす。
- サーバの起動後に、検索用の索引の同期とメール保管の補助索引の作成をバックグラウンドで温める。作成中に検索が来たら待たず、補助索引がまだ無い検索は `LIKE` で応答する。作成は100件ごとにコミットし、保管の書き込みを長く止めない。
- `content_hash` が変わった行だけを更新し、`view.json` から消えた id は索引から消す。`schema_version` が変わった DB は索引だけを作り直す。
- `GET /api/search` は `q`、`limit`、`offset`、`scopes`、`fields`、`sort` を受ける。`scopes` は `mail`、`brief`、`weekly`、`split`、`schedule`、`hidden` のカンマ区切りで、`hidden` は種類ではなく完了・非表示を含める指定である。`fields` は `subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due` のカンマ区切りで、指定が無ければすべて、未知の値は無視する。`sort` は `relevance`、`newest`、`due` のいずれかで、省略時と未知の値は `relevance` にする。
- `mail` を含む検索では、索引の一致の後に、検索用の保管にしか無いメールの一致を続ける。索引の一致に出たメッセージは保管側から除く。`total` と `count` は両方の一致の合計にし、`offset` と `limit` はその合計に対して切り出す。
- `relevance` は FTS5 の `bm25`、`LIKE` では更新の新しい順にする。`newest` は `at` の新しい順、`due` は `due` の近い順にし、空の値は最後へ置く。並び順が同じ行は関連度で決める。
- 応答は `schema_version` 4 の独立した契約を返す。`results[]` は `id`、`key`、`kind`、`title`、`subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due`、`at`、`hidden`、`unread`、`message_count`、`matched` を持ち、`sort` に実際に使った並び順を返す。
- `state` は索引が空なら `empty`、DB の失敗なら `error` とし、0件と混同しない。0件は `ready` と `count: 0` で返す。

## 9. テスト用 fixture

- `fixtures/sample_data.json` は匿名の `data.json`。
- 実在の人名、メールアドレス、件名、会社名、チケット番号を使わない。
- 外部番号は `REDMINE-12345`、`GITLAB-45` のような架空値にする。
- 日付は固定値にする。現在時刻に依存しない。
- テストは fixture だけで回す。Outlook と Redmine を必要としない。

個人のフラグ同期は [作業層](data-model/ai-and-work.md) に希望と確認値を分けて記録する。

## 操作の記録

仕事の正本と操作の記録を分ける。
記録は起動単位とし、保存済みのメール識別子を持ち帰らない。
[操作の記録形式](log-schema.md) を参照する。

## Outlook の To Do

仕事一覧での読み取りは `POST /api/work/todos` に分ける。成功時は総件数と各行の照合用ハッシュ、
種類、通常公開の件名だけを返す。公開度が不明な行の件名も空にする。照合できない行は単独で表示する。
この読み取り結果は保存せず、検索や AI に渡さない。失敗は 0 件と区別する。

## 回答の追記

受信回答の送信者名とアドレスは既存の `sender_name`、`sender_email` を使う。
確認キーは対象、送信者、回答と履歴に結び付ける。編集時には本文とアドレスの表示選択だけを受け付ける。
確認時に組み立てた全文を端末のメモリに短時間だけ保持する。投稿時は確認キーでその全文を参照する。
永続化するのは従来のハッシュ、結果と受領記録だけとする。

## 課題連携の識別

連携の設定はサービスごとの `enabled` を保持する。画面に渡す `service` は
`off`、`redmine`、`gitlab`、`both` のいずれかとする。選択中のタブは保存しない。
仕事一覧のプロジェクトと課題は `service` を持つ。登録先にはサービスとプロジェクト ID を指定する。
取得記録はサービスごとの接続と本人を識別するハッシュで分ける。
メールの複数の明示番号は関連候補に使う。異なるサービスの番号を一つの課題にまとめない。

## ブラウザの表示状態

`sb-board-panel-v1` は補助パネルの選択を localStorage に保存する。値は `schedule`、`brief`、`stats`、`none` のどれかで、`none` は全て閉じた選択を表す。値がないときは `brief` を開く。
`sb-ui-state` は同日・同一タブ・同じ期間の位置を sessionStorage に保持する。復元時に日付、期間、ページ番号を検査する。
件名や本文などの表示内容は保存しない。保存期間は ADR-0185 に従う。
