---
description: 作業の節目で振り返り、学びを文書・テスト・チェックへ反映する
---

`retrospective` スキルを読み、その手順を実行する。

- 対象の開始点を決める。コミット、作業パッケージ、日付のどれか。
- `python3 scripts/retro_evidence.py --since <開始点>` で事実を集める。
- 5問と AI エージェントの摩擦の問いに答え、学びを `local` / `reusable` / `retire` に分ける。
- 非公開リポジトリでは `docs/retrospectives/YYYY-MM-DD-<topic>.md` に残す。`covers_commit` にはコード変更の commit を書く。
- `reusable` は1か所だけ正本を決めて移す。同じ内容を複製しない。
- 次の行動は最大3つ。完了条件と期限を書く。
- `python3 scripts/check_retrospective.py --latest` と `python3 scripts/docs_check.py` を通す。パッケージ前は `--require-covers` を付ける。
- 実データ、件名、本文、宛先、実パスを書かない。
