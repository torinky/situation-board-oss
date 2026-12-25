---
status: active
type: reference
owner: torinky
updated: 2026-11-29
applies_to: v0.1.45
supersedes: []
superseded_by: null
---

# エアギャップ先の制約

この文書は、SituationBoard を動かす前提を固定するためのものである。
確認済みと未確認を分け、未確認は実機で潰す。
会社固有の値は書かない。ホスト名、URL、ユーザー名、フォルダの実パスは `site` 側に置く。
Windows でだけ起きる開発上の問題は [windows-dev.md](windows-dev.md) に分けた。

## 1. 前提の要約

| 項目 | 前提 |
|---|---|
| OS | Windows 10/11 のクライアント |
| 権限 | 標準ユーザー。管理者権限なし。UAC 昇格なし |
| ネットワーク | インターネットなし。社内 LAN と共有フォルダのみ |
| Office | Office Classic。Outlook Classic あり。Copilot なし |
| 実行環境 | client-setup と共有する Python（standalone は同梱 runtime を同じ場所へ置く） |
| MCP | エアギャップ先で動作確認済み（利用者申告）。アプリは使わない |
| 配布 | 共有フォルダに2種類の zip を置き、利用者が選んで実行 |
| データ | `%LOCALAPPDATA%` 配下。OneDrive 同期外 |
| AI | 組織の AI 基盤と同じ OpenAI 互換 API が使える見込み。到達性は未確認 |

## 2. 確認済み

- キットのポータブル Python は `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` にあり、
  Python 3.14.7 で起動する。
- `outlook-mcp-server 0.1.1` が同じ site-packages に入っている。
  パッケージ名は `outlook_mcp`。起動は `python -m outlook_mcp.server`。
- MCP の設定は `mcp-stdio-compat.py` 経由で、`PYTHONNOUSERSITE=1`、
  `PYTHONUNBUFFERED=1`、`PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`、
  `OUTLOOK_MCP_ALLOW_SEND=0` を設定している。
- Outlook Classic がインストールされ、起動している。
- MCP 経由の Outlook 接続は、エアギャップ先で動くことを確認済み（利用者申告）。
- キットの Python はユーザー site を読まない設定になっている。
  これは、導入先の古いパッケージが同梱版を隠す事故を防ぐためである。
- コンソールスクリプトの `.exe` は `exit=9009` で起動しないことがある。
  `python -m` 経由を基本にする。

## 3. 未確認

| ID | 未確認のこと | なぜ重要か | 確認方法 |
|---|---|---|---|
| U-01 | 直接 COM で `Body` を読めるか | 差分要約の入力になる。Object Model Guard が出ると止まる | Outlook 起動中に小さな Python スクリプトで1件読む |
| U-02 | COM の直接接続が安定するか | MCP は動いても、直接呼び出しでハングする可能性がある | 5回連続で取得し、時間と例外を記録する |
| U-03 | AI エンドポイントに届くか | 要約の価値の前提。届かないと決定的な差分だけになる | `GET /v1/models` を4秒で叩く |
| U-04 | 共有フォルダを標準ユーザーが読めるか | 更新の前提。読めないと手配布になる | エクスプローラーと `dir` で確認 |
| U-05 | 共有フォルダの zip が MOTW になるか | 展開後の実行がブロックされる可能性 | プロパティと `Zone.Identifier` を確認 |
| U-06 | スタートアップにショートカットを置けるか | 「開く手間」を減らせるか | `shell:startup` に置いて再ログオン |
| U-07 | タスクスケジューラを使えるか | 自動更新の頻度に影響 | 管理者に確認。使えなくても成立させる |
| U-08 | 複数アカウント・共有メールボックスの有無 | 取得範囲と権限に影響 | Outlook のプロファイルを確認 |
| U-09 | Outlook と Python のビット数 | COM の相性。32bit Outlook と 64bit Python で問題が出ることがある | 両方のビット数を確認 |
| U-10 | `outlook_mcp` の内部 API が import できるか | ライブラリ再利用の前提 | `python -c "import outlook_mcp"` と関数一覧の確認 |
| U-11 | 本文の引用・署名の形式 | 差分要約のノイズ除去に必要 | 実メール10件で確認 |
| U-12 | DB の想定サイズ | 90日保持が現実的か | 1日分のメタデータと抜粋で測る |
| U-13 | 同梱 runtime が実行制御で止まらないか | standalone の前提。ASR、AppLocker、SmartScreen で `python.exe` が止まると動かない | 対象 PC で standalone の `setup.cmd` と `launcher.cmd` を実行する |
| U-14 | `PYTHONNOUSERSITE=1` で pywin32 の DLL が見つかるか | ユーザー site を切ると `pywin32_system32` の探索が変わる可能性がある | 共有 runtime で `import win32com.client` と Outlook の1件読みを行う |

## 4. 制約カタログ

### C-01 標準ユーザー

- 管理者権限がない。`Program Files`、`C:\` 直下、HKLM に書けない。
- サービス登録、タスクスケジューラ登録、証明書ストアの変更ができない場合がある。
- **設計:** すべて `%LOCALAPPDATA%\SituationBoard` に置く。HKLM とサービスを使わない。
  自動起動は `shell:startup` のショートカットを任意で使う。

### C-02 書き込み可能領域

- 既定は `%LOCALAPPDATA%\EdgeAI`。SituationBoard は `%LOCALAPPDATA%\SituationBoard` を使う。
- OneDrive、ローミング、フォルダリダイレクトの対象外にする。
- 必須プロファイルや UWF では、再起動でデータが消える可能性がある。
- **設計:** データは LocalAppData。バックアップは同じ場所の `backups`。
  消える環境では「毎回初期化される」と画面に出す。

### C-03 PowerShell の実行制限

- GPO で `Restricted` または `AllSigned` の場合、`.ps1` は実行できない。
- `ConstrainedLanguage` では、`New-Object`、`[System.IO.File]`、`Marshal` が使えない。
- **設計:** 起動、更新、初回展開は `.cmd` と Python で書く。`.ps1` を前提にしない。
  PowerShell は使わない。どうしても必要なときはインラインの `-Command` に限定する。
  ビルドはエアギャップ外の Windows で行うため、この制約の対象外とする。
  ビルド入口は `scripts\build.ps1` とし、`scripts\build.cmd` から呼ぶ。

### C-04 アプリ実行制御

- AppLocker、WDAC、SmartScreen が、LocalAppData からの実行を拒否することがある。
- Defender ASR の「流通量ルール」は、自前ビルドの exe を未知としてブロックする。
- **設計:** 独自の `.exe` を作らない。キット同梱の署名済み Python を起動体にする。
  配布物は `.cmd`、`.py`、`.json`、`.zip` に限定する。
  必要なら情シスに `EDGEAI_HOME` と `SituationBoard` のパス許可を依頼する。

### C-05 Mark of the Web

- 共有フォルダ経由の zip に MOTW が付くことがある。
- 展開後の `.py` や `.cmd` が SmartScreen で止まる可能性がある。
- **設計:** 配布元で `Unblock-File` 相当を行う。利用者向け手順に
  「プロパティからブロックの解除」を入れる。zip 内のファイルにも MOTW が伝播するため、
  展開後に一括で解除する選択肢を用意する。

### C-06 プロファイルとデータの永続性

- ローミング、リダイレクト、OneDrive、共有 PC、必須プロファイル、UWF の可能性がある。
- **設計:** データは `%LOCALAPPDATA%\SituationBoard\data`。
  `%USERPROFILE%\Documents` と OneDrive は使わない。
  永続性が保証されない環境では、起動時に警告を出す。

### C-07 ネットワーク

- インターネットなし。`pip`、`npm`、`apt`、`docker pull` は使えない。
- 社内 LAN の API と共有フォルダだけが到達可能。
- **設計:** 依存はリリース zip に同梱する。実行時にパッケージを取得しない。
  AI は LAN の OpenAI 互換 API だけを使う。届かなければ AI を無効にする。

### C-08 Office Classic のみ

- 新 Outlook（`olk.exe`）には COM の面がない。
- Copilot がない。Microsoft の要約機能は使えない。
- **設計:** Outlook Classic を前提にする。新 Outlook しかない環境は対象外と明記する。
  Copilot の代替として、分類、チェーンメール分割、1日/1週間要約をローカルで行う。

### C-09 Outlook COM

- Outlook が起動していないと COM に到達しない。
- Object Model Guard が、本文の読み取りや送信の呼び出しで確認を出すことがある。
- COM は STA。スレッドの初期化が必要。
- 大量のアイテムを列挙すると遅い。`Restrict` と `Sort` で絞る。
- **設計:** COM は別プロセスに隔離する。サーバから直接呼ばない。
  タイムアウトを設け、失敗したら最後のスナップショットを出す。
  送信系は実装しない。下書き作成は `Display()` までで、明示操作のときだけ行う。

### C-10 ポータブル Python

- client-setup の Python は 3.14.7。`outlook_mcp` 0.1.1。`pywin32` は site-packages に含まれる。
- ユーザー site を読むと、導入先の古いパッケージが混ざる。
- コンソールスクリプトの `.exe` が起動しないことがある。
- **設計:** `PYTHONNOUSERSITE=1` を必ず設定する。`python -m` で起動する。
  依存はリリースに同梱し、`pip` を使わない。
  client-setup がある人はその Python を使う。
  ない人には、client-setup と同じ Python 3.14.7 と pywin32 の一部を
  `standalone` 版の runtime として同梱する。
  runtime は `runtime.json` に固定し、起動のたびに `python` を探さない。
  ユーザー環境変数とマシン環境変数は変更しない。

### C-10a 環境変数の共有

- client-setup と SituationBoard は、同じ PC で `EDGEAI_HOME` を共有し得る。
- 片方が `EDGEAI_HOME` を書き換えると、もう片方の Python の場所が変わる。
- `PYTHONPATH` や `PYTHONHOME` が親プロセスから入ると、別の site-packages を読む。
- **設計:** `EDGEAI_HOME` は両方の版で読む。
  standalone も `%EDGEAI_HOME%\bin\python\python\python.exe` を使う。
  既に Python があれば複写せず再利用する。
  共通キット 33 以降の `edgeai-common-v1\python-path.txt` が指す Python を使えるときは、先にそれを選ぶ（ADR-0198）。
  選んだ Python は `runtime.json` に固定する。
  `launcher.cmd` は `setlocal` の中で `SB_*` と `PYTHON*` を設定する。
  通常は `setx`、レジストリ、システム PATH を使わない。
  初回設定で同意したときだけ、未設定の `EDGEAI_HOME`、`LAN_LLM_*` を
  `HKCU\Environment` に書く。既存値は上書きしない。
  削除は `configure.cmd --clear-user-env` で行う。
  `PYTHONPATH` はアプリの `src` だけにし、親の値を足さない。
  `REDMINE_*`、`GITLAB_*`、`LAN_LLM_*` は、設定ファイルに値が無いときだけ読む。

### C-11 キットの更新

- キットの Python や `outlook_mcp` が更新されると、内部 API が変わる可能性がある。
- **設計:** `outlook_mcp` の版を固定する。直接 import する関数を最小限にする。
  壊れたときのために、COM 呼び出しを `connectors/outlook_com.py` に切り出すフォールバックを持つ。

### C-12 共有フォルダ配布

- 共有フォルダは読み取り専用のことがある。書き込みは LocalAppData だけ。
- 共有フォルダが信頼できるとは限らない。zip の差し替えは攻撃面になる。
- **設計:** 更新マニフェストに SHA-256 を入れる。必要なら署名を足す。
  展開先はバージョン別ディレクトリにし、実行中のリリースを消さない。

### C-13 ローカル HTTP サーバ

- ブラウザから Outlook を開くには、ローカルの中継が必要。
- `127.0.0.1` にバインドする。共有 PC では他ユーザーから見える可能性がある。
- **設計:** `127.0.0.1` のみ。起動ごとのトークンを URL と Cookie に付ける。
  CORS を無効にする。任意の COM 操作を受け付けない。

### C-14 メールの HTML

- メールの HTML には、追跡画像、スクリプト、外部参照が含まれる。
- **設計:** 本文はプレーンテキストだけを使う。HTML は描画しない。
  画像は取得しない。リンクは文字として表示し、自動で開かない。

### C-14a 既定ブラウザ

- 社内 PC の既定ブラウザは Edge とは限らない。Office Classic では Internet Explorer 11 のことがある。
- IE11 には `fetch`、`Promise`、`URLSearchParams` が無い。
- **設計:** `app.js` に `XMLHttpRequest` の `fetch` 互換関数と最小の Promise を入れる。
  `URLSearchParams` と `URL` は使わない。外部 CDN は使わない。
  モダンブラウザではネイティブの機能を使う。

### C-15 Outlook の下書き作成

- `Reply()` と `Display()` は、Object Model Guard の対象になることがある。
- `Send()` は取り消せない。`ReplyAll()` は宛先を広げる。
- **設計:** 下書き作成は明示操作のときだけ行う。`Send()` を実装しない。
  既定は `Reply()`（送信者のみ）。`ReplyAll()` はユーザーが Outlook で選ぶ。
  失敗したら本文をコピーできる状態にし、ログに本文を残さない。

### C-16 予定表の COM

- 予定表も Outlook の COM を使う。ハングと Guard のリスクはメールと同じ。
- 繰り返し予定、終日予定、共有予定表の扱いが機種で変わる。
- Teams の参加 URL を直接返す COM のプロパティは無い。本文に埋め込まれた URL を読む必要がある。
- **設計:** 今日から7日先まで読む。件名、時刻、終日、場所、予定の状態、Teams の参加 URL、
  件名の明示番号だけ保存する。主催者、参加者全員、添付は保存しない。
  本文は Teams の参加 URL の抽出にだけ読み、保存しない。非公開・機密は本文を読まない。
  URL は `https` と許可ホストだけを採用し、明示クリックで開く。自動では開かない。
  作成、変更、削除、招待はしない。

### C-17 ローカルの仕事層

- 作業単位と下書きは、会社のメール内容を含む。
- LocalAppData が消える環境では、仕事の記録も消える。
- **設計:** 作業単位は無期限、下書きは90日。週次で `backups` に DB をコピーする。
  共有フォルダにデータを置かない。会社を離れるときの扱いを事前に決める。

### C-18 組織の AI 基盤との接続

- 組織の AI 基盤は組織のサーバ側にある。エアギャップ先から届くとは限らない。
- 自動同期を前提にすると、どちらが正しいか分からなくなる。
- **設計:** URL リンクから始める。届かない場合はリンクを無効にせず、理由を表示する。
  メール本文を自動で送らない。ユーザーが明示したときだけエクスポートする。

## 5. 設計への影響（まとめ）

| 制約 | 設計の決定 |
|---|---|
| 管理者権限なし | LocalAppData のみ。サービスなし。`.cmd` 起動 |
| PowerShell 制限 | 配布先は `.cmd` と Python。`.ps1` なし。ビルド機は `build.ps1` 可 |
| 実行制御 | 独自 exe なし。キットの Python を再利用 |
| ネットなし | 依存同梱。更新は共有フォルダ |
| Office Classic | Outlook COM。新 Outlook は対象外 |
| COM の不安定さ | 別プロセス、タイムアウト、最後のスナップショット |
| 共有 PC | localhost + 起動トークン |
| メールの機密 | メタデータ優先。本文は抜粋のみ。ログに残さない |
| 下書き作成の Guard | `Display()` まで。失敗時はコピーに落とす。`Send()` なし |
| 予定表の COM | 読むだけ。7日先まで。書き込みなし |
| 仕事層の保存 | LocalAppData。作業単位は無期限、下書きは90日。週次バックアップ |
| 組織の AI 基盤不達 | リンクは残し、理由を表示。自動同期なし |
| 更新の失敗 | バージョン別ディレクトリ、`current.txt`、ロールバック |

## 6. 実機確認チェックリスト

Phase 1 の前に、1台で次を確認する。

1. どちらの版でも `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe -V` が 3.14.7 を返す。
   standalone は `runtime.json` の `python` も同じ場所を指す。
2. 使う Python で `python -c "import win32com.client; print('ok')"` が通る。
3. `runtime.json` の `source` が `client-setup` または `bundled` になっている。
4. Outlook Classic を起動し、受信トレイの直近1件の件名と受信時刻を読める。
5. 同じ1件の `Body` を読める。Guard が出たら、表示内容と許可の結果を記録する。
6. 送信済みアイテムを `olFolderSentMail`（既定フォルダ）で取れる。
7. 5回連続で取得し、各回の所要時間と例外を記録する。
8. AI の `GET /v1/models` に4秒で到達するか確認する。
9. 共有フォルダの `latest.json` と2つの zip を読めるか確認する。
10. zip を `%TEMP%` にコピーし、SHA-256 を確認して展開できるか確認する。
11. 展開した `.cmd` が実行できるか確認する。
12. `shell:startup` にショートカットを置けるか確認する。

結果は GitHub の issue に追記する。
実データの値は書かない。可否とエラーコードだけを書く。

## 7. 判断が必要なもの

- AI エンドポイントの URL とモデル名（会社側の設定。リポジトリに書かない）
- 共有フォルダの場所と、誰が zip を公開するか
- 更新マニフェストに署名を付けるか
- 複数アカウントと共有メールボックスを対象にするか
- 本文の保持期間と、要約に送る範囲
- スタートアップとタスクスケジューラの利用可否
- 会社として配布するか、個人の手元だけで使うか

これらは GitHub の issue で管理する。
