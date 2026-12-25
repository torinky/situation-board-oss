@AGENTS.md

# Claude Code の入口

このプロジェクトの正本は `AGENTS.md` と `docs/`。衝突したらプロジェクト側を優先する。

## 変更後に必ず通す

開発の主環境は Windows ネイティブ。同じ検査を1回で通せる。

```bat
scripts\check.cmd
```

`check.cmd` は `.venv\Scripts\python.exe` があればそれを使い、なければ `python` を使う。
Linux と macOS では `scripts/check.sh` を実行する。
push 前は `scripts/check.sh --fast`、リリース前は `scripts/check.sh` を使う。

UI を変えたら `mock-review` スキルに従い、`mock/dist/situation-board-mock.html` を
320 / 390 / 985 / 1440 / 1920 の幅で確認する。
画面の文言を変えたら `python3 scripts/check_ui_text.py` を通し、`docs/reference/ui-text-guidelines.md` に従う。
初回は `python3 scripts/install_git_hooks.py` を実行し、コミット前と push 前の検査を有効にする。
配布前は `package.py` の事前検査で UI テキストを `--strict` で確認する。

配布パッケージは Windows のビルド機で `scripts\build.cmd` を引数なしで実行する。既定は client-setup と standalone の両方。片方だけ要るときは `-Profile` を付ける。
client-setup が既にある配布先には Python を置かない。詳細は `docs/reference/windows-dev.md`。

## プッシュと CI

- `git push` の前に、必ず利用者へ確認する。確認なしにプッシュしない。
- CI は、PR と main への push で Linux 3.12 の1ジョブだけを回す。5OS のマトリクスは、タグ付けと手動実行のときだけにする。
- issue のずれ照合は GitHub Actions に載せず、週1回 `python3 scripts/issue_drift.py --update-state` をローカルで回す。
- エアギャップ検証用のパッケージには、従来どおりバージョンを含める。タグと Public sync は別に確認する。
- 配布検証では毎回 Windows の `onprem-ai-client` を確認し、`docs/guides/release.md` の `--common-latest` に従う。共通キットはボードに同梱しない。

## 守ること

- 会社名、実パス、メール本文、件名、スクリーンショット、秘密を差分に入れない。
- 情報源は読み取り専用。送信、削除、移動、外部チケットの更新をしない。
- AI は分類、分割候補、要約、注釈、期限候補、下書きだけ。順位はコードが決める。
- 取得できない値は `—`、古い値は `as of`。推測で埋めない。

## スキル

`.claude/skills/` を使う。`retrospective` の実体は `.opencode/skills/retrospective` に置き、
`.claude/skills/retrospective` から symlink する。
持ち帰りログからの issue の追加とクローズは `.claude/skills/log-issue-sweep/` で候補を作り、
状態の判定と書き込みは `.claude/skills/issue-sync/` に従う。
Windows では symlink が実体化して解決できないことがある。その場合は `.opencode/skills/retrospective` を直接読む。
Windows とエアギャップの制約は `windows-airgap-dev` で模擬し、`windows-constraints-auditor` に監査させる。
issue と実装のずれは `issue-sync` で点検し、証拠のあるチェックボックスだけを更新する。`scripts/issue_audit.py` で作業漏れを検査する。進捗の正本は push 済みのブランチのコミットとし、手順は `docs/guides/issue-management.md` に従う。
外部スキルは `.agents/skills/` に置き、`skills-lock.json` で取得元と commit を固定する。

## AI ハーネス

構成、正本、MCP、プラグインの方針は `docs/reference/harness.md` に置く。
変更後は `scripts\check.cmd` を通す。単体で確かめるときは `python scripts/check_harness.py` を使う。
仕事の画面の比較は `docs/reference/harness.md` に従い、モックと本体を同じ操作で確かめる。
Claude Code の読み取り専用サブエージェントは `Read`、`Grep`、`Glob` だけを使う。
`Bash` はツール全体を許可するため、監査役には持たせない。差分は親セッションから渡す。
