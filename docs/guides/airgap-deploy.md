---
status: active
type: guide
owner: torinky
updated: 2026-12-25
applies_to: v0.1.93
supersedes: []
superseded_by: null
---

# エアギャップ先への展開手順

> 対象: Windows のエアギャップ先クライアント（標準ユーザー、Office Classic、Copilot なし）
> 配布物の作り方は [release.md](release.md) を正本とする。

**0.1.85 以前からの移行、または更新後に画面が戻らない場合**　0.1.86 以降でも自動更新だけを続けた環境では旧ツールが残る。　ボードを閉じ、0.1.93 の ZIP を空のフォルダーに展開する。`setup.cmd` を一度実行し、再起動に必要なツールを更新する。既存の設定とデータは残す。

## 1. 目的

SituationBoard を、インターネットにつながっていない Windows クライアントへ持ち込み、管理者権限なしで動かす。
配布は client-setup と同じ考え方にする。

- 2種類の zip を共有フォルダに置く。
- 管理者権限を使わず、導入先でダウンロードしない。
- ZIP の SHA-256 を、展開前に対応する `.sha256` と照合する。
- 導入先の `site` と `data` は更新で消さない。
- 不具合のときはログ zip を持ち帰る。zip には `airgap-setup.json`、`airgap-latest.json`、`airgap-history.jsonl` が入る。

## 2. 配布物

| 品目 | 説明 |
|---|---|
| `situation-board-<版数>-client-setup.zip` | アプリ本体。client-setup の Python を使う |
| `situation-board-<版数>-standalone.zip` | アプリ本体と Python runtime。client-setup がなくても動く |
| `situation-board-<版数>-<profile>.sha256` | それぞれの zip の SHA-256 |
| `latest.json` | 版数、2つの zip、SHA-256、サイズ、事前検査の結果 |

`latest.json` は共有フォルダの更新確認に使う。
「設定」の「更新」から版を確認する。更新は本人が確認して開始する。

共通キットと一緒に配るときは、先に共通キットの導入を済ませる。
新規端末で共通キットの `standalone` を使う場合、SituationBoard は `client-setup` を選ぶ。
共通キットの前提がすべてそろった端末では両方とも `client-setup` を選べる。
共通キットを使わず Python もない端末では SituationBoard の `standalone` だけを使う。
2つの `standalone` を重ねて導入しない。

共通キット 33 以降がある端末では、どちらの版もキットの Python を共用する。
入口は `%EDGEAI_HOME%\edgeai-common-v1\python-path.txt` である。

`EDGEAI_HOME` を変更した場合は、その直下の `bin\python\python\python.exe` と pywin32 を確認する。
既定の配置は次の表を使う。

| 確認 | 渡すもの |
|---|---|
| `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` がある | `client-setup` 版 |
| ない、または client-setup を入れられない | `standalone` 版 |

迷ったときは、先に `client-setup` 版の `setup.cmd` を試す。
Python が見つからないと表示されたら、`standalone` 版へ切り替える。
`standalone` 版を全員に配らない。容量と実行許可の確認が増えるためである。

## 3. Phase 0: 配布物を作る（接続環境）

配布物は、エアギャップ外の Windows マシンで作る。
導入先では作らない。
ビルド機では `.ps1` を使ってよいが、配布物の中では `.ps1` を前提にしない。

Windows のビルド機では `scripts\build.cmd` を使う。既定は client-setup と standalone の両方である。
client-setup が `%LOCALAPPDATA%\EdgeAI` にある場合は、zip を指定しない。

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile standalone
```

`build.cmd` は `build.ps1` を呼び、runtime を作ってから `scripts\package.py` を実行する。
`package.py` はテストと `compileall` を通し、全ファイルの SHA-256 を `manifest.json` に書く。
`--skip-tests` は開発中の確認用である。出荷には使わない。
`manifest.json` の `precheck.tests` が偽の品は、受入に使わない。
パッケージの構成と確認の詳細は [release.md](release.md) を正本とする。

Linux / macOS ではテストと文書検査だけを行う。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests && python3 scripts/check_mock.py && python3 scripts/check_ui_text.py && python3 scripts/check_ui_state.py && python3 scripts/docs_check.py && python3 scripts/check_harness.py && python3 scripts/check_windows_constraints.py
```

確認は `dist/latest.json` と `dist/*.sha256` で行う。

## 4. Phase 1: 共有フォルダへ置く

共有フォルダの決められた場所へ、次の5点を置く。

```text
situation-board-<版数>-client-setup.zip
situation-board-<版数>-client-setup.sha256
situation-board-<版数>-standalone.zip
situation-board-<版数>-standalone.sha256
latest.json
```

`latest.json` は最後に置く。
zip とハッシュが揃う前に `latest.json` が更新されると、古い zip を新しい版と誤認する。

会社の配布ルールがある場合は、そのルールを優先する。
署名や許可申請が必要な場合は、情シスの手順に従う。

## 5. Phase 2: 導入先へ持ち込む

1. 渡す profile を決める。client-setup の Python があれば `client-setup`、なければ `standalone`。
2. zip を任意の作業フォルダへコピーする。
3. zip の SHA-256 を、配布元の `.sha256` と照合する。

Windows では次で確認できる。

```bat
certutil -hashfile situation-board-0.1.34-client-setup.zip SHA256
certutil -hashfile situation-board-0.1.34-standalone.zip SHA256
```

4. zip を右クリックしてプロパティを開き、ブロックの解除があれば外す。
5. zip を `C:\Temp\situation-board-<版数>-<profile>` のような短い作業フォルダへ、「すべて展開」で展開する。
   前回展開したフォルダへ重ねて展開しない。重ねると、前回欠けたファイルが残る。
6. zip の中から直接 `setup.cmd` を実行しない。

standalone は展開後に約45MBを使う。
空き容量を確認する。
インストール後は `%LOCALAPPDATA%\EdgeAI\bin\python` にも同じだけ使う。
client-setup が既にある PC では、その Python を再利用するため二重に増えない。

### 5.1 配布先の更新先を変える

拠点ごとに共有フォルダが違うときや、次の版で更新先を変えるときは、
**配布する zip の中に** `update-manifest.txt` を入れる。
利用者へ渡すのは zip 1つでよい。設定のための別ファイルは配らない。

#### 配布用 zip を作る

1. 公式 zip の SHA-256 を確認し、`.sha256` と照合する。

```bat
certutil -hashfile situation-board-<版数>-<profile>.zip SHA256
```

2. 空のフォルダへ展開する。古いフォルダへ重ねて展開しない。
3. `setup.cmd` の隣に `update-manifest.txt` を置く。
4. フォルダの中身を再圧縮し、公式と違う名前にする。

```text
situation-board-<版数>-<profile>-site.zip
```

5. 新しい zip の SHA-256 を計算し、配布台帳に記録する。

```bat
certutil -hashfile situation-board-<版数>-<profile>-site.zip SHA256
```

6. 1台で `setup.cmd` を実行し、設定が入ったことを確認する。

```bat
findstr /c:"manifest" "%LOCALAPPDATA%\SituationBoard\site\config.json"
%LOCALAPPDATA%\SituationBoard\update.cmd
```

`update.cmd` は版と SHA-256 を表示したあと確認を求める。最後は `n` で中止してよい。
7. 同じ zip を他の PC へ配る。

```text
\\fileserver.example.invalid\share\situation-board\latest.json
```

- 1行だけ書く。空行と `#` で始まる行は無視する。
- UTF-8 で保存する。メモ帳の既定でよい。
- UNC か絶対パスを書く。相対パスは `site\` 基準になる。
- フォルダを指すと、その中の `latest.json` を読む。
- `%VAR%` は保存時に展開せず、更新時に展開する。

利用者は今までどおり zip を展開し、`setup.cmd` を実行するだけでよい。
`site\config.json` を手で編集しない。
初回導入と、版が上がるときに `update.manifest` へ反映される。
同じ版で反映し直すときは `setup.cmd --apply-site` を使う。
前の版へ戻すときは反映しない。

`setup.cmd` は `manifest.json` に載っているファイルだけを照合する。
追加した `update-manifest.txt` は照合の対象外なので、再圧縮しても導入できる。
`install.py` がこのファイルを読み、`site\config.json` の `update.manifest` に入れる。
`update-manifest.txt` はアプリの release には複写されない。

再圧縮するときは、次の点に注意する。

- `app\config\site.example.json` など、既存のファイルを書き換えない。
  書き換えると `manifest.json` の SHA-256 と合わず、導入が止まる。
- 公式 zip を上書きしない。必ず別名で作る。
- 公式の `.sha256` を配らない。配布用 zip の SHA-256 を別に記録する。
- 初回配布用の zip は、更新共有の `latest.json` には登録しない。
  更新にも使う場合は、`latest.json` の `size` と `sha256` を新しい zip に合わせて作り直す。
- 拠点ごとに更新先が違うときは、拠点ごとに zip を作る。
  同じ `latest.json` で同じ profile と版数の zip を複数持つことはできない。

`update.cmd` で更新するときは、`latest.json` と同じフォルダに
`update-manifest.txt` を置く。パッケージ側より優先される。
これは利用者へ配るファイルではなく、共有フォルダ側の設定である。
古い共有に1ファイル置けば、そこから更新する PC の次回の更新先をまとめて変えられる。
現在の更新は古い共有から行うため、新しい共有を先に用意する。
切り替えが終わったら、古い共有のファイルを消すか、同じ場所を指したままにする。

1台だけ変えるときは、次のどちらかを使う。

```bat
%LOCALAPPDATA%\SituationBoard\update.cmd --set-manifest \\fileserver.example.invalid\share\situation-board\latest.json
setup.cmd --set-manifest \\fileserver.example.invalid\share\situation-board\latest.json
```

どちらもインストールせず、`update.manifest` だけを変える。
変更前の設定は `site\config.json.bak-<日時>` に退避される。

設定が不正なときは、1ファイルも複写する前に止まる。
画面とログには共有パスを出さない。
`logs\install-*.json` の `site_update_manifest` で、反映の有無と SHA-256 の先頭だけを確認できる。

## 6. Phase 3: 導入

展開したフォルダで `setup.cmd` を実行する。
管理者権限は要らない。

```bat
setup.cmd
```

`setup.cmd` は `install.cmd` を経由して `install.py` を呼ぶ。
配布種別は `profile.json` で決める。`runtime` フォルダの有無では決めない。
standalone を展開したフォルダへ client-setup を重ねて展開しても、残った `runtime` は使わない。
`install.py` は次を行う。

1. `manifest.json` と `profile.json` を読む。
2. manifest に載っている全ファイルの SHA-256 を照合する。
3. standalone は `runtime-manifest.json` で runtime の全ファイルも照合する。
4. 不一致、欠落、パス脱出があれば、1ファイルも複写せずに止まる。
5. `%LOCALAPPDATA%\SituationBoard\releases\<版数>\app` へ複写する。
6. 共通キットの `%EDGEAI_HOME%\edgeai-common-v1\python-path.txt` が指す Python を使えるときは、それを共用する。
   共用する Python には何も書かず、`.pyc` は `%LOCALAPPDATA%\SituationBoard\pycache` に置く。`--force` でも置き換えない。
   使えないときは次へ進む。
   standalone は `runtime\bin\python` を `%LOCALAPPDATA%\EdgeAI\bin\python` へ複写する。
   既に `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` があれば複写せず再利用する。
   `%LOCALAPPDATA%\SituationBoard\runtime` には置かない。
   再利用する Python は、win32com を読み込め、3.10 以上であることを確かめる。
   確かめられないときは導入を止める。`--force` を付けると同梱の Python に置き換える。
   `PATH` 上の `python` は使わない。使うのは同梱の Python か、`%EDGEAI_HOME%` 配下の Python だけである。
7. `site\config.json` が無ければ `app\config\site.example.json` から作る。
   `app.data_dir` と `logging.dir` は導入先の `data` と `logs` に固定する。
   `environment.edgeai_home` と `environment.python` は、実際に使う共有 Python を指す。
8. `data`、`logs`、`tools`、`runtime.json` を作る。
9. `current.txt`、`launcher.cmd`、`rollback.cmd`、`verify.cmd`、`configure.cmd` を書く。
10. 自己点検を実行する。自己点検は設定のコピーを使い、`ai.enabled=false`、
    `sources.outlook.mode=dummy` にする。実メールと AI は呼ばない。
11. 結果を `logs\install-<日時>.json` と `install-history.jsonl` に残す。
12. 初回だけ `configure.cmd` を呼び、Outlook、顧客・社内・チーム・パートナーの見分け方、AI の設定を対話で聞く。
    自分のメールとチームのメールは、Outlook の複数宛先をそのまま貼り付けられる。

`setup.cmd` は次の順に進捗を出す。

```text
Package: standalone - Python bundled
[1/5] 配布物を確認しています: standalone（Python 同梱）
       場所: <展開したフォルダ>
       <n> ファイルの SHA-256 を確認しました
       runtime <m> ファイルの SHA-256 を確認しました
[2/5] アプリとランタイムを複写しています: <導入先>\releases\<版数>
[3/5] 設定とデータの場所を用意しています
       Python: 同梱の 3.14.7 を複写しました（<k> ファイル複写、pywin32 311）
[4/5] 自己点検をしています（実メールとAIは呼びません）
  自己点検: 環境確認（簡易）
  自己点検: ダミーデータで表示を作成
[5/5] 起動用ファイルを書いています
```

既存の Python を使うときは `Python: 既存の 3.14.7 を再利用します（複写なし、pywin32 311）` と出る。
client-setup では `Python: 共有の 3.14.7 を再利用します（複写なし）` と出る。
共通キットの Python を使うときは `Python: 共通キットの 3.14.11 を共用します（複写なし、pywin32 311）` と出る。
配布種別と Python の扱いは、この行で見分ける。

環境確認が時間切れでも、ダミー表示の作成は続行する。
インストールの成否は、ダミー表示の作成が成功したかで決める。

完了すると、次のように表示される。

```text
SituationBoard 0.1.55 を導入しました。
  起動: <導入先>\launcher.cmd
  再設定: <導入先>\setup.cmd --configure
  ログ: <導入先>\logs
```

`setup.cmd` は、Explorer から実行したときに結果を読めるよう、終了前に一時停止する。
自動化で止めたくないときは、環境変数 `SB_NO_PAUSE=1` を付けて実行する。

設定案内では、Outlook を使うか、AI を使うか、接続先とモデルIDを聞く。
わからない項目は Enter で既定値を使える。
既存設定は `config.json.bak-YYYYmmdd-HHMMSS` に退避される。
設定案内はネットワークへ接続しない。AI の接続確認は起動後の `AI調整` で行う。

設定案内の最後に、表示データとAIキャッシュを初期状態に戻すか聞く。
既定は `N` で、メール、設定、ログは消えない。
`y` を選ぶと、`data/view.json`、`data/ai-cache.json`、`data/ai-profile.json` を
`data/reset-YYYYmmdd-HHMMSS/` へ移動する。削除はしない。

同じ版をもう一度実行したときは、複写を飛ばし、設定案内を開かない。
`SituationBoard 0.1.55 を確認しました（変更はありません）。` と表示して終わる。
設定案内を開きたいときは `setup.cmd --configure` を使う。
起動用ファイルは書き直すため、古い `configure.cmd` と `rollback.cmd` も更新される。
複写の後で失敗した場合、残った `releases\<版>` の版数が同じなら、
次回は複写を飛ばして自己点検からやり直す。
アプリを複写し直すときは `setup.cmd --force` を使う。
別版はそのまま横に残る。

導入先の `runtime.json` には、選んだ Python の出所、扱い、版、実際の絶対パスが入る。
`source` は配布物の種類、`python_mode` は Python の扱い（`copied`、`reused`、`shared`）である。
次の例では、利用者名の部分を `%LOCALAPPDATA%` で表している。

```json
{
  "profile": "standalone",
  "source": "bundled",
  "python_mode": "copied",
  "copied_files": 866,
  "runtime_id": "py314-win64-pywin32-311",
  "python": "%LOCALAPPDATA%\\EdgeAI\\bin\\python\\python\\python.exe",
  "edgeai_home": "%LOCALAPPDATA%\\EdgeAI",
  "python_version": "3.14.7",
  "pywin32_version": "311"
}
```

環境変数は、`launcher.cmd` と `verify.cmd` が `setlocal` の中で設定する。
ユーザー環境変数とマシン環境変数は変更しない。
`EDGEAI_HOME` は両方の版で使う。
共通キットの Python が使えないときは、standalone も `%EDGEAI_HOME%\bin\python\python\python.exe` を使う。
client-setup を後から入れても、Python は同じ場所の1つだけになる。

## 7. Phase 4: 起動と受入

```bat
%LOCALAPPDATA%\SituationBoard\SituationBoard.cmd
```

ブラウザが開き、`http://127.0.0.1:8765/` が表示される。
ポートが使用中なら、空きポートを自動で選ぶ。
2回目の起動は、既に動いている画面を開く。

`SituationBoard.cmd` は `pythonw.exe` でランチャーを起動するため、コンソールは開いたままにならない。
画面を閉じると、ランチャーがサーバも止める。
サーバだけを止めたいときは `stop.cmd` を使う。
更新は起動したままで実行でき、`update.cmd` が古い版を止め、必要なら新しい版を起動する。
起動準備の進み具合や失敗理由を見たいときは、`launcher.cmd` を使う。
`launcher.cmd` はコンソールに7段階の進捗を出す。
最初はルールだけで表示を作り、画面が開いた後に AI の分類と要約をバックグラウンドで更新する。

```text
[1/7] メール取得
[2/7] スレッド化
[3/7] AI分類 3/15
...
[7/7] 表示の準備ができました
起動しました: http://127.0.0.1:8765/
```

初回起動の環境確認は簡易版で、COM、MCP、AI を待たない。
全項目は画面右上の `⋯` メニューの `環境` で確認する。
`⋯` には `更新`、`環境`、`AI調整`、`ログ` が入る。

確認する。

1. 右上の `環境` を開く。
   `GO`、`WARN`、`NO-GO`、`SKIP` の意味を確認する。
   Linux や未設定の項目は `SKIP` でよい。
2. `更新` を押す。
   デモデータなら件数が変わる。
   Outlook Classic 起動中なら実メールの件数が出る。
3. `ログ` を押す。
   `situation-board-first-run-<日時>.zip` または `situation-board-logs-<日時>.zip` のパスが出る。
4. その zip を持ち帰る。

`verify.cmd` でも、環境確認、ダミー描画、ログ作成をまとめて実行できる。
入力を待たずに終了し、`data\view.json` は書き換えない。
アプリを閉じたあとに `verify.cmd` を実行すると、終了時の後始末を記録した `launcher_exit` を含む zip を作れる。
画面の `ログ` から作った zip は閉じる前の内容なので、終了時の確認には閉じたあとの zip を使う。

```bat
%LOCALAPPDATA%\SituationBoard\verify.cmd
```

## 8. 初回に持ち帰るログ

初回起動時の zip は次にできる。

```text
%LOCALAPPDATA%\SituationBoard\logs\bundles\situation-board-first-run-<日時>.zip
```

入るファイルと入らないファイルの一覧は
[../reference/log-schema.md](../reference/log-schema.md) を正本とする。
作り方と確認の手順は [logging.md](logging.md)。

## 9. Phase 5: 更新

### 9.1 画面から更新する

設定画面の「更新」から、新しい版を確認して更新できる。

1. 右上の設定ボタンの背景がゆっくり明滅したら、設定を開き「更新」を選ぶ。
   設定の中では、左の「更新」も同じように明滅する。
2. 現在のバージョン、新しいバージョン、構成、SHA-256 の先頭、変更点を確認する。
3. 「更新して再起動」を押し、確認の画面でもう一度押す。
4. 画面に「更新しています」と出て、いったん閉じる。そのまま待つ。
5. 新しいバージョンの画面が開く。開かないときは `SituationBoard.cmd` で開き直す。

更新の確認と失敗の記録は `update.cmd` と同じである。
新版に切り替わった後で画面だけが開かないときは、`SituationBoard.cmd` で起動する。新版が動かない場合は `rollback.cmd` で前の版に戻す。
更新の間、メールと要約は読み直さない。

明滅は「後で」または「このバージョンをスキップ」を選ぶまで続く。
動きを減らす設定の端末では、明滅せず背景の色と枠だけになる。
右下の小さな案内は、同じ版について一度だけ出る。
「後で」を押すと、次に起動したときにまた出る。
「このバージョンをスキップ」を押すと、そのバージョンでは二度と出ない。
配布元が `critical` を付けた版は、「後で」と「このバージョンをスキップ」を出さない。

署名はまだない。確認の画面に「署名のない配布物です」と出る。
配布元が正しいことを確認してから更新する。

### 9.2 更新の確認

1. `update.cmd` を実行する。アプリは起動したままでよい。
2. 表示された現在のバージョン、新しいバージョン、profile、zip の SHA-256 の先頭を確認する。
3. `y` で続ける。

```bat
%LOCALAPPDATA%\SituationBoard\update.cmd
```

`update.cmd` は `site\config.json` の `update.manifest` を読む。
`latest.json` と同じフォルダに `update-manifest.txt` があれば、そちらを優先する。
署名はまだない。
配布元の共有フォルダが正しいことを確認してから実行する。
`update.enabled=false` でも、手動で実行したときは確認する。
自動更新はしない。

`site\config.json` の `update` は次の形にする。
`manifest` は `latest.json` を指す。フォルダを指したときは、その中の `latest.json` を読む。

```json
"update": {
  "enabled": false,
  "manifest": "\\\\fileserver.example.invalid\\share\\situation-board\\latest.json"
}
```

`manifest` が空のときは、更新せずに「更新マニフェストの場所が設定されていません」と出る。
ファイルが無いときは `manifest_missing`、権限や共有に届かないときは `manifest_unreachable` として、
`logs\update-*.json` と `airgap-latest.json` に残す。
どちらのときも `current.txt` は変えない。
表示には共有パスを出さない。設定した場所は `site\config.json` で確認する。

### 9.3 更新の動き

- `latest.json` の schema、package、version を確認する。
- インストール済みの `runtime.json` から profile を選ぶ。
- zip の SHA-256 と大きさ、内側の `manifest.json` を確認する。
- 共有フォルダの `latest.json` が途中で変わっていないか確認する。
- 失敗したときは `current.txt` を変えない。
- マニフェストを読めないときも、失敗を `logs\update-*.json` と `airgap.update` に残す。
- 成功したときだけ `current.txt` を切り替える。
- 起動中の版が新しい版と違うときは、切り替えの前に古い版を止める。
- 古い版を止められないときは更新を中止し、`current.txt` を変えない。
- 更新の前に起動していたときは、更新の後に新しい版を起動する。
- 起動し直さないときは `update.cmd --no-restart` を使う。
- 更新前の設定は `site\config.json.bak-<timestamp>` に退避する。
- 更新後に設定案内は開かない。追加された設定は、起動後の設定画面に出る。

`site` と `data` は残る。
古い release は `releases` に残る。
standalone は `%LOCALAPPDATA%\EdgeAI\bin\python` に Python があれば再利用する。
`runtime-id` が変わっても、`--force` を付けない限り既存を使う。
新しい runtime を横に追加しない。
更新中に古い画面が閉じ、新しい版の画面が開く。
古い画面が残ったときは `stop.cmd` を実行してから `SituationBoard.cmd` で開き直す。

### 9.4 zip を手で展開する場合

共有フォルダを使わず、新しい zip を手で展開するときは、これまでどおり `setup.cmd` を使える。

1. アプリは起動したままでよい。`setup.cmd` が古い版を止める。
2. 今と同じ profile の新しい版の zip を展開する。
3. `setup.cmd` を実行する。
4. `current.txt` が新しい版になる。
5. 更新の前に起動していたときは、`setup.cmd` が新しい版を起動する。
   起動しないときは `launcher.cmd` で起動する。

同じ版をもう一度実行すると、複写を飛ばし、設定案内も開かない。
複写し直す場合は `setup.cmd --force` を使う。
設定案内を開きたいときは `setup.cmd --configure` を使う。

## 10. Phase 6: 戻す

```bat
%LOCALAPPDATA%\SituationBoard\rollback.cmd
```

直前の release に戻る。
`site` と `data` はそのままである。
戻した後は `verify.cmd` で確認する。

## 11. 設定

初回に `site\config.json` ができる。
会社固有の値はここだけに置く。
キーの一覧と意味は [../reference/config.md](../reference/config.md) を正本とする。
API キーは `site\config.json` か、ユーザーの環境変数に置く。
共有 PC では設定ファイルに置かず、環境変数を使う。
`%LOCALAPPDATA%\EdgeAI` が別の場所にある場合は、どちらの版でも `EDGEAI_HOME` を設定する。
通常はユーザー環境変数とマシン環境変数を変更しない。
ただし、初回設定の最後に同意したときだけ、未設定の
`EDGEAI_HOME`、`LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY` を
`HKCU\Environment` に保存する。既存値は上書きしない。

client-setup が設定した次の環境変数を、そのまま使える。

- Redmine: `REDMINE_URL`、`REDMINE_API_KEY`
- GitLab: `GITLAB_API_URL`、`GITLAB_TOKEN`
- LLM: `LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY`

`site\config.json` に値があるときは、そちらを優先する。
API キーは `site\config.json` に複写しない。

保存したユーザー環境変数の削除は `configure.cmd --clear-user-env` で行う。
値が後から変わっている項目は消さない。
削除後はサインインし直すか、新しい `cmd` を開く。

## 12. 受入チェックリスト

- [ ] 選んだ profile が、その PC の client-setup の有無と合っている
- [ ] zip の SHA-256 が `.sha256` と一致した
- [ ] `setup.cmd` が管理者権限を求めなかった
- [ ] `manifest` の照合が通り、`Installed:` が出た
- [ ] standalone では runtime の照合も通った
- [ ] standalone の Python が `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` にある
- [ ] client-setup がある PC で、Python が二重になっていない
- [ ] `current.txt` が導入した版になった
- [ ] 起動中に `update.cmd` を実行すると、古い版が止まり、新しい版が起動した
- [ ] `logs\lifecycle-history.jsonl` に、版と停止方法だけが残った
- [ ] `logs\lifecycle-history.jsonl` の最後の `launcher_exit` が `cleanup_ok: true` で、`instance_present`、`instance_lock_present`、`shutdown_request_present`、`launcher_lock_present` がすべて `false` だった
- [ ] `site\config.json` ができた
- [ ] `update-manifest.txt` を置いた場合、`update.manifest` が設定され、ログに値が出ていない
- [ ] `runtime.json` の `source` が `client-setup` または `bundled` になった
- [ ] `launcher.cmd` で画面が開いた
- [ ] 画面を閉じると、`pythonw` のプロセスが残らなかった
- [ ] 2回目の起動で、サーバが増えず、既存の画面が前に出た
- [ ] `stop.cmd` でサーバを止められた
- [ ] スタートメニューとデスクトップに `SituationBoard` のショートカットができた
- [ ] 設定画面の「このアプリについて」でバージョンが読めた
- [ ] 同画面の公開情報に、README、変更点、不具合の報告、ライセンスへのリンクと URL が出た
- [ ] 同画面の「更新を確認」で、更新タブへ移った
- [ ] 設定画面の「更新」で、現在のバージョンと配布先の設定有無が読めた（パスは出ない）
- [ ] 設定画面の「更新」から更新すると、新しいバージョンの画面が開いた
- [ ] 更新に失敗したとき、前の版で起動し直した
- [ ] `環境` が表示され、NO-GO の理由が読める
- [ ] `メールと要約を再取得` が完了した
- [ ] `ログ` で zip のパスが出た
- [ ] ログ zip に件名、本文、宛先、`view.json` が入っていない
- [ ] Outlook Classic 起動中なら、実メールの件数が出た
- [ ] アプリを閉じて `rollback.cmd` が動いた
- [ ] 再度 `launcher.cmd` で起動できた

## 13. 困ったとき

導入、起動、COM、MCP、AI、更新の切り分けは [troubleshooting.md](troubleshooting.md) にまとめる。

## 14. 制約と未確認

- 新版への切り替えは「更新して再起動」または手動の更新手順で開始する。
- 自己更新、署名検証、差分更新は未実装である。
- 実機の Outlook COM はメールと予定の読み取りで、AI エンドポイントは分類と要約で、動作を確認した。MCP は対象サーバが無く、未確認のままである。
- Linux では Windows 系のチェックを `SKIP` として記録する。
- 会社のメールをローカルで処理する許可と、AI へ抜粋を送る許可は別に確認する。
- 配布 zip に会社固有の値や秘密を入れない。

## 15. 参照

- [release.md](release.md) — パッケージの構造と再作成
- [logging.md](logging.md) — 持ち帰りログ
- [../reference/constraints.md](../reference/constraints.md) — エアギャップ先の制約
