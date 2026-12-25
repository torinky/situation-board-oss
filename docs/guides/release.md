---
status: active
type: guide
owner: torinky
updated: 2026-12-25
applies_to: v0.1.93
supersedes: []
superseded_by: null
---

# 配布パッケージの作成

> 対象: 配布物を作る開発者
> 導入の手順は [airgap-deploy.md](airgap-deploy.md) を正本とする。

## 1. 目的

SituationBoard の配布 zip を、同じ手順で何度でも作れるようにする。
client-setup 版と単体版の2つを作るが、アプリのファイルは同一にする。
どちらも manifest、SHA-256、展開前照合、版数別の配置を使う。

## 2. 一回の作成

パッケージを作る前に、`retrospective` スキルを実行し、非公開リポジトリでは振り返りを `docs/retrospectives/` に残す。公開リポジトリでは GitHub の issue に記録する。
版数と schema のずれは `python3 scripts/retro_evidence.py --since <開始点>` で確認する。
大規模改修の後は、AI 要約の保持を固定した
`tests/test_build.py::BuildViewTest::test_ai_summary_survives_hidden_case_and_all_ranges`
が通ることを確認する。

### 2.1 Linux / macOS の開発環境

Python 3.10 以上を使う。
macOS の `python3` が 3.9 の場合は、3.10 以上を別に入れる。
macOS は開発用であり、製品の動作対象は Windows だけである。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/check_ui_text.py
python3 scripts/check_ui_state.py
python3 scripts/docs_check.py
python3 scripts/check_harness.py
python3 scripts/check_windows_constraints.py
```

client-setup の zip から runtime とパッケージを作る手順は、15章にまとめる。
`--from-python` は Windows でだけ使う。

### 2.2 Windows のビルド機

ビルドはエアギャップ内では行わない。
エアギャップ外の Windows マシンで行い、完成した zip だけを持ち込む。

Windows では `scripts\build.ps1` を使う。
`scripts\build.cmd` は `build.ps1` を `-ExecutionPolicy Bypass` で呼ぶ薄い入口である。
`build.ps1` は別プロジェクトの配布スクリプト（`pack-distribute.ps1`）に合わせ、
引数、時刻付きログ、手順ごとの所要、失敗時の停止を持つ。

既定は client-setup と standalone の両方である。client-setup が手元にあるときは zip を渡す。
片方だけ要るときは `-Profile` を付ける。

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile standalone
```

`build.ps1` は `-ClientSetupZip`、`-SourceDir`（既定は `%EDGEAI_HOME%`、未設定なら
`%LOCALAPPDATA%\EdgeAI`）の `bin\python\python\python.exe`、ビルド機の Python の順で
runtime の供給元を選ぶ。3番目は作業用の複製を `build/runtime-src` に作り、pywin32 はそこだけに入れる。
ネットワークのないビルド機では `-Pywin32Wheel` に wheel を渡す。

ビルドに使う Python は `-PythonExe`、`.venv\Scripts\python.exe`、
`%EDGEAI_HOME%\bin\python\python\python.exe`、`py -3`、`python` の順で探す。
`-SkipPrecheck` は開発中の確認だけに使い、テストと `compileall` は `package.py` が行う。
`build.ps1` は UTF-8 BOM 付き、`build.cmd` は ASCII、CRLF、BOM なしにする。

引数なしの既定は `client-setup` と `standalone` を同じソースから作る。
`-Profile client-setup` だけなら runtime は要らず、`-Profile standalone` は既定で `build/runtime` を使う。

出力は `dist/` に揃う。

```text
dist/
  situation-board-<版数>-client-setup.zip
  situation-board-<版数>-client-setup.sha256
  situation-board-<版数>-standalone.zip
  situation-board-<版数>-standalone.sha256
  latest.json
  pack-<版数>.log
```

`latest.json` は `profiles` に両方の zip、SHA-256、サイズ、manifest の SHA-256 を持つ。
`notes` には変更点を最大5件、`critical: true` は必須の更新を持つ。どちらも任意である。
変更点は `-NotesFile`、必須の更新は `-Critical` で指定する。

```bat
rem notes.txt は1行1項目。空行と # 行は無視する。1件200文字まで。
scripts\build.cmd -NotesFile notes.txt -Critical
```

変更点には、利用者が次にすることだけを書く。会社名、件名、本文、共有パスは書かない。
同じ版を作り直したとき、前回の `notes` と `critical` は残さない。
`latest.json` は zip の中には入らない。zip と並べて共有フォルダに置く。
`dist/` は `.gitignore` の対象で、Git と GitHub には入らない。
別の作業フォルダや clone では、ビルドするまで `latest.json` は無い。
`--version` を省略すると `src/situation_board/__init__.py` の `__version__` を使う。

### 配布前の zip 検査

ビルドした後に `packaging/install.py` や `packaging/update.py` を変えた場合、
`dist/` の zip は古いままである。版数だけで最新と判断しない。

配る前に、zip の中の `install.py` と `update.py` の SHA-256 が、
`packaging/` 側と一致するか確認する。一致しなければ再ビルドする。

```powershell
$zip = "dist\situation-board-<版数>-standalone.zip"
$tmp = Join-Path $env:TEMP "sb-package-check"
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive $zip $tmp
Get-FileHash (Join-Path $tmp "install.py") -Algorithm SHA256
Get-FileHash "packaging\install.py" -Algorithm SHA256
Get-FileHash (Join-Path $tmp "update.py") -Algorithm SHA256
Get-FileHash "packaging\update.py" -Algorithm SHA256
```

`client-setup` と `standalone` の両方を配るなら、両方で確認する。
同じ版数で作り直すと、同じ名前の zip を置き換える。
出荷済みの版数を再利用しない。
修正版は `<版数>` の値を上げる。日付運用なら `20261118` のようにする。

### 2.3 タグと Release

公開リポジトリへの同期は `v*` タグの push で行う。
タグの検査、同期、下書き Release の作り方は
[release-publish.md](release-publish.md) を正本とする。

## 3. パッケージの構造

```text
situation-board-<版数>-<profile>.zip
  README.md                 # 利用者向け。導入、起動、更新、戻す、困ったとき
  profile.json              # client-setup または standalone
  install.cmd               # setup.cmd から呼ばれる入口
  setup.cmd                 # 利用者が実行する入口
  install.py                # manifest 照合、複写、自己点検、rollback、verify
  manifest.json             # アプリ側の全ファイルの SHA-256、版数、事前検査
  app/
    run.py
    pyproject.toml
    README.md               # 開発者向け
    config/
      config.example.json
      site.example.json
    fixtures/mock/
    src/situation_board/
    tests/
    docs/
  runtime/                  # standalone だけ
    bin/python/python/python.exe
    Lib/site-packages/win32...
    runtime-meta.json
    runtime-manifest.json
```

`app/` だけが `releases/<版数>/app` に複写される。
`install.py`、`install.cmd`、`setup.cmd`、`README.md` は複写しない。
standalone は `runtime/bin/python` を `%LOCALAPPDATA%\EdgeAI\bin\python` に複写する。
既に `%LOCALAPPDATA%\EdgeAI\bin\python\python\python.exe` があれば、複写せず再利用する。
`%LOCALAPPDATA%\SituationBoard\runtime` には置かない。
導入後に必要な `launcher.cmd`、`rollback.cmd`、`verify.cmd`、`configure.cmd`、
`runtime.json`、`tools/install.py`、`tools/configure.py` は `install.py` が作る。

zip はファイルの entry に加えて、`app/`、`app/docs/` などの親フォルダの entry も持つ。
親フォルダの entry が無い zip を、中間フォルダを作らない展開ツールで開くと、
`app/` 以下が丸ごと欠ける。導入時の manifest 照合はこの欠落を検出して止まる。

### 3.1 `.cmd` の文字コード

`.cmd` は **ASCII だけ、CRLF、BOM なし、`chcp` なし** にする。
日本語の案内は `README.md` に置く。
導入先の `cmd.exe` が CP932 で動く場合があり、UTF-8 BOM や日本語の `rem` が文字化けするためである。
`setup.cmd`、`install.cmd`、`launcher.cmd`、`rollback.cmd`、`verify.cmd` のすべてに適用する。
`package.py` は ASCII 以外なら停止して CRLF に正規化し、`verify_zip` と
`tests/test_package.py` が BOM、非 ASCII、LF だけの `.cmd` を拒否する。
client-setup は UTF-8 BOM + `chcp 65001` で配っているが、今回の導入先では SJIS でないと動かなかった。
そのため SituationBoard では ASCII 固定を採用する。

### 3.2 runtime の作り方

`scripts/build_runtime.py` は、client-setup の配布 zip か、インストール済み client-setup の
Python home から、Python 本体、標準ライブラリ、`pywin32` だけを取り出す。

- `--client-setup-zip <zip>`: 配布 zip から取る。出荷時の既定。
- `--source-dir <python-home>`: `python.exe` があるフォルダから取る。Windows のビルド機向け。

入れるものは `python.exe`、`python3.dll`、`python314.dll`、`vcruntime140*.dll`、`DLLs/`、
`Lib/`（`site-packages` を除く）、`Lib/site-packages/` の `win32`、`win32com`、`win32comext`、
`pywin32_system32`、`pywin32.pth`、`pywin32.version.txt`、`pythoncom.py` である。
Node、MCP、VS Code、Playwright、無関係な site-packages、client-setup の設定・ログ・証明書は入れない。
runtime は `runtime-meta.json` と、全ファイルの SHA-256 を持つ `runtime-manifest.json` を持つ。

Linux では Windows 用 `pywin32` の DLL 探索を実行できない。
そのため、Python embeddable と pywin32 wheel を独自に組む経路はまだ使わない。
Windows 実機で `import win32com.client` と Outlook の1件読みが通るまで、
client-setup の実績ある runtime を部分コピーする。

## 4. manifest.json

```json
{
  "package": "situation-board",
  "profile": "standalone",
  "version": "<版数>",
  "schema_version": 4,
  "created": "2026-11-11T15:00:00+09:00",
  "precheck": {
    "tests": true,
    "tests_passed": true,
    "tests_ran": 320,
    "ui_text": true,
    "compileall": true
  },
  "files": [
    {"path": "app/run.py", "sha256": "..."},
    {"path": "install.py", "sha256": "..."}
  ]
}
```

`manifest.json` 自身は `files` に入れない。
`install.py` は manifest に載っている全ファイルを照合する。
`profile.json`、`install.py`、`install.cmd`、`setup.cmd`、`README.md`、`app/run.py`、
`app/src/situation_board/__main__.py` のどれかが無い manifest は不合格にする。

standalone はさらに `runtime/runtime-manifest.json` と
`runtime/bin/python/python/python.exe` を必須にする。
`runtime-manifest.json` は runtime 内の全ファイルを照合する。
パスは相対パスだけを許す。
`..` と絶対パスは拒否する。
重複パスも拒否する。

## 5. 事前検査

`scripts/package.py` は zip を作る前に、振り返り（`check_retrospective.py --latest --require-covers`）、
テスト（`unittest`）、UI テキスト（`check_ui_text.py --strict`）、`compileall`、全ファイルの SHA-256 の記録、
zip 作成、zip を開き直しての再照合、実行時データの混入確認を行う。
振り返りの `covers_commit` が現在の HEAD を覆っていないとき、または未コミットのコード変更があるときは止まる。
両プロファイルの `app/` が同じ SHA-256 かもテストで確認する。
配布前の全テストは最大15分待つ。時間を超えた場合は処理を中断し、完了していない検査を確認する。
テスト、UI テキスト、`compileall`、再照合のどれかが失敗したら zip を出荷しない。
`--skip-tests` は開発中の確認だけに使い、その場合 `precheck.tests` は偽になる。
UI テキストの検査は `--skip-tests` でも省略しない。

## 6. 何を入れるか

入れるものは、`src/situation_board`、`config` の雛形、`fixtures/mock`、`tests`、`docs`、
`run.py`、`pyproject.toml`、開発者向け `README.md`、`install.py`、`install.cmd`、`setup.cmd`、
利用者向け `README.md`、`profile.json`、standalone の `runtime/` と `runtime-manifest.json` である。

`data/`、`site/`、`logs/`、`releases/`、`view.json`、`ai-cache.json`、`dist/`、`.git/`、
`__pycache__/`、会社固有の設定、API キー、メール本文、開発機の絶対パスは入れない。
`app/docs` には設計資料を入れ、利用者向けの案内は zip 直下の `README.md` に置く。

## 7. 版数と更新

版数は `manifest.json`、zip 名、`latest.json`、`current.txt`、`__version__` に一致させる。
導入先は `releases/<版数>/app` に版数別で置き、`current.txt` が起動対象を決める。
`site` と `data` は版数に関係なく共有する。

更新は `update.cmd` で始める。`latest.json` と zip を検証し、新版を追加して `current.txt` を切り替える。
署名はまだ検証せず、手動で開始して SHA-256 の先頭を表示する。
更新前の `site/config.json` は `site/config.json.bak-<timestamp>` に退避し、旧版は `rollback.cmd` で戻せる。
同じ版をもう一度実行したときは複写を飛ばし、設定案内も開かない。
設定案内を開くときは `setup.cmd --configure`、複写し直すときは `setup.cmd --force` を使う。

配布先の更新先を変えるときは、パッケージ直下の `update-manifest.txt` に1行書く。
配布する zip の中に入れて再圧縮すれば、配るのは zip 1つでよい。
既存のファイルは書き換えず、公式 zip と別名にして新しい SHA-256 を記録する。
初回導入と版が上がるときだけ `update.manifest` へ反映する。
同じ版で反映し直すときは `--apply-site` を使い、前の版へ戻すときは反映しない。
`latest.json` と同じフォルダの `update-manifest.txt` は、`update.cmd` でパッケージ側より優先される。

## 8. 導入スクリプトの責務

`install.py` は次を行う。

1. `manifest.json` と `profile.json` を読み、アプリ側の全ファイルの SHA-256 を照合する。
   欠落と不一致は最後まで集めてから止まる。失敗時は `logs\install-failed-<日時>.json` に
   不足数、不一致数、パスの一覧を書き、件名、本文、`site`、`data` は書かない。
2. standalone は `runtime-manifest.json` で runtime の全ファイルも照合する。
3. `app/` を `releases/<版数>/app` へ複写する。同じ版を現在使っていて `--force` が無ければ複写しない。
4. standalone は `runtime/bin/python` を `%EDGEAI_HOME%\bin\python` へ複写する。
   既存の `python.exe` があれば再利用し、`--force` のときだけ置き換える。
5. `site/config.json` が無ければ作り、`app.data_dir` と `logging.dir` を導入先に固定する。
   `update-manifest.txt` があれば `update.manifest` を入れる。
   既存の設定は、初回導入と版が上がるときだけ `update.manifest` を変え、
   変更前に `config.json.bak-<日時>` へ退避する。
   `environment.edgeai_home` と `environment.python` は実際に選んだ共有 Python を指す。
6. `runtime.json` に Python の出所、版、絶対パス、`edgeai_home` を書き、
   `launcher.cmd`、`rollback.cmd`、`verify.cmd`、`configure.cmd`、`update.cmd` と
   `tools/` の補助スクリプトを書く。起動用 `.cmd` は `runtime.json` の選択を固定する。
7. 同じ版を複写したときは `doctor` と `build --dummy` を実行し、
   `logs/install-<日時>.json` と `install-history.jsonl` を書く。

`install.py` は外部へ送信せず、`site` と `data` を消さず、管理者権限を要求しない。
ユーザー環境変数とマシン環境変数も変更しない。

### 8.1 環境変数の扱い

環境変数は、プロセスの起動時にだけ設定する。
`setx`、レジストリ、システム PATH は使わない。

- `SB_HOME` は `launcher.cmd` の場所、`SB_RUNTIME_SOURCE` は `client-setup` か `standalone`、
  `SB_VERSION` は `current.txt` の版数である。
- `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`、`PYTHONUNBUFFERED=1`、`PYTHONNOUSERSITE=1` を設定する。
- `PYTHONPATH` はアプリの `src` だけにし、親プロセスの値を足さない。

`EDGEAI_HOME` は両方の版で使う。standalone も `%EDGEAI_HOME%\bin\python\python\python.exe` を使う。
未設定時は `%LOCALAPPDATA%\EdgeAI` を使う。通常はユーザー環境変数を変更しない。
初回設定の最後に同意したときだけ、未設定の
`EDGEAI_HOME`、`LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY` を
`HKCU\Environment` へ書き、既存値は上書きしない。値は `user-env-written.json` に残さず、
変数名と SHA-256 だけを残す。削除は `configure.cmd --clear-user-env`。

client-setup の接続設定は、`site/config.json` に値が無いときだけ読む。

- Redmine: `REDMINE_URL`、`REDMINE_API_KEY`
- GitLab: `GITLAB_API_URL`、`GITLAB_TOKEN`
- LLM: `LAN_LLM_BASE_URL`、`LAN_LLM_MODEL`、`LAN_LLM_API_KEY`

API キーは `site/config.json` へ複写しない。

## 9. 自己点検

`install.py` の自己点検は、新 release を `current.txt` に切り替える前に実行する。
`build --dummy` が失敗したら導入を失敗させ、`doctor` の NO-GO は環境の事実として記録して
導入は止めない。Outlook や AI が無くてもデモデータで動くためである。

`verify.cmd` は現在の release に対して、`doctor --json` を `logs/doctor.json` に書き、
`build --dummy --no-write` と `logs --bundle` を実行して結果を画面に出し、入力を待たずに終了する。
`--no-write` を付けるため、確認のためのダミー描画で `data/view.json` の実データを書き換えない。

## 10. ログと持ち帰り

導入先のログは `<home>/logs` に集める。
`install-*.json`、`install-history.jsonl`、`doctor-latest.json`、`last-run.json`、
`run-history.jsonl`、`events.jsonl`、`usage.json`、`app.log`、`bundles/*.zip` を置く。
バンドルには `README.txt` と `manifest.json` を作る。
メールの内容、`view.json`、`site/config.json`、AI キャッシュは入れない。

## 11. 信頼と配布

- `manifest.json` は破損と改変の検出に使う。署名ではない。
- zip の SHA-256 を `latest.json` と `.sha256` に置く。
- 共有フォルダの書き込み権限を限定する。
- 署名が必要な場合は、会社の内部 CA か署名基盤に合わせて別途設計する。
- v0.1 は自己更新しない。新しい zip を人が選ぶ。

## 12. 再現性

ファイルの列挙はソートする。zip のタイムスタンプは作成時刻になるため、バイト単位の再現はせず、
同じソースと版数でも SHA-256 は作り直すたびに変わりうる。
配布時はその回の `latest.json` と `.sha256` を一緒に置き、版数、manifest、`latest.json` の
不一致を検出したら出荷しない。

## 13. 変更の仕方

| 変えたいもの | 直す場所 | 確認 |
|---|---|---|
| アプリのコード | `src/situation_board` | `tests`、`scripts/package.py` |
| 設定の雛形 | `config/site.example.json` | 導入時の `site` 生成 |
| 利用者向け文面 | `packaging/README.dist.md` | zip 直下の `README.md` |
| 導入の挙動 | `packaging/install.py` | `tests/test_package.py` |
| パッケージの構成 | `scripts/package.py` の `APP_INCLUDE` | zip 一覧、manifest |
| 版数 | `__init__.py` または `--version` | `latest.json`、`current.txt` |

## 14. テスト

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

`tests/test_package.py` は次を確認する。

- zip の必須ファイル、全ファイルの親フォルダの entry、manifest と runtime-manifest の SHA-256
- 実行時データが入っていないこと。展開が不完全なときは不足をまとめて表示し、
  `logs\install-failed-<日時>.json` を書くこと
- `install.py` が `releases/<版数>/app` を作り、`data_dir` と `logging.dir` を導入先へ向けること
- 同じ版の再実行は複写を飛ばし、`--force` で置き換わること。改変ファイルは照合で止まること
- 新版の導入で `site` と `data` が残り、`rollback` で前の版に戻ること
- client-setup 版に `runtime/` が入らず、standalone 版に runtime と `runtime-manifest.json` が入ること
- standalone の `launcher.cmd` が `%EDGEAI_HOME%` を使い、既存 Python を再利用すること
- 生成する `.cmd` が `set "PY=python"` を使わず、末尾 `\` のパス引数を渡さないこと
- runtime の Python が欠けた standalone は `stage=runtime` のログを残して止まること
- `doctor` が共有 `%EDGEAI_HOME%` の Python を確認すること
- `build_runtime.py` の zip 源とインストール済み源が同じ一覧と SHA-256 になること
- `build.ps1` が UTF-8 BOM 付きで供給元の順を案内し、`build.cmd` が ASCII、CRLF、BOM なしで呼ぶこと
- client-setup が無いビルド機でも standalone を作れること

## 15. 出荷前の最短手順

版を上げる前に、公開する文書を読み直す。
README（日本語と英語）の実装状況、`docs/guides/features.md`、`docs/guides/getting-started.md`、`docs/reference/implementation.md` が、いまの実装と合っているか確認する。
CHANGELOG は、前回の公開版との差分だけを書く。最初の公開版より前の内部の修正は書かない。

```bash
python3 scripts/check_release_notes.py
```

パッケージの前に、最新の振り返りが現在のコード変更を説明しているか確認する。
作業ツリーが clean で、`covers_commit` が最後のコード変更の commit と一致している必要がある。

```bash
python3 scripts/check_retrospective.py --latest --require-covers
```

Windows のビルド機では `scripts\build.cmd` を1回実行する。既定で client-setup と standalone の両方を作る。
片方だけ要るときは `-Profile client-setup` または `-Profile standalone` を付ける。

```bat
scripts\build.cmd
```

Linux / macOS で client-setup の zip から作るときは、テストの後に runtime とパッケージを作る。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --python-version 3.14.7 \
  --out build/runtime
python3 scripts/package.py --version <版数>
```

`dist/latest.json` の `precheck.tests`、`tests_passed`、`ui_text` が真であること、
既定では `profiles` に client-setup と standalone の2つの zip があることを確認する。
片方だけ作ったときは、そのプロファイルの zip を確認する。
ハッシュは `certutil -hashfile <zip> SHA256` でも確認できる。

作った zip が実際に展開して導入できることを、一時領域で確かめる。
毎回、共通キットの開発元で現在の配布先を確認する。以前の搬入用コピーは使わない。
配布元の版別フォルダーが並ぶ場所を `--common-latest` に指定する。共通キットはボードの `dist` に含めない。
`install.cmd` と `setup.cmd` を cmd.exe から実行する。実データ、実メール、実 AI は使わない。

```bat
python scripts\e2e_setup.py --profile all --common-latest "<共通キットの配布元>\dist\latest"
```

この検査は共通版の番号を日付と連番で比較する。最新版の ZIP と業務用 Python の整合性を確認し、一時領域でだけ使う。
最新版を確認できないときは前の版で代用しない。配布元を指定しない開発用の検査では共通版との互換性は未確認となる。
ボードの `dist` の最新 zip を展開し、次を確かめる。

- `Package:` の行に配布種別が出る。
- 日本語の完了要約と Python の扱いが出る。
- `current.txt` が zip の版と一致する。
- `runtime.json` の `python_mode` が `copied` か `shared` で、複写数が記録される。
- `airgap.setup` の `runtime_source` と `python_version` が入る。
- 同じ版の `setup.cmd` が止まらずに終わる。
- standalone は、導入した版の自己点検が通る。
- client-setup を、standalone の `runtime` が残るフォルダへ重ねて展開しても、配布種別を `profile.json` で決める。

`NG` が1つでもあれば配布しない。
client-setup だけを先に確かめるときも、`--common-latest` に配布元を指定する。
この検査が通っても、Outlook の実メール取得、エアギャップ機での起動、設定対話の内容は未確認のままである。

更新は、実 zip を2版作って `scripts\e2e_update.py` で確かめる。

```bat
python scripts\e2e_update.py
```

既定では client-setup の 0.1.900 と 0.1.901 を一時フォルダに作り、1版目を導入してから
`update.cmd` で2版目へ上げる。成功、同版、マニフェスト未設定・不在・壊れた JSON・ハッシュ不一致、
`rollback.cmd` を確かめる。版を変えるときは `--base-version` と `--target-version` を使う。
この検査も Windows の手動確認で、CI には入れない。

その後、[airgap-deploy.md](airgap-deploy.md) の Phase 1 へ進む。
