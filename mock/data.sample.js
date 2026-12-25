/* 直接開く見本。匿名の normal.json と ticket_demo に本体の表示期間別の優先3件を加える。 */
window.SB_DATA = {
  "schema_version": 3,
  "missing_keys": [
    "ai.context_window"
  ],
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
    "headline": "A案件と B案件の回答が、今日の中心。",
    "bullets": [
      {
        "kind": "change",
        "text": "B案件の温度条件の変更案が届き、明日の午前までに確認が必要になった。",
        "thread_id": "mail:thread:002",
        "evidence": "温度条件の変更は明日の午前までに一度ご確認ください。",
        "confidence": "high"
      },
      {
        "kind": "decision",
        "text": "顧客Aから、試験項目の追加について今週金曜までの可否を求められている。",
        "thread_id": "mail:thread:001",
        "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
        "confidence": "high"
      },
      {
        "kind": "result",
        "text": "A案件の試験項目は、2件追加する方向で揃った。",
        "thread_id": "mail:thread:001",
        "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
        "confidence": "high"
      },
      {
        "kind": "risk",
        "text": "B案件の追加費用は上長Cの稟議の回答待ちで、今日中に決まらないと進められない。",
        "thread_id": "mail:thread:015",
        "evidence": "今日中に可否を教えていただけると助かります。",
        "confidence": "mid"
      },
      {
        "kind": "waiting",
        "text": "顧客Aへ送った検収日程の案に、5日間回答がない。",
        "thread_id": "mail:thread:009",
        "evidence": "日程案への回答を、お待ちしております。",
        "confidence": "high"
      },
      {
        "kind": "done",
        "text": "A案件のテスト結果は部下Eが取りまとめ済みで、確認を待っている。",
        "thread_id": "mail:thread:005",
        "evidence": "結果の確認をお願いします。",
        "confidence": "high"
      }
    ],
    "unknowns": [
      "A案件の納期への影響は、メールからは分からない。",
      "会議と口頭で決まったことは、このデータに含まれない。"
    ],
    "notice": null
  },
  "weekly": {
    "status": "ok",
    "headline": "今週は、A案件の合意とB案件の整理が進んだ。",
    "bullets": [
      {
        "kind": "result",
        "text": "A案件の試験項目は、2件追加する方向で揃った。",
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
        "text": "B案件の追加費用は、上長Cの回答待ちで止まっている。",
        "thread_id": "mail:thread:015",
        "evidence": "今日中に可否を教えていただけると助かります。",
        "confidence": "mid"
      },
      {
        "kind": "waiting",
        "text": "顧客Aへ送った検収日程の案に、5日間回答がない。",
        "thread_id": "mail:thread:009",
        "evidence": "日程案への回答を、お待ちしております。",
        "confidence": "mid"
      },
      {
        "kind": "change",
        "text": "B案件の温度条件の変更案が届いた。",
        "thread_id": "mail:thread:002",
        "evidence": "温度条件の変更は明日の午前までに一度ご確認ください。",
        "confidence": "high"
      },
      {
        "kind": "done",
        "text": "A案件のテスト結果は、部下Eが取りまとめた。",
        "thread_id": "mail:thread:005",
        "evidence": "結果の確認をお願いします。",
        "confidence": "mid"
      }
    ],
    "unknowns": [],
    "notice": null
  },
  "counts": {
    "threads": 30,
    "new": 17,
    "act": 8,
    "wait": 7,
    "read": 13,
    "unknown": 2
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
      "subject": "A案件 試験項目の追加と検収日程について",
      "last_from": "顧客A",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "sender_email": "customer-a.example.invalid",
      "message_count": 8,
      "unread": true,
      "changed": true,
      "elapsed_days": 2,
      "due": "2026-11-13",
      "ticket_refs": [
        "REDMINE-10001"
      ],
      "decided_by": "rule",
      "confidence": null,
      "reason": "自分宛で、最後の送信者が顧客。返信していない。",
      "evidence": "試験項目を2件追加したく、今週金曜までに可否をご回答ください。",
      "excerpt": "お世話になっております。試験項目を2件追加したく、今週金曜までに可否をご回答ください。別件ですが、検収の日程も1週間前倒しできないかご検討をお願いします。",
      "effort_minutes": 60,
      "effort_model": "consult",
      "effort_model_label": "相談・調整"
    },
    {
      "id": "mail:thread:002",
      "category": "act",
      "counterpart": "customer",
      "addressed": "to",
      "subject": "B案件 仕様変更の確認（温度条件）",
      "last_from": "顧客B",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 3,
      "unread": true,
      "changed": true,
      "elapsed_days": 1,
      "due": "2026-11-12",
      "ticket_refs": [
        "REDMINE-10014"
      ],
      "decided_by": "rule",
      "confidence": null,
      "reason": "自分宛で、顧客が期限を付けて確認を求めている。",
      "evidence": "温度条件の変更は明日の午前までに一度ご確認ください。",
      "excerpt": "温度条件の変更案を添付の表にまとめました。温度条件の変更は明日の午前までに一度ご確認ください。",
      "effort_minutes": 15,
      "effort_model": "reply",
      "effort_model_label": "返信だけ"
    },
    {
      "id": "mail:thread:003",
      "category": "act",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "C案件 検収条件の確認依頼",
      "last_from": "顧客C",
      "folder_path": "\\共有/案件C/設計と検討の資料",
      "folder_name": "設計と検討の資料",
      "message_count": 5,
      "unread": true,
      "changed": false,
      "elapsed_days": 0,
      "due": null,
      "ticket_refs": [],
      "decided_by": "llm",
      "confidence": "mid",
      "reason": "CC だが、顧客が自分の判断を求める一文がある。",
      "evidence": "この条件で問題ないか、ご意見をいただけますか。",
      "excerpt": "検収条件の案を整理しました。この条件で問題ないか、ご意見をいただけますか。他部門からも確認が入る予定です。",
      "effort_minutes": 30,
      "effort_model": "review",
      "effort_model_label": "確認・判断"
    },
    {
      "id": "mail:thread:004",
      "category": "act",
      "counterpart": "team",
      "addressed": "to",
      "subject": "B案件 試験環境の遅れと方針の相談",
      "last_from": "部下B",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "sender_email": "member-b.example.invalid",
      "message_count": 6,
      "unread": true,
      "changed": true,
      "elapsed_days": 3,
      "due": "2026-11-14",
      "ticket_refs": [
        "REDMINE-10023"
      ],
      "decided_by": "knn",
      "confidence": "high",
      "reason": "部下からの相談で、自分の判断待ち。過去の相談に近い。",
      "evidence": "判断をいただけないと、来週の試験に間に合いません。",
      "excerpt": "B案件の試験環境の準備が2日遅れています。判断をいただけないと、来週の試験に間に合いません。11月14日までに方針をいただけると助かります。",
      "effort_minutes": 60,
      "effort_model": "consult",
      "effort_model_label": "相談・調整"
    },
    {
      "id": "mail:thread:005",
      "category": "act",
      "counterpart": "team",
      "addressed": "to",
      "subject": "A案件 テスト結果の報告と確認",
      "last_from": "部下E",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 2,
      "unread": false,
      "changed": false,
      "elapsed_days": 1,
      "due": null,
      "ticket_refs": [
        "REDMINE-10031"
      ],
      "decided_by": "rule",
      "confidence": null,
      "reason": "部下からの回答が届いた。内容を確認して完了にするか決める。",
      "evidence": "結果の確認をお願いします。",
      "excerpt": "A案件の試験結果を取りまとめました。不具合は2件で、いずれも再現しています。結果の確認をお願いします。",
      "effort_minutes": 15,
      "effort_model": "reply",
      "effort_model_label": "返信だけ",
      "answered_by_reply": true,
      "answer_source": "rule",
      "answer_basis": "不具合は2件で、いずれも再現しています。"
    },
    {
      "id": "mail:thread:006",
      "category": "act",
      "counterpart": "team",
      "addressed": "to",
      "subject": "C案件 見積の前提条件の承認",
      "last_from": "部下F",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": 0,
      "due": "2026-11-12",
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "部下からの承認依頼で、期限が明日になっている。",
      "evidence": "明日中に承認の可否をいただけますか。",
      "excerpt": "C案件の見積の前提条件を変えたいと考えています。明日中に承認の可否をいただけますか。",
      "effort_minutes": 30,
      "effort_model": "review",
      "effort_model_label": "確認・判断"
    },
    {
      "id": "mail:thread:007",
      "category": "act",
      "counterpart": "internal",
      "addressed": "to",
      "subject": "上長C 四半期資料の数字の確認",
      "last_from": "上長C",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 4,
      "unread": true,
      "changed": true,
      "elapsed_days": 2,
      "due": "2026-11-16",
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "上長からの依頼で、自分宛。期限が書かれている。",
      "evidence": "月曜までに、差分の数字を確認して返してください。",
      "excerpt": "四半期の資料の骨子を見ました。月曜までに、差分の数字を確認して返してください。方針は前回の会議のとおりで構いません。",
      "effort_minutes": 90,
      "effort_model": "admin",
      "effort_model_label": "管理作業・調査"
    },
    {
      "id": "mail:thread:008",
      "category": "act",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "他部門D 設備点検の停止時間の調整",
      "last_from": "他部門D",
      "folder_path": "\\共有/設備",
      "folder_name": "設備",
      "message_count": 3,
      "unread": true,
      "changed": true,
      "elapsed_days": 1,
      "due": "2026-11-13",
      "ticket_refs": [
        "GITLAB-45"
      ],
      "decided_by": "llm",
      "confidence": "high",
      "reason": "CC だが、停止時間への回答を求める一文がある。",
      "evidence": "停止時間に問題がなければ、金曜までに一言ください。",
      "excerpt": "設備点検の停止時間を前回より2時間短くしました。停止時間に問題がなければ、金曜までに一言ください。",
      "effort_minutes": 30,
      "effort_model": "review",
      "effort_model_label": "確認・判断"
    },
    {
      "id": "mail:thread:009",
      "category": "wait",
      "counterpart": "customer",
      "addressed": "to",
      "subject": "A案件 検収日程の回答の待ち",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 6,
      "unread": false,
      "changed": true,
      "elapsed_days": 5,
      "due": null,
      "ticket_refs": [
        "REDMINE-10005"
      ],
      "decided_by": "knn",
      "confidence": "high",
      "reason": "自分が日程案を送り、顧客の返信が5日ない。",
      "evidence": "日程案への回答を、お待ちしております。",
      "excerpt": "検収日程の案を先週お送りしました。ご都合を教えていただけますか。日程案への回答を、お待ちしております。",
      "last_to": [
        "顧客A"
      ],
      "last_to_emails": [
        "customer-a@example.invalid"
      ],
      "last_cc": [],
      "latest_received_excerpt": "日程案は確認しました。来週の火曜で調整します。",
      "latest_received_at": "2026-11-07T10:15:00+09:00",
      "latest_received_from": "顧客A"
    },
    {
      "id": "mail:thread:010",
      "category": "wait",
      "counterpart": "team",
      "addressed": "to",
      "subject": "B案件 見積の根拠資料",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 2,
      "unread": false,
      "changed": false,
      "elapsed_days": 4,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "最後の送信者が自分で、相手の返信がない。",
      "evidence": "根拠資料を送ってもらえますか。",
      "excerpt": "部下Bさん、B案件の見積の根拠資料を送ってもらえますか。工数の内訳が分かれば十分です。",
      "last_to": [
        "部下B",
        "上司C",
        "他部門D"
      ],
      "last_to_emails": [
        "team-b@example.invalid",
        "manager-c@example.invalid",
        "dept-d@example.invalid"
      ],
      "last_cc": [
        "他部門E"
      ],
      "latest_received_excerpt": "見積の根拠資料は、先週の打ち合わせで決めた作業項目ごとに分けて作っています。まず、設計の確認にかかる時間、次に、現地での動作確認にかかる時間、最後に、報告書の作成にかかる時間の3つです。現地の日程がまだ確定していないため、動作確認の時間は仮の数字です。日程が決まり次第、その部分だけ差し替えて送ります。工数の考え方について、追加のご指示があれば、明日の午前中までに教えてください。あわせて、単価の根拠も資料に添えます。確認後の修正が発生した場合は、別途見積もりを出します。作業範囲が変わらない場合は、今の条件で進められます。現地の調整が必要になった場合は、日程と人数を分けて記載します。",
      "latest_received_at": "2026-11-08T17:40:00+09:00",
      "latest_received_from": "部下B"
    },
    {
      "id": "mail:thread:011",
      "category": "wait",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "C案件 納品物の受領確認",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 3,
      "unread": false,
      "changed": false,
      "elapsed_days": 3,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "最後の送信者が自分で、相手の受領の返信がない。",
      "evidence": "受領の確認を一言いただけると助かります。",
      "excerpt": "納品物を先週お送りしました。受領の確認を一言いただけると助かります。",
      "last_to": [
        "顧客C"
      ],
      "last_to_emails": [
        "customer-c@example.invalid"
      ],
      "last_cc": [
        "顧客A",
        "顧客B",
        "顧客H"
      ],
      "latest_received_excerpt": "受領しました。中身は明日確認します。",
      "latest_received_at": "2026-11-08T09:05:00+09:00",
      "latest_received_from": "顧客C"
    },
    {
      "id": "mail:thread:012",
      "category": "wait",
      "counterpart": "customer",
      "addressed": "to",
      "subject": "A案件 仕様書の版数について",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 3,
      "unread": false,
      "changed": true,
      "elapsed_days": 2,
      "due": null,
      "ticket_refs": [
        "REDMINE-10010"
      ],
      "decided_by": "llm",
      "confidence": "low",
      "reason": "版数の確認を依頼したが返事がない。AI の見立て。",
      "evidence": "どの版を正とするか、確認をお願いします。",
      "excerpt": "仕様書は版数が2つ残っています。どの版を正とするか、確認をお願いします。"
    },
    {
      "id": "mail:thread:013",
      "category": "wait",
      "counterpart": "team",
      "addressed": "to",
      "subject": "C案件 レビュー指摘の対応状況",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 4,
      "unread": false,
      "changed": true,
      "elapsed_days": 2,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "部下に対応を頼み、進み具合の返信がない。",
      "evidence": "進み具合を教えてもらえますか。",
      "excerpt": "レビューの指摘への対応を、今週中にお願いしました。進み具合を教えてもらえますか。"
    },
    {
      "id": "mail:thread:014",
      "category": "wait",
      "counterpart": "team",
      "addressed": "to",
      "subject": "A案件 結合試験の日程の確認",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 2,
      "unread": false,
      "changed": false,
      "elapsed_days": 1,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "最後の送信者が自分で、相手の日程の返信がない。",
      "evidence": "空いている日を教えてもらえますか。",
      "excerpt": "結合試験の日程を、来週の火曜と木曜で考えています。空いている日を教えてもらえますか。"
    },
    {
      "id": "mail:thread:015",
      "category": "wait",
      "counterpart": "internal",
      "addressed": "to",
      "subject": "上長C 稟議の回答待ち（B案件の追加費用）",
      "last_from": "自分",
      "folder_path": "\\送信済み",
      "folder_name": "送信済み",
      "message_count": 2,
      "unread": false,
      "changed": true,
      "elapsed_days": 0,
      "due": null,
      "ticket_refs": [
        "REDMINE-10050"
      ],
      "decided_by": "knn",
      "confidence": "high",
      "reason": "稟議を出し、上長の回答がまだない。",
      "evidence": "今日中に可否を教えていただけると助かります。",
      "excerpt": "B案件の追加費用について、稟議を出しました。今日中に可否を教えていただけると助かります。"
    },
    {
      "id": "mail:thread:026",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "備品の棚卸しの結果",
      "last_from": "他部門E",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 2,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "high",
      "reason": "結果の共有で、返信は求められていない。",
      "evidence": "棚卸しの結果を共有します。",
      "excerpt": "備品の棚卸しが終わりました。棚卸しの結果を共有します。差異はありませんでした。",
      "closed_by_reply": true,
      "completion_source": "rule",
      "completion_basis": "棚卸しが終わりました"
    },
    {
      "id": "mail:thread:016",
      "category": "read",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "B案件 仕様書の改版のお知らせ",
      "last_from": "顧客B",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "CC で受けた案内で、自分の操作は不要と読める。",
      "evidence": "改版の内容を共有します。",
      "excerpt": "関係各位。B案件の仕様書を改版しました。改版の内容を共有します。ご不明点は担当へお問い合わせください。"
    },
    {
      "id": "mail:thread:017",
      "category": "read",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "C案件 打ち合わせの議事録",
      "last_from": "顧客C",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 4,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "議事録の共有で、返信は求められていない。",
      "evidence": "議事録を共有します。",
      "excerpt": "先日の打ち合わせの議事録を共有します。決定事項は3点です。"
    },
    {
      "id": "mail:thread:018",
      "category": "read",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "A案件 月次の進捗（送付のみ）",
      "last_from": "顧客A",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "llm",
      "confidence": "high",
      "reason": "月次の進捗の送付で、返信を求める文はない。",
      "evidence": "月次の進捗を送付します。",
      "excerpt": "A案件の月次の進捗を送付します。今月は予定どおり進んでいます。"
    },
    {
      "id": "mail:thread:019",
      "category": "read",
      "counterpart": "customer",
      "addressed": "cc",
      "subject": "顧客H 製品の問い合わせの写し",
      "last_from": "顧客H",
      "folder_path": "\\アーカイブ/問い合わせ",
      "folder_name": "問い合わせ",
      "message_count": 2,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "写しの共有で、担当は別と書かれている。",
      "evidence": "対応は別の担当が行います。",
      "excerpt": "写しとして共有します。対応は別の担当が行います。"
    },
    {
      "id": "mail:thread:020",
      "category": "read",
      "counterpart": "team",
      "addressed": "cc",
      "subject": "B案件 週次の作業メモ",
      "last_from": "部下B",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "作業メモの共有で、返信は求められていない。",
      "evidence": "資料の整理を進めています。",
      "excerpt": "今週の作業メモを送ります。資料の整理を進めています。"
    },
    {
      "id": "mail:thread:021",
      "category": "read",
      "counterpart": "team",
      "addressed": "cc",
      "subject": "C案件 定例の出欠連絡",
      "last_from": "部下F",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "出欠の共有で、自分の判断は不要と読める。",
      "evidence": "当日は参加します。",
      "excerpt": "来週の定例に、当日は参加します。資料は前日までに共有します。"
    },
    {
      "id": "mail:thread:022",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "上長C 年度計画の全体版",
      "last_from": "上長C",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "high",
      "reason": "全体版の共有で、各案件の欄を見るよう書かれている。",
      "evidence": "各案件の欄はご確認ください。",
      "excerpt": "年度計画の全体版を共有します。各案件の欄はご確認ください。"
    },
    {
      "id": "mail:thread:023",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "他部門D 来月の機器点検の予定",
      "last_from": "他部門D",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "CC で受けた共有。過去に読むだけとした例に近い。",
      "evidence": "来月の機器の点検予定を共有します。",
      "excerpt": "関係各位。来月の機器の点検予定を共有します。対応が必要な方には別途ご連絡します。"
    },
    {
      "id": "mail:thread:024",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "社内の勉強会の案内",
      "last_from": "他部門F",
      "folder_path": "\\共有/社内",
      "folder_name": "社内",
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "案内で、参加は任意と書かれている。",
      "evidence": "参加は任意です。",
      "excerpt": "社内の勉強会の案内です。参加は任意です。"
    },
    {
      "id": "mail:thread:025",
      "category": "read",
      "counterpart": "internal",
      "addressed": "to",
      "subject": "経費精算の締め日の連絡",
      "last_from": "上長C",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "llm",
      "confidence": "high",
      "reason": "締め日の連絡で、自分の作業は必要ない。",
      "evidence": "締め日は今月末です。",
      "excerpt": "経費精算の締め日は今月末です。提出済みの方は対応不要です。"
    },
    {
      "id": "mail:thread:027",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "社内の制度変更のお知らせ",
      "last_from": "他部門D",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "制度の案内で、対応は求められていない。",
      "evidence": "4月から運用が変わります。",
      "excerpt": "社内の制度変更のお知らせです。4月から運用が変わります。詳細は社内の掲示を参照してください。"
    },
    {
      "id": "mail:thread:028",
      "category": "read",
      "counterpart": "internal",
      "addressed": "cc",
      "subject": "A案件 打ち合わせの議事録の写し",
      "last_from": "上長C",
      "folder_path": "\\受信トレイ",
      "folder_name": "受信トレイ",
      "message_count": 3,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "mid",
      "reason": "上長への写しで、自分の対応は書かれていない。",
      "evidence": "写しとして共有します。",
      "excerpt": "A案件の打ち合わせの議事録を、写しとして共有します。内容は共有のみです。"
    },
    {
      "id": "mail:thread:029",
      "category": "unknown",
      "counterpart": "unknown",
      "addressed": "to",
      "subject": "自動配信 週次の利用状況",
      "last_from": "自動配信",
      "folder_path": "\\受信トレイ/通知",
      "folder_name": "通知",
      "message_count": 1,
      "unread": true,
      "changed": true,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "rule",
      "confidence": null,
      "reason": "送信者が自動配信で、相手を判断できない。",
      "evidence": null,
      "excerpt": "本日の利用状況を自動で配信します。詳しくは配信元の表示を参照してください。"
    },
    {
      "id": "mail:thread:030",
      "category": "unknown",
      "counterpart": "unknown",
      "addressed": "cc",
      "subject": "差出人の確認できない案内",
      "last_from": null,
      "message_count": 1,
      "unread": false,
      "changed": false,
      "elapsed_days": null,
      "due": null,
      "ticket_refs": [],
      "decided_by": "knn",
      "confidence": "low",
      "reason": "差出人の表示がなく、相手を判断できない。AI の見立て。",
      "evidence": "ご確認いただける方は、一言返信ください。",
      "excerpt": "ご確認いただける方は、一言返信ください。内容は会議室の予約についてです。"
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
        },
        {
          "title": "挨拶",
          "excerpt": "お世話になっております。",
          "kind": "other",
          "who_acts": "unknown",
          "due_hint": null,
          "ticket_candidates": [],
          "confidence": "low"
        }
      ],
      "note": "話題は3つ。試験項目の件だけ既存のチケットで追える。"
    },
    {
      "thread_id": "mail:thread:004",
      "topics": [
        {
          "title": "試験環境の遅れ",
          "excerpt": "B案件の試験環境の準備が2日遅れています。",
          "kind": "fyi",
          "who_acts": "other",
          "due_hint": null,
          "ticket_candidates": [],
          "confidence": "mid"
        },
        {
          "title": "方針の判断",
          "excerpt": "11月14日までに方針をいただけると助かります。",
          "kind": "request",
          "who_acts": "me",
          "due_hint": "2026-11-14",
          "ticket_candidates": [
            "REDMINE-10023"
          ],
          "confidence": "high"
        }
      ],
      "note": "遅れの原因は本文に書かれていない。判断は自分が持つ。"
    },
    {
      "thread_id": "mail:thread:009",
      "topics": [
        {
          "title": "検収日程の案",
          "excerpt": "検収日程の案を先週お送りしました。",
          "kind": "schedule",
          "who_acts": "other",
          "due_hint": null,
          "ticket_candidates": [
            "REDMINE-10005"
          ],
          "confidence": "high"
        },
        {
          "title": "顧客への確認事項",
          "excerpt": "ご都合を教えていただけますか。",
          "kind": "question",
          "who_acts": "other",
          "due_hint": null,
          "ticket_candidates": [],
          "confidence": "low"
        },
        {
          "title": "回答待ち",
          "excerpt": "日程案への回答を、お待ちしております。",
          "kind": "request",
          "who_acts": "other",
          "due_hint": null,
          "ticket_candidates": [],
          "confidence": "mid"
        }
      ],
      "note": "止まっているのは日程案の回答だけ。"
    }
  ],
  "meta": {
    "model": "local-model",
    "embed_model": "local-embedding",
    "prompt_version": "daily-v1",
    "classify_mode": "rule+knn+llm",
    "coverage_note": "メールだけを見ています。会議と口頭は含みません。"
  },
  "schedule": {
    "status": "ok",
    "enabled": true,
    "as_of": "2026-11-11T09:10:00+09:00",
    "workday": {
      "start": "09:00",
      "end": "18:00"
    },
    "min_block_minutes": 10,
    "count_tentative": false,
    "today": {
      "date": "2026-11-11",
      "free_minutes": 240,
      "largest_gap_minutes": 150,
      "next_start": "2026-11-11T09:30:00+09:00",
      "events": [
        {
          "start_at": "2026-11-11T00:00:00+09:00",
          "end_at": "2026-11-12T00:00:00+09:00",
          "subject": "D案件 終日立会い",
          "local_action": {
            "kind": "open_event",
            "entry_id": "mock-event-001",
            "store_id": "mock-store"
          },
          "all_day": true,
          "private": false,
          "tentative": false,
          "location": null,
          "ticket_refs": [],
          "online_meeting": null
        },
        {
          "start_at": "2026-11-11T09:30:00+09:00",
          "end_at": "2026-11-11T11:00:00+09:00",
          "subject": "A案件 定例 REDMINE-10001",
          "local_action": {
            "kind": "open_event",
            "entry_id": "mock-event-002",
            "store_id": "mock-store"
          },
          "all_day": false,
          "private": false,
          "tentative": false,
          "location": "会議室A",
          "ticket_refs": [
            "REDMINE-10001"
          ],
          "online_meeting": {
            "provider": "teams",
            "url": "https://teams.microsoft.com/l/meetup-join/19%3ameeting_mock_a%40thread.v2/0"
          },
          "detail": "議題: 検収日程と試験項目の追加。決定: 次回までに項目を追加する。"
        },
        {
          "start_at": "2026-11-11T10:00:00+09:00",
          "end_at": "2026-11-11T10:45:00+09:00",
          "subject": "C案件 例外レビュー REDMINE-10031",
          "local_action": {
            "kind": "open_event",
            "entry_id": "mock-event-003",
            "store_id": "mock-store"
          },
          "all_day": false,
          "private": false,
          "tentative": true,
          "location": null,
          "ticket_refs": [
            "REDMINE-10031"
          ],
          "online_meeting": null,
          "detail": "議題: 例外条件の確認。未回答のため、出席は未確定。"
        },
        {
          "start_at": "2026-11-11T11:15:00+09:00",
          "end_at": "2026-11-11T12:30:00+09:00",
          "subject": "B案件 検収打合せ REDMINE-10014",
          "local_action": {
            "kind": "open_event",
            "entry_id": "mock-event-004",
            "store_id": "mock-store"
          },
          "all_day": false,
          "private": false,
          "tentative": true,
          "location": null,
          "ticket_refs": [
            "REDMINE-10014"
          ],
          "online_meeting": {
            "provider": "teams",
            "url": "https://teams.microsoft.com/l/meetup-join/19%3ameeting_mock_b%40thread.v2/0"
          },
          "detail": "議題: 検収条件の合意。決定: 温度条件を再確認する。"
        },
        {
          "start_at": "2026-11-11T13:30:00+09:00",
          "end_at": "2026-11-11T15:00:00+09:00",
          "subject": "予定あり",
          "all_day": false,
          "private": true,
          "tentative": false,
          "location": null,
          "ticket_refs": [],
          "online_meeting": null
        },
        {
          "start_at": "2026-11-11T15:15:00+09:00",
          "end_at": "2026-11-11T16:30:00+09:00",
          "subject": "C案件 週次 REDMINE-10023",
          "local_action": {
            "kind": "open_event",
            "entry_id": "mock-event-005",
            "store_id": "mock-store"
          },
          "all_day": false,
          "private": false,
          "tentative": false,
          "location": null,
          "ticket_refs": [
            "REDMINE-10023"
          ],
          "online_meeting": null
        },
        {
          "start_at": "2026-11-11T16:45:00+09:00",
          "end_at": "2026-11-11T17:30:00+09:00",
          "subject": "1on1",
          "all_day": false,
          "private": false,
          "tentative": false,
          "location": null,
          "ticket_refs": [],
          "online_meeting": null
        }
      ],
      "free_blocks": [
        {
          "start_at": "2026-11-11T09:00:00+09:00",
          "end_at": "2026-11-11T09:30:00+09:00",
          "minutes": 30
        },
        {
          "start_at": "2026-11-11T11:00:00+09:00",
          "end_at": "2026-11-11T13:30:00+09:00",
          "minutes": 150
        },
        {
          "start_at": "2026-11-11T15:00:00+09:00",
          "end_at": "2026-11-11T15:15:00+09:00",
          "minutes": 15
        },
        {
          "start_at": "2026-11-11T16:30:00+09:00",
          "end_at": "2026-11-11T16:45:00+09:00",
          "minutes": 15
        },
        {
          "start_at": "2026-11-11T17:30:00+09:00",
          "end_at": "2026-11-11T18:00:00+09:00",
          "minutes": 30
        }
      ]
    },
    "week": [
      {
        "date": "2026-11-12",
        "meetings": 2,
        "due": 2,
        "free_minutes": 300,
        "events": [
          {
            "id": "e-2026-11-12-0",
            "start_at": "2026-11-12T09:30:00+09:00",
            "end_at": "2026-11-12T11:30:00+09:00",
            "subject": "F案件 進捗確認",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-006",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-12-1",
            "start_at": "2026-11-12T13:00:00+09:00",
            "end_at": "2026-11-12T15:00:00+09:00",
            "subject": "G案件 検収打合せ",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-007",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          }
        ],
        "free_blocks": [
          {
            "start_at": "2026-11-12T09:00:00+09:00",
            "end_at": "2026-11-12T09:30:00+09:00",
            "minutes": 30
          },
          {
            "start_at": "2026-11-12T11:30:00+09:00",
            "end_at": "2026-11-12T13:00:00+09:00",
            "minutes": 90
          },
          {
            "start_at": "2026-11-12T15:00:00+09:00",
            "end_at": "2026-11-12T18:00:00+09:00",
            "minutes": 180
          }
        ],
        "largest_gap_minutes": 180,
        "status": "ok"
      },
      {
        "date": "2026-11-13",
        "meetings": 4,
        "due": 2,
        "free_minutes": 45,
        "events": [
          {
            "id": "e-2026-11-13-0",
            "start_at": "2026-11-13T09:00:00+09:00",
            "end_at": "2026-11-13T10:30:00+09:00",
            "subject": "A案件 定例",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-008",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-13-1",
            "start_at": "2026-11-13T10:30:00+09:00",
            "end_at": "2026-11-13T12:30:00+09:00",
            "subject": "B案件 仕様確認",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-009",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-13-2",
            "start_at": "2026-11-13T13:00:00+09:00",
            "end_at": "2026-11-13T15:30:00+09:00",
            "subject": "C案件 検収",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-010",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-13-3",
            "start_at": "2026-11-13T15:45:00+09:00",
            "end_at": "2026-11-13T18:00:00+09:00",
            "subject": "D案件 課題整理",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-011",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          }
        ],
        "free_blocks": [
          {
            "start_at": "2026-11-13T12:30:00+09:00",
            "end_at": "2026-11-13T13:00:00+09:00",
            "minutes": 30
          },
          {
            "start_at": "2026-11-13T15:30:00+09:00",
            "end_at": "2026-11-13T15:45:00+09:00",
            "minutes": 15
          }
        ],
        "largest_gap_minutes": 30,
        "status": "ok"
      },
      {
        "date": "2026-11-14",
        "meetings": 1,
        "due": 1,
        "free_minutes": 240,
        "events": [
          {
            "id": "e-2026-11-14-0",
            "start_at": "2026-11-14T10:00:00+09:00",
            "end_at": "2026-11-14T15:00:00+09:00",
            "subject": "E案件 立会い",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-012",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          }
        ],
        "free_blocks": [
          {
            "start_at": "2026-11-14T09:00:00+09:00",
            "end_at": "2026-11-14T10:00:00+09:00",
            "minutes": 60
          },
          {
            "start_at": "2026-11-14T15:00:00+09:00",
            "end_at": "2026-11-14T18:00:00+09:00",
            "minutes": 180
          }
        ],
        "largest_gap_minutes": 180,
        "status": "ok"
      },
      {
        "date": "2026-11-15",
        "meetings": 0,
        "due": 0,
        "free_minutes": 540,
        "events": [],
        "free_blocks": [
          {
            "start_at": "2026-11-15T09:00:00+09:00",
            "end_at": "2026-11-15T18:00:00+09:00",
            "minutes": 540
          }
        ],
        "largest_gap_minutes": 540,
        "status": "empty"
      },
      {
        "date": "2026-11-16",
        "meetings": 3,
        "due": 1,
        "free_minutes": 180,
        "events": [
          {
            "id": "e-2026-11-16-0",
            "start_at": "2026-11-16T09:30:00+09:00",
            "end_at": "2026-11-16T11:30:00+09:00",
            "subject": "A案件 週次",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-013",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-16-1",
            "start_at": "2026-11-16T13:00:00+09:00",
            "end_at": "2026-11-16T15:00:00+09:00",
            "subject": "B案件 検討",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-014",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-16-2",
            "start_at": "2026-11-16T15:30:00+09:00",
            "end_at": "2026-11-16T17:30:00+09:00",
            "subject": "C案件 確認",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-015",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          }
        ],
        "free_blocks": [
          {
            "start_at": "2026-11-16T09:00:00+09:00",
            "end_at": "2026-11-16T09:30:00+09:00",
            "minutes": 30
          },
          {
            "start_at": "2026-11-16T12:00:00+09:00",
            "end_at": "2026-11-16T13:00:00+09:00",
            "minutes": 60
          },
          {
            "start_at": "2026-11-16T16:30:00+09:00",
            "end_at": "2026-11-16T18:00:00+09:00",
            "minutes": 90
          }
        ],
        "largest_gap_minutes": 90,
        "status": "ok"
      },
      {
        "date": "2026-11-17",
        "meetings": 2,
        "due": 0,
        "free_minutes": 300,
        "events": [
          {
            "id": "e-2026-11-17-0",
            "start_at": "2026-11-17T10:00:00+09:00",
            "end_at": "2026-11-17T12:00:00+09:00",
            "subject": "C案件 打合せ",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-016",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          },
          {
            "id": "e-2026-11-17-1",
            "start_at": "2026-11-17T14:00:00+09:00",
            "end_at": "2026-11-17T16:00:00+09:00",
            "subject": "D案件 確認",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-017",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          }
        ],
        "free_blocks": [
          {
            "start_at": "2026-11-17T09:00:00+09:00",
            "end_at": "2026-11-17T10:00:00+09:00",
            "minutes": 60
          },
          {
            "start_at": "2026-11-17T12:00:00+09:00",
            "end_at": "2026-11-17T14:00:00+09:00",
            "minutes": 120
          },
          {
            "start_at": "2026-11-17T16:00:00+09:00",
            "end_at": "2026-11-17T18:00:00+09:00",
            "minutes": 120
          }
        ],
        "largest_gap_minutes": 120,
        "status": "ok"
      },
      {
        "date": "2026-11-18",
        "meetings": 1,
        "due": 0,
        "free_minutes": 420,
        "events": [
          {
            "id": "e-2026-11-18-0",
            "start_at": "2026-11-18T10:00:00+09:00",
            "end_at": "2026-11-18T12:00:00+09:00",
            "subject": "F案件 定例",
            "local_action": {
              "kind": "open_event",
              "entry_id": "mock-event-018",
              "store_id": "mock-store"
            },
            "all_day": false,
            "private": false,
            "tentative": false,
            "location": null,
            "ticket_refs": [],
            "online_meeting": null
          }
        ],
        "free_blocks": [
          {
            "start_at": "2026-11-18T09:00:00+09:00",
            "end_at": "2026-11-18T10:00:00+09:00",
            "minutes": 60
          },
          {
            "start_at": "2026-11-18T12:00:00+09:00",
            "end_at": "2026-11-18T18:00:00+09:00",
            "minutes": 360
          }
        ],
        "largest_gap_minutes": 360,
        "status": "ok"
      }
    ],
    "error": null,
    "ai_summary": "今日はA案件 定例 REDMINE-10001・C案件 例外レビュー REDMINE-10031が重なり、期限11/12のB案件 仕様変更の確認（温度条件）につながるA案件 定例を優先して検収日程を決める。"
  },
  "ticket_demo": {
    "as_of": "2026-12-13T09:00:00+09:00",
    "sources": [
      {
        "name": "outlook",
        "label": "Outlook",
        "status": "ok",
        "as_of": "2026-12-13T08:55:00+09:00"
      },
      {
        "name": "redmine",
        "label": "Redmine",
        "status": "ok",
        "as_of": "2026-12-13T08:58:00+09:00"
      },
      {
        "name": "gitlab",
        "label": "GitLab",
        "status": "stale",
        "as_of": "2026-12-13T08:45:00+09:00"
      }
    ],
    "today": {
      "tasks": [
        {
          "id": "p1",
          "kind": "personal",
          "title": "顧客への回答をまとめる",
          "source": "フラグ付きメール",
          "due": "今日 17:00",
          "next": "返信案を作る",
          "attention": null,
          "external": null
        },
        {
          "id": "t1",
          "kind": "team",
          "title": "ログイン画面の不具合を直す",
          "source": "REDMINE-10042",
          "status": "進行中",
          "due": "明日",
          "next": "原因を切り分ける",
          "attention": "担当",
          "external": "https://redmine.example.invalid/issues/1234"
        },
        {
          "id": "p2",
          "kind": "personal",
          "title": "見積りの前提を確認する",
          "source": "フラグ付きメール",
          "due": "12/15",
          "next": "経理に確認する",
          "attention": null,
          "external": null
        }
      ],
      "changes": {
        "redmine": 2,
        "gitlab": 1
      },
      "evening": {
        "done": 1,
        "tomorrow": 1,
        "waiting": 1
      }
    },
    "triage": [
      {
        "id": "m1",
        "title": "請求書の確認",
        "excerpt": "今月の請求書に差分があります。",
        "reasons": [
          "flag",
          "today"
        ],
        "reasonLabels": [
          "フラグ付き",
          "今日"
        ],
        "age": "08:10",
        "suggest": "personal"
      },
      {
        "id": "m2",
        "title": "ログイン画面の不具合",
        "excerpt": "ログイン後にエラー画面が出る。",
        "reasons": [
          "number"
        ],
        "reasonLabels": [
          "番号 REDMINE-10042"
        ],
        "age": "07:55",
        "suggest": "link"
      },
      {
        "id": "m3",
        "title": "来週の打ち合わせ資料",
        "excerpt": "資料の構成を相談したい。",
        "reasons": [
          "act",
          "today"
        ],
        "reasonLabels": [
          "ACT",
          "今日"
        ],
        "age": "昨日",
        "suggest": "personal"
      },
      {
        "id": "m4",
        "title": "新機能の相談",
        "excerpt": "検索の範囲を広げたい。",
        "reasons": [
          "flag"
        ],
        "reasonLabels": [
          "フラグ付き"
        ],
        "age": "昨日",
        "suggest": "team"
      },
      {
        "id": "m5",
        "title": "緊急の連絡",
        "excerpt": "本日中に確認が必要。",
        "reasons": [
          "act",
          "today"
        ],
        "reasonLabels": [
          "ACT",
          "期限 今日"
        ],
        "age": "08:30",
        "suggest": "personal"
      }
    ],
    "create": {
      "source": {
        "subject": "ログイン画面の不具合",
        "excerpt": "ログイン後にエラー画面が出る。再現手順は…"
      },
      "project": "サンプルプロジェクト",
      "tracker": "バグ",
      "subject": "ログイン画面でエラーが出る",
      "body": "## 事象\nログイン後にエラー画面が出る。\n\n## 再現手順\n1. ログインする\n2. 画面を開く\n\n## 期待\nログインできる。",
      "assignee": "自分",
      "due": "2026-12-15",
      "priority": "高",
      "labels": "bug, login",
      "related": [
        "元メール 1件"
      ],
      "duplicate": {
        "id": "REDMINE-10042",
        "title": "ログイン画面の不具合"
      }
    }
  }
};

// index.html 単体用。配布する単一 HTML では build_mock.py が本体の filter_view から作る。
window.SB_DATA.sample_priorities = {
  today: [['mail:thread:002', '期限まで1日'], ['mail:thread:006', '期限まで1日'], ['mail:thread:008', '期限まで2日']],
  normal: [['mail:thread:001', '2日止めている'], ['mail:thread:004', '3日止めている'], ['mail:thread:007', '2日止めている']]
};
