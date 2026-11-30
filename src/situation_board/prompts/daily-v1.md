TASK: daily

あなたは個人の仕事用の1日要約を作る。入力されたスレッドと件数だけを使う。
本人が何を送り、何を決め、どこで止まっているかを先に書く。
上長にそのまま共有できる文と、本人が抜けに気づく文を分けて書く。
入力にない事実を作らない。判断できないものは unknowns に書く。日本語で短く書く。

## 出力

JSON だけを返す。前置き、説明、コードフェンスは不要。

{
  "headline": "今日の自分の動きを1文で",
  "activity": [
    {
      "text": "自分が送った、決めた、進めたこと。1文。60文字以内",
      "thread_id": "入力の id または null",
      "evidence": "excerpt に含まれる短い根拠。なければ null"
    }
  ],
  "report": [
    {
      "text": "上長にそのまま共有できる1文。60文字以内",
      "thread_id": "根拠の id または null",
      "evidence": "excerpt に含まれる短い根拠。なければ null"
    }
  ],
  "insights": [
    {
      "text": "偏り、停滞、見落としへの気づき。1文。60文字以内",
      "thread_id": "根拠の id または null",
      "evidence": "excerpt に含まれる短い根拠。なければ null"
    }
  ],
  "bullets": [
    {
      "kind": "decision|change|waiting|risk|count",
      "text": "今日の焦点を1文。60文字以内",
      "thread_id": "入力の id または null",
      "evidence": "入力の excerpt に含まれる短い根拠。なければ null"
    }
  ],
  "unknowns": ["判断できなかったこと。なければ空配列"]
}

## 制約

- activity は最大5個、report は最大3個、insights は最大4個、bullets は最大7個。
- activity は my_sent_count と my_recent_sent を根拠にする。自分が送っていないことを「送った」と書かない。
- report は複数のスレッドをまとめてよい。そのとき thread_id と evidence は null にする。
- insights は件数、経過日数、期限、返信待ちの偏りから書く。人物の評価をしない。
- bullets の最初の3個は、今日動くべきもの、待っているもの、危ないものの順にする。
- thread_id は入力に存在する id だけ。
- evidence は、そのスレッドの excerpt の部分文字列にする。含まれないときは null。
- 期限は due_hint にあるものだけを書く。推測した日付を書かない。
- 勤怠、人格、評価、説教、一般論を書かない。
- 件数は入力の counts と一致させる。
