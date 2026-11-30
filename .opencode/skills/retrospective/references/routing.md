# 学びの行き先

`reusable` の学びは、次の表から1か所だけ選ぶ。
同じ内容を複数に置かない。他の場所にはリンクを置く。

| 学びの種類 | 行き先 | 例 |
|---|---|---|
| すべての作業に効く短いルール | `AGENTS.md` | 実データをログに残さない |
| 設計判断と理由 | 非公開リポジトリでは `docs/decisions/` の新しい ADR。公開リポジトリでは `docs/design-decisions.md` | 表示期間を要約にも効かせる |
| データ、API、画面の契約 | `docs/reference/view-schema.md`、`docs/reference/data-model.md` | 非表示の項目を契約に足す |
| 利用者の仕事の流れ | `docs/workflow.md`、`docs/reference/personas.md` | 完了案件を案件単位で隠す |
| 設定、運用手順 | `docs/reference/config.md`、`docs/guides/` | 送信者ルールの保存先 |
| 再発する作業の手順 | `.opencode/skills/<name>/SKILL.md` | 今回の振り返り手順 |
| 機械的に検出できる失敗 | `scripts/`、`tests/`、`scripts/docs_check.py` | 版数と schema のずれ |
| まだ決めない問い | GitHub の issue（非公開リポジトリでは `docs/plans/open-questions.md`） | 非表示状態の保持期間 |
| 1回だけの回避策 | 振り返り本文 | 今回だけ使ったコマンド |

## 機械化の判断

次のどれかに当たるなら、文章ではなくチェックにする。

- 同じ間違いが grep で見つかる。
- ファイルの欠落、版数、日付、schema のずれで検出できる。
- テストで再現できる。
- リリース前の手順で必ず実行できる。

チェックにしたら、`AGENTS.md` の検証手順か `scripts/package.py` の事前検査へつなぐ。
チェックだけ作って、実行する場所が無いままにしない。

## 昇格の条件

- `local` は同じ問題が2回出るまで昇格しない。
- `reusable` は証拠を1つ以上書く。コミット、テスト、ログ、利用者の訂正のどれか。
- `retire` は古い記述を消す。理由と置き換え先を振り返りに残す。
