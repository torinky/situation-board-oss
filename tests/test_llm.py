"""OpenAI 互換 API の呼び出しと、LLM を使った表示データの結合テスト。"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board import ai_fit, llm, llm_gate, llm_tasks, outlook_diag  # noqa: E402
from situation_board.build import build_view  # noqa: E402
from situation_board.config import load_config  # noqa: E402
from situation_board.llm import LLMCall, LLMClient, extract_json  # noqa: E402
from situation_board.classify import build_threads, completion_evidence  # noqa: E402
from situation_board.llm_tasks import (  # noqa: E402
    _apply_classification,
    _apply_split_action,
    _brief_result,
    _date_literal_in_text,
    _normalize_kind,
    _thread_payload,
    _valid_ai_due,
    apply_classification_cache,
    assist_split_chain,
    classification_context_fingerprint,
    classification_entry,
    classify_threads,
    daily_brief,
    judge_split_actions,
    load_classification_cache,
    split_suggestions,
    thread_signature,
    weekly_summary,
)
from situation_board.models import MailMessage, Thread  # noqa: E402

STATE = {"mode": "ok"}


class FakeLLMHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def _json(self, value, status=200, headers=None):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for key, header_value in (headers or {}).items():
            self.send_header(key, str(header_value))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        if self.path.endswith("/models"):
            self._json({"data": [{"id": "test-model"}]})
            return
        self._json({"error": "not_found"}, 404)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or "0")
        try:
            request = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json({"error": "bad_request"}, 400)
            return
        STATE["last_request"] = request
        STATE["post_calls"] = int(STATE.get("post_calls") or 0) + 1
        if STATE["mode"] == "unavailable":
            self._json({"error": {"message": "service unavailable"}}, 503)
            return
        if STATE["mode"] == "rate_limit_once":
            if int(STATE.get("rate_limit_calls") or 0) == 0:
                STATE["rate_limit_calls"] = 1
                self._json({"error": {"message": "rate limited"}}, 429, {"Retry-After": "2"})
                return
        if STATE["mode"] == "overflow":
            user = str((request.get("messages") or [{}, {}])[1].get("content") or "")
            limit = int(STATE.get("overflow_limit") or 12000)
            if len(user) > limit:
                STATE["overflow_calls"] = int(STATE.get("overflow_calls") or 0) + 1
                self._json({"error": {"message": "maximum context length exceeded"}}, 400)
                return
        if STATE["mode"] == "invalid":
            self._json({"choices": [{"message": {"content": "not-json"}}]})
            return
        system = str((request.get("messages") or [{}])[0].get("content") or "")
        if STATE["mode"] == "reasoning" or (
            STATE["mode"] == "split_retry" and "TASK: split_" in system and "/no_think" not in system
        ):
            self._json(
                {
                    "choices": [
                        {
                            "message": {"content": "", "reasoning_content": "考え中"},
                            "finish_reason": "length",
                        }
                    ]
                }
            )
            return
        if STATE["mode"] == "reasoning_continue":
            messages = request.get("messages") or []
            if len(messages) >= 4:
                self._json(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": '{"headline": "ok", "bullets": [], "unknowns": []}',
                                    "reasoning_content": "",
                                },
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 30, "completion_tokens": 5, "total_tokens": 35},
                    }
                )
            else:
                self._json(
                    {
                        "choices": [
                            {
                                "message": {"content": "", "reasoning_content": "考え中"},
                                "finish_reason": "length",
                            }
                        ],
                        "usage": {"prompt_tokens": 30, "completion_tokens": 20, "total_tokens": 50},
                    }
                )
            return
        if STATE["mode"] == "reasoning_retry":
            if request.get("chat_template_kwargs") or request.get("reasoning_effort") == "none":
                self._json(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": '{"headline": "retry ok", "bullets": [], "unknowns": []}'
                                },
                                "finish_reason": "stop",
                            }
                        ]
                    }
                )
            else:
                self._json(
                    {
                        "choices": [
                            {
                                "message": {"content": "", "reasoning_content": "考え中"},
                                "finish_reason": "length",
                            }
                        ]
                    }
                )
            return
        if STATE["mode"] == "length_once":
            count = STATE.get("length_calls", 0)
            STATE["length_calls"] = count + 1
            if count == 0:
                self._json(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": '{"headline": "x", "bullets": [{"kind": "decision", "text":'
                                },
                                "finish_reason": "length",
                            }
                        ]
                    }
                )
            else:
                self._json(
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": '{"headline": "ok", "bullets": [], "unknowns": []}'
                                },
                                "finish_reason": "stop",
                            }
                        ]
                    }
                )
            return
        user_raw = str((request.get("messages") or [{}, {}])[1].get("content") or "{}")
        try:
            payload = json.loads(user_raw)
        except json.JSONDecodeError:
            payload = {}
        if "TASK: classify" in system:
            STATE["classify_calls"] = int(STATE.get("classify_calls") or 0) + 1
            source = payload.get("threads") or []
            if STATE["mode"] == "classify_short":
                # 出力上限で切れたサーバを模す。件数だけ減らし、形は壊さない。
                source = source[: int(STATE.get("cut_items") or 1)]
            items = []
            for index, thread in enumerate(source):
                items.append(
                    {
                        "id": thread.get("id"),
                        "category": ["act", "wait", "read", "unknown"][index % 4],
                        "counterpart_type": "team",
                        "counterpart": "上長C",
                        "importance": "high" if index == 0 else "normal",
                        "due": None,
                        "tags": ["LLM"],
                        "confidence": 0.9,
                        "reason": "テスト分類",
                        "evidence": None,
                    }
                )
            data = {"threads": items}
        elif "TASK: daily" in system:
            threads = payload.get("threads") or []
            data = {
                "headline": "今日はテストの対応。",
                "overview": {
                    "activity": "テストの返信を送った。",
                    "report": "上長には返信済みを共有する。",
                    "insights": "返信待ちが残っている。",
                    "work": {
                        "done": None,
                        "received": "テストの依頼を受けた。",
                        "doing": None,
                        "blocked": None,
                    },
                },
                "activity": [
                    {
                        "text": "テストの返信を送った。",
                        "thread_id": threads[0].get("id") if threads else None,
                        "evidence": None,
                        "confidence": "high",
                    }
                ],
                "report": [
                    {
                        "text": "上長にはテストの返信済みを共有する。",
                        "thread_id": None,
                        "evidence": None,
                    }
                ],
                "insights": [
                    {
                        "text": "返信待ちが残っている。",
                        "thread_id": threads[0].get("id") if threads else None,
                        "evidence": None,
                    }
                ],
                "work": {
                    "done": [],
                    "received": [
                        {
                            "text": "テストの依頼を受けた。",
                            "thread_id": threads[0].get("id") if threads else None,
                            "evidence": None,
                        }
                    ],
                    "doing": [],
                    "blocked": [],
                },
                "bullets": [
                    {
                        "kind": "decision",
                        "text": "テストの返信をする。",
                        "thread_id": threads[0].get("id") if threads else None,
                        "evidence": None,
                    }
                ],
                "unknowns": [],
            }
        elif "TASK: weekly" in system:
            threads = payload.get("threads") or []
            data = {
                "headline": "今週はテストの傾向。",
                "activity": [
                    {
                        "text": "テストの連絡を今週送った。",
                        "thread_id": threads[0].get("id") if threads else None,
                        "evidence": None,
                    }
                ],
                "report": [
                    {
                        "text": "上長にはテストの停滞を共有する。",
                        "thread_id": None,
                        "evidence": None,
                    }
                ],
                "insights": [
                    {
                        "text": "停滞が1件ある。",
                        "thread_id": threads[0].get("id") if threads else None,
                        "evidence": None,
                    }
                ],
                "work": {
                    "done": [],
                    "received": [],
                    "doing": [],
                    "blocked": [
                        {
                            "text": "テストの返信待ちが続いている。",
                            "thread_id": threads[0].get("id") if threads else None,
                            "evidence": None,
                        }
                    ],
                },
                "bullets": [
                    {
                        "kind": "risk",
                        "text": "テストの停滞がある。",
                        "thread_id": threads[0].get("id") if threads else None,
                        "evidence": None,
                    }
                ],
                "unknowns": [],
            }
        elif "TASK: split_chain" in system and STATE["mode"] == "split_retry":
            data = {
                "chain_completed": False,
                "units": [
                    {"unit_id": unit["unit_id"], "state": "open", "evidence": unit["text"][:5]}
                    for unit in payload["units"]
                ],
            }
        elif "TASK: split_action" in system:
            STATE["split_action_calls"] = int(STATE.get("split_action_calls") or 0) + 1
            items = payload.get("items")
            if isinstance(items, list):
                STATE["last_split_action_count"] = len(items)
                if STATE["mode"] == "split_action_overflow":
                    limit = int(STATE.get("split_action_limit") or 2)
                    if len(items) > limit:
                        STATE["split_action_overflow_calls"] = int(
                            STATE.get("split_action_overflow_calls") or 0
                        ) + 1
                        self._json({"error": {"message": "maximum context length exceeded"}}, 400)
                        return
                results = []
                for item in items:
                    text = str(item.get("text") or "")
                    results.append(
                        {
                            "item_id": item.get("item_id"),
                            "action_needed": True,
                            "who_acts": "me",
                            "kind": "request",
                            "due_hint": None,
                            "reason": "返信が必要",
                            "confidence": 0.8,
                            "evidence": text[:10] or None,
                        }
                    )
                data = {"results": results}
            else:
                text = str(payload.get("text") or "")
                data = {
                    "action_needed": True,
                    "who_acts": "me",
                    "kind": "request",
                    "due_hint": None,
                    "reason": "返信が必要",
                    "confidence": 0.8,
                    "evidence": text[:10] or None,
                }
        elif "TASK: split" in system:
            threads = payload.get("threads") or []
            first = threads[0] if threads else {}
            excerpt = str(first.get("excerpt") or "")
            topics = []
            if len(excerpt) >= 20:
                topics = [
                    {
                        "title": "テスト話題1",
                        "excerpt": excerpt[:20],
                        "kind": "request",
                        "who_acts": "me",
                        "due_hint": None,
                        "ticket_candidates": [],
                        "confidence": 0.8,
                    },
                    {
                        "title": "テスト話題2",
                        "excerpt": excerpt[20:40] if len(excerpt) >= 40 else excerpt[:20],
                        "kind": "question",
                        "who_acts": "other",
                        "due_hint": None,
                        "ticket_candidates": [],
                        "confidence": 0.7,
                    },
                ]
            data = {"splits": [{"thread_id": first.get("id"), "topics": topics}] if len(topics) >= 2 else []}
        else:
            data = {}
        finish = "length" if STATE["mode"] == "classify_short" else "stop"
        self._json(
            {
                "choices": [
                    {
                        "message": {"content": json.dumps(data, ensure_ascii=False)},
                        "finish_reason": finish,
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            }
        )


class FakeSplitChainClient:
    """ネットワークを使わない split_chain 用の偽クライアント。"""

    def __init__(self, data: dict[str, Any] | None = None, *, ok: bool = True, error: str | None = None):
        self.data = data or {}
        self.ok = ok
        self.error = error
        self.payloads: list[tuple[str, dict[str, Any]]] = []
        self.fallbacks: list[str] = []

    def enabled(self) -> bool:
        return True

    def chat_json(self, task: str, payload: dict[str, Any], *, max_tokens: int = 1200) -> LLMCall:
        self.payloads.append((task, json.loads(json.dumps(payload, ensure_ascii=False))))
        return LLMCall(self.ok, data=self.data if self.ok else None, error=self.error)

    def fallback(self, reason: str) -> None:
        self.fallbacks.append(reason)


class LLMTest(unittest.TestCase):
    def test_direct_api_key_takes_precedence_over_env(self):
        import os
        from unittest import mock
        config = {"ai": {"api_key": "direct", "api_key_env": "SB_TEST_KEY"}}
        with mock.patch.dict(os.environ, {"SB_TEST_KEY": "env"}):
            self.assertEqual(llm._api_key(config), "direct")
        config["ai"]["api_key"] = ""
        with mock.patch.dict(os.environ, {"SB_TEST_KEY": "env"}):
            self.assertEqual(llm._api_key(config), "env")

    def test_client_setup_env_is_a_fallback(self):
        import os
        from unittest import mock
        config = {"ai": {"base_url": "", "model": "", "api_key": "", "api_key_env": ""}}
        env = {
            "LAN_LLM_BASE_URL": "http://llm.internal/v1",
            "LAN_LLM_MODEL": "internal-model",
            "LAN_LLM_API_KEY": "vllm_test",
        }
        with mock.patch.dict(os.environ, env, clear=False):
            self.assertEqual(llm._base_url(config), "http://llm.internal/v1")
            self.assertEqual(llm._model(config), "internal-model")
            self.assertEqual(llm._api_key(config), "vllm_test")

    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), FakeLLMHandler)
        cls.httpd.daemon_threads = True
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        llm_gate.reset()
        STATE["mode"] = "ok"
        STATE["last_request"] = None
        STATE["length_calls"] = 0
        STATE["overflow_calls"] = 0
        STATE["classify_calls"] = 0
        STATE["cut_items"] = 0
        STATE["post_calls"] = 0
        STATE["rate_limit_calls"] = 0
        STATE["split_action_calls"] = 0
        STATE["split_action_overflow_calls"] = 0
        STATE["last_split_action_count"] = 0
        self.config = load_config(ROOT / "config" / "config.example.json", root=ROOT)
        self.config["app"]["data_dir"] = self.tmp.name
        self.config["logging"]["dir"] = str(Path(self.tmp.name) / "logs")
        self.config["sources"]["outlook"]["mode"] = "dummy"
        self.config["ai"].update(
            {
                "enabled": True,
                "base_url": self.base,
                "model": "test-model",
                "api_key_env": "",
                "cache_days": 0,
                "timeout_seconds": 5,
                "send_subject": True,
                "send_excerpt": True,
            }
        )

    def tearDown(self):
        llm_gate.reset()
        self.tmp.cleanup()

    def test_embed_check_uses_configured_model(self):
        from situation_board import ai as ai_module

        self.config["ai"]["embed_model"] = "ruri-v3-310m"
        status = ai_module.check(self.config)
        self.assertEqual(status.status, "go")
        self.assertEqual(status.embed_model, "ruri-v3-310m")
        self.assertIsNone(status.embed_error)

    def test_embed_check_falls_back_when_models_hide_embeddings(self):
        from situation_board import ai as ai_module

        self.config["ai"]["embed_model"] = ""
        candidates = ai_module._embed_candidates({"embed_model": ""}, ["test-model"])
        self.assertEqual(candidates, ["ruri-v3-310m"])

    def test_extract_json_handles_fence_and_text(self):
        self.assertEqual(extract_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(extract_json('前置き {"a": [1, 2]} 後置き'), {"a": [1, 2]})

    def test_extract_json_prefers_expected_keys_and_repairs_truncation(self):
        text = '考え中 {"example": true} のあと {"threads": [{"id": "t1"}]}'
        self.assertEqual(extract_json(text, {"threads"}), {"threads": [{"id": "t1"}]})
        self.assertEqual(extract_json('{"threads": [{"id": "t1"', {"threads"})["threads"][0]["id"], "t1")

    def test_extract_json_does_not_accept_fragment_without_expected_key(self):
        # 切れた断片を「解析できた」とみなすと、中身のない分類が成功扱いになる。
        with self.assertRaises(ValueError):
            extract_json('{"id": "t1", "category": "act"}', {"threads"})
        with self.assertRaises(ValueError):
            extract_json("前置きだけ", {"threads"})
        self.assertEqual(
            extract_json('{"result": {"threads": [{"id": "t1"}]}}', {"threads"}),
            {"result": {"threads": [{"id": "t1"}]}},
        )

    def test_classify_packs_by_context_budget(self):
        self.config["ai"].update(
            {
                "context_window": 4000,
                "context_margin_tokens": 300,
                "max_tokens_classify": 800,
            }
        )
        threads = [Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 10) for i in range(8)]
        client = LLMClient(self.config)
        result = classify_threads(client, threads, self.config, as_of="2026-11-20")
        self.assertEqual(result["applied"], 8)
        self.assertGreater(STATE["classify_calls"], 1)
        self.assertLess(STATE["classify_calls"], 9)
        for index in range(min(3, STATE["classify_calls"])):
            self.assertGreater(int(STATE["last_request"].get("max_tokens") or 0), 0)
        hint = ai_fit.classify_hint(self.config, client.prompt_version("classify"))
        self.assertGreaterEqual(hint["items_ok"], 1)
        self.assertGreater(hint["in_per_item"], 0)
        self.assertGreater(hint["out_per_item"], 0)

    def test_classify_sends_every_thread_in_few_calls_when_context_is_large(self):
        self.config["ai"].update(
            {
                "context_window": 16384,
                "context_margin_tokens": 512,
                "max_tokens_classify": 2400,
            }
        )
        threads = [Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 10) for i in range(10)]
        client = LLMClient(self.config)
        result = classify_threads(client, threads, self.config, as_of="2026-11-20")
        self.assertEqual(result["applied"], 10)
        self.assertEqual(STATE["classify_calls"], 1)
        self.assertGreaterEqual(int(STATE["last_request"]["max_tokens"]), 400)

    def test_classify_recovers_when_server_cuts_the_output(self):
        self.config["ai"].update(
            {
                "context_window": 16384,
                "context_margin_tokens": 512,
                "max_tokens_classify": 2400,
            }
        )
        STATE["mode"] = "classify_short"
        STATE["cut_items"] = 2
        threads = [Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 10) for i in range(6)]
        client = LLMClient(self.config)
        result = classify_threads(client, threads, self.config, as_of="2026-11-20")
        # 切れた分だけ半分に分けて拾い直し、全件を適用する。
        self.assertEqual(result["applied"], 6)
        self.assertNotIn("error", result)
        self.assertGreaterEqual(STATE["classify_calls"], 3)

    def test_context_window_clamps_output_tokens(self):
        self.config["ai"].update(
            {"context_window": 3000, "context_margin_tokens": 300}
        )
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=5000)
        self.assertTrue(call.ok, call.error)
        sent = STATE["last_request"]["max_tokens"]
        self.assertGreater(sent, 0)
        self.assertLess(sent, 5000)
        self.assertEqual(client.stats()["context_window"], 3000)

    def test_chat_template_kwargs_are_sent(self):
        self.config["ai"]["chat_template_kwargs"] = {"enable_thinking": False}
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertEqual(STATE["last_request"]["chat_template_kwargs"], {"enable_thinking": False})

    def test_reasoning_only_is_reported(self):
        STATE["mode"] = "reasoning"
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertFalse(call.ok)
        self.assertEqual(call.error, "reasoning_only")
        self.assertIn("reasoning_only", client.stats()["fallback_reasons"])

    def test_reasoning_continuation_returns_final_json(self):
        STATE["mode"] = "reasoning_continue"
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertEqual(call.data["headline"], "ok")
        self.assertEqual(client.stats()["continuations"], 1)
        self.assertGreaterEqual(len(STATE["last_request"]["messages"]), 4)
        self.assertGreaterEqual(STATE["last_request"]["max_tokens"], 512)

    def test_reasoning_only_retries_with_thinking_off(self):
        STATE["mode"] = "reasoning_retry"
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertEqual(call.data["headline"], "retry ok")
        self.assertEqual(client.stats()["calls"], 2)
        self.assertNotIn("reasoning_only", client.stats()["fallback_reasons"])
        self.assertIn("/no_think", STATE["last_request"]["messages"][0]["content"])

    def test_length_retries_once_with_larger_budget(self):
        STATE["mode"] = "length_once"
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertEqual(call.data["headline"], "ok")
        self.assertEqual(client.stats()["calls"], 2)
        tasks = client.stats()["tasks"]
        self.assertEqual(tasks["daily"]["logical_calls"], 1)
        self.assertEqual(tasks["daily"]["attempts"], 2)
        self.assertEqual(tasks["daily"]["success"], 1)
        self.assertEqual(tasks["daily"]["truncated_retries"], 1)

    def test_client_calls_chat_and_parses_json(self):
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {"threads": 1}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertEqual(call.data["headline"], "今日はテストの対応。")
        self.assertEqual(client.stats()["success"], 1)
        self.assertEqual(client.stats()["tokens"]["total_tokens"], 15)
        tasks = client.stats()["tasks"]
        self.assertEqual(tasks["daily"]["logical_calls"], 1)
        self.assertEqual(tasks["daily"]["attempts"], 1)
        self.assertEqual(tasks["daily"]["success"], 1)
        self.assertEqual(tasks["daily"]["failure"], 0)

    def test_weekly_kind_aliases_are_accepted(self):
        weekly = {"risk", "waiting", "change", "done"}
        self.assertEqual(_normalize_kind("completed", weekly), "done")
        self.assertEqual(_normalize_kind("wait", weekly), "waiting")
        self.assertEqual(_normalize_kind("action", weekly), "risk")
        self.assertEqual(_normalize_kind("decision", weekly), "change")
        self.assertEqual(_normalize_kind("unknown-kind", weekly), "")

    def test_build_skip_ai_keeps_rule_view(self):
        view = build_view(self.config, force_dummy=True, skip_ai=True)
        self.assertEqual(view["meta"]["classify_mode"], "rule")
        self.assertEqual(view["meta"]["metrics"]["ai"]["calls"], 0)
        self.assertEqual(view["brief"]["status"], "fallback")
        self.assertEqual(view["weekly"]["status"], "fallback")
        self.assertIn("起動時はルール", view["meta"]["coverage_note"])

    def test_settings_save_reuses_cache_and_rule_counterpart_wins(self):
        cache = {}
        build_view(self.config, force_dummy=True, ai_cache=cache)
        self.assertTrue(cache)
        # キャッシュの相手より、送信者ルールの分類を優先する。
        for entry in cache.values():
            if isinstance(entry, dict):
                entry["counterpart"] = "team"
        second = build_view(
            self.config,
            force_dummy=True,
            skip_ai=True,
            preserve_summaries=True,
            ai_cache=cache,
        )
        self.assertEqual(second["meta"]["metrics"]["ai"]["calls"], 0)
        after_by_id = {thread["id"]: thread for thread in second["threads"]}
        counterparts = []
        for thread_id in cache:
            after = after_by_id[thread_id]
            # キャッシュは戻っているが、ルール分類が決まる相手はルールを優先する。
            self.assertEqual(after["decided_by"], "llm")
            counterparts.append(after["counterpart"])
        self.assertTrue(any(value != "team" for value in counterparts))

    def test_build_uses_llm_for_classification_and_summaries(self):
        view = build_view(self.config, force_dummy=True)
        self.assertEqual(view["meta"]["classify_mode"], "llm")
        self.assertEqual(view["meta"]["model"], "test-model")
        self.assertEqual(view["sources"][1]["status"], "go")
        self.assertEqual(view["brief"]["status"], "ok")
        self.assertEqual(view["weekly"]["status"], "ok")
        self.assertTrue(view["splits"])
        ai = view["meta"]["metrics"]["ai"]
        self.assertGreaterEqual(ai["calls"], 3)
        self.assertGreaterEqual(ai["success"], 3)
        self.assertGreater(ai["classified"], 0)
        self.assertIsNotNone(ai["agreement_rate"])
        self.assertTrue(view["brief"]["activity"])
        self.assertTrue(view["brief"]["report"])
        self.assertTrue(view["brief"]["insights"])
        self.assertEqual(view["brief"]["overview"]["activity"], "テストの返信を送った。")
        self.assertIn(view["brief"]["activity"][0]["importance"], {"high", "mid", "low"})
        self.assertTrue(view["weekly"]["work"]["blocked"])
        self.assertGreaterEqual(view["meta"]["digest_days"], 1)

    def test_thread_payload_exposes_my_activity(self):
        sent = MailMessage(
            id="m1",
            subject="件名",
            sender_name="自分",
            sender_email="me@example.invalid",
            sent_at="2026-11-11T09:00:00+09:00",
            body="回答を送りました。",
            folder="sent",
            is_from_me=True,
        )
        received = MailMessage(
            id="m2",
            subject="件名",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            received_at="2026-11-11T09:30:00+09:00",
            body="確認しました。",
            folder="inbox",
        )
        thread = Thread(id="t1", subject="件名", messages=[sent, received], excerpt="回答を送りました。確認しました。")
        payload = _thread_payload(thread, with_subject=True, with_excerpt=True)
        self.assertEqual(payload["my_sent_count"], 1)
        self.assertEqual(payload["their_message_count"], 1)
        self.assertEqual(payload["my_recent_sent"][0]["excerpt"], "回答を送りました。")
        self.assertEqual(payload["my_recent_sent"][0]["at"], "2026-11-11T09:00:00+09:00")
        self.assertEqual(payload["latest_received"]["excerpt"], "確認しました。")
        self.assertEqual(payload["latest_received"]["at"], "2026-11-11T09:30:00+09:00")
        self.assertEqual(payload["latest_outbound"]["excerpt"], "回答を送りました。")
        self.assertEqual(payload["latest_outbound"]["at"], "2026-11-11T09:00:00+09:00")
        self.assertFalse(payload["latest_outbound"]["closed"])
        self.assertIsNone(payload["latest_outbound"]["intent"])
        self.assertEqual(
            payload["open_items"],
            {
                "owner": "none",
                "inbound_requests": 0,
                "outbound_promises": 0,
                "outbound_requests": 0,
            },
        )
        self.assertIn("due_hint", payload)
        self.assertFalse(payload["from_me"])
        self.assertIsNone(payload["notice"])

    def test_thread_payload_exposes_notice_role(self):
        received = MailMessage(
            id="m1",
            subject="件名",
            sender_name="Redmine",
            sender_email="redmine@example.invalid",
            received_at="2026-11-11T09:00:00+09:00",
            body="ご対応ください。",
            folder="inbox",
            notice_source="redmine",
            notice_role="other",
            notice_reason="watched",
        )
        thread = Thread(id="t1", subject="件名", messages=[received], excerpt="ご対応ください。")
        payload = _thread_payload(thread, with_subject=True, with_excerpt=True)
        self.assertEqual(
            payload["notice"],
            {"source": "redmine", "role": "other", "reason": "watched"},
        )

    def test_thread_payload_exposes_open_items_and_latest_outbound_state(self):
        sent = MailMessage(
            id="m1",
            subject="件名",
            sender_name="自分",
            sent_at="2026-11-11T09:00:00+09:00",
            body="対応します。",
            folder="sent",
            is_from_me=True,
        )
        received = MailMessage(
            id="m2",
            subject="件名",
            sender_name="顧客A",
            received_at="2026-11-11T09:30:00+09:00",
            body="ご確認ください。",
            folder="inbox",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[sent, received],
            excerpt="ご確認ください。",
            latest_outbound_closed=False,
            sent_last_intent="promise",
            unresolved_owner="me",
            open_inbound_requests=1,
            open_outbound_promises=1,
            open_outbound_requests=0,
        )
        payload = _thread_payload(thread, with_subject=True, with_excerpt=True)
        self.assertFalse(payload["latest_outbound"]["closed"])
        self.assertEqual(payload["latest_outbound"]["intent"], "promise")
        self.assertEqual(
            payload["open_items"],
            {
                "owner": "me",
                "inbound_requests": 1,
                "outbound_promises": 1,
                "outbound_requests": 0,
            },
        )

    def test_daily_digest_is_saved_for_weekly(self):
        from situation_board import digest_store

        build_view(self.config, force_dummy=True, classify_limit=30)
        store = digest_store.load(self.config)
        key = digest_store.day_key("2026-11-11")
        self.assertIn(key, store["days"])
        digest = store["days"][key]
        self.assertEqual(digest["date"], key)
        self.assertTrue(digest["activity"])
        self.assertIn("work", digest)
        self.assertTrue(digest["work"]["received"])

    def test_empty_day_digest_has_prompt_version_for_backlog(self):
        from situation_board.build import _daily_digest

        client = LLMClient(self.config)
        digest = _daily_digest(
            client, [], self.config, "2026-11-10", "2026-11-11T09:00:00+09:00"
        )
        self.assertEqual(digest["source"], "rule")
        self.assertEqual(digest["prompt_version"], client.prompt_version("daily"))
        self.assertEqual(digest["status"], "fallback")

    def test_daily_digest_backlog_stays_in_retention_window(self):
        from situation_board import digest_store
        from situation_board.build import _update_daily_digests

        client = LLMClient(self.config)
        end = "2026-12-17T09:00:00+09:00"
        days: list[dict[str, Any]] = []
        for _ in range(digest_store.KEEP_DAYS + 4):
            days = _update_daily_digests(
                client, [], self.config, end, end, 30
            )
        self.assertEqual(len(days), digest_store.KEEP_DAYS)
        store = digest_store.load(self.config)
        self.assertEqual(len(store["days"]), digest_store.KEEP_DAYS)
        self.assertLessEqual(len(store["days"]), 14)

    def test_classification_cache_is_reused_without_calling_ai(self):
        first = build_view(self.config, force_dummy=True, classify_limit=30)
        cache = load_classification_cache(first)
        self.assertEqual(len(cache), 30)
        second = build_view(self.config, force_dummy=True, ai_cache=cache, classify_limit=30)
        self.assertEqual(second["meta"]["organized"]["threads"], 30)
        self.assertEqual(second["meta"]["metrics"]["ai"]["classified"], 0)

    def test_summaries_false_reuses_previous_panels(self):
        first = build_view(self.config, force_dummy=True, classify_limit=30)
        second = build_view(
            self.config,
            force_dummy=True,
            ai_cache=load_classification_cache(first),
            classify_limit=1,
            summaries=False,
            previous_view=first,
        )
        for key in ("brief", "weekly"):
            expected = copy.deepcopy(first[key])
            expected["status"] = "stale"
            expected["notice"] = None
            actual = copy.deepcopy(second[key])
            # actions と report_lines は decorate が今のデータで作り直す。
            for field in ("actions", "report_lines"):
                expected.pop(field, None)
                actual.pop(field, None)
            self.assertEqual(actual, expected)
        self.assertEqual(second["brief"]["status"], "stale")
        self.assertEqual(second["weekly"]["status"], "stale")
        self.assertLess(second["meta"]["metrics"]["ai"]["calls"], first["meta"]["metrics"]["ai"]["calls"])

    def test_daily_brief_trims_input_to_small_context(self):
        self.config["ai"].update(
            {
                "context_window": 8192,
                "context_margin_tokens": 400,
                "max_tokens_daily": 4096,
                "max_excerpt_chars": 1200,
            }
        )
        threads = [Thread(id=f"t{i}", subject="件名", excerpt="あ" * 1200) for i in range(30)]
        client = LLMClient(self.config)
        result = daily_brief(
            client,
            threads,
            {"threads": 30},
            self.config,
            groups=[{"id": "name:A案件", "name": "A案件", "thread_count": 2}],
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["headline"], "今日はテストの対応。")
        sent = STATE["last_request"]
        self.assertLessEqual(sent["max_tokens"], 4096)
        self.assertLess(len(sent["messages"][1]["content"]), 30 * 1200)
        payload = json.loads(sent["messages"][1]["content"])
        self.assertEqual(payload["cases"][0]["id"], "name:A案件")

    def test_weekly_compacts_large_daily_digests(self):
        self.config["ai"].update(
            {
                "context_window": 8192,
                "context_margin_tokens": 400,
                "max_tokens_weekly": 4096,
            }
        )
        notes = [{"text": "あ" * 400, "thread_id": "t0", "evidence": None} for _ in range(5)]
        days = [
            {
                "date": f"2026-11-{day:02d}",
                "headline": "い" * 400,
                "activity": notes,
                "report": notes,
                "insights": notes,
                "work": {
                    "done": notes,
                    "received": notes,
                    "doing": notes,
                    "blocked": notes,
                },
                "counts": {"threads": 30},
                "thread_ids": [f"t{i}" for i in range(30)],
            }
            for day in range(1, 8)
        ]
        threads = [Thread(id=f"t{i}", subject="件名", excerpt="う" * 1200) for i in range(50)]
        client = LLMClient(self.config)
        result = weekly_summary(client, threads, {"threads": 50}, self.config, days=days)
        self.assertIsNotNone(result)
        self.assertEqual(result["headline"], "今週はテストの傾向。")
        sent = STATE["last_request"]
        body = sent["messages"][1]["content"]
        self.assertLess(len(body), 7 * 5 * 4 * 400)
        self.assertNotIn("thread_ids", body)

    def test_weekly_sends_full_days_when_context_allows(self):
        self.config["ai"]["context_window"] = 0
        days = [
            {
                "date": "2026-11-11",
                "headline": "日次の見出し",
                "activity": [{"text": "送った。", "thread_id": "t0"}],
                "report": [],
                "insights": [],
                "work": {"done": [], "received": [], "doing": [], "blocked": []},
                "thread_ids": ["t0", "t1"],
            }
        ]
        threads = [Thread(id="t0", subject="件名", excerpt="本文")]
        client = LLMClient(self.config)
        result = weekly_summary(client, threads, {"threads": 1}, self.config, days=days)
        self.assertIsNotNone(result)
        body = STATE["last_request"]["messages"][1]["content"]
        self.assertIn("thread_ids", body)
        self.assertIn("日次の見出し", body)

    def test_ai_fit_probes_above_success_and_below_overflow(self):
        version = "weekly-v4"
        ai_fit.record(self.config, "weekly", version, estimate=1000, ok=True)
        self.assertEqual(
            ai_fit.target(self.config, "weekly", version, 5000),
            int(1000 * 1.15) + 32,
        )
        ai_fit.record(
            self.config,
            "weekly",
            version,
            estimate=1500,
            ok=False,
            overflow=True,
        )
        self.assertEqual(
            ai_fit.target(self.config, "weekly", version, 5000),
            int(1000 * 1.15) + 32,
        )

    def test_weekly_finds_a_smaller_input_after_overflow(self):
        self.config["ai"]["context_window"] = 0
        self.config["ai"]["max_input_tokens_weekly"] = 0
        STATE["mode"] = "overflow"
        STATE["overflow_limit"] = 12000
        days = [
            {
                "date": f"2026-11-{day:02d}",
                "headline": "見出し" * 80,
                "activity": [{"text": "動き" * 200, "thread_id": "t0"} for _ in range(5)],
                "report": [{"text": "共有" * 200, "thread_id": "t0"} for _ in range(3)],
                "insights": [{"text": "気づき" * 200, "thread_id": "t0"} for _ in range(4)],
                "work": {
                    "done": [{"text": "完了" * 200, "thread_id": "t0"} for _ in range(5)],
                    "received": [{"text": "受領" * 200, "thread_id": "t0"} for _ in range(5)],
                    "doing": [{"text": "進行" * 200, "thread_id": "t0"} for _ in range(5)],
                    "blocked": [{"text": "停滞" * 200, "thread_id": "t0"} for _ in range(5)],
                },
                "thread_ids": [f"t{i}" for i in range(30)],
            }
            for day in range(1, 8)
        ]
        threads = [Thread(id=f"t{i}", subject="件名", excerpt="本文" * 500) for i in range(30)]
        client = LLMClient(self.config)
        result = weekly_summary(client, threads, {"threads": 30}, self.config, days=days)
        self.assertIsNotNone(result)
        self.assertGreater(STATE["overflow_calls"], 1)
        fit = ai_fit.load(self.config, "weekly", client.prompt_version("weekly"))
        self.assertGreater(fit.get("best", 0), 0)
        self.assertGreater(fit.get("ceiling", 0), fit.get("best", 0))

    def test_no_think_is_added_to_system(self):
        self.config["ai"]["no_think"] = True
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertIn("/no_think", STATE["last_request"]["messages"][0]["content"])

    def test_split_suggestions_uses_llm_for_long_thread(self):
        client = LLMClient(self.config)
        thread = Thread(id="t1", subject="長いメール", excerpt="あ" * 300)
        result = split_suggestions(client, [thread], self.config)
        self.assertIsNotNone(result)
        self.assertEqual(result[0]["thread_id"], "t1")
        self.assertGreaterEqual(len(result[0]["topics"]), 2)

    def test_split_retry_reuses_response_and_skips_fit_on_next_pass(self):
        STATE["mode"] = "split_retry"
        self.config["ai"]["cache_days"] = 30
        message = MailMessage(id="m1", subject="", sender_name="", body="確認依頼")
        thread = Thread(id="t1", subject="", messages=[message])

        def organize(text):
            client = LLMClient(self.config)
            splits = [{"thread_id": thread.id, "topics": [{"id": "u1", "excerpt": text}]}]
            splits, chain = assist_split_chain(client, splits, [thread], self.config)
            splits, action = judge_split_actions(client, splits, self.config)
            self.assertTrue(chain and action)
            topic = splits[0]["topics"][0]
            self.assertEqual(topic["chain_evidence"], text[:5])
            self.assertEqual(topic["evidence"], text[:10])
            return client.stats()

        first = organize("資料の確認")
        self.assertEqual(STATE["post_calls"], 4)
        self.assertEqual(first["cache_hits"], 0)
        with mock.patch.object(ai_fit, "record") as record:
            second = organize("資料の確認")
            self.assertEqual(STATE["post_calls"], 4)
            record.assert_not_called()
        for task in ("split_chain", "split_action"):
            self.assertEqual(second["tasks"][task]["cache_hits"], 1)
        self.assertEqual(organize("日程の確認")["cache_hits"], 0)
        self.assertEqual(STATE["post_calls"], 8)

    def test_split_retry_respects_cache_setting_and_generation_parameters(self):
        STATE["mode"] = "split_retry"
        payload = {"items": [{"item_id": "a", "text": "確認"}]}

        def run():
            call = LLMClient(self.config).chat_json("split_action", payload)
            self.assertTrue(call.ok)
            return call.cached

        self.assertFalse(run())
        self.config["ai"]["cache_days"] = 30
        self.assertFalse(run())
        self.assertTrue(run())
        self.config["ai"]["temperature"] = 0.72
        self.assertFalse(run())
        self.config["ai"]["cache_days"] = 0
        self.assertFalse(run())

    def test_split_cache_skips_partial_results_and_reasoning_continuations(self):
        self.config["ai"]["cache_days"] = 30
        payload = {"items": [{"item_id": "a", "text": "確認"}]}
        valid = {"results": [{"item_id": "a", "action_needed": True}]}

        def reply(data, finish="stop"):
            message = {"content": json.dumps(data)} if data else {"content": "", "reasoning": "分析"}
            return {"choices": [{"message": message, "finish_reason": finish}]}, ""

        reasoning = reply(None, "length")
        for responses in (
            [reply(valid, "length")],
            [reply({"results": []})],
            [reply({"results": [{"item_id": "b", "action_needed": True}]})],
            [reasoning, reasoning, reasoning, reply(valid)],
        ):
            client = LLMClient(self.config)
            with mock.patch.object(client, "_post", side_effect=responses):
                self.assertTrue(client.chat_json("split_action", payload).ok)
            self.assertFalse(client.cache.path.exists())

    def test_build_reuses_split_retry_while_filling_daily_backlog(self):
        STATE["mode"] = "split_retry"
        self.config["ai"]["cache_days"] = 30
        cache = {}
        first = build_view(self.config, force_dummy=True, ai_cache=cache, classify_limit=30)
        self.assertGreater(STATE["split_action_calls"], 0)
        second = build_view(
            self.config, force_dummy=True, ai_cache=cache, classify_limit=30, previous_view=first
        )
        stats = second["meta"]["metrics"]["ai"]["tasks"]["split_action"]
        self.assertGreater(stats["cache_hits"], 0)
        self.assertEqual(stats["attempts"], stats["cache_hits"])
        self.assertGreater(second["meta"]["digest_days"], first["meta"]["digest_days"])

    def test_judge_split_actions_updates_each_topic(self):
        client = LLMClient(self.config)
        splits = [
            {
                "thread_id": "t1",
                "topics": [
                    {
                        "title": "依頼",
                        "excerpt": "資料を送ってください。",
                        "kind": "request",
                        "who_acts": "me",
                        "action_needed": True,
                        "decided_by": "rule",
                    },
                    {
                        "title": "共有",
                        "excerpt": "前回の件は確認済みです。",
                        "kind": "fyi",
                        "who_acts": "other",
                        "action_needed": False,
                        "decided_by": "rule",
                    },
                ],
            }
        ]
        result, used = judge_split_actions(client, splits, self.config)
        self.assertTrue(used)
        self.assertEqual(result[0]["topics"][0]["decided_by"], "llm")
        self.assertTrue(result[0]["topics"][0]["action_needed"])
        self.assertEqual(result[0]["topics"][0]["action_reason"], "返信が必要")
        self.assertEqual(result[0]["action_count"], 2)
        self.assertEqual(result[0]["decided_by"], "llm")
        self.assertEqual(STATE["split_action_calls"], 1)
        self.assertEqual(STATE["last_split_action_count"], 2)

    def test_split_action_splits_when_input_cap_is_small(self):
        client = LLMClient(self.config)
        base = client.system_tokens("split_action")
        self.config["ai"]["max_input_tokens_split_action"] = base + 200
        self.config["ai"]["split_action_max_threads"] = 6
        splits = [
            {
                "thread_id": f"t{index}",
                "topics": [
                    {
                        "title": "依頼",
                        "excerpt": "資料を送ってください。",
                        "kind": "request",
                        "who_acts": "me",
                        "action_needed": True,
                        "decided_by": "rule",
                    }
                ],
            }
            for index in range(6)
        ]
        result, used = judge_split_actions(client, splits, self.config)
        self.assertTrue(used)
        self.assertGreater(STATE["split_action_calls"], 1)
        for split in result:
            self.assertEqual(split["topics"][0]["decided_by"], "llm")
            self.assertTrue(split["topics"][0]["action_needed"])

    def test_split_action_splits_on_overflow(self):
        STATE["mode"] = "split_action_overflow"
        STATE["split_action_limit"] = 2
        self.config["ai"]["split_action_max_threads"] = 4
        client = LLMClient(self.config)
        splits = [
            {
                "thread_id": f"t{index}",
                "topics": [
                    {
                        "title": "依頼",
                        "excerpt": "資料を送ってください。",
                        "kind": "request",
                        "who_acts": "me",
                        "action_needed": True,
                        "decided_by": "rule",
                    }
                ],
            }
            for index in range(4)
        ]
        result, used = judge_split_actions(client, splits, self.config)
        self.assertTrue(used)
        self.assertGreater(STATE["split_action_overflow_calls"], 0)
        self.assertGreater(STATE["split_action_calls"], 1)
        for split in result:
            self.assertEqual(split["topics"][0]["decided_by"], "llm")

    def test_classify_respects_max_input_tokens(self):
        client = LLMClient(self.config)
        base = client.system_tokens("classify")
        self.config["ai"].update(
            {
                "context_window": 16384,
                "context_margin_tokens": 512,
                "max_tokens_classify": 2400,
                "max_input_tokens_classify": base + 2400,
            }
        )
        threads = [
            Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 300) for i in range(8)
        ]
        result = classify_threads(client, threads, self.config, as_of="2026-11-20")
        self.assertEqual(result["applied"], 8)
        self.assertGreater(STATE["classify_calls"], 1)

    def test_daily_respects_max_input_tokens(self):
        client = LLMClient(self.config)
        base = client.system_tokens("daily")
        threads = [
            Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 100) for i in range(12)
        ]
        sample = {
            "counts": {"threads": 12},
            "cases": [],
            "days": [],
            "threads": [
                _thread_payload(
                    threads[0], with_subject=True, with_excerpt=True, max_excerpt=1200
                )
            ],
        }
        cap = base + client.estimate_json(sample) + 120
        self.config["ai"]["max_input_tokens_daily"] = cap
        result = daily_brief(client, threads, {"threads": 12}, self.config)
        self.assertIsNotNone(result)
        sent = STATE["last_request"]
        self.assertLessEqual(client._estimate_prompt(sent["messages"]), cap)
        payload = json.loads(sent["messages"][1]["content"])
        self.assertLess(len(payload.get("threads") or []), 12)

    def test_daily_limits_cases_with_many_groups_under_input_cap(self):
        client = LLMClient(self.config)
        base = client.system_tokens("daily")
        threads = [
            Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 100) for i in range(40)
        ]
        groups = [
            {
                "id": f"thread:{i}",
                "name": "案件名" * 4,
                "state": "active",
                "thread_count": 1,
                "thread_ids": [f"t{i}"],
                "due": None,
                "ticket_refs": [],
                "next_action": None,
            }
            for i in range(40)
        ]
        cases_tokens = client.estimate_json({"cases": groups})
        self.config["ai"]["max_input_tokens_daily"] = base + max(400, cases_tokens // 2)
        result = daily_brief(client, threads, {"threads": 40}, self.config, groups=groups)
        self.assertIsNotNone(result)
        sent = STATE["last_request"]
        payload = json.loads(sent["messages"][1]["content"])
        self.assertLess(len(payload.get("cases") or []), len(groups))
        selected_ids = {item.get("id") for item in payload.get("threads") or []}
        for case in payload.get("cases") or []:
            self.assertTrue(set(case.get("thread_ids") or []) & selected_ids)

    def test_weekly_limits_cases_with_many_groups_under_input_cap(self):
        client = LLMClient(self.config)
        base = client.system_tokens("weekly")
        threads = [
            Thread(id=f"t{i}", subject="件名", excerpt="本文です。" * 100) for i in range(40)
        ]
        groups = [
            {
                "id": f"thread:{i}",
                "name": "案件名" * 4,
                "state": "active",
                "thread_count": 1,
                "thread_ids": [f"t{i}"],
                "due": None,
                "ticket_refs": [],
                "next_action": None,
            }
            for i in range(40)
        ]
        cases_tokens = client.estimate_json({"cases": groups})
        self.config["ai"]["max_input_tokens_weekly"] = base + max(400, cases_tokens // 2)
        result = weekly_summary(client, threads, {"threads": 40}, self.config, groups=groups)
        self.assertIsNotNone(result)
        sent = STATE["last_request"]
        payload = json.loads(sent["messages"][1]["content"])
        self.assertLess(len(payload.get("cases") or []), len(groups))

    def test_daily_omits_schedule_when_schedule_alone_exceeds_input_cap(self):
        client = LLMClient(self.config)
        base = client.system_tokens("daily")
        self.config["ai"]["max_input_tokens_daily"] = base + 500
        schedule = {"events": ["長" * 80 for _ in range(80)]}
        threads = [Thread(id="t0", subject="件名", excerpt="本文です。")]
        result = daily_brief(
            client, threads, {"threads": 1}, self.config, schedule=schedule
        )
        self.assertIsNotNone(result)
        sent = STATE["last_request"]
        payload = json.loads(sent["messages"][1]["content"])
        self.assertNotIn("schedule", payload)

    def test_weekly_drops_days_when_days_alone_exceed_input_cap(self):
        client = LLMClient(self.config)
        base = client.system_tokens("weekly")
        self.config["ai"]["max_input_tokens_weekly"] = base + 1000
        notes = [{"text": "長い要約文です。" * 20, "thread_id": "t0", "evidence": None}]
        days = [
            {
                "date": f"2026-12-{day:02d}",
                "headline": "見出しです。" * 20,
                "overview": {
                    "activity": "動きです。" * 20,
                    "report": "共有です。" * 20,
                    "insights": "気づきです。" * 20,
                    "work": {
                        "done": "完了です。" * 20,
                        "received": "受領です。" * 20,
                        "doing": "進行です。" * 20,
                        "blocked": "停滞です。" * 20,
                    },
                },
                "work": {
                    "done": notes,
                    "received": notes,
                    "doing": notes,
                    "blocked": notes,
                },
                "counts": {"threads": 10, "act": 3, "wait": 1, "read": 6, "unknown": 0},
                "thread_ids": ["t0"],
            }
            for day in range(1, 15)
        ]
        threads = [Thread(id="t0", subject="件名", excerpt="本文です。")]
        result = weekly_summary(client, threads, {"threads": 1}, self.config, days=days)
        self.assertIsNotNone(result)
        sent = STATE["last_request"]
        payload = json.loads(sent["messages"][1]["content"])
        self.assertLess(len(payload.get("days") or []), len(days))

    def test_weekly_cache_ignores_generated_at(self):
        self.config["ai"]["cache_days"] = 30
        days = [
            {
                "date": "2026-11-11",
                "generated_at": "2026-11-11T09:00:00+09:00",
                "headline": "日次の見出し",
                "activity": [{"text": "送った。", "thread_id": "t0"}],
                "report": [],
                "insights": [],
                "work": {"done": [], "received": [], "doing": [], "blocked": []},
                "thread_ids": ["t0"],
            }
        ]
        threads = [Thread(id="t0", subject="件名", excerpt="本文")]
        before = int(STATE.get("post_calls") or 0)
        first_client = LLMClient(self.config)
        first = weekly_summary(first_client, threads, {"threads": 1}, self.config, days=days)
        self.assertIsNotNone(first)
        days[0]["generated_at"] = "2026-11-11T09:10:00+09:00"
        second_client = LLMClient(self.config)
        with mock.patch.object(ai_fit, "record") as record:
            second = weekly_summary(second_client, threads, {"threads": 1}, self.config, days=days)
            record.assert_not_called()
        self.assertIsNotNone(second)
        self.assertEqual(int(STATE["post_calls"]) - before, 1)
        self.assertEqual(second_client.cache_hits, 1)

    def test_rejection_diagnostics_distinguish_input_cap_without_content(self):
        client = LLMClient(self.config)
        secret = "秘密の本文"
        call = client.chat_json(
            "daily", {"text": secret * 1000}, max_tokens=100
        )
        self.assertFalse(call.ok)
        self.assertEqual(call.error, "prompt_too_long")
        diagnostics = client.stats()["diagnostics"]
        entry = diagnostics["rejections"][-1]
        self.assertEqual(entry["task"], "daily")
        self.assertEqual(entry["reason"], "input_cap")
        self.assertGreater(entry["prompt_est"], entry["input_cap"])
        self.assertNotIn(secret, json.dumps(diagnostics, ensure_ascii=False))

    def test_rejection_diagnostics_distinguish_context_overflow(self):
        self.config["ai"].update(
            {"context_window": 1000, "context_margin_tokens": 300}
        )
        client = LLMClient(self.config)
        call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertFalse(call.ok)
        self.assertEqual(call.error, "prompt_too_long")
        entry = client.stats()["diagnostics"]["rejections"][-1]
        self.assertEqual(entry["reason"], "context_overflow")
        self.assertEqual(entry["context_window"], 1000)

    def test_summary_plan_diagnostics_are_numeric(self):
        client = LLMClient(self.config)
        self.config["ai"]["max_input_tokens_weekly"] = (
            client.system_tokens("weekly") + 50
        )
        thread = Thread(id="t0", subject="件名", excerpt="秘密の本文")
        result = weekly_summary(client, [thread], {"threads": 1}, self.config)
        self.assertIsNone(result)
        diagnostics = client.stats()["diagnostics"]
        plans = [item for item in diagnostics["summary_plans"] if item["task"] == "weekly"]
        self.assertTrue(plans)
        entry = plans[-1]
        self.assertFalse(entry["ok"])
        self.assertEqual(entry["error"], "prompt_too_long")
        self.assertGreaterEqual(entry["plan_count"], 1)
        self.assertGreater(entry["estimate"], 0)
        self.assertIn("input_cap", entry)
        self.assertNotIn("秘密の本文", json.dumps(diagnostics, ensure_ascii=False))

    def test_retry_after_is_honored_and_pauses_requests(self):
        self.config["ai"]["retry"] = 1
        STATE["mode"] = "rate_limit_once"
        before = int(STATE.get("post_calls") or 0)
        client = LLMClient(self.config)
        with mock.patch("time.sleep") as sleep:
            call = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertTrue(call.ok, call.error)
        self.assertEqual(int(STATE["post_calls"]) - before, 2)
        self.assertEqual(STATE["rate_limit_calls"], 1)
        self.assertTrue(
            any(abs(float(call.args[0]) - 2.0) < 0.1 for call in sleep.call_args_list)
        )
        self.assertGreater(llm_gate.cooldown_remaining(), 0)

    def test_overload_pauses_and_remaining_calls_fail_fast(self):
        self.config["ai"]["retry"] = 0
        self.config["ai"]["overload_pause_seconds"] = 1
        STATE["mode"] = "unavailable"
        client = LLMClient(self.config)
        first = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertFalse(first.ok)
        self.assertEqual(first.error, "http_503")
        after_first = int(STATE["post_calls"])
        second = client.chat_json("daily", {"counts": {}, "threads": []}, max_tokens=100)
        self.assertFalse(second.ok)
        self.assertEqual(second.error, "overloaded")
        self.assertEqual(int(STATE["post_calls"]), after_first)
        self.assertGreater(llm_gate.cooldown_remaining(), 0)

    def test_gate_allows_one_inflight_request(self):
        order: list[str] = []
        entered = threading.Event()
        release = threading.Event()

        def first():
            with llm_gate.slot():
                order.append("first")
                entered.set()
                release.wait(1.0)

        def second():
            with llm_gate.slot():
                order.append("second")

        worker = threading.Thread(target=first, daemon=True)
        worker.start()
        self.assertTrue(entered.wait(1.0))
        other = threading.Thread(target=second, daemon=True)
        other.start()
        other.join(timeout=0.05)
        self.assertTrue(other.is_alive())
        self.assertEqual(order, ["first"])
        release.set()
        worker.join(1.0)
        other.join(1.0)
        self.assertEqual(order, ["first", "second"])

    def test_retry_after_parser_accepts_seconds_and_http_date(self):
        from datetime import datetime, timezone
        self.assertEqual(llm_gate.parse_retry_after("3"), 3.0)
        now = datetime(2026, 12, 16, 9, 0, 0, tzinfo=timezone.utc)
        self.assertEqual(
            llm_gate.parse_retry_after("Wed, 16 Dec 2026 09:00:05 GMT", now=now),
            5.0,
        )

    def test_build_marks_classify_failure_even_with_cache(self):
        cache: dict[str, Any] = {}
        first = build_view(self.config, force_dummy=True, ai_cache=cache)
        self.assertIsNone(first["meta"]["metrics"]["features"]["ai_classify_error"])
        # ログと同じく、前回の結果が1件だけ残っている状態を作る。
        one_id = next(iter(cache))
        cache = {one_id: cache[one_id]}
        STATE["mode"] = "invalid"
        steps: dict[str, tuple[str, str]] = {}

        def progress(stage: str, detail: str, status: str = "running") -> None:
            steps[stage] = (detail, status)

        view = build_view(self.config, force_dummy=True, ai_cache=cache, progress=progress)
        features = view["meta"]["metrics"]["features"]
        self.assertEqual(features["ai_classify_applied"], 0)
        self.assertEqual(features["ai_classify_cached"], 1)
        self.assertTrue(features["ai_classify_error"])
        self.assertEqual(steps["classify"][1], "warn")
        self.assertIn("AI分類に失敗", steps["classify"][0])
        self.assertIn("今回の AI 分類は失敗した", view["meta"]["coverage_note"])
        self.assertIn("AI整理 1/", view["meta"]["coverage_note"])
        self.assertIn("AI分類は失敗", steps["done"][0])

    def test_build_falls_back_when_llm_returns_invalid_json(self):
        STATE["mode"] = "invalid"
        view = build_view(self.config, force_dummy=True)
        self.assertEqual(view["meta"]["classify_mode"], "rule")
        self.assertEqual(view["sources"][1]["status"], "nogo")
        self.assertEqual(view["brief"]["status"], "fallback")
        self.assertEqual(view["weekly"]["status"], "fallback")
        self.assertIn("invalid_json", view["meta"]["metrics"]["ai"]["fallback_reasons"])


class SplitChainAssistTest(unittest.TestCase):
    def _thread(self, *, closed: bool = False) -> Thread:
        msg = MailMessage(
            id="m1",
            subject="秘密の件名",
            sender_name="顧客A",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T09:00:00+09:00",
            body="対応ありがとうございました。",
        )
        return Thread(
            id="t1",
            subject="秘密の件名",
            messages=[msg],
            closed_by_reply=closed,
            excerpt="対応ありがとうございました。",
        )

    def _split(self, *, closed: bool = False) -> list[dict[str, Any]]:
        return [
            {
                "thread_id": "t1",
                "closed_by_reply": closed,
                "topics": [
                    {
                        "id": "t1:0:aaaaaaaa",
                        "excerpt": "資料を送ってください。",
                        "kind": "request",
                        "who_acts": "me",
                        "action_needed": True,
                        "action_reason": "自分が返信・判断する可能性がある。",
                        "quoted": False,
                        "from_me": False,
                        "sender": "顧客A",
                        "received_at": "2026-11-10T09:00:00+09:00",
                        "due_hint": None,
                        "ticket_candidates": [],
                    },
                    {
                        "id": "t1:1:bbbbbbbb",
                        "excerpt": "見積を確認しました。",
                        "kind": "fyi",
                        "who_acts": "other",
                        "action_needed": False,
                        "action_reason": "共有・参考の可能性がある。",
                        "quoted": True,
                        "from_me": False,
                        "sender": "顧客A",
                        "received_at": "2026-11-09T09:00:00+09:00",
                        "due_hint": None,
                        "ticket_candidates": [],
                    },
                ],
            }
        ]

    def _config(self, *, suppress: bool = False) -> dict[str, Any]:
        return {
            "ai": {
                "split_chain_suppress_actions": suppress,
                "max_tokens_split_chain": 600,
                "split_chain_max_threads": 2,
                "split_chain_max_units": 8,
            }
        }

    def test_rejects_unknown_unit_and_fake_basis(self):
        splits = self._split()
        client = FakeSplitChainClient(
            {
                "chain_completed": True,
                "completion_basis": "入力にない根拠",
                "completion_confidence": "high",
                "units": [
                    {"unit_id": "unknown", "state": "done", "evidence": "x", "confidence": "high"},
                    {
                        "unit_id": "t1:0:aaaaaaaa",
                        "state": "done",
                        "evidence": "資料を送ってください",
                        "reason": "返信済み",
                        "confidence": "high",
                    },
                ],
            }
        )
        result, used = assist_split_chain(client, splits, [self._thread()], self._config())
        self.assertTrue(used)
        self.assertFalse(result[0]["chain_completed"])
        self.assertEqual(result[0].get("chain_rejected"), "basis")
        self.assertEqual(len(result[0]["topics"]), 2)
        self.assertTrue(result[0]["topics"][0]["chain_state"] == "done")
        self.assertFalse(any(topic.get("id") == "unknown" for topic in result[0]["topics"]))

    def test_chain_rejects_existing_unit_outside_sent_chunk(self):
        splits = self._split()
        skipped = splits[0]["topics"][1]
        client = FakeSplitChainClient({
            "chain_completed": False,
            "units": [{"unit_id": skipped["id"], "state": "done", "evidence": skipped["excerpt"]}],
        })
        config = self._config()
        config["ai"]["split_chain_max_units"] = 1
        result, used = assist_split_chain(client, splits, [self._thread()], config)
        self.assertFalse(used)
        self.assertNotIn("chain_state", result[0]["topics"][1])

    def test_send_excerpt_false_skips_the_chain_assist(self):
        splits = self._split()
        before = copy.deepcopy(splits)
        client = FakeSplitChainClient({"chain_completed": True, "units": []})
        config = self._config()
        config["ai"]["send_excerpt"] = False
        result, used = assist_split_chain(client, splits, [self._thread()], config)
        self.assertFalse(used)
        self.assertEqual(result, before)
        self.assertEqual(client.payloads, [])

    def test_failure_keeps_the_rule_split(self):
        splits = self._split()
        before = copy.deepcopy(splits)
        client = FakeSplitChainClient(ok=False, error="timeout")
        result, used = assist_split_chain(client, splits, [self._thread()], self._config())
        self.assertFalse(used)
        self.assertEqual(result, before)
        self.assertIn("timeout", client.fallbacks)

    def test_payload_has_no_subject_addresses_or_attachments(self):
        splits = self._split()
        client = FakeSplitChainClient({"chain_completed": False, "units": []})
        assist_split_chain(client, splits, [self._thread()], self._config())
        self.assertEqual(client.payloads[0][0], "split_chain")
        payload = client.payloads[0][1]
        dumped = json.dumps(payload, ensure_ascii=False)
        self.assertIn("head", payload)
        self.assertIn("units", payload)
        self.assertNotIn("subject", payload)
        self.assertNotIn("秘密の件名", dumped)
        self.assertNotIn("customer@example.invalid", dumped)
        self.assertNotIn("me@example.invalid", dumped)
        self.assertNotIn("attachment", dumped)

    def test_ai_cannot_hide_a_topic_by_default(self):
        splits = self._split()
        before_count = len(splits[0]["topics"])
        before_actions = [topic["action_needed"] for topic in splits[0]["topics"]]
        client = FakeSplitChainClient(
            {
                "chain_completed": False,
                "units": [
                    {
                        "unit_id": "t1:0:aaaaaaaa",
                        "state": "open",
                        "evidence": "資料を送ってください",
                        "confidence": "mid",
                    }
                ],
            }
        )
        result, _ = assist_split_chain(client, splits, [self._thread()], self._config())
        self.assertEqual(len(result[0]["topics"]), before_count)
        self.assertEqual([topic["action_needed"] for topic in result[0]["topics"]], before_actions)

    def test_completed_chain_maps_to_units_and_suppression_is_opt_in(self):
        units = [
            {
                "unit_id": "t1:0:aaaaaaaa",
                "state": "done",
                "evidence": "資料を送ってください",
                "reason": "返信済み",
                "confidence": "high",
            }
        ]
        data = {
            "chain_completed": True,
            "completion_basis": "ありがとうございました",
            "completion_confidence": "high",
            "units": units,
        }
        splits = self._split()
        client = FakeSplitChainClient(data)
        result, used = assist_split_chain(client, splits, [self._thread()], self._config())
        self.assertTrue(used)
        self.assertTrue(result[0]["chain_completed"])
        self.assertEqual(result[0]["topics"][0]["chain_state"], "done")
        self.assertTrue(result[0]["topics"][0]["action_needed"])

        suppressed = self._split()
        client = FakeSplitChainClient(data)
        result, _ = assist_split_chain(
            client, suppressed, [self._thread()], self._config(suppress=True)
        )
        self.assertFalse(result[0]["topics"][0]["action_needed"])
        self.assertTrue(result[0]["topics"][0]["ai_action_locked"])

    def test_deterministic_closed_suppression_wins_over_ai(self):
        splits = self._split(closed=True)
        topic = splits[0]["topics"][1]
        topic["action_needed"] = False
        topic["action_reason"] = "完了の返信済み。引用内の依頼は残っていない。"
        topic["deterministic_suppressed"] = True
        topic["ai_action_locked"] = True
        client = FakeSplitChainClient(
            {
                "chain_completed": False,
                "units": [
                    {
                        "unit_id": "t1:1:bbbbbbbb",
                        "state": "open",
                        "evidence": "見積を確認しました",
                        "confidence": "high",
                    }
                ],
            }
        )
        result, _ = assist_split_chain(
            client, splits, [self._thread(closed=True)], self._config(suppress=True)
        )
        self.assertFalse(result[0]["topics"][1]["action_needed"])
        self.assertEqual(
            result[0]["topics"][1]["action_reason"],
            "完了の返信済み。引用内の依頼は残っていない。",
        )
        # 完了済みの引用は、要処置判定にも送らない。自分側の単位は対象に残る。
        action_client = FakeSplitChainClient({"action_needed": True})
        legacy = self._config()
        legacy["ai"]["split_action_prompt_version"] = "split-action-v1"
        judge_split_actions(action_client, result, legacy)
        sent_texts = [payload.get("text") for _, payload in action_client.payloads]
        self.assertNotIn("見積を確認しました。", sent_texts)


class DueValidationTest(unittest.TestCase):
    def test_literal_dates_are_accepted(self):
        text = "2026年11月20日が期限です。"
        self.assertTrue(_date_literal_in_text("2026-11-20", text))
        self.assertTrue(_date_literal_in_text("2026-11-20", "11月20日まで"))
        self.assertTrue(_date_literal_in_text("2026-11-20", "2026/11/20 締切"))

    def test_invented_date_is_rejected(self):
        self.assertFalse(_date_literal_in_text("2026-12-01", "今週中にお願いします。"))

    def test_relative_ai_due_is_recomputed_from_message_date(self):
        self.assertEqual(
            _valid_ai_due(
                "2026-11-11",
                "明日まで",
                "明日までにお願いします。",
                "2026-11-10T09:00:00+09:00",
            ),
            "2026-11-11",
        )
        self.assertIsNone(
            _valid_ai_due(
                "2026-11-18",
                "明日まで",
                "明日までにお願いします。",
                "2026-11-10T09:00:00+09:00",
            )
        )

    def test_ai_due_requires_a_quote_from_the_text(self):
        self.assertIsNone(
            _valid_ai_due(
                "2026-11-20",
                "来週中",
                "11月20日に対応をお願いします。",
                "2026-11-10T09:00:00+09:00",
            )
        )

    def test_ai_only_due_is_adopted_with_source(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="11月20日に対応をお願いします。",
        )
        thread = Thread(id="t1", subject="件名", messages=[msg], excerpt="11月20日に対応をお願いします。")
        item = {
            "id": "t1",
            "category": "act",
            "due": "2026-11-20",
            "due_basis": "11月20日",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.due, "2026-11-20")
        self.assertEqual(thread.due_source, "ai")
        self.assertEqual(thread.due_basis, "11月20日")

    def test_ai_due_conflict_keeps_rule(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="11月20日まで。11月25日は会議です。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[msg],
            due="2026-11-20",
            due_source="rule",
            excerpt="11月20日まで。11月25日は会議です。",
        )
        item = {
            "id": "t1",
            "category": "act",
            "due": "2026-11-25",
            "due_basis": "11月25日",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.due, "2026-11-20")
        self.assertEqual(thread.due_source, "rule")

    def test_ai_due_agreement_marks_both_sources(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="11月20日までにお願いします。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[msg],
            due="2026-11-20",
            due_source="rule",
            excerpt="11月20日までにお願いします。",
        )
        item = {
            "id": "t1",
            "category": "act",
            "due": "2026-11-20",
            "due_basis": "11月20日まで",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.due, "2026-11-20")
        self.assertEqual(thread.due_source, "rule+ai")
        self.assertEqual(thread.due_basis, "11月20日まで")

    def test_cached_due_outside_source_is_dropped(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="2026年11月20日が期限です。",
        )
        thread = Thread(id="t1", subject="件名", messages=[msg], excerpt="2026年11月20日が期限です。")
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "act",
                "counterpart": "customer",
                "importance": "normal",
                "due": "2026-12-01",
                "tags": [],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "",
                "evidence": None,
            }
        }
        self.assertEqual(apply_classification_cache([thread], cache), ["t1"])
        self.assertIsNone(thread.due)

    def test_cached_ai_due_is_restored_only_with_valid_basis(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="11月20日に対応をお願いします。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[msg],
            excerpt="11月20日に対応をお願いします。",
        )
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "act",
                "counterpart": "customer",
                "importance": "normal",
                "due": "2026-11-20",
                "due_source": "ai",
                "due_basis": "11月20日",
                "tags": [],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "",
                "evidence": None,
            }
        }
        self.assertEqual(apply_classification_cache([thread], cache), ["t1"])
        self.assertEqual(thread.due, "2026-11-20")
        self.assertEqual(thread.due_source, "ai")

        thread.due = None
        thread.due_source = None
        cache["t1"]["due_basis"] = "来週中"
        apply_classification_cache([thread], cache)
        self.assertIsNone(thread.due)

    def test_ai_cannot_reopen_a_completed_thread(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="ご対応ありがとうございました。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[msg],
            category="read",
            closed_by_reply=True,
            reason="完了・感謝の返信。返信は不要。",
            excerpt="ご対応ありがとうございました。",
        )
        item = {"id": "t1", "category": "wait", "tags": ["返信待ち"]}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "read")
        self.assertNotIn("返信待ち", thread.tags)
        self.assertIn("完了", thread.tags)

    def test_cached_ai_cannot_reopen_a_completed_thread(self):
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body="ご対応ありがとうございました。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[msg],
            category="read",
            closed_by_reply=True,
            reason="完了・感謝の返信。返信は不要。",
            excerpt="ご対応ありがとうございました。",
        )
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "wait",
                "counterpart": "customer",
                "importance": "normal",
                "tags": ["返信待ち"],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "返信待ち",
                "evidence": None,
            }
        }
        apply_classification_cache([thread], cache)
        self.assertEqual(thread.category, "read")
        self.assertNotIn("返信待ち", thread.tags)


class CompletionValidationTest(unittest.TestCase):
    def _thread(self, body: str, **overrides) -> Thread:
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:00:00+09:00",
            body=body,
        )
        values = {
            "id": "t1",
            "subject": "件名",
            "messages": [msg],
            "excerpt": body,
        }
        values.update(overrides)
        return Thread(**values)

    def test_ai_only_completion_is_adopted_with_a_quote(self):
        body = "作業を終えました。引き継ぎは不要です。"
        thread = self._thread(body, category="wait")
        item = {
            "id": "t1",
            "category": "wait",
            "completed": True,
            "completion_basis": "作業を終えました",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.completion_source, "ai")
        self.assertEqual(thread.completion_basis, "作業を終えました")
        self.assertEqual(thread.completion_direction, "inbound")
        self.assertIn("完了", thread.tags)
        self.assertIn("AI 推定の完了", thread.reason)

    def test_ai_completion_without_quote_is_rejected(self):
        thread = self._thread("引き継ぎは不要です。", category="wait")
        item = {"id": "t1", "category": "wait", "completed": True, "completion_basis": "完了"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertFalse(thread.closed_by_reply)
        self.assertIsNone(thread.completion_source)

    def test_ai_completion_with_machine_blocker_is_rejected(self):
        body = "作業は終わりました。追加でご確認ください。"
        thread = self._thread(body, category="act")
        item = {
            "id": "t1",
            "category": "act",
            "completed": True,
            "completion_basis": "作業は終わりました",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertFalse(thread.closed_by_reply)
        self.assertEqual(thread.category, "act")

    def test_ai_completion_marks_rule_and_ai(self):
        body = "ご対応ありがとうございました。"
        thread = self._thread(
            body,
            category="read",
            closed_by_reply=True,
            completion_source="rule",
            completion_basis="ありがとうございました",
        )
        item = {
            "id": "t1",
            "category": "read",
            "completed": True,
            "completion_basis": "ありがとうございました",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_source, "rule+ai")

    def test_cached_ai_completion_is_restored_only_with_valid_basis(self):
        body = "作業を終えました。引き継ぎは不要です。"
        thread = self._thread(body, category="wait")
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "wait",
                "counterpart": "customer",
                "importance": "normal",
                "tags": [],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "",
                "evidence": None,
                "completion_source": "ai",
                "completion_basis": "作業を終えました",
            }
        }
        self.assertEqual(apply_classification_cache([thread], cache), ["t1"])
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.completion_source, "ai")

        reopened = self._thread(body, category="wait")
        cache["t1"]["completion_basis"] = "完了"
        apply_classification_cache([reopened], cache)
        self.assertFalse(reopened.closed_by_reply)

    def test_cache_entry_without_context_fingerprint_is_rejected(self):
        thread = self._thread("作業を終えました。引き継ぎは不要です。", category="wait")
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "read",
                "counterpart": "customer",
                "importance": "normal",
                "tags": [],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "",
                "evidence": None,
                "completion_source": "ai",
                "completion_basis": "作業を終えました",
            }
        }
        self.assertEqual(apply_classification_cache([thread], cache), [])
        self.assertFalse(thread.closed_by_reply)

    def test_thread_payload_includes_machine_completion_evidence(self):
        thread = self._thread("ご確認ください。", category="act")
        payload = _thread_payload(thread, with_subject=True, with_excerpt=True)
        self.assertFalse(payload["completion_rule"]["closed"])
        self.assertIn("ください", payload["completion_rule"]["blockers"])

        closed = self._thread("対応ありがとうございました。", category="read")
        closed_payload = _thread_payload(closed, with_subject=True, with_excerpt=True)
        self.assertTrue(closed_payload["completion_rule"]["closed"])

    def test_thread_payload_completion_rule_uses_reply_text(self):
        sent = MailMessage(
            id="m1",
            subject="件名",
            sender_name="自分",
            is_from_me=True,
            sent_at="2026-11-10T09:00:00+09:00",
            body="明日の会議の開始時刻は何時からでしょうか。",
        )
        reply = MailMessage(
            id="m2",
            subject="件名",
            sender_name="顧客",
            received_at="2026-11-10T09:30:00+09:00",
            body="明日の会議の開始時刻は何時からでしょうか。\n10時からです。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[sent, reply],
            excerpt="10時からです。",
        )
        payload = _thread_payload(thread, with_subject=True, with_excerpt=True)
        self.assertFalse(payload["completion_rule"]["closed"])
        self.assertEqual(payload["completion_rule"]["blockers"], [])

    def test_completion_evidence_past_thanks_and_later_request(self):
        self.assertTrue(completion_evidence("ご確認いただきありがとうございました。")["closed"])
        evidence = completion_evidence("ご確認いただきありがとうございました。追加でご確認ください。")
        self.assertFalse(evidence["closed"])
        self.assertTrue(evidence["blockers"])


    def test_ai_completion_basis_matches_across_newlines(self):
        body = "作業を\n終えました。引き継ぎは不要です。"
        thread = self._thread(body, category="wait")
        item = {
            "id": "t1",
            "category": "wait",
            "completed": True,
            "completion_basis": "作業を終えました",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_source, "ai")

    def test_ai_completion_accepts_lowercase_true_only(self):
        body = "作業を終えました。引き継ぎは不要です。"
        thread = self._thread(body, category="wait")
        item = {
            "id": "t1",
            "category": "wait",
            "completed": "true",
            "completion_basis": "作業を終えました",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertTrue(thread.closed_by_reply)

        rejected = self._thread(body, category="wait")
        item["completed"] = "yes"
        _apply_classification(LLMClient({}), [item], [rejected], {})
        self.assertFalse(rejected.closed_by_reply)

        upper = self._thread(body, category="wait")
        item["completed"] = "True"
        _apply_classification(LLMClient({}), [item], [upper], {})
        self.assertFalse(upper.closed_by_reply)

    def test_cached_ai_completion_matches_across_newlines(self):
        body = "作業を\n終えました。引き継ぎは不要です。"
        thread = self._thread(body, category="wait")
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "wait",
                "counterpart": "customer",
                "importance": "normal",
                "tags": [],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "",
                "evidence": None,
                "completion_source": "ai",
                "completion_basis": "作業を\n終えました",
            }
        }
        apply_classification_cache([thread], cache)
        self.assertTrue(thread.closed_by_reply)
        self.assertEqual(thread.completion_source, "ai")

    def test_cached_ai_keeps_answered_thread_in_act(self):
        body = "10時からです。"
        thread = self._thread(
            body,
            category="act",
            answered_by_reply=True,
            answer_source="rule",
            answer_basis="10時からです。",
        )
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "read",
                "counterpart": "customer",
                "importance": "normal",
                "tags": ["共有"],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "共有",
                "evidence": None,
            }
        }
        apply_classification_cache([thread], cache)
        self.assertEqual(thread.category, "act")
        self.assertTrue(thread.answered_by_reply)
        self.assertEqual(thread.answer_source, "rule")


class DirectionGuardAndClassificationContextTest(unittest.TestCase):
    def _outbound_thread(
        self, category: str = "act", body: str = "明日の会議は10時からです。"
    ) -> Thread:
        msg = MailMessage(
            id="m1",
            subject="件名",
            sender_name="自分",
            sender_email="me@example.invalid",
            to=["customer@example.invalid"],
            is_from_me=True,
            sent_at="2026-11-10T09:00:00+09:00",
            body=body,
        )
        return Thread(
            id="t1",
            subject="件名",
            messages=[msg],
            excerpt=body,
            category=category,
        )

    def test_ai_act_on_my_informational_message_is_forced_to_read(self):
        thread = self._outbound_thread("act")
        item = {"id": "t1", "category": "act", "tags": ["要返信"], "reason": "AI の判断"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ai_direction_informational")
        self.assertTrue(thread.direction_guard_applied)
        self.assertIn("共有", thread.tags)
        self.assertNotIn("要返信", thread.tags)

    def test_english_ai_reason_is_replaced_with_japanese_rule_reason(self):
        thread = self._outbound_thread("read", body="明日の会議は10時からです。")
        item = {"id": "t1", "category": "read", "reason": "read"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "read")
        self.assertNotEqual(thread.reason, "read")
        self.assertIn("読む", thread.reason)

    def test_english_cached_reason_is_replaced_with_japanese_rule_reason(self):
        thread = self._outbound_thread("read", body="明日の会議は10時からです。")
        thread.reason = "共有のみ。"
        config = {"identity": {"me_emails": ["me@example.invalid"]}}
        version = LLMClient(config).prompt_version("classify")
        entry = classification_entry(thread, version, config)
        entry["reason"] = "waiting for reply"
        applied = apply_classification_cache([thread], {"t1": entry}, config)
        self.assertEqual(applied, ["t1"])
        self.assertEqual(thread.reason, "共有のみ。")

    def test_mixed_ai_reason_keeps_japanese_without_key(self):
        thread = self._outbound_thread("read", body="明日の会議は10時からです。")
        item = {"id": "t1", "category": "read", "reason": "ACT: 返信が必要"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.reason, "返信が必要")
        self.assertNotIn("ACT", thread.reason)

    def test_parenthetical_ai_reason_keeps_japanese(self):
        thread = self._outbound_thread("read", body="明日の会議は10時からです。")
        item = {"id": "t1", "category": "read", "reason": "返信が必要（wait）"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.reason, "返信が必要")

    def test_mixed_cached_reason_keeps_japanese_without_key(self):
        thread = self._outbound_thread("read", body="明日の会議は10時からです。")
        thread.reason = "共有のみ。"
        config = {"identity": {"me_emails": ["me@example.invalid"]}}
        version = LLMClient(config).prompt_version("classify")
        entry = classification_entry(thread, version, config)
        entry["reason"] = "READ: 共有のみ"
        applied = apply_classification_cache([thread], {"t1": entry}, config)
        self.assertEqual(applied, ["t1"])
        self.assertEqual(thread.reason, "共有のみ")

    def test_split_action_reason_removes_status_key(self):
        topic = {
            "kind": "fyi",
            "who_acts": "other",
            "action_needed": True,
            "action_reason": "共有のみ。",
        }
        _apply_split_action(
            topic,
            {
                "kind": "request",
                "who_acts": "me",
                "action_needed": True,
                "reason": "READ: 返信する",
            },
            "本文",
        )
        self.assertEqual(topic["action_reason"], "返信する")

    def test_daily_brief_text_removes_status_keys(self):
        call = SimpleNamespace(
            ok=True,
            data={
                "headline": "ACT のメールが3件",
                "bullets": [{"kind": "change", "text": "READ: 共有のみ"}],
                "unknowns": ["WAIT"],
                "overview": {"activity": "ACT の対応"},
            },
        )
        result = _brief_result(call, [], {"change"}, 5)
        self.assertIsNotNone(result)
        assert result is not None
        self.assertEqual(result["headline"], "メールが3件")
        self.assertEqual(result["bullets"][0]["text"], "共有のみ")
        self.assertEqual(result["unknowns"], [])
        self.assertEqual(result["overview"]["activity"], "対応")

    def test_ai_wait_on_my_sent_promise_is_forced_to_act(self):
        thread = self._outbound_thread("wait", body="明日送ります。")
        item = {"id": "t1", "category": "wait", "tags": ["返信待ち"]}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "ai_direction_promise")
        self.assertTrue(thread.direction_guard_applied)
        self.assertIn("要返信", thread.tags)
        self.assertNotIn("返信待ち", thread.tags)

    def test_ai_read_on_my_sent_request_is_forced_to_wait(self):
        thread = self._outbound_thread("read", body="いかがでしょうか。")
        item = {"id": "t1", "category": "read"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "wait")
        self.assertEqual(thread.reason_code, "ai_direction_request")
        self.assertTrue(thread.direction_guard_applied)
        self.assertIn("返信待ち", thread.tags)

    def _open_item_completion_thread(self) -> Thread:
        first = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T09:00:00+09:00",
            body="見積をお願いします。",
        )
        second = MailMessage(
            id="m2",
            subject="件名",
            sender_name="顧客",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T10:00:00+09:00",
            body="ありがとうございました。",
        )
        return Thread(
            id="t1",
            subject="件名",
            messages=[first, second],
            excerpt="ありがとうございました。",
            category="act",
        )

    def test_ai_read_on_unanswered_inbound_request_is_forced_to_act(self):
        first = MailMessage(
            id="m1",
            subject="件名",
            sender_name="顧客",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T09:00:00+09:00",
            body="見積をお願いします。",
        )
        second = MailMessage(
            id="m2",
            subject="件名",
            sender_name="顧客",
            sender_email="customer@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T10:00:00+09:00",
            body="共有まで。",
        )
        thread = Thread(
            id="t1",
            subject="件名",
            messages=[first, second],
            excerpt="共有まで。",
            category="read",
        )
        item = {"id": "t1", "category": "read"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "act")
        self.assertEqual(thread.reason_code, "ai_direction_open_item")
        self.assertTrue(thread.direction_guard_applied)
        self.assertIn("要返信", thread.tags)

    def test_ai_completion_on_open_item_is_cleared(self):
        thread = self._open_item_completion_thread()
        item = {
            "id": "t1",
            "category": "read",
            "completed": True,
            "completion_basis": "ありがとうございました",
        }
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)
        self.assertIsNone(thread.completion_source)
        self.assertIsNone(thread.completion_basis)
        self.assertNotIn("完了", thread.tags)
        self.assertIn("要返信", thread.tags)
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "app": {"data_dir": tmp},
                "logging": {"dir": str(Path(tmp) / "logs")},
            }
            diag = outlook_diag.thread_decision_diag(
                thread,
                config,
                outlook_diag.get_salt(config),
                as_of="2026-11-11T09:00:00+09:00",
                ai_enabled=True,
                ai_applied=True,
            )
        self.assertFalse(diag["ui_completion_candidate"])

    def test_cached_completion_on_open_item_is_cleared(self):
        thread = self._open_item_completion_thread()
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "read",
                "counterpart": "customer",
                "importance": "normal",
                "completion_source": "ai",
                "completion_basis": "ありがとうございました",
                "tags": ["完了"],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "AI 推定の完了",
                "evidence": None,
            }
        }
        self.assertEqual(apply_classification_cache([thread], cache, {}), ["t1"])
        self.assertEqual(thread.category, "act")
        self.assertFalse(thread.closed_by_reply)
        self.assertIsNone(thread.completion_source)
        self.assertIsNone(thread.completion_basis)
        self.assertNotIn("完了", thread.tags)
        self.assertIn("要返信", thread.tags)
        self.assertTrue(thread.direction_guard_applied)

    def test_ai_wait_with_wrong_tag_is_retagged(self):
        thread = self._outbound_thread("wait", body="いかがでしょうか。")
        item = {"id": "t1", "category": "wait", "tags": ["要返信"]}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "wait")
        self.assertIn("返信待ち", thread.tags)
        self.assertNotIn("要返信", thread.tags)

    def test_ai_does_not_change_a_read_thread_to_wait(self):
        thread = self._outbound_thread("read")
        item = {"id": "t1", "category": "read"}
        _apply_classification(LLMClient({}), [item], [thread], {})
        self.assertEqual(thread.category, "read")

    def test_cached_act_on_my_informational_message_is_forced_to_read(self):
        thread = self._outbound_thread("act")
        cache = {
            "t1": {
                "signature": thread_signature(thread),
                "context_fingerprint": classification_context_fingerprint({}),
                "prompt_version": LLMClient({}).prompt_version("classify"),
                "category": "act",
                "counterpart": "customer",
                "importance": "normal",
                "tags": ["要返信"],
                "decided_by": "llm",
                "confidence": "high",
                "reason": "AI の判断",
                "evidence": None,
            }
        }
        self.assertEqual(apply_classification_cache([thread], cache, {}), ["t1"])
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ai_direction_informational")
        self.assertTrue(thread.direction_guard_applied)
        self.assertIn("共有", thread.tags)
        self.assertNotIn("要返信", thread.tags)

    def test_rule_reason_code_survives_ai_direction_guard(self):
        thread = self._outbound_thread("act")
        thread.rule_category = "act"
        thread.rule_reason_code = "to_unanswered"
        thread.reason_code = "to_unanswered"
        _apply_classification(
            LLMClient({}), [{"id": "t1", "category": "act"}], [thread], {}
        )
        self.assertEqual(thread.category, "read")
        self.assertEqual(thread.reason_code, "ai_direction_informational")
        self.assertTrue(thread.direction_guard_applied)
        self.assertEqual(thread.rule_reason_code, "to_unanswered")
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "app": {"data_dir": tmp},
                "logging": {"dir": str(Path(tmp) / "logs")},
            }
            diag = outlook_diag.thread_decision_diag(
                thread,
                config,
                outlook_diag.get_salt(config),
                as_of="2026-11-11T09:00:00+09:00",
                ai_enabled=True,
                ai_applied=True,
            )
        self.assertEqual(diag["rule_reason_code"], "to_unanswered")
        self.assertEqual(diag["final_category"], "read")
        self.assertEqual(diag["sent_last_intent"], "informational")
        self.assertEqual(diag["unresolved_owner"], "none")
        self.assertTrue(diag["direction_guard_applied"])

    def test_ui_completion_candidate_is_false_when_last_message_is_mine(self):
        thread = self._outbound_thread("read")
        thread.closed_by_reply = True
        thread.rule_closed = True
        thread.rule_reason_code = "closing_outbound"
        thread.reason_code = "closing_outbound"
        thread.completion_direction = "outbound"
        thread.last_from = "自分"
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "app": {"data_dir": tmp},
                "logging": {"dir": str(Path(tmp) / "logs")},
            }
            diag = outlook_diag.thread_decision_diag(
                thread,
                config,
                outlook_diag.get_salt(config),
                as_of="2026-11-11T09:00:00+09:00",
            )
        self.assertTrue(diag["rule_closed"])
        self.assertFalse(diag["ui_completion_candidate"])

    def test_identity_change_invalidates_classification_cache(self):
        thread = self._outbound_thread("act")
        version = LLMClient({}).prompt_version("classify")
        config_a = {"identity": {"me_emails": ["me@example.invalid"], "me_names": ["自分"]}}
        config_b = {"identity": {"me_emails": ["me@example.invalid"], "me_names": ["別の名前"]}}
        entry = classification_entry(thread, version, config_a)
        self.assertNotEqual(
            classification_context_fingerprint(config_a),
            classification_context_fingerprint(config_b),
        )
        cache = {"t1": entry}
        self.assertEqual(apply_classification_cache([thread], cache, config_b), [])
        self.assertEqual(apply_classification_cache([thread], cache, config_a), ["t1"])

    def test_match_mode_change_invalidates_classification_cache(self):
        thread = self._outbound_thread("act")
        version = LLMClient({}).prompt_version("classify")
        config_domain = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "customer_match_mode": "domain",
                "customer_values": ["customer.example.invalid"],
            }
        }
        config_email = {
            "identity": {
                "me_emails": ["me@example.invalid"],
                "customer_match_mode": "email",
                "customer_values": ["person@customer.example.invalid"],
            }
        }
        self.assertNotEqual(
            classification_context_fingerprint(config_domain),
            classification_context_fingerprint(config_email),
        )
        entry = classification_entry(thread, version, config_domain)
        self.assertEqual(apply_classification_cache([thread], {"t1": entry}, config_email), [])
        self.assertEqual(apply_classification_cache([thread], {"t1": entry}, config_domain), ["t1"])

    def test_classify_rules_version_change_invalidates_classification_cache(self):
        thread = self._outbound_thread()
        config = {"identity": {"me_emails": ["me@example.invalid"]}}
        version = LLMClient(config).prompt_version("classify")
        entry = classification_entry(thread, version, config)
        cache = {"t1": entry}
        self.assertEqual(apply_classification_cache([thread], cache, config), ["t1"])
        with mock.patch.object(llm_tasks, "CLASSIFY_RULES_VERSION", "test-next"):
            self.assertEqual(apply_classification_cache([thread], cache, config), [])

    def test_thread_grouping_version_change_invalidates_classification_cache(self):
        thread = self._outbound_thread()
        config = {"identity": {"me_emails": ["me@example.invalid"]}}
        version = LLMClient(config).prompt_version("classify")
        entry = classification_entry(thread, version, config)
        cache = {"t1": entry}
        self.assertEqual(apply_classification_cache([thread], cache, config), ["t1"])
        with mock.patch.object(llm_tasks, "THREAD_GROUPING_VERSION", "test-next"):
            self.assertEqual(apply_classification_cache([thread], cache, config), [])

    def test_view_cache_from_old_identity_is_not_restored(self):
        thread = self._outbound_thread("read")
        thread.decided_by = "llm"
        thread.counterpart = "customer"
        config_a = {"identity": {"customer_values": ["old.example.invalid"]}}
        config_b = {"identity": {"customer_values": ["new.example.invalid"]}}
        view = {
            "threads": [thread.to_view()],
            "meta": {
                "prompt_versions": {"classify": LLMClient({}).prompt_version("classify")},
                "classification_context": classification_context_fingerprint(config_a),
            },
        }
        cache = load_classification_cache(view, config_b)
        self.assertEqual(apply_classification_cache([thread], cache, config_b), [])
        self.assertEqual(apply_classification_cache([thread], cache, config_a), ["t1"])

    def test_thread_decision_diag_has_no_content_and_marks_cache_and_ai(self):
        msg = MailMessage(
            id="ENTRY-SECRET",
            subject="社外秘の件名",
            sender_name="山田 太郎",
            sender_email="taro@example.invalid",
            to=["me@example.invalid"],
            received_at="2026-11-10T09:00:00+09:00",
            body="対応しました。社外秘の本文です。",
            folder="inbox",
            conversation_id="CONV-SECRET",
        )
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "app": {"data_dir": tmp},
                "logging": {"dir": str(Path(tmp) / "logs")},
                "identity": {"me_emails": ["me@example.invalid"], "me_names": ["自分"]},
            }
            thread = build_threads([msg], config, "2026-11-11T09:00:00+09:00")[0]
            salt = outlook_diag.get_salt(config)
            cached = outlook_diag.thread_decision_diag(
                thread,
                config,
                salt,
                as_of="2026-11-11T09:00:00+09:00",
                ai_enabled=True,
                cache_hit=True,
                ai_skip_reason=None,
                window_days=7,
            )
            applied = outlook_diag.thread_decision_diag(
                thread,
                config,
                salt,
                as_of="2026-11-11T09:00:00+09:00",
                ai_enabled=True,
                ai_applied=True,
                window_days=7,
            )
        self.assertTrue(cached["cache_hit"])
        self.assertFalse(cached["ai_applied"])
        self.assertFalse(applied["cache_hit"])
        self.assertTrue(applied["ai_applied"])
        self.assertEqual(cached["last_direction"], "in")
        self.assertEqual(cached["rule_reason_code"], "closing_inbound")
        self.assertEqual(cached["completion_direction"], "inbound")
        self.assertEqual(cached["conversation_id_presence"], "all")
        self.assertEqual(cached["folders_present"], ["inbox"])
        text = json.dumps(cached, ensure_ascii=False)
        for secret in (
            "社外秘",
            "山田",
            "taro@",
            "ENTRY-SECRET",
            "CONV-SECRET",
            "対応しました",
            "本文です",
            thread.id,
        ):
            self.assertNotIn(secret, text)


if __name__ == "__main__":
    unittest.main()
