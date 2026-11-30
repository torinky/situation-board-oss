---
name: harness-maintenance
description: AI ハーネスの設定、スキル、サブエージェント、MCP、プラグインを、変更時と月1回に見直す。権限の緩み、クライアント間のずれ、使っていない部品を減らす。
---

# AI ハーネスの保守

## いつ使う

- `opencode.json`、`.claude/settings.json`、`.mcp.json` を変えたとき。
- スキル、サブエージェント、コマンド、プラグインを足したとき。
- 月1回の見直し。
- CI や検査の失敗が、設定のずれを指したとき。

## 見る順

1. `docs/reference/harness.md` を読む。正本と同期の決まりを確認する。
2. `python scripts/check_harness.py` を実行する。機械で見つかるずれを先に消す。
3. 差分を読み、権限が広がっていないか確認する。
4. 使っていない部品を1つ探し、消すか残す理由を書く。

## 権限の確認

- `shell * ask` が、すべての shell 許可より前にあるか。
- `external_directory * ask` があるか。
- `site/`、`data/`、`logs/`、`backups/`、`releases/`、`update/`、`.git/` の読み取りと編集を拒否しているか。
- 読み取り専用エージェントに `Bash` がないか。
- MCP と Web 取得を、監査役に許可していないか。
- 許可を足したとき、そのコマンドで何ができるかを1文で説明できるか。

## クライアント間の同期

- MCP は `opencode.json` と `.mcp.json` の両方にある。名前、コマンド、URL を合わせる。
- Claude の `enabledMcpjsonServers` を合わせる。
- 4つのエージェントは両方に置く。説明文を合わせる。
- スキルの正本は `.claude/skills/`。外部スキルは `.agents/skills/` と `skills-lock.json`。
- 形式の違いは残してよい。OpenCode は `mode` と `steps`、Claude は `tools` と `maxTurns`。

## 見直しの表

| 部品 | 残す理由 | 最後に使った日 | 判断 |
|---|---|---|---|
| MCP |  |  | 残す / 止める / 消す |
| プラグイン |  |  | 残す / 止める / 消す |
| スキル |  |  | 残す / 統合 / 消す |
| エージェント |  |  | 残す / 統合 / 消す |

## 変更の閉じ方

1. `python scripts/check_harness.py` を通す。
2. `scripts\check.cmd` を通す。
3. `AGENTS.md`、`CLAUDE.md`、`docs/reference/harness.md` のどれを直したか記録する。
4. 設計判断なら ADR を足す。
5. 実データ、実パス、秘密を差分に入れない。

## 禁止

- 検査を通すために拒否規則を消さない。
- 使っていない MCP を、理由を書かずに残さない。
- 外部スキルの版を固定せずに取り込まない。
- クライアント間のずれを、片方だけ直して終わらせない。
- `skills-lock.json` のハッシュを、計算方法を確認せずに書き換えない。
