# SituationBoard

[English](README.en.md) | 日本語

[![CI](https://github.com/torinky/situation-board-oss/actions/workflows/ci.yml/badge.svg)](https://github.com/torinky/situation-board-oss/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.securityscorecards.dev/projects/github.com/torinky/situation-board-oss/badge)](https://securityscorecards.dev/viewer/?uri=github.com/torinky/situation-board-oss)

品質と安全性の確認は [docs/reference/assurance.md](docs/reference/assurance.md) にまとめている。

エアギャップ先の Windows クライアントで動く、個人用の状況把握ダッシュボード。
Outlook のメールと予定、Redmine と GitLab の課題をまとめて確認する。チケット連携を使わずに個人タスクも管理できる。
チケットの正本は外部システムに置き、SituationBoard は個人の入口と作業台に徹する。

- [0.1.93 の変更点と導入手順](docs/releases/v0.1.93.md)。更新後に画面が戻らない端末では、ボードを閉じ、新版 ZIP の `setup.cmd` を一度実行する。
- 主対象: エアギャップ先の Windows クライアント（標準ユーザー、Office Classic、Copilot なし）
- 主な利用者: 技術部門のプロジェクトマネージャ。複数案件を朝5分で見る個人（P1）。試行段階では P1〜P3 を対象にする
- 非目標: 汎用 AI エージェント、チャット UI、ローカルチケット番号、常駐サービス

## モック

[![メールの仕分けから新しいチケットを追加する画面](assets/mock/ticket-integration.png)](https://torinky.github.io/situation-board-oss/mock/index.html)

[モックを開く](https://torinky.github.io/situation-board-oss/mock/index.html)と、匿名のサンプルデータで、メールの仕分けから Redmine / GitLab の新しいチケットの追加画面を開く流れを確認できる。

## 実装状況

| 区分 | 内容 |
|---|---|
| 実装済み | 匿名 fixture、Outlook COM の別プロセス取得、3分類、日次・週次要約、分割候補、全文検索と並べ替え、予定の空きと工数の比較、1画面、設定、取得するフォルダの選択、表示窓の外の検索用保管、ログ、起動トークン、CI（Linux / macOS / Windows）、公開スコープの検査、配布と手動更新 |
| 仕事と連携 | Outlook To Do の表示、期限フラグの同期、Redmine・GitLab の複数プロジェクト、回答のコメント追記、画面からの更新 |
| 設計のみ | SQLite を正本にする移行、意味検索 |
| 未確認 | Windows 実機の COM 本文と Object Model Guard の挙動、実機の AI モデルでの JSON の安定性、実 MCP サーバ、共有フォルダ、全フォルダ保管の完了時間、フォルダ数が多い環境の一覧読み込み |

実装済みの操作は開発環境で検査している。現地の確認には[検証手順](docs/guides/airgap-verification.md)を使う。
Windows 実機でしか確かめられない項目は「未確認」に置く。

## なぜ作るか

エアギャップ先の Office には Copilot がない。
メール、Redmine、GitLab が別々の画面に散り、前回から何が変わったかを自分で突き合わせるしかない。
SituationBoard は、その突き合わせと仕分けを AI で肩代わりする。

MVP では、仕事の流れ全体を作らない。
メールと予定表を読み、次を1枚の画面で見せる。

1. メールの3分類と、相手の種別。上部の相手別の棒から絞り込み
2. 今日の3手、案件の束、週報の3行。AI が止まってもルールで出す
3. 各メールのカードから完了、パートナー、スパムを指定する。押した場で画面が変わる
4. カードは最新の向きを `TO` / `FROM` で示し、案件名は詳細にだけ出す
5. 完了はメール単位。同じ案件の他のメールは残す
6. 完了案件とスパムは関連スレッドごと非表示にし、折り畳みトレイから戻す
7. スパムは AI、分割、件数、要約のすべての材料から外す
8. スパムにした送信者は学習し、新着スパムの件数と戻す入口を出す
9. 個別の送信者をパートナーとして指定する。初期設定では複数社を登録できる
10. 1日要約と、その7日分をまとめた1週間要約。AI 要約は表示範囲を変えても残す
11. 30日分のメールキャッシュ
12. チェーンメールの分割候補。要処置を文章で出し、話題と抜粋は折り畳む
13. 分割候補のスレッドを丸ごと完了にする
14. 情報源、AI整理の進捗、環境の状態
15. メール、要約、分割候補、予定、完了・非表示を横断する検索。関連度・新しい順・期限順で並べ替える

実装は、匿名のモックアップと、開発ゼロの試行を経て進めた。

AI が自分の仕事をどう見るかを先に見せ、そこからチケット連携、返信下書き、追跡へ進む。
予定との対比は、空き時間と作業時間の見積りまで実装した。

## 起動

Linux の開発環境では、匿名データで動く。

```bash
PYTHONPATH=src python3 -m situation_board doctor
PYTHONPATH=src python3 -m situation_board serve --no-browser
PYTHONPATH=src python3 -m situation_board logs --bundle
```

配布 zip は2種類ある。Python 同梱の standalone と、共有の Python を使う client-setup 版である。
ビルドはエアギャップ外の Windows マシンで行い、完成した zip だけを持ち込む。
どちらも、展開先の `setup.cmd` から導入する。管理者権限は要らない。

Windows のビルド機では `scripts\build.cmd` を使う。
引数なしで client-setup と standalone の両方を作り、runtime の Python は `EDGEAI_HOME`、`%LOCALAPPDATA%\EdgeAI`、ビルド機の Python の順に探す。
ビルド機の Python を使うときは、`build\runtime-src` に複製した領域にだけ pywin32 を入れる。
片方だけ要るときは `-Profile standalone` または `-Profile client-setup` を付ける。

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile standalone
```

Linux / macOS ではテストまで行える。runtime の作成には client-setup の zip が要る。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --out build/runtime
python3 scripts/package.py --version <版数> --profile all
```

```bat
setup.cmd
%LOCALAPPDATA%\SituationBoard\launcher.cmd
```

client-setup がある人は `client-setup` 版、ない人は `standalone` 版を使う。
どちらも `%LOCALAPPDATA%\EdgeAI\bin\python` の Python を共有する。
standalone を先に入れて client-setup を後から入れても、Python は二重にならない。
セットアップ後の画面と操作は同じである。

試行ユーザー向けのセットアップは [docs/guides/trial-setup.md](docs/guides/trial-setup.md)、
簡単な機能紹介は [docs/guides/features.md](docs/guides/features.md) を先に読む。

実装の範囲、環境確認、MCP / COM、未確認事項は [docs/reference/implementation.md](docs/reference/implementation.md) にまとめた。
配布物の作り方は [docs/guides/release.md](docs/guides/release.md)、
エアギャップ先への持ち込みと受入は [docs/guides/airgap-deploy.md](docs/guides/airgap-deploy.md) を正本とする。

初回起動時は、持ち帰り用のログ zip を `%LOCALAPPDATA%\SituationBoard\logs\bundles\` に作り、画面にパスを出す。
コンソール付きで起動したときは、コンソールにも出す。
zip には実行結果、環境確認、利用回数、失敗理由だけを入れ、メールの件名・本文・宛先・`view.json` は入れない。
詳細は [docs/guides/logging.md](docs/guides/logging.md)。

## 不変条件

1. 初期設定は読み取りのみ。許可した範囲で、本人が指定した Outlook の期限フラグの反映と、確認した通常コメントの追記ができる。
2. 作業層はローカルで書き込み可。分類、要約、作業単位、下書きだけを持つ。
3. チケット番号は外部のものだけ。`SB-` のようなローカル番号は発行しない。
4. AI は分類、分割候補、要約、注釈、下書きだけ。取得、保存、順位の決定、送信、外部更新は決定的なコードと人が担う。
5. 元の場所に直接戻れる。メールは Outlook の該当アイテムを開く。チケットは外部 URL を開く。
6. 取れない値は `—`。古い値は `as of` を付ける。推測で埋めない。
7. 会社固有の値はコアに入れない。設定は `site` 側に隔離する。
8. 自動送信、外部チケットの自動作成、予定の自動変更をしない。

## ドキュメント

ドキュメントの入口は [docs/README.md](docs/README.md)。
仕様、操作、ユーザー向け説明の最新断面と、設計判断の要旨を置く。
個別の決定経緯、計画、振り返り、調査の履歴は非公開で管理する。

| フォルダ・文書 | 内容 |
|---|---|
| [docs/overview.md](docs/overview.md) | 何を、誰のために、なぜ作るか |
| [docs/design-decisions.md](docs/design-decisions.md) | 設計判断の要旨 |
| [docs/architecture.md](docs/architecture.md) | v0.1 の構成、プロセス、データの流れ |
| [docs/workflow.md](docs/workflow.md) | メールから外部チケット、追跡、予定への流れ |
| [docs/reference/](docs/reference/) | 制約、データモデル、表示契約、設定、CLI、ログ、外部仕様 |
| [docs/guides/](docs/guides/) | 起動、配布、AI 設定、ログ、トラブルシュート |

## 読み方

1. [docs/overview.md](docs/overview.md) で、何を作るかと作らないかを確認する。
2. [docs/guides/getting-started.md](docs/guides/getting-started.md) で、起動と画面の見方を確認する。
3. [docs/reference/constraints.md](docs/reference/constraints.md) で、実機の前提を確認する。
4. [docs/reference/ai.md](docs/reference/ai.md) と [docs/reference/sources/email.md](docs/reference/sources/email.md) で、最初のデモの材料を確認する。
5. [docs/workflow.md](docs/workflow.md) で、デモ後の仕事の流れを確認する。
6. 試用の結果で、続けるか削るかを決める。判断の要旨は [docs/design-decisions.md](docs/design-decisions.md) に残す。
7. [docs/reference/implementation.md](docs/reference/implementation.md) で、いま動く範囲と実機で確認することを見る。
8. [docs/guides/logging.md](docs/guides/logging.md) で持ち帰るログ、[docs/guides/ai-setup.md](docs/guides/ai-setup.md) で AI の設定を見る。
9. [docs/guides/airgap-deploy.md](docs/guides/airgap-deploy.md) と [docs/guides/release.md](docs/guides/release.md) で、配布と導入を再現する。
10. 設計判断の要旨は [docs/design-decisions.md](docs/design-decisions.md)、未決事項は GitHub の issue で管理する。

## AI ハーネス

コードを同じルールで拡張できるよう、AI ハーネスも公開する。

- [AGENTS.md](AGENTS.md) と [CLAUDE.md](CLAUDE.md) を入口にする。
- `.opencode/`、`.claude/`、`.agents/` に、設定、コマンド、スキル、サブエージェントを置く。
- 外部スキルは `skills-lock.json` で取得元と commit を固定する。
- ハーネスはリポジトリ内で完結させ、グローバル設定に依存しない。
- 会社固有の値、秘密、実データはハーネスにも置かない。

## 名前

`SituationBoard` は作業名である。
会社向けに展開する場合は、会社側の名前と設定を `site` に置き、コアの名前は変えない。

## 参加する

- 変更の手順と守ることは [CONTRIBUTING.md](CONTRIBUTING.md) にまとめた。
- 脆弱性は公開 issue に書かず、[SECURITY.md](SECURITY.md) の手順で知らせる。
- 参加者は [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) に従う。
- 変更の履歴は [CHANGELOG.md](CHANGELOG.md) に置く。
- 第三者の出典とライセンスは [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) に置く。

## ライセンス

Apache-2.0 または MIT のどちらかを選べる（[LICENSE-APACHE](LICENSE-APACHE)、[LICENSE-MIT](LICENSE-MIT)）。
