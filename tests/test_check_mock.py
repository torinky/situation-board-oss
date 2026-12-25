"""scripts/check_mock.py の検査を、匿名の小さな入力で確かめる。

unittest で書く。pytest でも実行できる。
実行: python3 -m unittest discover -s tests -p "test_check_mock.py" -v
"""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import check_mock as cm  # noqa: E402

MINIMAL = ROOT / "fixtures" / "mock" / "minimal.json"


def _minimal_text() -> str:
    return MINIMAL.read_text(encoding="utf-8")


def _minimal() -> dict:
    return json.loads(_minimal_text())


def _dump(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


class ExternalRefTest(unittest.TestCase):
    def test_svg_namespace_and_scheme_help_are_not_resource_requests(self):
        text = "document.createElementNS('http://www.w3.org/2000/svg', 'circle');"
        self.assertEqual(cm.check_external_refs(text + "\nhttp:// または https:// で始めてください。"), [])
        self.assertEqual(len(cm.check_external_refs(text + '<img src="http://www.w3.org/2000/svg">')), 1)

    def test_absolute_url_is_detected(self):
        vs = cm.check_external_refs('<a href="https://bad.example.com/x">link</a>\n')
        self.assertEqual(len(vs), 1)
        self.assertEqual(vs[0].kind, cm.KIND_EXTERNAL)
        self.assertEqual(vs[0].line, 1)

    def test_example_invalid_url_is_allowed(self):
        vs = cm.check_external_refs('<script src="https://ok.example.invalid/a.js"></script>\n')
        self.assertEqual(vs, [])

    def test_teams_join_url_is_allowed(self):
        text = '"url": "https://teams.microsoft.com/l/meetup-join/19%3ameeting_mock"\n'
        self.assertEqual(cm.check_external_refs(text), [])

    def test_other_teams_like_host_is_detected(self):
        vs = cm.check_external_refs("https://teams.example.com/l/meetup-join/x\n")
        self.assertEqual(len(vs), 1)
        self.assertEqual(vs[0].kind, cm.KIND_EXTERNAL)

    def test_protocol_relative_script_is_detected(self):
        vs = cm.check_external_refs('<script src="//bad.example.com/a.js"></script>\n')
        self.assertEqual(len(vs), 1)
        self.assertEqual(vs[0].kind, cm.KIND_EXTERNAL)

    def test_protocol_relative_example_invalid_is_allowed(self):
        vs = cm.check_external_refs('<link href="//ok.example.invalid/a.css">\n')
        self.assertEqual(vs, [])

    def test_css_url_protocol_relative_is_detected(self):
        vs = cm.check_external_refs(".x { background: url(//bad.example.com/i.png); }\n")
        self.assertEqual(len(vs), 1)

    def test_import_protocol_relative_is_detected_once(self):
        vs = cm.check_external_refs('@import url("//bad.example.com/x.css");\n')
        self.assertEqual(len(vs), 1)

    def test_local_import_is_ok(self):
        self.assertEqual(cm.check_external_refs('@import "./local.css";\n'), [])

    def test_line_number_is_reported(self):
        vs = cm.check_external_refs("a\nb\nhttp://bad.example.com/\n")
        self.assertEqual([v.line for v in vs], [3])

    def test_long_url_is_cut_to_40_chars(self):
        url = "https://bad.example.com/" + "p" * 100
        vs = cm.check_external_refs(url + "\n")
        self.assertEqual(len(vs), 1)
        self.assertLessEqual(len(vs[0].message), 40 + 20)

    def test_public_doc_constant_is_allowed(self):
        line = "  var APP_HOME_URL = 'https://github.com/torinky/situation-board-oss';\n"
        self.assertEqual(cm.check_external_refs(line), [])

    def test_public_doc_url_without_constant_is_detected(self):
        line = "'https://github.com/torinky/situation-board-oss';\n"
        self.assertEqual(len(cm.check_external_refs(line)), 1)

    def test_public_doc_url_as_script_is_detected(self):
        line = (
            '<script src="https://github.com/torinky/situation-board-oss/x.js">'
            "</script>\n"
        )
        self.assertEqual(len(cm.check_external_refs(line)), 1)


class EmailTest(unittest.TestCase):
    def test_email_with_other_domain_is_detected(self):
        vs = cm.check_emails("連絡先は user@bad.example.com です\n")
        self.assertEqual(len(vs), 1)
        self.assertEqual(vs[0].kind, cm.KIND_EMAIL)

    def test_email_on_example_invalid_is_allowed(self):
        self.assertEqual(cm.check_emails("連絡先は user@ok.example.invalid です\n"), [])

    def test_plain_text_without_email_is_ok(self):
        self.assertEqual(cm.check_emails("顧客A と 部下B\n"), [])


class TicketTest(unittest.TestCase):
    def test_number_outside_range_is_detected(self):
        vs = cm.check_tickets("REDMINE-12345\n")
        self.assertEqual(len(vs), 1)
        self.assertEqual(vs[0].kind, cm.KIND_TICKET)

    def test_number_just_below_range_is_detected(self):
        self.assertEqual(len(cm.check_tickets("REDMINE-10000\n")), 1)

    def test_number_just_above_range_is_detected(self):
        self.assertEqual(len(cm.check_tickets("REDMINE-10100\n")), 1)

    def test_range_edges_are_ok(self):
        self.assertEqual(cm.check_tickets("REDMINE-10001 と REDMINE-10099\n"), [])

    def test_huge_number_does_not_crash(self):
        vs = cm.check_tickets("REDMINE-" + "9" * 5000 + "\n")
        self.assertEqual(len(vs), 1)


class ForbiddenJsTest(unittest.TestCase):
    def test_fetch_is_detected(self):
        vs = cm.check_forbidden_js('fetch("/x");\n')
        self.assertEqual([v.kind for v in vs], [cm.KIND_FORBIDDEN])

    def test_innerhtml_is_detected(self):
        self.assertEqual(len(cm.check_forbidden_js('el.innerHTML = "";\n')), 1)

    def test_eval_is_detected(self):
        self.assertEqual(len(cm.check_forbidden_js('eval("1");\n')), 1)

    def test_safe_code_is_ok(self):
        self.assertEqual(cm.check_forbidden_js('el.textContent = "a";\nconst x = 1;\n'), [])

    def test_rule_applies_only_to_js_files(self):
        self.assertEqual(cm.check_text("mock/a.html", 'fetch("/x")\n'), [])
        self.assertEqual(len(cm.check_text("mock/a.js", 'fetch("/x")\n')), 1)


class FixtureShapeTest(unittest.TestCase):
    def test_minimal_fixture_passes(self):
        self.assertEqual(cm.check_fixture_shape(_minimal_text()), [])

    def test_missing_top_key_is_detected(self):
        d = _minimal()
        del d["meta"]
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "meta" in v.message for v in vs))

    def test_missing_period_end_is_detected(self):
        d = _minimal()
        del d["period"]["end"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_source_key_is_detected(self):
        d = _minimal()
        del d["sources"][0]["error_code"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_brief_key_is_detected(self):
        d = _minimal()
        del d["brief"]["notice"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_bullet_key_is_detected(self):
        d = _minimal()
        del d["brief"]["bullets"][0]["confidence"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_counts_key_is_detected(self):
        d = _minimal()
        del d["counts"]["unknown"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_thread_key_is_detected(self):
        d = _minimal()
        del d["threads"][1]["excerpt"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_split_and_topic_key_is_detected(self):
        d = _minimal()
        del d["splits"][0]["note"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))
        d = _minimal()
        del d["splits"][0]["topics"][0]["who_acts"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_missing_meta_key_is_detected(self):
        d = _minimal()
        del d["meta"]["coverage_note"]
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_thread_category_is_detected(self):
        d = _minimal()
        d["threads"][0]["category"] = "done"
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "category" in v.message for v in vs))

    def test_bad_effort_source_is_detected(self):
        d = _minimal()
        d["threads"][0]["effort_source"] = "human"
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "effort_source" in v.message for v in vs))

    def test_effort_models_shape_is_checked(self):
        d = _minimal()
        d["effort_models"] = [{"id": "reply", "label": "返信だけ", "minutes": 15}]
        d["default_effort_model"] = "reply"
        self.assertEqual(cm.check_fixture_shape(_dump(d)), [])
        d["effort_models"][0]["minutes"] = 0
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_counterpart_is_detected(self):
        d = _minimal()
        d["threads"][0]["counterpart"] = "boss"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_addressed_null_is_allowed_but_bad_value_is_not(self):
        d = _minimal()
        d["threads"][0]["addressed"] = None
        self.assertEqual(cm.check_fixture_shape(_dump(d)), [])
        d["threads"][0]["addressed"] = "bcc"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_bullet_kind_is_detected(self):
        d = _minimal()
        d["brief"]["bullets"][0]["kind"] = "other"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_confidence_is_detected(self):
        d = _minimal()
        d["brief"]["bullets"][1]["confidence"] = "very"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_source_status_is_detected(self):
        d = _minimal()
        d["sources"][0]["status"] = "ok"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_error_code_is_detected(self):
        d = _minimal()
        d["sources"][0]["error_code"] = "unknown_code"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_sources_order_is_checked(self):
        d = _minimal()
        d["sources"][1], d["sources"][2] = d["sources"][2], d["sources"][1]
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any("順序" in v.message for v in vs))

    def test_bad_brief_status_is_detected(self):
        d = _minimal()
        d["brief"]["status"] = "cached"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_topic_kind_and_who_acts_are_detected(self):
        d = _minimal()
        d["splits"][0]["topics"][0]["kind"] = "todo"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))
        d = _minimal()
        d["splits"][0]["topics"][0]["who_acts"] = "bob"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_bad_classify_mode_is_detected(self):
        d = _minimal()
        d["meta"]["classify_mode"] = "all"
        self.assertTrue(cm.check_fixture_shape(_dump(d)))

    def test_completion_candidate_fields_are_optional_but_checked(self):
        d = _minimal()
        thread = d["threads"][0]
        thread.update({
            "answered_by_reply": True,
            "answer_source": "rule",
            "answer_basis": "10時からです。",
            "closed_by_reply": False,
            "completion_source": None,
            "completion_basis": None,
        })
        self.assertEqual(cm.check_fixture_shape(_dump(d)), [])

        thread["answer_source"] = "human"
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "answer_source" in v.message for v in vs))

        thread["answer_source"] = "rule"
        thread["answer_basis"] = 10
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "answer_basis" in v.message for v in vs))

        thread["answer_basis"] = None
        thread["answered_by_reply"] = "yes"
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "answered_by_reply" in v.message for v in vs))

    def test_bad_completion_source_is_detected(self):
        d = _minimal()
        d["threads"][0]["completion_source"] = "rule+guess"
        vs = cm.check_fixture_shape(_dump(d))
        self.assertTrue(any(v.kind == cm.KIND_SHAPE and "completion_source" in v.message for v in vs))

    def test_invalid_json_is_reported_with_line(self):
        vs = cm.check_fixture_shape('{\n  "a": \n')
        self.assertEqual(len(vs), 1)
        self.assertEqual(vs[0].kind, cm.KIND_SHAPE)
        self.assertGreaterEqual(vs[0].line, 1)

    def test_non_object_top_level_is_detected(self):
        self.assertTrue(cm.check_fixture_shape("[]"))


class FixtureConsistencyTest(unittest.TestCase):
    def test_minimal_fixture_passes(self):
        self.assertEqual(cm.check_fixture_consistency(_minimal_text()), [])

    def test_counts_sum_mismatch_is_detected(self):
        d = _minimal()
        d["counts"]["act"] = 2
        vs = cm.check_fixture_consistency(_dump(d))
        self.assertTrue(vs)
        self.assertTrue(all(v.kind == cm.KIND_CONSISTENCY for v in vs))

    def test_counts_threads_mismatch_is_detected(self):
        d = _minimal()
        d["counts"]["threads"] = 4
        self.assertTrue(cm.check_fixture_consistency(_dump(d)))

    def test_bullet_thread_id_not_in_threads_is_detected(self):
        d = _minimal()
        d["brief"]["bullets"][0]["thread_id"] = "mail:thread:999"
        vs = cm.check_fixture_consistency(_dump(d))
        self.assertEqual(len(vs), 1)

    def test_bullet_thread_id_null_is_allowed(self):
        d = _minimal()
        d["brief"]["bullets"][0]["thread_id"] = None
        d["brief"]["bullets"][0]["evidence"] = None
        self.assertEqual(cm.check_fixture_consistency(_dump(d)), [])

    def test_bullet_evidence_not_in_excerpt_is_detected(self):
        d = _minimal()
        d["brief"]["bullets"][0]["evidence"] = "別の文です。"
        vs = cm.check_fixture_consistency(_dump(d))
        self.assertEqual(len(vs), 1)

    def test_thread_evidence_not_in_excerpt_is_detected(self):
        d = _minimal()
        d["threads"][0]["evidence"] = "別の文です。"
        vs = cm.check_fixture_consistency(_dump(d))
        self.assertEqual(len(vs), 1)

    def test_split_thread_id_not_in_threads_is_detected(self):
        d = _minimal()
        d["splits"][0]["thread_id"] = "mail:thread:999"
        vs = cm.check_fixture_consistency(_dump(d))
        self.assertEqual(len(vs), 1)

    def test_invalid_json_is_left_to_shape_check(self):
        self.assertEqual(cm.check_fixture_consistency("{"), [])


class MockCompletionCandidateTest(unittest.TestCase):
    def test_mock_js_shows_answer_and_completion_candidates(self):
        text = (ROOT / "mock" / "sb.js").read_text(encoding="utf-8")
        self.assertIn("'回答あり'", text)
        self.assertNotIn("回答あり（完了候補）", text)
        self.assertIn("完了候補", text)
        self.assertIn("aria-label", text)
        self.assertIn("is-answer-chip", text)
        self.assertIn("is-completion-chip", text)

    def test_normal_fixture_has_both_candidates(self):
        data = json.loads((ROOT / "fixtures" / "mock" / "normal.json").read_text(encoding="utf-8"))
        threads = data.get("threads", [])
        self.assertTrue(any(t.get("answered_by_reply") is True for t in threads))
        self.assertTrue(any(t.get("closed_by_reply") is True for t in threads))


class CheckTextAndMainTest(unittest.TestCase):
    def test_minimal_fixture_passes_all_checks(self):
        self.assertEqual(cm.check_text("fixtures/mock/minimal.json", _minimal_text()), [])

    def test_main_reports_violation_and_returns_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mock").mkdir()
            (root / "mock" / "bad.html").write_text(
                '<a href="https://bad.example.com/x">x</a>\n', encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cm.main(["--root", str(root)])
            self.assertEqual(code, 1)
            self.assertIn("mock/bad.html:1: 外部参照:", out.getvalue())

    def test_main_prints_ok_when_clean(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "mock").mkdir()
            (root / "mock" / "ok.css").write_text("body { color: black; }\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cm.main(["--root", str(root)])
            self.assertEqual(code, 0)
            self.assertEqual(out.getvalue().strip(), "OK")

    def test_main_skips_missing_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cm.main(["--root", tmp])
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
