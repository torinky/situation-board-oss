---
status: active
type: reference
owner: torinky
updated: 2026-12-11
applies_to: v0.1.74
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

メールは `data/mail-cache.json` に30日分を残す。
件名、宛先、短い本文、期限、チケット番号だけを持ち、添付と全文は持たない。
返信関係は `in_reply_to_hash`、`references_hashes`、`conversation_index_hash`、
`list_id_hash`、`auto_submitted`、`precedence_bulk`、`forwarded` を持つ。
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

- 表示用の `view.json` とは別に `app_data_dir(config)/search.sqlite3` を作り、メール（完了・非表示を含む）、BRIEF、WEEK、分割候補、予定を索引する。
- `search_document` は `id`、`search_key`、`kind`、`subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due`、`at`、`hidden`、`unread`、`message_count`、`content_hash`、`updated_at` を持つ。`id` と `search_key` は同じ値で画面の `data-search-key` と一致し、`kind` は `mail`、`brief`、`weekly`、`split`、`schedule`、`hidden` は完了・非表示のメールで 1 になる。`at` はメールの最終受信、分割候補の受信、予定の開始を並べるための ISO 時刻で、値が無い行は空にする。
- 索引に入れるのはメタデータと抜粋だけ。メール本文の全体と添付は保存しない。
- FTS5 の `search_fts` は `subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due` を索引する。`trigram`、`unicode61` の順に試し、使えなければ `LIKE` だけにする。2文字以下の語と、項目を絞った検索は `LIKE` で補い、対象は指定された項目だけにする。
- `content_hash` が変わった行だけを更新し、`view.json` から消えた id は索引から消す。`schema_version` が変わった DB は索引だけを作り直す。
- `GET /api/search` は `q`、`limit`、`offset`、`scopes`、`fields`、`sort` を受ける。`scopes` は `mail`、`brief`、`weekly`、`split`、`schedule`、`hidden` のカンマ区切りで、`hidden` は種類ではなく完了・非表示を含める指定である。`fields` は `subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due` のカンマ区切りで、指定が無ければすべて、未知の値は無視する。`sort` は `relevance`、`newest`、`due` のいずれかで、省略時と未知の値は `relevance` にする。
- `mail` を含む検索では、索引の一致の後に、検索用の保管にしか無いメールの一致を続ける。索引の一致に出たメッセージは保管側から除く。`total` と `count` は両方の一致の合計にし、`offset` と `limit` はその合計に対して切り出す。
- `relevance` は FTS5 の `bm25`、`LIKE` では更新の新しい順にする。`newest` は `at` の新しい順、`due` は `due` の近い順にし、空の値は最後へ置く。並び順が同じ行は関連度で決める。
- 応答は `schema_version` 3 の独立した契約を返す。`results[]` は `id`、`key`、`kind`、`title`、`subject`、`excerpt`、`sender`、`folder`、`category`、`ticket`、`due`、`at`、`hidden`、`unread`、`message_count`、`matched` を持ち、`sort` に実際に使った並び順を返す。
- `state` は索引が空なら `empty`、DB の失敗なら `error` とし、0件と混同しない。0件は `ready` と `count: 0` で返す。

## 9. テスト用 fixture

- `fixtures/sample_data.json` は匿名の `data.json`。
- 実在の人名、メールアドレス、件名、会社名、チケット番号を使わない。
- 外部番号は `REDMINE-12345`、`GITLAB-45` のような架空値にする。
- 日付は固定値にする。現在時刻に依存しない。
- テストは fixture だけで回す。Outlook と Redmine を必要としない。
