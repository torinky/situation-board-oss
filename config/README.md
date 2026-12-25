# 設定

`config.example.json` はサンプルである。実値はコミットしない。

## 置き場所

| ファイル | 置き場所 | 中身 |
|---|---|---|
| `config.json` | `%LOCALAPPDATA%\SituationBoard\data` | 個人の設定 |
| `site/config.json` | `%LOCALAPPDATA%\SituationBoard\site` | 会社固有の設定 |
| 秘密 | 環境変数、またはユーザーだけが読めるファイル | API キー、トークン |

配布 zip には `config.example.json` だけを含める。
`site/config.json` は含めない。

## 優先順位

1. 環境変数
2. `site/config.json`
3. `data/config.json`
4. `config.example.json` の既定値

会社固有の値は、必ず `site/config.json` に置く。
コアの `config.example.json` に実値を書かない。

## 秘密

- `ai.api_key_env` には、API キーを入れる環境変数の名前だけを書く。値は書かない。
- Outlook の COM は、Windows のプロファイルで認証される。アプリはパスワードを持たない。
- Redmine / GitLab のトークンは、環境変数か、ユーザー領域の秘密ファイルに置く。
- 共有フォルダとリポジトリに秘密を置かない。

## AI

- `ai.enabled` が true でも、`ai.base_url` が空か `example.invalid`、`ai.model` が `your-model-name` のときは呼ばない。
- `ai.base_url` は `/v1` まで含める。チャットのパスは `ai.chat_path`（既定 `/chat/completions`）。
- `ai.send_subject` と `ai.send_excerpt` は、メールの件名と本文抜粋を AI に送るかどうかである。会社の許可がない場合は false にする。
- `ai.json_mode` は、サーバが `response_format` に対応しているときだけ true にする。
- `ai.cache_days` はローカルの `ai-cache.json` の保持日数。0 で無効。キャッシュにはメール内容が入るため共有しない。
- `ai.max_threads_per_run` は分類に渡す最大件数。最初は 15 件で始める。
- `ai.context_window` は受信可能なトークン数。0 のときは `AI調整` の検査結果を使う。分からなければ 8192 と仮定する。
- `ai.classify_batch_size` は分類を何件ずつ送るか。0 のときは `AI調整` の値、なければ一括で送る。
- `ai.max_excerpt_chars` は1スレッドで送る抜粋の最大文字数。長いメールが他のスレッドを押し出さないようにする。
- `ai.chat_template_kwargs` はモデル固有の指定。thinking を切るときは `{"enable_thinking": false}` を入れる。
- `ai.no_think` は system の末尾に `/no_think` を付ける。Qwen3 系で thinking を抑えるときに使う。
- `ai.max_tokens_split_action` は、分割後の複数話題を要処置判定するときの出力上限。`split_action_prompt_version` は `split-action-v2`。
- `ai.max_input_tokens_*` は1リクエストの入力上限。モデルのコンテキスト窓と実測の上限のうち小さい方を使う。0 でそのタスクの上乗せ上限を無効にする。
- `ai.organize_summary_seconds` の既定は 1800 秒、`ai.organize_jitter_seconds` の既定は 60 秒。
- `ai.retry`、`ai.retry_backoff_seconds`、`ai.retry_jitter_seconds`、`ai.retry_after_max_seconds`、`ai.overload_pause_seconds` は、429 と 5xx の再試行と全体の待機を決める。`Retry-After` を優先する。
- thinking が切れないモデルでは、`AI調整` が `max_tokens_daily` と `max_tokens_weekly` に thinking の分を足す。日次・週次は入力を自動で減らす。
- `ai.profile_ttl_days` は検査結果を使う日数。既定は7日。モデルを変えたら再検査する。
- `AI調整` は `site/config.json` の `ai.*` だけを書き換え、`config.json.bak-...` を残す。検査結果は `data/ai-profile.json` に置き、メールの内容は入れない。

## ログ

- `logging.dir` が空なら `app_data_dir()/logs` に書く。
- `logging.bundle_on_first_run` が true のとき、初回起動で持ち帰り zip を作る。
- ログには件名、本文、宛先、下書き、`view.json` を入れない。
- `app.log` は 1 MB でローテーションする。`events.jsonl` と `run-history.jsonl` は 1 MB で 1 世代退避する。
- `logging.retention_days` は目安であり、v0.1 は自動削除しない。

## 更新

- `update.manifest` は共有フォルダの `latest.json` を指す。
- 実パスは `site/config.json` に置く。
- 配布パッケージ直下の `update-manifest.txt` と、`latest.json` と同じフォルダの
  `update-manifest.txt` でも指定できる。後者が優先される。
- `update.enabled` が false のときは、更新確認を行わない。
