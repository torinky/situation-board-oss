"""横断検索の読み取り範囲と差分更新の回数を固定する。"""
from contextlib import nullcontext
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from situation_board import search, server, ticket_feed


def project(pid, count):
    return {"status": "ok", "as_of": "2026-12-01T09:00:00Z",
            "project": {"id": pid, "name": f"team{pid}"},
            "items": [{"title": f"delivery {pid} {n}", "key": f"key-{pid}-{n}", "project": f"team{pid}",
                       "id": pid*100+n, "closed": False, "role": "mine", "path": f"team{pid}", "ref": "GITLAB-" + str(n),
                       "project_id": pid, "number": n, "stamp": 1700000000, "state": "opened",
                       "attachments": ["manual.pdf"], "notes": ["evidence"], "owner": "本人"}
                      for n in range(1, count+1)]}


def source(size):
    feed = ticket_feed.TicketFeed()
    feed.service = "gitlab"
    feed.connection = "connection"
    feed.options = {"project_ids": list(range(1, size+1)), "scope": "related", "base_url": "https://tickets.test"}
    for pid in feed.options["project_ids"]:
        feed._publish(pid, project(pid, 80 // size))
    return feed


class IssueIndexTest(unittest.TestCase):
    def build(self, size):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        cfg = {"app": {"data_dir": root.name}}
        data = {"threads": [{"id": "m1", "subject": "delivery"}, {"id": "m2", "subject": "delivery", "hidden": True}],
                "schedule": {"today": {"events": [{"id": "e1", "subject": "delivery", "start_at": "2026-12-19"}]}}}
        (Path(root.name) / "view.json").write_text(json.dumps(data))
        return SimpleNamespace(config=cfg, view=data, ticket_feed=source(size))

    def test_search_only_catalog_does_not_change_job_revision_or_duplicate_personal_hits(self):
        state = self.build(2)
        feed, index = state.ticket_feed, server._SearchSource()
        before = feed.revision
        def catalog(proj, guard):
            guard()
            pid = proj["id"]
            job = feed.results[pid]["items"][0]
            extra = dict(job, key="other-" + str(pid), title="closed-project", number=987,
                         ref="GITLAB-987", role="done", closed=True, notes=[], attachments=[])
            return {job["key"]:dict(job, notes=[], attachments=[]), extra["key"]:extra}
        source = SimpleNamespace(options=feed.options, catalog=catalog)
        feed._catalog(source, lambda:None)
        self.assertEqual(feed.revision, before)
        self.assertEqual(len(server.work._external(feed.snapshot())[1]), 80)
        index.prepare(state)
        self.assertEqual(search.search(state.config, "closed-project")["total"], 2)
        self.assertEqual(search.search(state.config, "manual.pdf")["total"], 80)
        self.assertEqual(index.issue_info["issue:other-2"]["url"], "https://tickets.test/team2/-/issues/987")
        feed._catalog(source, lambda:None)
        with patch.object(search, "sync_index", side_effect=AssertionError("unnecessary reindex")):
            index.prepare(state)
        feed._publish(2, ticket_feed.failed(2, "forbidden", feed.results[2]))
        index.prepare(state)
        self.assertEqual(search.search(state.config, "closed-project")["total"], 1)
        self.assertNotIn("issue:other-2", index.issue_info)

    def test_one_index_with_and_without_fts(self):
        for fallback in (False, True):
            disabled = patch.object(search, "_create_fts", return_value=None)
            with self.subTest(fallback=fallback), (disabled if fallback else nullcontext()):
                state = self.build(2)
                server._SearchSource().prepare(state)
                result = search.search(state.config, "delivery")
                self.assertEqual(result["total"], 83)
                for scopes, expected in [(["mail"], 1), (["issue"], 80), (["hidden", "schedule", "issue"], 82)]:
                    self.assertEqual(search.search(state.config, "delivery", scopes=scopes)["total"], expected)
                self.assertEqual(search.search(state.config, "manual.pdf")["total"], 80)
                self.assertEqual(search.search(state.config, "evidence")["total"], 80)
                if fallback:
                    self.assertEqual(result["mode"], "like")

    def test_unchanged_ten_times_then_one_update_and_failed_removal(self):
        for size in (2, 8):
            state = self.build(size)
            index, feed = server._SearchSource(), state.ticket_feed
            index.prepare(state)
            with self.subTest(size=size), patch.object(search, "_document_rows", wraps=search._document_rows) as scan, \
                    patch.object(search, "_upsert_document", wraps=search._upsert_document) as write, \
                    patch.object(server, "load_view", wraps=server.load_view) as read:
                before = feed.revision
                for tick in range(10):
                    for pid in feed.options["project_ids"]:
                        feed._publish(pid, dict(feed.results[pid], as_of=str(tick)))
                    index.prepare(state)
                self.assertEqual(feed.revision, before)
                scan.assert_not_called()
                write.assert_not_called()
                read.assert_not_called()
                changed = project(1, 80 // size)
                changed["items"][0]["title"] = "revised"
                feed._publish(1, changed)
                index.prepare(state)
                index.prepare(state)
                self.assertEqual(write.call_count, 1)
                read.assert_not_called()
                self.assertEqual(search.search(state.config, "revised")["total"], 1)
                feed._publish(1, ticket_feed.failed(1, "forbidden", changed))
                with patch.object(search, "sync_index", return_value={"state": "error"}), self.assertRaises(RuntimeError):
                    index.prepare(state)
                self.assertNotEqual(index.issues, feed.snapshot()["issue_revision"])
                index.prepare(state)
                self.assertEqual(search.search(state.config, "revised")["total"], 0)
                self.assertEqual(search.search(state.config, "delivery")["total"], 83 - 80 // size)
                self.assertEqual(write.call_count, 1)
