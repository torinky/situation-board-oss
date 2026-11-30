---
status: active
type: reference
owner: torinky
updated: 2026-11-28
applies_to: v0.1.47
supersedes: []
superseded_by: null
---

# v0.1 の実装

この文書は、v0.1.47 で実装済みの範囲と内部構成を書く。
利用者向けの起動手順は [../guides/getting-started.md](../guides/getting-started.md)、
環境確認の手順は [../guides/troubleshooting.md](../guides/troubleshooting.md) を参照する。

## 1. 何が動くか

v0.1 は、メールの匿名データを読み、分類、1日要約、1週間要約、チェーンメールの分割候補を1枚の画面に出す。
AI が設定されていれば OpenAI 互換 API で分類・要約・分割を行い、失敗した部分は決定的ルールへ戻る。
Windows 実機では、Outlook Classic が起動していれば実メールを読む経路も持つ。
ただし、実機の COM、本文、AI エンドポイント、MCP、共有フォルダはまだ確認していない。

動くもの:

- 匿名 fixture 30 スレッドの読み込みと分類
- 3分類（act / wait / read）と unknown のフォールバック
- 相手の種別、重要度、タグ、期限、外部チケット参照
- 受信メールは `ReceivedTime`、送信メールは `SentOn` を並び順の基準にする。
  最新の受信メールが自分宛で、そのスレッドに自分の送信があれば ACT に戻す。
- 1日要約（BRIEF）と1週間要約（WEEK）
- チェーンメールの分割候補（SPLIT）
- AI による分類、要約、分割。無効・失敗時はルールへフォールバック
- 画面上の「更新」による再構築
- 画面上の「環境」による環境確認
- 画面上の「ログ」による持ち帰り zip の作成
- 初回起動時のログバンドルと画面バナー
- `doctor` コマンドによる同じ環境確認
- MCP サーバの起動確認（initialize と tools/list まで）
- Outlook COM の到達確認と、メールを開く API（Windows のみ）
- 手動 zip の作成（自己更新はまだしない）
- 単一起動、空きポートの自動選択、2回目の起動で既存の画面を開く
- `launcher.cmd` の起動時 CUI 進捗表示（`SB_QUIET=1` で抑制）

まだダミー、または未実装:

- Redmine / GitLab の課題データ取得（MCP の存在確認だけ）
- 返信下書き、外部チケットとの紐づけ
- 自己更新、共有フォルダからの自動配置
- 実機での COM 本文読み取りと Object Model Guard の確認
- 実機の AI エンドポイントでのモデル・コンテキスト・JSON 安定性の確認
- 複数アカウント、共有メールボックス、予定表
- ログの論理タスク集計、版と設定ハッシュ、実パスの伏せ字

### 1.1 実装状況

| 区分 | 項目 |
|---|---|
| 実装済み | 匿名 fixture と Outlook COM の別プロセス取得、3分類、日次・週次要約、分割候補、画面、8節の設定画面、基本プロンプトとペルソナの調整、ログ、起動トークンと Host 検査、単一起動と空きポート、起動時の CUI 進捗、CI、公開スコープと非公知の名前の機械検査 |
| 設計のみ | Redmine / GitLab の読み取り、SQLite を正本にする移行、全文検索と意味検索、自己更新 |
| 未確認 | Windows 実機の COM 本文と Object Model Guard、AI エンドポイント、MCP の実サーバ、共有フォルダ、エアギャップ実機への導入 |

「実装済み」は CI のテストで確認した範囲である。
Windows 実機でしか確かめられない項目は「未確認」に置く。

## 2. 構成

```text
run.py
src/situation_board/
  __main__.py        CLI（doctor / build / serve / demo / logs）
  config.py          設定の読み込み、site の重ね合わせ、環境変数展開
  models.py          MailMessage / Thread / MailLoadResult
  sources.py         dummy と Outlook COM の読み込み、失敗時のフォールバック
  mail_cache.py      取得済みメールの保存、併合、保持期間の切り捨て
  view_range.py      表示範囲でスレッド、案件、3手、要約をそろえる
  triage.py          案件の束、今日の3手、週報3行、スレッド完了、送信者ルール、非表示と復旧
  classify.py        件名、宛先、依頼語、期限、チケット参照、重要度のルール
  digest.py          1日要約と1週間要約の決定的フォールバック
  digest_store.py    日次要約の保存と、週次に渡す7日分の取り出し
  split.py           チェーンメールの分割候補
  mcp_client.py      MCP の stdio JSON-RPC クライアント（確認用）
  ai.py              OpenAI 互換 API の到達確認
  llm.py             LLM 呼び出しと JSON の読み取り
  llm_tasks.py       分類、要約、分割のタスク
  ai_fit.py          成功した入力長の保存と、次回に試す長さの調整
  doctor.py          アプリ内の環境確認
  outlook_worker.py  別プロセスの Outlook COM ワーカー
  calendar_cache.py  予定の保存、前回スナップショット、保持期間
  calendar_links.py  予定の件名のチケット番号、Teams URL の検証、本文からの抽出
  categories.py      分類の既定、追加分の検証、役割と表示順
  settings.py        設定画面の検証、ユーザー設定への保存
  schedule.py        予定と空きの計算（出席確定が既定）、SCHEDULE と週の組み立て
  build.py           表示データ（schema_version 16）の組み立て
  server.py          127.0.0.1 のローカルサーバ
  logging_util.py    ログと持ち帰りバンドル
  web/               画面（index.html / sb.css / sb.js / app.js）
  prompts/           版付きプロンプト
```

### 2.1 データの流れ

```text
fixture または Outlook
        ↓
MailMessage（メタデータ + 本文の抜粋）
        ↓
build_threads（会話単位にまとめる）
        ↓
classify_thread（既定の4分類、AI は設定の分類 id）
        ↓
daily digest（日付ごとに digests.json へ保存）
        ↓
build_weekly（7日分の日次要約をまとめる）
        ↓
build_brief / build_splits
        ↓
triage.decorate（案件、3手、週報3行、非表示）
        ↓
schedule.decorate（予定と空き、日ごとの events/free_blocks、SCHEDULE の ai_summary、threads の effort_minutes と工数モデル）
        ↓
triage.apply_effort（人が直した工数）
        ↓
view.json（schema_version 16、categories と分類別 counts）
        ↓
ローカルサーバ → 画面
        ↓
設定画面 → POST /api/settings → site/config.json → 設定を読み直して再表示
```

`view.json` は `%LOCALAPPDATA%\SituationBoard\data\view.json`、
Linux では `~/.local/share/situation-board/view.json` に保存する。
日次要約は同じ `data` の `digests.json` に保存する。
完了とスパムの状態は同じ `data` の `triage.json` に保存する。
`triage.json` は案件 ID のハッシュ、スレッド ID、状態、理由、日時だけを持ち、件名と本文を持たない。
送信者ごとのスパムとパートナー指定も `triage.json` の `senders` に保存する。
キーはメールアドレスのハッシュで、アドレスそのものは残さない。
人が直した工数は `triage.json` の `effort` に保存する。キーはスレッド ID。
値は型の id、分、日時、最初の修正前の値だけを持つ。
新着と更新の基準は同じ `data` の `changes-baseline.json` に保存する。
持つのはスレッド ID、最終日時、メッセージ数だけである。
起動時は AI を呼ばない。保存済みの `view.json` を `previous_view` として渡し、前回の AI 要約を残す。
新着と更新は、前回の起動時の基準 `changes-baseline.json` と比べて決める。
基準になければ `new`、最終日時が進むかメッセージ数が増えていれば `updated` とする。
`changed` は `new` または `updated` である。画面のゲージは両方を足し、内訳を「新着 n / 更新 m」と出す。
基準は起動時に一度読み、その起動中は固定する。自動整理と手動更新のビルドでは進めない。
画面が `/data.js` を読んだときと、画面を開いた後のビルドは、その時点の view を次の起動の基準として保存する。
ビルドのたびにゲージが 0 にならないようにする。
画面は `window.SB_DATA` として同じ内容を読む。

### 2.2 プロセス

- サーバは起動時に保存済みの `view.json` と `changes-baseline.json` を読む。`/api/triage/*` と `/api/sender-rule` は成功時に更新後の `view` を返す。
- 起動ごとにトークンを作り、最初の URL から `HttpOnly`、`SameSite=Strict` の Cookie へ移す。API は Cookie か `X-SituationBoard-Token` を要求する。`Host` は `127.0.0.1` か `localhost` だけを受け付ける。
- サーバ: 画面、`/api/view`、`/api/doctor`、`/api/ai/calibration`、`/api/refresh`、`/api/refresh/start`、`/api/refresh/status`、`/api/triage/case`、`/api/triage/thread`、`/api/triage/restore`、`/api/triage/restore-all`、`/api/sender-rule`、`/api/effort`、`/api/open-mail` を持つ。
- Outlook ワーカー: COM を別プロセスで動かす。サーバや UI を COM の待ちで止めない。
- MCP 確認: サーバの `doctor` から、設定されたサーバを短時間だけ起動する。
- 画面: 静的 HTML、CSS、JavaScript。外部 CDN は使わない。

## 3. 実装したコア

### 3.1 メールの読み込み

- `sources.outlook.mode` は `auto` / `dummy` / `live`。
- Linux では `live` を実行せず、dummy に落ちる。
- Windows で `live` が失敗した場合も、dummy に落ちて画面は出す。
- 失敗時は `sources.mail.status = nogo` と `error_code` を残す。画面は前回の内容を出す。
- dummy は `fixtures/mock/normal.json` を読む。`sources.outlook.dummy_fixture` で差し替えられる。

### 3.2 分類

ルールで初期分類し、AI が有効なら LLM で補正する。AI が失敗した項目はルールの値を使う。

- 最後の送信者が自分: `wait`（返信待ち）
- 自分が TO で依頼語がある: `act`（要返信）
- 自分が TO で依頼語がない: `read`（共有）
- 自分が CC で対応語がある: `act`
- 自分が CC で対応語がない: `read`
- 宛先が判定できない: `unknown`
- 自動配信、メルマガ、no-reply: `read`
- 完了・感謝の返信で、依頼・質問・期限が残っていない: `read`（タグ `完了`）

完了の返信は、引用を除いた最新の本文だけで判定する。
「ありがとうございました」の後に「ご確認ください」などが続く場合は完了にしない。
AI や分類キャッシュが `act` / `wait` を返しても、ルールで完了と判定したスレッドは `read` を維持する。
機械の `completion_rule` を AI に渡し、AI が引用した `completion_basis` を検査して合成する。
AI だけの完了は「AI 推定の完了」として `read` にし、`completion_source` を `ai` にする。
AI の `completion_basis` は NFKC と空白・改行の除去後に本文と比べる。`completed` は
真偽値の `true` と文字列の `"true"` だけを受ける。blocker があるときは採用しない。
回答だけが返ってきたスレッドは、分類を ACT のままにし、`answered_by_reply`、
`answer_source`、`answer_basis` を持つ。自動では完了にしない。
回答の本文は、最新本文から引用を除いた後、前のメッセージと同じ20文字以上の塊を落として作る。
短い「はい」は落とさない。この本文を完了の根拠、依頼語、CC の対応語、ノイズ、重要度、抜粋、
AI の `completion_rule` に共通して使う。
仲介者など自分以外の名前宛ての依頼は、完了を止めない。自分宛てまたは宛先なしの依頼は止める。
「また何かありましたらご連絡ください」のような条件付きの連絡先案内は、依頼として扱わない。
引用が先にあり、返信が引用の後ろにある Classic Outlook のメールは、最後の非引用段落を最新本文として使う。

期限は、最新メッセージの引用を除いた本文で、日付の近くに「期限」「締切」「まで」などがあるものだけを拾う。
ISO 日付、日本語の日付、月日だけの日付、今日、明日、明後日、今週・来週・再来週の曜日、週末、月末に対応する。
相対の日付はメッセージの日付を基準にし、年がない日付は基準日に近い年で解釈する。
誤検知より取りこぼしを許す方針で、1スレッド1つだけ返す。
AI が期限を推定するときは、根拠の部分文字列 `due_basis` を必須にし、メッセージの日付で再計算して一致するものだけを採用する。
AI だけが期限を出した場合も順位に使うが、画面には「AI 推定」と根拠を出す。
Outlook のフラグ期限は、`IsMarkedAsTask` が真のときだけ `TaskDueDate` を `due_hint` に入れる。
Null と `1/1/4501` は期限なしとして扱い、`TaskCompletedDate` がある完了済みのフラグも期限にしない。
`Sensitivity` が Private / Confidential のメールは取得しない。
`StoreID` は `item.Parent.StoreID`、`InternetMessageID` は `PropertyAccessor` の
`0x1035001F` から読む。取れないときだけ item の直接属性に戻す。
宛先は `item.Recipients` を走査し、`Recipient.Type` で To / CC を分ける。
SMTP は `PropertyAccessor` の `0x39FE001F`、次に Exchange の SMTP、次に Address / Name の順で取る。
取れないときだけ `item.To` / `item.CC` の文字列に戻す。
自分が送ったメールは、送信者ではなく宛先だけで相手の種別を決める。
この読み取りは Windows 実機で未確認である。

重要度は、Outlook の重要度が高い場合と、至急、重要、障害、クレーム、期限、本日中、今日中の語で `high` にする。

外部チケット参照は `REDMINE-12345`、`GITLAB-45`、`SUPPORT-123`、`#123` を拾う。
`SB-` のようなローカル番号は拾わない。
ルールの詳細は [ai/rules-v1.md](ai/rules-v1.md)。

### 3.3 スレッド

`ConversationID` があればそれでまとめる。なければ `Re:` / `Fwd:` とチケット参照を除いた件名でまとめる。
画面の ID は `mail:thread:...` で安定させる。

### 3.4 要約

日次要約は、案件の束とスレッドから、本人が次に何をするかを優先して作る。

- 今日やる1手
- 自分の動き
- 上長に共有する要点
- 気づき
- 受けたこと、進めていること、止まっていること

週次要約は、直近7日の日次要約、案件の束、スレッドから、
成果、判断してほしいこと、リスクの3行を先頭に作る。
件数だけの文は書かない。人物の評価と順位は書かない。

AI が有効なら、`daily-v7` と `weekly-v8` の JSON を受け取る。
AI が無効、失敗、スキーマ不正のときは `status=fallback`、
`AI: unavailable（ルール要約）` と表示し、決定的な要約へ戻す。

要約の不変条件を次に置く。

- AI の日次・週次要約は、非表示があるという理由で捨てない。
- 表示期間を変えても、AI 要約を期間用の決定的要約で置き換えない。
- 起動時の `skip_ai=True` では、前回の AI 要約を保持する。
- 置き換えてよいのは、AI がない、失敗した、スキーマが不正なときだけ。
- この不変条件は `tests/test_build.py` の統合テストで固定する。

### 3.5 分割候補

dummy では fixture の `splits` をそのまま使う。
実データでは、分割は決定的なルールで行う。
複数メッセージは1通ずつ、各メッセージの引用は引用ヘッダで切る。
引用ヘッダから送信者の表示名、アドレス、送信日、件名、引用の位置をメモリに残す。
引用の向きは `identity.me_emails` と `identity.me_names` で決め、外側の向きはヘッダが無いときだけ使う。
話題の手がかり（別件、もう一点、次に、依頼語、疑問符）で単位にする。
最新メッセージの本文が引用除去で空になっても、本文全体から1単位を残す。
正規化した本文が同じ転送は1件にし、引用ヘッダ付き、自分のメッセージ、ヘッダなし引用の順に残す。
話題は最新を先頭に並べ、各8単位まで。
期間内の分割候補は件数で切らず、画面は5件ずつページで出す。
各単位に `is_latest`、`message_index`、`thread_message_count`、`quoted`、`quote_index` を持たせる。
`message_index` は引用ブロックでも外側のメッセージの位置を使う。
SPLIT は実際の最後のメールから `latest_message_index` と `latest_message_total` を出し、
空本文の話題を作らない。画面は各話題に `n/N` を出す。
`closed_by_reply=true` のスレッドでは、引用された相手の単位だけを要処置から外し、
理由を「完了の返信済み。引用内の依頼は残っていない。」にする。自分側の単位は変えない。
AI は分割せず、`split_chain` でチェーン完了と各単位の状態だけを補助し、
1単位ずつ `split_action` で要処置を判定する。AI の失敗時はルールの判定を残す。
確定は人が行う。自動で分割しない。

### 3.6 画面

モックの見た目をそのまま使う。
追加したもの:

- ヘッダー右端の `設定` と `更新` のアイコン。独立した帯もドットメニューも置かない
- フッターのデモ表示
- `環境` モーダル
- `AI調整` モーダル
- ログの持ち帰り zip のパス表示
- 初回起動時のログバナー
- 重要度とタグのチップ
- `Outlook で開く`（`local_action` がある場合。`entry_id` だけで開き、`store_id` は任意）
- SPLIT パネルの `再処理`（メール取得から全体を作り直す）
- SPLIT の「最新」、送信者、受信時刻、何通目か
- `WEEK` パネル

起動時は `skip_ai=True` で、ルール分類、ルール要約、ルール分割を先に作る。
画面を開いた後、自分が始めた更新が `running` のときだけ HUD を出す。
バックグラウンドの自動整理は右下の小さな表示にし、終わったら表示だけを差し替える。
開いているカードとスクロールは保つ。
AI 更新中も前回の表示と操作は残す。

`更新` は `POST /api/refresh/start` で非同期の更新ジョブを始め、
`GET /api/refresh/status` を1.5秒ごとに読む。
返った `job_id` が変わったら、自分のジョブは終わったとみなす。
左下の「更新の進み具合」パネルに、メール読み込み、スレッド化、AI分類、日次要約、
週間要約、分割の要処置判定、表示組み立ての順で状態を出す。
パネルは現在の HUD と同じ大きさに抑え、円グラフの進捗率と7区切りの帯で示す。
状態は「実行中」「完了」「注意」「失敗」と日本語で出す。
分類はバッチごと、要処置判定は1単位ごとに件数を更新する。
完了したらパネルを閉じ、表示だけを差し替える。更新中も前回の表示は残す。
自動整理は右下に「自動整理中 N%」と細い帯だけを出す。
既存の同期 `POST /api/refresh` は残している。
HUD は外部 CDN を使わず、半透明パネル、シアンの境界、角のカット、
スキャンライン、走査線のアニメーションだけで作る。
`prefers-reduced-motion` が有効な環境ではアニメーションを止める。
`環境` は `GET /api/doctor` を呼び、GO / WARN / NO-GO / SKIP を表示する。
`AI調整` は `GET /api/ai/calibration` で状態を読み、`POST /api/ai/calibration/start` で
検査を始め、1秒ごとに状態を更新する。適用は `POST /api/ai/calibration/apply` で
`site/config.json` の `ai.*` だけを書き換える。
`ログ` は `POST /api/logs/bundle` を呼び、持ち帰り zip のパスとファイル一覧を表示する。
初回起動時は `GET /api/first-run` の結果をバナーに出し、同じバンドルを閉じた後は `localStorage` で再表示しない。

### 3.7 AI とログ

LLM の仕様は [ai.md](ai.md)、設定手順は [../guides/ai-setup.md](../guides/ai-setup.md)、
ログの仕様は [log-schema.md](log-schema.md) に分けた。
実装上の入口は `llm.py`、`llm_tasks.py`、`ai_budget.py`、`ai_tune.py`、`ai_fit.py`、`logging_util.py`。
`llm.py` は入力の概算トークンとモデルのコンテキスト長から `max_tokens` を決め、
`finish_reason` と `reasoning` を見て失敗を分類する。
`llm_tasks.py` は分類をバッチに分け、要約は最大の入力を先に試す。
`split_chain` はチェーンの先頭と決定的な単位だけを受け取り、`unit_id` の状態と完了の根拠だけを返す。
入力にない単位、不正な列挙値、入力にない根拠は捨てる。既定では状態の印だけを付け、要処置は変えない。
`ai_fit.py` は成功した入力長と失敗した上限を `data\ai-fit.json` に保存し、
次回に試す長さを決める。保存するのはトークン数と日時だけ。
`ai_tune.py` は検査を行い、`data\ai-profile.json` に結果を保存する。
`build_view` は `meta.metrics` に処理時間、品質、AI の使用状況、機能フラグを入れる。
`outlook_diag.py` は Outlook の取得形式だけを診断ログに残す。
件名、送信者、宛先、本文は salt 付き SHA-256 の先頭12文字、長さ、引用フラグ、件数に変換する。
`outlook_worker.py` がメッセージ診断を作り、`sources.load_live` が
`logs\outlook-diagnostics.jsonl` に書き、`build_view` がスレッドと分割の診断を足す。
サーバはそれを `last-run.json` と `run-history.jsonl` に書き、初回と手動で zip にまとめる。

## 4. 環境確認

`doctor` と画面の `環境` は同じ `doctor.run_checks()` を使う。
別の確認スクリプトを実機に置く必要はない。

| ID | 見るもの | 主な判定 |
|---|---|---|
| platform | OS と Python | 常に GO。ビット数も出す |
| app_data | ローカルデータの書き込み | 書ければ GO |
| edgeai | client-setup の場所と Python | client-setup 版は実機で GO / なければ NO-GO。standalone は GO。Linux は SKIP |
| outlook | Outlook Classic の場所と起動 | 起動中なら GO、未起動なら WARN |
| com | COM の到達 | ワーカーの probe が通れば GO |
| mcp | MCP サーバ | initialize と tools/list が通れば GO |
| ai | OpenAI 互換 API | `/models` が通れば GO。埋め込みは任意 |
| shared | 共有フォルダの更新マニフェスト | 読めれば GO。更新が無効なら SKIP |
| powershell | 実行ポリシー | Restricted / AllSigned は WARN |
| admin | 管理者権限 | 標準ユーザーなら GO、管理者なら WARN |

状態の意味:

- `GO`: そのまま使える。
- `WARN`: 使えるが、制約がある。人が判断する。
- `NO-GO`: その機能は使えない。代わりの経路に落ちる。
- `SKIP`: この環境では確認しない、または設定が無効。

Linux では Windows 固有の確認を SKIP にし、アプリは dummy で動く。
実機では、使っている Python（client-setup または同梱 runtime）、Outlook、COM、MCP、AI を同じ画面で確認する。

## 5. MCP と COM

### 5.1 MCP

`mcp_client.py` は、設定された MCP サーバを stdio で起動し、次だけを行う。

1. `initialize`
2. `notifications/initialized`
3. `tools/list`

v0.1 では `tools/call` を実行しない。
Redmine / GitLab のデータ取得は、次の版で `redmine:getIssues` などを足す。

設定の探索順:

1. `environment.mcp_config`
2. `%EDGEAI_HOME%\mcp.json`
3. `%EDGEAI_HOME%\cline_mcp_settings.json`
4. `site/mcp.json`
5. `config/mcp.json`

`servers` と `mcpServers` の両方の形を読む。
確認対象は既定で `outlook`、`redmine`、`gitlab`。
タイムアウトは 6 秒。失敗してもアプリは止めない。

### 5.2 COM

`outlook_worker.py` は別プロセスで動く。

- `GetActiveObject('Outlook.Application')` を使い、Outlook を新しく起動しない。
- `GetNamespace('MAPI')` で既定のプロファイルに接続する。
- 受信トレイ（6）と送信済み（5）を読む。
- `Items.Sort` と `Items.Restrict` で期間を絞る。
- 件名、送信者、宛先、CC、受信時刻、送信時刻、未読、重要度、会話 ID、EntryID、StoreID を読む。
- メールの ID は `InternetMessageID` のハッシュを優先し、なければ `StoreID + EntryID` のハッシュにする。
- `LastModificationTime` が取得開始以降のメールも取得し、後から付けたフラグを反映する。
- 本文は抜粋だけを読む。添付は読まない。
- `open_mail` は `GetItemFromID(entry_id, store_id).Display()` で該当メールを開く。
  `store_id` は省略できる。取れないプロファイルでも `entry_id` だけで個別ウィンドウを開く。
  失敗したときは画面に理由を出し、メールの移動や削除はしない。
- 送信、返信、転送、削除、移動はしない。

COM の呼び出しは 15 秒から 120 秒で打ち切る。
Outlook が未起動なら `outlook_not_running` を返し、前回のキャッシュを出す。キャッシュが無ければ空のまま NO-GO にする。

### 5.3 Python runtime の前提

配布物は2つの profile を持つ。どちらも `%EDGEAI_HOME%\bin\python\python\python.exe` を使う。

- `client-setup`: client-setup の Python を使う。既定は `%LOCALAPPDATA%\EdgeAI`。測定時は 3.14.7 で `pywin32` 入り。
- `standalone`: 同梱 runtime を同じ場所へ置く。`runtime/bin/python/python` の並びは client-setup と同じ。
  Python 3.14.7 と `pywin32` の `win32`、`win32com`、`win32comext`、`pywin32_system32` だけを入れる。
  Node、MCP、VS Code、無関係な site-packages は入れない。
  既に同じ Python があれば複写せず再利用する。`%LOCALAPPDATA%\SituationBoard\runtime` には置かない。

どちらも、導入時に選んだ Python を `runtime.json` に固定し、起動のたびに `python` を探さない。
`EDGEAI_HOME` は両方の版が参照する。通常はユーザー環境変数とマシン環境変数を変更しない。
初回設定で同意したときだけ、未設定の `EDGEAI_HOME`、`LAN_LLM_*` を
`HKCU\Environment` に書く。既存値は上書きしない。
接続設定は、`site/config.json` に値が無いときだけ client-setup の
`REDMINE_URL`、`REDMINE_API_KEY`、`GITLAB_API_URL`、`GITLAB_TOKEN`、
`LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY` を読む。
API キーは設定ファイルへ複写しない。

Outlook Classic は `C:\Program Files (x86)\Microsoft Office\Root\Office16\OUTLOOK.EXE`。
MCP は `mcp.json` の `servers` に `outlook`、`redmine`、`gitlab` などが並ぶ。
標準ユーザーで、管理者権限は使わない。

ユーザー名や実 URL はコアに入れない。
実機の値は `site/config.json` に置く。

## 6. テスト

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 scripts/check_mock.py
python3 scripts/docs_check.py
python3 scripts/check_windows_constraints.py
```

Windows の開発機では `scripts\check.cmd` を1回実行すれば、同じ検査を順に通せる。
Windows 11 と Python 3.14.10 で 593 テストが通り、skip は 4 件である。

CI は Ubuntu の Python 3.10、3.12、3.14、Windows の 3.14、macOS の 3.14 で同じ検査を回す。
macOS は開発用であり、製品の動作対象は Windows だけである。

内訳:

- 既存のモック検査 58
- 分類、期限、チケット参照
- 表示データの組み立てと保存
- 環境確認
- MCP の偽サーバとの往復
- ローカルサーバの画面、データ、更新、環境確認、ログ
- 配布 zip の manifest、導入、更新、戻す、改変検出
- LLM の偽 OpenAI サーバとの往復、分類・要約・分割の反映、失敗時のフォールバック
- ログの内容除外、持ち帰りバンドル、初回情報

実機の確認は、`doctor` の結果と、画面の `環境` を見ながら行う。

## 7. 設計判断

- **メールの取得は MCP ではなく、MCP が使うライブラリと COM を直接使う。** 取得の安定性を優先し、MCP のプロトコル層を挟まない。
- **COM は別プロセスに隔離する。** Outlook の応答待ちで画面を止めない。
- **分類と要約はルールを土台にし、AI で補正する。** AI の到達性が未確認でも、画面と価値の骨格を先に確認する。
- **AI の出力は必ず検証する。** 入力にない ID、部分文字列でない根拠、範囲外の confidence は捨てる。失敗したタスクだけルールへ戻す。
- **ログは内容ではなく判断材料を残す。** 件数、分類、時間、AI の使用、失敗理由を残し、件名・本文・宛先・下書きは残さない。
- **失敗したら dummy に落ちる。** Linux と実機の両方で、アプリが起動しない事態を避ける。
- **環境確認はアプリに組み込む。** 別スクリプトを実機に置かない。`doctor` と画面の `環境` は同じ関数を使う。
- **チケット番号は外部だけ。** `SB-` は発行しない。返信に載せるのは Redmine / GitLab の番号。
- **v0.1 では自己更新しない。** 手動 zip で配り、実機の受入後に更新機構を足す。
- **表示契約は schema_version 16。** 画面の契約は [view-schema.md](view-schema.md)。長期のデータモデル [data-model.md](data-model.md) は v2 のままで、v0.1 の画面契約とは別に扱う。
