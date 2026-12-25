---
status: active
type: reference
owner: torinky
updated: 2026-12-23
applies_to: next
supersedes: []
superseded_by: null
---

# CLI リファレンス

この文書は、v0.1 のコマンドと引数をまとめる。
環境確認の見方は [../guides/troubleshooting.md](../guides/troubleshooting.md)、
配布物の作成は [../guides/release.md](../guides/release.md) を参照する。

## 1. アプリ

Linux の開発環境では、`PYTHONPATH=src` を付けてモジュールを起動する。

```bash
PYTHONPATH=src python3 -m situation_board doctor
PYTHONPATH=src python3 -m situation_board build --dummy
PYTHONPATH=src python3 -m situation_board serve --no-browser
PYTHONPATH=src python3 -m situation_board logs --bundle
```

または:

```bash
python3 run.py
```

| コマンド | 役割 |
|---|---|
| `doctor` | 環境確認を表示する。`--json` で JSON を出す |
| `build` | 表示用データ（`view.json`）を作る。`--dummy` で fixture を使う |
| `build --no-write` | 表示用データを保存せず、描画の結果だけを確認する |
| `serve` | ローカル画面を起動する。`--port`、`--no-browser` を受ける |
| `demo` | fixture で画面を起動する。`--port`、`--no-browser` を受ける |
| `logs` | ログの一覧を出す。`--bundle` で持ち帰り zip を作る |

共通の引数:

| 引数 | 意味 |
|---|---|
| `--config` | 設定ファイルを明示する |
| `--dummy` | fixture をデータ源にする |
| `--version` | 版数を表示する |

`serve` の既定は `http://127.0.0.1:8765/`。
ポートが使用中なら、空きポートを自動で選ぶ。
同じデータ置き場で1つだけ起動し、2回目の起動は既存の画面を開く。
`--port` を指定したときは、そのポートを使えなければ止まる。
`--no-browser` を付けない場合は、起動後に既定のブラウザを開く。
`launcher.cmd` は `python.exe` で起動し、コンソールに進捗を出す。
コンソールを出したくないときは `SB_QUIET=1` を設定してから起動する。

## 2. 配布と検査

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/package.py --version 0.1.1
python3 scripts/check_mock.py
python3 scripts/check_ui_text.py
```

| コマンド | 役割 |
|---|---|
| `scripts/build.ps1` | Windows のビルド機で runtime と2種類の zip を作る |
| `scripts/build.cmd` | `build.ps1` を `-ExecutionPolicy Bypass` で呼ぶ薄い入口 |
| `scripts/build_runtime.py --client-setup-zip <zip>` | client-setup の配布 zip から runtime を作る |
| `scripts/build_runtime.py --source-dir <python-home>` | インストール済み client-setup の Python home から runtime を作る |
| `scripts/package.py --version <version>` | 配布 zip、`latest.json`、`.sha256` を `dist/` に作る |
| `scripts/package.py --skip-tests` | テストを省略する。開発中の確認だけに使う |
| `scripts/check_mock.py` | `mock/` と `fixtures/mock/` の規則を検査する |
| `scripts/check_ui_text.py` | 画面に出る日本語の UI テキストを検査する |
| `python3 -m compileall -q src` | 構文を検査する |

Windows のビルドはエアギャップ外で行う。
`scripts\build.cmd` は `-PythonExe`、`.venv\Scripts\python.exe`、
`%EDGEAI_HOME%\bin\python\python\python.exe`、`py -3`、`python` の順で
ビルドに使う Python を探し、runtime と `package.py` を実行する。
既定は client-setup と standalone の両方である。片方だけ要るときは `-Profile` を付ける。
`-ClientSetupZip` を指定しない場合は、`%EDGEAI_HOME%\bin\python\python` を使う。
どれも無ければ、ビルド機の Python から runtime を作る。

`package.py` は、テストと `compileall` が通ったものだけを出荷する。
`--skip-tests` を付けた場合、`manifest.json` の `precheck.tests` は偽になる。

## 3. Windows の入口

| ファイル | 役割 |
|---|---|
| `setup.cmd` | 利用者が実行する導入の入口 |
| `install.cmd` | `setup.cmd` から呼ばれる入口 |
| `launcher.cmd` | 導入後にアプリを起動する |
| `verify.cmd` | 現在の release に対して環境確認、ダミー描画（`view.json` は書き換えない）、ログ作成を行い、入力を待たずに終了する |
| `rollback.cmd` | 直前の release に戻す |

```bat
setup.cmd
%LOCALAPPDATA%\SituationBoard\launcher.cmd
%LOCALAPPDATA%\SituationBoard\verify.cmd
%LOCALAPPDATA%\SituationBoard\rollback.cmd
```

同じ版をもう一度実行すると、複写を飛ばして設定案内だけを行う。
複写し直すときは `setup.cmd --force` を使う。
`site` と `data` は版数から分離し、更新で消さない。
ビルド用の `build.ps1` と `build.cmd` は配布 zip に入れない。

## 4. 終了コード

- `doctor`、`build`、`logs` は、確認やビルドが完了すれば 0 を返す。
- 環境の NO-GO は終了コードにしない。状態として表示する。
- `package.py` は、テスト、`compileall`、zip の再照合のどれかが失敗したら非 0 で止まる。
