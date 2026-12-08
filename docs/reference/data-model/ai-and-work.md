---
status: active
type: reference
owner: torinky
updated: 2026-11-30
applies_to: v0.1.45
supersedes: []
superseded_by: null
---

# AI と作業層のデータモデル

この文書は、[../data-model.md](../data-model.md) の続きである。
分類、AI キャッシュ、要約、分割候補、作業単位、下書き、予定、イベント、`app_meta` の
テーブルを決める。取得元と `record` のテーブルは本体を参照する。

## 1. `classification`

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

## 2. `diff`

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

## 3. `ai_cache`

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

## 4. `digest`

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

## 5. `split_suggestion`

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

## 6. `work_item`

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

## 7. `work_item_link`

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

## 8. `draft`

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

## 9. `work_item_event`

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

## 10. `calendar_event`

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
Outlook で開くための `EntryID` と `StoreID` は、このキャッシュにだけ持つ。
`view.json` では `local_action` の中だけに出す。
キャッシュの版は 3 に上げる。旧版のキャッシュは読まず、次の取得で作り直す。
版が新しくても ID の無い項目は、`local_action` を付けずに読む。

## 11. `event`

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

## 12. `app_meta`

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
