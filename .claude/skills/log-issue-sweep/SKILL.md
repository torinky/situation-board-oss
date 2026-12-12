---
name: log-issue-sweep
description: 持ち帰りログを読み、issue の要処置をスイープして、証拠のある追加・更新・クローズを行う。エアギャップ先からログを持ち帰ったとき、未確認の issue を整理するとき、リリース前の点検で使う。
---

# 持ち帰りログの issue スイープ

持ち帰り zip を、件数、真偽値、理由コード、版数だけのダイジェストにする。
その結果と issue の受け入れ条件を突き合わせ、追加、更新、クローズの候補を作る。
書き込みの手順と状態の判定は `.claude/skills/issue-sync/SKILL.md` に従う。

## 0. 正本

- ログの項目: `docs/reference/airgap-log.md` と `docs/reference/log-schema.md`
- issue の書き込み: `.claude/skills/issue-sync/SKILL.md`
- 抽出: `scripts/log_sweep.py`
- 実ログと zip はリポジトリの外に置く。コミットしない。

## 1. ダイジェストを作る

```bash
python3 scripts/log_sweep.py <持ち帰り.zip> --format json --out logs/sweep-YYYYMMDD.json
python3 scripts/log_sweep.py <持ち帰り.zip> --format markdown
```

`logs/` はコミットしない。
zip を展開する必要はない。スクリプトは決めたファイルだけを読み、実パス、件名、本文、アドレス、URL を出さない。
`notes` に `bad_lines`、`truncated`、`zip_open_failed` があれば、そのファイルは判断に使わない。

## 2. 信号を読む

| `signals` | 見る項目 | 分かること |
|---|---|---|
| `update` | `check`、`apply`、`notice`、`installer` | 画面から確認したか、開始できたか、インストーラの結果、戻せる版 |
| `settings` | `open_sources`、`first_run_opened`、`last_save`、`about_links` | 初回案内、フォルダ選択、公開情報のリンク |
| `archive` | `done_runs`、`last`、`waiting_runs` | 保管が完了したか、次にどこから読むか、設定待ちか |
| `mail` | `result`、`reason`、`collect`、`time_capped`、`cap_reasons` | 取得の成否、再開位置、時間切れ |
| `threads` | `hidden.reason_codes`、`reply_links`、`last_collect_error` | 非表示理由、返信ヘッダの突合、取得エラー |
| `runtime` | `app_version`、`startup`、`window`、`client_error_count`、`doctor` | 起動、画面、環境確認、未捕捉例外 |

## 3. issue の候補を確かめる

スクリプトの `candidates` は候補であり、断定ではない。
まず open の issue を取り直し、番号と受け入れ条件を読む。

```bash
gh issue list --state open --limit 200 --json number,title,labels,milestone,updatedAt
gh issue view <number> --json title,body,state,labels,milestone,comments
```

| 信号 | 候補 | 閉じる条件の例 |
|---|---|---|
| 画面から更新し、`installer.result=ok`、起動後の版が更新先 | `#120` | 更新の開始、再起動、版の確認がログで揃う |
| `update_notice` に操作がある | `#123` | 通知、後で、スキップ、開始が実機で記録される |
| `settings_open.source=first_run` と `folder_setup_done=true` | `#111` | 初回案内が出て、選択したフォルダが保存される |
| `archive.done_runs>0` | `#110` | 保管が1周し、再開位置が戻る |
| `mail.reason`、`collect.partial`、`time_capped` | `#109` | 取得の失敗理由と再開位置が記録される |
| `threads.hidden.reason_codes` | `#103` | 非表示の理由と新着の扱いが記録される |
| `threads.reply_links.links>0` | `#75` | 返信ヘッダの突合結果が記録される |
| `settings.about_links` | `#126` | リンクは動くが、見た目は別に確認する |

- 番号は今のリポジトリの候補である。issue の題名と受け入れ条件が変わっていたら、番号だけで閉じない。
- ログは「操作が届いた」「処理が終わった」を示す。見た目と使い勝手は示さない。
- 実機のログが無い項目は「未確認」のまま残す。テスト通過を実機確認と呼ばない。
- dummy データの実行、`source=dummy`、`force_dummy` は実機の証拠にしない。

## 4. 新しい issue を立てる

次の信号は、既存 issue を探してから、無ければ起票する。

- `installer.result=fail` が更新の不具合として再現する。
- `threads.last_collect_error` が同じ `code` で繰り返す。
- `runtime.client_error_count>0` が同じ操作で繰り返す。
- `doctor` の `nogo` が環境ではなく実装の失敗を示す。
- `mail.reason` が既存 issue の対象外の新しい理由コードである。

本文には次だけを書く。

- 版、日付、実行環境の種別（Windows、エアギャップなど）
- ログのファイル名と項目名（`events.jsonl` の `update_apply.error` など）
- 理由コード、件数、真偽値、所要時間
- 期待する動作と受け入れ条件
- 実データ、件名、本文、アドレス、ホスト名、URL、実パスは書かない

ラベルとマイルストーンは、近い issue に合わせる。
判断できなければ「未設定」と報告する。

## 5. 書き込みの前に確認する

次の表を作り、利用者に一度見せて、まとめて同意を得る。

| issue | 現在 | 証拠 | すること | 残り |
|---|---|---|---|---|

- 閉じる前に証拠コメントを付ける。チェックボックスは本文の最新を取り直して更新する。
- コメントの先頭に `<!-- log-sweep:YYYY-MM-DD -->` を置く。同じマーカーがあれば二重に書かない。
- コメントには、ログのファイルと項目、理由コード、件数、版、日付を書く。生の行を貼らない。
- 反映の直前に issue を再取得し、`updatedAt` が変わっていたら最新を読み直す。
- クローズは、受け入れ条件を満たすログがあり、矛盾するエラーが無く、利用者の同意があるときだけ行う。
- 迷う issue は閉じず、`verify` として残す理由をコメントに書く。

## 6. 報告する

| issue | 状態 | 根拠 | 残り |
|---|---|---|---|

- 閉じた issue、残した issue、新しく立てた issue を分ける。
- ログで確認できなかった項目を「未確認」として並べる。
- 使った zip の版と日付、ダイジェストのパスを書く。
- ダイジェストに実データが入っていないことを、`grep` ではなく出力の項目名で確認する。

## 7. 完了条件

- `scripts/log_sweep.py` の出力に、実パス、件名、本文、アドレス、URL が無い。
- 全候補について、issue の受け入れ条件と照らした判断がある。
- 閉じた issue に証拠コメントと更新済みチェックがある。
- 残した issue に、何が足りないかを書いた。
- 新規 issue に、ラベル、マイルストーン、受け入れ条件がある。
