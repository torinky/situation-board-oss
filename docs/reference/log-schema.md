---
status: active
type: reference
owner: torinky
updated: 2026-11-26
applies_to: v0.1.45
supersedes: []
superseded_by: null
---

# ログファイルの仕様

## 1. 目的

ログは二つの目的で残す。

1. 実装の妥当性を確認する。COM、MCP、AI が使えたか、分類はどこで失敗したか、処理時間は足りているか。
2. 今後の計画に使う。どの機能が使われたか、AI とルールのどちらが使われたか、どの分類に偏りがあるか、どんな失敗が続いているか。

メールの件名、本文、宛先、下書き、`view.json`、`digests.json`、`mail-cache.json` の中身はログに残さない。
残すのは件数、分類、時間、状態、失敗理由である。

## 2. 最初の起動で起きること

`serve` または `demo` を起動すると、次を行う。

1. 表示データを作る。
2. 環境確認を実行する。
3. ログを `logs/` に書く。
4. 初回だけ、持ち帰り用の zip を作る。
5. 画面の上に「初回ログを作成しました」と zip のパスを出す。
6. コンソール付きで起動したときは、コンソールにも zip のパスと、持ち帰るファイル名を出す。

初回バンドルは `logs/bundles/situation-board-first-run-<日時>.zip` にできる。
画面の `ログ` ボタン、または `python -m situation_board logs --bundle` で、いつでも作り直せる。

## 3. 持ち帰るファイル

初回バンドルには次を入れる。

| ファイル | 何が分かるか | 妥当性 | 計画 |
|---|---|---|---|
| `last-run.json` | 直近の件数、分類、処理時間、AI の使用、失敗理由 | ○ | ○ |
| `run-history.jsonl` | 実行ごとの推移。分類の偏り、AI とルールの一致、失敗の継続 | ○ | ○ |
| `events.jsonl` | 起動、更新、環境確認、ログ作成、メールを開く操作 | ○ | ○ |
| `events.jsonl` の `lock_wait` | 状態ロックとビルドロックの待ち時間。1秒以上だけ残す | ○ | ○ |
| `events.jsonl` の `browser` | 画面を開いたブラウザの UA と、`fetch`、`Promise`、`URLSearchParams` の有無 | ○ | ○ |
| `events.jsonl` の `client_error` | 画面の未捕捉例外。メッセージ、発生元、行、列だけ | ○ | ○ |
| `events.jsonl` の `thread_effort` | 工数の修正。スレッド ID、型の ID、分、戻したかだけ | ○ | ○ |
| `events.jsonl` の `settings` | 設定画面の保存。分類の数、勤務時間の開始・終了、接続ポート、再起動が必要な変更か、工数モデルの数、自動整理の有効・間隔・件数・表示方法 | ○ | ○ |
| `events.jsonl` の `refresh_start` | 更新ジョブの開始。ジョブ ID、理由、利用者の操作か | ○ | ○ |
| `events.jsonl` の `refresh` | 更新ジョブの終了。ジョブ ID、理由、利用者の操作か、表示方法、所要時間、件数 | ○ | ○ |
| `doctor-latest.json` | COM、MCP、AI、共有フォルダ、権限の可否 | ○ | ○ |
| `usage.json` | 操作回数。試用の継続判断 |  | ○ |
| `app.log` | 警告とエラー。件名や本文は出ない | ○ | ○ |
| `outlook-diagnostics.jsonl` | Outlook の取得形式。ハッシュ、長さ、引用フラグ、件数だけ | ○ | ○ |
| `view-summary.json` | 表示データの件数とメタ情報だけ | ○ | ○ |
| `manifest.json` | 各ファイルの SHA-256 とサイズ | ○ |  |
| `README.txt` | このバンドルの説明と注意 |  |  |

`view.json`、`digests.json`、`mail-cache.json`、`site/config.json`、`ai-cache.json`、メールの実データは入れない。
`error.txt` は利用者が確認用に置くもので、アプリのバンドル対象にしない。
`install-history.jsonl` は入れない。実パスとユーザー名を含みやすいためである。
インストール記録の `selftest` には、`warnings`、`doctor_ok`、`build_ok`、`doctor_error_detail` を残す。
`doctor_error_detail` は例外の種類、メッセージ、ファイル名、行、関数だけを持ち、標準出力・標準エラーの中身は持たない。
`logs/` を丸ごと共有せず、`logs/bundles/*.zip` だけを渡す。

## 4. 何を見て判断するか

### 4.1 実装の妥当性

- `doctor-latest.json` の `summary` と `checks`。NO-GO が COM、MCP、AI のどこか。
- `last-run.json` の `stages`。読み込み、分類、要約、分割のどこが遅いか。
- `last-run.json` の `quality.unknown_rate`。分類できないものが多すぎないか。
- `last-run.json` の `ai.agreement_rate`。AI とルールがどの程度一致したか。
- `last-run.json` の `ai.fallback_reasons`。`reasoning_only`、`truncated`、`prompt_too_long`、`invalid_json`、`timeout`、HTTP エラーを分ける。
- `last-run.json` の `ai.context_window`、`ai.token_factor`、`ai.finish_reasons`。予算とモデルの相性を見る。
- `last-run.json` の `ai.continuations`。reasoning を assistant に入れて最終 JSON を求めた回数。
- `run-history.jsonl` の連続する失敗。単発か、環境の問題か。

### 4.2 今後の計画

- `usage.json` の `startup`、`refresh`、`doctor`、`open_mail`、`logs_bundle`、`effort`、`settings`。使われている機能。
- `run-history.jsonl` の `counts` と `quality` の推移。対象が増えているか、偏っているか。
- `ai.calls` と `ai.cache_hits`。AI を毎回呼ぶ必要があるか。
- `features`。チケット、予定、下書き、埋め込みのどれが有効か。
- `errors`。実装前に潰すべき失敗が残っていないか。

## 5. コマンドと画面

```bash
# 一覧
PYTHONPATH=src python3 -m situation_board logs

# バンドルを作る
PYTHONPATH=src python3 -m situation_board logs --bundle

# 環境確認（同時に doctor-latest.json を更新）
PYTHONPATH=src python3 -m situation_board doctor
```

画面右上の `ログ` は、バンドルを作ってパスを表示する。
`環境` は環境確認を実行し、`doctor-latest.json` を更新する。
初回バナーは、同じバンドルを閉じた後は `localStorage` で再表示しない。

## 6. 保存場所と保持

- 既定は `app_data_dir()/logs`。
  - Windows: `%LOCALAPPDATA%\SituationBoard\data\logs`
  - Linux: `~/.local/share/situation-board/logs`
- `logging.dir` で変更できる。
- `app.log` は 1 MB でローテーションし、3 世代残す。
- `events.jsonl` と `run-history.jsonl` は 1 MB で 1 世代だけ退避する。
- `app.log` と履歴の保持期間は `logging.retention_days`（既定 30 日）を目安に手動で整理する。v0.1 は自動削除しない。
- バンドルは `logs/bundles/` に残る。共有後もローカルに残るため、機密扱いにする。

## 7. プライバシー

- `logging_util._scrub` は `subject`、`body`、`excerpt`、`sender`、`to`、`cc`、`draft`、`evidence` などのキーを落とす。
- `api_key`、`embed_api_key`、`authorization` も落とす。API キーは `last-run.json` と `run-history.jsonl` に残さない。
- `logging_util._redact` は `%USERPROFILE%`、`%LOCALAPPDATA%`、`%APPDATA%`、`C:\Users\<name>` を置換する。
- `install-history.jsonl` はバンドルに入れない。共有するなら `_redact` を通す。
- エラーは例外クラス名や短いコードだけにし、メール内容を入れない。
- サーバのアクセスログはメソッド、パス、ステータスだけ。クエリ文字列は残さない。
- `ai-cache.json` は AI の応答を含むため、バンドルに入れない。
- `mail-cache.json` はメールの抜粋を含むため、バンドルに入れない。
- `split_chain` の入力と出力はログに残さない。残すのはタスク別の回数、成功、失敗理由だけである。
  入力には件名、宛先、添付、メールアドレスを含めない。
- `install-history.jsonl` に Windows のユーザー名を含む実パスを残さない。書く時点で伏せる。
  `error.txt` は利用者が確認用に置いたもので、アプリのログではない。

## 7.1 Outlook 診断ログ

`logs/outlook-diagnostics.jsonl` は、Outlook の取得形式を調べるための別ファイル。
メールの内容は残さず、次の形だけを1行1イベントで書く。

```json
{"ts":"...","event":"collect","message_count":15,"messages":[{"id":"<hash>","thread_id":"<hash>","subject_hash":"<hash>","subject_len":24,"sender_hash":"<hash>","sender_len":12,"to_count":2,"cc_count":0,"body_hash":"<hash>","body_len":1834,"line_count":42,"has_original_message":true,"has_from_header":true,"has_sent_header":false,"has_japanese_header":false,"has_on_wrote":false,"has_gt_quote":true,"has_signature":true,"has_forwarded":false,"body_format":1,"attachment_count":1,"has_entry_id":true,"has_store_id":true,"has_conversation_id":true,"has_internet_message_id":true,"folder":"inbox","from_me":false,"received_at":"..."}]}
```

- ハッシュはインストールごとの salt（`data/outlook-diagnostics.salt`）を使う。
- 件名、送信者、宛先、本文、添付名の生値は入れない。
- スレッド単位では、メッセージ数、話題数、`source_counts`、`has_quote`、`latest_unit`、`action_count` を書く。
- 予定を読んだときは `calendar` イベントに、`as_of`、`event_count`、`private_count`、
  `all_day_count`、`tentative_count`、`with_location_count` を書く。
  件名、場所、主催者、参加者は書かない。
- 取得に失敗したときは、`collect_error` と例外コードだけを書く。
  `com_timeout` のときは `timeout_seconds` と、ワーカーが残した `progress` の
  `last`（段階、フォルダ、走査件数、経過ミリ秒）を書く。件名と本文は書かない。
- メール取得が `nogo` の実行は、`last-run.json` の `status` を `warn` にし、
  `errors` に `{"stage":"mail","code":"..."}` を残す。`source` は `outlook` のままにする。
  取得できた前回のキャッシュを出した場合は `as_of` をその保存時刻にする。
- このファイルも持ち帰り zip に含める。salt と `site/config.json` は含めない。

## 8. 実装

- `src/situation_board/logging_util.py`
  - `RunRecorder`: 実行の開始、ステージ、件数、品質、AI、機能、エラーを `last-run.json` と `run-history.jsonl` に書く。
  - `EventLogger`: `events.jsonl` に操作を書く。内容キーは落とす。
  - `save_doctor`: `doctor-latest.json` と `doctor-history.jsonl` を書く。
  - `bundle_logs`: zip を作り、`manifest.json` と `README.txt` を入れる。
  - `complete_first_run`: `first-run.json` を作る。
- `src/situation_board/server.py`
  - 起動時に環境確認、初回バンドル、`first-run.json` を作る。
  - `/api/logs/bundle`、`/api/logs`、`/api/first-run` を提供する。
- `src/situation_board/__main__.py`
  - `logs`、`logs --bundle`、`doctor`、`build` を提供する。
- `src/situation_board/web/app.js`
  - `ログ` ボタン、初回バナー、パスのコピー。

## 9. テスト

`tests/test_logging.py` で次を確認する。

- `last-run.json` に件数と品質が入り、件名と本文が入らない。
- `events.jsonl` が内容キーを落とす。
- バンドルに必要なファイルが入り、`view.json` が入らない。
- `view-summary.json` に件名と本文が入らない。
- パスが `%USERPROFILE%` に置換される。
- 初回情報と一覧が動く。

## 10. 限界と次の改善

- 分類の正解ラベルはまだ取っていない。`unknown_rate` と AI とルールの一致率まで。
- ACT 0 は品質の失敗として扱う。`act_ratio` だけでは、行動できるか分からない。
- 画面のパネル単位の閲覧時間は取っていない。操作回数まで。
- 試用の感想はログではなく、別の短いフォームで集める。
- ラベル付き評価を始めるときは、`logs/labels.jsonl` に匿名 ID と正解だけを置き、件名と本文を入れない。
- ログの自動削除、暗号化、共有フォルダへの自動送信は v0.1 では行わない。

## 11. 既知のログ不足

0.1.4 までのログ形式で、まだ調べにくい点。

- AIの失敗がタスク別（classify/daily/weekly/split_action）に分かれていない。
  `fallback_reasons` は全体集計なので、どの処理で起きたか分からない。
- AI調整の `context_source`、`thinking_control`、`json_mode`、`probed_at`、
  `exact_tokenizer` が `last-run.json` にない。`ai-profile.json` を見ないと分からない。
- SPLITの各話題の `source`、`message_index`、`received_at`、送信者ハッシュ、
  抜粋長、引用フラグ、`kind`、`who_acts`、`is_latest` が診断にない。
- split候補の全スレッド数、複数メッセージ数、候補数、表示件数、落ちた理由がない。
- Outlook collect のフォルダ別件数、Class違いの除外数、要求件数、本文上限、
  `overlap_days`、取得期間がない。

次の追加候補:

- `last-run.json` の `ai.tasks` に、タスク別の calls/success/failure/
  fallback/finish/truncated/reasoning_only を出す。
- `last-run.json` の `ai.profile` に、AI調整で使った値の出所を出す。
- `outlook-diagnostics.jsonl` の thread イベントに、単位ごとのハッシュとメタデータを出す。
- collect イベントに、フォルダ別件数と除外数を出す。
- split イベントに、候補数と表示件数を出す。

これらは本文、件名、送受信者、EntryID/StoreID の生値を含めない。

## 12. 補足の項目

`last-run.json` と `run-history.jsonl` は次の項目を持つ。古いキーも残す。

```json
{
  "app_version": "<version>",
  "release": "<release-id>",
  "started_from": "launcher",
  "config_hash": "<hash>",
  "prompt_versions": {
    "classify": "classify-v6",
    "daily": "daily-v7",
    "weekly": "weekly-v8",
    "split": "split-v1",
    "split_action": "split-action-v1",
    "split_chain": "split-chain-v1"
  },
  "stages": {
    "load": 0,
    "thread": 0,
    "classify": 0,
    "digest": 0,
    "split": 0,
    "total": 0
  },
  "ai": {
    "logical_calls": 0,
    "attempts": 0,
    "success": 0,
    "failure": 0,
    "truncated": 0,
    "truncated_retries": 0,
    "max_tokens_sent": null,
    "prompt_tokens_est_max": null,
    "tasks": {
      "classify": {"logical_calls": 0, "attempts": 0, "success": 0, "failure": 0},
      "daily": {"logical_calls": 0, "attempts": 0, "success": 0, "failure": 0},
      "weekly": {"logical_calls": 0, "attempts": 0, "success": 0, "failure": 0},
      "split_action": {"logical_calls": 0, "attempts": 0, "success": 0, "failure": 0},
      "split_chain": {"logical_calls": 0, "attempts": 0, "success": 0, "failure": 0}
    }
  },
  "features": {
    "ai_enabled": true,
    "ai_used": false,
    "ai_fallback": true,
    "ai_classify_applied": 0,
    "ai_classify_cached": 0,
    "ai_classify_error": null
  }
}
```

- `calls` は互換のため残す。判断には `logical_calls` と `attempts` を使う。
- `truncated_retries` は、`finish_reason=length` で上限を増やして再試行した回数。
- `max_tokens_sent` は、その実行で送った出力上限の最大値。`prompt_tokens_est_max` は、
  送信前に見積もった入力トークンの最大値。どちらも予算の余りを見るために使う。
  値が無いときは `null` にする。
- `quality` に `act_zero` と `act_candidates` を足す。ACT 0 の候補が何件出たかを見る。
- `doctor-latest.json` に `quick` と `skipped` を足す。`skipped` は見なかったチェックの ID。
- `usage.json` の更新に失敗したら、`events.jsonl` に `usage_write_failed` を残す。
- `outlook-diagnostics.jsonl` の thread に、単位ごとの `source`、`action_needed`、`is_latest` を足す。
- `error.txt` はアプリのバンドル対象にしない。利用者が確認用に置く場合だけ、共有前に伏せる。
