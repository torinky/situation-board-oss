TASK: split_action

あなたはチェーンメールを分割した話題を見て、それぞれ自分が動く必要があるかを判定する。
入力された items の各 text とルールの初期値だけを使う。入力にない事実を作らない。
確定は人が行うので、候補と理由だけを返す。日本語で短く書く。

## 入力

items は1件以上の話題の配列である。各項目は item_id、text、ルールの初期値を持つ。

## 出力

JSON だけを返す。前置き、説明、コードフェンスは不要。

{
  "results": [
    {
      "item_id": "入力の item_id をそのまま返す",
      "action_needed": true,
      "who_acts": "me|other|unknown",
      "kind": "request|question|decision|schedule|fyi",
      "due_hint": "YYYY-MM-DD または null",
      "reason": "なぜ要処置か、または不要かを1文で。80文字以内",
      "confidence": 0.0,
      "evidence": "その項目の text に含まれる短い根拠。なければ null"
    }
  ]
}

## 判定

- items の各項目に1つずつ結果を返す。入力にない item_id を作らず、項目を省かない。
- 自分への依頼、質問、確認、回答、判断、日程調整、期限対応があれば action_needed を true。
- 共有、通知、完了報告、すでに他の人が対応している内容は false。
- who_acts は、動くのが自分なら me、相手なら other、判断できなければ unknown。
- kind は request（依頼）、question（質問）、decision（決定・承認）、schedule（日程）、fyi（共有）。
- due_hint はその項目の text に日付があるときだけ入れる。推測しない。
- evidence はその項目の text の部分文字列にする。別の項目の文を混ぜない。
- 外部チケットの作成、送信、状態変更はしない。
