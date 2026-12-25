---
status: active
type: reference
owner: torinky
updated: 2026-12-25
applies_to: v0.1.93
supersedes: []
superseded_by: null
---

# SituationBoard ドキュメント

この文書は docs の入口である。
仕様、操作、ユーザー向け説明の最新断面を置く。
英語の概要は [README.en.md](../README.en.md) にある。
設計判断の要旨は [design-decisions.md](design-decisions.md) にまとめる。
個別の決定経緯、計画、振り返り、調査の履歴は非公開で管理する。

## 1. 読者別の読み順

### 1.1 新しく参加した人

1. ルートの [README.md](../README.md)
2. [guides/getting-started.md](guides/getting-started.md)
3. [overview.md](overview.md)
4. [architecture.md](architecture.md)

### 1.2 運用担当

1. [guides/airgap-deploy.md](guides/airgap-deploy.md)
2. [guides/release.md](guides/release.md)
3. [guides/release-publish.md](guides/release-publish.md)
4. [guides/logging.md](guides/logging.md)
5. [guides/troubleshooting.md](guides/troubleshooting.md)

### 1.3 開発者

1. [architecture.md](architecture.md)
2. [design-decisions.md](design-decisions.md)
3. [reference/data-model.md](reference/data-model.md)
4. [workflow.md](workflow.md)
5. [reference/view-schema.md](reference/view-schema.md)
6. [reference/subagents.md](reference/subagents.md)
7. [guides/dev-environment.md](guides/dev-environment.md)
8. [guides/issue-management.md](guides/issue-management.md)

## 2. 現在の設計

| 文書 | 内容 |
|---|---|
| [overview.md](overview.md) | 何を、誰のために、なぜ作るか。不変条件と非目標 |
| [design-decisions.md](design-decisions.md) | 設計判断の要旨。個別の経緯は非公開 |
| [reference/personas.md](reference/personas.md) | PM、担当者、チームリーダーのペルソナと利用シナリオ |
| [reference/dashboard-persona.md](reference/dashboard-persona.md) | ボードを主に見る人の利用シナリオ |
| [architecture.md](architecture.md) | v0.1 の構成、プロセス、データの流れ |
| [workflow.md](workflow.md) | メールから外部チケット、追跡、予定への流れ |

## 3. リファレンス

| 文書 | 内容 |
|---|---|
| [reference/constraints.md](reference/constraints.md) | エアギャップ先の制約と確認事項 |
| [reference/data-model.md](reference/data-model.md) | SQLite の長期モデル、取得元、保持期間、移行 |
| [reference/data-model/ai-and-work.md](reference/data-model/ai-and-work.md) | AI、要約、作業単位、下書き、予定のテーブル |
| [reference/view-schema.md](reference/view-schema.md) | 画面が読む `view.json` の契約 |
| [reference/view-schema/panels.md](reference/view-schema/panels.md) | カードと分割候補の画面での扱い |
| [reference/view-schema/schedule.md](reference/view-schema/schedule.md) | 予定と空き時間の契約と表示 |
| [reference/view-schema/meta.md](reference/view-schema/meta.md) | `meta`、画面への渡し方、fixture |
| [reference/ui-text-guidelines.md](reference/ui-text-guidelines.md) | 日本語の UI テキスト、ボタン、エラー、用語、機械検査の規則 |
| [reference/ui-design-system.md](reference/ui-design-system.md) | 色、文字、余白、レイアウト幅のトークン、部品、アイコンの対応 |
| [reference/ui-layout-patterns.md](reference/ui-layout-patterns.md) | 幅の決め方、カードのまとめ方、パネルの畳み方、広い画面の骨格、過去の修正から決めた基準 |
| [reference/ui-forms.md](reference/ui-forms.md) | 入力欄の幅、単位、ラベル、エラー、検索の基準 |
| [reference/ui-feedback.md](reference/ui-feedback.md) | 検索、Toast、Alert、Modal の基準 |
| [reference/search-query.md](reference/search-query.md) | 検索語の文法 |
| [reference/ui-icons.md](reference/ui-icons.md) | 24×24 のアイコン一覧、用途、カテゴリとの対応 |
| [reference/config.md](reference/config.md) | 設定キーの一覧 |
| [reference/cli.md](reference/cli.md) | コマンドと引数 |
| [reference/log-schema.md](reference/log-schema.md) | ログファイルの項目と形 |
| [reference/airgap-log.md](reference/airgap-log.md) | エアギャップ先の検証ログ、イベント、理由コード |
| [reference/implementation.md](reference/implementation.md) | v0.1 の実装済み範囲と内部構成 |
| [reference/app-lifecycle.md](reference/app-lifecycle.md) | 起動、二重起動、終了、更新、失敗時の仕様 |
| [reference/app-icon.md](reference/app-icon.md) | アプリアイコンの形、色、ファイル、作り直し、確認 |
| [reference/subagents.md](reference/subagents.md) | サブエージェントへの委任の条件、権限、検証 |
| [reference/harness.md](reference/harness.md) | AI ハーネスの構成、正本、権限、MCP、プラグイン、検査 |
| [reference/windows-dev.md](reference/windows-dev.md) | Windows でだけ起きる問題と、macOS から確認する方法 |
| [reference/assurance.md](reference/assurance.md) | ライセンス、依存、脆弱性、秘密の確認場所 |
| [reference/sources/email.md](reference/sources/email.md) | メールの取得、同一性、スレッド、COM |
| [reference/sources/redmine-gitlab.md](reference/sources/redmine-gitlab.md) | Redmine / GitLab の読み取り仕様 |
| [reference/sources/calendar.md](reference/sources/calendar.md) | 予定の取得と非公開の扱い |
| [reference/ai.md](reference/ai.md) | 分類、分割、要約の入口 |
| [reference/ai/summaries.md](reference/ai/summaries.md) | 日次・週次要約の内容と出力 |
| [reference/ai/runtime.md](reference/ai/runtime.md) | プロンプト、ペルソナ、モデル、コンテキスト予算 |
| [reference/ai/rules-v1.md](reference/ai/rules-v1.md) | 決定的な分類ルール |
| [reference/ai/prompt-daily-v1.md](reference/ai/prompt-daily-v1.md) | 1日要約プロンプトの設計メモ |
| [reference/ai/prompt-split-v1.md](reference/ai/prompt-split-v1.md) | 分割候補プロンプトの設計メモ |

## 4. ガイド

| 文書 | 内容 |
|---|---|
| [guides/trial-setup.md](guides/trial-setup.md) | 試行ユーザー向けのセットアップ、ペルソナ別の設定 |
| [guides/dev-environment.md](guides/dev-environment.md) | 開発の主環境、初回セットアップ、日常の検査 |
| [guides/issue-management.md](guides/issue-management.md) | issue の作り方、push 済みのコミットを正本にする進捗の同期、機械検査 |
| [guides/features.md](guides/features.md) | できることの簡単な紹介 |
| [guides/getting-started.md](guides/getting-started.md) | 起動、設定、画面の見方 |
| [guides/airgap-deploy.md](guides/airgap-deploy.md) | エアギャップ先への持ち込み、導入、受入、更新、戻す |
| [guides/airgap-defect-check.md](guides/airgap-defect-check.md) | 0.1.57 のスプラッシュ、アイコン、回答候補、非表示の確認と持ち帰り |
| [guides/release.md](guides/release.md) | 配布 zip の構成、manifest、作成、検査 |
| [guides/release-publish.md](guides/release-publish.md) | バージョンタグ、公開同期、下書き Release |
| [guides/ai-setup.md](guides/ai-setup.md) | AI の設定と有効化 |
| [guides/prompt-tuning.md](guides/prompt-tuning.md) | 基本プロンプト、ペルソナ、追加指示によるプロンプトの調整 |
| [guides/calendar-setup.md](guides/calendar-setup.md) | 予定表の有効化とログでの確認 |
| [guides/airgap-verification.md](guides/airgap-verification.md) | 期限の競合、検索と連携の確認手順 |
| [guides/logging.md](guides/logging.md) | ログの確認と持ち帰り zip |
| [guides/troubleshooting.md](guides/troubleshooting.md) | 導入、取得、AI、更新の切り分け |

## 5. リリースノート

| 文書 | 内容 |
|---|---|
| [releases/v0.1.93.md](releases/v0.1.93.md) | 0.1.93 の仕事一覧とチケット連携、期限とフラグの反映、画面・検索・分類の改善 |
| [releases/v0.1.78.md](releases/v0.1.78.md) | 0.1.78 の変更、添付、導入手順 |
| [releases/v0.1.72.md](releases/v0.1.72.md) | 0.1.72 の変更、添付、導入手順 |
| [releases/v0.1.54.md](releases/v0.1.54.md) | 0.1.54 の変更、添付、導入手順 |

## 6. AI ハーネス

コードを同じルールで拡張できるよう、AI ハーネスも公開する。
Windows とエアギャップの制約は `windows-airgap-dev` スキルと `windows-constraints-auditor` で模擬する。

| ファイル | 内容 |
|---|---|
| [AGENTS.md](../AGENTS.md) | 作業の原則、守ること、検査の順序 |
| [CLAUDE.md](../CLAUDE.md) | Claude Code の入口 |
| `.claude/` | Claude Code の設定、スキル、サブエージェント |
| `.opencode/` | OpenCode の設定、コマンド、スキル、サブエージェント |
| `.agents/` | 外部スキル（取得元と commit は `skills-lock.json` で固定） |
| [.mcp.json](../.mcp.json) | MCP サーバの設定 |

## 7. 公開範囲

公開するもの:

- `docs/reference/`、`docs/guides/`、`docs/releases/` の最新断面。
- `docs/overview.md`、`docs/architecture.md`、`docs/workflow.md`、`docs/design-decisions.md`。
- `src/`、`tests/`、`fixtures/`、`mock/`、`packaging/`、`scripts/`、`config/`。
- `AGENTS.md`、`CLAUDE.md`、`.claude/`、`.opencode/`、`.agents/`、`skills-lock.json`、`.mcp.json`。

公開しないもの:

- 個別の ADR と決定経緯。
- 計画、振り返り、調査、アーカイブ。
- 社内の公開前チェック手順、所有権の整理、公開スコープの検査設定。
- `site/`、`data/`、`logs/`、生成物、キャッシュ、秘密。

迷ったら、公開する文書には最新の仕様と操作だけを書き、決定の経緯は書かない。
