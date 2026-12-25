---
status: active
type: reference
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---
# 起動、終了、更新の仕様

## 1. 適用範囲

この文書は、Windows の標準ユーザーが SituationBoard を起動し、終了し、更新するときの仕様を定める。
対象はエアギャップ先のクライアントと、開発機の Windows とする。
管理者権限は使わない。
画面は Edge か Chrome のアプリウィンドウで開く（ADR-0111）。
WebView2 と pywebview は、この仕様では使わない。
更新は利用者が明示的に始める手動更新とし、署名なしの自動更新は行わない（ADR-0113）。
この仕様は実装した。
Windows 実機での Edge のウィンドウ終了と、エアギャップ先での動作は未確認である。
実装の現在地は [implementation.md](implementation.md) に置く。

## 2. 実装状況

| 項目 | 実装 |
|---|---|
| 日常の起動 | `SituationBoard.cmd` とショートカットは `pythonw` を使う。既存の共有環境に `pythonw` がない場合、起動コマンドは同じ場所の `python` を使う |
| ウィンドウを閉じる | ランチャーがサーバを止める |
| 二重起動 | ランチャーが版を比べ、違えば古い版を止める。同じ版は既存の URL を開く |
| `instance.json` | PID、版、URL を持つ |
| セットアップと更新 | 検証後に古い版を止め、必要なら起動し直す |
| 起動失敗 | ダイアログとログで知らせる |
| 版数 | 設定画面の「このアプリについて」に出す |

## 3. 用語

- **ランチャー**: サーバを子プロセスで起動し、アプリウィンドウの終了を待つプロセス。
- **サーバ**: その版の `run.py serve` で動くローカル HTTP サーバ。
- **アプリウィンドウ**: Edge か Chrome の `--app` で開くウィンドウ。
- **現在の版**: `current.txt` に書かれた版。
- **起動中の版**: `instance.json` に書かれた版。

## 4. 通常の起動

利用者はデスクトップかスタートメニューのショートカットを1回押す。
ショートカットは `pythonw.exe` と `launcher.py` を直接指す。
`SituationBoard.cmd` は手動起動と障害調査のために残す。

ランチャーは次の順に動く。

1. `current.txt` から現在の版を読む。
2. `instance.json` を読む。
3. 起動待ちのスプラッシュを出す。Tk が使えない環境では出さない。
   初回の案内「初回は数分かかることがあります」は、`logs\first-run.json` がないときだけ出す。
   2回目以降は「起動しています」と経過時間だけを出す。
4. 起動中のサーバがないときは、サーバを子プロセスで起動する。
5. サーバが `instance.json` に URL を書くまで待つ。待ち時間の上限は 300 秒で、`launcher.py --timeout` で変えられる。起動時の再構築はメールの件数に比例して数分かかるため、20 秒では打ち切らない。
6. Edge か Chrome の `--app` で URL を開く。
7. アプリウィンドウが閉じるまで待つ。
8. サーバを止める。
9. `instance.json` とロックが消えたことを確認して終了する。

サーバの標準出力と標準エラーは `logs\startup.log` に上書きで残す。
画面のない `pythonw` でも、起動に失敗した理由を後から読める。
初回起動の持ち帰りログを作ったときだけ、サーバは `初回ログ（持ち帰り）:` と zip のパスを表示する。
`logs\first-run.json` がある2回目以降は表示しない。

サーバの起動に失敗したときは、ランチャーはアプリウィンドウを開かない。
理由をログに書き、ダイアログで知らせる（7章）。

## 5. 二重起動

ランチャーは自分のロックを持つ。
2つ目のランチャーが起動したときは、負けた側が既存の URL を開いて終了する。
サーバを2つ起動しない。

起動中の版が現在の版と同じときは、既存のアプリウィンドウを開く。
可能なら Win32 の `SetForegroundWindow` で前に出す。
前に出せないときも、新しいサーバを起動しない。

ただし、ランチャー自身のロックを取れたのに同じ版のサーバが動いている場合は、
前のランチャーが残した管理外のサーバとみなす。
このときは終了 API でそのサーバを止め、`instance.json` と `instance.lock` を片付けてから、
ランチャー管理下で起動し直す。

起動中の版が現在の版と違うとき、または `instance.json` に版がないときは、古い版とみなす。
ランチャーは古いサーバを止め、ロックが外れるまで待ってから新しい版を起動する。

古いサーバを止める順序は次のとおりとする。

1. 起動トークン付きの `POST /api/shutdown` を送る。
2. サーバが終了するまで待つ。
3. 終了しないときは、PID と実行ファイルを確認してからプロセスを終了する。
   プロセスを終了したあとは、`instance.json` と `instance.lock` を片付ける。
   ロックは OS のロックを取得できることを確かめてから消し、動いている別インスタンスのロックは消さない。
4. それでも止まらないときは、更新を中止し、現在の版を変えない。

終了 API を持たない版から更新するときは、3 のフォールバックを使う。
PID が同じデータ置き場のサーバだと確認できないときは、プロセスを止めない。

## 6. 終了

アプリウィンドウを閉じたとき、ランチャーはサーバを止める。
ランチャーは `POST /api/shutdown` を送り、最大5秒待つ。
5秒以内に終了しないときは、サーバの子プロセスを終了する。
停止 API と子プロセスの終了のどちらでも、終了後に `instance.json` と `instance.lock` が残っていないことを確認する。
子プロセスの終了を待てないときは、`instance.json` とロックを消さない。
ランチャーが例外で終わるときも、起動したサーバを止めて同じ後始末をする。
終了時には `lifecycle-history.jsonl` に `launcher_exit` を1件残す。
`result` は後始末に成功すれば `clean`、残ったものがあれば `leftover` とし、
`child_exited`、`orphan_replaced`、`instance_present`、`instance_lock_present`、
`shutdown_request_present`、`launcher_lock_present`、`cleanup_ok` の真偽値を付ける。
ランチャーは Windows の Job Object にサーバとアプリウィンドウを割り当てる。
サーバは `index.html` の JS と CSS の参照に起動ごとの nonce を付け、同じ版を起動し直してもブラウザが古いファイルを使わないようにする。
ランチャーが強制終了したときも、残った子プロセスを道連れにする。
Job Object で強制終了した場合はサーバの後始末が走らないため、次回起動時に死んだ `instance.json` と取得できる `instance.lock` を片付ける。

ブラウザで画面を開くときは、アプリウィンドウのプロセスを追える場合も、画面の heartbeat を併用する。
Edge などのプロセスが残ったり、既定のブラウザへフォールバックしてプロセスを追えなくなったりしても、閉じたあとにサーバが残らないようにするためである。
画面は10秒ごとに `POST /api/heartbeat` を送る。
画面を閉じるときは `navigator.sendBeacon` で `/api/leave` を知らせる。
最後の画面から離れて3秒たったらサーバを終了する。
最小化されてブラウザがタイマーを間引いても、誤って終了しにくいよう、最後の heartbeat から180秒を過ぎたときもサーバを終了する。
複数のウィンドウが開いているときは、最後の1つが閉じるまで止めない。

`open_browser_on_start=false` のときは、ランチャーはアプリウィンドウを開かない。
ランチャーはサーバの終了まで待ち、停止は `stop.cmd` で行う。
`stop.cmd` は `POST /api/shutdown` を送り、失敗したら PID を確認して終了する。

## 7. 起動失敗

ランチャーはサーバの起動失敗を受け取る。
`pythonw` の標準エラーは残らないため、ランチャーがログへ書き、`MessageBox` で理由とログの場所を出す。
ダイアログには URL と起動トークンを出さない。
ログの場所は `%LOCALAPPDATA%\SituationBoard\logs` のような固定の案内にする。
リポジトリと持ち帰りログには実パスを書かない。

## 8. 更新とセットアップ

更新とセットアップは、新しい版の検証が終わるまで古い版を止めない。
順序は次のとおりとする。

1. 新しい版を別のディレクトリに配置する。
2. manifest、runtime、自己点検を確認する。
3. 古い版を止める。
4. `current.txt` を切り替え、検証した配布物から起動・更新ツールを入れ替える。
5. 元が起動していたときだけ、新しい版を起動する。同じ版の起動中や `--no-restart` の指定時は省略する。
6. 起動コマンドの終了コード、起動中のプロセス、`/versionz` の応答を確認する。
   新しい版の応答を最大300秒待つ。画面を開けたかは別途 `window` の記録で確認する。

古い版を止められないときは、更新を中止し、`current.txt` を変えない。
`current.txt` の切り替えに失敗したときは、`current.txt` を戻し、止めた版を起動し直す。
元が起動していないときは、セットアップの後でもアプリを起動しない。
自動処理のために、再起動しないフラグを用意する。

更新中に古いサーバが止まると、古いランチャーはウィンドウを閉じて終了する。
新しい版は、元が起動していたときだけ起動する。

ランチャーは、サーバと画面を Job Object に入れて管理する。
Job の制限は `KILL_ON_JOB_CLOSE` と `BREAKAWAY_OK` の両方にする。
画面からの更新と再起動は `CREATE_BREAKAWAY_FROM_JOB` を付けて Job の外で起動する。
これにより、古いサーバの停止で古いランチャーが Job を閉じても、更新処理と新しい画面は終了しない。

0.1.85 までの更新ツールは、更新先の起動ツールを取り込まない。
修正版の ZIP を展開し、画面を閉じてから展開先の `setup.cmd` を一度実行する。
同じ版でもツールを更新できる。導入済みの `update.cmd` だけでは直らない。

再起動に失敗した場合、導入済みの新版は保持する。
`lifecycle-history.jsonl` の `start` と持ち帰りログの `airgap.update` を確認する。
`restart_failed` は起動コマンドの失敗、`restart_timeout` は起動確認の時間切れを示す。
いずれも手動起動を試せる。手順は[トラブル対処](../guides/troubleshooting.md)に記す。

## 9. `instance.json`

`instance.json` は、同じデータ置き場で動くサーバの情報を持つ。
ファイルは利用者だけが読めるようにする。

```json
{"pid": 1234, "version": "0.1.52", "url": "http://127.0.0.1:8765/?token=..."}
```

- `pid`: サーバのプロセス ID。
- `version`: 起動中の版。古いファイルにはない。
- `url`: 起動トークンを含む URL。

`version` がないファイルは「版不明」として古い版とみなす。
URL と起動トークンは、ログ、例外メッセージ、画面に出さない。

## 10. HTTP の契約

### 10.1 終了

`POST /api/shutdown` は、起動トークンを持つ要求だけを受け付ける。

- `Host` は `127.0.0.1` か `localhost`。
- `Origin` があるときは、同じポートのローカルだけ。
- `X-SituationBoard-Token` か `sb_token` Cookie を要求する。
- 成功は `202`。
- 認証失敗は `401`。
- Host と Origin の失敗は `403`。
- `GET` では受け付けない。
- 応答本文に URL とトークンを入れない。

### 10.2 生存確認

`POST /api/heartbeat` は、画面が開いていることを知らせる。
起動トークンを持つ要求だけを受け付ける。
本文には画面ごとの識別子を入れ、サーバは最後に聞いた時刻を画面ごとに持つ。
識別子はランダムな値とし、件名、本文、宛先を含めない。

## 11. 版数とショートカット

設定画面の「このアプリについて」に現在の版数を出す。
版数は `/data.js` の `meta.version` を使う。
画面の文言は `docs/reference/ui-text-guidelines.md` に従う。

スタートメニューとデスクトップに `SituationBoard.lnk` を作る。
ショートカットは `pythonw.exe` と `launcher.py` を直接指し、コンソールを出さない。
作業ディレクトリは `%LOCALAPPDATA%\SituationBoard` とする。
説明は「SituationBoard を開く」とする。
管理者権限は使わない。
アイコンは Edge か Chrome の既存の実行ファイルを使い、新しい画像を必須にしない。
どちらも無いときは `pythonw.exe` のアイコンを使う。

## 12. ログとプライバシー

起動、終了、更新のログには、版、結果、理由コード、待ち時間、ウィンドウの開き方、終了時の後始末の真偽値だけを残す。
URL、起動トークン、実パス、件名、本文、宛先は残さない。

理由コードの候補は次のとおりとする。

- `same_version`
- `version_mismatch`
- `version_unknown`
- `stale_instance`
- `shutdown_failed`
- `restart_failed`
- `window_opened`
- `window_closed`
- `heartbeat_timeout`
- `shutdown_requested`
- `server_stopped`
- `window_failed`
- `launcher_busy`
- `storage_failed`
- `server_start_failed`
- `stop_failed`
- `launcher_exception`

ログの項目を増やすときは、`docs/reference/log-schema.md` と `docs/reference/airgap-log.md` を先に更新する。

## 13. 非目標

- Windows サービスとして常駐しない。
- トレイに残す形は作らない。
- WebView2 と pywebview を主経路にしない。
- 署名なしの自動更新を行わない。
- 追加の runtime を要求しない。
- ウィンドウを閉じた後も処理を続けない。

## 14. 関連

- ADR-0137: アプリの寿命をランチャーが持ち、終了と更新の入れ替えを自動にする
- ADR-0111: Edge のアプリウィンドウを優先し、アプリ化フレームワークは今は採用しない
- ADR-0113: 更新は手動・署名なしから始め、署名は別に決める
- `docs/reference/implementation.md`
- `docs/guides/getting-started.md`
- `docs/guides/airgap-deploy.md`
- `docs/guides/troubleshooting.md`
