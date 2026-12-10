# scripts

配布と検査のスクリプト。

## 配布物

| ファイル | 役割 | 実行場所 |
|---|---|---|
| `build.ps1` | Windows で runtime と配布 zip を作る。既定は standalone | エアギャップ外のビルド機 |
| `build.cmd` | `build.ps1` を `-ExecutionPolicy Bypass` で呼ぶ薄い入口 | エアギャップ外のビルド機 |
| `check.cmd` | Git hooks を設定し、unittest、`check_mock.py`、`check_ui_text.py`、`check_ui_state.py`、`docs_check.py`、`check_harness.py`、`check_windows_constraints.py` を順に通す薄い入口 | Windows の開発機 |
| `install_git_hooks.py` | `core.hooksPath` を `.githooks` に向け、コミット前の UI テキスト検査を有効にする | 開発環境 |
| `install_git_hooks.cmd` | `install_git_hooks.py` を呼ぶ Windows の入口 | Windows の開発機 |
| `build_runtime.py` | client-setup の zip、インストール済み Python、ビルド機の Python から、単体版の Python と pywin32 を取り出す | 公開者の環境 |
| `package.py` | アプリと runtime をまとめ、manifest、SHA-256、`latest.json` を作る。事前検査に unittest、UI テキスト、compileall を含む | 公開者の環境 |
| `check_mock.py` | モックと fixture の禁止事項を検査する | 開発環境 |
| `check_ui_text.py` | 画面に出る日本語の UI テキストを検査する | 開発環境 |
| `docs_check.py` | 文書のリンク、frontmatter、長さを検査する | 開発環境 |
| `check_windows_constraints.py` | Windows でだけ壊れる書き方を検査する | 開発環境 |
| `retro_evidence.py` | 振り返りの証拠を集める | 開発環境 |
| `issue_audit.py` | GitHub の issue と git log を突き合わせ、チェックボックスと進捗の反映漏れを一覧にする | 開発環境 |
| `e2e_setup.py` | 実配布 zip を一時領域へ展開し、`install.cmd` と `setup.cmd` を cmd.exe から実行して導入結果を確かめる | 配布前の Windows |
| `e2e_update.py` | 実配布 zip を2版作り、1版目を導入して `update.cmd` の成功、同版、失敗、戻すところを cmd.exe から確かめる | 配布前の Windows |
| `e2e_mail_scenarios.py` | 匿名のメール列で、取得、スレッド、分類、回答候補、非表示の診断ログまでを通す | 分類の変更時 |
| `probe_endpoints.py` | AI と埋め込みの到達性を確認する | 開発環境 |

配布 zip の中の `install.cmd`、`setup.cmd`、`install.py` は `packaging/` にある。
`scripts/launcher.cmd` は開発用であり、配布 zip には入れない。

## 開発機での検証

Linux / macOS では、テスト、モック検査、文書検査を順に実行する。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/check_ui_text.py
python3 scripts/check_ui_state.py
python3 scripts/docs_check.py
python3 scripts/check_harness.py
python3 scripts/check_windows_constraints.py
```

Windows の開発機では `scripts\check.cmd` を1回実行する。

```bat
scripts\check.cmd
```

`check.cmd` は `.venv\Scripts\python.exe` があればそれを使い、なければ `python` を使う。
CI と同じ順序で止まるので、最初に失敗した検査だけを直せばよい。

`check_ui_text.py` は、画面に出る日本語だけを検査する。
既定では error だけが失敗する。`--strict` を付けると warning も失敗にする。
例外は、対象行の前後1行に `// ui-text: ignore` または `<!-- ui-text: ignore -->` を置く。
規則と対象は `docs/reference/ui-text-guidelines.md` の 3.6 にある。

## Git hooks

初回だけ、リポジトリのルートで次を実行する。

```bash
python3 scripts/install_git_hooks.py
```

Windows では `scripts\install_git_hooks.cmd` を実行してもよい。
`scripts\check.cmd` も先頭で同じ設定を行う。

`core.hooksPath` が `.githooks` になり、UI ファイルをステージしたコミットの前に
`check_ui_text.py` が動く。UI ファイルをステージしていないコミットでは動かない。
フックを外すときは `git config --local --unset core.hooksPath` を実行する。

## 単体版の runtime

次の3つの供給元から作れる。

```bash
# 1. client-setup の配布 zip
python3 scripts/build_runtime.py \
  --client-setup-zip /path/to/client-setup.zip \
  --python-version 3.14.7 \
  --out build/runtime

# 2. インストール済み client-setup の Python home
python3 scripts/build_runtime.py \
  --source-dir /path/to/EdgeAI/bin/python/python \
  --out build/runtime

# 3. ビルド機の Python（Windows でだけ使える）
python3 scripts/build_runtime.py \
  --from-python .venv/Scripts/python.exe \
  --out build/runtime
```

引数を省くと、インストール済み client-setup、ビルド機の Python の順に探す。
`EDGEAI_HOME` があれば、その Python を優先する。

- client-setup の `bin/python/python` から、Python 本体、標準ライブラリ、pywin32 だけを取る。
- Node、MCP、VS Code、無関係な site-packages は入れない。
- `runtime-meta.json` と `runtime-manifest.json` を書く。
- `--from-python` は、作業用の複製を `build/runtime-src` に作り、pywin32 はその複製にだけ入れる。
  ビルド機の Python 環境は変更しない。
- ネットワークのないビルド機では `--pywin32-wheel path\to\pywin32.whl` を渡す。
- Windows 用 pywin32 の実行確認は Linux ではできない。Windows 実機で Outlook の1件読みを行う。
- 導入時は `runtime/bin/python` を `%LOCALAPPDATA%\EdgeAI\bin\python` へ置く。
  client-setup が既にある PC では、その Python を再利用する。別の場所に Python を置かない。

## 配布物の作成

既定は standalone（Python を同梱する）である。
client-setup が要るときだけ `-Profile all` か `-Profile client-setup` を指定する。
ビルドはエアギャップ内では行わない。

Windows のビルド機では `scripts\build.cmd` を使う。

```bat
scripts\build.cmd
scripts\build.cmd -ClientSetupZip C:\path\to\client-setup.zip
scripts\build.cmd -Profile all -Version 0.1.47
scripts\build.cmd -Pywin32Wheel C:\path\to\pywin32-312-cp314-cp314-win_amd64.whl
```

- 引数なし: ビルド機の Python から runtime を作り、standalone を1つ作る。
- `-ClientSetupZip` か `-SourceDir`: その Python から runtime を作る。
- `-Profile all`: `client-setup` と `standalone` を同じソースから作る。
- `-Profile client-setup`: アプリだけを作る。Python のない配布先には standalone が必要である。
- `-SkipPrecheck` は開発中の確認だけに使い、出荷には使わない。

Linux / macOS の開発機では、テストと文書検査までを行う。
配布 zip は Windows のビルド機で作る。

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/docs_check.py
python3 scripts/check_windows_constraints.py
```

## 禁止

- 配布先で `.ps1` を必須にしない。ビルド機は `scripts\build.ps1` を使ってよい。
- 共有フォルダの zip を直接実行しない。
- 実行中のリリースを削除しない。
- 管理者権限を要求しない。
- `pip` を実行時に使わない。
- 会社固有のパスをスクリプトに埋め込まない。
- ユーザー環境変数とマシン環境変数を変更しない。
