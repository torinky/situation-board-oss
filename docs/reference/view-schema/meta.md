---
status: active
type: reference
owner: torinky
updated: 2026-12-05
applies_to: v0.1.50
supersedes: []
superseded_by: null
---

# 画面の契約 meta と fixture

この文書は、[../view-schema.md](../view-schema.md) の `meta`、画面への渡し方、
fixture の決まりの詳細を決める。

## 1. `meta`

| キー | 型 | 必須 | 内容 |
|---|---|---|---|
| `model` | 文字列または `null` | 必須 | 要約に使ったモデルの名前 |
| `embed_model` | 文字列または `null` | 必須 | 埋め込みのモデルの名前 |
| `prompt_version` | 文字列または `null` | 必須 | 例 `daily-v7+member+preset:9ab12c34`。基本プロンプトを編集したときは `daily-v7+base:3f2a91cd+member+preset:9ab12c34` |
| `prompt_versions` | オブジェクト | 必須 | 6つのタスクの実効プロンプトの識別子。値は `classify-v7+pm+preset:9ab12c34` の形 |
| `classify_mode` | 文字列 | 必須 | `rule`、`llm`（表示中のスレッドに AI 分類の結果があるか） |
| `coverage_note` | 文字列 | 必須 | 対象の範囲の注記 |
| `organized` | オブジェクト | 必須 | `threads`、`total`、`remaining`、`days`、`partial`、`oldest` |
| `display` | オブジェクト | 必須 | `days`、`available_days`、`oldest`、`range_options`、`summaries_days` |
| `digest_days` | 数 | 必須 | 週次に使えた日次要約の数。0〜`organized.days` |
| `triage` | オブジェクト | 必須 | `hidden_threads`、`hidden_cases`、`visible_cases`、`new_spam` |
| `classification_context` | 文字列 | 任意 | identity（自分、チーム、社内、顧客、パートナー）と分類ルール版の指紋。古い `view.json` にないときは AI 分類キャッシュを再利用しない |

`meta.prompt_version` と `meta.prompt_versions` は、同梱の基本プロンプトの版に、基本プロンプトの上書き、ペルソナ、追加指示のハッシュを足した識別子を持つ。
基本プロンプトを編集したときは `+base:<8文字>`、ペルソナを自由入力にしたときは `+custom:<8文字>`、追加指示があるときは `+extra:<8文字>` を足す。
基本プロンプト、ペルソナ、追加指示は `view.json` に入れない。

`organized.threads` は AI で分類したスレッド数、`total` はキャッシュ全体、
`remaining` は未分類、`days` はキャッシュの保持日数、
`partial` は未分類が残っているとき `true`、`oldest` は最も古いメールの日時である。

`organized.threads`、`organized.total`、`organized.remaining`、`organized.partial` は、
非表示を除いた表示中のスレッドで数える。

`display.days` は表示中の期間、`available_days` はキャッシュにある日数、
`oldest` はキャッシュの最も古い日時、`range_options` は選べる日数の配列、
`summaries_days` は期間要約の対象日数である。AI の日次・週次要約はこの値で置き換えない。

`classify_mode` が `rule` のとき、画面は「分類はルールだけ」と出す。
`classify_mode` が `llm` でも、今回の分類が失敗してキャッシュだけを使った場合がある。
そのときは `coverage_note` に失敗を書き、進捗の分類ステップを `warn` にする。

`meta.metrics.features` は、今回の実行で AI が何をしたかを持つ。
`ai_classify_applied` は今回分類できた件数、`ai_classify_cached` は前回の結果を使った件数、
`ai_classify_error` は今回の分類が失敗した理由（成功時は `null`）である。
`ai_used` は画面に AI の出力があるか、`ai_fallback` は AI 有効で表示に使える
AI の出力が無いとき `true` にする。

## 2. 画面への渡し方

- 画面は、`window.SB_DATA` に入ったこの形のオブジェクトを読む。
- 画面のスクリプトは、`window.SB.render(data)` を公開する。呼ぶたびに、渡したデータで描き直す。
- 読み込みの完了時に、`window.SB_DATA` があれば `window.SB.render(window.SB_DATA)` を1回呼ぶ。
- 1ファイル化したものは、`window.SB_FIXTURES` に `{ "normal": {...}, "ai_down": {...}, ... }` を持ち、選択に応じて `window.SB.render` を呼ぶ。
- `fetch` を使わない。`file://` で開いても動く。

## 3. fixture の決まり

- 人名は `顧客A`、`部下B`、`上長C`、`他部門D` の形にする。
- ドメインは `example.invalid` だけを使う。メールアドレスは、原則として書かない。
- チケット番号は `REDMINE-10001` から `REDMINE-10099` の範囲だけを使う。
- 件名と本文は作り話にする。実在の会社名、製品名、地名を書かない。案件は `A案件`、`B案件` の形にする。
- 基準の時刻は `2026-11-11T09:10:00+09:00` にする。
- 予定の fixture は、実在しない予定にする。`normal` の予定には、非公開、未回答、終日、時間が重なる予定を1件以上入れる。重なる予定は別の予定の内側に入れて、空きの合計を変えない。
- 予定の fixture には、`online_meeting` が `teams` の予定と `null` の予定を1件以上入れる。URL は `https://teams.microsoft.com/l/meetup-join/...` の形の作り話にし、実在の会議 ID を使わない。
- 予定の件名には `REDMINE-100xx` などの明示番号を1件入れ、`ticket_refs` を一致させる。非公開の予定は `ticket_refs` を空にし、`online_meeting` を `null` にする。
- `normal` の3手には、工数モデルの型を1つ以上散らす（`effort_model` と `effort_model_label`）。
