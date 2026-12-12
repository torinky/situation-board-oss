"""案件、今日の3手、非表示、範囲要約のテスト。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import triage  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.view_range import filter_view  # noqa: E402


def thread(thread_id: str, subject: str, **kwargs) -> dict:
    base = {
        "id": thread_id,
        "subject": subject,
        "category": "act",
        "counterpart": "customer",
        "changed": True,
        "unread": True,
        "elapsed_days": 2,
        "due": None,
        "ticket_refs": [],
        "importance": "normal",
        "last_at": "2026-11-14T09:00:00+09:00",
        "excerpt": "確認をお願いします。",
        "evidence": "確認をお願いします。",
    }
    base.update(kwargs)
    return base


def view_of(threads: list[dict]) -> dict:
    return {
        "as_of": "2026-11-14T09:00:00+09:00",
        "generated_at": "2026-11-14T09:01:00+09:00",
        "threads": threads,
        "splits": [],
        "brief": {"headline": "x", "bullets": []},
        "weekly": {"headline": "x", "bullets": []},
        "counts": {"threads": len(threads)},
        "meta": {"display": {}},
        "cases": [],
        "hidden": {},
    }


class TriageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_subject_case_name_groups_threads(self):
        view = view_of([
            thread("t1", "A案件 見積の確認"),
            thread("t2", "A案件 検収の日程"),
            thread("t3", "雑談"),
        ])
        triage.decorate(view, triage.empty())
        names = {c["name"]: c["thread_count"] for c in view["cases"]}
        self.assertEqual(names["A案件"], 2)
        self.assertEqual(len(view["cases"]), 2)
        self.assertEqual(view["threads"][0]["case_labels"], ["A案件"])

    def test_ticket_is_used_when_subject_has_no_case_name(self):
        view = view_of([thread("t1", "見積の確認", ticket_refs=["REDMINE-10001"])])
        triage.decorate(view, triage.empty())
        self.assertEqual(view["cases"][0]["id"], "ticket:REDMINE-10001")
        self.assertEqual(view["cases"][0]["source"], "ticket")

    def test_done_case_is_hidden_and_restorable(self):
        view = view_of([thread("t1", "A案件 見積"), thread("t2", "B案件 納品")])
        triage.set_status(self.config, "name:A案件", "done")
        triage.decorate(view, triage.load(self.config))
        self.assertEqual(view["counts"]["threads"], 1)
        self.assertEqual(view["hidden"]["count"], 1)
        self.assertTrue(view["threads"][0]["hidden"])
        self.assertEqual(view["hidden"]["cases"][0]["state"], "done")

        filtered = filter_view(view, 7)
        self.assertEqual([t["id"] for t in filtered["threads"]], ["t2"])
        self.assertEqual(filtered["hidden"]["count"], 1)
        raw = (Path(self.tmp.name) / "triage.sqlite3").read_bytes()
        self.assertNotIn("A案件".encode("utf-8"), raw)

        triage.set_status(self.config, "name:A案件", "active")
        triage.decorate(view, triage.load(self.config))
        self.assertEqual(view["counts"]["threads"], 2)
        self.assertEqual(view["hidden"]["count"], 0)

    def test_mixed_thread_stays_visible(self):
        view = view_of([thread("t1", "【A案件】【B案件】 共通の確認")])
        triage.set_status(self.config, "name:A案件", "done")
        triage.decorate(view, triage.load(self.config))
        item = view["threads"][0]
        self.assertFalse(item["hidden"])
        self.assertTrue(item["mixed"])
        self.assertEqual(view["counts"]["threads"], 1)
        self.assertEqual(view["hidden"]["count"], 0)

    def test_thread_done_hides_only_that_thread_and_restores(self):
        view = view_of([
            thread("t1", "A案件 見積"),
            thread("t2", "A案件 納品"),
        ])
        triage.set_thread_status(self.config, "t1", "done")
        triage.decorate(view, triage.load(self.config))
        self.assertTrue(view["threads"][0]["hidden"])
        self.assertTrue(view["threads"][0]["thread_done"])
        self.assertFalse(view["threads"][1]["hidden"])
        self.assertEqual(view["counts"]["threads"], 1)
        self.assertEqual(view["hidden"]["threads"][0]["thread_id"], "t1")
        self.assertEqual(view["hidden"]["threads"][0]["status"], "done")
        self.assertEqual(view["actions"][0]["thread_id"], "t2")

        filtered = filter_view(view, 7)
        self.assertEqual([t["id"] for t in filtered["threads"]], ["t2"])
        self.assertEqual(filtered["hidden"]["threads"][0]["thread_id"], "t1")

        triage.set_thread_status(self.config, "t1", "active")
        triage.decorate(view, triage.load(self.config))
        self.assertEqual(view["counts"]["threads"], 2)
        self.assertEqual(view["hidden"]["count"], 0)

    def test_legacy_json_is_migrated_to_sqlite(self):
        legacy = {
            "version": 2,
            "cases": {"case-hash": {"status": "done", "reason": "legacy", "updated_at": "2026-11-01T00:00:00+09:00"}},
            "threads": {"t1": {"status": "done", "reason": "legacy", "updated_at": "2026-11-01T00:00:00+09:00"}},
        }
        (Path(self.tmp.name) / "triage.json").write_text(json.dumps(legacy), encoding="utf-8")
        state = triage.load(self.config)
        self.assertEqual(state["cases"]["case-hash"]["status"], "done")
        self.assertEqual(state["threads"]["t1"]["status"], "done")
        self.assertTrue((Path(self.tmp.name) / "triage.sqlite3").exists())
        self.assertFalse((Path(self.tmp.name) / "triage.json").exists())
        self.assertTrue((Path(self.tmp.name) / "triage.json.migrated").exists())

    def test_bulk_thread_statuses_and_restore(self):
        state = triage.set_thread_statuses(self.config, ["t1", "t2", "t1"], "done")
        self.assertEqual(state["threads"]["t1"]["status"], "done")
        self.assertEqual(state["threads"]["t2"]["status"], "done")
        self.assertEqual(len(state["threads"]), 2)
        state = triage.restore_thread_statuses(self.config, {
            "t1": {"status": "active", "reason": ""},
            "t2": {"status": "done", "reason": "keep"},
        })
        self.assertNotIn("t1", state["threads"])
        self.assertEqual(state["threads"]["t2"]["reason"], "keep")

    def test_thread_done_survives_clear_statuses(self):
        view = view_of([thread("t1", "A案件 見積")])
        triage.set_thread_status(self.config, "t1", "done")
        state = triage.clear_statuses(self.config)
        self.assertEqual(state["threads"], {})
        triage.decorate(view, triage.load(self.config))
        self.assertFalse(view["threads"][0]["hidden"])

    def test_spam_candidate_is_marked_not_hidden(self):
        view = view_of([thread("t1", "社内の案内", category="read", reason="自動配信・広告。返信は不要。")])
        triage.decorate(view, triage.empty())
        self.assertTrue(view["cases"][0]["spam_candidate"])
        self.assertFalse(view["threads"][0]["hidden"])
        self.assertTrue(view["threads"][0]["spam_candidate"])

    def test_spam_case_learns_external_sender_and_restore_clears_it(self):
        view = view_of([
            thread("t1", "A案件 見積", sender_email="spammer@example.invalid"),
        ])
        triage.set_status(
            self.config, "name:A案件", "spam", threads=view["threads"]
        )
        triage.decorate(view, triage.load(self.config))
        self.assertTrue(view["threads"][0]["hidden"])
        self.assertTrue(view["threads"][0]["hidden_by_rule"])
        self.assertEqual(view["hidden"]["new_spam"], 1)
        raw = (Path(self.tmp.name) / "triage.sqlite3").read_bytes()
        self.assertNotIn("spammer@example.invalid".encode("utf-8"), raw)

        triage.set_status(
            self.config, "name:A案件", "active", threads=view["threads"]
        )
        triage.decorate(view, triage.load(self.config))
        self.assertFalse(view["threads"][0]["hidden"])
        self.assertEqual(view["hidden"]["count"], 0)
        self.assertEqual(triage.load(self.config)["senders"], {})

    def test_sender_spam_hides_even_when_another_case_is_active(self):
        view = view_of([
            thread("t1", "【A案件】【B案件】 共通の確認", sender_email="spam@example.invalid"),
            thread("t2", "B案件 続き", sender_email="person@example.invalid"),
        ])
        triage.set_sender_rule(self.config, "spam@example.invalid", "spam")
        triage.decorate(view, triage.load(self.config))
        first = view["threads"][0]
        self.assertTrue(first["hidden"])
        self.assertTrue(first["hidden_by_rule"])
        self.assertEqual(view["counts"]["threads"], 1)
        self.assertEqual(view["hidden"]["count"], 1)
        self.assertEqual(view["hidden"]["cases"][0]["status"], "spam")
        self.assertTrue(view["hidden"]["cases"][0]["rule_hidden"])
        filtered = filter_view(view, 7)
        self.assertEqual([t["id"] for t in filtered["threads"]], ["t2"])
        self.assertEqual(filtered["hidden"]["count"], 1)

        # 案件を戻すと、その案件で学習した送信者ルールも消える。
        triage.set_status(
            self.config, view["hidden"]["cases"][0]["id"], "active",
            threads=view["threads"],
        )
        triage.decorate(view, triage.load(self.config))
        self.assertFalse(view["threads"][0]["hidden"])
        self.assertEqual(view["hidden"]["count"], 0)

    def test_spam_case_hides_mixed_thread_from_all_panels(self):
        view = view_of([thread("t1", "【A案件】【B案件】 共通の確認")])
        triage.set_status(self.config, "name:A案件", "spam")
        triage.decorate(view, triage.load(self.config))
        self.assertTrue(view["threads"][0]["hidden"])
        self.assertEqual(view["counts"]["threads"], 0)
        self.assertEqual(view["cases"], [])
        self.assertEqual(view["actions"], [])

    def test_apply_state_can_keep_ai_summary_after_build(self):
        view = view_of([thread("t1", "A案件 見積")])
        view["brief"] = {"status": "ok", "headline": "AIの今日", "bullets": []}
        view["weekly"] = {"status": "ok", "headline": "AIの今週", "bullets": []}
        triage.set_status(self.config, "name:A案件", "done")
        triage.apply_state(view, triage.load(self.config), reset_summaries=False)
        self.assertEqual(view["brief"]["headline"], "AIの今日")
        self.assertEqual(view["weekly"]["headline"], "AIの今週")
        self.assertTrue(view["threads"][0]["hidden"])

        triage.apply_state(view, triage.load(self.config), reset_summaries=True)
        self.assertEqual(view["brief"]["status"], "fallback")
        self.assertNotEqual(view["brief"]["headline"], "AIの今日")

    def test_hidden_threads_do_not_leak_into_visible_panels(self):
        view = view_of([
            thread("t1", "A案件 見積", sender_email="a@example.invalid"),
            thread("t2", "B案件 続き", sender_email="b@example.invalid"),
            thread("t3", "【A案件】【B案件】 共通", sender_email="c@example.invalid"),
        ])
        view["splits"] = [{"thread_id": "t1", "topics": []}, {"thread_id": "t2", "topics": []}]
        triage.set_status(self.config, "name:A案件", "spam")
        triage.decorate(view, triage.load(self.config))
        hidden = {t["id"] for t in view["threads"] if t.get("hidden")}
        self.assertTrue(hidden)
        for item in view["actions"]:
            self.assertNotIn(item["thread_id"], hidden)
        for item in view["splits"]:
            self.assertNotIn(item["thread_id"], hidden)
        for case in view["cases"]:
            self.assertFalse(set(case.get("thread_ids") or []) & hidden)
        self.assertEqual(view["counts"]["threads"], len(view["threads"]) - len(hidden))
        for days in (1, 7, 30):
            filtered = filter_view(view, days)
            ids = {t["id"] for t in filtered["threads"]}
            self.assertFalse(ids & hidden)
            self.assertFalse(any(a["thread_id"] in hidden for a in filtered["actions"]))
            self.assertFalse(any(s["thread_id"] in hidden for s in filtered["splits"]))
            for case in filtered["cases"]:
                self.assertFalse(set(case.get("thread_ids") or []) & hidden)

    def test_spam_case_does_not_learn_internal_sender(self):
        view = view_of([
            thread("t1", "A案件 社内確認", counterpart="internal", sender_email="team@example.invalid"),
        ])
        triage.set_status(
            self.config, "name:A案件", "spam", threads=view["threads"]
        )
        self.assertEqual(triage.load(self.config)["senders"], {})

    def test_partner_sender_rule_overrides_and_clears(self):
        view = view_of([
            thread("t1", "見積の確認", sender_email="partner@example.invalid"),
        ])
        triage.set_sender_rule(self.config, "partner@example.invalid", "partner")
        triage.decorate(view, triage.load(self.config))
        self.assertEqual(view["threads"][0]["counterpart"], "partner")
        self.assertEqual(view["threads"][0]["counterpart_rule"], "partner")
        self.assertEqual(view["threads"][0]["counterpart_base"], "customer")

        triage.set_sender_rule(self.config, "partner@example.invalid", "clear")
        triage.decorate(view, triage.load(self.config))
        self.assertEqual(view["threads"][0]["counterpart"], "customer")
        self.assertIsNone(view["threads"][0]["counterpart_rule"])

    def test_actions_are_deterministic_and_have_three(self):
        view = view_of([
            thread("t1", "A案件", due="2026-11-14"),
            thread("t2", "B案件", due="2026-11-16", elapsed_days=0),
            thread("t3", "C案件", due="2026-11-20", elapsed_days=0),
        ])
        triage.decorate(view, triage.empty())
        first = [a["thread_id"] for a in view["actions"]]
        triage.decorate(view, triage.empty())
        self.assertEqual(first, [a["thread_id"] for a in view["actions"]])
        self.assertEqual(len(view["actions"]), 3)
        self.assertEqual(view["actions"][0]["thread_id"], "t1")

    def test_ai_estimated_due_changes_action_order_and_is_labelled(self):
        view = view_of([
            thread("t1", "A案件", due="2026-11-10", due_source="ai", due_basis="11月10日まで"),
            thread("t2", "B案件", due="2026-11-20", elapsed_days=0),
            thread("t3", "C案件", due=None, elapsed_days=0),
        ])
        triage.decorate(view, triage.empty())
        self.assertEqual(view["actions"][0]["thread_id"], "t1")
        self.assertEqual(view["actions"][0]["due_source"], "ai")
        self.assertIn("AI 推定", view["actions"][0]["reason"])
        self.assertEqual(view["actions"][0]["due"], "2026-11-10")

    def test_act_zero_gives_candidates(self):
        view = view_of([
            thread("t1", "A案件", category="read", due="2026-11-14"),
            thread("t2", "B案件", category="read", importance="high", due=None),
            thread("t3", "C案件", category="wait", elapsed_days=5, due=None),
        ])
        triage.decorate(view, triage.empty())
        self.assertEqual(len(view["actions"]), 3)
        self.assertTrue(view["actions"][0]["candidate"])
        self.assertEqual(view["report_lines"][0]["kind"], "done")

    def test_range_summaries_follow_days(self):
        old = thread("old", "古い案件", last_at="2026-10-20T09:00:00+09:00", due=None)
        recent = thread("recent", "A案件", due="2026-11-14")
        view = view_of([recent, old])
        triage.decorate(view, triage.empty())
        view["range_summaries"] = triage.range_summaries(view["threads"], view, [1, 3, 7, 14, 30])
        one = filter_view(view, 1)
        wide = filter_view(view, 30)
        self.assertEqual(one["scope"]["days"], 1)
        self.assertEqual(wide["scope"]["days"], 30)
        self.assertEqual(one["meta"]["display"]["summaries_days"], 1)
        self.assertEqual(wide["meta"]["display"]["summaries_days"], 30)
        self.assertLess(one["counts"]["threads"], wide["counts"]["threads"])
        for panel in (one["brief"], one["weekly"]):
            self.assertEqual(panel["status"], "fallback")
            self.assertIsNone(panel["notice"])
            self.assertEqual(panel["unknowns"], [])


class ThreadEffortTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_manual_model_uses_configured_minutes(self):
        state = triage.set_thread_effort(self.config, "mail:thread:001", model_id="consult")
        record = triage.effort_override(state, "mail:thread:001")
        self.assertEqual(record["model_id"], "consult")
        self.assertEqual(record["minutes"], 60)
        self.assertNotIn("subject", record)

    def test_manual_minutes_clears_model(self):
        state = triage.set_thread_effort(self.config, "mail:thread:001", minutes=45)
        record = triage.effort_override(state, "mail:thread:001")
        self.assertIsNone(record["model_id"])
        self.assertEqual(record["minutes"], 45)

    def test_out_of_range_minutes_are_rejected(self):
        with self.assertRaises(ValueError):
            triage.set_thread_effort(self.config, "mail:thread:001", minutes=4)
        with self.assertRaises(ValueError):
            triage.set_thread_effort(self.config, "mail:thread:001", minutes=481)

    def test_reset_removes_only_that_override(self):
        triage.set_thread_effort(self.config, "mail:thread:001", minutes=45)
        triage.set_thread_effort(self.config, "mail:thread:002", minutes=60)
        state = triage.set_thread_effort(self.config, "mail:thread:001", reset=True)
        self.assertIsNone(triage.effort_override(state, "mail:thread:001"))
        self.assertIsNotNone(triage.effort_override(state, "mail:thread:002"))

    def test_apply_effort_sets_manual_source_without_changing_other_threads(self):
        triage.set_thread_effort(self.config, "mail:thread:001", minutes=45)
        state = triage.load(self.config)
        view = view_of([
            thread("mail:thread:001", "A案件", effort_minutes=15, effort_model="reply",
                   effort_model_label="返信だけ", effort_source="model"),
            thread("mail:thread:002", "B案件", effort_minutes=15, effort_model="reply",
                   effort_model_label="返信だけ", effort_source="model"),
        ])
        triage.apply_effort(view, state, self.config)
        first, second = view["threads"]
        self.assertEqual(first["effort_minutes"], 45)
        self.assertIsNone(first["effort_model"])
        self.assertIsNone(first["effort_model_label"])
        self.assertEqual(first["effort_source"], "manual")
        self.assertEqual(second["effort_source"], "model")
        self.assertEqual(second["effort_minutes"], 15)

    def test_merge_thread_records_alias_and_conflict_resets_status(self):
        triage.set_thread_status(self.config, "t1", "done")
        triage.set_thread_status(self.config, "t2", "spam")
        state, conflict = triage.merge_thread_records(
            self.config, ["t2"], "t1", ["mail:aaa", "mail:bbb"]
        )
        self.assertTrue(conflict)
        self.assertEqual(triage.resolve_thread_id(state, "t2"), "t1")
        self.assertEqual(triage.thread_status_of(state, "t2"), "active")
        self.assertEqual(triage.message_thread_map(state)["mail:aaa"], "t1")
        self.assertEqual(triage.message_thread_map(state)["mail:bbb"], "t1")

    def test_merge_thread_records_keeps_same_status(self):
        triage.set_thread_status(self.config, "t1", "done")
        triage.set_thread_status(self.config, "t2", "done")
        state, conflict = triage.merge_thread_records(
            self.config, ["t2"], "t1", []
        )
        self.assertFalse(conflict)
        self.assertEqual(triage.thread_status_of(state, "t1"), "done")
        self.assertEqual(triage.thread_status_of(state, "t2"), "done")

    def test_message_threads_survive_reload(self):
        triage.set_message_threads(self.config, {"mail:aaa": "mail:thread:split"})
        state = triage.load(self.config)
        self.assertEqual(triage.message_thread_map(state)["mail:aaa"], "mail:thread:split")
        triage.clear_message_threads(self.config, ["mail:aaa"])
        self.assertEqual(triage.message_thread_map(triage.load(self.config)), {})

    def test_apply_effort_uses_stored_minutes_when_model_is_gone(self):
        triage.set_thread_effort(self.config, "mail:thread:001", model_id="consult")
        state = triage.load(self.config)
        state["effort"]["mail:thread:001"]["model_id"] = "removed"
        view = view_of([thread("mail:thread:001", "A案件", effort_minutes=15)])
        triage.apply_effort(view, state, self.config)
        self.assertEqual(view["threads"][0]["effort_minutes"], 60)
        self.assertIsNone(view["threads"][0]["effort_model"])
        self.assertEqual(view["threads"][0]["effort_source"], "manual")


class HiddenThreadNewInboundTest(unittest.TestCase):
    """非表示にした後に新着が来たスレッドの扱いを固定する。"""

    def _state(self, status: str) -> dict:
        return {
            "threads": {
                "mail:thread:hidden": {
                    "status": status,
                    "updated_at": "2026-12-07T08:18:22+09:00",
                }
            }
        }

    def test_done_thread_with_new_inbound_returns_to_the_board(self):
        item = thread(
            "mail:thread:hidden",
            "匿名の依頼",
            latest_received_at="2026-12-09T15:50:28+09:00",
        )
        triage._mark_threads([item], {}, self._state("done"))
        self.assertFalse(item["hidden"])
        self.assertTrue(item["new_inbound_after_hidden"])
        self.assertEqual(item["returned_from_hidden"], "new_inbound")

    def test_done_thread_without_new_inbound_stays_hidden(self):
        item = thread(
            "mail:thread:hidden",
            "匿名の依頼",
            latest_received_at="2026-12-07T08:00:00+09:00",
        )
        triage._mark_threads([item], {}, self._state("done"))
        self.assertTrue(item["hidden"])
        self.assertFalse(item["new_inbound_after_hidden"])
        self.assertNotIn("returned_from_hidden", item)

    def test_spam_thread_with_new_inbound_stays_hidden_but_marks_new(self):
        item = thread(
            "mail:thread:hidden",
            "匿名の依頼",
            latest_received_at="2026-12-09T15:50:28+09:00",
        )
        triage._mark_threads([item], {}, self._state("spam"))
        self.assertTrue(item["hidden"])
        self.assertTrue(item["new_inbound_after_hidden"])
        self.assertNotIn("returned_from_hidden", item)


if __name__ == "__main__":
    unittest.main()
