# SituationBoard 導入パッケージ

版数: {{VERSION}}
構成: {{PROFILE}}（client-setup = 既存 Python / standalone = 同梱 Python）
作成: {{GENERATED}}

Outlook のメールと予定、個人タスク、Redmine と GitLab の課題を1画面で確認できます。
管理者権限は要りません。
インターネット接続も不要です。

**0.1.85 以前から更新する場合**　ボードを閉じ、今回の ZIP を空のフォルダーに展開して `setup.cmd` を一度実行してください。
更新後の再起動に使うツールも入れ替わります。「設定」の「更新」で {{VERSION}} になったことを確認します。

## どこまで反映されるか

- 初期設定は読み取りのみです。メールの送信、移動、削除、予定の変更は行いません。
- 「Outlook と画面」で「自分の操作を反映」を選ぶと、本人が指定した期限、完了、取り消しを対象のメールに反映します。
- 「連携」で許可したプロジェクトだけにコメントを追加できます。送信者名とアドレスは課題の閲覧者に見えます。共有できない場合はアドレスのチェックを外します。
- 投稿先と全文を確認し、「この内容で投稿する」を選んだときだけ1件追加します。詳しい手順はボードの「使い方を見る」にあります。

## 使う ZIP を選ぶ

構成は `client-setup` または `standalone` です。
`client-setup` は既存の client-setup Python を使います。
`standalone` は Python と pywin32 を同梱します。
セットアップ後の画面と操作は同じです。

## まず読む

- 機能紹介: `app\docs\guides\features.md`
- 試行ユーザー向けセットアップ: `app\docs\guides\trial-setup.md`
- 困ったとき: `app\docs\guides\troubleshooting.md`
- 現地での確認手順: `app\docs\guides\airgap-verification.md`

## はじめる前に

- Windows 10 または Windows 11 の、標準ユーザーで使います。
- `client-setup` 版は、client-setup の Python を使います。
  既定では `%LOCALAPPDATA%\EdgeAI` の Python を使います。
- `standalone` 版は、同梱の Python を `%LOCALAPPDATA%\EdgeAI` に置いて使います。
  client-setup は要りません。
  client-setup が既にある PC では、その Python を再利用します。
- 実メールを読むには、Outlook Classic が起動している必要があります。
  新 Outlook だけの環境では、デモデータで動きます。
- Redmine / GitLab / AI は、`site\config.json` を設定したときだけ使います。
  未設定でも、メールの分類と要約はルールで動きます。

## 導入

1. zip を `C:\Temp\situation-board-<版数>` のような短い作業フォルダへ
   「すべて展開」で展開します。zip の中から直接実行しないでください。
   前回展開したフォルダへ重ねて展開しないでください。
2. 展開した直後の `setup.cmd` を実行します。管理者権限は要りません。
3. 配布物の確認、複写、自己点検が順に進みます。
   standalone では runtime の確認と複写も行います。
   自己点検は実メールと AI を呼ばないため、ネットワーク待ちで止まりません。
4. 初回だけ設定案内が始まります。Outlook と AI の使い方を質問されます。
   わからない項目は Enter で既定値を使えます。
5. 画面に `起動しました` と URL が出たら完了です。

同じ版の `setup.cmd` をもう一度実行したときは、アプリの複写を飛ばし、
設定案内を開きません。設定とデータは変わりません。
設定案内を開きたいときは `setup.cmd --configure` を使います。
アプリを複写し直すときは `setup.cmd --force` を使います。

導入先は `%LOCALAPPDATA%\SituationBoard` です。

```
%LOCALAPPDATA%\SituationBoard\
  current.txt
  runtime.json
  launcher.cmd
  SituationBoard.cmd
  stop.cmd
  icon.ico
  rollback.cmd
  verify.cmd
  configure.cmd
  browser-profile\
  releases\<版数>\app\
  site\config.json
  data\
  logs\
  tools\install.py
  tools\configure.py
  tools\update.py
  tools\app_control.py
  tools\launcher.py
  tools\splash.py
```

`site` と `data` は新版を入れても残ります。
Python は `%LOCALAPPDATA%\EdgeAI\bin\python` に1つだけ置きます。
standalone を入れても、client-setup の Python があれば複写しません。
共通キット 33 以降がある端末では、キットの Python を共用し、`bin\python` には置きません。

環境変数は `launcher.cmd`、`SituationBoard.cmd`、`verify.cmd` が `setlocal` の中で設定します。
ユーザー環境変数とマシン環境変数は変更しません。
`EDGEAI_HOME` は両方の版で使います。

`site` と `data` は新版を入れても残ります。

## 起動

日常使いは、スタートメニューかデスクトップの `SituationBoard` を開きます。
ショートカットが無いときは `%LOCALAPPDATA%\SituationBoard\SituationBoard.cmd` を実行します。
ショートカットとブラウザのタブには、同梱の `icon.ico` を使います。
`pythonw.exe` でランチャーを起動するため、コンソールは開いたままになりません。
起動中は小さなスプラッシュを出し、画面の準備ができると閉じます。
画面を閉じると、ランチャーがサーバも止めます。
サーバだけを止めたいときは `stop.cmd` を実行します。
更新は起動したまま実行できます。`update.cmd` が古い版を止め、必要なら新しい版を起動します。

起動準備の進み具合や失敗理由を見たいときは、`launcher.cmd` を実行します。
`launcher.cmd` はコンソールに7段階の進捗を表示します。
`SituationBoard.cmd` でも起動に失敗したときは、ダイアログの案内に従い、`logs\airgap-latest.json` と `logs\` の各ファイルを見ます。

```
[1/7] メール取得
[2/7] スレッド化
[3/7] AI分類 3/15
...
[7/7] 表示の準備ができました
起動しました: http://127.0.0.1:8765/
```

初回起動の環境確認は簡易版です。COM、MCP、AI の確認は、
画面右上の `環境` を押したときに行います。
`更新` でメールの取り込みと分類をやり直します。
`ログ` で持ち帰り用の zip を作ります。

## 最初に持ち帰るログ

初回起動時に、次の場所へログ zip ができます。

```
%LOCALAPPDATA%\SituationBoard\logs\bundles\situation-board-first-run-<日時>.zip
```

画面の初回バナーにもパスが出ます。
任意の時点で作り直す場合は、`%LOCALAPPDATA%\SituationBoard\verify.cmd` を実行します。
終了時の後始末を確認する場合は、アプリを閉じたあとに `verify.cmd` を実行して zip を作ります。

zip には次が入ります。

- `doctor-latest.json` — 環境、COM、MCP、AI の可否
- `last-run.json` — 直近の実行結果
- `run-history.jsonl` — 実行履歴
- `events.jsonl` — 起動、更新、環境確認、ログ作成
- `airgap-setup.json` — 直近のセットアップまたは更新の結果
- `airgap-latest.json` — 直近の起動環境と各段階の最後の結果
- `airgap-history.jsonl` — セットアップ、更新、起動、画面、メール、AI、設定、環境確認、終了の履歴
- `lifecycle-history.jsonl` — 起動中の版の判定、停止、再起動、画面の開閉の結果
- `usage.json` — 利用回数
- `app.log` — エラーとアクセス
- `view-summary.json` — 件数とメタ情報だけ
- `README.txt` — 持ち帰り方
- `manifest.json` — ファイル一覧と SHA-256

メールの件名、本文、宛先、下書き、`site\config.json`、`view.json` は入りません。
`airgap-*.json` には実パス、UNC、ホスト名、ユーザー名、メールアドレス、API キーを入れません。
`lifecycle-history.jsonl` には URL、起動トークン、実パスを入れません。

## 設定

初回導入時に `site\config.json` が作られ、続けて設定案内が始まります。
あとから変更するときは、アプリの設定画面を開きます。
コマンドでやり直すときは `%LOCALAPPDATA%\SituationBoard\configure.cmd` を実行します。

設定案内で聞くこと:

1. Outlook Classic のメールを読むか。
2. 画面のポート番号。
3. 相手の見分け方（自分、社内、顧客、チーム、パートナー）。
   分からない項目は Enter で今のままにする。あとから `configure.cmd` でやり直せる。
4. 社内 AI を使うか。
5. AI を使う場合、接続先 URL、モデルID、APIキー、待ち時間。
   APIキーは画面に出ません。端末の `site\config.json` にだけ保存します。
   共有 PC では、設定ファイルに置かず環境変数を使ってください。
   client-setup の `LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY` が
   あるときは、それを既定にし、キーは保存しません。
5. 設定の保存後に、未設定の項目をユーザー環境変数へ保存するか聞かれます。
   既定は `Y` です。既存の値は上書きしません。
   あとから client-setup を入れても、同じ値を入力し直さなくて済みます。

Redmine と GitLab は起動後に「設定」の「連携」でサービスごとに設定します。
「候補を取得する」でプロジェクトを選び、「接続を確認」で結果を確認してから保存します。
接続確認で課題を変更したり、コメントを投稿したりすることはありません。

わからない項目は Enter で既定値を使えます。
保存前に内容を確認し、既存の設定は
`config.json.bak-YYYYmmdd-HHMMSS` に退避します。
設定案内はネットワークへ接続しません。
AI の接続は、起動後に「設定」の「AI 接続」で確認します。

設定案内の最後に、表示データとAIキャッシュを初期状態に戻すか聞きます。
既定は `N` です。`y` を選んでも、`data\view.json`、`data\ai-cache.json`、
`data\ai-profile.json` を `data\reset-<日時>\` へ移動するだけで、削除はしません。
メール、設定、ログは残ります。

API キーは `site\config.json` か、ユーザーの環境変数に置きます。
共有 PC では設定ファイルに置かず、環境変数を使います。
初回設定で保存したユーザー環境変数は、
`configure.cmd --clear-user-env` で削除できます。
値が後から変わっている項目は消しません。
Redmine / GitLab は `sources` と `workflow.ticket_system` で切り替えます。
client-setup の `REDMINE_URL`、`REDMINE_API_KEY`、`GITLAB_API_URL`、
`GITLAB_TOKEN` は、設定ファイルに値が無いときだけ使います。
会社固有の値は `site\config.json` だけに置き、配布 zip には入れません。

## 更新

画面から更新する方法と、`update.cmd` で更新する方法があります。
どちらも、失敗したときは `current.txt` を変えず、前の版に戻します。

### 画面から更新する

1. 右上の設定ボタンの背景がゆっくり明滅したら、設定を開き「更新」を選びます。
2. 現在のバージョン、新しいバージョン、構成、SHA-256 の先頭、変更点を確認します。
3. 「更新して再起動」を押し、確認の画面でもう一度押します。
4. 画面に「更新しています」と出て、いったん閉じます。そのまま待ちます。
5. 新しいバージョンの画面が開きます。開かないときは `SituationBoard.cmd` で開き直します。

設定の中では、左の「更新」も同じように明滅します。
明滅は「後で」または「このバージョンをスキップ」を選ぶまで続きます。
動きを減らす設定の端末では、明滅せず背景の色と枠だけになります。
右下の案内は、同じ版について一度だけ出ます。
「後で」は次回の起動でまた出て、「このバージョンをスキップ」はそのバージョンでは出ません。
配布元が `critical` を付けた版は、「後で」と「このバージョンをスキップ」を出しません。
署名はまだないため、確認の画面に「署名のない配布物です」と出ます。

### `update.cmd` で更新する

1. `update.cmd` を実行します。アプリは起動したままでかまいません。
2. 現在のバージョン、新しいバージョン、profile、zip の SHA-256 の先頭を確認します。
3. `y` で続けます。

```bat
%LOCALAPPDATA%\SituationBoard\update.cmd
```

`update.cmd` は `site\config.json` の `update.manifest` を読みます。
署名はまだありません。配布元の共有フォルダが正しいことを確認してから実行してください。
`update.enabled=false` でも、手動で実行したときは確認します。自動更新はしません。

`site\config.json` の `update` は次の形にします。`manifest` は `latest.json` を指します。
フォルダを指したときは、その中の `latest.json` を読みます。

```json
"update": {
  "enabled": false,
  "manifest": "\\\\fileserver.example.invalid\\share\\situation-board\\latest.json"
}
```

`manifest` が空のときは、更新せずに「更新マニフェストの場所が設定されていません」と出ます。
ファイルが無いときは `manifest_missing`、権限や共有に届かないときは `manifest_unreachable` として、
`logs\update-*.json` と `airgap-latest.json` に残ります。
どちらのときも `current.txt` は変わりません。
表示には共有パスを出しません。設定した場所は `site\config.json` で確認してください。

配布先の更新先は、`setup.cmd` の隣に `update-manifest.txt` を置いても設定できます。
1行に `latest.json` の場所を書き、UTF-8 で保存します。
配布する zip の中に入れて再圧縮すれば、利用者へ渡すのは zip 1つで済みます。
`app\config\site.example.json` など既存のファイルは書き換えません。
再圧縮した zip は公式 zip と別名にし、新しい SHA-256 を記録します。
初回導入と版が上がるときに反映されます。
同じ版で反映し直すときは `setup.cmd --apply-site` を使います。
`update.cmd` は、`latest.json` と同じフォルダの `update-manifest.txt` を優先して読みます。
1台だけ変えるときは `update.cmd --set-manifest <場所>` を使います。
どちらも変更前の設定を `config.json.bak-<日時>` に退避します。

更新では、`latest.json` の schema、package、version、zip の SHA-256 と大きさ、
内側の `manifest.json` を確認します。
途中で共有フォルダの `latest.json` が変わったときは中止します。
失敗したときは `current.txt` を変えません。
成功したときだけ `current.txt` を切り替えます。
起動中の版が新しい版と違うときは、切り替えの前に古い版を止めます。
止められないときは更新を中止し、`current.txt` を変えません。
更新の前に起動していたときは、更新の後に新しい版を起動します。
切り替えの後に失敗したときは、`current.txt` を前の版に戻し、前の版を起動し直します。
起動し直さないときは `update.cmd --no-restart` を使います。

`site` と `data` は残ります。
更新前の設定は `site\config.json.bak-<timestamp>` に退避されます。
更新中に古い画面が閉じ、新しい版の画面が開きます。
古い release は `releases` に残るため、すぐ戻せます。
バージョンアップでは設定案内を開きません。追加された設定は、起動後の設定画面に出ます。

共有フォルダを使わず、新しい zip を手で展開するときは、これまでどおり `setup.cmd` を使えます。
同じ版で `setup.cmd` を再実行したときも、設定案内は開きません。
設定案内を開きたいときは `setup.cmd --configure` を使います。

## 戻す

`rollback.cmd` を実行すると、直前の release に戻ります。
`current.txt` を直接編集しても戻せますが、`rollback.cmd` を使ってください。

## 確認

`verify.cmd` を実行すると、環境確認、ダミー描画、持ち帰りログ作成をまとめて行い、入力を待たずに終了します。
`data\view.json` は書き換えません。
導入先の受入では、次を確認します。

- `環境` が表示され、NO-GO の理由が読める
- `メールと要約を再取得` が完了する
- `ログ` で zip のパスが出る
- Outlook Classic 起動中なら、実メールの件数が出る
- 管理者権限を求められない

## このアプリについて

設定の「このアプリについて」に、バージョンと公開情報へのリンクがあります。

- 使い方と仕様: `https://github.com/torinky/situation-board-oss`
- 変更点: `https://github.com/torinky/situation-board-oss/releases`
- 不具合の報告: `https://github.com/torinky/situation-board-oss/issues`
- ライセンスと同梱物: `https://github.com/torinky/situation-board-oss/blob/main/THIRD_PARTY_NOTICES.md`

不具合を連絡するときは、画面に出ているバージョンを添えてください。
インターネットに接続していない端末では、リンクを開けません。
URL を控えて、接続できる端末で開いてください。

「更新を確認」で、同じ画面の「更新」へ移ります。

## 困ったとき

| 現象 | 見るところ | 対応 |
|---|---|---|
| `setup.cmd` がすぐ閉じる | 実行制限、または Python 不在 | 展開元の `README.md` と `logs` を確認する。場合は担当者へ渡す |
| `update.cmd` がない | `tools\update.py` | 版を上げて `setup.cmd` を再実行する |
| `update.manifest` が空 | `site\config.json` の `update` | 共有フォルダの `latest.json` を指すパスを設定する |
| `latest.json がありません` | `update.manifest` のパス | 共有フォルダの場所とファイル名を確認する |
| `配布先設定が空です` | 展開したフォルダの `update-manifest.txt` | `latest.json` の場所を1行で書く。空行と `#` 以外を入れる |
| `配布先設定に複数の場所が書かれています` | `update-manifest.txt` | 1行だけにする。コメント行は残してよい |
| `配布先設定を読めません` | `update-manifest.txt` の文字コード | UTF-8 で保存し直す。値は画面に出ないため、配布担当が確認する |
| 署名がないと言われる | 更新の表示 | 今は署名なしの手動更新である。配布元の共有フォルダを確認する |
| 更新したのに前の版の画面が出る | `logs\lifecycle-history.jsonl`、`data\instance.json` | 古いサーバが残っている。`stop.cmd` を実行してから `SituationBoard.cmd` で開き直す |
| `configure.cmd` で `先に setup.cmd を実行してください` と出る | `site\config.json`、`configure.cmd` の版 | 版を上げて `setup.cmd` を再実行する |
| `rollback.cmd` で `release がありません` と出る | `current.txt`、`releases`、`rollback.cmd` の版 | 版を上げて `setup.cmd` を再実行する |
| セットアップが途中で止まる | 画面の最後の `[n/5]` | 自己点検は実メールと AI を呼ばない。止まる場合は `logs\install-*.json` を回収する |
| 設定をやり直したい | `configure.cmd` | 実行して質問に答える。既存設定はバックアップされる |
| `manifest の SHA-256 が一致しません` | zip の破損、または改変 | 配布元のハッシュと照合し、zip をコピーし直す |
| `manifest のファイルがありません` | 展開が不完全 | 展開したフォルダを削除する。zip を右クリック →「すべて展開」で短いパスへ展開し直す。`logs\install-failed-<日時>.json` の `missing` を見る |
| `No Python runtime was found` | 配布物と PC の組み合わせ | client-setup 版なら client-setup を入れる。入れられなければ standalone 版を使う |
| `runtime のファイルがありません` | standalone の展開が不完全 | 展開したフォルダを削除し、zip を「すべて展開」で展開し直す |
| standalone の容量が足りない | 展開先と `%LOCALAPPDATA%` | 展開後に約45MB、導入後に約45MBを使う |
| `Outlook が起動していません` | Outlook Classic | Classic を起動してから `更新` を押す |
| COM の許可表示が出る | Outlook の保護 | 表示に従って一時許可する。恒久設定は情シスに相談する |
| MCP が NO-GO | `%LOCALAPPDATA%\EdgeAI\mcp.json` | アプリはMCPなしでも動く。必要なら client-setup の設定を直す |
| AI が NO-GO | `site\config.json` の `ai` | ルール要約で動く。接続先とモデル名を確認する |
| 画面が白い | `http://127.0.0.1:8765/healthz` | `launcher.cmd` から起動する。ポートが埋まっていれば `launcher.cmd --port 8766` |
| `launcher.cmd` や `verify.cmd` の文字が記号になる | `.cmd` の文字コード | 新しい配布 zip を使う。`.cmd` は ASCII だけで、日本語の案内は `README.md` にある |
| ログが欲しい | `logs\bundles` | `ログ` ボタンか `verify.cmd` で zip を作る |

## 触らないもの

`releases`、`current.txt`、`tools` は仕組みのための領域です。
`site` と `data` は利用者の設定と記録です。
`releases` の中を直接書き換えないでください。
