---
description: AI ハーネスの権限、MCP、スキル、サブエージェント、プラグインのずれを監査する
---

`harness-maintenance` スキルを読み、次の順で確認する。

1. `python scripts/check_harness.py` を実行する。
2. 失敗と警告を、場所、原因、直し方の表にする。
3. `AGENTS.md`、`CLAUDE.md`、`docs/reference/harness.md`、`docs/reference/subagents.md` の記述が現在の設定と合っているか読む。
4. 使っていない MCP、スキル、プラグインがあれば、削除候補として理由を書く。
5. 権限の緩み、クライアント間のずれ、秘密の混入があれば、重大度を付ける。

設定を直したときは、同じ検査をもう一度通す。
実データ、件名、本文、宛先、実パスを報告に写さない。
