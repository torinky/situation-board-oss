---
status: active
type: reference
owner: torinky
updated: 2026-12-25
applies_to: v0.1.93
supersedes: []
superseded_by: null
---

# v0.1 の実装

この文書は、v0.1.93 で実装済みの範囲と内部構成を書く。
利用者向けの起動手順は [../guides/getting-started.md](../guides/getting-started.md)、
環境確認の手順は [../guides/troubleshooting.md](../guides/troubleshooting.md) を参照する。

## 1. 何が動くか

v0.1.93 は、メールと予定を読み、分類、1日要約、1週間要約、チェーンメールの分割候補、検索を1枚の画面に出す。
Outlook To Do、Redmine、GitLab の課題を「仕事一覧」にまとめ、個人タスクの期限と完了を Outlook のフラグに反映できる。
表示期間の外のメールは `data/mail-archive.sqlite3` に少しずつ保管し、FTS5 で検索する。
取得するフォルダは設定画面で選び、通常取得と検索用保管の両方に使う。
予定表を有効にすると、今日の空き時間と作業時間の見積りも並べる。
AI が設定されていれば OpenAI 互換 API で分類・要約・分割を行い、失敗した部分は決定的ルールへ戻る。
Windows 実機では、Outlook Classic が起動していれば実メールを読む経路も持つ。
エアギャップ先の Windows 実機では、導入、起動、メールの取得、分類、検索を確認した。
本文の読み取りと Object Model Guard の挙動、実機の AI モデルでの JSON の安定性、MCP、共有フォルダは未確認である。

動くものは、匿名 fixture 30 スレッドと Outlook COM の別プロセス取得、3分類と unknown の
フォールバック、相手の種別・重要度・タグ・期限・外部チケット参照、日次・週次要約、
分割候補、全文検索と並べ替え、予定の空き時間と工数の比較、AI による補正、
画面の更新・環境確認・ログ、エアギャップ検証ログ、
設定画面の退避・相手分類・工数モデル、`doctor`、MCP の起動確認、メールを開く API、
手動更新とロールバック、単一起動と空きポート、Edge と Chrome のアプリウィンドウ、
`SituationBoard.cmd` と `launcher.cmd` の進捗表示、
起動中の版の判定と更新時の停止・再起動、
ウィンドウ終了に連動するランチャー、二重起動の前面化、起動失敗のダイアログ、
設定画面の版数表示、スタートメニューとデスクトップのショートカット、アプリアイコンである。

[チケット連携](sources/redmine-gitlab.md) は、Redmine / GitLab の複数プロジェクトの課題を仕事一覧と全体検索に表示し、回答コメントを既存の内容と比較して本人の確認後に追加する。
個人タスクの期限、完了、取り消しは、許可した場合だけ Outlook のフラグに反映する。初期値は読み取りのみである。
ダミーまたは未実装は、返信下書き、意味検索、署名付き自動更新、
複数アカウント・共有メールボックスである。
実機の COM 本文と Object Model Guard、実機の AI モデルでの JSON の安定性、Redmine / GitLab の実接続は未確認である。

### 1.1 実装状況

| 区分 | 項目 |
|---|---|
| 実装済み | 匿名 fixture と Outlook COM の別プロセス取得、3分類、日次・週次要約、分割候補、全文検索と並べ替え、予定の空き時間と工数の比較、画面、8節の設定画面、基本プロンプトとペルソナの調整、表示データの退避、Outlook アカウント検出、既定の工数モデル、Redmine / GitLab の読み取り、複数プロジェクトの選択、仕事一覧、回答コメントの確認と追加（許可したプロジェクトで本人確認後）、個人タスクの期限フラグの反映（初期値は読み取りのみ）、手動更新とロールバック、エアギャップ検証ログ（一部の記録項目は実機確認待ち）、ログ、起動トークンと Host 検査、単一起動と空きポート、Edge と Chrome のアプリウィンドウ、日常起動用の `SituationBoard.cmd`、起動時の CUI 進捗、起動中の版の判定と更新時の停止・再起動（起動中の旧版の停止は実機未確認）、ウィンドウ終了に連動するランチャー、二重起動の前面化（実機未確認）、起動失敗のダイアログ（実機未確認）、設定画面の版数表示、ショートカット、アプリアイコン、CI、公開スコープと非公知の名前の機械検査 |
| 設計のみ | SQLite を正本にする移行、意味検索、アプリからの自動更新 |
| 未確認 | Windows 実機の COM 本文と Object Model Guard、実機の AI モデルでの JSON の安定性、MCP の実サーバ、共有フォルダ、起動中の旧版の停止、二重起動の前面化、起動失敗ダイアログ、standalone の初回導入 |

「実装済み」は CI のテストで確認した範囲である。
導入、起動、メールの取得、分類、検索は、エアギャップ先の Windows 実機でも確認した。
Windows 実機でしか確かめられない項目は「未確認」に置く。
起動中の版の判定と更新時の停止・再起動は、起動中の旧版を止める経路だけが未確認である。
画面を閉じたときの終了は 0.1.55 の実機で確認済みである。二重起動の前面化は未確認である。
起動、終了、更新の仕様は [app-lifecycle.md](app-lifecycle.md) にある。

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
  classify.py        件名、宛先、依頼語、期限、チケット参照、重要度、送信内容の意図と開いた項目のルール
  digest.py          1日要約と1週間要約の AI を使わないフォールバック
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
  build.py           表示データ（schema_version 20）の組み立て
  server.py          127.0.0.1 のローカルサーバ
  logging_util.py    ログと持ち帰りバンドル
  web/               画面（index.html / sb.css / sb.js / app.js）
  prompts/           版付きプロンプト
```

### 2.1 データの流れ

```text
fixture または Outlook
        ↓
MailMessage（メタデータ + 本文の抜粋 + 実フォルダ名とパス）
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
view.json（schema_version 20、categories と分類別 counts）
        ↓
ローカルサーバ → 画面
        ↓
設定画面 → POST /api/settings → site/config.json → 設定を読み直し、最後のメール断面から再表示
```

`classify_thread` はスレッドを時系列に見て、最新の送信内容の意図（`sent_last_intent`）と、
開いた受信依頼（`open_inbound_requests`）、送信約束（`open_outbound_promises`）、
送信依頼（`open_outbound_requests`）を決める。
AI と分類キャッシュの後にも `enforce_direction_guard` が同じ事実で分類を補正する。
補正で分類が変わったときだけ `direction_guard_applied` を立てる。
`read` 以外に補正するときは、AI の完了の印（`closed_by_reply`、`completion_source`、
`completion_basis`、`完了` タグ）を残さない。分類が同じ ACT でも同じである。

`classify_thread` は、スレッドの `folder_path` と `folder_name` を最新メッセージから写す。
古いメッセージのフォルダは使わない。取得の監査は `MailLoadResult.audit` に持ち、
`build_view` が `sources` の `mail` にだけ載せる。

`view.json` は `%LOCALAPPDATA%\SituationBoard\data\view.json`、
Linux では `~/.local/share/situation-board/view.json` に保存する。日次要約は同じ `data` の `digests.json` に保存する。
完了とスパムの状態は `data/triage.sqlite3` に保存する。
`triage.sqlite3` は案件 ID のハッシュ、スレッド ID、状態、理由、日時だけを持ち、件名と本文を持たない。
送信者ごとのスパムとパートナー指定も `triage.sqlite3` の `triage_sender` に保存する。
キーはメールアドレスのハッシュで、アドレスそのものは残さない。
人が直した工数は `triage.sqlite3` の `triage_effort` に保存する。キーはスレッド ID。
値は型の id、分、日時、最初の修正前の値だけを持つ。
一括完了は `POST /api/triage/threads` に200件まで渡し、1回の保存で適用する。
取り消しは `POST /api/triage/threads/undo` にトークンを渡し、直前の1回だけ60秒間使える。
どちらの応答も、更新後の `view` と `hidden` を返す。
新着と更新の基準は同じ `data` の `changes-baseline.json` に保存する。
持つのはスレッド ID、最終日時、メッセージ数だけである。
起動時は AI を呼ばない。保存済みの `view.json` を `previous_view` として渡し、前回の AI 要約を残す。
設定保存も、最後に成功した `MailLoadResult` があれば、Outlook を読まずに `build_view` で表示を作り直す。
このとき予定は保存済みのカレンダーキャッシュだけを使い、相手と一致方式はルールで分類し直す。
AI が使えるときは `skip_ai=True` にし、前回の AI の日次・週次要約、範囲要約、報告3行を残す。
分類を変える保存で AI が使えないときは `skip_ai=False` にし、
`build_view` が作る AI を使わない要約を表示する。分類を変えない保存では要約を作り直さない。
作り直した結果は triage の状態と工数を反映して `view.json` へ書き、保存の応答に載せる。
応答の `summary_refresh` は、AI が使えて作り直しを頼んだときは `started`、
AI が使えないときは `unavailable`、分類を変えないときは `not_needed` にする。
分類を変える設定で AI が使えるときは、保存後に裏の AI 更新を始め、要約を作り直す。
裏の更新がすでに動いていて始められないときは、終わったように見せず、後で更新すると伝える。
断面が無い、または作り直しに失敗したときは従来の更新へ戻し、応答の `applied_immediately` を `false` にする。
AI のプロンプト、接続先、ポートの変更は、次の更新または再起動で反映する。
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
- サーバ: 画面、`/api/view`、`/api/doctor`、`/api/ai/calibration`、`/api/refresh`、`/api/refresh/start`、`/api/refresh/status`、`/api/triage/case`、`/api/triage/thread`、`/api/triage/restore`、`/api/triage/restore-all`、`/api/sender-rule`、`/api/effort`、`/api/open-mail`、`/api/open-event` を持つ。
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
分類の条件と理由コードは [ai/rules-v1.md](ai/rules-v1.md)、
入力と出力の契約は [ai.md](ai.md) を正本とする。

- 最後の送信者が自分なら、約束は `act`、依頼は `wait`、共有と相づちは `read`、
  判定できなければ `wait` にする。
- 未回答の受信依頼か自分の約束が残るなら `act`。開いた自分の依頼だけなら `wait`。
- 自分が TO で依頼語か疑問符があれば `act`、なければ `read`。
- 自分が CC のみで対応語があれば `act`、なければ `read`。本文に質問があっても `read`。
- 宛先が判定できなければ `unknown`。自動配信、メルマガ、no-reply は `read`。
- 完了・感謝の返信で依頼・質問・期限が残っていなければ `read`（タグ `完了`）。

完了は受信側と送信側を別々に判定し、AI の `completion_basis` を本文と照合する。
blocker があるときや根拠がないときは完了を採用しない。AI だけの完了は
`completion_source=ai` とし、画面に「AI 推定の完了」と出す。
回答だけの返信は `act` のまま `answered_by_reply`、`answer_source`、`answer_basis` を持ち、
自動で完了にしない。引用が先で返信が後ろにある Classic Outlook のメールは、
最後の非引用段落を最新本文として使う。

分類キャッシュの署名は、スレッドの内容とプロンプト版に加えて、identity と
`CLASSIFY_RULES_VERSION` の指紋を含む。identity の設定保存後やルール版の更新後は、
古い分類を戻さない。案件、3手、スレッドは同じ表示データから作るため、
AI 分類の変更は全パネルに同じように反映する。

### 3.3 スレッド

手動の指定、`In-Reply-To`、`References`、`ConversationID`、返信の印がある `ConversationTopic`、返信の印がある正規化件名、メッセージ ID の順にまとめる。返信ヘッダの親が範囲にないときは、`References` の次の親を探す。`ConversationID` がない場合は、返信の印があるときだけ話題・件名で付ける。返信の印がないメール、転送だけのメール、自動返信は、返信ヘッダがない限りメッセージ ID ごとに分ける。
付けるときと異なる ID をまとめるときは、参加者、相手、14日以内（設定可）の時間、向き、StoreID、チケット番号、`List-Id`、転送を検査する。異なる ID は同じ `ConversationTopic` と返信の印か2通以上があるときだけまとめる。ID は `mail:thread:...` で安定させる。

### 3.4 要約

日次は案件の束とスレッドから、今日やる1手、自分の動き、上長に共有する要点、気づき、
受けたこと、進めていること、止まっていることを優先して作る。
週次は直近7日の日次要約、案件の束、スレッドから、成果、判断してほしいこと、リスクの3行を
先頭に作る。件数だけの文、人物の評価、順位は書かない。

AI が有効なら `daily-v7` と `weekly-v8` の JSON を受け取る。
無効、失敗、スキーマ不正のときは `status=fallback`、ヘッダに `AI を使わない要約`、`notice` に理由を表示し、
ルール要約へ戻す。AI の日次・週次要約は、非表示、表示期間の変更、
起動時の `skip_ai=True` で置き換えない。置き換えてよいのは AI がない、失敗した、
スキーマが不正なときだけである。この不変条件は `tests/test_build.py` の統合テストで固定する。

### 3.5 分割候補

dummy では fixture の `splits` をそのまま使う。実データの分割は決定的なルールで行い、
複数メッセージを1通ずつ、各メッセージの引用を引用ヘッダで切る。
引用の向きは `identity.me_emails` と `identity.me_names` で決め、外側の向きは
ヘッダが無いときだけ使う。話題の手がかりで単位にし、最新メッセージの本文が
引用除去で空でも本文全体から1単位を残す。同じ転送は1件にし、各8単位まで、
最新を先頭に並べる。画面は5件ずつページで出す。

各単位は `is_latest`、`message_index`、`thread_message_count`、`quoted`、`quote_index` を持つ。
`closed_by_reply=true` では引用された相手の単位だけを要処置から外し、自分側は変えない。
AI は分割せず、`split_chain` と `split_action` で状態と要処置だけを補助する。
失敗時はルールの判定を残し、確定は人が行う。自動で分割しない。

### 3.6 画面

モックの見た目をそのまま使い、ヘッダー右端の `設定` と `更新`、フッターのデモ表示、
`環境` と `AI調整` のモーダル、ログ zip のパス、初回バナー、重要度とタグのチップ、
`Outlook で開く`、SPLIT の `再処理` と最新情報、`WEEK`、設定追加の件数バナーを足した。

起動時は `skip_ai=True` でルール分類・要約・分割を先に作り、画面を開いた後に自分が始めた更新が `running` のときだけ HUD を出す。自動整理は右下の小さな表示にし、終わったら表示だけを差し替える。開いているカード、スクロール、前回の表示は保つ。
画面の状態は `UI_STATE` に集める。スクロール、`details` の開閉キー、選択中の ID、絞り込みだけを持ち、件名・本文・アドレスは持たない。描画前に `captureUiState`、後に `applyUiState` を呼び、`details` に `data-state-key` を付ける。`toggle` で開閉を記録する。
再読み込みをまたぐときは `sessionStorage` にスクロール、開閉キー、選択 ID だけを残す。`location.reload` と `innerHTML` は使わず、`scripts/check_ui_state.py` で検査する。

`更新` は `POST /api/refresh/start` で非同期ジョブを始め、`GET /api/refresh/status` を
1.5秒ごとに読む。`job_id` が変わったら自分のジョブは終わったとみなす。
進捗はメール読み込み、スレッド化、AI分類、日次要約、週間要約、分割の要処置判定、
表示組み立ての順に出し、状態は「実行中」「完了」「注意」「失敗」と日本語で示す。
HUD は外部 CDN を使わず、「アニメーションを使う」がオフのときは動きを止める。
`環境` は `/api/doctor`、`AI調整` は `/api/ai/calibration`、`ログ` は `/api/logs/bundle` を呼ぶ。
初回起動は `/api/first-run` の結果をバナーに出し、閉じた後は `localStorage` で再表示しない。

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
| ai | OpenAI 互換 API | `/models` が通れば GO。埋め込みの接続確認は P5 の前。意味検索は P5 で必須 |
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
Redmine / GitLab の課題は各サービスの読み取り用 REST API を使う。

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
  `store_id` 付きで解決できないときは `entry_id` だけで1回だけ再試行する。再試行で開けたら
  画面にはエラーを出さず、ログに `store_mismatch` を残す。
  失敗したときは理由コード（`outlook_not_running`、`item_not_found`、`display_denied`、`com_error` など）と
  利用者向けの短文を返す。メールの移動や削除はしない。
- 予定も同じ `open_mail` モードで開く。予定レコードの `EntryID` と `StoreID` を `GetItemFromID` に渡し、
  解決した予定1件を表示する。予定の作成、変更、削除、招待への応答はしない。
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
PYTHONPATH=src python3 -m unittest discover -s tests -v && python3 scripts/check_mock.py && python3 scripts/check_ui_text.py && python3 scripts/check_ui_state.py && python3 scripts/docs_check.py && python3 scripts/check_harness.py && python3 scripts/check_windows_constraints.py
```

Windows の開発機では `scripts\check.cmd` を1回実行すれば、unittest、check_mock、check_ui_text、
check_ui_state、docs_check、check_harness、check_windows_constraints を同じ順に通せる。
CI は Ubuntu の Python 3.10、3.12、3.14、
Windows と macOS の 3.14 で同じ検査を回す。macOS は開発用で、製品の対象は Windows だけである。
テストは、モック検査、分類・期限・チケット参照、表示データの組み立てと保存、環境確認、
MCP の偽サーバとの往復、ローカルサーバ、配布 zip の manifest・導入・更新・戻す・改変検出、
LLM の偽サーバとの往復とフォールバック、ログの内容除外と持ち帰りバンドルを確認する。
実機では `doctor` と画面の `環境` を見ながら確認する。

## 7. 設計判断

- **メールの取得は MCP ではなく、MCP が使うライブラリと COM を直接使う。** 取得の安定性を優先し、MCP のプロトコル層を挟まない。
- **COM は別プロセスに隔離する。** Outlook の応答待ちで画面を止めない。
- **分類と要約はルールを土台にし、AI で補正する。** AI の到達性が未確認でも、画面と価値の骨格を先に確認する。
- **AI の出力は必ず検証する。** 入力にない ID、部分文字列でない根拠、範囲外の confidence は捨てる。失敗したタスクだけルールへ戻す。
- **ログは内容ではなく判断材料を残す。** 件数、分類、時間、AI の使用、失敗理由を残し、件名・本文・宛先・下書きは残さない。
- **失敗したら dummy に落ちる。** Linux と実機の両方で、アプリが起動しない事態を避ける。
- **環境確認はアプリに組み込む。** 別スクリプトを実機に置かない。`doctor` と画面の `環境` は同じ関数を使う。
- **チケット番号は外部だけ。** `SB-` は発行しない。返信に載せるのは Redmine / GitLab の番号。
- **v0.1 は手動更新だけ。** `update.cmd` で版を切り替える。署名なしの自動更新はしない。
- **表示契約は schema_version 20。** 画面の契約は [view-schema.md](view-schema.md)。長期のデータモデル [data-model.md](data-model.md) は v2 のままで、v0.1 の画面契約とは別に扱う。
