---
status: active
type: guide
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# 困ったとき

この文書は、導入、起動、取得、AI、更新の切り分けをまとめる。
設計上の失敗時の振る舞いは [../architecture.md](../architecture.md) の7章、
情報源ごとの詳細は [../reference/sources/email.md](../reference/sources/email.md) を参照する。

## 1. まず見るもの

1. 画面右上の `環境`。GO / WARN / NO-GO / SKIP のどれか。
   `doctor-latest.json` の `quick=true` は「簡易」であり、COM、AI、MCP は未確認である。
2. `%LOCALAPPDATA%\SituationBoard\logs\doctor-latest.json` の `checks`、`quick`、`skipped`。
3. `logs\last-run.json` の `stages`、`quality`、`ai`、`errors`。
4. `logs\bundles\` の持ち帰り zip。`logs\` を丸ごと渡さない。

ログの読み方は [logging.md](logging.md)、ファイルの形は
[../reference/log-schema.md](../reference/log-schema.md) を参照する。

## 2. 導入と起動

| 現象 | 見るところ | 対応 |
|---|---|---|
| `setup.cmd` がすぐ閉じる | 実行制限、Python 不在 | client-setup 版なら `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` を確認する。なければ単体版を使う |
| `No Python runtime was found` | 配布物と PC の組み合わせ | client-setup 版なら client-setup を入れる。入れられなければ単体版を使う |
| `manifest の SHA-256 が一致しません` | zip の破損、改変 | 配布元のハッシュと照合し、zip をコピーし直す |
| `manifest のファイルがありません: app/README.md` | zip の展開が不完全。`app\` 以下が無い | 展開したフォルダを削除する。zip を右クリック →「すべて展開」で `C:\Temp` のような短いパスへ展開し直す。`logs\install-failed-<日時>.json` の `missing` を見る |
| `runtime のファイルがありません` | standalone の展開が不完全 | 展開したフォルダを削除し、standalone の zip を展開し直す。`logs\install-failed-<日時>.json` の `stage` が `runtime` |
| standalone で容量が足りない | 展開先と `%LOCALAPPDATA%` | 展開後に約45MB。導入先の `%LOCALAPPDATA%\EdgeAI\bin\python` にも約45MB使う。client-setup が既にあれば増えない |
| `EDGEAI_HOME` を設定したのに standalone が動かない | `runtime.json`、`launcher.cmd` | standalone も `%EDGEAI_HOME%` を使う。`runtime.json` の `python` と `launcher.cmd` の `%EDGEAI_HOME%` を確認する |
| client-setup を後から入れた | `%LOCALAPPDATA%\EdgeAI\bin\python` | Python は同じ場所の1つだけになる。`verify.cmd` で `win32com` と Outlook の1件読みを確認する |
| 既存の EdgeAI Python で `win32com` を読めない | `%LOCALAPPDATA%\EdgeAI\bin\python` | client-setup を修復する。standalone を入れ直すなら `setup.cmd --force` を使う |
| `同じ版をもう一度入れたい` | `releases\<版数>` | `setup.cmd` をそのまま再実行する。本体は再利用し、起動・更新ツールを入れ替える。複写し直すなら `--force` |
| `configure.cmd` で `先に setup.cmd を実行してください` と出る | `site\config.json`、`configure.cmd` の版 | 版を上げて `setup.cmd` を再実行する。設定は `%LOCALAPPDATA%\SituationBoard\site\config.json` にある |
| `rollback.cmd` で `release がありません` と出る | `current.txt`、`releases`、`rollback.cmd` の版 | 版を上げて `setup.cmd` を再実行し、`rollback.cmd` を更新する |
| `release が見つかりません` | `current.txt`、`releases` | `setup.cmd` をやり直す。`current.txt` を手で壊さない |
| 画面が白い | `http://127.0.0.1:8765/healthz` | `launcher.cmd` から起動する。ポートが埋まっていれば空きポートを自動で選ぶ。`--port 8766` で固定できる |
| `launcher.cmd` や `verify.cmd` の文字が記号になる | `.cmd` の文字コード | 配布 zip を作り直す。`.cmd` は ASCII / CRLF / BOM なし |
| セットアップが `[4/5]` で止まる | `logs\install-*.json` の `selftest` | 自己点検は実メールとAIを呼ばない。`warnings`、`doctor_error_detail`、`doctor_ok`、`build_ok` を見る。`doctor_error_detail` には例外の種類・行・関数だけを残し、本文とパスは残さない |
| `[4/5]` で `UnicodeDecodeError: 'cp932' codec can't decode byte ...` が出る | 自己点検の子プロセスの出力 | 修正前の版の不具合。導入は続行し、`warnings` に `doctor_missing` が残る。同じ版の2回目は自己点検をしないため出ない。修正後は子プロセスの出力を UTF-8 で読む。急ぐときは `setup.cmd --no-selftest` で自己点検を省略する |
| 初回起動で画面が開かない | CUI の `[n/7]` | 起動準備の途中。止まる場合は `logs\last-run.json` を見る |
| 起動が「サーバの起動に失敗しました」で終わる（0.1.52 まで） | `logs\lifecycle-history.jsonl` の `waited_ms` | 起動時のビルドは 91〜308 秒かかる。0.1.52 までは 20 秒で打ち切っていた。0.1.53 へ更新する。急ぐときは `launcher.cmd` で起動する |
| セットアップは成功したのに画面が出ない | `logs\airgap-setup.json` と `logs\lifecycle-history.jsonl` | 前者は導入、後者は起動の記録。導入が `ok` でも起動は別に失敗する。0.1.53 では `logs\startup.log` に起動時の出力が残る |
| 設定をやり直したい | `%LOCALAPPDATA%\SituationBoard\configure.cmd` | 対話に答える。既存設定はバックアップされる |
| 初回設定で保存した環境変数を消したい | `user-env-written.json` | `configure.cmd --clear-user-env` を実行する。値が変わっている項目は残る。削除後にサインインし直す |
| 環境変数を保存したくない | 設定の最後の質問 | `N` を選ぶ。最初から保存しないなら `configure.cmd --no-write-user-env` |
| 表示データやAIキャッシュを初期化したい | `configure.cmd` の最後の質問 | 既定は `N`。`y` でも削除せず `data\reset-<日時>\` へ退避する |
| Outlook で個別メールを開けない | 画面の `Outlook で開く`、`local_action` | `entry_id` があれば開ける。失敗理由を確認する。移動・削除はしない |
| メールを開いたまま画面が戻らない | `logs\app.log` の `usage.json.tmp`、`WinError 32` | 0.1.5 以降へ更新する。0.1.4 は操作回数の記録が競合すると応答を返さない |
| AI の整理が途中に見える | 画面上部の `整理 n/N`、`meta.organized`、CUI の `[3/7]` | 起動後、60秒ごとに10件ずつ進む。`remaining` が0になるまで待つ。`ai.organize_enabled` を確認する |
| 1週間より前のメールが出ない | 表示期間の選択、`data\mail-cache.json`、`sources.outlook.cache_days` | 表示期間を7日より広げる。キャッシュは既定30日。初回起動後は日ごとに古いメールが増える |
| 表示期間を変えても要約が変わらない | `meta.display.summaries_days`、`scope` | 0.1.12 以前は7日固定。0.1.13 で表示範囲が要約にも効く |
| ACT が 0 件のまま | `quality.act_ratio`、`counts.act`、期限、重要、WAIT | 0.1.13 は候補を出す。候補が的外れなら期限、重要、WAIT の順に確認する |
| 更新が5分かかる | `stages`、`ai.logical_calls`、`ai.finish_reasons` | 20 メッセージで 286〜313 秒の実績がある。AI の `length` と再試行を確認する。進捗表示を入れる |
| `usage.json` と `events.jsonl` の回数が違う | `usage_write_failed`、`usage.json.tmp` | 0.1.4 は操作回数の記録が競合すると落ちる。0.1.5 以降へ更新する。events を正とする |
| `doctor-latest.json` が4項目だけ | `quick`、`skipped` | 簡易確認である。`python -m situation_board doctor` で全項目を通す |
| `install-history.jsonl` に実パスがある | `logs\install-history.jsonl` | バンドルには入らない。共有するなら伏せ字にする。`logs\` を丸ごと渡さない |
| 古いメールが消えた | `sources.outlook.cache_days`、`mail-cache.json` の `saved_at` | 保持期間を過ぎると削除する。必要なら `cache_days` を増やす |
| WEEK が「日次 n/7」のまま | `data\digests.json`、AI の接続 | 日次要約は1回の整理で最大2日分できる。AI が失敗すると増えない |
| 環境確認で `embed NG` が出る | `ai.embed_model`、`ai.embed_path` | チャットは動く。埋め込みだけ別のモデル名かパスにする。AI Toolkit と同じく、`embed_base_url` に `/v1` を入れず `embed_path` を `/v1/embeddings` にする |
| SPLIT を作り直したい | SPLIT パネルの `再処理` | メール取得から全体を再計算する。進捗HUDが出る |
| 更新後に画面が戻らない | `current.txt`、`logs\lifecycle-history.jsonl` の `start` と `window` | 起動中の表示が消えたら `SituationBoard.cmd`、開かなければ `launcher.cmd` を試す。本体が 0.1.86 以降でも古い更新ツールが残ることがある。画面を閉じ、現在の版か新版の ZIP を空のフォルダーに展開し、 `setup.cmd` を一度実行する。新版を起動できない場合は `rollback.cmd` で前の版に戻せる |
| 更新したのに前の版の画面が出る | `logs\lifecycle-history.jsonl`、`data\instance.json` | `update.cmd` は切り替えの前に古い版を止める。古い画面が残ったときは `stop.cmd` を実行し、`SituationBoard.cmd` で開き直す |
| 画面を閉じたのにプロセスが残る | `logs\lifecycle-history.jsonl` の `launcher_exit`、`data\instance.json` | `launcher_exit` の `cleanup_ok` と残存物の真偽値を確認する。`cleanup_ok` が `false` なら、その理由と `child_exited` を見る。`stop.cmd` を実行し、残るときは `launcher.cmd` とログを確認する |
| 起動時にダイアログが出る | ダイアログの理由、`logs\lifecycle-history.jsonl` | `setup.cmd` を実行する。直らないときは `launcher.cmd` で詳しい状況を見る |
| 版数が分からない | 設定画面の「このアプリについて」 | 版数を確認する。表示が `不明` のときは画面を再読み込みする |

`.cmd` の文字コードの理由は [release.md](release.md) の3.1を参照する。

## 3. メール取得

| 現象 | 原因の候補 | 対応 |
|---|---|---|
| `Outlook: 未起動` | Outlook が閉じている | Outlook Classic を起動して `更新` |
| `Outlook: 応答なし` | COM のハング、アドイン | アプリを閉じ、Outlook を確認して再起動する |
| `Outlook: 許可が必要` | Object Model Guard | 一時許可する。恒久設定は情シスに相談する |
| `Outlook: プロファイル不一致` | 別プロファイル、OST 再構築 | Outlook のプロファイルを確認する |
| `Outlook: 権限なし` | 共有メールボックス | 対象外にする。複数アカウントは v0.1 の対象外 |
| `Outlook: 項目なし` | 移動、削除、EntryID の変更 | 再取得する。見つからなければ件名で検索する |
| 実メールの件数が出ない | `sources.outlook.mode` が dummy | `site\config.json` で `auto` か `live` にする |
| Linux で実メールが読めない | COM は Windows 専用 | 仕様どおり。dummy で確認する |

本文が読めない場合は、MCP 経由の取得を検討する。
ただし、本文、件名、宛先はログに残さない。

Outlook の引用形式や StoreID の有無を調べるときは、
持ち帰り zip の `outlook-diagnostics.jsonl` を見る。
件名、送信者、宛先、本文はハッシュ、長さ、引用フラグ、件数だけが入る。
生の値は入っていない。salt は `data\outlook-diagnostics.salt` にあり、zip には入れない。

`com_timeout` のときは、`collect_error` の `progress.last` を見る。
`stage` が `start` のままなら Outlook への接続、`folder` ならフォルダの読み込みで止まっている。
件数が増えているなら、取得範囲か `timeout_seconds` を見直す。
前回の実メールがあるときは、`as of` 付きで前回の内容を出す。
無いときは 0 件のまま「メールを取得できませんでした」と出る。demo のメールは出さない。

## 4. MCP

| 現象 | 見るところ | 対応 |
|---|---|---|
| MCP が NO-GO | `%APPDATA%\Code\User\mcp.json`、`%LOCALAPPDATA%\EdgeAI\mcp.json` | アプリは MCP なしでも動く。VS Code のユーザー設定も探す |
| `initialize` が通らない | サーバの起動、`protocolVersion` | サーバの版と設定を確認する |
| `tools/list` が空 | サーバの設定 | ツール名と引数を確認する。v0.1 は確認までで実行しない |

MCP の探索順と確認範囲は [../reference/implementation.md](../reference/implementation.md) の5章。

## 5. AI

| 現象 | 見るところ | 対応 |
|---|---|---|
| AI が NO-GO | `site\config.json` の `ai` | ルール要約で動く。接続先とモデル名を確認する |
| `AI を使わない要約` の理由が `AI: unavailable` | `last-run.json` の `ai.fallback_reasons` | 接続、認証、タイムアウトを切り分ける |
| JSON が不正 | `invalid_json` | `AI調整` を実行する。`json_mode` と出力上限を合わせる |
| 出力が途中で切れる | `truncated`、`truncated_retries`、`finish_reasons` | `AI調整` で `max_tokens_*` と `timeout_seconds` を合わせる。`length` は再試行を含む |
| `ai.calls` と `success + failure` が合わない | `logical_calls`、`attempts` | 0.1.11 以前は `calls` が試行回数である。`attempts` と `success + failure` を比べる。項目を分ける |
| 同じデータで重要度が変わる | `high_importance`、`temperature`、`seed`、`prompt_versions` | 温度0と seed 固定を試す。重要度は決定的な規則を先に置く |
| 入力が長すぎる | `prompt_too_long` | `classify_batch_size` と `max_excerpt_chars` を下げる。`AI調整` が計算する |
| thinking だけで空になる | `reasoning_only` | `AI調整` で `no_think` と `chat_template_kwargs` を入れる。切れないモデルは出力上限を増やす |
| 起動後に今日・週次のAI要約が消える | 保存済み `view.json` の `brief.status`、`last-run.json` の `ai.tasks` | 0.1.12 以前は起動時に前回要約を渡していなかった。0.1.13 は保持する。0.1.14 以前は非表示が1件でもあると `build_view` が AI 要約をAI を使わない要約へ戻していた。0.1.15 でやめた。消える場合は `view.json` の保存と `skip_ai` の引数を確認する |
| 非表示にした直後に要約が決定的になる | `brief.notice`、`ai.tasks` | 仕様。操作直後は `triage.apply_state` がAI を使わない要約を出し、`organize_wake` が次の整理で AI 要約を作り直す。数分待っても戻らないときは `last-run.json` の `ai.tasks.daily.success` を見る |
| AI は成功しているのに要約が `fallback` のまま | `brief.status`、`hidden.count`、`apply_state` の `reset_summaries` | 0.1.19 以前はビルド後の `apply_state` が非表示ありで AI 要約を捨てていた。0.1.20 でビルド後は残す。操作直後だけ決定的になる |
| 操作が無反応で、POST も無い | `events.jsonl` の `client_error`、`browser`、HAR | 0.1.20 で `window.onerror` と `unhandledrejection` を記録する。HAR を取るときは、操作した瞬間を含める |
| ボタンで確認ダイアログが出ず、POST も無い | `events.jsonl` の `client_error` に `add is not defined` があるか | 0.1.21 以前は `SB_CONFIRM` が `sb.js` 内の `add()` を呼び、ReferenceError になっていた。0.1.22 で `appendChild` に直した |
| 更新中に完了・スパムを押しても何も起きない | 画面の `AI分類・整理`、`/api/refresh/status` | 0.1.16 以前はビルドが状態ロックを持ち、操作が待たされていた。0.1.17 でビルドと状態更新のロックを分けた。更新中でも操作できる |
| ボタン、更新、AI要約の更新がすべて動かない | `app.log` に POST があるか、`events.jsonl` に `triage` があるか | 0.1.17 以前は IE11 で `fetch` と `Promise` が無く、画面の操作が送信されなかった。0.1.18 で `XMLHttpRequest` の互換関数と Promise を入れた。ブラウザを Edge にするか、0.1.18 以上へ更新する |
| フッターに `LOCK 待ち` が出る | `events.jsonl` の `lock_wait`、`/api/refresh/status` の `locks` | 状態ロックが2秒以上、またはビルドが5秒以上待っている。操作は続けられる。値が増え続けるならログを回収する |
| 操作後に画面がすぐ戻らない | 右下のスピナー、トースト | 操作中はスピナーを出す。成功後は返ってきた `view` で描き、1.2秒後と6秒後に再取得する |
| BRIEF と WEEK が縦に長い | 画面幅、`sb-brief-lanes` | 0.1.17 で全幅のレーンにした。1,000px 以下では BRIEF が1列、WEEK は2列になる |
| ブリーフだけルールになる | `ai.fallback_reasons` が `reasoning_only` / `truncated` | `AI調整` を実行し、`max_tokens_daily` / `max_tokens_weekly` を上げる。入力を減らす処理は自動 |
| SPLIT の話題が細かすぎる | 引用ヘッダ、`>`、箇条書き | `split.py` の区切りパターンを追加する。まず実メールの形を確認する |
| SPLIT が要処置にならない | `action_reason`、`decided_by` | ルール値かAI値を確認する。AI失敗時は `ai.fallback_reasons` を見る |
| SPLIT に最新の返信が出ない | 話題の `最新` chip、`received_at` | 最新メッセージを先頭に出す。出ない場合は引用除去と `thread.messages` を確認する |
| 週次だけルールになる | `fallback_reasons` の `weekly_schema` / `prompt_too_long`、`data\ai-fit.json` | 0.1.10 以降は最大の入力を試し、失敗した長さを覚えて次回に調整する。古い版なら更新する。モデルの `kind` は `completed`、`action`、`wait` なども読み替える |
| コンテキストが未確認 | `AI調整` の `出所` | `ai.context_window` に分かる値を入れる。分からなければ 8192 の仮定のまま使う |
| モデルを変えた | `AI調整` のボタンの色 | 再検査する。古い `ai-profile.json` は使われない |
| 分類だけルールになる | `meta.classify_mode` | 一部失敗として扱う。成功した項目は AI の値 |
| 遅い | `stages` と `ai.calls` | `max_threads_per_run`、`timeout_seconds`、キャッシュを見る |
| 更新のどこで止まったか分からない | 左下の `SYSTEM UPDATE` | 段階と件数を見る。AI の呼び出し中なら `AI調整` の timeout と caps を確認する |
| LM Studio でコンテキストが 8192 になる | `AI調整` の出所 | `GET /api/v0/models` の `loaded_context_length` を見る。LM Studio 側の loaded context を上げて再検査する |

`AI調整` が書き換えるのは `site\config.json` の `ai.*` だけ。
元のファイルは `config.json.bak-YYYYmmdd-HHMMSS` に残る。
検査結果は `data\ai-profile.json` にあり、メールの内容は入らない。

AI の設定は [ai-setup.md](ai-setup.md)、仕様は [../reference/ai.md](../reference/ai.md)。

## 6. 更新とロールバック

1. アプリを閉じる。
2. 新しい版の zip を展開する。
3. `setup.cmd` を実行する。
4. `current.txt` が新しい版になる。
5. `launcher.cmd` で起動する。

`site` と `data` は残る。古い release は `releases` に残る。
同じ版をもう一度実行すると、複写を飛ばして設定案内だけを行う。
複写し直す場合は `setup.cmd --force` を使う。
戻すときは `%LOCALAPPDATA%\SituationBoard\rollback.cmd` を実行する。
戻した後は `verify.cmd` で確認する。

## 7. ログが見つからない

`logs\bundles` を確認する。
画面の `ログ` ボタン、`verify.cmd`、または
`PYTHONPATH=src python3 -m situation_board logs --bundle` で作る。

## 8. 会社固有の値

会社名、ホスト名、URL、ユーザー名、実パス、メールアドレス、件名、本文を、
issue、チャット、ログ、スクリーンショットに書かない。
設定は `site\config.json` と環境変数に置く。
