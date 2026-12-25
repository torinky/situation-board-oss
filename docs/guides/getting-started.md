---
status: active
type: guide
owner: torinky
updated: 2026-12-25
applies_to: v0.1.93
supersedes: []
superseded_by: null
---

# はじめかた

この文書は、SituationBoard を起動して画面を見るまでの手順を書く。
実装の内部構成は [../reference/implementation.md](../reference/implementation.md)、
配布と導入は [airgap-deploy.md](airgap-deploy.md) を参照する。

## 1. 何が動くか

v0.1.93 は、メールと予定を読み、分類、1日要約、1週間要約、チェーンメールの分割候補、検索を1枚の画面に出す。
Outlook To Do、Redmine、GitLab の課題を「仕事一覧」にまとめ、個人タスクの期限と完了を Outlook に反映できる。
初回起動時は、取得するフォルダを選ぶ設定画面が開く。
表示期間の外のメールは、検索用の保管から探せる。
予定表を有効にすると、今日の空き時間と作業時間の見積りも並べる。
AI が設定されていれば OpenAI 互換 API で分類・要約・分割を行い、失敗した部分は決定的ルールへ戻る。
Windows 実機では、Outlook Classic が起動していれば実メールを読む経路も持つ。

まだダミー、または未実装のもの:

- 返信下書き、外部チケットの自動作成、追跡の自動化
- 意味検索（ベクトル検索）
- アプリからの自動更新、共有フォルダからの自動配置
- 実機での COM 本文読み取りと Object Model Guard の確認
- 実機の AI エンドポイントでのモデル・コンテキスト・JSON 安定性の確認
- 複数アカウント、共有メールボックス

## 2. Linux（開発・匿名データ）

```bash
PYTHONPATH=src python3 -m situation_board doctor
PYTHONPATH=src python3 -m situation_board build --dummy
PYTHONPATH=src python3 -m situation_board serve --no-browser
```

または:

```bash
python3 run.py
```

`serve` は `http://127.0.0.1:8765/` を開く。
ポートが使用中なら、空きポートを自動で選ぶ。
同じデータ置き場で1つだけ起動し、2回目の起動は既存の画面を開く。
`--no-browser` を付けない場合は、起動後に画面を開く。
Windows では Edge、Chrome の順にアプリウィンドウを試し、無ければ既定のブラウザを開く。

## 3. Windows（開発用）

リポジトリを置いた場所で:

```bat
scripts\install.cmd
%LOCALAPPDATA%\SituationBoard\SituationBoard.cmd
```

日々の起動はスタートメニューかデスクトップの `SituationBoard` を使う。
ショートカットが無いときは `SituationBoard.cmd` を使う。コンソールは開いたままにならない。
画面を閉じるとサーバも止まる。サーバだけを止めたいときは `stop.cmd` を使う。
起動準備の進み具合を見たいときは `launcher.cmd` を使う。

`install.cmd` は管理者権限を使わず、`%LOCALAPPDATA%\SituationBoard` にアプリを展開する。
`%EDGEAI_HOME%\bin\python\python\python.exe` がない場合は止まる。
PATH の `python` は使わない。
配布物には、client-setup 版と standalone 版がある。
どちらも `%EDGEAI_HOME%` の Python を共有する。
導入には [airgap-deploy.md](airgap-deploy.md) の `setup.cmd` を使う。

リポジトリから直接起動する場合:

```bat
scripts\launcher.cmd
```

配布 zip を作って持ち込む手順は [airgap-deploy.md](airgap-deploy.md) と
[release.md](release.md) を正本とする。

## 4. 設定

- 既定: `config/config.example.json`
- 実値: `site/config.json`（`config/site.example.json` を複製して作る）
- 明示指定: `--config` または `SITUATIONBOARD_CONFIG`

会社固有の URL、ユーザー名、メールアドレス、トークンは `site/config.json` にだけ置く。
リポジトリには入れない。
キーの一覧は [../reference/config.md](../reference/config.md) を正本とする。

AI を使う場合の設定は [ai-setup.md](ai-setup.md) を参照する。

## 5. 画面の見方

1枚の画面に、次を出す。

- 上部の状態行: 対象期間、`as of`、MAIL / AI の GO / NO-GO
- TODAY: 今日の3手
- BRIEF: 1日要約の見出しと bullet。押すと理由と根拠の引用が開く
- SCHEDULE: 今日の予定、空き時間、作業時間の見積り。予定表を有効にしたときだけ出る
- ACT / WAIT / READ: 自分が止めているもの、相手待ち、読むだけ
- SPLIT: 長いスレッドの分割候補
- WEEK: 1週間の報告3行
- 仕事一覧: Outlook To Do と Redmine・GitLab の課題。一覧内検索、種類の選択、ページ送り
- 完了・非表示: 非表示にした案件とメール。戻す入口
- 検索: メール、課題、BRIEF、WEEK、分割候補、予定、完了・非表示を横断する。関連度、新しい順、期限順で並べ替える
- 下部: 件数、モデル、プロンプト版

取れない値は `—`、古い値は `as of`、AI 不達は `AI を使わない要約` と理由が出る。
AI の文は AI の文と分かるように出し、確信度を添える。

## 6. 初回起動とログ

初回起動時は、持ち帰り用のログ zip を `%LOCALAPPDATA%\SituationBoard\logs\bundles\` に作り、
画面にパスを出す。
`launcher.cmd` から起動したときは、コンソールにも出す。
zip には実行結果、環境確認、利用回数、失敗理由だけを入れ、メールの件名・本文・宛先・`view.json` は入れない。

```bash
PYTHONPATH=src python3 -m situation_board logs --bundle
```

詳細は [logging.md](logging.md) と [../reference/log-schema.md](../reference/log-schema.md)。

## 7. 環境確認

`doctor` と画面の `環境` は同じ `doctor.run_checks()` を使う。
GO / WARN / NO-GO / SKIP の意味は [../reference/implementation.md](../reference/implementation.md) の4章に置く。

困ったときは [troubleshooting.md](troubleshooting.md) を参照する。
