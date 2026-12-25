---
status: active
type: reference
owner: torinky
updated: 2026-12-20
applies_to: v0.1.46
supersedes: []
superseded_by: null
---

# Redmine / GitLab 情報源

> 検討ブランチで読み取り、本人の設定、表示、紐づけを実装している。
> ローカルデモで課題の取得を確認した。導入先に固有の権限と版の差は未確認。提案の確認と外部の新規作成画面への受け渡しに対応する。

### ボードで使う手順

1. [接続先と環境変数名](../config.md) をあらかじめ端末で指定する。初期状態は無効。
2. 「設定」の「連携」で Redmine または GitLab を選ぶ。「候補を取得する」で閲覧候補を読む。
3. 対象を選び、「接続を確認」で1件ずつ状態を見る。保存するとバックグラウンドで取得が始まる。
4. 「仕事一覧」で担当、期限、関連するメールを確認する。期限のない仕事や待ちもここで見る。
5. メールの「紐づけ済み」から関連するチケットを確認する。Redmine または GitLab で履歴を開ける。
   「要確認」なら候補を確認し、複数ならプロジェクトと担当を見て選ぶ。番号がない場合は「チケットを探す」を選ぶ。
6. 別のチケットにも結ぶときは「紐づけを管理する」を開く。間違えたときは「紐づけ先を変更する」か「紐づけを取り消す」を選ぶ。
   変更するのはこの端末の関連だけで、チケットとメールは変更しない。

### メールをチームで共有する

1. 番号のないメールの「チームで共有」を開く。同じ仕事があれば「チケットを探す」から結ぶ。
2. 新しく登録する場合は「自分が担当を続ける」か「ほかの人に引き渡す」を選ぶ。登録先は1件だけ選ぶ。
   「自分の担当のみ」では引き渡した課題を取得できない。引き渡すときは先に「担当と確認依頼」か「参照も含める」を選ぶ。
3. 自動で入る項目と外部で入力する項目を確認する。AI を使えないときは雛形が出る。
   提案に含まれる情報は登録先やブラウザの履歴に残り得る。公開できる内容だけを渡す。
4. 新規作成画面を開き、必要な修正と登録を外部で行う。担当や期限を自動で渡せないときは「コピー」を使う。
5. ボードの「番号待ち」を開く。作成したプロジェクトの番号と担当を確認して結ぶ。対象がまだ出ないときは「再取得する」を選ぶ。
   登録を中止したら「登録を見送る」で元の状態に戻す。
6. 引き渡した仕事の回答を追うときだけ「確認予定を決める」で自分の時刻を保存する。
   回答が来たら ACT で確認する。確認済みの印は外部の完了状態を変えない。

連携処理は `ticket_source.py`、`ticket_feed.py`、`ticket_share.py`、`work.py` に分けている。
担当課題の取得と既知の番号の再照合を行い、1日ごとに全件を再取得する。
「担当と確認依頼」では、本人が作成した未完了の課題も読み取る。他の人が担当するものは回答待ちで確認する。
GitLab は未処理の To-Do、Redmine は取得可能なウォッチを確認理由に使う。
自分が担当する課題に確認依頼も届いたら、自分の作業のまま確認理由を表示する。
Redmine で作成者が本人のとき、`review_status_ids` に含まれる状態 ID を確認依頼とする。
`priority_ids` は優先度の低いものから順に並べる。どちらもサービス設定内の数値の配列。
次のインターフェースと分類例は設計を示す。

## 1. 目的

Redmine または GitLab を、次の2つの役割で使う。

1. 仕事の情報源。課題の変化をメールと同じ画面に出す。
2. チケットの正本。返信に載せる番号の出どころにする。

Redmine と GitLab を個別に有効にできる。取得時は両方を一つの仕事一覧にまとめる。
新規登録ではサービスとプロジェクトを一組だけ選ぶ。
対象プロジェクトは複数選べる。接続先と本人を確認し、選択、閲覧権限、関与条件の共通範囲だけを読む。
未選択のまま全件を取得しない。新規作成画面を開くときは登録先を1つ選ぶ。
既定は読み取り専用。[設定](../config.md) で許可した接続では、本人が確認した回答を通常コメントとして既存の課題1件に追加できる。

## 2. 共通インターフェース

コネクタは、システムごとの差を次のインターフェースに閉じる。

```python
class TicketSource:
    def fetch_projects(self, cursor): ...
    def fetch_issues(self, project_id, since, assigned_to_me, watched, cursor): ...
    def fetch_issue(self, project_id, display_no): ...
    def issue_url(self, project_id, display_no): ...
    def new_issue_url(self, project, subject, body): ...
    def parse_refs(self, text): ...
```

- `fetch_projects` は本人から見える候補の ID、名前と識別子をページ単位で返す。
- `fetch_issues` は対象ごとに更新日時が `since` 以降の課題を返す。ページの続きと最終成功時刻を区別する。
- `fetch_issue` は、指定先と応答のプロジェクト ID を照合してから1件の詳細を返す。保存する識別子は [データモデル](../data-model.md) に従う。
- `issue_url` は、元チケットを開く URL を返す。
- `sources.<service>.web_url` は画面用の HTTPS ルート。空なら API 接続先を使う。
  配下のパスを保ち、履歴と新規作成に使う。API キーは渡さない。
  Redmine の表示番号と履歴には同じ課題 ID を使い、GitLab はプロジェクト別の IID を使う。
- `new_issue_url` は、新規作成画面の URL を返す。API では作らない。
- `parse_refs` は、件名と本文から外部番号を拾う。

通常の読み取りとは別に、確認済みのコメントだけを送る操作を設ける。課題の項目は変更しない。

## 3. Redmine

### 3.1 認証

- `X-Redmine-API-Key` ヘッダーを使う。
- 通常は読み取り専用のユーザーで発行する。承認投稿を使う本人のみ、該当する課題に注記を追加できるようにする。
- キーは端末のユーザー領域または環境変数に置く。設定には参照先だけを持つ。
- リポジトリ、ログ、`data.json` に入れない。

### 3.2 取得するもの

- 自分が担当の課題。
- 自分がウォッチしている課題。
- 直近14日に更新された課題。
- 期限付きの未完了課題。
- 選択したプロジェクトごとに取得する。

### 3.3 エンドポイント

```
GET /users/current.json
GET /projects.json?limit=100&offset=0
GET /issues.json
    ?project_id={project_id}
    &subproject_id=!*
    &assigned_to_id=me
    &status_id=*
    &updated_on=%3E%3D2026-10-28
    &sort=updated_on:desc
    &limit=100
    &offset=0
GET /issues/{id}.json?include=journals,relations,attachments
```

- `assigned_to_id=me` は Redmine の版によって挙動が違う場合がある。`/users/current.json` で自分の ID を取り、ID で指定する方が確実である。
- ウォッチは `watcher_id=me` で取れるか、版とプラグインによる。取れない場合は担当のみで始める。
- `project_id` は数値。`subproject_id=!*` で子を除き、選択した子は別に取得する。
- `status_id=*` で完了した課題も照合する。担当を外れた既知の課題は別途確認する。
- `updated_on` は `>=YYYY-MM-DD` または ISO 8601 で渡す。
- `limit` は最大100。`offset` でページングする。
- `total_count` を読み、全ページの取得を確認する。途中の結果で前回の成功を上書きしない。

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
- 同一接続内で `id` と `updated_on` の組で重複を除く。
- 変更があった課題だけ、詳細とジャーナルを取る。
- 増分に現れない課題を削除と判定しない。定期的に対象を再照合し、閲覧権限や関与を失ったものは表示から外す。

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
| `done` | 対応する状態 ID の `is_closed` が真 |
| `unknown` | 上記以外 |

状態 ID を `/issue_statuses.json` の `is_closed` に照合する。状態の名称で終了を推測しない。
終了扱いの「キャンセル」も「完了」にまとめ、詳細では元の名称を表示する。
終了扱いでない「キャンセル」は進行中の課題と同様に扱う。終了した課題の再開も次回取得で判定する。
自分の担当は終了後も取得する。本人が作成した他担当の課題とウォッチだけの課題は、
未完了を対象にするため、終了後も一覧に残る保証はない。Outlook のフラグは別に扱う。

AI は、次の3つを足す。

- 何が変わったか。
- なぜ重要か。
- 次に何をするか。

AI は状態、担当、期限を上書きしない。

### 3.7 新規課題の URL

```
{web_url}/projects/{project}/issues/new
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
- トークンは端末のユーザー領域または環境変数に置く。設定には参照先だけを持つ。

### 4.2 取得するもの

- 自分が担当の Issue。
- 自分がレビューに参加している Merge Request（将来）。
- 直近14日に更新された Issue。
- 期限付きの未完了 Issue。
- 選択したプロジェクトごとに取得する。

### 4.3 エンドポイント

```
GET /api/v4/user
GET /api/v4/projects?membership=true&simple=true&per_page=100&page=1
GET /api/v4/projects/{project}/issues
    ?state=all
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
- `scope=assigned_to_me` は担当分。確認依頼は別に取得し、選択範囲内の Issue だけを照合する。
- `updated_after` は ISO 8601。
- ページングは `X-Next-Page`、`X-Total-Pages`、`X-Total` を見る。
- レート制限は `429` と `Retry-After` を見る。

### 4.4 読む項目

- `id`、`project_id`、`iid`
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
- 同一接続内で課題の `id` と `updated_at` の組で重複を除く。`iid` はプロジェクト内の表示番号に使う。
- 変更があった Issue だけ notes を取る。
- `state=all` で完了した Issue も照合する。担当解除や関与終了は既知の課題の再確認で判定する。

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
{web_url}/{project_path}/-/issues/new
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
- 併用時は裸の番号を自動で結び付けない。同じ番号の課題はプロジェクト名で区別する。

### 5.3 紐づけの条件

- 明示番号から対象プロジェクトと課題を特定できたときだけ自動で紐づける。仕分け中や登録直後で未確定なら人が確認する。
- GitLab の番号だけではプロジェクトを特定できない。候補の数や表示中の絞り込みで決めない。
- 件名の類似だけでは自動で紐づけない。候補を出す。
- 1つのメールに複数の番号があれば、すべて候補にする。
- 番号が見つからない場合は、送信者、件名、日付で候補を出す。

## 6. セキュリティとプライバシー

- 通常の API キーとトークンは読み取り専用にする。承認投稿は対象と本人を限定する。
- リポジトリ、ログ、`data.json`、エラーメッセージに秘密を入れない。
- TLS の検証を無効にしない。社内 CA は `SSL_CERT_FILE` か `REQUESTS_CA_BUNDLE` で指定する。
- プロキシは `HTTPS_PROXY` か設定で指定する。
- 課題の本文、顧客名、添付の中身をログに残さない。
- 通常の読み取りでは取得した課題を AI に渡さない。回答の照合時だけ、返信と比較対象のコメントの抜粋を渡す。
- 添付をダウンロードしない。
- 会社の共有フォルダに API キーを置かない。

## 7. 失敗時

「候補を取得する」はプロジェクトの一覧を取得する。「接続を確認」は選択した各プロジェクトの課題を読めるか確かめる。
一覧の取得だけでは課題の疎通確認は完了しない。
設定を開いている間は、ボードの定期更新やタブの切り替えがあっても、取得中の応答を元のサービスに戻す。
絞り込みと選択も保持する。接続先を変更した場合と、設定を閉じた場合は古い応答を反映しない。
保存するのは設定と選択した ID だけで、候補一覧と検索語は保存しない。

| 失敗 | 振る舞い |
|---|---|
| 401 / 403 | 認証失効なら接続全体、権限不足なら当該対象を隠す。「設定」の「連携」に理由を出す |
| 404 | 削除や権限を確定できない。対象は再確認まで表示しない |
| 429 | 待ち時間が5秒以下の場合に限って1回再試行する。長い場合は次回の更新まで待つ |
| 5xx | 1回だけ再試行する。だめなら前回の写しを出す |
| TLS エラー | 検証を無効にしない。CA の設定を促す |
| タイムアウト | 通信の待ち時間は8秒。本人を確認済みの写しがあれば日時付きで出す |
| ページングが終わらない | 同一ページの循環を検出して打ち切る。そのプロジェクトを取得途中とし、成功時刻を進めない |
| 状態名が想定外 | `unknown` にし、設定の対応表を促す |

一時的な通信失敗では、そのプロジェクトで直近に成功した写しに `as of` を付ける。
前回値がなければ未取得とし、取得できたプロジェクトとメールの利用を続けられるようにする。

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
5. 匿名の明示番号を照合し、GitLab の番号だけなら候補のままになることを確認する。
6. 新規課題 URL を開き、件名と本文が入るか確認する。
7. 認証の権限と要求の種類を確認する。通常の疎通確認では書き込みを試行しない。

## 9. 未決事項

- 最初の正本を Redmine にするか、GitLab にするか。導入先ごとに決める。
- ウォッチ課題を `watcher_id` で取れるか。Redmine の版による。
- 状態名の対応表を、初期設定でどこまで用意するか。
- カスタムフィールドを分類に使うか。
- GitLab の Merge Request を最初から含めるか。Issue だけにするか。
- 添付のメタデータを保存するか。件数だけにするか。
- 社内 CA とプロキシの設定を、`site` のどこに置くか。
- API のレート制限が厳しい場合、取得間隔をどこまで延ばすか。

## 共有時と回答確認時の読み取り

候補は選択した1プロジェクトの情報から作る。Redmine は[種別](https://www.redmine.org/projects/redmine/wiki/Rest_Projects)と
[メンバー一覧](https://www.redmine.org/projects/redmine/wiki/Rest_Memberships)を照合する。
GitLab は[メンバー一覧](https://docs.gitlab.com/api/members/)を使い、
[新規作成 URL](https://docs.gitlab.com/user/project/issues/create_issues/) には件名、説明、種別だけを渡す。
GitLab の 17 系まででは `/-/issues/new` を使う。新しい版では `/-/work_items/new` を使う。
新規作成の件名と説明は元の件名と抜粋から連続した範囲を選ぶ。AI が入力にない言葉を補ったり、
数値、曜日、否定などの検査対象を落としたりした場合は雛形に戻す。
長い本文はコピーして外部で入力する。フォームの URL と提案を持ち帰りログに含めない。
回答確認では、同じ課題の閲覧可能な履歴からメール受信の前後72時間のコメントを比較する。照合範囲は暫定値。
GitLab は更新の新しい順に履歴を最大300件取得する。比較は受信時刻に近い60件まで。AI には近い10件までを渡す。
受信文は表示用の抜粋を使う。400字に達した場合や履歴が途中までの場合は、一部を確認できないと示す。
類似しても日付、数量、否定の違いを確認する。比較だけでは投稿しない。
`sources.<service>.comment_target` の `base_url`、`user_id`、`project_ids` が一致する接続だけに投稿を許可する。
設定を省略した場合は無効。接続確認や連携対象の追加だけで投稿権限を増やさない。

「コメント案を作る」は受信回答を文ごとに既存コメントと照合する。完全一致は読み取れた通常コメント全体を調べる。
言い換えは受信前後と現在の前後72時間から、いずれかの時刻に近い400文字以内の最大20文を AI で照合する。
根拠の文と除外した文を確認する。AI の整文は残った原文の挨拶を省き、必要に応じて改行を入れる。
原文の抜粋が400文字に達した場合や、送信者名とアドレスを特定できない場合は投稿できない。
送信者欄も課題を閲覧できる人に見える。アドレスを載せるかを確認してから投稿する。
既存の投稿は編集しない。メール返信や購読設定の変更は行わない。

### 隔離環境の機械検証

通常のテストは匿名の応答を使う。手元のデモを明示して検証するときだけ
`python scripts/check_ticket_containers.py --local-demo` を使う。
`SB_TEST_REDMINE_PORT` と `SB_TEST_GITLAB_PORT` はそれぞれローカルの公開ポートを指定する。
`SB_TEST_REDMINE_TOKEN` と `SB_TEST_GITLAB_TOKEN` はデモ専用の API 認証をプロセス環境に用意する。
課題があれば1件を選び、匿名の返信例を使って履歴を取り直す経路も検査する。AI は呼ばない。
表示するのは成否と件数だけ。ブラウザ用の資格情報は API 認証とは別に扱う。

`--forms` も指定すると、各サービスの `_PORT` を `_LOGIN` と `_PASSWORD` に置き換えた名前の環境変数を使う。
一時ブラウザからログインし、匿名の件名・本文が入力済みかを検査する。登録ボタンは押さない。
ログイン画面への転送だけではプリフィル成功と判定しない。本体が受け付ける接続先は引き続き HTTPS に限る。

### 回答の投稿をデモで検証する

通常の機械試験は匿名の応答だけで動く。明示したローカルのデモ環境では
`python scripts/check_reply_demo.py --local-demo --browser` で、匿名の回答から本体の確認画面までを検査する。
既存のデモ用ポートとトークンに加え、各サービスの `_PROJECT` と `_ISSUE` に数値を指定する。
前者はプロジェクト ID、後者は Redmine の課題 ID または GitLab のプロジェクト内の番号。
`SB_TEST_LLM_PORT` と `SB_TEST_LLM_MODEL` はローカルで起動したモデルに合わせる。

- オプションを足さなければ書き込まない。`--interactive` は表示した文面を1件ずつ本人が確認する。
- `--write-test-comment` は書き込みを承認されたデモ専用。各サービスの指定した課題に固定したテスト文だけを送る。
  `--browser` は以前の日程変更の固定例が記録済みの課題を使う。未記録の依頼と送信者欄の全文を照合する。
  省略時は別の固定例で投稿処理を直接検査する。
- 既存のテスト文がある場合は重複検出を確認する。既存の課題やコメントを削除しない。
