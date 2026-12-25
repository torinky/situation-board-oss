# SituationBoard の作業ルール

エアギャップ先の Windows クライアントで動く、個人用の状況把握ダッシュボード。
MVP は、メールの3分類、チェーンメール分割の候補、1日要約を1枚で見せる。メールだけを扱う。
作業は GitHub の issue で小さく分ける。
その後、外部チケットへの紐づけ、返信の下書き、追跡、予定対比へ進む。
実装前はドキュメントを正とし、決定が変わったら設計文書と決定の要旨を先に更新する。

## 守ること

- **会社固有の値をコアに入れない。** 会社名、ホスト名、URL、テナントID、実パス、
  メールアドレス、件名、本文、スクリーンショットを、このリポジトリに置かない。
- **公開範囲の非公知の名前は言い換える。** 非公開リポジトリでは `scripts/check_public_scope.py` が見つけた名前を、
  除外や allowlist で逃がさない。公開文書では役割名で書く。
  環境変数、既定パス、profile 名などの識別子は、共有キットのものをそのまま流用してよい。
- **秘密を置かない。** API キー、パスワード、証明書、トークンは `%LOCALAPPDATA%` の
  ユーザー領域か環境変数に置く。共有フォルダとリポジトリには置かない。
- **情報源は読み取り専用。** メールの送信、削除、移動、外部チケットの作成、更新、コメントを行わない。
  仕事層（作業単位、紐づけ、下書き）はローカルの SQLite にだけ書く。
  外部チケットが必要なときは、新規作成画面をプリフィル付きで開くだけにする。
- **自動送信しない。** 返信は下書きまで。Outlook の下書き作成は明示操作で行い、
  `Send()` と `ReplyAll()` の既定使用を実装しない。
- **設定画面はユーザー設定だけを書く。** 分類、勤務時間、工数モデルの分は
  `site/config.json`（または明示した設定ファイル）に保存し、`config/config.example.json` は書き換えない。
  既存のキーと値は残し、保存前に `*.bak` を作る。
- **外部チケットを正本にする。** ローカルの `work_item` は外部チケットへの個人の注釈であり、
  人間が見る番号を持たない。承認、担当割当、工数実績、SLA は外部チケット側に置く。
- **AI は分類、分割候補、要約、注釈、期限の候補、下書きだけ。** AI に取得、保存、
  外部チケットの作成、状態の確定、実行をさせない。順位はコードが計算する。
  AI が推定した期限は、本文の根拠の引用と機械の期限との比較を通したものだけを採用し、
  採用したときは「AI 推定」と表示する。AI がないときは機械の期限だけで順位を決める。
  出力は入力に存在する ID と部分文字列だけを採用し、失敗したタスクは決定的なルールへ戻す。
- **取得項目は経路で確かめる。** 仕様に載っている項目を実装済みとみなさない。
  Outlook ワーカー、変換、キャッシュ、分類のどこかで落ちていないかをテストで確認する。
- **番号は明示だけ自動で紐づける。** 件名と本文の `REDMINE-12345` / `GITLAB-45` は自動でよい。
  類似度だけの自動紐づけと、自動分割はしない。候補を出し、人が確定する。
- **予定は読むだけ。** 作成、変更、削除、招待、承諾、辞退をしない。自動で時間を割り当てない。
- **取れない値を偽らない。** `—`、`unknown`、`0` を区別する。古い値には `as of` を付ける。
- **画面の状態は1か所で持つ。** `src/situation_board/web/sb.js` の `UI_STATE` に、
  スクロール位置、`details` の開閉キー、選択中の ID だけを置く。`details` には安定した
  `data-state-key` を付ける。全体再読み込みと `innerHTML` を使わない。
  `python3 scripts/check_ui_state.py` で検査し、状態に件名、本文、アドレスを入れない。
- **UI テキストは `docs/reference/ui-text-guidelines.md` を正とする。**
  画面の文言を変えたら `python3 scripts/check_ui_text.py` を通す。
  ボタンは動詞の終止形にし、直訳風を避け、エラーには原因と次の行動を書く。
  機械が見ない意味と文脈は、人の目で確認する。
  初回は `python3 scripts/install_git_hooks.py` を実行し、コミット前の検査を有効にする。
  `scripts\check.cmd` も同じ設定を行い、配布前は `package.py` の事前検査で `--strict` を通す。
- **本文をログに残さない。** 件名、本文、宛先、下書き、`view.json`、`site/config.json`、`ai-cache.json` を残さない。
  残すのは件数、分類、処理時間、AI の使用、失敗理由、環境確認、操作回数だけ。
  初回起動時は持ち帰り zip を作り、画面とコンソールにパスを出す。
- **エアギャップ先の観測ログも持ち帰り前提で作る。** 実装の観測に必要なのは、件数、真偽値、理由コード、ハッシュ、所要時間、プロンプト版だけ。
  ホスト名、ユーザー名、実パス、共有名、メールアドレス、件名、本文、生の EntryID/StoreID を持ち帰らない。
  持ち帰り zip に入る要約の入れ子も同じ規則で検査する。
- **テストは匿名 fixture で回す。** 実データをテストに使わない。
- **件名から作るローカル状態のキーは、保存時にハッシュする。** 案件名や送信者アドレスをそのまま残さない。
- **壊してはいけない表示の不変条件は、統合テストで固定する。** AI の日次・週次要約は、
  非表示、表示期間の変更、起動時の再構築で AI を使わずに作った要約に置き換えない。
  置き換えてよいのは AI がないときだけとする。

## ドキュメントの書き方

- 日本語で、一文を短く。マーケティングの言葉を使わない。
- 確認したことと未確認のことを分ける。未確認は「未確認」と書く。
- 要約を変えるときは、件数ではなく、本人が次に何をするかが1文で分かる例を、匿名 fixture で先に作る。
- 決定は、非公開リポジトリでは `docs/decisions/` に 1決定1ファイルの ADR として足し、`docs/decisions/README.md` の一覧を更新する。公開リポジトリでは `docs/design-decisions.md` に要旨だけを更新する。変更したら、影響する文書も直す。
- 取得失敗など既定の挙動を変えたら、`dummy に落ちる`、`既定60秒`、`fallback` で `docs/` を grep し、古い説明を残さない。
- 会社固有の設定は `site/` に置く。`site/` はコミットしない。
- 公開する文書には、現在の仕様と操作だけを書く。観測記録は `docs/research/`、計画は `docs/plans/`、
  決定は `docs/decisions/`、振り返りは `docs/retrospectives/` に置く。
  共有する文書から履歴を外すときは、消す前に非公開の文書へ移す。
- issue の一覧、進捗、チェックリストを docs に置かない。issue は GitHub で管理し、
  docs は仕様、決定、振り返りを管理する。issue の作り方と進捗の同期は
  `docs/guides/issue-management.md` に従い、進捗の正本は push 済みのブランチのコミットにする。

## 実装の順序

1. 事実と制約を確認する。`docs/reference/constraints.md` と GitHub の issue を読む。
   段階を実装するときは、issue の受け入れ条件と制約を並べて読み、食い違ったら実装前に直す。
2. 仕事の流れを変えるときは `docs/workflow.md` を先に更新する。
3. データ契約を変えるときは `docs/reference/data-model.md` を先に更新する。
4. メールの取得は、COM を別プロセスに隔離する。サーバプロセスから直接 COM を呼ばない。
5. 外部チケット番号の解析と紐づけは、DB のトランザクションで行う。ローカル番号を採番しない。
6. 開発の主環境は Windows ネイティブとする。変更したら `scripts\check.cmd` を1回実行し、CI と同じ検査を通す。
   Linux と macOS では `scripts/check.sh` を実行する。push 前は `scripts/check.sh --fast`、リリース前は `scripts/check.sh` を使う。
   UI を変えたときは `mock-review` スキルに従い、`python3 scripts/build_mock.py` で
   `mock/dist/situation-board-mock.html` を作り、320 / 390 / 985 / 1440 / 1920px で
   保存、リセット、開閉、文言を確認する。契約テストと `check_mock.py` だけを確認済みと呼ばない。
   モックを変えたら、実装の前に利用者へ確認を求める。使うのは利用者であり、エージェントではない。
   配置の指示は、どのパネルの隣かを1枚のモックで示して確認する。言葉だけで推測しない。
7. 会社情報、実パス、メール本文、件名が差分に入っていないか grep する。
8. 更新機構を変えたら、クリーンなプロファイルで初回インストールと更新を通す。
9. 配布パッケージは `scripts\build.cmd` を引数なしで実行する。既定で client-setup と standalone（Python 同梱）の両方ができる。
   片方だけ要るときは `-Profile client-setup` または `-Profile standalone` を使う。client-setup が既にある配布先には Python を置かない。
10. 配布パッケージを作ったら、変更をコミットする。プッシュは、利用者に確認して同意を得てから行う。
    CI は、PR と main への push で Linux 3.12 の1ジョブだけを回す。5OS のマトリクスは、タグ付けと手動実行のときだけにする。
    issue のずれ照合は GitHub Actions に載せず、週1回 `python3 scripts/issue_drift.py --update-state` をローカルで回す。
    プッシュ後は CI と Public sync の結果を確認する。失敗が環境要因なら、理由を振り返りに残す。
    エアギャップ検証用の配布パッケージには、従来どおりバージョンを含める。タグ付けと Public sync は別に確認する。

## 共有キットと共有する変更

- 配布検証のたびに Windows の `onprem-ai-client` の `dist/latest` で最新の共通キットを確認する。手順は `docs/guides/release.md` の
  `--common-latest` に従う。ボードの `dist` に共通キットを含めない。

- 共有キットの Python の場所、環境変数、更新順序を変えるときは、
  共有キットの配布 zip の `scripts/Invoke-DistSetup.ps1` と
  `config/env-defs.json` を確認する。推測でパスや変数名を決めない。
- Windows 専用の pywin32、COM、`HKCU\Environment` の反映は Linux では確認できない。
  未確認と書き、Windows 実機の確認項目を振り返りに残す。
- ユーザー環境変数を書く変更は、既存値を上書きしない。
  値ではなくハッシュを記録し、削除手順を用意する。
  詳細は ADR に置く。

## 作業の節目の振り返り

次の節目では `retrospective` スキルを必ず実行する。記録は、非公開リポジトリでは `docs/retrospectives/YYYY-MM-DD-<topic>.md` に残し、公開リポジトリでは残さない。

- 作業パッケージを完了したとき。
- リリースまたは配布パッケージを作る前。
- 利用者の訂正で要件や前提を作り直したとき。
- 障害対応を閉じるとき。
- 週の最後の作業。小さな修正だけの場合は軽量でよい。

証拠は `python3 scripts/retro_evidence.py --since <開始点>` で集める。
5問と AI エージェントの問いに答え、学びを `local`、`reusable`、`retire` に分ける。
ファイル名は `YYYY-MM-DD-<topic>.md` とし、`<topic>` は小文字英数字、ハイフン、ピリオドだけにする。
並び順を変えるための `z` の連続を名前に使わない。最新は `updated` と `covers_commit` で決まる。
様式と全ファイル名は `python3 scripts/check_retrospective.py --latest --names` で検査する。
パッケージ前は `python3 scripts/check_retrospective.py --latest --names --require-covers` を通す。
`reusable` は AGENTS、ADR、設計文書、スキル、チェックのどれか1か所へ移す。同じ内容を複製しない。
次の行動は最大3つとし、完了条件と期限を書く。行動が無い場合は理由を書く。
実データ、件名、本文、宛先、実パスを振り返りに書かない。

## 障害時

- Outlook が落ちている、COM が応答しない、Object Model Guard が出た、の3つを分けて記録する。
- 取得に失敗しても、最後に成功したスナップショットを `as of` 付きで出す。
- 更新に失敗しても、現在のリリースを消さない。`current.txt` を戻せばロールバックできる。

## AI 環境

このプロジェクトの AI 環境は、リポジトリ内だけで完結させる。グローバル設定と他のプロジェクトに依存しない。

- 開発の主環境は Windows ネイティブとする。OpenCode Desktop は Windows 側で動かし、ツールも Windows で実行する。
  Linux 側のサーバに繋ぐと、Outlook の COM と `.cmd` を試せない。手順は `docs/guides/dev-environment.md` にある。

- OpenCode: `.opencode/opencode.json`。MCP は Playwright と Context7（開発機のみ）。プラグインは DCP を版固定で使う。formatter と LSP は無効。
  shell は全体を確認にし、テスト、検査、git の読み取りだけを許可する。作業ディレクトリの外も確認にする。
- Claude Code: `.claude/settings.json` と `.mcp.json`。権限はテストと検査のコマンドだけを許可し、`site/`、`data/`、`logs/`、秘密、DB の読み書きを拒否する。
  読み取り専用のサブエージェントは `Read`、`Grep`、`Glob` だけを使い、`Bash` を持たせない。差分は親セッションから渡す。
- 共有スキル: `.claude/skills/`。OpenCode もこのディレクトリを読む。
  `retrospective` の実体は `.opencode/skills/retrospective` に置き、`.claude/skills/retrospective` から symlink する。
  持ち帰りログからの issue の追加とクローズは `.claude/skills/log-issue-sweep/` で候補を作り、
  状態の判定と書き込みは `.claude/skills/issue-sync/` に従う。
  Windows とエアギャップの制約を模擬する `windows-airgap-dev` もここに置く。
- 外部スキル: `.agents/skills/` と `skills-lock.json`。取得元と commit を固定し、プロジェクト内だけで使う。
- サブエージェント: `.claude/agents/` と `.opencode/agents/` に `docs-auditor`、`privacy-auditor`、`change-critic`、`windows-constraints-auditor` を置く。
  委任の条件、ブリーフ、権限、検証は `docs/reference/subagents.md` に従う。運用の確認表は `.claude/skills/subagent-delegation/`。
- サブエージェントに書き込み、コミット、プッシュ、`site/`、`data/`、`logs/` の読み取りをさせない。MCP と Web 取得も使わせない。
- AI 環境の構成、正本、MCP とプラグインの方針は `docs/reference/harness.md` に置く。
- AI 環境を変えたら `scripts\check.cmd` を1回実行する。`scripts/check_harness.py` が MCP、エージェント、スキル、権限のずれを検査する。
- 仕事の画面は `docs/reference/harness.md` の操作比較も通す。差分の記録だけで動作確認を代替しない。
- プロジェクト固有の設定を変えるときは、この節と `CLAUDE.md` も更新する。
