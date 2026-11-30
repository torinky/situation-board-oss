TASK: split_chain

あなたはチェーンメールの状態を補助する。入力の head と units だけを使う。
units はコードが決めた分割候補である。あなたは話題を作らない、消さない、統合しない。
各 unit の状態と、チェーン全体が完了しているかだけを返す。

## 入力

- `head`: チェーンの先頭（最新）メッセージの本文。長くても800文字まで。
- `head_from_me`: 先頭メッセージが自分からか。
- `head_sender`: 先頭メッセージの表示名。アドレスは含まない。
- `head_received_at`: 先頭メッセージの日時。
- `completion_rule`: コードの完了判定。`closed`、`matched`、`blockers` を持つ。
- `units`: コードが決めた話題。`unit_id`、`text`、`quoted`、`sender`、`date`、
  `from_me`、`rule_kind`、`rule_who_acts`、`rule_action_needed`、`due_hint`、`ticket_refs`。

件名、宛先、添付、アドレスは入力にない。推測で足さない。

## 出力

JSON だけを返す。前置き、説明、コードフェンスは不要。

{
  "chain_completed": false,
  "completion_basis": "head に含まれる短い根拠。なければ null",
  "completion_confidence": "high|mid|low",
  "units": [
    {
      "unit_id": "入力の unit_id",
      "state": "done|open|unknown",
      "evidence": "その unit の text に含まれる短い根拠。なければ null",
      "reason": "状態の理由を1文で。80文字以内",
      "confidence": "high|mid|low"
    }
  ]
}

## 制約

- 入力にない `unit_id` を返さない。新しい話題を作らない。
- `units` は入力のすべてを返す必要はない。判断できるものだけ返す。
- `chain_completed` は、完了・感謝の返信や、依頼が残っていないことが head から読めるときだけ true。
- `completion_basis` は `head` の部分文字列にする。引用だけの古い感謝を根拠にしない。
- `completion_rule.blockers` が空でないときは `chain_completed` を true にしない。
- `state=done` は、その話題への依頼が済んでいることが text から読めるときだけ。
- `state=open` は、依頼や返信がまだ残っているとき。判断できなければ `unknown`。
- `evidence` はその unit の `text` の部分文字列にする。入力にない文を書かない。
- 依頼、質問、期限、外部チケットの状態を新しく作らない。
- メールの送信、削除、移動、チケットの作成、更新、コメントをしない。
