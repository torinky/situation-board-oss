---
status: active
type: guide
owner: torinky
updated: 2026-11-18
applies_to: v0.1.34
supersedes: []
superseded_by: null
---

# エアギャップ先への展開手順

> 対象: Windows のエアギャップ先クライアント（標準ユーザー、Office Classic、Copilot なし）
> 配布物の作り方は [release.md](release.md) を正本とする。

## 1. 目的

SituationBoard を、インターネットにつながっていない Windows クライアントへ持ち込み、管理者権限なしで動かす。
配布は client-setup と同じ考え方にする。

- 2種類の zip を共有フォルダに置く。
- 展開して `setup.cmd` を実行する。
- 管理者権限を使わない。
- 導入先でダウンロードしない。
- `manifest.json` の SHA-256 を展開前に照合する。
- 導入先の `site` と `data` は更新で消さない。
- 不具合のときはログ zip を持ち帰る。

## 2. 配布物

| 品目 | 説明 |
|---|---|
| `situation-board-<版数>-client-setup.zip` | アプリ本体。client-setup の Python を使う |
| `situation-board-<版数>-standalone.zip` | アプリ本体と Python runtime。client-setup がなくても動く |
| `situation-board-<版数>-<profile>.sha256` | それぞれの zip の SHA-256 |
| `latest.json` | 版数、2つの zip、SHA-256、サイズ、事前検査の結果 |

`latest.json` は共有フォルダの更新確認に使う。
v0.1 では自動更新しないため、人が `latest.json` を見て新しい zip を選ぶ。

どちらを渡すかは、次の1点で決める。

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

Windows のビルド機では `scripts\build.cmd` を使う。既定は standalone である。

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile all
```

client-setup が `%LOCALAPPDATA%\EdgeAI` に入っている場合は、zip を指定しない。
client-setup が手元に無くても、`build.cmd` はビルド機の Python から runtime を作る。
`build.cmd` は `build.ps1` を呼び、runtime を作ってから `scripts\package.py` を実行する。

Linux / macOS の開発環境では、テストと文書検査を行う。

```bash
cd /path/to/situation-board
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/docs_check.py
python3 scripts/check_windows_constraints.py
```

client-setup の zip がある場合だけ、runtime とパッケージも作れる。

```bash
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --python-version 3.14.7 \
  --out build/runtime
python3 scripts/package.py --version 0.1.34
```

`scripts/package.py` は次を行う。

1. `src`、`config`、`fixtures/mock`、`docs`、`tests`、`run.py` を `app/` に複写する。
2. `profile.json`、`install.py`、`install.cmd`、`setup.cmd`、利用者向け `README.md` を直下に置く。
3. standalone だけ、`runtime/` と `runtime-manifest.json` を入れる。
4. テストと `compileall` を実行する。失敗したら zip を作らない。
5. アプリ側の全ファイルの SHA-256 を `manifest.json` に書く。
6. runtime の全ファイルの SHA-256 を `runtime-manifest.json` に書く。
7. zip を作り、manifest と runtime-manifest を再検査する。
8. `dist/latest.json` と2つの `.sha256` を書く。

`--skip-tests` は開発中の確認用である。
出荷には使わない。
`manifest.json` の `precheck.tests` が偽の品は、受入に使わない。

確認する。

```bash
python3 -m json.tool dist/latest.json
sha256sum dist/situation-board-0.1.34-client-setup.zip
sha256sum dist/situation-board-0.1.34-standalone.zip
cat dist/situation-board-0.1.34-client-setup.sha256
cat dist/situation-board-0.1.34-standalone.sha256
```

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

## 6. Phase 3: 導入

展開したフォルダで `setup.cmd` を実行する。
管理者権限は要らない。

```bat
setup.cmd
```

`setup.cmd` は `install.cmd` を経由して `install.py` を呼ぶ。
`install.py` は次を行う。

1. `manifest.json` と `profile.json` を読む。
2. manifest に載っている全ファイルの SHA-256 を照合する。
3. standalone は `runtime-manifest.json` で runtime の全ファイルも照合する。
4. 不一致、欠落、パス脱出があれば、1ファイルも複写せずに止まる。
5. `%LOCALAPPDATA%\SituationBoard\releases\<版数>\app` へ複写する。
6. standalone は `runtime\bin\python` を `%LOCALAPPDATA%\EdgeAI\bin\python` へ複写する。
   既に `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` があれば複写せず再利用する。
   `%LOCALAPPDATA%\SituationBoard\runtime` には置かない。
7. `site\config.json` が無ければ `app\config\site.example.json` から作る。
   `app.data_dir` と `logging.dir` は導入先の `data` と `logs` に固定する。
   `environment.edgeai_home` と `environment.python` は、実際に使う共有 Python を指す。
8. `data`、`logs`、`tools`、`runtime.json` を作る。
9. `current.txt`、`launcher.cmd`、`rollback.cmd`、`verify.cmd`、`configure.cmd` を書く。
10. 自己点検を実行する。自己点検は設定のコピーを使い、`ai.enabled=false`、
    `sources.outlook.mode=dummy` にする。実メールと AI は呼ばない。
11. 結果を `logs\install-<日時>.json` と `install-history.jsonl` に残す。
12. `configure.cmd` を呼び、Outlook、顧客・社内・チーム・パートナーの見分け方、AI の設定を対話で聞く。
    自分のメールとチームのメールは、Outlook の複数宛先をそのまま貼り付けられる。

`setup.cmd` は次の順に進捗を出す。

```text
[1/5] 配布物を確認しています
[2/5] アプリとランタイムを複写しています
[3/5] 設定とデータの場所を用意しています
[4/5] 自己点検をしています（実メールとAIは呼びません）
  自己点検: 環境確認（簡易）
  自己点検: ダミーデータで表示を作成
[5/5] 起動用ファイルを書いています
```

環境確認が時間切れでも、ダミー表示の作成は続行する。
インストールの成否は、ダミー表示の作成が成功したかで決める。

完了すると、次のように表示される。

```text
Installed: C:\Users\<user>\AppData\Local\SituationBoard
Run:       C:\Users\<user>\AppData\Local\SituationBoard\launcher.cmd
Config:    C:\Users\<user>\AppData\Local\SituationBoard\site\config.json
Logs:      C:\Users\<user>\AppData\Local\SituationBoard\logs
```

設定案内では、Outlook を使うか、AI を使うか、接続先とモデルIDを聞く。
わからない項目は Enter で既定値を使える。
既存設定は `config.json.bak-YYYYmmdd-HHMMSS` に退避される。
設定案内はネットワークへ接続しない。AI の接続確認は起動後の `AI調整` で行う。

設定案内の最後に、表示データとAIキャッシュを初期状態に戻すか聞く。
既定は `N` で、メール、設定、ログは消えない。
`y` を選ぶと、`data/view.json`、`data/ai-cache.json`、`data/ai-profile.json`、`data/ai-fit.json` を
`data/reset-YYYYmmdd-HHMMSS/` へ移動する。削除はしない。

同じ版をもう一度実行したときは、複写を飛ばして設定案内だけを行う。
起動用ファイルは書き直すため、古い `configure.cmd` と `rollback.cmd` も更新される。
複写の後で失敗した場合、残った `releases\<版>` の版数が同じなら、
次回は複写を飛ばして自己点検からやり直す。
アプリを複写し直すときは `setup.cmd --force` を使う。
別版はそのまま横に残る。

導入先の `runtime.json` には、選んだ Python の出所、版、実際の絶対パスが入る。
次の例では、利用者名の部分を `%LOCALAPPDATA%` で表している。

```json
{
  "profile": "standalone",
  "source": "bundled",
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
standalone も `%EDGEAI_HOME%\bin\python\python\python.exe` を使う。
client-setup を後から入れても、Python は同じ場所の1つだけになる。

## 7. Phase 4: 起動と受入

```bat
%LOCALAPPDATA%\SituationBoard\launcher.cmd
```

ブラウザが開き、`http://127.0.0.1:8765/` が表示される。
ポートが使用中なら、空きポートを自動で選ぶ。
2回目の起動は、既に動いている画面を開く。

`launcher.cmd` はコンソールに起動準備を出す。
コンソールを出したくないときは、`set SB_QUIET=1` を設定してから起動する。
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

1. アプリを閉じる。
2. 今と同じ profile の新しい版の zip を展開する。
3. `setup.cmd` を実行する。
4. `current.txt` が新しい版になる。
5. `launcher.cmd` で起動する。

`site` と `data` は残る。
古い release は `releases` に残る。
standalone は `%LOCALAPPDATA%\EdgeAI\bin\python` に Python があれば再利用する。
`runtime-id` が変わっても、`--force` を付けない限り既存を使う。
新しい runtime を横に追加しない。
同じ版をもう一度実行すると、複写を飛ばして設定案内だけを行う。
複写し直す場合は `setup.cmd --force` を使う。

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
- [ ] `site\config.json` ができた
- [ ] `runtime.json` の `source` が `client-setup` または `bundled` になった
- [ ] `launcher.cmd` で画面が開いた
- [ ] `環境` が表示され、NO-GO の理由が読める
- [ ] `更新` が完了した
- [ ] `ログ` で zip のパスが出た
- [ ] ログ zip に件名、本文、宛先、`view.json` が入っていない
- [ ] Outlook Classic 起動中なら、実メールの件数が出た
- [ ] アプリを閉じて `rollback.cmd` が動いた
- [ ] 再度 `launcher.cmd` で起動できた

## 13. 困ったとき

導入、起動、COM、MCP、AI、更新の切り分けは [troubleshooting.md](troubleshooting.md) にまとめる。

## 14. 制約と未確認

- v0.1 は自動更新しない。共有フォルダの新しい zip を人が選ぶ。
- 自己更新、署名検証、差分更新は未実装である。
- 実機の Outlook COM はメールと予定の読み取りで、AI エンドポイントは分類と要約で、動作を確認した。MCP は対象サーバが無く、未確認のままである。
- Linux では Windows 系のチェックを `SKIP` として記録する。
- 会社のメールをローカルで処理する許可と、AI へ抜粋を送る許可は別に確認する。
- 配布 zip に会社固有の値や秘密を入れない。

## 15. 参照

- [release.md](release.md) — パッケージの構造と再作成
- [logging.md](logging.md) — 持ち帰りログ
- [getting-started.md](getting-started.md) — v0.1 の実装
- [../reference/constraints.md](../reference/constraints.md) — エアギャップ先の制約
- client-setup の配布手順と持ち込み手順 — 配布と runtime の参考元
