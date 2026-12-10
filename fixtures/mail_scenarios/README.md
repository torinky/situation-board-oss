# メールの匿名シナリオ

返信ヘッダ、送受信、取得窓の外の親を再現するためのテスト用データ。
実メール、実在のアドレス、実在の件名、実在の本文は置かない。

## 規則

- 人名は `顧客A`、`部下B`、`上長C` だけを使う。
- ドメインは `example.invalid` だけを使う。
- チケット番号は `REDMINE-10001` から `REDMINE-10099` までを使う。
- `internet_message_id_hash`、`in_reply_to_hash`、`references_hashes` は
  実 ID ではなく、シナリオ内で対応する匿名の文字列にする。
- 公開アーカイブから取った mbox や本文を、そのまま置かない。

## 形式

`threads` だけを持つ従来の表示 fixture と、`messages` を持つメール列の fixture がある。
`messages` があるときは、1通ずつ `MailMessage` に変換する。

```json
{
  "as_of": "2026-12-09T12:00:00+09:00",
  "period": {"start": "2026-12-09T00:00:00+09:00", "end": "2026-12-09T12:00:00+09:00"},
  "messages": [
    {
      "id": "same-day-1-sent",
      "subject": "匿名の依頼 10001",
      "sender_name": "自分",
      "sender_email": "me@example.invalid",
      "to": ["顧客A <customer@example.invalid>"],
      "sent_at": "2026-12-09T09:00:00+09:00",
      "folder": "sent",
      "is_from_me": true,
      "conversation_id": "conv-same-day-1",
      "internet_message_id_hash": "hash-same-day-1-sent",
      "body": "見積の件、ご対応をお願いします。"
    },
    {
      "id": "same-day-1-reply",
      "subject": "Re: 匿名の依頼 10001",
      "sender_name": "顧客A",
      "sender_email": "customer@example.invalid",
      "to": ["me@example.invalid"],
      "received_at": "2026-12-09T10:00:00+09:00",
      "folder": "inbox",
      "is_from_me": false,
      "conversation_id": "conv-same-day-1",
      "in_reply_to_hash": "hash-same-day-1-sent",
      "references_hashes": ["hash-same-day-1-sent"],
      "body": "対応しました。ありがとうございます。"
    }
  ]
}
```

## 生本文の引用

引用の形によって、回答を切り出せるかが変わる。次のファイルを置いている。

| ファイル | 引用の形 | 現状 |
|---|---|---|
| `raw_top_post.json` | 回答が上、`-----Original Message-----` が下 | 切り出せる |
| `raw_bottom_post.json` | 引用が上、空行の後に回答 | 切り出せる |
| `raw_japanese_headers.json` | 回答が上、`差出人:` などの日本語ヘッダが下 | 切り出せる |
| `raw_outlook_classic.json` | 回答が上、`From:` `Sent:` `To:` `Subject:` の引用が下 | 切り出せる。回答候補になる |
| `raw_bottom_quote.json` | `On ... wrote:` の `>` 引用の下に回答 | 切り出せない（既知の不足） |
| `raw_no_blank.json` | 引用本文の直後に空行なしで回答 | 切り出せない（既知の不足） |
| `latest_quote_only.json` | 5通の最後が引用だけ | SPLIT の先頭に最新が残る |

`body` は Outlook COM の `MailItem.Body` に対応する。
引用ヘッダは返信本文に含まれる文字列であり、転送ヘッダ `PR_TRANSPORT_MESSAGE_HEADERS`
とは別である。`Subject` は本文ではないため、回答の切り出しには使わない。
`raw_quoted_subject_only.json` は、引用の中の `Subject: test` だけが回答に見える形で、
回答を切り出さないことを固定する。
既知の不足は `scripts/e2e_mail_scenarios.py` で `known_gap` として扱う。
全チェックが通っても、この2つは `NG (known gap)` と表示される。

## 実行

```bash
PYTHONPATH=src python scripts/e2e_mail_scenarios.py
```

`--keep` を付けると一時領域を残す。`--json` は結果を JSON で出す。
このスクリプトはネットワークに接続しない。
