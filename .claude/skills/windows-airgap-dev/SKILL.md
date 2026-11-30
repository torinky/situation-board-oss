---
name: windows-airgap-dev
description: Windows とエアギャップ先の制約を、macOS や Linux の開発機でも模擬して確認する。Windows 固有の分岐、改行、環境変数、COM、ネットワークなしの挙動を触るときに使う。
---

# Windows とエアギャップの模擬

製品は Windows でだけ動く。開発機は macOS のこともある。
この手順は、Windows 実機がなくても先に落とせる失敗を落とすためのものである。
制約の一覧は `docs/reference/windows-dev.md` と `docs/reference/constraints.md` にある。

## 1. まず検査する

```bash
python3 scripts/check_windows_constraints.py
```

`.cmd` の改行と文字、`.ps1` の BOM、`ZoneInfo`、`shell=True`、環境変数の書き込み、実パスを見る。
NG が出たら、実装より先に直す。

## 2. Windows 固有の分岐をテストで固定する

- `is_windows()` は `mock.patch.object(sources, "is_windows", return_value=True)` で両側を試す。
- 非 Windows の既定は `sources.load_calendar` の `mode=auto` が dummy に落ちること。
- 予定表と Outlook のテストは、設定で `mode=dummy` を明示する。
  実機の `config.example.json` は `auto` なので、明示しないと Windows で COM に進む。

## 3. ファイルロックを再現する

Windows は開いたままのファイルを消せない。
テストの `tearDown` で `close_logs()` を呼ぶ。
SQLite の接続も閉じる。
`TemporaryDirectory.cleanup()` が `WinError 32` になったら、閉じ忘れを疑う。

## 4. ネットワークなしを再現する

- テストは `dummy` と匿名 fixture だけで回す。
- AI と埋め込みの到達性は `scripts/probe_endpoints.py` で別に確認する。
- 実行時に `pip` と `npm` を呼ばない。依存は同梱する。
- 取得に失敗したときは、最後に成功したスナップショットを `as of` 付きで出す。

## 5. エアギャップ先の Python を模擬する

- client-setup があるなら `%EDGEAI_HOME%\bin\python\python` を使う。
- 無いなら standalone の runtime を `%EDGEAI_HOME%\bin\python` に置く。
- どちらも既存の Python を再利用する。別の場所に Python を置かない。
- 環境変数は `set` でプロセス内だけに置く。ユーザー環境変数を書かない。

## 6. 模擬できないもの

- Outlook Classic の COM 呼び出しと Object Model Guard。
- PowerShell の実行ポリシーとアプリ実行制御。
- 実際の `%LOCALAPPDATA%` の権限とウイルス対策の遅延。
- これらは `docs/reference/constraints.md` の §6 に残し、Windows 実機で確認する。

## 7. 閉じ方

1. `scripts/check_windows_constraints.py` を OK にする。
2. `scripts/check.cmd`（Windows）か 3 つのコマンド（macOS）を通す。
3. CI の `windows-latest` と `macos-latest` が緑になることを確認する。
4. 実機でしか確認できない項目を、未確認として振り返りに残す。
