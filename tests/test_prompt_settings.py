"""プロンプト設定の合成、検証、保存、LLM への受け渡しを固定する。

会社固有の値やメール本文は使わない。すべて匿名の fixture で組み立てる。
"""

from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

from situation_board import config as config_module
from situation_board import prompt_settings, settings
from situation_board.ai_budget import estimate_tokens
from situation_board.llm import LLMClient

ROOT = Path(__file__).resolve().parent.parent
EXAMPLE = ROOT / "config" / "config.example.json"
SENTINEL = "SENTINEL_MAIL_BODY_7f2c"
PERSONA_IDS = ["pm", "member", "lead"]


class PromptSettingsTestCase(unittest.TestCase):
    """設定の土台と、設定を差し替える小さな道具。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.config = self._load()

    def _load(self) -> dict:
        # 明示したファイルだけを読む。site/config.json は混ぜない。
        config = config_module.load_config(EXAMPLE)
        config["_meta"]["root"] = str(self.root)
        config["_meta"]["user_config_path"] = str(self.root / "site" / "config.json")
        config["app"]["data_dir"] = str(self.root / "data")
        return config

    def _with_ai(self, **values):
        config = copy.deepcopy(self.config)
        config["ai"].update(values)
        return config

    def _validate_error(self, payload) -> str:
        with self.assertRaises(ValueError) as ctx:
            settings.validate_prompts(payload, self.config)
        return str(ctx.exception)


class PromptDefaultsTest(PromptSettingsTestCase):
    def test_defaults_are_pm_without_overrides(self):
        view = prompt_settings.view(self.config)
        self.assertEqual(view["persona"], "pm")
        self.assertEqual([item["id"] for item in view["personas"]], PERSONA_IDS)
        self.assertEqual(view["limits"], {
            "base": 12000,
            "persona": 4000,
            "extra": 2000,
            "aux": 1000,
            "total": 16000,
        })
        self.assertEqual(view["aux"], prompt_settings.DEFAULT_AUX_CONTINUE)
        self.assertEqual(view["aux_default"], prompt_settings.DEFAULT_AUX_CONTINUE)
        for task in view["tasks"]:
            self.assertEqual(task["base_override"], None)
            self.assertFalse(task["base_changed"])
            self.assertFalse(task["base_stale"])
            self.assertEqual(task["persona_mode"], "preset")
            self.assertEqual(task["persona_text"], "")
            self.assertEqual(task["extra"], "")
            self.assertTrue(task["implemented"])

    def test_six_implemented_tasks_and_two_not_implemented(self):
        view = prompt_settings.view(self.config)
        self.assertEqual(
            [item["id"] for item in view["tasks"]],
            ["classify", "daily", "weekly", "split", "split_action", "split_chain"],
        )
        self.assertEqual(len(view["tasks"]), 6)
        self.assertEqual(
            [item["id"] for item in view["not_implemented"]],
            ["annotate", "draft"],
        )
        in_use = {item["id"]: item["in_use"] for item in view["tasks"]}
        self.assertFalse(in_use["split"])
        self.assertTrue(all(value for key, value in in_use.items() if key != "split"))
        self.assertEqual(view["tasks"][0]["base_version"], "classify-v8")
        self.assertEqual(view["tasks"][1]["base_version"], "daily-v7")
        self.assertEqual(view["tasks"][2]["base_version"], "weekly-v8")
    def test_classify_v8_prompt_exposes_direction_open_items_and_notice(self):
        text = prompt_settings.load_prompt("classify-v8")
        for key in (
            "latest_outbound",
            "latest_received",
            "open_items",
            "owner",
            "notice",
        ):
            self.assertIn(key, text)
        self.assertNotIn("`notice`", prompt_settings.load_prompt("classify-v7"))

    def test_persona_presets_exist_only_for_persona_tasks(self):
        view = prompt_settings.view(self.config)
        tasks = {item["id"]: item for item in view["tasks"]}
        for task in ("classify", "daily", "weekly", "split"):
            presets = tasks[task]["persona_presets"]
            self.assertEqual(sorted(presets), sorted(PERSONA_IDS))
            for pid in PERSONA_IDS:
                self.assertTrue(presets[pid].strip(), f"{task}/{pid}")
            self.assertEqual(
                tasks[task]["persona_default"], presets["pm"]
            )
        for task in ("split_action", "split_chain"):
            self.assertEqual(
                tasks[task]["persona_presets"],
                {"pm": "", "member": "", "lead": ""},
            )
        self.assertEqual(tasks["classify"]["missing_keys"], [])


class PromptCompositionTest(PromptSettingsTestCase):
    def test_each_persona_changes_system_text_and_effective_id(self):
        systems = set()
        versions = set()
        for pid in PERSONA_IDS:
            config = self._with_ai(persona=pid)
            parts = prompt_settings.compose(config, "classify")
            preset = prompt_settings.persona_text(config, "classify", pid)
            self.assertTrue(preset.strip())
            self.assertIn(preset.strip(), parts.system)
            self.assertIn(f"+{pid}+preset:", parts.version)
            self.assertEqual(parts.persona_id, pid)
            self.assertEqual(parts.persona_mode, "preset")
            systems.add(parts.system)
            versions.add(parts.version)
        self.assertEqual(len(systems), 3)
        self.assertEqual(len(versions), 3)

    def test_custom_persona_replaces_preset(self):
        custom = "CUSTOM_PERSONA は対外調整を先に見る。"
        config = self._with_ai(
            persona="pm",
            prompt_overrides={"classify": {"persona": {"mode": "custom", "text": custom}}},
        )
        preset = prompt_settings.persona_text(config, "classify", "pm")
        parts = prompt_settings.compose(config, "classify")
        self.assertIn(custom, parts.system)
        self.assertNotIn(preset.strip(), parts.system)
        self.assertIn("+pm+custom:", parts.version)
        self.assertNotIn("+pm+preset:", parts.version)
        self.assertEqual(parts.persona_mode, "custom")
        self.assertEqual(parts.persona_text, custom)

    def test_extra_appends_after_persona_and_before_guard(self):
        extra = "EXTRA 指示として期限の候補を先に出す。"
        config = self._with_ai(
            persona="member",
            prompt_overrides={"daily": {"extra": extra}},
        )
        parts = prompt_settings.compose(config, "daily")
        preset = prompt_settings.persona_text(config, "daily", "member")
        guard = prompt_settings.view(config)["guard"]
        self.assertIn("## 追加指示", parts.system)
        self.assertIn(extra, parts.system)
        self.assertIn("+extra:" + prompt_settings.hash8(extra), parts.version)
        self.assertLess(parts.system.index(preset.strip()), parts.system.index(extra))
        self.assertLess(parts.system.index(extra), parts.system.index(guard))
        self.assertTrue(parts.system.endswith(guard))

    def test_aux_changes_continuation_text_not_system(self):
        aux = "AUX 続きは最終 JSON だけを返す。"
        self.assertEqual(
            prompt_settings.aux_continue(self.config),
            prompt_settings.DEFAULT_AUX_CONTINUE,
        )
        config = self._with_ai(prompt_aux={"continue": aux})
        parts = prompt_settings.compose(config, "classify")
        self.assertEqual(parts.aux, aux)
        self.assertNotIn(aux, parts.system)
        self.assertEqual(prompt_settings.view(config)["aux"], aux)
        self.assertEqual(LLMClient(config).aux_continue, aux)

    def test_blank_aux_falls_back_to_default_continuation(self):
        config = self._with_ai(prompt_aux={"continue": "   "})
        self.assertEqual(
            prompt_settings.aux_continue(config),
            prompt_settings.DEFAULT_AUX_CONTINUE,
        )


class PromptEffectiveIdTest(PromptSettingsTestCase):
    def test_same_config_gives_same_id(self):
        first = prompt_settings.compose(copy.deepcopy(self.config), "classify")
        second = prompt_settings.compose(copy.deepcopy(self.config), "classify")
        self.assertEqual(first.version, second.version)
        self.assertEqual(first.system, second.system)
        view = prompt_settings.view(copy.deepcopy(self.config))
        self.assertEqual(view["tasks"][0]["effective_version"], first.version)

    def test_persona_and_extra_change_id(self):
        base = prompt_settings.compose(self.config, "classify").version
        persona = self._with_ai(persona="lead")
        extra = self._with_ai(
            prompt_overrides={"classify": {"extra": "短い追加指示"}}
        )
        self.assertNotEqual(base, prompt_settings.compose(persona, "classify").version)
        self.assertNotEqual(base, prompt_settings.compose(extra, "classify").version)
        self.assertNotEqual(
            prompt_settings.compose(persona, "classify").version,
            prompt_settings.compose(extra, "classify").version,
        )

    def test_applied_base_override_changes_text_and_id(self):
        override_text = 'BASE_OVERRIDE では {"threads": []} だけを返す。'
        version = prompt_settings.base_version(self.config, "classify")
        config = self._with_ai(
            prompt_overrides={
                "classify": {"base": {"version": version, "text": override_text}}
            }
        )
        state = prompt_settings.base_state(config, "classify")
        self.assertTrue(state["applied"])
        self.assertFalse(state["stale"])
        parts = prompt_settings.compose(config, "classify")
        self.assertTrue(parts.base_applied)
        self.assertIn(override_text, parts.system)
        self.assertNotIn("TASK: classify", parts.system)
        self.assertIn("+base:", parts.version)
        self.assertNotEqual(
            parts.version, prompt_settings.compose(self.config, "classify").version
        )
        self.assertEqual(
            prompt_settings.task_view(config, "classify")["effective_version"],
            parts.version,
        )

    def test_stale_base_override_is_reported_and_not_applied(self):
        stale_text = "STALE_BASE は適用しない。"
        config = self._with_ai(
            prompt_overrides={
                "classify": {
                    "base": {"version": "classify-v5", "text": stale_text}
                }
            }
        )
        state = prompt_settings.base_state(config, "classify")
        self.assertTrue(state["stale"])
        self.assertFalse(state["applied"])
        parts = prompt_settings.compose(config, "classify")
        self.assertTrue(parts.base_stale)
        self.assertFalse(parts.base_applied)
        self.assertNotIn(stale_text, parts.system)
        self.assertNotIn("+base:", parts.version)
        self.assertEqual(
            parts.version,
            prompt_settings.compose(self.config, "classify").version,
        )
        view = prompt_settings.task_view(config, "classify")
        self.assertTrue(view["base_stale"])
        self.assertFalse(view["base_changed"])
        self.assertEqual(view["base_override"]["version"], "classify-v5")
        self.assertEqual(view["base_override"]["text"], stale_text)


class PromptContractTest(PromptSettingsTestCase):
    def test_required_keys_are_per_task(self):
        expected = {
            "classify": ["threads"],
            "daily": ["bullets", "headline"],
            "weekly": ["bullets", "headline"],
            "split": ["splits"],
            "split_action": ["results"],
            "split_chain": ["chain_completed", "units"],
        }
        for task, keys in expected.items():
            self.assertEqual(prompt_settings.required_keys(task), keys)
            self.assertEqual(prompt_settings.missing_keys(task, ""), keys)

    def test_missing_key_is_detected_and_all_keys_pass(self):
        for task, keys in prompt_settings.REQUIRED_KEYS.items():
            text = " ".join(f'"{key}"' for key in keys)
            self.assertEqual(prompt_settings.required_keys(task), sorted(keys))
            self.assertEqual(prompt_settings.missing_keys(task, text), [])
        self.assertEqual(
            prompt_settings.missing_keys("split_action", '"results"'),
            [],
        )
        self.assertEqual(
            prompt_settings.missing_keys(
                "split_action",
                '"action_needed" "who_acts" "kind"',
                "split-action-v1",
            ),
            ["reason"],
        )
        self.assertEqual(
            prompt_settings.missing_keys("daily", '"headline" だけ'),
            ["bullets"],
        )


class PromptValidationTest(PromptSettingsTestCase):
    def _valid_payload(self) -> dict:
        return {
            "persona": "member",
            "tasks": [
                {
                    "id": "classify",
                    "base": {
                        "version": prompt_settings.base_version(self.config, "classify"),
                        "text": '入力の {"threads": []} をそのまま返す。',
                    },
                    "extra": "追加の指示。",
                },
                {
                    "id": "daily",
                    "persona": {"mode": "custom", "text": "要処置を厳しく見る。"},
                },
            ],
            "aux": "続きは JSON だけを返す。",
        }

    def test_valid_payload_is_accepted(self):
        result = settings.validate_prompts(self._valid_payload(), self.config)
        self.assertEqual(result["persona"], "member")
        self.assertEqual(result["prompt_aux"], {"continue": "続きは JSON だけを返す。"})
        overrides = result["prompt_overrides"]
        self.assertEqual(
            overrides["classify"]["base"]["version"],
            prompt_settings.base_version(self.config, "classify"),
        )
        self.assertEqual(overrides["classify"]["extra"], "追加の指示。")
        self.assertEqual(
            overrides["daily"]["persona"],
            {"mode": "custom", "text": "要処置を厳しく見る。"},
        )

    def test_persona_is_rejected_for_tasks_without_persona(self):
        with self.assertRaises(ValueError) as raised:
            settings.validate_prompts(
                {
                    "persona": "pm",
                    "tasks": [
                        {
                            "id": "split_action",
                            "persona": {"mode": "custom", "text": "要処置を厳しく見る。"},
                        }
                    ],
                },
                self.config,
            )
        self.assertEqual(str(raised.exception), "prompt_persona_unsupported")

    def test_unknown_persona_and_task_are_rejected(self):
        self.assertEqual(
            self._validate_error(
                {"persona": "boss", "tasks": []}
            ),
            "prompt_persona",
        )
        self.assertEqual(
            self._validate_error(
                {"persona": "pm", "tasks": [{"id": "annotate"}]}
            ),
            "prompt_task_id",
        )
        self.assertEqual(
            self._validate_error({"persona": "pm", "tasks": "classify"}),
            "prompt_tasks",
        )

    def test_wrong_base_version_is_rejected(self):
        payload = {
            "persona": "pm",
            "tasks": [
                {
                    "id": "classify",
                    "base": {"version": "classify-v5", "text": '"threads"'},
                }
            ],
        }
        self.assertEqual(self._validate_error(payload), "prompt_base_stale")

    def test_missing_required_keys_is_rejected(self):
        payload = {
            "persona": "pm",
            "tasks": [
                {
                    "id": "classify",
                    "base": {
                        "version": prompt_settings.base_version(self.config, "classify"),
                        "text": "キーのない文。",
                    },
                }
            ],
        }
        self.assertEqual(self._validate_error(payload), "prompt_contract:threads")

        payload["tasks"][0] = {
            "id": "daily",
            "base": {
                "version": prompt_settings.base_version(self.config, "daily"),
                "text": '"headline" だけ',
            },
        }
        self.assertEqual(self._validate_error(payload), "prompt_contract:bullets")

    def test_control_characters_are_rejected(self):
        cases = [
            {"persona": "pm", "tasks": [{"id": "classify", "extra": "a\x00b"}]},
            {
                "persona": "pm",
                "tasks": [
                    {
                        "id": "classify",
                        "base": {
                            "version": prompt_settings.base_version(self.config, "classify"),
                            "text": '"threads"\x07',
                        },
                    }
                ],
            },
            {"persona": "pm", "tasks": [], "aux": "a\x07b"},
            {
                "persona": "pm",
                "tasks": [{"id": "daily", "persona": {"mode": "custom", "text": "a\x07b"}}],
            },
        ]
        for payload in cases:
            self.assertEqual(self._validate_error(payload), "prompt_control")

    def test_over_limit_layers_are_rejected(self):
        version = prompt_settings.base_version(self.config, "classify")
        cases = [
            (
                {
                    "persona": "pm",
                    "tasks": [
                        {
                            "id": "classify",
                            "base": {"version": version, "text": '"threads"' + "a" * 12000},
                        }
                    ],
                },
                "prompt_base_length",
            ),
            (
                {
                    "persona": "pm",
                    "tasks": [
                        {"id": "daily", "persona": {"mode": "custom", "text": "a" * 4001}}
                    ],
                },
                "prompt_persona_length",
            ),
            (
                {"persona": "pm", "tasks": [{"id": "classify", "extra": "a" * 2001}]},
                "prompt_extra_length",
            ),
            (
                {"persona": "pm", "tasks": [], "aux": "a" * 1001},
                "prompt_aux_length",
            ),
        ]
        for payload, reason in cases:
            self.assertEqual(self._validate_error(payload), reason)

    def test_total_over_limit_is_rejected(self):
        # base 11996 + persona 3999 + extra 1900 + aux 900 > 16000。
        payload = {
            "persona": "pm",
            "tasks": [
                {
                    "id": "classify",
                    "base": {
                        "version": prompt_settings.base_version(self.config, "classify"),
                        "text": '"threads"' + "a" * 11985,
                    },
                    "persona": {"mode": "custom", "text": "b" * 3999},
                    "extra": "c" * 1900,
                }
            ],
            "aux": "d" * 900,
        }
        self.assertEqual(self._validate_error(payload), "prompt_total")


class PromptConfigWriteTest(PromptSettingsTestCase):
    def test_merge_preserves_other_ai_keys_and_creates_backup(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True)
        original = {
            "ai": {
                "base_url": "https://local.example.invalid/v1",
                "model": "fixture-model",
                "api_key_env": "FIXTURE_KEY_ENV",
                "cache_days": 3,
            },
            "workflow": {"draft_enabled": True},
        }
        path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
        before = path.read_bytes()

        payload = {
            "persona": "lead",
            "tasks": [{"id": "daily", "extra": "短い追加指示"}],
            "aux": "続きだけ",
        }
        updates = {"ai": settings.validate_prompts(payload, self.config)}
        settings.write_user_config(path, updates)

        saved = json.loads(path.read_text(encoding="utf-8"))
        ai = saved["ai"]
        self.assertEqual(ai["base_url"], "https://local.example.invalid/v1")
        self.assertEqual(ai["model"], "fixture-model")
        self.assertEqual(ai["api_key_env"], "FIXTURE_KEY_ENV")
        self.assertEqual(ai["cache_days"], 3)
        self.assertEqual(ai["persona"], "lead")
        self.assertEqual(
            ai["prompt_overrides"], {"daily": {"extra": "短い追加指示"}}
        )
        self.assertEqual(ai["prompt_aux"], {"continue": "続きだけ"})
        self.assertTrue(saved["workflow"]["draft_enabled"])

        backup = path.with_name(path.name + ".bak")
        self.assertTrue(backup.is_file())
        self.assertEqual(backup.read_bytes(), before)


class PromptLLMIntegrationTest(PromptSettingsTestCase):
    def test_custom_prompt_changes_version_and_system_tokens(self):
        default_client = LLMClient(copy.deepcopy(self.config))
        default_parts = prompt_settings.compose(default_client.config, "classify")
        self.assertEqual(
            default_client.prompt_version("classify"), default_parts.version
        )
        expected = int(estimate_tokens(default_parts.system) * default_client.token_factor) + 8
        self.assertEqual(default_client.system_tokens("classify"), expected)

        extra = "追加指示として、期限の候補を本文の引用付きで出す。" * 20
        config = self._with_ai(
            persona="lead",
            prompt_overrides={"classify": {"extra": extra}},
            prompt_aux={"continue": "続きは JSON だけ。"},
        )
        custom_client = LLMClient(config)
        custom_parts = prompt_settings.compose(custom_client.config, "classify")
        self.assertEqual(custom_client.prompt_version("classify"), custom_parts.version)
        self.assertIn(extra, custom_parts.system)
        self.assertNotEqual(
            custom_client.prompt_version("classify"),
            default_client.prompt_version("classify"),
        )
        self.assertGreater(
            custom_client.system_tokens("classify"),
            default_client.system_tokens("classify"),
        )
        expected_custom = int(estimate_tokens(custom_parts.system) * custom_client.token_factor) + 8
        self.assertEqual(custom_client.system_tokens("classify"), expected_custom)
        # 生成とトークン概算だけで、ネットワークは呼ばない。
        self.assertEqual(custom_client.calls, 0)
        self.assertEqual(custom_client.successes, 0)
        self.assertEqual(custom_client.failures, 0)


class PromptPrivacyTest(PromptSettingsTestCase):
    def test_view_and_saved_config_do_not_expose_mail_bodies(self):
        config = copy.deepcopy(self.config)
        config["mails"] = [{"subject": SENTINEL, "body": SENTINEL}]
        config["threads"] = [{"excerpt": SENTINEL}]

        view_text = json.dumps(prompt_settings.view(config), ensure_ascii=False)
        self.assertNotIn(SENTINEL, view_text)

        result = settings.validate_prompts(
            {"persona": "pm", "tasks": [], "aux": ""}, config
        )
        self.assertNotIn(SENTINEL, json.dumps(result, ensure_ascii=False))

        path = Path(config["_meta"]["user_config_path"])
        settings.write_user_config(path, {"ai": result})
        self.assertNotIn(SENTINEL, path.read_text(encoding="utf-8"))


class SettingsCoverageTest(PromptSettingsTestCase):
    def test_view_includes_identity_connection_ai_and_logging_without_key(self):
        config = copy.deepcopy(self.config)
        config["ai"]["api_key"] = SENTINEL
        view = settings.settings_view(config)
        self.assertIn("identity", view)
        self.assertIn("connection", view)
        self.assertIn("ai", view)
        self.assertIn("logging", view)
        self.assertEqual(view["ai"]["key_source"], "file")
        self.assertNotIn(SENTINEL, json.dumps(view, ensure_ascii=False))

    def test_identity_allows_many_domains_to_one_label(self):
        value = {
            "me": {"addresses": ["ME@example.invalid"], "names": ["自分"]},
            "team": {"addresses": ["member@example.invalid"], "names": ["部下B"]},
            "internal": {"addresses": ["internal.example.invalid"], "names": ["社内"]},
            "customer": {
                "addresses": ["customer-a.example.invalid", "customer-b.example.invalid"],
                "names": ["顧客A", "顧客A"],
            },
            "partner": {"addresses": [], "names": []},
        }
        result = settings.validate_identity(value)
        self.assertEqual(result["me_emails"], ["me@example.invalid"])
        self.assertEqual(result["customer_values"], [
            "customer-a.example.invalid",
            "customer-b.example.invalid",
        ])
        self.assertEqual(result["customer_names"], ["顧客A", "顧客A"])
        self.assertEqual(result["customer_match_mode"], "domain")
        self.assertEqual(result["internal_match_mode"], "domain")
        self.assertNotIn("me_match_mode", result)
        self.assertNotIn("internal_domain", result)
        self.assertEqual(result["internal_values"], ["internal.example.invalid"])

    def test_identity_rejects_duplicate_domain_and_empty_label(self):
        value = {
            "me": {"addresses": [], "names": []},
            "team": {"addresses": [], "names": []},
            "internal": {"addresses": ["same.example.invalid"], "names": ["社内"]},
            "customer": {"addresses": ["same.example.invalid"], "names": ["顧客A"]},
            "partner": {"addresses": [], "names": []},
        }
        with self.assertRaises(ValueError):
            settings.validate_identity(value)
        value["customer"] = {"addresses": ["other.example.invalid"], "names": [""]}
        with self.assertRaises(ValueError):
            settings.validate_identity(value)
        value["customer"] = {"addresses": ["one.example.invalid"], "names": []}
        with self.assertRaises(ValueError):
            settings.validate_identity(value)

    def test_connection_ai_logging_validation(self):
        connection = settings.validate_connection({
            "outlook": False,
            "port": 9000,
            "calendar": True,
            "count_tentative": True,
        })
        self.assertFalse(connection["sources"]["outlook"]["enabled"])
        self.assertEqual(connection["app"]["port"], 9000)
        with self.assertRaises(ValueError):
            settings.validate_connection({"outlook": True, "port": 0, "calendar": False, "count_tentative": False})

        ai = settings.validate_ai({
            "enabled": True,
            "base_url": "https://local.example.invalid/v1",
            "model": "fixture-model",
            "timeout": 30,
            "key_source": "env",
            "key_env": "FIXTURE_KEY_ENV",
        }, self.config)
        self.assertEqual(ai["api_key"], "")
        self.assertEqual(ai["api_key_env"], "FIXTURE_KEY_ENV")
        with self.assertRaises(ValueError):
            settings.validate_ai({"enabled": True, "base_url": "ftp://x", "model": "m", "timeout": 30, "key_source": "none"}, self.config)

        self.assertEqual(settings.validate_logging({"retention_days": 90}), {"retention_days": 90})
        with self.assertRaises(ValueError):
            settings.validate_logging({"retention_days": 0})

    def test_save_settings_writes_all_sections_and_preserves_unrelated_keys(self):
        path = Path(self.config["_meta"]["user_config_path"])
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({
            "ai": {"cache_days": 3, "unrelated": "keep"},
            "workflow": {"draft_enabled": True},
        }), encoding="utf-8")
        view = settings.settings_view(self.config)
        payload = {
            "categories": view["categories"],
            "workday": view["workday"],
            "effort_models": view["effort_models"],
            "prompts": {"persona": "member", "tasks": [], "aux": ""},
            "identity": {
                "me": {"addresses": ["me@example.invalid"], "names": ["自分"]},
                "team": {"addresses": [], "names": []},
                "internal": {"addresses": ["internal.example.invalid"], "names": ["社内"]},
                "customer": {"addresses": ["customer.example.invalid"], "names": ["顧客A"]},
                "partner": {"addresses": [], "names": []},
            },
            "connection": {
                "outlook": False,
                "port": 9001,
                "calendar": True,
                "count_tentative": True,
            },
            "ai": {
                "enabled": True,
                "base_url": "https://local.example.invalid/v1",
                "model": "fixture-model",
                "timeout": 30,
                "key_source": "env",
                "key_env": "FIXTURE_KEY_ENV",
            },
            "logging": {"retention_days": 90},
        }
        result = settings.save_settings(self.config, payload)
        self.assertEqual(result["connection"]["port"], 9001)
        self.assertEqual(result["logging"]["retention_days"], 90)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["app"]["port"], 9001)
        self.assertFalse(saved["sources"]["outlook"]["enabled"])
        self.assertTrue(saved["sources"]["outlook_calendar"]["count_tentative"])
        self.assertEqual(saved["identity"]["customer_values"], ["customer.example.invalid"])
        self.assertEqual(saved["ai"]["persona"], "member")
        self.assertEqual(saved["ai"]["model"], "fixture-model")
        self.assertEqual(saved["ai"]["cache_days"], 3)
        self.assertEqual(saved["ai"]["unrelated"], "keep")
        self.assertEqual(saved["logging"]["retention_days"], 90)
        self.assertTrue(saved["workflow"]["draft_enabled"])


if __name__ == "__main__":
    unittest.main()
