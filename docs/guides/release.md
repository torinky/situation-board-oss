---
status: active
type: guide
owner: torinky
updated: 2026-11-30
applies_to: v0.1.46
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

パッケージを作る前に、`retrospective` スキルを実行し、学びを GitHub の issue か `docs/design-decisions.md` に残す。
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
python3 scripts/docs_check.py
python3 scripts/check_windows_constraints.py
```

client-setup の zip があれば、runtime とパッケージも作れる。
`--from-python` は Windows でだけ使う。

```bash
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --python-version 3.14.7 \
  --out build/runtime
python3 scripts/package.py --version <版数>
```

### 2.2 Windows のビルド機

ビルドはエアギャップ内では行わない。
エアギャップ外の Windows マシンで行い、完成した zip だけを持ち込む。

Windows では `scripts\build.ps1` を使う。
`scripts\build.cmd` は `build.ps1` を `-ExecutionPolicy Bypass` で呼ぶ薄い入口である。
`build.ps1` は別プロジェクトの配布スクリプト（`pack-distribute.ps1`）に合わせ、
引数、時刻付きログ、手順ごとの所要、失敗時の停止を持つ。

既定は standalone である。client-setup が手元にあるときだけ zip を渡す。

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile all
```

`build.ps1` は次の順で runtime の供給元を選ぶ。

1. `-ClientSetupZip`
2. `-SourceDir`（既定は `%EDGEAI_HOME%`、未設定なら `%LOCALAPPDATA%\EdgeAI`）の `bin\python\python\python.exe`
3. ビルド機の Python（作業用の複製を `build/runtime-src` に作り、pywin32 はその複製にだけ入れる）

3 番目では、ビルド機の Python 環境を変更しない。
ネットワークのないビルド機では `-Pywin32Wheel` に pywin32 の wheel を渡す。

ビルドに使う Python は、`-PythonExe`、`.venv\Scripts\python.exe`、
`%EDGEAI_HOME%\bin\python\python\python.exe`、`py -3`、`python` の順で探す。
`-SkipPrecheck` は開発中の確認だけに使う。出荷には使わない。
テストと `compileall` は `package.py` が行う。
`build.ps1` は UTF-8 BOM 付き、`build.cmd` は ASCII、CRLF、BOM なしにする。

`-Profile all` は `client-setup` と `standalone` を同じソースから作る。
`-Profile client-setup` だけなら runtime は要らない。Python のない配布先には standalone が必要である。
`-Profile standalone` は既定であり `build/runtime` を使う。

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
`--version` を省略すると `src/situation_board/__init__.py` の `__version__` を使う。
同じ版数で作り直すと、同じ名前の zip を置き換える。
出荷済みの版数を再利用しない。
修正版は `<版数>` の値を上げる。日付運用なら `20261118` のようにする。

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
理由は、導入先の `cmd.exe` が CP932 で動く場合があり、UTF-8 BOM や日本語の `rem` が文字化けの原因になったためである。
ASCII は CP932 と UTF-8 の両方で同じに読める。
`setup.cmd`、`install.cmd`、および `install.py` が作る `launcher.cmd`、`rollback.cmd`、`verify.cmd` のすべてに適用する。
`scripts/package.py` は梱包時に `.cmd` を ASCII 以外なら停止し、CRLF に正規化する。
`verify_zip` でも BOM、非 ASCII、LF だけの `.cmd` を拒否する。
`tests/test_package.py` が同じ条件を検査する。

client-setup は `setup.cmd` を UTF-8 BOM + `chcp 65001` で配っている。
しかし、今回の導入先では SJIS でないと動かず、後続の生成スクリプトも文字化けした。
そのため SituationBoard では、環境依存の少ない ASCII 固定を採用する。

### 3.2 runtime の作り方

`scripts/build_runtime.py` は、client-setup の配布 zip か、
インストール済み client-setup の Python home から
`bin/python/python` の Python 本体、標準ライブラリ、`pywin32` だけを取り出す。

- `--client-setup-zip <zip>`: 配布 zip から取る。出荷時の既定。
- `--source-dir <python-home>`: `%EDGEAI_HOME%\bin\python\python` のような
  `python.exe` があるフォルダから取る。Windows のビルド機向け。

入れるもの:

- `python.exe`、`python3.dll`、`python314.dll`、`vcruntime140*.dll`
- `DLLs/`
- `Lib/`（`site-packages` を除く）
- `Lib/site-packages/` の `win32`、`win32com`、`win32comext`、`pywin32_system32`、`pywin32.pth`、`pywin32.version.txt`、`pythoncom.py`

入れないもの:

- Node、MCP、VS Code、Playwright
- pandas、numpy、Pillow などの無関係な site-packages
- client-setup の設定、ログ、証明書

runtime は `runtime-meta.json` と `runtime-manifest.json` を持つ。
`runtime-manifest.json` は runtime 内の全ファイルの SHA-256 を持つ。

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
次の必須ファイルが無い manifest は不合格にする。

- `profile.json`
- `install.py`
- `install.cmd`
- `setup.cmd`
- `README.md`
- `app/run.py`
- `app/src/situation_board/__main__.py`

standalone はさらに `runtime/runtime-manifest.json` と
`runtime/bin/python/python/python.exe` を必須にする。
`runtime-manifest.json` は runtime 内の全ファイルを照合する。
パスは相対パスだけを許す。
`..` と絶対パスは拒否する。
重複パスも拒否する。

## 5. 事前検査

`scripts/package.py` は zip を作る前に次を実行する。

1. `python -m unittest discover -s tests`
2. `python -m compileall -q src`
3. 全ファイルの SHA-256 を manifest に記録
4. zip 作成
5. zip を開き直し、manifest と runtime-manifest の全ファイルの SHA-256 を再照合
6. 実行時データが混入していないか確認
7. 両プロファイルの `app/` が同じ SHA-256 か確認する（テスト）

テストが失敗した場合、`compileall` が失敗した場合、zip の再照合が失敗した場合は、zip を出荷しない。
`--skip-tests` は開発中の確認だけに使う。
その場合、manifest の `precheck.tests` は偽になる。

## 6. 何を入れるか

入れる。

- `src/situation_board` の実行コード
- `config/config.example.json` と `config/site.example.json`
- `fixtures/mock` の匿名データ
- `tests`
- `docs`
- `run.py`、`pyproject.toml`、`README.md`
- `install.py`、`install.cmd`、`setup.cmd`、利用者向け `README.md`
- `profile.json`
- standalone だけ、`runtime/` と `runtime-manifest.json`

入れない。

- `data/`、`site/`、`logs/`、`releases/`
- `view.json`、`ai-cache.json`
- `dist/`、`.git/`、`__pycache__/`
- 会社固有の設定、API キー、メール本文
- 開発機の絶対パス

`app/docs` には設計資料を入れる。
利用者向けの案内は zip 直下の `README.md` であり、`app/README.md` は開発者向けである。

## 7. 版数と更新

- 版数は `manifest.json`、zip 名、`latest.json`、`current.txt` に一致させる。
- zip 名の版数と `src/situation_board/__init__.py` の `__version__` も一致させる。持ち帰りログの README は `__version__` を書く。
- 導入先は `releases/<版数>/app` に版数別で置く。
- `current.txt` が起動対象を決める。
- 更新は新版を追加し、`current.txt` を切り替える。
- 旧版は残す。`rollback.cmd` で戻せる。
- 同じ版をもう一度実行したときは複写を飛ばし、設定案内だけを行う。
  起動用ファイルは書き直す。
- 複写の後で失敗した場合、残った `releases/<版数>` の版数が同じなら
  次回は複写を飛ばして自己点検からやり直す。
- 同じ版を複写し直す場合は `setup.cmd --force` を使う。
- `site` と `data` は版数に関係なく共有する。

## 8. 導入スクリプトの責務

`install.py` は次を行う。

1. `manifest.json` と `profile.json` の読み込み
2. アプリ側の全ファイルの SHA-256 照合
   欠落と不一致は1件目で止めず、最後まで集めてから止まる。
   照合に失敗したときは、`logs\install-failed-<日時>.json` に
   不足数、不一致数、パスの一覧を書く。件名、本文、`site`、`data` は書かない。
   展開が不完全なら、展開し直す手順を画面に出す。
3. standalone は `runtime-manifest.json` で runtime の全ファイルを照合する。
4. `app/` を `releases/<版数>/app` へ複写する。
   同じ版を現在使っていて `--force` が無ければ複写しない。
5. standalone は `runtime/bin/python` を `%EDGEAI_HOME%\bin\python` へ複写する。
   既存の `%EDGEAI_HOME%\bin\python\python\python.exe` があれば再利用する。
   `--force` のときだけ、その Python の木を置き換える。
6. `site/config.json` が無ければ作る。
   `app.data_dir` は `<home>/data`、`logging.dir` は `<home>/logs` に固定する。
   `environment.edgeai_home` と `environment.python` は、実際に選んだ共有 Python を指す。
7. `runtime.json` に、選んだ Python の出所、版、絶対パス、`edgeai_home` を書く。
8. `launcher.cmd`、`rollback.cmd`、`verify.cmd`、`configure.cmd`、
   `tools/install.py`、`tools/configure.py` を書く。
   起動用 `.cmd` は `runtime.json` の選択を固定し、起動のたびに Python を探さない。
9. `doctor` と `build --dummy` を実行する。
   同じ版を複写しなかったときは省略する。
10. `logs/install-<日時>.json` と `install-history.jsonl` を書く

`install.py` は外部へ送信しない。
`site` と `data` を消さない。
管理者権限を要求しない。
ユーザー環境変数とマシン環境変数を変更しない。

### 8.1 環境変数の扱い

環境変数は、プロセスの起動時にだけ設定する。
`setx`、レジストリ、システム PATH は使わない。

- `SB_HOME`: `launcher.cmd` の場所。
- `SB_RUNTIME_SOURCE`: `client-setup` または `standalone`。`doctor` が読む。
- `SB_VERSION`: `current.txt` から読む版数。
- `PYTHONUTF8=1`、`PYTHONIOENCODING=utf-8`、`PYTHONUNBUFFERED=1`。
- `PYTHONNOUSERSITE=1`: 利用者 site を読まない。
- `PYTHONPATH`: アプリの `src` だけ。親プロセスの値を足さない。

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
`build --dummy` が失敗したら、導入を失敗させる。
`doctor` の NO-GO は環境の事実として記録し、導入自体は止めない。
Outlook や AI が無くても、デモデータで動くためである。

`verify.cmd` は現在の release に対して次を行う。

1. `doctor --json` を `logs/doctor.json` に書く
2. `build --dummy`
3. `logs --bundle`
4. 結果を画面に表示する

## 10. ログと持ち帰り

導入先のログは `<home>/logs` に集める。

- `install-<日時>.json`
- `install-history.jsonl`
- `doctor-latest.json`
- `last-run.json`
- `run-history.jsonl`
- `events.jsonl`
- `usage.json`
- `app.log`
- `bundles/*.zip`

`README.txt` と `manifest.json` はバンドル内に作る。
メールの内容、`view.json`、`site/config.json`、AI キャッシュは入れない。

## 11. 信頼と配布

- `manifest.json` は破損と改変の検出に使う。署名ではない。
- zip の SHA-256 を `latest.json` と `.sha256` に置く。
- 共有フォルダの書き込み権限を限定する。
- 署名が必要な場合は、会社の内部 CA か署名基盤に合わせて別途設計する。
- v0.1 は自己更新しない。新しい zip を人が選ぶ。

## 12. 再現性

- ファイルの列挙はソートする。
- zip のタイムスタンプは作成時刻になるため、バイト単位の再現はしない。
- 同じソースと同じ版数でも、zip の SHA-256 は作り直すたびに変わりうる。
- 配布時は、その回の `latest.json` と `.sha256` を一緒に置く。
- 版数、manifest、`latest.json` の不一致を検出したら出荷しない。

## 13. 変更の仕方

| 変えたいもの | 直す場所 | 確認 |
|---|---|---|
| アプリのコード | `src/situation_board` | `tests`、`scripts/package.py` |
| 同梱する設定の雛形 | `config/site.example.json` | 導入時の `site` 生成 |
| 利用者向け文面 | `packaging/README.dist.md` | zip 直下の `README.md` |
| 導入の挙動 | `packaging/install.py` | `tests/test_package.py` |
| パッケージの構成 | `scripts/package.py` の `APP_INCLUDE` | zip 一覧、manifest |
| 版数 | `src/situation_board/__init__.py` または `--version` | `latest.json`、`current.txt` |

## 14. テスト

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

`tests/test_package.py` は次を確認する。

- zip に必須ファイルがある
- zip に全ファイルの親フォルダの entry がある
- manifest と runtime-manifest の SHA-256 が zip 内と一致する
- 実行時データが入っていない
- 展開が不完全なとき、不足をまとめて表示し、`logs\install-failed-<日時>.json` を書く
- 展開した `install.py` が `releases/<版数>/app` を作る
- `site/config.json` の `data_dir` と `logging.dir` が導入先を向く
- 同じ版の再実行は複写を飛ばし、`--force` で置き換わる
- 生成した `configure.cmd` と `rollback.cmd` が、末尾 `\` のパス引数を渡さない
- 改変されたファイルは照合で止まる
- 新版の導入で `site` と `data` が残る
- `rollback` で前の版に戻る
- client-setup 版に `runtime/` が入らない
- standalone 版に runtime と `runtime-manifest.json` が入る
- standalone の `launcher.cmd` が `%EDGEAI_HOME%` を使い、
  `%SB_HOME%runtime\...` を使わない
- standalone は既存の `%EDGEAI_HOME%\bin\python` を再利用する
- 生成する `.cmd` に `set "PY=python"` のフォールバックがない
- runtime の Python が欠けた standalone は、`stage=runtime` のログを残して止まる
- `doctor` は standalone でも共有 `%EDGEAI_HOME%` の Python を確認する
- `build_runtime.py` の zip 源とインストール済み源が、同じファイル一覧と SHA-256 になる
- `scripts/build.ps1` が UTF-8 BOM 付きで、既定の standalone と供給元の順を案内する
- `scripts/build.cmd` が ASCII、CRLF、BOM なしで、`build.ps1` を呼ぶ
- client-setup が無いビルド機でも、ビルド機の Python から standalone を作れる

## 15. 出荷前の最短手順

Windows のビルド機では `scripts\build.cmd` を1回実行する。既定は standalone である。

```bat
scripts\build.cmd
```

client-setup も同じ版で出すときは `-Profile all` を付ける。
Linux / macOS で client-setup の zip から作る場合は、次の順で実行する。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --python-version 3.14.7 \
  --out build/runtime
python3 scripts/package.py --version <版数>
python3 -m json.tool dist/latest.json
sha256sum dist/situation-board-<版数>-standalone.zip
```

Windows では `scripts\build.cmd` が同じ作成を行う。
`build.cmd` は `build.ps1` を呼び、`latest.json` と zip の SHA-256 を突き合わせる。
ハッシュは `certutil -hashfile <zip> SHA256` でも確認できる。

`dist/latest.json` の `precheck.tests` が真、`tests_passed` が真、
既定では `profiles` に standalone の zip があることを確認する。
`-Profile all` で作ったときは、2つの zip があることを確認する。
その後、[airgap-deploy.md](airgap-deploy.md) の Phase 1 へ進む。
