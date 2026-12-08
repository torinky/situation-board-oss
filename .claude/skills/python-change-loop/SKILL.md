---
name: python-change-loop
description: SituationBoard の Python 変更を、テスト・モック検査・ドキュメント検査で閉じる。コード、テスト、fixture、docs を変更した後、コミット前、配布前に使う。
---

# Python 変更の一巡

## 1. 変更の種類を決める

- Python だけ: テスト → check_mock → docs_check
- UI / mock: 上記 + build_mock + ブラウザ確認
- docs だけ: docs_check + リンク確認
- 配布: `python3 scripts/package.py`（引数なし）

## 2. 必須コマンド

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 scripts/check_mock.py
python3 scripts/check_ui_text.py
python3 scripts/check_ui_state.py
python3 scripts/docs_check.py
python3 scripts/check_harness.py
python3 scripts/check_windows_constraints.py
```

すべて終了コード 0 を確認する。失敗を飛ばして「完了」と言わない。

## 3. UI を変えたとき

`mock-review` スキルを読み、その手順を実行する。
320 / 390 / 985 / 1440 / 1920px、5状態、文言、操作、モックと本番の対応を確認する。
モックを変えたら、実装の前に利用者へ確認を求める。`src` は承認後に変える。

## 4. 差分を見る

```bash
git diff --stat
git diff
```

次が入っていないか grep する。

- 会社名、ホスト名、URL、テナントID、実パス
- メールアドレス、件名、本文、スクリーンショット
- API キー、パスワード、証明書、トークン

## 5. 失敗したとき

- 不具合を直すときは `.claude/skills/regression-test-design/SKILL.md` の順で、赤→緑と読み戻しを確認する。
- 取得失敗は `—`、古い値は `as of`。推測で埋めない。
- AI の失敗は決定的なルールへ戻す。順位はコードが決める。
- 情報源は読み取り専用。送信、削除、移動、外部更新をしない。
