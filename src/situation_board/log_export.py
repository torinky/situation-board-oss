"""旧版の記録も持ち帰り時に再構成する。未知のキーと自由文は出さない。"""

from __future__ import annotations

import json
import math
import re

# 入れ子の動的キーも値と同様に検査する。個人の識別子は対象にしない。
_GROUPS = frozenset(
    """
summary checks details counts stages quality metrics meta errors features ai tasks prompt_versions
privacy sources audit folders totals last_setup last_update last_startup last_window last_mail last_ai
last_config last_doctor last_shutdown os python com mcp shared permissions app_data outlook calendar
daily weekly brief classify split load thread build settings refresh mail ticket archive cache
progress last fallback_reasons hidden_reason_codes locks panels scheduler missing_sections organize
errors_by_code by_category by_source by_reason usage status_counts decision_counts rule_counts
source_counts match_modes categories effort tokens requests failures timing diagnostics ai_tasks
workday organize mail_cache changes resolved checks_by_id phase_times timings mail_load locks_total
""".split()
)
_NUMBERS = frozenset(
    """
schema schema_version duration_ms elapsed_ms latency_ms wait_ms waited_ms ai_ms total_ms uptime_s timeout_seconds
item_count message_count thread_count folder_count folder_path_count window_days days messages threads
act wait read action brief weekly split schedule hidden unknown total kept scanned skipped selected
returned loaded inserted updated deleted unchanged indexed empty unread calls attempts retries cache_hits
cache_misses successes failures errors warnings go warn nogo fail skip ok count zero_panels hits limit
offset query_length field_count scope_count search_deferred composition_guard ai_used ai_fallback
ai_available enabled cache_used manual job_id index revision active timeout locked ready available
links conversation_id_match parent_missing parent_other_thread classified_total classified_team
team_emails_count team_names_count backup_created missing_keys_count unknown_keys_count rollback_available
second_instance existing_process window_opened setup_ok window_ok mail_ok ai_ok update_ok rollback_ok
content_logged content_included time_capped has_more elapsed_seconds budget_ms fallback chunk_count
input_tokens output_tokens prompt_tokens completion_tokens total_tokens prompt_chars context_length
input_chars output_chars max_tokens token_budget input_budget response_ms attempts_failed successes
total failed skipped_count visible excluded excluded_count candidates copied_files pywin32_available
limit_reached folder_limit folder_index remaining folders_done folders_total folder_setup_done
state_slow build_slow max_wait_ms wait_total_ms longest_ms user_action hidden_count size first_run
thread build classify load save summarize settings refresh weekly daily mail cache archive parse
open_mail open_event triage triage_bulk logs_bundle update_check refresh_start app_start app_stop
has_entry_id has_store_id has_conversation_id has_in_reply_to has_references has_internet_message_id
is_read is_sent body_length subject_length received sent folders account_count messages_kept
sample_count input_count output_count task_count omitted partial archive_total archive_messages
archive_threads search filter visible_count failed_count kept_count truncated content_chars
""".split()
)
_CODES = frozenset(
    """
cpu_sample archive_failed worker_failed item_error
ok warn fail skip failed error unknown none partial empty enabled disabled fallback skipped unavailable
cached stale loading pending started finished success ready missing running go nogo no_go normal
GO WARN NO-GO Windows windows x64 x86 amd64 AMD64 embedded shared copied bundled existing reused
standalone client-setup development installed python system shared_python packaged user manual
startup_prepare not_running same_version version_mismatch shutdown_requested stopped opened closed
window_opened window_closed heartbeat_timeout server_stopped restart_failed restart_timeout
launcher_missing current_missing launcher_busy server_start_failed window_failed shutdown_failed
server launch launcher startup shutdown app window cli build serve demo dummy auto outlook calendar mail
cache ai rule rules summary daily brief weekly split ticket search classify classification triage
team personal inbox sent sent_items archive custom selected all other root act wait read hidden
ACT WAIT READ fts5 like relevance newest due issue task settings schedule organizer organize refresh
start load save collect load_mail open_mail open_event thread thread_decision thread_decisions_summary
thread_hidden_summary reply_link_summary collect_error archive_collect outlook_worker first_run
browser client_error lock_wait doctor search_filter search_ime refresh_start settings_open settings_apply
settings_apply_failed settings_reset update_check update_apply update_notice logs_bundle about tracker_account
thread_triage triage_bulk triage_bulk_undo thread_effort sender_rule usage_write_failed outlook_account
airgap.setup airgap.update airgap.startup airgap.window airgap.mail airgap.ai airgap.config
airgap.doctor airgap.shutdown app_data outlook_classic com mcp permissions redmine gitlab launcher
outlook_not_running access_denied item_not_found com_timeout com_error unsupported_platform
unreachable reminder invalid bad_response storage stale busy identity linked changed
target fields read_failed auth forbidden timeout network response projects input_too_large
context_length context_overflow request_too_large timeout_seconds no_messages no_input no_data
missing_key ai_disabled ai_unavailable invalid_json empty_response invalid_response invalid_output
connection_error connection_refused timeout http_error http_400 http_403 http_429 http_500 not_found
OSError ValueError KeyError TimeoutError RuntimeError PermissionError FileNotFoundError SourceError
""".split()
)
_LABELS = frozenset(
    """
name id role kind event reason code reason_code status result source started_from profile runtime
python_mode method stage task mode service provider category action sort index_mode index_state
brief_status weekly_status error error_code fallback_reason fallback_reasons hidden_reason_codes
com_error operation notice_cause arch
""".split()
)
_DATES = frozenset(
    "ts generated_at as_of started_at finished_at created_at updated_at completed_at".split()
)
_VERSIONS = frozenset(
    "app_version version release python_version pywin32_version build from_version to_version current_before current_after".split()
)
_HASHES = frozenset("path_hash config_hash session run_id".split())


def _clean(value, key="", depth=0):
    if key in {"reduced_motion", "animations_enabled", "done"}:
        return value if isinstance(value, bool) else None
    if key in {"server_cpu_ms", "worker_cpu_ms", "thread_cpu_ms", "load_wait", "load_mail",
               "load_mail_cache", "load_calendar", "stored", "item_offset", "cycle", "total_folders", "pending"}:
        return value if type(value) is int and 0 <= value < 10**10 else None
    if depth > 12:
        return None
    if isinstance(value, dict) and (not key or key in _GROUPS):
        out = {}
        for name, item in value.items():
            result = _clean(item, name, depth + 1)
            if result is not None:
                out[name] = result
        return out
    if isinstance(value, list) and key in _GROUPS:
        items = (_clean(v, key, depth + 1) for v in value[:500])
        return [v for v in items if v is not None]
    if (
        key in _NUMBERS
        and isinstance(value, (int, float))
        and -(10**10) < value < 10**10
        and math.isfinite(value)
    ):
        return value
    if not isinstance(value, str):
        return None
    if key in _LABELS and value in _CODES:
        return value
    if key in _DATES and re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-][0-9]{2}:[0-9]{2})?",
        value,
    ):
        return value
    if key in _VERSIONS and re.fullmatch(r"[0-9]{1,6}(?:\.[0-9]{1,6}){0,3}", value):
        return value
    if key in _HASHES and re.fullmatch(r"(?:[a-f0-9]{8,64}|hash-[0-9]{4})", value):
        return value
    if key in {"brief", "weekly", "daily", "classify", "split"} and re.fullmatch(
        r"(?:daily|weekly|classify|split|brief)-v[0-9]{1,4}", value
    ):
        return value
    if key == "detail" and value.startswith("%USERPROFILE%"):
        return "%USERPROFILE%"
    return None


def project(data):
    return _clean(data) if isinstance(data, dict) else {}


def encode(filename, text):
    if filename == "app.log":
        # 例外文や過去のリクエスト URL は集計に含めない。
        result = []
        for level in ("WARNING", "ERROR", "CRITICAL"):
            count = len(re.findall(r"(?m)^.*?\b" + level + r"\b", text))
            result.append(f"{level} {count}\n")
        return "".join(result).encode()
    multi = filename.endswith(".jsonl")
    rows = []
    for line in text.splitlines() if multi else [text]:
        try:
            row = project(json.loads(line))
        except (ValueError, RecursionError):
            continue
        if row:
            rows.append(json.dumps(row, ensure_ascii=False))
    if not rows:
        return b"" if multi else b"{}"
    return ("\n".join(rows) + "\n").encode("utf-8")
