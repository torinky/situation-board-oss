---
status: active
type: reference
owner: torinky
updated: 2026-11-30
applies_to: v0.1.45
supersedes: []
superseded_by: null
---

# データモデル

> 状態: この文書は SQLite を正本にする方針に沿う。
> v0.1.45 の実装は JSON で保存しており、移行は段階的に行う。

## 1. 方針

- SQLite を1ファイルで使う。
- ソース固有のテーブルと、描画用の共通 `record` を分ける。
- `record` は `build` が作る素材化ビューである。元データではない。
- `data.json` は描画の契約。`record`、`work_item`、`digest` から作る。
- 本文の全文と添付は保存しない。
- ローカルの人間向けチケット番号は持たない。番号は Redmine または GitLab のものだけ。
- スキーマの版は `PRAGMA user_version` で持つ。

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

### 3.5 `mail_thread`

スレッドの集約。

```sql
CREATE TABLE mail_thread (
  id TEXT PRIMARY KEY,               -- conversation_id または正規化件名のハッシュ
  topic TEXT,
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

### 3.6 `external_issue`

Redmine または GitLab の課題キャッシュ。
正本は外部システムであり、このテーブルは読み取りの写しである。

```sql
CREATE TABLE external_issue (
  id INTEGER PRIMARY KEY,
  system TEXT NOT NULL,              -- redmine | gitlab
  external_id TEXT NOT NULL,         -- 12345, 45
  project TEXT,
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
  UNIQUE(system, external_id)
);
CREATE INDEX idx_external_issue_updated
  ON external_issue(system, updated_on DESC);
CREATE INDEX idx_external_issue_due
  ON external_issue(due_date);
```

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

### 3.8 `classification`

AI と決定的ルールによる分類のキャッシュ。

```sql
CREATE TABLE classification (
  record_id TEXT PRIMARY KEY,
  source TEXT NOT NULL,
  source_id TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  primary_category TEXT NOT NULL,
  secondary_tags_json TEXT,
  confidence REAL,
  reason TEXT,
  model TEXT,
  prompt_version TEXT NOT NULL,
  classified_at TEXT NOT NULL
);
CREATE INDEX idx_classification_category
  ON classification(primary_category, confidence DESC);
```

`content_hash` が変わったら再分類する。
AI が落ちた場合は、決定的なカテゴリだけを入れる。

### 3.9 `diff`

前回の起動時から変わったもの。

```sql
CREATE TABLE diff (
  id INTEGER PRIMARY KEY,
  record_id TEXT NOT NULL,
  change_type TEXT NOT NULL,         -- new | updated | waiting | needs_reply | deadline | resolved | classified | split_suggested | work_item_linked | draft_created | digest_updated | schedule_conflict
  changed_at TEXT NOT NULL,
  previous_state_json TEXT,
  current_state_json TEXT,
  ai_json TEXT,
  model TEXT,
  prompt_version TEXT,
  created_at TEXT NOT NULL,
  UNIQUE(record_id, change_type, changed_at)
);
CREATE INDEX idx_diff_changed ON diff(changed_at DESC);
```

### 3.10 `ai_cache`

同じ内容を何度も分類・要約しないためのキャッシュ。

```sql
CREATE TABLE ai_cache (
  key TEXT PRIMARY KEY,              -- hash(kind, record_id, content_hash, prompt_version)
  kind TEXT NOT NULL,                -- classification | split | daily | weekly | draft | annotation
  record_id TEXT,
  content_hash TEXT,
  prompt_version TEXT NOT NULL,
  model TEXT,
  result_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_ai_cache_kind ON ai_cache(kind, created_at DESC);
```

### 3.11 `digest`

1日要約と1週間要約。

```sql
CREATE TABLE digest (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL,                -- daily | weekly
  period_start TEXT NOT NULL,
  period_end TEXT NOT NULL,
  generated_at TEXT NOT NULL,
  model TEXT,
  prompt_version TEXT NOT NULL,
  body_json TEXT NOT NULL,
  status TEXT NOT NULL,              -- ok | fallback | error
  UNIQUE(kind, period_start, period_end)
);
CREATE INDEX idx_digest_period ON digest(kind, period_end DESC);
```

`body_json` には、見出し、overview、activity、report、insights、work、bullet、counts、unknowns を入れる。
本文の全文やメールアドレスは入れない。
v0.1.7 の暫定保存 `data/digests.json` も同じ形を使う。

### 3.12 `split_suggestion`

チェーンメールの分割候補。

```sql
CREATE TABLE split_suggestion (
  id INTEGER PRIMARY KEY,
  source_record_id TEXT NOT NULL,
  source_message_id TEXT,
  content_hash TEXT NOT NULL,
  topics_json TEXT NOT NULL,
  model TEXT,
  prompt_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  status TEXT NOT NULL               -- suggested | accepted | dismissed
);
CREATE INDEX idx_split_source ON split_suggestion(source_record_id);
```

`topics_json` の各要素は、見出し、抜粋、種類、誰が動くか、期限候補、既存チケット候補、確信度を持つ。
採用・却下は人が行う。

### 3.13 `work_item`

ローカルの作業単位。チケットそのものではなく、外部チケットへの個人の注釈である。
人間が見る番号は持たない。`id` は内部 ID であり、画面にもメールにも出さない。

```sql
CREATE TABLE work_item (
  id INTEGER PRIMARY KEY,
  external_system TEXT,              -- redmine | gitlab | NULL
  external_id TEXT,                  -- 12345, 45
  external_url TEXT,
  title TEXT NOT NULL,
  local_status TEXT NOT NULL,        -- inbox | open | waiting | blocked | done | archived
  next_action TEXT,
  due_at TEXT,
  priority INTEGER NOT NULL DEFAULT 0,
  effort_minutes INTEGER,
  source_excerpt TEXT,
  tags_json TEXT,
  legacy_ref TEXT,                   -- 旧ローカル番号。移行専用。画面に出さない
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  closed_at TEXT,
  CHECK (
    (external_system IS NULL AND external_id IS NULL) OR
    (external_system IS NOT NULL AND external_id IS NOT NULL)
  ),
  UNIQUE(external_system, external_id)
);
CREATE INDEX idx_work_item_status_due ON work_item(local_status, due_at);
CREATE INDEX idx_work_item_updated ON work_item(updated_at DESC);
CREATE INDEX idx_work_item_external ON work_item(external_system, external_id);
```

`source_excerpt` は、選択部分から作ったときの短い抜粋である。
本文全体を保存しない。

`legacy_ref` は、旧版の `SB-YYYY-NNN` を移行したときだけ入れる。
新しい作業単位には付けない。
画面、メール、`data.json` の表示用フィールドには出さない。

### 3.14 `work_item_link`

メールと作業単位の多対多の紐づけ。

```sql
CREATE TABLE work_item_link (
  id INTEGER PRIMARY KEY,
  work_item_id INTEGER NOT NULL REFERENCES work_item(id) ON DELETE CASCADE,
  source TEXT NOT NULL,              -- outlook | redmine | gitlab | organization_ai | local
  kind TEXT NOT NULL,                -- origin | split | update | reply | related | attachment
  source_id TEXT NOT NULL,           -- mail_item.id, mail_thread.id, record.id
  source_url TEXT,
  excerpt TEXT,
  linked_at TEXT NOT NULL,
  UNIQUE(work_item_id, source, source_id, kind)
);
CREATE INDEX idx_work_item_link_item ON work_item_link(work_item_id);
CREATE INDEX idx_work_item_link_source ON work_item_link(source, source_id);
```

`kind='split'` のときは、`excerpt` に分割した部分を残す。
1つのメールが複数の作業単位に `split` で紐づくことを許す。

### 3.15 `draft`

返信の下書き。送信はしない。

```sql
CREATE TABLE draft (
  id INTEGER PRIMARY KEY,
  work_item_id INTEGER REFERENCES work_item(id) ON DELETE SET NULL,
  external_system TEXT,              -- redmine | gitlab
  external_id TEXT,                  -- 件名に載せる番号
  source_message_id TEXT,
  kind TEXT NOT NULL,                -- ack | answer | request | status | decline | schedule
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  status TEXT NOT NULL,              -- suggested | copied | created_in_outlook | discarded
  model TEXT,
  prompt_version TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_draft_item ON draft(work_item_id, created_at DESC);
```

`body` はローカルの DB にだけ保存する。
ログに全文を残さない。
`status='created_in_outlook'` は、`Display()` に成功したときだけ付ける。
`external_system` と `external_id` が空の下書きは作らない。

### 3.16 `work_item_event`

作業単位の変更履歴。追跡と検証に使う。

```sql
CREATE TABLE work_item_event (
  id INTEGER PRIMARY KEY,
  work_item_id INTEGER NOT NULL REFERENCES work_item(id) ON DELETE CASCADE,
  at TEXT NOT NULL,
  kind TEXT NOT NULL,                -- created | linked | split | status | due | draft | note | issue_opened
  detail_json TEXT
);
CREATE INDEX idx_work_item_event_item ON work_item_event(work_item_id, at DESC);
```

### 3.17 `calendar_event`

予定表の読み取り結果。デモ後。
書き込みはしない。

```sql
CREATE TABLE calendar_event (
  id TEXT PRIMARY KEY,               -- 予定IDのハッシュ。生の ID は保存しない
  subject TEXT NOT NULL,             -- 非公開・機密は「予定あり」
  start_at TEXT NOT NULL,
  end_at TEXT NOT NULL,
  is_all_day INTEGER NOT NULL DEFAULT 0,
  is_private INTEGER NOT NULL DEFAULT 0,
  is_tentative INTEGER NOT NULL DEFAULT 0,
  location TEXT,                     -- 非公開・機密は NULL
  online_meeting_provider TEXT,      -- teams。無ければ NULL
  online_meeting_url TEXT,           -- https の参加 URL。無ければ NULL
  ticket_refs_json TEXT,             -- 件名の明示番号。無ければ NULL
  source_id TEXT,
  last_seen_at TEXT NOT NULL
);
CREATE INDEX idx_calendar_start ON calendar_event(start_at);
```

予定の本文、参加者、主催者、添付は保存しない。
件名、時刻、場所、終日・仮・非公開の別、Teams の参加 URL、件名の明示番号だけを保存する。
本文は Teams の参加 URL を抽出するためだけに読み、保存しない。
非公開・機密の予定は、Outlook ワーカーの時点で件名を「予定あり」にし、場所、参加 URL、
チケット番号を落とす。本文も読まない。
アプリ本体は、非公開の予定の元の件名と場所を受け取らない。

C1 では SQLite ではなく `data/calendar-cache.json` に同じ項目を保存する。
`organizer`、`busy_status`、`recurrence_state` は持たない。
必要になったとき、外側の予定への参照だけを足す。
キャッシュの版は 2 に上げる。旧キャッシュは新しい項目を `null` として読む。

### 3.18 `event`

検証用のローカル計測。外部に送らない。

```sql
CREATE TABLE event (
  id INTEGER PRIMARY KEY,
  at TEXT NOT NULL,
  kind TEXT NOT NULL,                -- open | refresh | open_mail | classify_view | split_view | split_accept | daily_view | weekly_view | source_open | work_item_link | issue_open_new | draft_create | draft_open | ai_feedback | error
  detail_json TEXT
);
CREATE INDEX idx_event_at ON event(at DESC);
```

### 3.19 `app_meta`

```sql
CREATE TABLE app_meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
```

- `last_success_outlook`: 最後に成功したメール取得時刻。
- `last_success_redmine`: 最後に成功した Redmine 取得時刻。
- `last_success_gitlab`: 最後に成功した GitLab 取得時刻。
- `last_build`: 最後に `data.json` を書いた時刻。
- `last_daily_digest`: 最後に日次要約を生成した時刻。
- `last_weekly_digest`: 最後に週次要約を生成した時刻。
- `prompt_version`: 現在のプロンプト版。
- `installed_version`: 実行中の版。
- `ticket_system`: `redmine` または `gitlab`。
- `ticket_id_format`: `prefixed` または `native`。

## 4. 保持期間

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

## 5. 表示データとの関係

v0.1 の画面が読む表示データは `view.json` の schema_version 16 であり、契約は
[view-schema.md](view-schema.md) を正本とする。
0.1.41 の実装は 12、0.1.42 は 13、0.1.43 は 14、0.1.44 は 15、0.1.45 は 16 である。
15 では、分類の定義を `workflow.categories` に持ち、`view.json` の `categories` と
分類別の `counts` に反映する。長期的な `category` テーブルの案は変えない。
16 では、回答の返信を完了とは別に示す `answered_by_reply`、`answer_source`、
`answer_basis` を `threads` に足す。

v0.1.7 では、SQLite の `digest` テーブルをまだ作っていない。
日次要約は `data/digests.json` に日付ごとに保存し、週次はその7日分から作る。
保存するのは要約、4状態の仕事、件数、短い根拠だけである。14日分を残す。
SQLite を入れるときは、このファイルから `digest` テーブルへ移す。

メールは `data/mail-cache.json` に30日分を残す。
件名、宛先、短い本文、期限、チケット番号だけを持ち、添付と全文は持たない。
表示期間を広げるときは、このキャッシュから `view.json` を作り直さずに絞る。
SQLite を入れるときは、`mail_item` と `mail_thread` へ移す。

人の工数は、`work_item` の SQLite ができるまで `data/triage.json` の `effort` に置く。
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

## 6. マイグレーション

- `PRAGMA user_version` を使う。現行は `2`。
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

## 7. 索引の方針

- デモでは全文検索を入れない。
- 件名、送信者、日付、状態、優先度、外部チケット番号で絞る。
- 外部チケット番号は完全一致の索引を張る。件名の部分一致より先に引く。
- 分類は `primary_category` と `confidence` で絞る。
- 日本語の全文検索が必要になったら、FTS5 の trigram か、外部の検索ライブラリを検討する。
  ただし、依存と DB サイズが増えるため、デモ後にする。

## 8. テスト用 fixture

- `fixtures/sample_data.json` は匿名の `data.json`。
- 実在の人名、メールアドレス、件名、会社名、チケット番号を使わない。
- 外部番号は `REDMINE-12345`、`GITLAB-45` のような架空値にする。
- 日付は固定値にする。現在時刻に依存しない。
- テストは fixture だけで回す。Outlook と Redmine を必要としない。
