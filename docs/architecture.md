---
status: active
type: architecture
owner: torinky
updated: 2026-12-09
applies_to: v0.1.54
supersedes: []
superseded_by: null
---

# アーキテクチャ

この文書は、v0.1.1 で実際に動いている構成を書く。
デモ後の仕事層、下書き、予定、外部チケット取得の設計は [workflow.md](workflow.md) に置く。
設計判断の要旨は [design-decisions.md](design-decisions.md) に置く。

## 1. 設計原則

1. **一方向のパイプライン。** 取得、正規化、保存、差分、注釈、描画の順に流す。下流から上流を書き換えない。
2. **層を分ける。** 情報源層は読み取り専用、仕事層はローカルで書き込み可、操作層は明示操作だけ。
3. **AI と SYS を混ぜない。** 取得、保存、順位の決定、外部チケット番号の解析、状態の確定、描画、更新は SYS。AI は分類、分割候補、要約、差分の注釈、返信の下書きだけ。
4. **COM をサーバに置かない。** Outlook COM は別プロセスに隔離し、タイムアウトで切る。
5. **最後のスナップショットを出す。** 取得に失敗しても、前回の `view.json` を出す。
6. **契約は表示データ。** 画面は `view.json`（schema_version 19）だけを読む。契約は [reference/view-schema.md](reference/view-schema.md)。
7. **実行中のリリースを消さない。** 更新は新しいディレクトリに展開し、`current.txt` を切り替える。

## 2. 全体図

```text
匿名 fixture / Outlook Classic
        │
        ▼
sources.py（dummy / COM ワーカー）
        │  MailMessage（メタデータ + 抜粋）
        ▼
build_threads（会話単位にまとめる）
        │
        ▼
classify_thread（ルール → 任意で LLM）
        │
        ├─ build_brief / build_weekly
        └─ build_splits
        │
        ▼
build_view（schema_version 19）
        │
        ├─ view.json（ローカル保存）
        └─ ローカルサーバ（127.0.0.1）
                │
                ▼
            ブラウザ画面
```

`view.json` は Windows では `%LOCALAPPDATA%\SituationBoard\data\view.json`、
Linux では `~/.local/share/situation-board/view.json` に保存する。
画面は同じ内容を `window.SB_DATA` として読む。

## 3. プロセスモデル

| プロセス | 役割 | 寿命 | COM |
|---|---|---|---|
| `run.py` / `python -m situation_board` | CLI の入口 | コマンドごと | なし |
| `server` | 画面、`view.json`、環境確認、更新、ログの API を配る | 画面を閉じるまで | なし |
| `outlook_worker` | Outlook からメールを読む。取得だけを行う | 1回の取得ごと | あり |
| `situation_board build` | 表示データを作り、`view.json` を書く | 1回のビルドごと | なし |
| `situation_board doctor` | 環境確認を行う | 1回の確認ごと | 間接（ワーカー経由） |
| `situation_board logs` | ログの一覧と持ち帰り zip を作る | 1回の実行ごと | なし |

**なぜ COM を別プロセスにするか。**
Outlook の COM は、プロファイルの再構築、アドインの競合、Object Model Guard の表示でハングすることがある。
サーバと同じプロセスで動かすと、1回のハングで画面全体が止まる。
別プロセスなら、タイムアウトで殺して、最後のスナップショットを出せる。

**なぜサーバを置くか。**
メールを開く操作、再取得、環境確認、ログ作成には、ブラウザから呼べる入口が要る。
サーバは `127.0.0.1` だけで待ち受け、画面と API 以外を公開しない。

## 4. 部品

### 4.1 CLI

`doctor`、`build`、`serve`、`demo`、`logs` を持つ。
コマンドと引数は [reference/cli.md](reference/cli.md) を正本とする。

### 4.2 サーバ

- `http.server.ThreadingHTTPServer` を使う。フレームワークを入れない。
- ルート:
  - `GET /` : 画面
  - `GET /api/view` : 表示データ
  - `GET /api/search` : 検索。種別、期間、フィールド、並び順を受け取る
  - `GET /api/doctor` : 環境確認
  - `POST /api/refresh` : 再取得と再ビルド
  - `POST /api/refresh/start` : 非同期の更新ジョブを開始
  - `GET /api/refresh/status` : 更新ジョブの段階と件数
  - `POST /api/open-mail` : Outlook でメールを開く。応答は `ok` と、失敗時の理由コード・短文
  - `POST /api/open-event` : Outlook で予定を開く。理由コードと短文はメールと同じで、予定表には書かない
  - `GET /api/logs` / `POST /api/logs/bundle` : ログの一覧と zip 作成
  - `GET` / `POST /api/settings` : 設定の読み書き。ほかにトリアージ、スレッドの分割と統合、表示データの退避がある
  - `GET /api/first-run` : 初回起動の情報
  - `GET /healthz` : 死活確認
- 起動ごとにランダムなトークンを作り、最初の URL に付ける。`GET /` はトークンを `HttpOnly`、`SameSite=Strict` の Cookie に移して `/` へ戻す。API は Cookie か `X-SituationBoard-Token` を要求する。
- `Host` が `127.0.0.1` か `localhost` 以外なら拒否する。`bind` もループバックだけを受け付ける。
- `Content-Security-Policy`、`Referrer-Policy: no-referrer`、`X-Frame-Options: DENY` を返す。
- 同時に走る取得は1つだけ。ロックファイルで排他する。
- 取得中は前回の `view.json` を出し、状態を返す。

### 4.3 取得

- `sources.outlook.mode` は `auto` / `dummy` / `live`。
- Linux では `live` を実行せず、dummy に落ちる。
- Windows で `live` が失敗した場合も、dummy に落ちて画面は出す。
- dummy は `fixtures/mock/normal.json` を読む。`sources.outlook.dummy_fixture` で差し替えられる。
- 失敗時は `sources.mail.status = nogo` と `error_code` を残し、画面は前回の内容を出す。
- 取得範囲、同一性、スレッド、COM の詳細は [reference/sources/email.md](reference/sources/email.md) を正本とする。

### 4.4 分類

ルールで初期分類し、AI が有効なら LLM で補正する。AI が失敗した項目はルールの値を使う。

- 最後の送信者が自分: 送信内容で分ける。約束は `act`、依頼は `wait`、
  共有と相づちは `read`、判定できなければ `wait`。
  完了・感謝が受信側にあり、自分の相づちだけが続く場合は `read`。
- スレッド全体に未回答の受信依頼か自分の約束が残る: `act`（`open_inbound_request`、
  `open_outbound_promise`、`open_commitment`）。
- 自分が TO で依頼語がある: `act`（要返信）
- 自分が TO で依頼語がない: `read`（共有）
- 自分が CC で対応語がある: `act`
- 自分が CC で対応語がない: `read`
- 宛先が判定できない: `unknown`
- 自動配信、メルマガ、no-reply: `read`
- 完了・感謝の返信で、依頼・質問・期限が残っていない: `read`（タグ `完了`）

完了の返信は、最新の受信メッセージと最新の送信メッセージを別々に判定する。
「ありがとうございました」の後に「ご確認ください」などが続く場合は完了にしない。
相手の完了の後に自分の短い相づちだけが続く場合は、受信側を根拠に完了を維持する。
自分の送信が新しい依頼や実質的な内容なら、受信側の完了では閉じない。
仲介者など自分以外の名前宛ての依頼は止めず、自分宛てまたは宛先なしの依頼だけを止める。
条件付きの連絡先案内と、引用の後ろにある返信も完了の本文として扱う。
AI や分類キャッシュが `act` / `wait` を返しても、ルールで完了と判定したスレッドは `read` を維持する。
ただし開いた受信依頼や自分の約束が残るなら、完了・感謝が来ても `act` を優先する。
最後が自分の送信なら、約束は `act`、依頼は `wait`、共有は `read`、判定不能は `wait` にする。
`read` も、送信の意図が依頼か判定不能なら `wait` に変えてよい。
CC で対応語がない共有は、本文に質問があっても `read` のままにする。
自動返信・不在通知は、開いた依頼や約束を閉じない。
機械の `completion_rule` を AI に渡し、AI が引用した `completion_basis` を検査して合成する。
AI だけの完了は「AI 推定の完了」として `read` にし、`completion_source` を `ai` にする。
新着と更新は、前回の起動時の基準との比較で分ける。基準になければ新着、最終日時かメッセージ数が進めば更新とする。
受信メールの並びは `ReceivedTime`、送信メールは `SentOn` を基準にする。
最新の受信メールが自分宛で、そのスレッドに自分の送信があれば ACT に戻す。
完了候補は自動で閉じず、カードのアニメーション付きの `完了候補` と操作ボタンで示す。
回答だけが返ってきたスレッドは ACT に残し、`回答あり（完了候補）` を別の印で示す。
どちらも自動で完了にしない。
SPLIT は最新メールの位置を `n/N` で出し、空本文の話題を作らない。

期限は、最新メッセージの引用を除いた本文で、日付の近くに「期限」「締切」「まで」などがあるものだけを拾う。
ISO 日付、日本語の日付、月日だけの日付、今日、明日、明後日、今週・来週・再来週の曜日、週末、月末に対応する。
相対の日付はメッセージの日付を基準にし、年がない日付は基準日に近い年で解釈する。
AI が期限を推定する場合は、根拠の引用とメッセージ日付による再計算を通したものだけを採用し、
AI だけが見つけた期限は「AI 推定」と表示して順位に使う。
Outlook のフラグ期限は `IsMarkedAsTask` と `TaskDueDate` から読み、Null と `1/1/4501` は期限なしとする。
重要度は Outlook の重要度と、至急、重要、障害、クレーム、期限、本日中、今日中の語で `high` にする。
外部チケット参照は `REDMINE-12345`、`GITLAB-45`、`SUPPORT-123`、`#123` を拾う。`SB-` は拾わない。

ルールの正本は [reference/ai/rules-v1.md](reference/ai/rules-v1.md)。

### 4.5 スレッド

`ConversationID` があればそれでまとめる。なければ `Re:` / `Fwd:` とチケット参照を除いた件名でまとめる。
画面の ID は `mail:thread:...` で安定させる。

### 4.6 要約と分割候補

1日要約は、返信が必要なもの、返信待ち、期限が近いもの、重要なもの、件数を最大7件の箇条書きにする。
1週間要約は、自分が止めているもの、相手待ち、期限、重要、読むだけ、件数を最大8件にする。
分割候補は、別件、もう一点、また、次に、2点、3点、追加で、などの語と依頼語から作る。最大3スレッド、各4話題まで。

AI が有効なら、同じ形の JSON を LLM から受け取る。
AI が無効、失敗、スキーマ不正のときは `status=fallback`、ヘッダに `AI を使わない要約`、`notice` に理由を表示する。
確定は人が行う。自動で分割しない。
仕様は [reference/ai.md](reference/ai.md)、プロンプト設計は [reference/ai/](reference/ai/) を参照する。

### 4.7 描画

- `view.json` を読み、1枚の HTML を描く。
- テンプレートエンジンを入れない。`html.escape` と素の JavaScript で組む。
- 色だけで状態を示さない。文字でも示す。
- JavaScript が死んでも、リンクと表で読めるようにする。
- メール本文はプレーンテキストだけ。HTML は描画しない。
- 画面の契約は [reference/view-schema.md](reference/view-schema.md)。

## 5. データ契約

- 表示用データは `view.json` の schema_version 20。正本は [reference/view-schema.md](reference/view-schema.md)。
- 長期の DB モデルと保持期間は [reference/data-model.md](reference/data-model.md)。
- 設定のキーは [reference/config.md](reference/config.md)。
- ログファイルの形は [reference/log-schema.md](reference/log-schema.md)。

表示データの最上位は `schema_version`、`generated_at`、`as_of`、`period`、`sources`、`brief`、`counts`、`threads`、`splits`、`schedule`、`meta` を持つ。
`as_of` は最後に取得が成功した時刻、`generated_at` はビルドした時刻である。両方を出す。
取れない値は `null` とし、画面は `—` を出す。判断できない分類値は `"unknown"` とし、画面は `不明` を出す。

## 6. AI と SYS の境界

| 担当 | やること | やらないこと |
|---|---|---|
| SYS | 取得、正規化、保存、差分、優先度、外部チケット番号の解析、紐づけ、状態の確定、描画、更新、失敗の記録 | 意味の解釈、文章の生成 |
| AI | 分類、分割候補、1日/1週間要約、差分の注釈、返信の下書き | 取得、保存、順位の決定、外部チケットの作成・更新、状態の確定、情報源の書き換え、送信 |

**入力の最小化。** AI に渡すのは、変わったスレッドの抜粋とメタデータ、下書きに必要なチケットだけ。
メールボックス全体を渡さない。添付を渡さない。本文の全文を渡さない。

**出力の検証。** 分類、分割候補、要約、注釈、下書きは JSON スキーマを検証する。
入力にない ID、部分文字列でない根拠、範囲外の確信度は捨てる。
失敗したタスクだけルールへ戻す。画面に `AI を使わない要約` と理由を出す。

**送信しない。** AI の出力は提案であり、下書きは送信しない。`Send()` を呼ぶ経路を作らない。

## 7. 失敗時の振る舞い

| 失敗 | 画面 | ログ | 次の動作 |
|---|---|---|---|
| Outlook が起動していない | `Outlook: 未起動`、最後の `as of` | エラーコードのみ | 利用者が Outlook を起動して再取得 |
| COM がタイムアウト | `Outlook: 応答なし`、最後の `as of` | タイムアウト秒数 | 取得プロセスを殺し、次回再試行 |
| Object Model Guard | `Outlook: 許可が必要` | 表示の有無 | 利用者が許可し、再取得 |
| AI 不達 | ヘッダに `AI を使わない要約`、`notice` に理由。決定的な差分は表示 | HTTP ステータス | 注釈なしで継続 |
| AI の出力が不正 | `AI: —` | バリデーションエラー | 1回再試行し、駄目なら注釈なし |
| DB ロック | 前回の `view.json` | ロック待ちの回数 | 取得を1回だけ再試行 |
| 更新の検証失敗 | `更新: 失敗` | ハッシュ、理由 | 現在のリリースで継続 |

利用者向けの切り分けは [guides/troubleshooting.md](guides/troubleshooting.md) にまとめる。

## 8. セキュリティ

- `127.0.0.1` のみ。`0.0.0.0` にしない。`bind` がループバック以外なら起動しない。
- 起動トークンと Cookie で、共有 PC での覗き見を減らす。トークンはログ、`view.json`、`data.js` に出さない。
- CORS を無効にする。外部オリジンからの API 呼び出しを拒否する。
- メール本文はプレーンテキスト。HTML を描画しない。画像を取得しない。
- ログはメタデータだけ。件名、本文、宛先、添付名、`view.json`、`site/config.json`、`ai-cache.json` を残さない。
- 添付を保存しない。`saveAttachments` を使わない。
- API キーは環境変数か、ユーザーだけが読める設定ファイルに置く。
- 更新 zip は SHA-256 を検証する。共有フォルダが信頼できない場合は署名を足す。
- 任意の COM 操作を受け付けない。`open_mail` と `open_event` は `store_id` と `entry_id` の照合だけ。

## 9. ディレクトリ構成

### 9.1 リポジトリ（コア）

```text
situation-board/
  README.md
  AGENTS.md
  docs/
    design-decisions.md
    reference/
    guides/
  src/situation_board/
    __main__.py
    config.py
    models.py
    sources.py
    classify.py
    digest.py
    split.py
    build.py
    server.py
    doctor.py
    outlook_worker.py
    mcp_client.py
    ai.py
    llm.py
    llm_tasks.py
    logging_util.py
    web/
    prompts/
  config/
  fixtures/
  tests/
  scripts/
```

### 9.2 配布先（実行時）

```text
%LOCALAPPDATA%\SituationBoard\
  launcher.cmd
  current.txt
  releases\<version>\app\
  data\
  site\config.json
  logs\
  bundles\
```

`site/config.json` は配布 zip に含めない。
初回に利用者が置くか、会社の配布手順で別途配置する。

## 10. 技術選択と理由

| 選択 | 理由 | 採用しなかったもの |
|---|---|---|
| Python 3.14（キット同梱） | すでに動いている。`outlook_mcp` と `pywin32` がある | 独自 Python の同梱 |
| `http.server` | 標準ライブラリ。依存を増やさない | Flask / FastAPI |
| SQLite | 標準ライブラリ。1人用に十分。ファイル1つ | PostgreSQL / ベクトルDB |
| 静的 HTML + 最小 JS | 壊れにくい。JS が死んでも読める | SPA フレームワーク |
| `view.json` 契約 | 描画と取得を分離できる。テストしやすい | テンプレートに直接 DB を読ませる |
| COM の別プロセス | ハングを隔離できる | サーバ内で COM |
| 共有フォルダ + zip | 管理者権限不要。エアギャップで確実 | インストーラ / MSI / ストア |
| バージョン別ディレクトリ | 実行中のファイルを置き換えない | 単一ディレクトリの上書き |

## 11. 拡張の順序

1. **メールと Redmine / GitLab**。取得とメタデータ。
2. **AI ダイジェスト**。分類、チェーンメール分割、1日要約、1週間要約。ここまで読み取り専用。
3. **仕事の流れ**。外部チケットへの紐づけ、返信の下書き、追跡。ローカル番号は発行しない。
4. **カレンダー**。今日の予定と、作業単位の期限の照合。
5. **組織の AI 基盤**。組織の知識、文書、会議へのリンク。API 連携は必要になってから。
6. **別の業務アプリ**。台帳、承認待ち、関連案件。
7. **検索**。ローカルのメタデータ検索。SQLite の FTS5 を使い、使えない環境では LIKE で代替する。

各段階で、前の段階の成功基準を満たしてから次に進む。
情報源を増やすほど、保守と権限の交渉が増える。
外部チケットを正本にする。ローカルの `work_item` は注釈として残す。
