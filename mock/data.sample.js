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
    {
      "name": "mail",
      "status": "go",
      "as_of": "2026-11-11T09:10:00+09:00",
      "error_code": null,
      "audit": {
        "window_days": 7,
        "max_items_per_folder": 500,
        "folders": [
          {
            "role": "inbox",
            "name": "受信トレイ",
            "path": "\\受信トレイ",
            "total": 123,
            "restricted": 80,
            "window_out": 43,
            "scanned": 80,
            "kept": 75,
            "cap_hit": false,
            "non_mail": 2,
            "sensitivity": 1,
            "item_error": 0,
            "missing_entry_id": 0,
            "missing_conversation_id": 5,
            "missing_body": 0,
            "duplicates": 0,
            "sort_skipped": false
          },
          {
            "role": "sent",
            "name": "送信済み",
            "path": "\\送信済み",
            "total": 90,
            "restricted": 50,
            "window_out": 40,
            "scanned": 50,
            "kept": 48,
            "cap_hit": false,
            "non_mail": 0,
            "sensitivity": 0,
            "item_error": 0,
            "missing_entry_id": 0,
            "missing_conversation_id": 2,
            "missing_body": 0,
            "duplicates": 0,
            "sort_skipped": false
          }
        ],
        "totals": {
          "total": 213,
          "restricted": 130,
          "window_out": 83,
          "scanned": 130,
          "kept": 123,
          "cap_hit": false,
          "non_mail": 2,
          "sensitivity": 1,
          "item_error": 0,
          "missing_entry_id": 0,
          "missing_conversation_id": 7,
          "missing_body": 0,
          "duplicates": 0
        }
      }
    },
    {
      "name": "ai",
      "status": "go",
      "as_of": "2026-11-11T09:11:00+09:00",
      "error_code": null
    },
    {
      "name": "embed",
      "status": "go",
      "as_of": "2026-11-11T09:11:00+09:00",
      "error_code": null
    },
    {
      "name": "ticket",
      "status": "na",
      "as_of": null,
      "error_code": null
    }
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
      },
      {
        "kind": "result",
        "text": "A案件の試験項目の追加は、2件とも合意できた。",
        "thread_id": "mail:thread:001",
        "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
        "confidence": "high"
      },
      {
        "kind": "risk",
        "text": "設備点検の日程が、A案件の検収日と重なる可能性がある。",
        "thread_id": "mail:thread:003",
        "evidence": "来月の設備点検の予定を共有します。",
        "confidence": "mid"
      },
      {
        "kind": "change",
        "text": "設備点検の連絡先が、総務から施設管理へ変わった。",
        "thread_id": "mail:thread:004",
        "evidence": "来月から設備点検の連絡先を施設管理へ変更します。",
        "confidence": "high"
      },
      {
        "kind": "done",
        "text": "B案件の見積の根拠資料は、作業項目ごとに分ける方針で揃った。",
        "thread_id": "mail:thread:002",
        "evidence": "工数の内訳が分かれば十分です。",
        "confidence": "mid"
      }
    ],
    "unknowns": [
      "A案件の納期への影響は、メールからは分からない。"
    ],
    "notice": null
  },
  "weekly": {
    "status": "ok",
    "headline": "今週は、A案件の合意とB案件の整理が進んだ。",
    "bullets": [
      {
        "kind": "result",
        "text": "A案件の試験項目は、2件とも追加で合意した。",
        "thread_id": "mail:thread:001",
        "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
        "confidence": "high"
      },
      {
        "kind": "decision",
        "text": "検収日程は、1週間前倒しで進める。",
        "thread_id": "mail:thread:001",
        "evidence": "検収の日程も1週間前倒しできないかご検討をお願いします。",
        "confidence": "mid"
      },
      {
        "kind": "risk",
        "text": "設備点検と検収日が重なると、立会いが足りない。",
        "thread_id": "mail:thread:003",
        "evidence": "来月の設備点検の予定を共有します。",
        "confidence": "mid"
      },
      {
        "kind": "waiting",
        "text": "部下Bの工数内訳の返信を待っている。",
        "thread_id": "mail:thread:002",
        "evidence": "工数の内訳が分かれば十分です。",
        "confidence": "mid"
      },
      {
        "kind": "change",
        "text": "設備点検の連絡先が施設管理へ移った。",
        "thread_id": "mail:thread:004",
        "evidence": "来月から設備点検の連絡先を施設管理へ変更します。",
        "confidence": "high"
      },
      {
        "kind": "done",
        "text": "B案件の見積の根拠資料は、作業項目ごとに分けた。",
        "thread_id": "mail:thread:002",
        "evidence": "工数の内訳が分かれば十分です。",
        "confidence": "mid"
      }
    ],
    "unknowns": [],
    "notice": null
  },
  "counts": {
    "threads": 8,
    "new": 2,
    "act": 1,
    "wait": 1,
    "read": 6,
    "unknown": 0
  },
  "categories": [
    {
      "id": "act",
      "label": "動く",
      "role": "act",
      "builtin": true
    },
    {
      "id": "wait",
      "label": "待つ",
      "role": "wait",
      "builtin": true
    },
    {
      "id": "read",
      "label": "読む",
      "role": "read",
      "builtin": true
    },
    {
      "id": "unknown",
      "label": "不明",
      "role": "unknown",
      "builtin": true
    }
  ],
  "threads": [
    {
      "id": "mail:thread:001",
      "category": "act",
      "counterpart": "customer",
      "addressed": "to",
      "subject": "【A案件】試験項目の追加と検収日程について",
      "last_from": "顧客A",
      "sender_email": "customer-a.example.invalid",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 7,
      "unread": true,
      "changed": true,
      "elapsed_days": 1,
      "due": "2026-11-13",
      "ticket_refs": [
        "REDMINE-10001"
      ],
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
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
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
      "excerpt": "部下Bさん、B案件の見積の根拠資料を明日中に送ってください。工数の内訳が分かれば十分です。",
      "last_to": [
        "部下B",
        "上司C",
        "他部門D"
      ],
      "last_cc": [],
      "latest_received_excerpt": "見積の根拠資料は、先週の打ち合わせの内容で作っています。工数の内訳は、作業項目ごとに分けます。",
      "latest_received_at": "2026-11-09T17:40:00+09:00",
      "latest_received_from": "部下B"
    },
    {
      "id": "mail:thread:003",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "来月の設備点検の予定（共有）",
      "last_from": "他部門D",
      "sender_email": "internal.example.invalid",
      "folder_path": "\\共有/案件A",
      "folder_name": "案件A",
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
    },
    {
      "id": "mail:thread:004",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "共有: 設備点検の連絡先変更",
      "last_from": "総務E",
      "sender_email": "general-affairs.example.invalid",
      "folder_path": "\\共有/総務",
      "folder_name": "総務",
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "CC で受けた連絡。対応の依頼がない。",
      "evidence": "設備点検の連絡先を施設管理へ変更します。",
      "excerpt": "関係各位。来月から設備点検の連絡先を施設管理へ変更します。個別の対応は不要です。"
    },
    {
      "id": "mail:thread:005",
      "category": "read",
      "counterpart": "internal",
      "addressed": "to",
      "subject": "共有: 定例連絡の日程",
      "last_from": "企画F",
      "sender_email": "planning.example.invalid",
      "folder_path": "\\共有/企画",
      "folder_name": "企画",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "自分宛の共有。返信の必要がない。",
      "evidence": "来月の定例連絡の日程を共有します。",
      "excerpt": "お世話になっております。来月の定例連絡の日程を共有します。出席が必要な方には別途ご連絡します。"
    },
    {
      "id": "mail:thread:006",
      "category": "read",
      "counterpart": "team",
      "addressed": "cc",
      "subject": "共有: 社内勉強会の資料",
      "last_from": "部下G",
      "sender_email": "team-g.example.invalid",
      "folder_path": "\\共有/チーム",
      "folder_name": "チーム",
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "CC で受けた共有。読むだけ。",
      "evidence": "先日の社内勉強会の資料を共有します。",
      "excerpt": "お疲れさまです。先日の社内勉強会の資料を共有します。質問があれば個別に連絡してください。"
    },
    {
      "id": "mail:thread:007",
      "category": "read",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "共有: 納品物の確認結果",
      "last_from": "顧客H",
      "sender_email": "customer-h.example.invalid",
      "folder_path": "\\共有/案件B",
      "folder_name": "案件B",
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "CC で受けた確認結果。対応の依頼がない。",
      "evidence": "納品物の確認結果を共有します。",
      "excerpt": "お世話になっております。納品物の確認結果を共有します。追加のご依頼はありません。"
    },
    {
      "id": "mail:thread:008",
      "category": "read",
      "counterpart": "internal",
      "addressed": "to",
      "subject": "共有: 経費精算の締め日",
      "last_from": "経理I",
      "sender_email": "accounting.example.invalid",
      "folder_path": "\\共有/経理",
      "folder_name": "経理",
      "message_count": 1,
      "unread": true,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "自分宛の事務連絡。読むだけ。",
      "evidence": "今月の経費精算の締め日を連絡します。",
      "excerpt": "各位。今月の経費精算の締め日を連絡します。提出済みの分は再提出不要です。"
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
          "ticket_candidates": [
            "REDMINE-10001"
          ],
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
