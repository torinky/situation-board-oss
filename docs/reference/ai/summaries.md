---
status: active
type: reference
owner: torinky
updated: 2026-12-04
applies_to: v0.1.50
supersedes: []
superseded_by: null
---

# AI の日次・週次要約

この文書は、1日要約と1週間要約の対象期間、内容、出力、規約を決める。
分類と分割は [../ai.md](../ai.md)、表示データの型は [../view-schema.md](../view-schema.md)、
プロンプトとモデルの実行条件は [runtime.md](runtime.md) を参照する。

## 1. 対象期間

- 起動後の自動整理は直近7日を対象にする。
- 日次は直近48時間を優先する。動きが少ないときは7日分から補い、古いものは経過日数を添える。
- 週次は既定で直近7日。自動整理の取得範囲と同じ。
- 期間の開始と終了は `view.json` の `period` に持つ。要約本文には日付を推測で書かない。
- 起動直後はルール要約を出し、AI の要約は後から差し替える。
- 設定で月曜から日曜に変える機能と、前週との比較は未実装である。

## 2. 日次要約

### 2.1 内容

- 見出し1行。今日の中心を40文字以内で示す。
- `overview`: 画面の最初に出す1行要約。`activity`、`report`、`insights`、`work` の4状態を、
  それぞれ120文字以内で持つ。詳細を開かなくても概要が分かるようにする。
- `activity`: 自分が送った、決めた、進めたこと。0〜5個。
- `report`: 上長にそのまま共有できる1文。0〜3個。
- `insights`: 偏り、停滞、見落としの気づき。0〜4個。
- `work`: やったこと、受けたこと、続けていること、詰まりそうなこと。各0〜5個。週次の材料になる。
- `bullets`: 今日の焦点。0〜7個。`change`、`decision`、`waiting`、`risk`、`done` を混ぜる。
- 不明点: AI が判断できなかったこと。件数は入力の集計だけを使う。

### 2.2 出力

型は [../view-schema.md](../view-schema.md) の `brief` に従う。例を次に示す。

```json
{
  "headline": "見積の回答と A案件の停滞確認が中心。",
  "overview": {
    "activity": "見積の金額を確認し、顧客Aへ回答した。",
    "report": "A案件は回答済み。B案件は上長の承認待ち。",
    "insights": "返信待ちが2件あり、最長は5日。",
    "work": {"done": "A案件の見積を送った。", "received": "B案件の追加費用の相談を受けた。",
             "doing": "C案件の日程を調整している。", "blocked": "B案件は上長の回答待ち。"}
  },
  "activity": [{"text": "見積の金額を確認し、顧客Aへ回答した。", "thread_id": "mail:thread:001",
                "evidence": "金額を確認して回答します。", "confidence": "high"}],
  "report": [{"text": "A案件は回答済み。B案件の追加費用は上長の承認待ち。",
              "thread_id": null, "evidence": null, "confidence": null}],
  "insights": [{"text": "返信待ちが2件あり、最長のものは5日止まっている。",
                "thread_id": "mail:thread:009", "evidence": "回答をお待ちしております。",
                "confidence": "mid"}],
  "work": {"done": [{"text": "A案件の見積を送った。", "thread_id": "mail:thread:001",
                     "evidence": "見積を送付しました。"}],
           "received": [], "doing": [],
           "blocked": [{"text": "B案件の回答待ちが続いている。", "thread_id": "mail:thread:009",
                        "evidence": "回答をお待ちしております。"}]},
  "bullets": [{"kind": "decision", "text": "見積の回答期限が今日。金額の確認が1件残っている。",
               "thread_id": "mail:thread:001", "evidence": "本日中にお願いします。",
               "confidence": "high"}],
  "unknowns": ["A案件の最新状況はメールにしかない"]
}
```

- `thread_id` は入力に存在するスレッド ID だけ。存在しない ID は捨てる。
- `evidence` はそのスレッドの `excerpt` の部分文字列だけ。一致しなければ捨てる。
- `report` は複数スレッドをまとめてよい。そのとき `thread_id` と `evidence` は `null` にする。
- `overview` は入力にある事実だけを1行にする。新しい期限や評価を足さない。
- `importance` は AI に決めさせない。アプリが重要度、期限、経過日数、未読から
  `high` / `mid` / `low` を付ける。重要フラグ、期限が2日以内、ACT で2日以上待たせている、
  WAIT で3日以上待っているのどれかなら `high`、ACT / WAIT / 未読は `mid`、それ以外は `low`、
  根拠スレッドのない要約文は `mid` とする。
- 要約では期限を推測で作らない。分類の期限は `due_basis` の引用があるものだけを使う。
- 入力にない事実、一般論の助言、「重要です」だけの文、個人の評価、勤怠、性格、能力を書かない。
- 日本語は短く、1文1行にする。不明は `unknowns` に書き、本文を埋めない。

## 3. 週間要約

### 3.1 内容

週次は、生のメールを最初から読み直さない。保存した7日分の日次要約を材料にする。
日次要約は `data/digests.json` に日付ごとに保存し、14日分だけ残す。
日次には `work` の4状態（`done`、`received`、`doing`、`blocked`）を入れ、
週次はこの4状態を7日分から重複なくまとめる。
週次の入力からは `generated_at` などの生成時刻を除き、内容が同じならキャッシュを使う。
日次と週次の入力は `ai.max_input_tokens_daily` と `ai.max_input_tokens_weekly`、
モデルのコンテキスト窓、`ai-fit.json` の実測のうち小さい上限に収まるよう、
件数と抜粋を段階的に減らす。案件の束（`cases`）は選んだスレッドに対応するものだけに絞り、
予定が上限を圧迫するときは予定を外す。週次は日次要約を直近の日だけに減らし、
最後は日次要約を外してスレッドだけで作る。

`workflow.calendar_compare` が true のときは、今日と7日分の予定の件数、空き、期限、
会議名を渡す（`weekly-v8`）。会議名は活動とメールを結ぶためにだけ使い、予定の一覧を
そのまま並べない。非公開は「予定あり」にする。場所、主催者、参加者、Teams の URL、
チケット番号は渡さない。終わった今日の予定は `completed` で渡し、`work.done` の材料にしてよい。

- 見出し1行。
- `overview`: 日次と同じく、`activity`、`report`、`insights`、`work` の4状態を120文字以内で持つ。
- `activity`: 自分が今週送った、決めた、進めたこと。0〜5個。
- `report`: 上長に共有できる1文。0〜3個。
- `insights`: 偏り、停滞、見落としの気づき。0〜4個。
- `work`: やったこと、受けたこと、続けていること、詰まりそうなこと。各0〜5個。
- `bullets`: 0〜8個。完了したこと、停滞、繰り返し出ているテーマ、来週の期限、負荷の偏り、
  見落としていたことを混ぜる。

### 3.2 出力

型は `brief` と同じで、`bullets` が0〜8個になる。例を次に示す。

```json
{
  "headline": "停滞2件と、来週の期限3件が中心。",
  "overview": {
    "activity": "A案件の見積を2件送り、B案件の日程を調整した。",
    "report": "A案件は見積送付済み。B案件は日程の回答待ち。",
    "insights": "返信待ちが3件に増え、いずれも3日以上。",
    "work": {"done": "A案件の見積を2件送った。", "received": "A案件の見積依頼を受けた。",
             "doing": "B案件の日程を調整している。", "blocked": "A案件の回答待ちが5日続いている。"}
  },
  "activity": [{"text": "A案件の見積を2件送り、B案件の日程を調整した。",
                "thread_id": "mail:thread:001", "evidence": "見積を送付しました。",
                "confidence": "high"}],
  "report": [{"text": "A案件は見積送付済み。B案件は日程の回答待ち。",
              "thread_id": null, "evidence": null, "confidence": null}],
  "insights": [{"text": "返信待ちが3件に増え、いずれも3日以上止まっている。",
                "thread_id": "mail:thread:009", "evidence": "回答をお待ちしております。",
                "confidence": "mid"}],
  "work": {"done": [], "received": [{"text": "A案件の見積依頼を受けた。", "thread_id": "mail:thread:001",
                                     "evidence": "見積をお願いします。"}],
           "doing": [], "blocked": [{"text": "A案件の回答待ちが5日続いている。",
                                     "thread_id": "mail:thread:009",
                                     "evidence": "回答をお待ちしております。"}]},
  "bullets": [{"kind": "waiting", "text": "A案件の返信待ちが5日続いている。",
               "thread_id": "mail:thread:009", "evidence": "回答をお待ちしております。",
               "confidence": "high"}],
  "unknowns": []
}
```

### 3.3 kind の読み替え

週次のモデルは `waiting`、`risk`、`change`、`done` 以外の語を返すことがある。
次の語は読み替えて採用する。件数だけの `count` は採用しない。

| モデルの語 | 扱い |
|---|---|
| wait, follow_up, hold, pending, stalled | waiting |
| action, todo, blocker, problem, issue | risk |
| update, decision, schedule, approval | change |
| complete, completed, closed, resolved | done |
| count, trend, summary, total | 捨てる。件数だけの文にしない |

見出しが空でも bullets があれば、先頭 bullet から見出しを作る。
意味の分からない kind だけを捨てる。

### 3.4 規約

- `overview` は入力にある事実だけを1行にする。日次にない予定や評価を足さない。
- `importance` はアプリが付ける。AI の文章で重要度を主張しない。
- 個人の評価や勤怠の判断を書かない。
- 件数の比較は入力の集計だけ。推測で作らない。
- 停滞は「最終更新からの日数」で決める。AI の印象で決めない。
- 来週の期限は、外部チケットとメールの日付だけ。
- 繰り返しテーマは、件名、プロジェクト、送信者の頻度から出す。

## 4. 検証と評価

- 20個の bullet を抜き取り、入力にない事実がないか確認する。
- 1日要約を読んだ日と、そこから決めた行動を記録する。
- 1週間要約から見つけた見落としを記録する。
- 「役に立った / 立たなかった」の2択を任意で取る。
- AI の日次・週次要約は、非表示、表示期間の変更、起動時の再構築で、
  AI を使わない要約に置き換えない。置き換えてよいのは AI がないときだけとする。
