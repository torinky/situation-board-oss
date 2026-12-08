---
status: active
type: reference
owner: torinky
updated: 2026-11-30
applies_to: v0.1.47
supersedes: []
superseded_by: null
---

# Windows での開発と macOS からの確認

製品の動作対象は Windows だけである。macOS は開発と CI の確認にだけ使う。
この文書は、Windows でだけ起きる問題と、macOS から同じ問題を先に見つける方法をまとめる。
エアギャップ先の制約は [constraints.md](constraints.md) にある。

## 1. 前提

- 製品: Windows 10/11、標準ユーザー、ネットワークなし、Outlook Classic。
- 開発の主環境: Windows 11 と Python 3.14。
- macOS: Python 3.10 以上。開発用であり、製品の動作対象ではない。
- 配布: Windows のビルド機で `scripts\build.cmd` を実行する。既定は client-setup と standalone の両方。

開発の主環境は Windows ネイティブである。
clone は NTFS 上に置き、`core.autocrlf=false`、`core.symlinks=true` を設定する。
Windows 以外の環境は補助で、同じツリーを両方から編集しない。
セットアップと日常の手順は [../guides/dev-environment.md](../guides/dev-environment.md) にある。

## 2. パス

### 2.1 長さ

Windows のパスは 260 文字で切れることがある。
`build\` の下で深い階層を作ると失敗する。
パスは `pathlib.Path` で組み立て、文字列の連結で `..` を足さない。

### 2.2 区切りと大文字小文字

Windows は `\` と `/` の両方を受け付け、大文字小文字を区別しない。
macOS の APFS も既定では区別しない。Linux の CI だけが区別する。
パスの比較は、`resolve()` した同士で行う。
2026-11-26 の振り返りに、`/var` の解決で詰まった記録がある。

### 2.3 OneDrive

OneDrive の同期対象では、書き込み直後の読み取りと削除が失敗することがある。
リポジトリは OneDrive の外に置く。
`%USERPROFILE%\dev\` のような同期されない場所を使う。

## 3. 改行と文字コード

| 種類 | 規則 | 検査 |
| --- | --- | --- |
| `.cmd` | CRLF、ASCII、BOM なし | `scripts/package.py` の zip 自己検査 |
| `.ps1` | UTF-8 BOM 付き | `scripts/build.ps1` の NOTE |
| `.py`、`.md`、`.json` | LF、UTF-8 | `.gitattributes` と `scripts/docs_check.py` |

Windows のコンソールは既定で cp932 である。
日本語が化けるときは `chcp 65001` と `PYTHONUTF8=1` を使う。
`.cmd` に日本語を書かない。zip の自己検査が非 ASCII を拒否する。

作業領域の複製で改行だけが変わることがある。
差分を捨てる前に、CRLF を LF に直した内容を比べて、本文の差が無いことを確かめる。
`git diff --ignore-cr-at-eol` はファイル一覧を絞らないため、判断には使わない。
改行の属性は、内容が同じファイルには再適用されない。
属性を変えたときや、`.cmd` が LF のままのときは、ファイルを消して `git checkout` し直す。

## 4. ファイルロック

Windows は、開いたままのファイルを削除できない。
`TemporaryDirectory.cleanup()` は `WinError 32` で失敗する。
ログのハンドラは `close_logs()` で閉じる（`src/situation_board/logging_util.py`）。
SQLite の接続も閉じる。
この失敗は macOS では起きないため、CI の Windows ジョブでだけ見つかる。

## 5. 時刻とタイムゾーン

Windows の Python には IANA の tzdata が入っていない。
`ZoneInfo("Asia/Tokyo")` は `ZoneInfoNotFoundError` になる（2026-11-29 実測）。
アプリはタイムゾーン名に依存せず、ローカル時刻と固定のオフセットで計算する。
テストでも `ZoneInfo` を使わない。
Linux と macOS では動くため、Windows の CI でだけ落ちる。

## 6. シンボリックリンク

`core.symlinks=false` の環境では、git の symlink はパス文字列のテキストファイルになる。
`.claude/skills/retrospective` がこれに当たる。
OpenCode は `.opencode/skills/retrospective` の実体を読むため影響を受けない。
Claude Code を使うときは、実体のディレクトリを直接指定する。
symlink を戻すと `git status` が汚れるため、勝手に作り直さない。

## 7. COM と Outlook

- pywin32 は Windows だけで使う。`sys_platform == 'win32'` の optional 依存に置く。
- COM は別プロセスに隔離する。サーバプロセスから直接呼ばない。
- macOS ではメールを取得できない。`mode=auto` は非 Windows で dummy に落ちる。
- テストは dummy と匿名 fixture だけで回す。実データを使わない。
- Object Model Guard が出たときは、COM の失敗として記録する。

## 8. 環境変数

- 読む: `EDGEAI_HOME`、`LOCALAPPDATA`、`USERPROFILE`、`APPDATA`。
- 書かない: ユーザー環境変数とマシン環境変数。
- 設定は `set` でプロセス内だけに置く。終了すれば消える。
- ログでは `%USERPROFILE%` などに置換してから残す。
- macOS では `HOME` を使う。`Path.home()` が両方を扱う。

## 9. エアギャップ

- 実行時に `pip` と `npm` を使わない。
- 実行時の依存は同梱する。`dependencies` は空のままにする。
- ビルド機はネットワークを使ってよい。wheel を渡す経路も用意する（`--pywin32-wheel`）。
- 情報源は読み取り専用にする。送信、削除、移動をしない。
- 外部チケットは作成も更新もしない。画面を開くだけにする。

## 10. 実行ポリシーと管理者権限

- 配布先は `.cmd` から入る。`.ps1` を必須にしない。
- 管理者権限を要求しない。
- `scripts/build.ps1` はビルド機でだけ使う。
- `.cmd` は `-ExecutionPolicy Bypass` を付けて `build.ps1` を呼ぶ薄い入口にする。

## 11. macOS から確認できること

| 確認 | 方法 |
| --- | --- |
| 単体テスト | `PYTHONPATH=src python3 -m unittest discover -s tests` |
| Windows 固有の分岐 | `is_windows()` を mock する（`tests/test_sources.py`） |
| 改行と BOM | `python3 scripts/check_windows_constraints.py` |
| 文書のリンクと長さ | `python3 scripts/docs_check.py` |
| 実機でしか出ないもの | CI の `windows-latest` |

macOS で通っても Windows で通るとは限らない。逆も同じである。
両方を CI で回す。
Windows 実機でしか確認できない項目は [constraints.md](constraints.md) の §6 に残す。

## 12. チェックリスト

- [ ] `.cmd` は CRLF、ASCII、BOM なし
- [ ] `.ps1` は UTF-8 BOM 付き
- [ ] 開いたファイルと接続を閉じた
- [ ] `ZoneInfo` を使っていない
- [ ] ユーザー環境変数とマシン環境変数を書いていない
- [ ] 実行時に `pip` を呼んでいない
- [ ] 実パス、会社名、件名、本文を差分に入れていない
- [ ] 変更後に `scripts\check.cmd`（Windows）か 3 つのコマンド（macOS）を通した
