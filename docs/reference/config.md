---
status: active
type: reference
owner: torinky
updated: 2026-12-20
applies_to: v0.1.51
supersedes: []
superseded_by: null
---

# 設定リファレンス

この文書は、`config/config.example.json` と `site/config.json` のキーをまとめる。
会社固有の値は `site/config.json` にだけ置き、リポジトリと配布 zip に入れない。
AI の設定手順は [../guides/ai-setup.md](../guides/ai-setup.md) を参照する。

## 1. ファイルの優先順位

1. `--config` で明示したファイル
2. `SITUATIONBOARD_CONFIG` の環境変数
3. `site/config.json`
4. `config/config.example.json`

`site/config.json` は `config/site.example.json` を複製して作る。
`app.data_dir` と `logging.dir` は、導入時に導入先の `data` と `logs` に固定される。

導入後は `%LOCALAPPDATA%\SituationBoard\configure.cmd` で対話式に変更できる。
Outlook を使うか、AI を使うか、接続先、モデルID、APIキーの環境変数名を聞く。
わからない項目は Enter で既定値を使える。
既存の設定は `config.json.bak-YYYYmmdd-HHMMSS` に退避される。
最後に表示データとAIキャッシュを初期化するか聞く。既定は `N`。
`y` でも `view.json`、`mail-cache.json`、`ai-cache.json`、`ai-profile.json`、`ai-fit.json` を
`data/reset-YYYYmmdd-HHMMSS/` へ移動するだけで、削除はしない。

## 2. アプリ

| キー | 意味 | 既定 |
|---|---|---|
| `app.data_dir` | データの保存先。空なら OS の既定 | 空 |
| `app.display_days` | 起動時に表示する日数 | `7` |
| `logging.dir` | ログの保存先 | `app_data_dir()/logs` |
| `logging.retention_days` | ログを手動で整理する目安の日数 | `30` |
| `app.port` | ローカルサーバのポート | `8765` |
| `app.auto_refresh_display` | 自動整理の進み具合の表示。`compact`（右下に小さく）、`panel`（大きなパネル）、`off`（表示しない） | `compact` |

## 3. 情報源

### 3.1 メール

| キー | 意味 | 既定 |
|---|---|---|
| `sources.outlook.mode` | `auto` / `dummy` / `live` | `auto` |
| `sources.outlook.folders` | 読むフォルダの役割。`inbox`、`sent`、`all` を受け付ける。`all` は既定メールボックスのサブフォルダを含む。未対応の役割は読まず監査に数える。セットアップと更新は `["all"]` を書く | セットアップ後は `["all"]`。設定が無いときのフォールバックは `["inbox", "sent"]` |
| `sources.outlook.folder_paths` | 取得するフォルダのパス。空なら `folders` の役割どおり。設定画面で選んだフォルダだけを読む | `[]` |
| `sources.outlook.folder_setup_done` | 初回のフォルダ設定を終えたか。`false` のとき起動後に設定画面を開く | 新規は `false` |
| `sources.outlook.overlap_days` | 受信トレイから取得する日数 | `7` |
| `sources.outlook.sent_overlap_days` | 送信済みから取得する日数。0は自動（受信、表示期間、AI 整理期間の最長。`cache_days` を30日で頭打ち） | `0` |
| `sources.outlook.thread_merge_max_gap_days` | 返信ヘッダや件名でスレッドをまとめてよい最大の間隔（日）。整数以外は既定 14 に戻し、1〜365 に収める | `14` |
| `sources.outlook.cache_days` | メールをローカルに残す日数 | `30` |
| `sources.outlook.max_items_per_folder` | 1フォルダあたりの取得上限。`inbox_max_items` と `sent_max_items` の既定 | `500` |
| `sources.outlook.inbox_max_items` | 受信トレイで採用する件数の上限。未設定なら `max_items_per_folder` | `500` |
| `sources.outlook.sent_max_items` | 送信済みで採用する件数の上限。未設定なら `max_items_per_folder` | `500` |
| `sources.outlook.other_max_items` | 受信・送信以外の1フォルダで採用する件数の上限 | `200` |
| `sources.outlook.max_scanned_per_folder` | 1フォルダで走査する件数の上限。0は自動で採用上限の2倍 | `0` |
| `sources.outlook.folder_time_budget_seconds` | 1フォルダの走査時間の上限（秒）。超えたら次回へ送る。5〜60 | `20` |
| `sources.outlook.collect_budget_seconds` | 1回の取得で使う時間の上限（秒）。超えたら次のフォルダから次回に回す。30〜600 | `80` |
| `sources.outlook.archive_budget_seconds` | 検索用の保管を1回で進める時間の上限（秒）。超えたら次回に回す | `80` |
| `sources.outlook.skip_system_folders` | 削除済み、迷惑メール、同期の問題、RSS などの既定フォルダを飛ばす | `true` |
| `sources.outlook.timeout_seconds` | Outlook ワーカーの制限時間（秒）。15〜600 に丸める | `120` |
| `sources.outlook.exclude_sensitivity` | 取得しない機密区分。`2` は Private、`3` は Confidential | `[2, 3]` |
| `sources.outlook.dummy_fixture` | dummy で読む fixture のパス | `fixtures/mock/normal.json` |

`auto` は Windows なら `live`、それ以外は `dummy` に落ちる。
`live` が失敗したときは、前回の `mail-cache.json` を `as of` 付きで出す。
キャッシュが無ければ 0 件のまま `NO-GO` とし、fixture は出さない。

### 3.1.1 予定

予定は読み取り専用である。作成、変更、削除、招待、承諾、辞退をしない。

| キー | 意味 | 既定 |
|---|---|---|
| `sources.outlook_calendar.enabled` | 予定表を読むか | `false` |
| `sources.outlook_calendar.days_ahead` | 今日から何日先まで読むか | `7` |
| `sources.outlook_calendar.max_items` | 1回に読む予定の上限 | `200` |
| `sources.outlook_calendar.retention_days` | 予定をローカルに残す日数 | `30` |
| `sources.outlook_calendar.mode` | `auto` / `dummy` / `live`。空なら `sources.outlook.mode` | 空 |
| `sources.outlook_calendar.workday.start` | 勤務時間の開始。空き時間の計算に使う | `09:00` |
| `sources.outlook_calendar.workday.end` | 勤務時間の終了 | `18:00` |
| `sources.outlook_calendar.min_block_minutes` | 空きとして数える最短の連続分数 | `10` |
| `sources.outlook_calendar.count_tentative` | 空きに未回答の予定を入れるか。`false` は出席確定だけ | `false` |

`enabled` が `false` のときは予定表を読まず、画面に「予定は使っていません」と出す。
非公開・機密の予定は、ワーカーの時点で件名を「予定あり」にし、場所を落とす。
主催者、参加者、添付は読まない。本文は Teams の参加 URL の抽出にだけ読み、保存しない。
非公開・機密の予定は本文を読まない。
予定の取得が失敗しても、前回の予定を `as of` 付きで出す。

### 3.2 外部チケット

| キー | 意味 | 既定 |
|---|---|---|
| `sources.redmine` | Redmine を使う場合だけ有効化 | 無効 |
| `sources.redmine.base_url` | Redmine の URL。空なら `REDMINE_URL` | なし |
| `sources.redmine.api_key_env` | API キーを読む環境変数名 | `REDMINE_API_KEY` |
| `sources.gitlab` | GitLab を使う場合だけ有効化 | 無効 |
| `sources.gitlab.base_url` | GitLab の API URL。空なら `GITLAB_API_URL` | なし |
| `sources.gitlab.api_key_env` | トークンを読む環境変数名 | `GITLAB_TOKEN` |
| `ticket_system` | 正本にするシステム。`redmine` または `gitlab` | `redmine` |
| `ticket_id_format` | `prefixed` または `native` | `prefixed` |

「設定」→「連携」で利用するサービスと対象プロジェクトを選ぶ。既定は無効。
`sources.redmine` と `sources.gitlab` にそれぞれ `project_ids`（数値 ID の配列）、`interval_minutes`（1〜1440、既定15）、`scope` を持つ。
`assigned` は自分の担当、`related` は確認依頼を含む範囲、`watching` は参照を含む範囲。

返信のコメント投稿は初期状態では無効。「設定」→「連携」で Redmine または GitLab を開く。
対象プロジェクトを選び、「回答のコメント投稿」で追加を許可するプロジェクトだけを選ぶ。
保存時に本人と対象を読み取り専用で確認する。保存ではコメントを送らない。
以下の `comment_target` は設定ダイアログが保存する例。

```json
{
  "comment_target": {
    "base_url": "https://tickets.test",
    "user_id": 5,
    "project_ids": [101, 202]
  }
}
```

上記は匿名の例。`base_url` は同じサービスの連携設定と合わせる。`user_id` は API で確認できる本人の数値 ID。
`project_ids` は投稿を認めるプロジェクトの数値 ID。読み取り対象にも含める。
[回答の確認手順](../workflow.md)と[権限・取得範囲](sources/redmine-gitlab.md)を参照する。
選択なし、両方有効、ダミー起動では課題の定期取得を開始しない。
接続先と環境変数名は導入時に設定した組だけを使う。URL は HTTPS とする。
追加の組は各サービスの `allowed_connections` に `base_url` と `api_key_env` を持つオブジェクトの配列で指定する。
画面からこの許可リストや秘密の値は変更できない。接続確認は設定を保存せず、対象別に少量だけ読む。
「設定」→「Outlook と画面」の期限フラグは、初期値が「読み取りのみ」。
`sources.outlook.flag_sync` は `read` または `explicit`。後者では本人が指定した1通の期限、完了、取り消しだけを反映する。
接続確認は読み取り専用。未反映の操作は設定を戻しても再送しない。

`site/config.json` の値が空またはプレースホルダーのときは、
client-setup の環境変数を読む。

- `sources.redmine.base_url`: `REDMINE_URL`
- `sources.redmine.api_key_env`: `REDMINE_API_KEY`
- `sources.gitlab.base_url`: `GITLAB_API_URL`
- `sources.gitlab.api_key_env`: `GITLAB_TOKEN`

API キーの値は設定ファイルへ複写しない。

## 4. 自分と相手の判定

| キー | 意味 |
|---|---|
| `identity.me_emails` | 自分のメールアドレス。To / CC と社内ドメインの判定に使う |
| `identity.me_names` | 自分の表示名。アドレスが取れないときの近似に使う |
| `identity.tracker_accounts` | チケット管理ツールの自分のユーザー名。`{"redmine": [], "gitlab": [], "github": []}`。通知の役割照合だけに使い、ログ、キャッシュ、持ち帰り zip に出さない。Redmine は通知メールの担当者・更新者の照合にだけ使う |
| `identity.team_emails` | チームのメールアドレス。完全一致だけを `team` の判定に使う |
| `identity.team_names` | チームの表示名。`team` の判定に使う |
| `identity.customer_values` | 顧客のドメインまたはメールアドレス。`customer` の判定に使う |
| `identity.customer_match_mode` | 顧客の一致方式。`domain`（既定）または `email` |
| `identity.customer_names` | 顧客の表示名。`customer` の判定に使う |
| `identity.partner_values` | パートナー会社のドメインまたはメールアドレス。`partner` の判定に使う |
| `identity.partner_match_mode` | パートナーの一致方式。`domain`（既定）または `email` |
| `identity.partner_names` | パートナー会社の表示名。`partner` の判定に使う |
| `identity.internal_values` | 社内のドメインまたはメールアドレス。`internal` の判定に使う |
| `identity.internal_match_mode` | 社内の一致方式。`domain`（既定）または `email` |
| `identity.internal_names` | 社内の表示名。`internal` の判定に使う |
| `identity.address_aliases` | 別アドレスから代表アドレスへの対応。`{"alias@example.invalid": "main@example.invalid"}`。相手分類とスレッド統合だけに使い、ログと view に出さない |

`identity.me_emails` と `identity.team_emails` は、常にメールアドレスとして扱う。
一致方式は持たない。`team` は完全一致するアドレスと表示名だけを使い、
`team_emails` から作ったドメインでは判定しない。

判定はグループごとの一致方式に従う。表示名の一致は方式にかかわらず使う。
`domain` はドメインの完全一致とサブドメイン一致、`email` はメールアドレスの完全一致
（大文字小文字を区別しない）で判定する。自分のメールアドレスのドメインは、
社内が `domain` 方式のときだけ社内として扱う。
どれにも一致せずドメインがある相手は `external`（他社）にし、顧客やパートナーと推測しない。

Redmine の通知では、`identity.tracker_accounts.redmine` を担当者・更新者の照合に使う。
`identity.tracker_accounts.redmine` が空で、`sources.redmine.base_url` と API キーが設定されているときは、
起動時に `/users/current.json` から自分のユーザー名を取得して保存する。
取得できないときは、`identity.me_emails` の `@` より前を候補として使う。
どちらもなければ役割は `unknown` になり、通知は「通知」タグだけが付く。
GitLab と GitHub はヘッダに通知理由が入るため、ユーザー名は使わない。

表示名（ラベル）は1人または1チームを1つの文字列として保存する。
「山田 太郎」のように空白を含めてよい。設定画面では空白で分割しない。
`configure.cmd` の一括入力だけは、カンマ、セミコロン、読点で区切る。
設定例の表示名は空にし、プレースホルダを実際の判定規則に使わない。
`configure.cmd` は Outlook COM から自分のアカウントを読み、社内ドメインの候補にする。
COM で読めないときだけ手入力する。
パートナーは初期設定で `partner_values` と `partner_names` に複数指定できる。
設定画面では、自分、同チーム、社内、顧客、パートナーの `*_emails` / `*_values` と `*_names` を、ラベル1つに対してアドレス複数という形で編集する。
1つのラベルに複数のメールアドレスを登録できる。複数のチームや表示名は、ラベルを分けて登録する。
カードの `ドメイン / メール` で一致方式を選ぶ。切り替えても値は変換しない。
保存するときは、同じラベルを複数の `*_names[i]` に繰り返し、両方の配列を同じ順序で書く。新しいキーは増やさない。
アドレスとラベルは index で対にする。アドレスより `*_names` が短い設定は保存しない。
ラベルだけの行は、対応するアドレスが増えるまで `*_names` の末尾に残す。
方式と値の形が合わない設定は、保存時にエラーにする。
`match_mode` が無い設定は `domain` として読む。
旧形式の `*_domains` と `internal_domain` は、読み込み時に `*_values` が空のときだけ一度移す。
`*_values` に値があるときは上書きしない。移行後、保存時に旧キーを消す。
保存後は最後に成功したメール断面から相手を分類し直し、Outlook を読み直さない。
AI が使えるときは前回の要約を残し、AI が使えないときは AI を使わない要約を表示する。
`*_names` は表示ラベルだけでなく送信者名の照合にも使う。
ラベルを会社名にすると個人名の照合が弱くなるため、名前を別のキーに分けるかは未確認である。
`configure.cmd` は最初に、顧客、チーム、社内、パートナーの4つを何のために分けるかを表示する。
複数案件を持つ PM が、今日動くメールと待つメールを混ぜないためだと説明する。
そのうえで、パートナーは複数社を登録できること、後からカードでも追加できることを表示する。
`configure.cmd` はドメインを `;`、表示名を読点・カンマで区切って受け付ける。
メールアドレスを貼った場合はドメインだけを取り出し、重複を除いて保存する。
この変換は `configure.cmd` の入力だけで行う。設定画面は方式を切り替えても値を変換しない。
入力後は、登録したドメイン数と表示名数をその場で表示する。
設定後に個別のメールだけをパートナーにしたいときは、画面のカードを開いて
`パートナー` を押す。送信者ごとの指定は `triage.sqlite3` の `triage_sender` に追加され、何件でも保持する。
解除は同じボタンで行う。

メールアドレス欄は Outlook の複数宛先をそのまま貼り付けられる。
`名前 <a@example.invalid>; b@example.invalid` のような形式を受け付け、
メールアドレスだけを小文字化して保存する。重複は大文字小文字を無視して除く。
ドメイン欄にメールアドレスを貼った場合は、ドメインだけを取り出して保存する。

## 5. 環境

| キー | 意味 | 既定 |
|---|---|---|
| `environment.edgeai_home` | client-setup と共有する Python のルート | `%LOCALAPPDATA%\EdgeAI` |
| `environment.python` | 使う Python の実体 | EdgeAI の Python |
| `environment.mcp_config` | MCP 設定の場所 | 空 |
| `environment.workspace` | 作業フォルダ | 空 |
| `environment.outlook_exe` | Outlook Classic の実体 | 実機の値 |

`environment.edgeai_home` と `environment.python` は両方の版で使う。
standalone も `%EDGEAI_HOME%\bin\python\python\python.exe` を共有する。
client-setup が既にある PC では、その Python を再利用する。
`runtime.json` は `%LOCALAPPDATA%\SituationBoard\runtime.json` にあり、
`source`、`python_mode`、`copied_files`、`runtime_id`、`python`（絶対パス）、`edgeai_home`、
`python_version`、`pywin32_version` を持つ。
`source` は配布物の種類で、`bundled`（standalone）か `client-setup` である。
`python_mode` は実際の扱いで、`copied`（同梱を複写）、`reused`（既存を再利用）、
`shared`（共通キットか client-setup の Python を共用）のどれかである。
`python` は、共通キットの `edgeai-common-v1` の中か、`%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` を指す。
環境変数は起動用 `.cmd` が `setlocal` の中で設定する。
通常はユーザー環境変数とマシン環境変数を変更しない。
ただし、初回設定の最後に同意したときだけ、未設定の
`EDGEAI_HOME`、`LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY` を
`HKCU\Environment` に書く。既存値は上書きしない。

### 5.1 ユーザー環境変数の保存と削除

`configure.cmd` は、設定を保存したあと、未設定の項目だけを
ユーザー環境変数へ保存するか聞く。既定は `Y`。
保存したくないときは `configure.cmd --no-write-user-env`、
確認せず保存するときは `configure.cmd --write-user-env` を使う。

保存した変数名と値の SHA-256 だけを
`%LOCALAPPDATA%\SituationBoard\user-env-written.json` に残す。
値そのものは残さない。
削除は `configure.cmd --clear-user-env` で行う。
値が変わっている変数は、利用者や client-setup の値を消さないため残す。
client-setup が同じ変数を使っている場合は消さない。
削除後はサインインし直すか、新しい `cmd` を開く。

## 6. MCP

| キー | 意味 | 既定 |
|---|---|---|
| `mcp.probe_servers` | 環境確認で見るサーバ名 | `["outlook", "redmine", "gitlab"]` |
| `mcp.timeout_seconds` | 確認のタイムアウト | `6` |

設定の探索順は [../reference/implementation.md](../reference/implementation.md) の5章。

## 7. AI

| キー | 意味 | 既定 |
|---|---|---|
| `ai.enabled` | AI を使うか | `false` |
| `ai.base_url` | OpenAI 互換 API の URL。`/v1` まで含める | なし |
| `ai.chat_path` | チャットのパス | `/chat/completions` |
| `ai.model` | モデル名 | なし |
| `ai.api_key` | API キー。端末の `site/config.json` にだけ保存する。空なら環境変数を使う | 空 |
| `ai.api_key_env` | API キーを読む環境変数名。`api_key` が空のときだけ使う | `SITUATIONBOARD_AI_API_KEY` |
| `ai.timeout_seconds` | 1回の呼び出しのタイムアウト | `30` |
| `ai.max_threads_per_run` | 1回の更新で分類するスレッド数の上限 | `15` |
| `ai.classify_batch_size` | 分類を1回に送る件数の上限。`0` は窓に収まるだけ自動 | `0` |
| `ai.max_excerpt_chars` | 1スレッドで送る抜粋の最大文字数 | `1200` |
| `ai.send_subject` | 件名を送るか | `true` |
| `ai.send_excerpt` | 本文の抜粋を送るか。`false` のときは `split_chain` も呼ばない | `true` |
| `ai.cache_days` | 応答キャッシュの保持日数。0 で無効 | `30` |
| `ai.organize_enabled` | 起動後に7日分を少しずつ整理する。設定画面の「自動整理」で変える | `true` |
| `ai.organize_days` | 整理する日数 | `7` |
| `ai.organize_interval_seconds` | 未分類が残っている間の間隔（秒）。0 で自動整理を止める | `60` |
| `ai.organize_summary_seconds` | 要約を作り直す間隔（秒） | `1800` |
| `ai.organize_diff_seconds` | 整理が終わったあと、新着差分を見る間隔（秒） | `300` |
| `ai.organize_jitter_seconds` | 起動直後の自動整理と自動 `AI調整` をばらつかせる最大秒数 | `60` |
| `ai.organize_batch_threads` | 1回に分類するスレッド数 | `10` |
| `ai.temperature` | 生成の温度 | `0.1` |
| `ai.json_mode` | `response_format=json_object` を付けるか | `false` |
| `ai.reasoning_effort` | `none` 以外のときだけ送る | `none` |
| `ai.chat_template_kwargs` | モデル固有の追加指定。例 `{"enable_thinking": false}` | `{}` |
| `ai.max_tokens_classify` | 分類の出力上限 | `2400` |
| `ai.max_tokens_daily` | 日次要約の出力上限 | `2600` |
| `ai.max_tokens_weekly` | 週次要約の出力上限 | `3200` |
| `ai.max_tokens_split` | 旧分割候補の出力上限 | `1600` |
| `ai.max_tokens_split_action` | 要処置判定のまとまりを返す出力上限 | `1600` |
| `ai.max_tokens_split_chain` | チェーン完了の補助の出力上限 | `1200` |
| `ai.max_input_tokens_classify` | 分類1回の system を含む入力上限。0 で上乗せ上限を無効にする | `6000` |
| `ai.max_input_tokens_daily` | 日次1回の system を含む入力上限。0 で上乗せ上限を無効にする | `5000` |
| `ai.max_input_tokens_weekly` | 週次1回の system を含む入力上限。0 で上乗せ上限を無効にする | `8000` |
| `ai.max_input_tokens_split_action` | 要処置判定1回の system を含む入力上限 | `4000` |
| `ai.max_input_tokens_split_chain` | チェーン補助1回の system を含む入力上限 | `5000` |
| `ai.split_action_prompt_version` | 要処置判定プロンプトの版 | `split-action-v2` |
| `ai.split_action_max_threads` | 要処置判定を送るスレッド数の上限 | `3` |
| `ai.split_action_max_units` | 1回の更新で要処置判定する話題数の上限 | `8` |
| `ai.split_chain_prompt_version` | チェーン完了の補助プロンプトの版 | `split-chain-v1` |
| `ai.split_chain_max_threads` | チェーン完了の補助を送るスレッド数の上限 | `3` |
| `ai.split_chain_max_units` | 1回の補助で扱う話題数の上限 | `8` |
| `ai.split_chain_suppress_actions` | 完了したチェーンの `done` 単位を要処置から外すか。既定は状態の印だけ | `false` |
| `ai.no_think` | system の末尾に `/no_think` を付けるか | `false` |
| `ai.context_window` | サーバが公開しない場合の受信可能トークン数。`0` は未設定 | `0` |
| `ai.context_margin_tokens` | 入力と出力の間に残す余白。`0` は自動 | `0` |
| `ai.context_probe` | サーバが上限を公開しないとき、実際の応答から調べるか | `true` |
| `ai.context_probe_max_tokens` | 調べるときに最初に送る入力のトークン数 | `32768` |
| `ai.profile_ttl_days` | 検査結果を使う日数 | `7` |
| `ai.retry` | HTTP 5xx と 429 の再試行回数 | `1` |
| `ai.retry_backoff_seconds` | 再試行の待ち時間の基準秒。失敗のたびに2倍にする | `1` |
| `ai.retry_jitter_seconds` | 再試行の待ち時間に足す乱数の最大秒 | `0.5` |
| `ai.retry_after_max_seconds` | `Retry-After` と再試行の待ち時間の上限秒 | `60` |
| `ai.overload_pause_seconds` | 再試行しても 429 や 5xx が続いたあと、全処理を止める秒 | `30` |
| `ai.classify_prompt_version` | 分類プロンプトの版 | `classify-v8` |
| `ai.daily_prompt_version` | 日次要約プロンプトの版 | `daily-v7` |
| `ai.weekly_prompt_version` | 週次要約プロンプトの版 | `weekly-v8` |
| `ai.split_prompt_version` | 分割候補プロンプトの版 | `split-v1` |
| `ai.persona` | プロンプトの既定ペルソナ。`pm`、`member`、`lead` | `pm` |
| `ai.prompt_overrides` | タスクごとの基本プロンプト、ペルソナ、追加指示。設定画面が書く | `{}` |
| `ai.prompt_aux` | 補助プロンプト。継続指示など。設定画面の上級設定が書く | `{}` |
| `ai.embed_base_url` | 埋め込みの基底 URL。空なら `ai.base_url` | 空 |
| `ai.embed_path` | 埋め込みのパス。`ai.embed_base_url` にそのままつなぐ | `/embeddings` |
| `ai.embed_model` | 埋め込みのモデル名。未設定なら名前に embed / ruri を含むモデルを試す | `ruri-v3-310m` |
| `ai.embed_api_key_env` | 埋め込みだけ別の API キーを使うときの環境変数名 | `ai.api_key_env` |
| `ai.embed_timeout_seconds` | 埋め込みのタイムアウト | `30` |

### 7.1 基本プロンプト、ペルソナ、追加指示、補助

`ai.persona` は、ペルソナ層に使う既定のペルソナである。
`pm` はプロジェクトマネージャ、`member` は担当者、`lead` はチームリーダーを表す。

`ai.prompt_overrides` は、タスクごとの上書きを持つ。
キーは `classify`、`daily`、`weekly`、`split`、`split_action`、`split_chain` の6つとする。
値は `base`、`persona`、`extra` を持ち、どれも省略できる。

- `base` は `version` と `text` を持つ。基本プロンプトを編集したときだけ置く。
  `version` は編集の土台にした同梱の版（例 `daily-v7`）である。
  `text` は12,000文字までで、タスクの必須キーを含む。
  同梱の `prompts/<task>-v<N>.md` を初期値とする。
- `persona` は `mode` と `text` を持つ。`mode` は `preset` か `custom`。
  `preset` は選んだペルソナの標準文を使い、`text` は空にする。
  `custom` は `text` を使い、1〜4,000文字とする。
- `extra` は追加指示である。2,000文字まで。

`ai.prompt_aux.continue` は、継続指示の補助プロンプトである。1,000文字まで。
基本プロンプト、ペルソナ、追加指示、補助の合計は16,000文字までとする。
基本プロンプトとペルソナは別々に保存し、ペルソナを切り替えても基本プロンプトは変えない。

設定画面は `ai.persona`、`ai.prompt_overrides`、`ai.prompt_aux` だけを書き、他の `ai` のキーを変えない。
基本プロンプト、ペルソナ、追加指示はログ、`view.json`、`data.js` に出さない。
詳細は [ai.md](ai.md) の7.5節を参照する。

## 8. 更新

| キー | 意味 | 既定 |
|---|---|---|
| `update.enabled` | 起動後に新しい版を確認するか。`false` でも設定画面から確認と更新ができる | `false` |
| `update.manifest` | `latest.json` の場所。フォルダを指すと中の `latest.json` を読む | 空 |
| `update.check_interval_hours` | 起動後に確認する間隔（時間）。1〜720 | `24` |

自動では適用しない。新しい版があっても、更新するかは人が決める。
共有フォルダの新しい zip を人が選ぶのも残す。

設定画面の「更新」では、現在のバージョン、新しいバージョン、配布先の設定有無、最終確認、
構成、zip の SHA-256 の先頭12文字、変更点を表示する。
`update.manifest` の値は表示しない。「設定済み」か「未設定」だけを出す。
`update.enabled=false` のときも、「更新を確認」と「更新して再起動」は使える。
起動後に自動で確認するのは `update.enabled=true` のときだけである。

`update.manifest` は、初回導入と版が上がるときに、次の順で決まる。

1. `latest.json` と同じフォルダの `update-manifest.txt`（`update.cmd` のとき）
2. 配布パッケージ直下の `update-manifest.txt`
3. 既存の `site\config.json` の値
4. 空

同じ版と、前の版へ戻すときは、既存の `site\config.json` の値を変えない。

`update-manifest.txt` は1行で書き、UTF-8 で保存する。
空行と `#` で始まる行は無視する。
UNC か絶対パスを書き、相対パスは `site\` 基準とする。
`%VAR%` は保存時に展開せず、更新時に展開する。

`setup.cmd --set-manifest <場所>` と `update.cmd --set-manifest <場所>` は、
インストールせずに値だけを変える。
変更前の設定は `config.json.bak-<日時>` に退避する。

値、UNC、ホスト名は画面にもログにも出さない。
ログに残すのは、指定の有無と SHA-256 の先頭12文字だけとする。

## 9. 仕事の流れ

| キー | 意味 | 既定 |
|---|---|---|
| `workflow.effort_models` | 工数モデルの一覧。`id`、`label`、`minutes` の配列。初期設定で調整できる | 下の4型 |
| `workflow.default_effort_model` | AI の失敗と未設定のときに当てるモデルの id | `review` |
| `workflow.default_effort_minutes` | モデルが設定に無いときの1件の作業見積り工数（分、内部）。threads の `effort_minutes` に入れる | `30` |
| `workflow.calendar_compare` | 週次 AI 要約に予定の件数、空き、期限、会議名を渡すか | `true` |
| `workflow.categories` | 分類の定義。既定の `act`、`wait`、`read`、`unknown` は消せない。追加分は `id`、`label`、`role` を持つ | 既定の4分類 |

`workflow.effort_models` のプリセット。

`workflow.categories` の要素は `id`、`label`、`role`、`builtin` を持つ。
`role` は `act`、`wait`、`read`、`unknown` のどれかである。
既定の4分類は `builtin: true` で、名前と役割を変えられない。
追加した分類は `builtin: false` で、画面の設定から名前と役割を変え、削除できる。
分類は12個まで。AI 分類はこの一覧を入力に受け取り、一覧にある `id` だけを返す。

### 9.1 画面の設定と設定ファイル

画面右上の歯車から、分類、勤務時間、作業見積り、AI プロンプトを変えられる。
保存先は、明示した設定ファイル、または `site/config.json` である。
`config/config.example.json` は書き換えない。
保存するのは次の6つだけで、API キーや接続先は書かない。

- `workflow.categories`
- `sources.outlook_calendar.workday.start` と `end`
- `workflow.effort_models[].minutes`
- `ai.persona`
- `ai.prompt_overrides`
- `ai.prompt_aux`

既存のファイルは `config.json.bak` に複写してから、一時ファイルを置換する。
保存後は設定を読み直し、表示を作り直す。再起動は要らない。
作り直しは裏で始め、画面は完了を待たない。

| id | 型 | 工数（分、内部） |
|---|---|---|
| `reply` | 返信だけ | 15 |
| `review` | 確認・判断 | 30 |
| `consult` | 相談・調整 | 60 |
| `admin` | 管理作業・調査 | 90 |

初期設定（`configure.cmd`）で型の名前と工数を調整できる。
AI はメールの内容から id を1つ選ぶ。失敗と未設定は `workflow.default_effort_model` へ戻す。

画面の「工数を直す」から、この4型を選ぶか、0.25〜8時間を直接入れる。
型を選ぶと設定の時間を使う。直した値は `data/triage.sqlite3` の `triage_effort` に置き、
表示では「修正」の札を出す。`view.json` の `effort_models` と `default_effort_model` はこの設定を写す。
順位、期限、AI の要約は変えない。
