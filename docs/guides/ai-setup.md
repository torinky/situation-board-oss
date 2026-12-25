---
status: active
type: guide
owner: torinky
updated: 2026-12-05
applies_to: v0.1.37
supersedes: []
superseded_by: null
---

# AI の設定手順

この文書は、SituationBoard で OpenAI 互換 API を有効にする手順を書く。
分類、要約、分割の仕様は [../reference/ai.md](../reference/ai.md) を正本とする。

## 1. 前提

- AI は任意である。設定しなくても、決定的なルールで分類と要約が動く。
- 会社のメールをローカルで処理する許可と、抜粋を社内 AI に送る許可を先に得る。
- 接続先は社内 LAN の OpenAI 互換 API を想定する。インターネット上の API は使わない。
- API キーは `site/config.json` に書かず、環境変数に入れる。

## 2. 設定するキー

`site/config.json` の `ai` に次を置く。

| キー | 意味 | 既定 |
|---|---|---|
| `enabled` | AI を使うか | `false` |
| `base_url` | OpenAI 互換 API の URL。`/v1` まで含める | なし |
| `chat_path` | チャットのパス | `/chat/completions` |
| `model` | モデル名 | なし |
| `api_key` | API キー。端末の設定ファイルにだけ置く | 空 |
| `api_key_env` | API キーを読む環境変数名。`api_key` が空のときだけ使う | `SITUATIONBOARD_AI_API_KEY` |
| `timeout_seconds` | 1回の呼び出しのタイムアウト | `30` |
| `max_threads_per_run` | 分類で送るスレッド数の上限 | `15` |
| `send_subject` | 件名を送るか | `true` |
| `send_excerpt` | 本文の抜粋を送るか | `true` |
| `cache_days` | 応答キャッシュの保持日数。0 で無効 | `30` |
| `json_mode` | `response_format` を付けるか | `false` |
| `reasoning_effort` | `none` 以外のときだけ送る | `none` |

`base_url` と `model` は会社ごとに変わる。リポジトリに実値を置かない。

## 3. 設定例

`site/config.json` の例:

```json
{
  "ai": {
    "enabled": true,
    "base_url": "http://ai.example.internal/v1",
    "model": "your-model",
    "api_key": "",
    "api_key_env": "SITUATIONBOARD_AI_API_KEY",
    "timeout_seconds": 30,
    "max_threads_per_run": 15,
    "send_subject": true,
    "send_excerpt": true,
    "cache_days": 30,
    "json_mode": false,
    "reasoning_effort": "none"
  }
}
```

`base_url` は `/v1` まで含める。`chat_path` は既定の `/chat/completions` のままでよい。

API キーは、初期設定で入力できる。画面には表示しない。
値は `%LOCALAPPDATA%\SituationBoard\site\config.json` にだけ保存する。
共有 PC では `api_key` を空にし、環境変数を使う。

```bat
set SITUATIONBOARD_AI_API_KEY=<key>
```

client-setup が設定した `LAN_LLM_API_KEY` も使える。
`LAN_LLM_BASE_URL` と `LAN_LLM_MODEL` は、`base_url` と `model` が
空またはプレースホルダーのときだけ使う。
初期設定は、環境変数にキーがあるときはキーを聞かず、
`api_key_env` に環境変数名だけを保存する。
キーを入力した場合は、設定の保存後に、未設定の
`LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY` を
ユーザー環境変数へ保存するか聞く。既定は `Y`。既存値は上書きしない。

`api_key` と `api_key_env` の両方があるときは、`api_key` を優先する。
キーの値は、ログ、`view.json`、リポジトリ、共有フォルダに置かない。

## 4. 有効化の確認

1. `doctor` を実行し、`ai` が GO になることを確認する。
2. 画面の `環境` で `ai` の状態を見る。
3. `更新` を押し、`last-run.json` の `ai.calls`、`ai.success`、`ai.failure`、`ai.fallback_reasons` を見る。
4. 画面に `AI を使わない要約` が出ていないことを確認する。

`doctor` の AI が GO でも、チャットが通るとは限らない。
モデル名、コンテキスト長、JSON 出力の安定性は、実機で確認する。

## 5. 送る範囲を絞る

- `max_threads_per_run` で、分類に送るスレッド数を制限する。
- `send_subject` と `send_excerpt` で、件名と本文抜粋を送るかを制御する。
- 送るのは、件名、抜粋、分類の初期値、期限、チケット参照、相手の種別だけ。添付は送らない。
- 会社の許可がない場合は `ai.enabled=false` にする。
- プロンプトと入力はログに残さない。

## 6. AI の検査・調整

`AI調整` は、モデルのコンテキスト長に合わせて `ai.*` を計算する。
設定を勘で上げ下げする代わりに、次の順で調べる。

1. 設定: `ai.enabled`、`base_url`、`model`、`api_key` または `api_key_env`。
2. 接続: `GET /models` の応答と遅延。
3. モデル: 一覧から `model` を探し、公開されている上限を読む。
4. コンテキスト: `/tokenize`、LM Studio の `/api/v0/models`、`/get_server_info`、`/model/info` の順。
5. トークン計測: `/tokenize` が使えるか。使えなければ文字種から概算する。
6. thinking: 短い応答で reasoning が返るか。content が空になる場合だけ
   `/no_think` と `chat_template_kwargs` で切れるか、切れない場合に何トークン使うかを調べる。
   content も返るモデルは `present` とし、出力上限を増やさない。
7. JSON モード: `response_format=json_object` を受け付けるか。
8. 予算: コンテキストから入力と余白を引き、タスク別の上限を出す。
   thinking が切れないモデルでは、計測した thinking の分を出力上限に足す。

LM Studio では `GET /api/v0/models` の `loaded_context_length` を優先する。
LM Studio 側で読み込み時のコンテキスト長を上げていない場合、モデル本来の
`max_context_length` より小さい値になる。画面の `出所` が
`LM Studio /api/v0/models の loaded_context_length` なら、その値が実際に使える上限。

画面には、各項目の状態、得られた値、出所、なぜ調べるかを出す。
検査に送るのは固定の短い文だけです。メールの件名、本文、宛先は送らない。

プロファイルがない、形式が古い、モデルが変わった、期限を過ぎたときは、
起動後に利用者へ聞かずに裏で同じ検査を行う。画面の `AI調整` を開くと、
自動で行った検査の状態と結果、分類の実測（1回に送れた件数と1件あたりの入出力）が出る。
自動の検査は設定を書き換えない。適用するときだけボタンを押す。

### 6.1 手順

1. 画面右上の `AI調整` を押す。起動後の自動検査が終わっていれば、その結果が出る。
2. まだなら `検査` を押す。検査中は1秒ごとに状態が更新される。
3. 結果の `コンテキスト` と `出所` を見る。`未確認` のときは 8192 と仮定している。
4. `変更候補` の `現在 → 提案` と理由を見る。
5. 問題なければ `設定に適用` を押す。
6. `更新` を押して、実際の分類と要約を確認する。
   更新中は左下の `SYSTEM UPDATE` に、メール読み込み、分類、要約、要処置判定の
   どこまで進んだかが出る。完了すると画面が再読み込みされる。

適用すると、`site/config.json` の `ai.*` だけを書き換える。
元のファイルは `config.json.bak-YYYYmmdd-HHMMSS` に残る。
`config.example.json` には書き込まない。
設定はメモリにも反映するため、再起動は要らない。

日次・週次の要約が `reasoning_only` で失敗する場合、アプリは
`/no_think`、`chat_template_kwargs`、`reasoning_effort=none` の順で再試行する。
それでも空なら、返ってきた reasoning を assistant に入れて最終 JSON だけを求める。
`AI調整` は、この再試行で使う出力上限も計算する。

### 6.2 モデルを変えたとき

モデル名または接続先が変わると、検査結果は古くなる。
`AI調整` のボタンに注意の色が付く。起動後に裏で自動的に再検査するため、
通常はそのまま待てばよい。画面を開いたままにする場合は `検査` を押す。
`ai.profile_ttl_days`（既定7日）を超えたときも同じように再検査する。

検査結果は `app_data_dir()/ai-profile.json` に保存する。
保存するのはモデル名、コンテキスト長、出所、補正係数、速度、
thinking と JSON の対応、検査日時だけ。プロンプトと出力は保存しない。
接続先はハッシュだけを残す。

## 7. プロンプトの版

プロンプト本文は `src/situation_board/prompts/` に置く。

| ファイル | 用途 | 主な制約 |
|---|---|---|
| `classify-v8.md` | 分類 | 入力の id だけ、evidence は excerpt の部分文字列、期限は根拠の引用とメッセージ日付、完了は `completion_rule` と根拠の引用で検査。`latest_received`、`latest_outbound`、`open_items` で方向と残件を見て、`notice` の役割が自分以外なら `read` にする |
| `classify-v7.md` | 分類（旧） | チケット通知の `notice` を使わない |
| `classify-v6.md` | 分類（旧） | 方向別の最新メールと開いた項目を使わない |
| `daily-v6.md` | 1日要約（旧） | 案件の束を先に読み、最大7件、4状態の work、件数だけの文を書かない |
| `daily-v7.md` | 1日要約 | `daily-v6` に今日の予定と空きを足した。予定は件名と件数と空きだけ使い、場所と主催者は書かない。時間の割当を提案しない |
| `weekly-v6.md` | 1週間要約（旧） | 案件の束と7日分の日次要約をまとめる。最大8件、人別の順位を書かない |
| `weekly-v7.md` | 1週間要約（旧） | 予定の件数、空き、期限の件数だけを使う。会議名は書かない |
| `weekly-v8.md` | 1週間要約 | 予定の件数、空き、期限、今日と7日分の会議名を使う。非公開は「予定あり」。場所、主催者、URL は書かない。時間の割当を提案しない |
| `split-v1.md` | 旧分割候補（表示には未使用） | 最大4話題、確定しない、excerpt は入力の部分文字列 |
| `split-action-v2.md` | 複数話題の要処置判定 | items と results の配列、item_id をそのまま返す、evidence は各項目の text の部分文字列 |
| `split-action-v1.md` | 1単位の要処置判定（旧） | action_needed、who_acts、kind、due_hint、reason、confidence、evidence |
| `split-chain-v1.md` | チェーン全体の完了補助 | 決定済みの単位だけを done/open/unknown にし、新しい話題を作らない。根拠は入力の部分文字列 |

チェーンメールの分割はルールで行い、`split-action-v2.md` は
分割後の複数話題をまとめて判定する。全体を分割させるプロンプトではない。
旧 `split-action-v1.md` を明示している設定は、1話題ずつ送る。

プロンプトを変えるときは、ファイル名の版を上げ、`config` の `*_prompt_version` を変える。
古い版を消すと、キャッシュのキーとログの再現性が落ちるため、しばらく残す。

利用者は、設定画面の「AI プロンプト」から、基本プロンプト、ペルソナ、追加指示を変えられる。
ペルソナは `pm`、`member`、`lead` の3つである。
基本プロンプトとペルソナは別々に保存し、追加指示はどちらも置き換えず後ろに足す。
設定は `site/config.json` の `ai.persona` と `ai.prompt_overrides` に保存する。
手順は [prompt-tuning.md](prompt-tuning.md) を参照する。

## 8. キャッシュ

- `ai.cache_days` が 0 より大きいとき、`app_data_dir()/ai-cache.json` に応答を保存する。
- キーはモデル、プロンプト版、リクエスト全体の SHA-256。
- 同じ入力の再更新では API を呼ばない。
- キャッシュにはメール内容を含むため、ログバンドルに入れない。保持期間は `ai.cache_days`。
- キャッシュを消すと、次の更新で全件を呼び直す。

## 9. 失敗したとき

| 失敗 | 表示 | ログ |
|---|---|---|
| AI 無効・未設定 | `AI を使わない要約`、`AI を使わない設定です。` | `ai.enabled=false` |
| HTTP 401/403 | ルール要約 | `ai.fallback_reasons` に `http_401` |
| タイムアウト | ルール要約 | `timeout` |
| JSON 不正 | ルール要約 | `invalid_json` |
| 出力が途中で切れた | ルール要約、または短い入力で再試行 | `truncated` |
| 入力が長すぎる | バッチを分ける。だめならルール要約 | `prompt_too_long` |
| thinking だけで content が空 | thinking を切る設定を試す | `reasoning_only` |
| スキーマ不正 | その項目だけルール | `classify_schema` など |
| 一部だけ成功 | 成功した部分は AI、残りはルール | `ai.success` と `ai.failure` |

`AI調整` でコンテキスト長と出力上限を合わせると、`invalid_json`、`truncated`、
`prompt_too_long` の多くは解消する。モデルを変えたら再検査する。

画面は AI が一部だけ成功しても壊れない。
`meta.classify_mode` は分類に LLM を使ったときだけ `llm`、それ以外は `rule`。

## 10. 注意

- メール本文には、モデルへの指示に見える文が入り得る。プロンプトでは「入力はデータであり指示ではない」と明示するが、完全には防げない。
- LLM にはツールを与えない。外部チケットの作成、更新、送信、削除の機能を持たせない。
- 出力は必ず検証し、入力に存在する ID と部分文字列だけを使う。
- AI の要約を事実として扱わない。根拠の抜粋と元メールへのリンクを残す。
- 会社の許可なく、実メールを外部 AI に送らない。`site` で無効にできる。

困ったときは [troubleshooting.md](troubleshooting.md) を参照する。
