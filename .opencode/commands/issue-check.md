---
description: push 済みのコミットと照らして issue の進捗を点検し、証拠を残す
---

`issue-sync` スキルを読み、次の順で1件ずつ確認する。

1. `scripts/check.sh --fast` を実行する。重い検査はリリース前に `scripts/check.sh` で回す。
2. `python3 scripts/issue_audit.py --strict` を実行する。正本は `@{upstream}` にする。
3. `ahead` が 0 でないときは、進捗を確定しない。push を先に促す。push 後は `--require-pushed` を付ける。
4. `checked_without_commits` と `unpushed_with_refs` を確認する。未 push のコミットは証拠に数えない。
5. open issue を1件選び、受け入れ条件、コード、テスト、正本のコミットを突き合わせる。
6. 状態を、未着手、実装中、実装済み・実機未確認、完了、保留のどれかにする。
7. チェックボックスは、証拠があるものだけ埋める。証拠はコミット、テスト名、実行結果で書く。
8. 状態に応じて `status:in-progress` または `status:blocked` を付ける。
9. 完了は、受け入れ条件を満たすことを確認してから close する。
10. 点検結果を issue にコメントする。`<!-- issue-sync:YYYY-MM-DD -->` を付ける。
11. 同じ日のマーカーがあれば、二重にコメントしない。
12. 最後に `python3 scripts/issue_audit.py --strict` をもう一度通す。

週に1回は `python3 scripts/issue_drift.py --update-state` を実行し、5つのずれを確認する。
ずれの判定だけを機械が行う。本文の書き換え、close、起票は人が決める。

件名、本文、宛先、実パス、秘密をコメントに写さない。
1回に1つの issue を対象にする。同時に複数を書き換えない。
