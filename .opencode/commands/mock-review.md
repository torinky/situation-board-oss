---
description: モックを作り、5状態・幅・文言・操作を確認して利用者に出す
---

`mock-review` スキルを読み、その手順を実行する。

- 変える画面と5状態、確認する幅を決める。
- `python3 scripts/build_mock.py` でモックを作る。
- `check_mock`、`check_ui_text --strict`、`check_ui_state`、`docs_check`、`check_windows_constraints` を通す。
- `browser` スキルで 320 / 390 / 985 / 1440 / 1920px を確認する。
- モックと本番の対応表を作る。
- 利用者に判断してほしい点を最大3つ出し、承認まで `src` を変えない。
