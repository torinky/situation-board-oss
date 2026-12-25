---
status: active
type: guide
owner: torinky
updated: 2026-12-22
applies_to: next
supersedes: []
superseded_by: null
---
# issue の管理と進捗の同期

## 1. 目的

issue を作業の契約にし、push 済みのコミットと機械検査で進捗を同期する。
作業ツリーやローカルのコミットだけを見て「済み」と判断しない。
この文書は、issue の作り方、状態、コミット、証拠、検査の正本にする。

## 2. 原則

- 1つの issue は1つの成果にする。複数の成果を1つに詰めない。
- 作業を始める前に、コミットの参照先となる issue を決める。
- 題名は動詞で終える。「〜を実装する」「〜を直す」「〜を確認する」の形にする。
- 本文は契約にする。背景、期待する結果、受け入れ条件、非目標、参照を書く。
- 受け入れ条件はチェックボックスにし、証拠で埋める。
- 決定は ADR に、比較と設計は設計文書に置く。issue はそれらへのリンクを持つ。
- ラベルは、種類、領域、状態の3軸に分ける。
- マイルストーンはリリースの単位にする。作業のまとまりごとに増やさない。
- 完了は、受け入れ条件を満たしたときだけにする。コミットの数では決めない。

## 3. ラベルと状態

| 軸 | ラベル | 意味 |
|---|---|---|
| 種類 | `enhancement`、`bug`、`documentation`、`question` | 変更の種類 |
| 領域 | `area:ui`、`area:data`、`area:redmine`、`area:gitlab`、`area:search`、`area:windows`、`area:security`、`area:docs`、`area:ci` など | 触る場所 |
| 状態 | `needs-triage` | 受け入れ条件と領域をこれから決める |
| 状態 | `status:in-progress` | 実装中。1人1件を目安にする |
| 状態 | `status:blocked` | 待ちがある。待ち先を本文かコメントに書く |

状態ラベルは排他にする。
`needs-triage` を外してから `status:in-progress` を付ける。
完了したら状態ラベルを外して close する。

## 4. 進捗の正本

進捗の正本は、push 済みのブランチのコミットにする。
作業ツリー、`HEAD`、未 push のコミットは正本にしない。

- 既定の正本は `@{upstream}` にする。
- 上流が無いときは、push するか `--ref` で正本を明示する。
- 未 push のコミットは、issue を参照していても進捗の証拠に数えない。
- `git status -sb` の ahead が 0 でないときは、進捗を確定しない。
- 確認だけに `--local` を使う。`--local` の結果を issue に書かない。

`scripts/issue_audit.py` は、正本の ref、未 push の数、遅れの数を先頭に出す。
`checked_without_commits` は、チェック済みなのに正本にコミットがない issue を出す。
`unpushed_with_refs` は、未 push の参照コミットを出す。

## 5. コミット

コミットは Conventional Commit の形にし、issue 番号を付ける。

```
feat(ui): 個人タスクを今日の3手に出す (#129)
fix(server): 取得失敗時に前回の写しを返す (#130)
docs(ticket): 連携の計画を追加する (#128)
```

- `feat`、`fix`、`perf`、`refactor` は、subject の `#123`、または body の `Refs #123`、`Closes #123`、`Fixes #123` を必要とする。
- `docs`、`chore`、`test`、`ci`、`build`、`style`、型なしは issue 番号を必須にしない。必要なら付ける。
- Merge、Revert、`fixup!`、`squash!`、`amend!` は検査しない。
- `.githooks/commit-msg` が `scripts/check_commit_message.py` を呼ぶ。
- `.githooks/pre-push` が `scripts/check.sh --fast` を呼ぶ。
- 初回だけ `python3 scripts/install_git_hooks.py` を実行する。pre-commit、commit-msg、pre-push の3つが有効になる。

## 6. 証拠コメント

issue を点検したら、結果をコメントに残す。
コメントには `<!-- issue-sync:YYYY-MM-DD -->` を付ける。同じ日のマーカーがあれば、二重に書かない。

証拠に書くもの:

- 正本の ref と、対象のコミットの短いハッシュ
- 実行したテストと検査の名前、結果
- 受け入れ条件のうち、満たしたものと残るもの
- 実機で未確認のことがあれば、その内容
- 次にすること

証拠に書かないもの:

- メールの件名、本文、宛先
- 会社名、ホスト名、URL、テナント ID、実パス
- API キー、トークン、証明書
- 生の EntryID、StoreID

## 7. 機械検査

| 目的 | コマンド | 使うとき |
|---|---|---|
| ローカルの全検査 | `scripts/check.sh` | コミット前、リリース前 |
| push 前の快速検査 | `scripts/check.sh --fast` | pre-push |
| issue の作業漏れ | `python3 scripts/issue_audit.py --strict` | 作業の区切りごと |
| 未 push を失敗にする | `python3 scripts/issue_audit.py --strict --require-pushed` | push 後、リリース前 |
| 証拠のないチェックを失敗にする | `python3 scripts/issue_audit.py --strict --fail-on-unbacked-checks` | リリース前 |
| 参照のない feat/fix を失敗にする | `python3 scripts/issue_audit.py --strict --fail-on-commits --days 7` | 直近の作業の点検 |
| 点検コメントの期限 | `python3 scripts/issue_audit.py --strict --require-review` | リリース前 |
| コミットメッセージ | `python3 scripts/check_commit_message.py <file>` | commit-msg フック |
| 週次のずれ照合 | `python3 scripts/issue_drift.py --update-state` | 週1回 |

GitHub Actions は、PR と main への push で Linux 3.12 の1ジョブだけを回す。
5OS のマトリクスは、タグ付けと手動実行のときだけにする。
issue のずれ照合は GitHub Actions に載せない。課金の上限で止まるため、手元の週次で回す。

### 7.1 ローカルの検査

`scripts/check.sh` は、CI と同じ検査を手元で回す。

- 全検査は、Lint、unittest、mock、UI テキスト、UI 状態、mock のビルド、docs、リリースノート、振り返り、ハーネス、Windows 制約、issue 監査を含む。
- `--fast` は、Lint、unittest、docs、ハーネス、Windows 制約、issue 監査だけを回す。
- `pre-push` は `--fast` を呼ぶ。重い検査は、コミット前とリリース前に手で回す。
- Windows は `scripts\check.cmd` を使う。
- `ruff` が無いときは、警告を出して Lint を飛ばす。
- `gh` が無い、または認証されていないときは、issue 監査を飛ばす。
- upstream が無い、または未 push のコミットがあるときは、`--local` で監査し、push 後に `--require-pushed` で再確認する。

### 7.2 週次のずれ照合

`python3 scripts/issue_drift.py --update-state` を週に1回動かす。
前回の時刻は `.git/issue-drift.last` に残る。間隔を空けても、前回からの差分を拾う。

出すずれは5つ。

- 番号の無い `feat`、`fix`、`perf`、`refactor`。
- コミットのあとに本文が更新されていない issue。
- 計画書、ADR、リファレンスが変わったのに本文が更新されていない issue。
- チェックがすべて付いているのに open の issue。
- `status:in-progress` のまま30日以上動いていない issue。

終了コードは、0 がずれなし、1 がずれあり、2 が集められない。
本文の書き換え、close、起票は人が決める。機械は判定だけを行う。

定期実行は、OpenCode の automation `issue-drift-weekly` を月曜 9:00 に置く。
OpenCode を使わない環境では、Windows のタスクスケジューラか launchd に同じコマンドを登録する。

## 8. 点検の手順

1. 作業ブランチを push する。ahead が 0 であることを確認する。
2. `scripts/check.sh --fast` を実行する。重い検査はリリース前に `scripts/check.sh` で回す。
3. `python3 scripts/issue_audit.py --strict` を実行する。
4. 対象の issue を1件だけ選ぶ。同時に複数を書き換えない。
5. 受け入れ条件、コード、テスト、正本のコミットを突き合わせる。
6. 状態を、未着手、実装中、実装済み・実機未確認、完了、保留のどれかにする。
7. 証拠があるチェックボックスだけを埋める。
8. 状態ラベルを更新する。実装中なら `status:in-progress`、待ちなら `status:blocked`。
9. 証拠コメントを書く。マーカーを付ける。
10. 完了なら close する。残る条件があれば close しない。
11. 最後にもう一度 `python3 scripts/issue_audit.py --strict` を通す。

週に1回は `python3 scripts/issue_drift.py --update-state` を実行し、5つのずれを確認する。
`issue-check` コマンドは、この手順を1件ずつ実行する。

## 9. やらないこと

- docs に issue の一覧、進捗、チェックリストを置かない。
- 証拠のないチェックボックスを埋めない。
- ローカルのコミットだけを根拠に「済み」と書かない。
- 受け入れ条件を満たす前に close しない。
- 1回の点検で複数の issue を書き換えない。
- 件名、本文、宛先、実パス、秘密を issue とコメントに写さない。
- issue のずれ照合を GitHub Actions に載せない。
- 5OS のマトリクスを PR ごとに回さない。

## 10. 関連

- [issue-sync](../../.claude/skills/issue-sync/SKILL.md)
- [log-issue-sweep](../../.claude/skills/log-issue-sweep/SKILL.md)
- [AI ハーネス](../reference/harness.md)
- [開発環境](dev-environment.md)
- [サブエージェント](../reference/subagents.md)
