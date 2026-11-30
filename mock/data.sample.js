/* モックアップ用のサンプル。fixtures/mock/minimal.json と同じ中身。匿名の作り話。 */
window.SB_DATA = {
  "schema_version": 3,
  "generated_at": "2026-11-11T09:12:00+09:00",
  "as_of": "2026-11-11T09:10:00+09:00",
  "period": {
    "start": "2026-11-10T09:00:00+09:00",
    "end": "2026-11-11T09:10:00+09:00"
  },
  "sources": [
    { "name": "mail", "status": "go", "as_of": "2026-11-11T09:10:00+09:00", "error_code": null },
    { "name": "ai", "status": "go", "as_of": "2026-11-11T09:11:00+09:00", "error_code": null },
    { "name": "embed", "status": "go", "as_of": "2026-11-11T09:11:00+09:00", "error_code": null },
    { "name": "ticket", "status": "na", "as_of": null, "error_code": null }
  ],
  "brief": {
    "status": "ok",
    "headline": "A案件の仕様変更への回答が今日の中心。",
    "bullets": [
      {
        "kind": "decision",
        "text": "顧客Aから、試験項目の追加について今週金曜までの回答を求められている。",
        "thread_id": "mail:thread:001",
        "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
        "confidence": "high"
      },
      {
        "kind": "waiting",
        "text": "部下Bに頼んだ見積の根拠資料が、2日届いていない。",
        "thread_id": "mail:thread:002",
        "evidence": "見積の根拠資料を明日中に送ってください。",
        "confidence": "mid"
      }
    ],
    "unknowns": ["A案件の納期への影響は、メールからは分からない。"],
    "notice": null
  },
  "counts": {
    "threads": 3,
    "new": 2,
    "act": 1,
    "wait": 1,
    "read": 1,
    "unknown": 0
  },
  "threads": [
    {
      "id": "mail:thread:001",
      "category": "act",
      "counterpart": "customer",
      "addressed": "to",
      "subject": "【A案件】試験項目の追加と検収日程について",
      "last_from": "顧客A",
      "sender_email": "customer-a.example.invalid",
      "message_count": 7,
      "unread": true,
      "changed": true,
      "elapsed_days": 1,
      "due": "2026-11-13",
      "ticket_refs": ["REDMINE-10001"],
      "decided_by": "rule",
      "confidence": null,
      "reason": "自分宛で、最後の送信者が顧客。返信していない。",
      "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
      "excerpt": "お世話になっております。試験項目を2件追加したく、今週金曜までに可否をご回答ください。別件ですが、検収の日程も1週間前倒しできないかご検討をお願いします。"
    },
    {
      "id": "mail:thread:002",
      "category": "wait",
      "counterpart": "team",
      "addressed": "to",
      "subject": "B案件 見積の根拠資料",
      "last_from": "自分",
      "sender_email": "me@example.invalid",
      "message_count": 2,
      "unread": false,
      "changed": false,
      "elapsed_days": 2,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "最後の送信者が自分。相手の返信がない。",
      "evidence": "見積の根拠資料を明日中に送ってください。",
      "excerpt": "部下Bさん、B案件の見積の根拠資料を明日中に送ってください。工数の内訳が分かれば十分です。"
    },
    {
      "id": "mail:thread:003",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "来月の設備点検の予定（共有）",
      "last_from": "他部門D",
      "sender_email": "internal.example.invalid",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "CC で受けた共有。過去に「読むだけ」とした例に近い。",
      "evidence": "来月の設備点検の予定を共有します。",
      "excerpt": "関係各位。来月の設備点検の予定を共有します。対応が必要な方には別途ご連絡します。"
    }
  ],
  "splits": [
    {
      "thread_id": "mail:thread:001",
      "topics": [
        {
          "title": "試験項目の追加の可否",
          "excerpt": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
          "kind": "request",
          "who_acts": "me",
          "due_hint": "2026-11-13",
          "ticket_candidates": ["REDMINE-10001"],
          "confidence": "high"
        },
        {
          "title": "検収日程の前倒し",
          "excerpt": "検収の日程も1週間前倒しできないかご検討をお願いします。",
          "kind": "schedule",
          "who_acts": "me",
          "due_hint": null,
          "ticket_candidates": [],
          "confidence": "mid"
        }
      ],
      "note": "2つの話題のうち、1つは既存のチケットで追える。"
    }
  ],
  "meta": {
    "model": "local-model",
    "embed_model": "local-embedding",
    "prompt_version": "daily-v1",
    "classify_mode": "rule+knn+llm",
    "coverage_note": "メールだけを見ています。会議と口頭は含みません。"
  }
};
