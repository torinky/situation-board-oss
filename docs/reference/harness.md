---
status: active
type: reference
owner: torinky
updated: 2026-12-08
applies_to: v0.1.52
supersedes: []
superseded_by: null
---

# AI ハーネス

この文書は、SituationBoard で AI エージェントを動かすための構成と、変更時の確認をまとめる。
目的は、モデルを賢くすることではなく、同じ判断を再現できることと、危険な操作を機械的に止めることにある。

## 1. 構成

| 部品 | 場所 | 読み込み方 | 役割 |
|---|---|---|---|
| 常時指示 | `AGENTS.md` | 自動 | 全作業に必要な制約の入口 |
| Claude Code の入口 | `CLAUDE.md` | 自動 | `@AGENTS.md` と検査手順 |
| OpenCode 設定 | `.opencode/opencode.json` | 自動 | 権限、監視対象、MCP、プラグイン |
| Claude Code 設定 | `.claude/settings.json` | 自動 | 権限、MCP の有効化 |
| MCP | `opencode.json` と `.mcp.json` | 自動 | Playwright と Context7（開発機のみ） |
| スキル | `.claude/skills/*/SKILL.md` | 必要時 | 調査、検査、モック確認、振り返り、設計、UI テキスト、issue 同期、持ち帰りログのスイープの手順 |
| 外部スキル | `.agents/skills/` と `skills-lock.json` | 必要時 | 取得元と commit を固定したスキル |
| サブエージェント | `.claude/agents/` と `.opencode/agents/` | 明示 | 読み取り専用の監査 |
| コマンド | `.opencode/commands/*.md` | 明示 | 振り返り、ハーネス監査、issue 点検 |
| プラグイン | `@tarquinen/opencode-dcp@3.2.0` | 自動 | 文脈の圧縮 |

## 2. 正本と同期

- スキルの正本は `.claude/skills/` に置く。OpenCode は互換読み込みでこのディレクトリを読む。
- `retrospective` は `.opencode/skills/retrospective` に実体を置き、`.claude/skills/retrospective` から symlink する。
  Windows で symlink を解決できないときは、`.opencode/skills/retrospective` を直接読む。
- サブエージェントはクライアントごとに形式が違うため、`.claude/agents/` と `.opencode/agents/` の両方に置く。
  説明文と見出しは同じにし、同期は `scripts/check_harness.py` で確認する。
- MCP は `opencode.json` と `.mcp.json` の両方に必要である。
  サーバ名、起動コマンド、URL の一致を `check_harness.py` で確認する。
- 同じ規則を `AGENTS.md` とスキルへ二重に書かない。正本を1つ決め、他はリンクにする。
- issue と実装のずれは [issue の管理](../guides/issue-management.md) と `.claude/skills/issue-sync/` の手順で点検する。
  進捗の正本は、push 済みのブランチのコミットにする。
  持ち帰りログからの追加とクローズは `.claude/skills/log-issue-sweep/` で候補を作り、状態の判定と書き込みは `issue-sync` に従う。
  点検では全チェックボックスを見直し、証拠のある項目だけを付け、残す項目には理由をコメントに書く。
  機械検査は `scripts/issue_audit.py` で、`gh issue list` と `git log` を突き合わせる。
  既定の正本は `@{upstream}` で、未 push のコミットは証拠に数えない。
  `--require-pushed` と `--fail-on-unbacked-checks` は、push 後とリリース前に使う。
  `--require-review` は、全 open issue に点検コメントがあることを確かめる。
  コミットメッセージは `.githooks/commit-msg` と `scripts/check_commit_message.py` で検査する。
  `feat`、`fix`、`perf`、`refactor` には issue 番号を要求する。
  `.githooks/pre-push` は `scripts/check.sh --fast` を呼ぶ。
  `scripts/issue_drift.py` を週1回 `--update-state` で回し、5つのずれを見る。GitHub Actions には載せない。
  OpenCode の automation `issue-drift-weekly` は月曜 9:00 に動く。
  CI は、PR と main への push で Linux 3.12 の1ジョブだけを回す。
  5OS のマトリクスは、タグ付けと手動実行のときだけにする。
- UI テキストの規範は `docs/reference/ui-text-guidelines.md` に置く。
  `.claude/skills/ui-text-writing/` は書き方の手順だけを持ち、語の一覧を複製しない。
  `.claude/skills/mock-review/` はモックの確認順だけを持ち、画面固有の判断を複製しない。
  `feature-ux-review` と `python-change-loop` から呼ぶ。
  仕事のドロワーは `tests/test_web_task_parity.py` で同じ操作と投稿前後の結果を比べる。
  ボード本体は `tests/test_web_dashboard.py` でモックと本体を別々に描画する。
  操作列、予定と仕事の並び、開閉、移動、ページ送りの矢印の実際の向きを確認する。
  `check_harness.py` は必須操作の欠落や主操作の差を既知の差分に追加した場合も失敗する。
  機械検査は `scripts/check_ui_text.py` で、`scripts/check.sh`、`scripts/check.cmd`、CI から実行する。

## 3. 権限の既定

- 読み取りは `site/`、`data/`、`logs/`、`backups/`、`releases/`、`update/`、秘密、DB を拒否する。
- 編集は同じ領域と `.git/` を拒否する。
- シェルは `shell * ask` を先に置き、テスト、検査、git の読み取りだけを後から許可する。
- 作業ディレクトリの外は `external_directory * ask` にする。
- サブエージェントは編集、シェル、別のサブエージェント、MCP、Web 取得を拒否する。
- Claude Code の読み取り専用エージェントは `Read`、`Grep`、`Glob` だけを使う。
  `Bash` はツール全体を許可するため、読み取り専用の目的には使わない。
  差分は親セッションから渡す。
- `git push` は、利用者に確認して同意を得たときだけ行う。CI の予算を消費するため、作業中はローカルにコミットをまとめる。
  エアギャップ検証用のパッケージには、従来どおりバージョンを含める。タグ付けと Public sync は別に確認する。

## 4. MCP とプラグイン

- Playwright と Context7 は開発機だけで使う。配布先の実行時には使わない。
- MCP の起動コマンドとパッケージ版は固定する。`npx -y` のままだと版が動くため、`@playwright/mcp@0.0.83` のように版を書く。
- MCP の設定に秘密を書かない。認証が要る場合は環境変数か OAuth を使う。
- ネットワークのない環境では、MCP を無効にしてもアプリの検査が通ることを保つ。
- プラグインは版を固定する。更新は月1回の見直しで、変更点を読んでから行う。
- 使っていない MCP、スキル、プラグインは削除する。設定に残すだけにしない。

## 5. 変更の手順

1. `AGENTS.md` とこの文書のどちらが正本かを決める。
2. 設定、エージェント、スキル、MCP のどれを変えるかを1つに絞る。
3. クライアント間で同じ値が必要なら、両方のファイルを直す。
4. `python scripts/check_harness.py` を通す。
5. `scripts\check.cmd` を通す。
6. `git push` の前に、利用者へ確認する。CI の予算を使うため、作業中はローカルにコミットをまとめる。
7. 変更理由が設計判断なら `docs/design-decisions.md` に要旨を足す。手順だけならこの文書を直す。
8. 会社固有値、実パス、秘密が入っていないか差分を見る。

## 6. 検査

```bash
python scripts/check_harness.py
```

検査する内容は次のとおり。

- `opencode.json` と `.mcp.json` の MCP 名、起動コマンド、URL が一致する。
- Claude の `enabledMcpjsonServers` が MCP と一致する。
- 4つのサブエージェントが両方にあり、説明文が一致する。
- Claude の読み取り専用エージェントに `Bash` がない。
- OpenCode のエージェントが `mode: subagent` と `steps` を持ち、編集とシェルを全体拒否する。
- スキルの `name` と `description` があり、ディレクトリ名と一致する。
- 外部スキルの固定情報がある。
- シェルの全体確認、外部ディレクトリの確認、監視対象の除外がある。

振り返りの様式は `scripts/check_retrospective.py --latest` で検査する。
見出し、5問の回答、AI エージェントの摩擦、学びの行き先、行動の上限と期限、README の記録を見る。
`scripts/check.sh`、`scripts\check.cmd`、CI でも同じ検査を実行する。

### 6.1 振り返りが次回のセッションで動く条件

`AGENTS.md` は毎回読み込まれ、節目で `retrospective` スキルを実行するよう求める。
`/retrospective` コマンドとスキルの `description` も入口になる。
ただし、これらはモデルの判断に依存する。実行しなくても止まる仕組みではない。

`check_retrospective.py --latest` は、最新の振り返りが様式を満たすかを検査する。
新しい振り返りを書いたことまでは強制しない。
そのため、次のセッションが振り返りを飛ばしても、古いファイルが様式を満たしていれば通る。

パッケージ作成の前には、`scripts/package.py` が `check_retrospective.py --latest --require-covers` を実行する。
最新の振り返りの `covers_commit` が現在の HEAD を覆っていないとき、または未コミットのコード変更があるときは止まる。
これでリリース前の振り返りは機械的に強制される。
セッション終了時に知らせるフックは、まだ実装していない。

## 7. 未確認

- Claude Code の `tools` はコマンド単位の許可を持たない。
  そのため、読み取り専用エージェントから `Bash` を外す判断にした。
- OpenCode の MCP ツール拒否は `playwright_*` のようなワイルドカードで書いている。
  クライアントの版によって解釈が変わる可能性がある。実際の拒否は起動後に確認する。

`skills-lock.json` の `computedHash` は v2 の規格で計算する。
フォルダ内のファイルをパス順に並べ、`path`、NUL、長さ、NUL、内容を SHA-256 へ流す。
改行は LF にそろえる。
`scripts/check_harness.py` が導入済みフォルダから再計算し、固定値と照合する。

## 8. 参考

- OpenCode 設定: https://opencode.ai/docs/config
- OpenCode 権限: https://opencode.ai/docs/permissions
- OpenCode エージェント: https://opencode.ai/docs/agents
- OpenCode スキル: https://opencode.ai/docs/skills
- OpenCode MCP: https://opencode.ai/docs/mcp-servers
- Claude Code サブエージェント: https://code.claude.com/docs/en/sub-agents
- skills-lock.json の v2 ハッシュ: https://github.com/vercel-labs/skills
- Anthropic の複数エージェント設計: https://www.anthropic.com/engineering/multi-agent-research-system

