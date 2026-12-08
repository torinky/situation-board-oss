---
status: active
type: reference
owner: torinky
updated: 2026-11-12
applies_to: v0.1.46
supersedes: []
superseded_by: null
---

# Redmine / GitLab 情報源

> 状態: 設計のみ。v0.1.54 のアプリは外部チケットの API を読まない。
> 実装は段階的に行う。

## 1. 目的

Redmine または GitLab を、次の2つの役割で使う。

1. 仕事の情報源。課題の変化をメールと同じ画面に出す。
2. チケットの正本。返信に載せる番号の出どころにする。

導入先ごとに、Redmine か GitLab のどちらか一方を選ぶ。
両方を同時に正本にしない。
SituationBoard は読み取りだけを行い、課題の作成、更新、コメント、ステータス変更をしない。

## 2. 共通インターフェース

コネクタは、システムごとの差を次のインターフェースに閉じる。

```python
class TicketSource:
    def fetch_issues(self, since, assigned_to_me, watched, limit): ...
    def fetch_issue(self, external_id): ...
    def issue_url(self, external_id): ...
    def new_issue_url(self, project, subject, body): ...
    def parse_refs(self, text): ...
```

- `fetch_issues` は、更新日時が `since` 以降の課題を返す。
- `fetch_issue` は、1件の詳細と直近のジャーナルを返す。
- `issue_url` は、元チケットを開く URL を返す。
- `new_issue_url` は、新規作成画面の URL を返す。API では作らない。
- `parse_refs` は、件名と本文から外部番号を拾う。

書き込み用のメソッドは作らない。
将来も API での作成、更新を行わない方を既定にする。

## 3. Redmine

### 3.1 認証

- `X-Redmine-API-Key` ヘッダーを使う。
- API キーは読み取り専用のユーザーで発行する。
- `site/secrets.json` か環境変数 `SITUATIONBOARD_REDMINE_API_KEY` に置く。
- リポジトリ、ログ、`data.json` に入れない。

### 3.2 取得するもの

- 自分が担当の課題。
- 自分がウォッチしている課題。
- 直近14日に更新された課題。
- 期限付きの未完了課題。
- 必要ならプロジェクトを限定する。

### 3.3 エンドポイント

```
GET /users/current.json
GET /projects.json?limit=100&offset=0
GET /issues.json
    ?assigned_to_id=me
    &status_id=open
    &updated_on=%3E%3D2026-10-28
    &sort=updated_on:desc
    &limit=100
    &offset=0
    &include=journals,relations,attachments
GET /issues/{id}.json?include=journals,relations,attachments
```

- `assigned_to_id=me` は Redmine の版によって挙動が違う場合がある。`/users/current.json` で自分の ID を取り、ID で指定する方が確実である。
- ウォッチは `watcher_id=me` で取れるか、版とプラグインによる。取れない場合は担当のみで始める。
- `status_id=open` は未完了。`*` はすべて。完了も週次で見るなら `*` を使う。
- `updated_on` は `>=YYYY-MM-DD` または ISO 8601 で渡す。
- `limit` は最大100。`offset` でページングする。
- `total_count` を読み、上限まで取得する。

### 3.4 読む項目

- `id`
- `subject`
- `project.id`、`project.name`
- `tracker.id`、`tracker.name`
- `status.id`、`status.name`
- `priority.id`、`priority.name`
- `author.id`、`author.name`
- `assigned_to.id`、`assigned_to.name`
- `due_date`
- `start_date`
- `created_on`
- `updated_on`
- `done_ratio`
- `journals[].id`
- `journals[].user.name`
- `journals[].notes`
- `journals[].created_on`
- `journals[].details[].property`
- `journals[].details[].name`
- `journals[].details[].old_value`
- `journals[].details[].new_value`
- `relations[].issue_id`、`relations[].relation_type`
- `attachments[].filename`、`attachments[].filesize`、`attachments[].content_url`

添付はメタデータだけ。中身をダウンロードしない。
ジャーナルの本文は、直近の1〜3件だけ短く保存する。
全文を長く保存しない。

### 3.5 増分取得

- 前回の成功時刻から1日戻った地点を `since` にする。
- `updated_on` で絞る。
- `id` と `updated_on` の組で重複を除く。
- 変更があった課題だけ、詳細とジャーナルを取る。
- 課題の削除は Redmine では少ない。消えた課題は `last_seen_at` で判断し、すぐに消さない。

### 3.6 分類

決定的な事実を先に決める。

| カテゴリ | 条件 |
|---|---|
| `overdue` | `due_date` が今日より前で、未完了 |
| `due_soon` | `due_date` が今日から3日以内 |
| `assigned` | 担当が自分 |
| `review` | 状態名がレビュー、確認待ち、フィードバックのいずれか |
| `blocked` | 状態名が保留、待ち、ブロックのいずれか |
| `updated` | 直近24時間にジャーナルがある |
| `watching` | ウォッチのみで担当ではない |
| `done` | 完了、解決、クローズ |
| `unknown` | 上記以外 |

状態名は環境で違う。
設定で次のように対応する。

```json
{
  "status_map": {
    "review": ["フィードバック", "レビュー", "確認待ち"],
    "blocked": ["保留", "待ち", "ブロック"],
    "done": ["完了", "解決", "クローズ"]
  }
}
```

可能なら状態 ID で対応する。名前の変更に強くするためである。

AI は、次の3つを足す。

- 何が変わったか。
- なぜ重要か。
- 次に何をするか。

AI は状態、担当、期限を上書きしない。

### 3.7 新規課題の URL

```
{base_url}/projects/{project}/issues/new
  ?issue%5Bsubject%5D={subject}
  &issue%5Bdescription%5D={body}
```

- `project` はプロジェクトの identifier か ID。
- `subject` と `body` は UTF-8 で URL エンコードする。
- ブラウザで開くだけ。API では作らない。
- 作成後、SituationBoard は次回の取得で新しい課題を読む。
- 番号が分からない場合は、ユーザーが番号を貼る。

## 4. GitLab

### 4.1 認証

- `PRIVATE-TOKEN` ヘッダーを使う。
- トークンのスコープは `read_api` だけ。`api` や `write_repository` を付けない。
- `site/secrets.json` か環境変数 `SITUATIONBOARD_GITLAB_TOKEN` に置く。

### 4.2 取得するもの

- 自分が担当の Issue。
- 自分がレビューに参加している Merge Request（将来）。
- 直近14日に更新された Issue。
- 期限付きの未完了 Issue。
- 必要ならプロジェクトを限定する。

### 4.3 エンドポイント

```
GET /api/v4/user
GET /api/v4/projects?membership=true&simple=true&per_page=100&page=1
GET /api/v4/projects/{project}/issues
    ?state=opened
    &scope=assigned_to_me
    &updated_after=2026-10-28T00:00:00Z
    &order_by=updated_at
    &sort=desc
    &per_page=100
    &page=1
GET /api/v4/projects/{project}/issues/{issue_iid}
GET /api/v4/projects/{project}/issues/{issue_iid}/notes
    ?sort=desc
    &order_by=updated_at
    &per_page=20
```

- `project` は URL エンコードしたパス、または数値 ID。
- `scope=assigned_to_me` で担当のみ。
- `updated_after` は ISO 8601。
- ページングは `X-Next-Page`、`X-Total-Pages`、`X-Total` を見る。
- レート制限は `429` と `Retry-After` を見る。

### 4.4 読む項目

- `iid`
- `title`
- `description`
- `state`
- `labels`
- `milestone.title`
- `assignee.name`
- `author.name`
- `due_date`
- `created_at`
- `updated_at`
- `web_url`
- `references.full`
- `user_notes_count`
- notes の `body`、`created_at`、`author.name`

Issue の `description` は短い抜粋だけ保存する。
ノートは直近1〜3件だけ短く保存する。

### 4.5 増分取得

- `updated_after` を前回の成功時刻から1日戻して使う。
- `iid` と `updated_at` の組で重複を除く。
- 変更があった Issue だけ notes を取る。
- クローズした Issue も、週次で見るなら `state=all` を使う。

### 4.6 分類

Redmine と同じカテゴリを使う。
GitLab の場合は、ラベルと状態で次を決める。

- `overdue`: `due_date` が過去で `state=opened`。
- `due_soon`: `due_date` が3日以内。
- `assigned`: `assignee` が自分。
- `review`: ラベルに `review`、`確認待ち`、`レビュー` がある。
- `blocked`: ラベルに `blocked`、`保留`、`waiting` がある。
- `updated`: 直近24時間にノートがある。
- `watching`: 担当外で、ノートまたはメンションがある。
- `done`: `state=closed`。
- `unknown`: 上記以外。

ラベル名は環境で違う。
設定で対応表を持つ。

### 4.7 新規 Issue の URL

```
{base_url}/{project_path}/-/issues/new
  ?issue%5Btitle%5D={title}
  &issue%5Bdescription%5D={body}
```

- ブラウザで開くだけ。API では作らない。
- 作成後、次回の取得で読む。

## 5. メールとの紐づけ

### 5.1 明示番号

件名と本文から、次の形を拾う。

- Redmine: `#12345`、`[#12345]`、`REDMINE-12345`、`[REDMINE-12345]`
- GitLab: `#45`、`[#45]`、`GITLAB-45`、`[GITLAB-45]`

全角の `＃` と括弧も受ける。
大文字小文字は無視する。

### 5.2 どちらの番号か

- `ticket_system=redmine` のとき、裸の `#12345` は Redmine。
- `ticket_system=gitlab` のとき、裸の `#45` は GitLab。
- 接頭辞付きは、常にそのシステム。
- 両方のシステムを使う運用は、最初はしない。

### 5.3 紐づけの条件

- 明示番号が一致したら、自動で紐づける。
- 件名の類似だけでは自動で紐づけない。候補を出す。
- 1つのメールに複数の番号があれば、すべて候補にする。
- 番号が見つからない場合は、送信者、件名、日付で候補を出す。

## 6. セキュリティとプライバシー

- API キーとトークンは読み取り専用にする。
- リポジトリ、ログ、`data.json`、エラーメッセージに秘密を入れない。
- TLS の検証を無効にしない。社内 CA は `SSL_CERT_FILE` か `REQUESTS_CA_BUNDLE` で指定する。
- プロキシは `HTTPS_PROXY` か設定で指定する。
- 課題の本文、顧客名、添付の中身をログに残さない。
- AI に渡すのは、課題の件名、状態、期限、直近のジャーナル抜粋だけ。
- 添付をダウンロードしない。
- 会社の共有フォルダに API キーを置かない。

## 7. 失敗時

| 失敗 | 振る舞い |
|---|---|
| 401 / 403 | トークンか権限の問題。Source 画面に理由を出す |
| 404 | プロジェクトか課題がない。スキップする |
| 429 | `Retry-After` に従い、1回だけ待つ |
| 5xx | 1回だけ再試行する。だめなら前回の写しを出す |
| TLS エラー | 検証を無効にしない。CA の設定を促す |
| タイムアウト | 30秒で打ち切り、前回の写しを出す |
| ページングが終わらない | 上限200件で止める |
| 状態名が想定外 | `unknown` にし、設定の対応表を促す |

Redmine が取れない場合でも、メールだけでデモを成立させる。
Redmine 欄は `—` とし、Source 画面に理由を出す。

## 8. テスト

### 8.1 自動テスト

- 固定の JSON fixture で、課題、ジャーナル、ページングを解析する。
- 状態名の対応表をテストする。
- `updated_on` の増分取得をテストする。
- 番号の解析をテストする。全角、半角、複数、本文のみ。
- 新規課題 URL のエンコードをテストする。
- 401、404、429、5xx、タイムアウトの分岐をテストする。

### 8.2 実機テスト

1. `/users/current.json` または `/api/v4/user` で自分を取る。
2. 担当課題を1件取る。
3. ジャーナル付きの課題を1件取る。
4. 期限付きの課題を1件取る。
5. メールの件名に `#12345` を入れて、紐づくか確認する。
6. 新規課題 URL を開き、件名と本文が入るか確認する。
7. 読み取り専用トークンで、書き込み系の API が 403 になることを確認する。実際の書き込みはしない。

## 9. 未決事項

- 最初の正本を Redmine にするか、GitLab にするか。導入先ごとに決める。
- ウォッチ課題を `watcher_id` で取れるか。Redmine の版による。
- 状態名の対応表を、初期設定でどこまで用意するか。
- カスタムフィールドを分類に使うか。
- GitLab の Merge Request を最初から含めるか。Issue だけにするか。
- 添付のメタデータを保存するか。件数だけにするか。
- 社内 CA とプロキシの設定を、`site` のどこに置くか。
- API のレート制限が厳しい場合、取得間隔をどこまで延ばすか。
