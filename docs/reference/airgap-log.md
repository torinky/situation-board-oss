---
status: active
type: reference
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# エアギャップ検証ログ

## 1. 目的

エアギャップ先の Windows で、セットアップ、更新、起動、メール取得、AI、画面のどこが動き、どこで止まったかを、あとから1つの束で説明できるようにする。
担当者が変わっても、同じログから同じ判断ができることを目的とする。

この文書のログは、通常の `last-run.json` と `events.jsonl` を置き換えない。
エアギャップの確認に必要な項目だけを、安定した名前と形で別に残す。

## 2. ファイル

| ファイル | 書くもの | 更新 |
|---|---|---|
| `logs/airgap-setup.json` | 直近のセットアップまたは更新の結果 | `install.py` と `update.py` が上書き |
| `logs/airgap-latest.json` | 直近の起動環境と、各段階の最後の結果 | アプリが起動時と各段階の終了時に上書き |
| `logs/airgap-history.jsonl` | セットアップ、更新、起動、画面、メール、AI、設定、環境確認、終了の履歴 | 1行1イベントで追記 |

3つとも持ち帰り zip に入れる。
`airgap-history.jsonl` は 1 MB で1世代だけ退避する。`airgap-latest.json` と `airgap-setup.json` は上書きする。

## 3. 共通の形

```json
{
  "schema": 1,
  "ts": "2026-12-02T09:00:00+09:00",
  "event": "airgap.startup",
  "result": "ok",
  "reason": null,
  "app_version": "0.1.50",
  "profile": "standalone",
  "runtime": "embedded",
  "python_mode": "copied",
  "os": {"name": "Windows", "build": "22631", "arch": "64"},
  "duration_ms": 1200,
  "details": {}
}
```

- `schema` はこの形の版。項目を足すときは上げる。消すときは上げて、読み手が判断できるようにする。
- `result` は `ok`、`warn`、`fail`、`skip` のどれか。
- `reason` は自由文にせず、下の理由コードから選ぶ。例外のメッセージは入れない。
- `profile` は `standalone`、`client-setup`、`unknown` のどれか。
- `runtime` は `embedded`、`edgeai`、`system`、`unknown` のどれか。
- `python_mode` は `copied`、`reused`、`shared`、`unknown` のどれか。同梱の Python を複写したか、既存を再利用したか、共有の Python を使ったかを表す。古い記録では `null` になる。
- `os.build` は Windows のビルド番号だけ。ホスト名とユーザー名は入れない。
- `duration_ms` はミリ秒の整数。測れないときは `null` にする。
- `details` はイベントごとの項目だけを持つ。

## 4. イベントと項目

| イベント | 主な `details` | 分かること |
|---|---|---|
| `airgap.setup` | `mode`（`first_install`、`same_version`、`update`）、`from_version`、`to_version`、`profile`、`runtime_source`（`copied`、`reused`、`shared`）、`python_version`、`pywin32_version`、`runtime_copied_files`、`configure_required`、`configure_opened`、`selftest`、`current_written`、`launcher_written` | 初回か同版か更新か、どちらの配布物か、Python を複写したか再利用したか、CUI の設定対話が開いたか、自己テストが通ったか |
| `airgap.update` | `from_version`、`to_version`、`manifest_schema`、`manifest_sha256_prefix`、`zip_sha256_prefix`、`signature`、`profile_selected`、`backup_created`、`rollback_available`、`current_before`、`current_after` | どの版からどの版へ、どの profile で、署名の有無、設定の退避、切り替えの前後 |
| `airgap.startup` | `port`、`port_available`、`bind`、`second_instance`、`startup_ms`、`view_source`、`item_count` | 空きポートで起動したか、既存の画面に繋いだか、表示データの出所と件数 |
| `airgap.window` | `mode`（`app`、`browser`、`none`）、`browser`（`edge`、`chrome`、`default`、`none`）、`browser_version`、`webview2_version`、`reused_process` | アプリウィンドウで開いたか、既存プロセスに委譲したか、WebView2 があるか |
| `airgap.mail` | `source`（`outlook`、`cache`、`dummy`）、`status`、`item_count`、`message_count`、`thread_count`、`folder_count`、`audit`（`window_days`、`folder_count`、`totals`）、`com_error`、`as_of` | Outlook から読めたか、キャッシュに落ちたか、COM の失敗種別、取得監査の件数 |
| `airgap.ai` | `enabled`、`task`、`status`、`fallback_reason`、`latency_ms`、`calls` | AI を使ったか、どの処理で、何に落ちたか |
| `airgap.config` | `missing_keys_count`、`unknown_keys_count`、`missing_sections`、`backup_created` | 更新後に追加された設定の数、未知のキーの数、退避の有無 |
| `airgap.doctor` | `summary`、`checks`（`com`、`mcp`、`ai`、`shared`、`permissions` の `status` と `reason`） | 環境確認のどこが GO、WARN、NO-GO か |
| `airgap.shutdown` | `uptime_s`、`reason` | 正常終了か、強制終了か |

`airgap.setup` は `install.py` と `update.py` が書く。
`airgap.update` は `update.py` が書く。
`airgap.update` の `rollback_available` は、失敗したときも記録する。
戻せる版が残っているかを、更新後の起動で確かめるために使う。
それ以外はアプリが書く。
同じ起動中に同じイベントが複数回起きるときは、`airgap-history.jsonl` には全部を残し、`airgap-latest.json` には最後だけを残す。

`airgap.mail` の `item_count` と `message_count` はメールの通数の合計、`thread_count` はスレッド数である。
`audit` は取得監査の要約で、`window_days`、フォルダ数、件数の合計に加え、次の項目を持つ。

- `collect`: `offset`、`next_offset`、`total_folders`、`processed`、`deferred`、`partial`
- `scope`: `declared`、`read`、`unsupported`
- `folder_flags`: `time_capped` の件数と `cap_reasons` の内訳
- `folder_mode`、`folder_selected_count`、`folder_setup_done`

フォルダの実パス、表示名、件名、本文、アドレスは持たない。
P6.5 の個別操作（`open_mail`、`open_event`、`settings_apply`、`classify`、`summary`、`search_filter`、`search_ime`、`thread_decision`）は `events.jsonl` と `outlook-diagnostics.jsonl` に残す。
`airgap-latest.json` には入れない。

### 4.1 画面と更新の確認イベント

配布版の切り替えと再起動は別に判定する。`scripts/log_sweep.py` は更新記録直前の5分以内にある
最後の `lifecycle-history.jsonl` の `start` を照合する。
更新先の版と応答した版が同じ場合に `responding` とする。起動要求だけの旧形式は `launch_only`、
失敗は `failed`、根拠が不足する場合は `unknown` とする。後から画面を開いた事実だけでは自動再起動を確認できない。

画面からの確認と実行は `events.jsonl` に残す。持ち帰り zip に含まれる。
版数は数字と点だけに絞り、読めない値は `null` にする。
URL、共有パス、フォルダ名、アドレス、件名は残さない。

| イベント | 主な項目 | 分かること |
|---|---|---|
| `update_check` | `force`、`ok`、`available`、`configured`、`current`、`latest`、`reason`、`duration_ms` | 画面が更新を確認したか、新しい版があったか、どこで止まったか |
| `update_apply` | `ok`、`error`、`reason`、`version`、`current`、`trigger`、`duration_ms` | 画面から更新を開始できたか、拒否された理由は何か |
| `update_notice` | `action`、`version`、`critical`、`source` | 通知を出した、後で、スキップ、開いた、開始したのどれか |
| `settings_open` | `source`、`tab`、`update_available` | 初回起動でフォルダ設定が開いたか、利用者が開いたか |
| `about` | `action`、`link` | 公開情報のどのリンクを開いたか |
| `settings` | `folder_mode`、`folder_path_count`、`folder_setup_done` | 全フォルダか選択したフォルダか、設定を終えたか |
| `archive_collect` | `done`、`stored`、`scanned`、`folders`、`partial`、`folder_index`、`item_offset`、`total_folders`、`pending`、`cycle`、`duration_ms` | 保管がどこまで進み、次にどこから読むか |

`update_notice.action` は `prompted`、`snoozed`、`skipped`、`opened`、`apply_clicked` のどれか。
`settings_open.source` は `first_run`、`user`、`update`、`about` のどれか。
`about.link` は `home`、`releases`、`issues`、`license` のどれか。
`archive_collect` は、フォルダ設定が終わるまで待つ間だけ `waiting: true` と `reason: folder_setup_pending` を持つ。
`folder_index` は処理済みのフォルダ数。`item_offset` が増えていれば同じフォルダでも進んでいる。
保留件数 `pending` が正の場合、残りのフォルダを読んだ後で保留分を再試行する。
一巡の確認は `done` と `cycle` で行う。旧版で記録がない項目は未確認とする。

保管の開始は起動から60秒後。途中で区切ったときは30〜300秒、一巡後は30分休む。
連続失敗時は60秒から最大15分まで間隔を延ばす。

CPU 負荷は `events.jsonl` の `cpu_sample` で、観測区間とサーバーの CPU 時間を比較する。
`run-history.jsonl` の `stages.thread_cpu_ms` はスレッド組み立ての実行スレッドだけを測る。
メール、予定、検索用の保管は `outlook-diagnostics.jsonl` の `worker_cpu_ms` を見る。
応答が得られなかった分は未確認。時間切れや待機を CPU 消費とみなさない。

### 4.2 終了時の後始末

アプリを閉じたあとにサーバやファイルが残っていないかは、`lifecycle-history.jsonl` の `launcher_exit` で確認する。
ランチャーがロックを取ったあとの終了時に1件書き、例外で終わったときも残す。

| 項目 | 分かること |
|---|---|
| `result` | `clean` なら後始末に成功、`leftover` なら残ったものがある |
| `reason` | `window_closed`、`shutdown_requested`、`heartbeat_timeout`、`stop_failed`、`server_start_failed`、`launcher_exception` などの終了理由 |
| `cleanup_ok` | 子プロセスが終わり、Windows では `instance.json`、`instance.lock`、`shutdown.requested`、`launcher.lock` が残っていない |
| `child_exited` | 子サーバが終了したか |
| `orphan_replaced` | 管理外の同じ版のサーバを止めて起動し直したか |
| `instance_present`、`instance_lock_present`、`shutdown_request_present`、`launcher_lock_present` | 後始末のあとにそれぞれのファイルが残っているか |

これらは版、理由コード、真偽値だけを持ち、実パスと URL は持たない。
古い版のログに `launcher_exit` がない場合は未確認とする。
`scripts/log_sweep.py` は `signals.lifecycle` に終了回数、`clean_runs`、`leftover_runs`、`orphan_replaced_runs`、`stale_instance_runs`、`stop_failed_runs` と最後の `launcher_exit` を出す。
後始末に残りがあれば #153 の `verify`、残りがなく古いインスタンスの記録もなければ `close-candidate` を候補にする。

## 5. 理由コード

自由文を避けるため、次のコードを使う。

- 画面: `edge_missing`、`chrome_missing`、`browser_missing`、`webview2_missing`、`app_window_failed`、`browser_fallback`
- 起動: `port_in_use`、`bind_failed`、`second_instance`、`startup_timeout`
- メール: `outlook_not_running`、`com_timeout`、`com_guard`、`com_permission`、`outlook_profile_missing`、`folder_missing`、`cache_used`
- AI: `ai_disabled`、`endpoint_unreachable`、`timeout`、`invalid_json`、`fallback_rule`
- 更新: `manifest_missing`、`manifest_unreachable`、`manifest_invalid`、`manifest_schema`、`manifest_package`、`manifest_version`、`profile_missing`、`profile_invalid`、`archive_missing`、`archive_size`、`archive_hash`、`manifest_changed`、`version_invalid`、`downgrade`、`unsafe_path`、`unsafe_zip`、`zip_too_large`、`archive_invalid`、`inner_manifest_missing`、`inner_manifest_hash`、`inner_manifest_invalid`、`inner_manifest_version`、`inner_manifest_profile`、`install_failed`、`current_not_switched`、`same_version`、`cancelled`、`installed`、`site_manifest_empty`、`site_manifest_multiple`、`site_manifest_invalid`、`site_manifest_too_long`、`site_manifest_encoding`、`site_manifest_unreadable`

`site_manifest_*` は、配布先設定 `update-manifest.txt` を読めない場合に使う。
値、UNC、ホスト名はログに書かない。残すのは理由コードと SHA-256 の先頭だけとする。

`manifest_missing` は `update.manifest` が未設定か、指したファイルが無い場合に使う。
`manifest_unreachable` は権限や共有に届かず読めない場合に使う。
更新は、マニフェストを読む段階で止まったときも `airgap.update` と `checks.update_ok` に残す。
- 設定: `defaults_missing`、`unknown_keys_present`、`missing_keys_present`、`backup_failed`
- 環境: `doctor_nogo`、`doctor_warn`

複数の理由があるときは、最初に止めた理由を `reason` にし、残りは `details.related_reasons` に入れる。

## 6. `airgap-latest.json` の形

```json
{
  "schema": 1,
  "generated_at": "2026-12-02T09:00:00+09:00",
  "app_version": "0.1.50",
  "profile": "standalone",
  "runtime": "embedded",
  "python_mode": "copied",
  "os": {"name": "Windows", "build": "22631", "arch": "64"},
  "features": {
    "edge": {"present": true, "version": "..."},
    "chrome": {"present": false, "version": null},
    "webview2": {"present": true, "version": "..."},
    "outlook": {"present": true, "version": null},
    "python": {"version": "3.11.9", "pywin32": "..."}
  },
  "last_setup": {},
  "last_update": {},
  "last_startup": {},
  "last_window": {},
  "last_mail": {},
  "last_ai": {},
  "last_config": {},
  "last_doctor": {},
  "checks": {
    "setup_ok": true,
    "window_ok": true,
    "mail_ok": true,
    "ai_ok": true,
    "update_ok": true,
    "rollback_ok": true
  }
}
```

`features` は有無と版だけを持つ。実行ファイルのパスは入れない。
`checks` は、その項目をまだ試していないときは `null` にする。`false` と「未実施」を混ぜない。

## 7. プライバシー

- 実パス、UNC パス、共有フォルダ名、ホスト名、ユーザー名、メールアドレス、件名、本文、宛先、下書き、API キー、トークンを入れない。
- 実装の観測ログ（分類の判断、AI の適用、キャッシュ、プロンプト版）も、件数、真偽値、理由コード、ハッシュ、版だけにする。
- `site/config.json` の値と `ai-cache.json` を入れない。
- 設定の不足は件数と節名までにする。未知のキー名は、利用者が付けた名前を含みうるので件数だけにする。
- 例外はクラス名と理由コードまでにする。例外メッセージ、標準出力、標準エラーを入れない。
- `airgap-history.jsonl` も `_scrub` と `_redact` を通す。ただし、そもそも入れない項目を設計で減らす。
- ログの書き込みに失敗しても、起動、更新、メール取得を止めない。`app.log` に例外クラスだけを残す。

## 8. 検証の手順

エアギャップ先から持ち帰ったら、次の順で見る。

1. `airgap-setup.json` の `details.mode`、`details.profile`、`details.runtime_source`、`details.selftest`、`details.current_written` を見る。`runtime_source` が `copied` なら同梱の Python を複写し、`reused` なら既存を使い、`shared` なら client-setup の共有 Python を使っている。
2. `airgap-latest.json` の `checks` で、未実施と失敗を分ける。
3. `last_window.details.mode` が `app` か、`browser` に落ちた理由は何かを見る。`browser`、`browser_version`、`webview2_version` も見る。
4. `last_mail.source` と `com_error` を見る。`cache` なら `as_of` の古さを見る。
5. `last_ai.status` を見る。`disabled` と `fallback` を分ける。
6. `last_config.missing_keys_count` と `unknown_keys_count` を見る。
7. `last_update` の `signature`、`hash`、`current_before`、`current_after` を見る。
   `setup.cmd` 経由の更新では `last_update` は null になる。そのときは `last_setup.details` の `mode`、`from_version`、`to_version`、`current_written`、`launcher_written` を見る。
8. 失敗があれば `airgap-history.jsonl` の時系列で、最初に止まった場所を確認する。`airgap.doctor` の `details.failed` に、落ちた点検の ID と状態が入る。
9. `lifecycle-history.jsonl` の最後の `launcher_exit` で、`cleanup_ok` が `true` で残存物の真偽値がすべて `false` か確認する。`scripts/log_sweep.py` の `signals.lifecycle` でも同じ内容を見られる。

## 9. 実装

- `src/situation_board/airgap_log.py`
  - `record_home(home, event, result, reason, details, duration_ms)` で `airgap-history.jsonl` と `airgap-latest.json` を更新する。
  - `record(config, ...)` は設定からホームを決めて `record_home` を呼ぶ。
  - `environment_for_home(home)` と `environment(config)` で OS、profile、runtime、`python_mode`、features を集める。`python_mode` は `runtime.json` の記録から読む。
  - `write_setup(home, payload)` と `read_setup(home)` で `airgap-setup.json` を扱う。
- `packaging/install.py` と `packaging/update.py`
  - `write_airgap_setup` と `write_airgap_update` で `airgap-setup.json` と `airgap.update` を書く。実パスを入れない。
- `src/situation_board/server.py`
  - 起動、メール取得、AI、設定保存、環境確認、終了の各点で `record` を呼ぶ。
- `packaging/launcher.py`
  - 画面を開いたときに `airgap.window` を書く。`mode`、`browser`、`browser_version`、`webview2_version`、`reused_process` を残す。
  - 終了時に `lifecycle-history.jsonl` へ `launcher_exit` を書き、`cleanup_ok` と残存物の真偽値を残す。
- `src/situation_board/logging_util.py`
  - `bundle_logs` に3ファイルを入れる。`README.txt` に説明を足す。
- テストは `tests/test_airgap_log.py`、`tests/test_package.py`、`tests/test_update.py`、`tests/test_server.py` に置く。
  - 3ファイルの形、イベント名、理由コード、`checks` の `null` と `false` の区別。
  - パス、URL、メールアドレス、件名、本文、API キーが入らないこと。
  - 書き込み失敗でも起動が続くこと。
  - バンドルに入ること。

この設計は ADR-0116 に記録する。
この実装で行った。
0.1.55 のログで、client-setup の起動、メール取得、AI、設定、画面、停止を確認した。
standalone の初回導入と、Edge が無い環境は未確認である。

## 操作の経過

通常の持ち帰り ZIP に activity.txt と activity.jsonl を含める。
[記録形式](log-schema.md) を参照する。
検証用の別プログラムやログの手動結合は必要ない。
