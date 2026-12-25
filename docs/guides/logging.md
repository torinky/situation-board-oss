---
status: active
type: guide
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# ログと持ち帰りバンドル

この文書は、ログの確認と持ち帰り zip の作り方を書く。
各ファイルの項目と形は [../reference/log-schema.md](../reference/log-schema.md) を正本とする。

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

## 3. 作り方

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

## 4. 保存場所と保持

- 既定は `app_data_dir()/logs`。
  - Windows: `%LOCALAPPDATA%\SituationBoard\data\logs`
  - Linux: `~/.local/share/situation-board/logs`
- `logging.dir` で変更できる。
- `app.log` は 1 MB でローテーションし、3 世代残す。
- `events.jsonl` と `run-history.jsonl` は 1 MB で 1 世代だけ退避する。
- `app.log` と履歴の保持期間は `logging.retention_days`（既定 30 日）を目安に手動で整理する。v0.1 は自動削除しない。
- バンドルは `logs/bundles/` に残る。共有後もローカルに残るため、機密扱いにする。

## 5. 何を見て判断するか

### 5.1 実装の妥当性

- `quality.act_ratio` と `counts.act`。0 のままなら、期限、重要、WAIT の候補が出ているかを見る。
- `doctor-latest.json` の `summary`、`checks`、`quick`、`skipped`。`quick=true` は4項目だけである。
- `last-run.json` の `stages`。読み込み、分類、要約、分割のどこが遅いか。
- `last-run.json` の `quality.unknown_rate`。分類できないものが多すぎないか。
- `last-run.json` の `ai.logical_calls`、`attempts`、`success`、`failure`、`truncated_retries`。
  `calls` と `success + failure` が合わないときは、`attempts` を見る。
- `last-run.json` の `ai.agreement_rate`。AI とルールがどの程度一致したか。
  ただし ACT 0 同士の一致は、行動できることを意味しない。
- `last-run.json` の `ai.fallback_reasons`。`reasoning_only`、`truncated`、`prompt_too_long`、`invalid_json`、`timeout`、HTTP エラーを分ける。
- `last-run.json` の `ai.context_window`、`ai.token_factor`、`ai.finish_reasons`。予算とモデルの相性を見る。
- `last-run.json` の `ai.continuations`。reasoning を assistant に入れて最終 JSON を求めた回数。
- `run-history.jsonl` の連続する失敗。単発か、環境の問題か。

### 5.2 今後の計画

- `usage.json` の `startup`、`refresh`、`doctor`、`open_mail`、`logs_bundle`。使われている機能。
- `usage.json` と `events.jsonl` の件数。ずれたら `usage_write_failed` を探す。
- `events.jsonl` の `lock_wait`。状態ロックとビルドロックの待ちが1秒以上なら残る。
- `events.jsonl` の `browser`。`fetch` と `Promise` の有無。古いブラウザで操作が止まったときの手掛かりになる。`reduced_motion` は OS のアニメーション効果が無効かどうかを示す。
- `events.jsonl` の `client_error`。画面の未捕捉例外。操作が無反応なときの手掛かりになる。
- `events.jsonl` の `open_event`。予定を開く操作の成否と理由コード。
- `events.jsonl` の `settings_apply`。設定の適用結果、分類が変わったか、要約の再作成、一致方式の件数。
- `events.jsonl` の `classify`。チームのメール数・表示名数、チームに分類した件数、分類元の件数、SMTP を解決できた送信者数。
- `events.jsonl` の `summary`。要約の様式、理由、AI の可否、フォールバックの理由。本文は出さない。
- `events.jsonl` の `search_filter`。パネルごとの表示件数と0件のパネル数。検索語は出さない。
- `events.jsonl` の `search_ime`。変換中に検索を止めたかと、止めた回数。
- `events.jsonl` の `update_check` と `update_apply`。画面から確認と実行が届いたか、拒否理由は何か。
- `events.jsonl` の `update_notice`。知らせを出した、後で、スキップ、開いた、開始したのどれか。
- `events.jsonl` の `settings_open`。初回起動でフォルダ設定が開いたか、利用者が開いたか。
- `outlook-diagnostics.jsonl` の `archive_collect`。保管の進み方、次に読む位置、フォルダ設定待ち。
- `outlook-diagnostics.jsonl` の `thread_decision` と `thread_decisions_summary`。分類の判断材料と件数。
- `outlook-diagnostics.jsonl` の `collect` の `audit`。フォルダごとの件数と `path_hash`。実パスは入らない。
  画面フッターの `LOCK 待ち` と `/api/refresh/status` の `locks` も見る。
- `run-history.jsonl` の `counts` と `quality` の推移。対象が増えているか、偏っているか。
- `ai.logical_calls` と `ai.cache_hits`。AI を毎回呼ぶ必要があるか。
- `features.ai_enabled`、`ai_used`、`ai_fallback`。有効と使用済みを分ける。
- `errors`。実装前に潰すべき失敗が残っていないか。

### 5.3 最初に見る順番

1. `doctor-latest.json` の `quick`。`true` なら「簡易」であり、COM、AI、MCP は未確認である。
2. `last-run.json` の `counts.act` と `quality.act_ratio`。0 なら候補が出ているかを見る。
3. `last-run.json` の `ai.logical_calls`、`attempts`、`finish_reasons`。切れと再試行を分ける。
4. `last-run.json` の `stages`。どの段階が遅いか。
5. `usage.json` と `events.jsonl` の差。操作回数が落ちていないか。
6. `app.log` の警告とエラーの件数。自由文の確認は端末内に限る。

## 6. プライバシー

- `logging_util._scrub` は `subject`、`body`、`excerpt`、`sender`、`to`、`cc`、`draft`、`evidence` などのキーを落とす。
- `logging_util._redact` は `%USERPROFILE%`、`%LOCALAPPDATA%`、`C:\Users\<name>` を置換する。
- エラーは例外クラス名や短いコードだけにし、メール内容を入れない。
- サーバのアクセスログはメソッド、パス、ステータスだけ。クエリ文字列は残さない。
- `ai-cache.json` は AI の応答を含むため、バンドルに入れない。
- `install-history.jsonl` は実パスとユーザー名を含みやすいため、バンドルに入れない。
- 持ち帰りは `logs/bundles/*.zip` だけを渡す。`logs/` を丸ごと共有しない。
- 終了時の後始末も含めて持ち帰るときは、アプリを閉じたあとに `verify.cmd` を実行して zip を作る。
- `error.txt` は利用者が確認用に置くもので、アプリのバンドル対象にしない。

## 7. 持ち帰り後の issue スイープ

持ち帰り zip を読むたびに、issue の要処置を洗い出す。

```bash
python3 scripts/log_sweep.py <持ち帰り.zip> --format json --out logs/sweep-YYYYMMDD.json
```

- 読むのは、`manifest.json`、`events.jsonl`、`airgap-*.json*`、`lifecycle-history.jsonl`、`outlook-diagnostics.jsonl`、`last-run.json`、`run-history.jsonl`、`doctor-latest.json` だけ。
- 出すのは、件数、真偽値、理由コード、版数、日付だけ。件名、本文、アドレス、URL、実パスは出さない。
- `signals.lifecycle` には、最後の `launcher_exit` の `cleanup_ok`、`child_exited`、`orphan_replaced`、残存物の真偽値と、`clean_runs`、`leftover_runs`、`stale_instance_runs` が出る。`candidates` に #153 の確認候補が入る。
- `candidates` は issue の候補であり、断定ではない。受け入れ条件を `gh issue view` で読み直す。
- issue の追加とクローズは `.claude/skills/log-issue-sweep/` の手順で行い、書き込みは `issue-sync` に従う。
- 閉じる前に証拠コメントを付け、利用者の同意を一度得る。テスト通過を実機確認と呼ばない。
- ダイジェストは `logs/` に置き、zip と一緒にコミットしない。issue には生の行を貼らない。

## 8. 限界と次の改善

- 分類の正解ラベルはまだ取っていない。`unknown_rate` と AI とルールの一致率まで。
- 画面のパネル単位の閲覧時間は取っていない。操作回数まで。
- 試用の感想はログではなく、別の短いフォームで集める。
- ラベル付き評価を始めるときは、`logs/labels.jsonl` に匿名 ID と正解だけを置き、件名と本文を入れない。
- ログの自動削除、暗号化、共有フォルダへの自動送信は v0.1 では行わない。

## 操作の結果を確認する

「設定」から「ログと環境」を開き、「持ち帰り用ログを開く」を選ぶ。
activity.txt は起動別の集計、activity.jsonl は操作の順序を示す。
実際に検索した回数と結果を再利用した回数を分けて読む。
異なる操作が重なる場合は、各処理の完了順に記録される。
