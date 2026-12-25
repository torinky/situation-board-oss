#!/usr/bin/env python3
"""AI ハーネスの設定が、クライアント間でずれていないか検査する。

対象は OpenCode の設定、Claude Code の設定、MCP、サブエージェント、
共有スキル、外部スキルの固定情報である。
本文や秘密は出力しない。ずれた場所だけを出す。
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ("change-critic", "docs-auditor", "privacy-auditor", "windows-constraints-auditor")
REQUIRED_WATCH = (
    ".git/**",
    "dist/**",
    "build/**",
    "mock/dist/**",
    "site/**",
    "data/**",
    "logs/**",
    "**/.venv/**",
)
DANGEROUS_SHELL = ("git push", "git commit", "git reset", "git clean", "rm ", "del ", "rmdir ")


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    return value if isinstance(value, dict) else {}


def _frontmatter(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    data: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line and not line.startswith((" ", "\t", "#")):
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data, parts[2]


def skill_folder_hash(folder: Path) -> str:
    """skills-lock.json v2 の computedHash を、導入済みフォルダから計算する。"""
    files: list[tuple[bytes, bytes]] = []
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(folder).as_posix()
        if path.name == "metadata.json":
            continue
        if any(part in {".git", "__pycache__", "__pypackages__"} for part in path.relative_to(folder).parts):
            continue
        content = path.read_bytes()
        if b"\x00" not in content:
            content = content.replace(b"\r\n", b"\n")
        files.append((relative.encode("utf-8"), content))
    files.sort(key=lambda item: item[0])
    digest = hashlib.sha256()
    for relative, content in files:
        digest.update(relative)
        digest.update(b"\x00")
        digest.update(str(len(content)).encode("ascii"))
        digest.update(b"\x00")
        digest.update(content)
    return digest.hexdigest()


def _rule(permissions: list[Any], action: str, resource: str, effect: str) -> int:
    for index, item in enumerate(permissions):
        if not isinstance(item, dict):
            continue
        if (
            str(item.get("action")) == action
            and str(item.get("resource")) == resource
            and str(item.get("effect")) == effect
        ):
            return index
    return -1


def _shell_allows(permissions: list[Any]) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for index, item in enumerate(permissions):
        if isinstance(item, dict) and item.get("action") == "shell" and item.get("effect") == "allow":
            found.append((index, str(item.get("resource") or "")))
    return found


def _commands(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if isinstance(value, str):
        return [value]
    return []


def check_permissions(config: dict[str, Any], errors: list[str]) -> None:
    permissions = config.get("permissions")
    if not isinstance(permissions, list):
        errors.append("opencode.json: permissions が配列ではない")
        return
    shell_ask = _rule(permissions, "shell", "*", "ask")
    first_allow = _shell_allows(permissions)
    if shell_ask < 0:
        errors.append("opencode.json: shell * ask がない")
    elif first_allow and shell_ask > first_allow[0][0]:
        errors.append("opencode.json: shell * ask が shell 許可より後ろにある")
    if _rule(permissions, "external_directory", "*", "ask") < 0:
        errors.append("opencode.json: external_directory * ask がない")
    for name in ("site", "data", "logs"):
        if _rule(permissions, "read", f"{name}/**", "deny") < 0:
            errors.append(f"opencode.json: read {name}/** deny がない")
    for name in ("site", "data", "logs", "backups", "releases", "update", ".git"):
        if _rule(permissions, "edit", f"{name}/**", "deny") < 0:
            errors.append(f"opencode.json: edit {name}/** deny がない")
    for index, resource in first_allow:
        lower = resource.lower()
        for bad in DANGEROUS_SHELL:
            if bad in lower:
                errors.append(f"opencode.json: 危険な shell 許可がある: {resource}")
                break


def check_watcher(config: dict[str, Any], errors: list[str]) -> None:
    watcher = config.get("watcher")
    ignore = watcher.get("ignore") if isinstance(watcher, dict) else None
    if not isinstance(ignore, list):
        errors.append("opencode.json: watcher.ignore がない")
        return
    values = {str(item) for item in ignore}
    for item in REQUIRED_WATCH:
        if item not in values:
            errors.append(f"opencode.json: watcher.ignore に {item} がない")


def check_mcp(root: Path, errors: list[str]) -> None:
    opencode = _load_json(root / ".opencode" / "opencode.json")
    claude = _load_json(root / ".mcp.json")
    settings = _load_json(root / ".claude" / "settings.json")
    servers = (opencode.get("mcp") or {}).get("servers") if isinstance(opencode.get("mcp"), dict) else {}
    claude_servers = claude.get("mcpServers") if isinstance(claude.get("mcpServers"), dict) else {}
    if not isinstance(servers, dict) or not isinstance(claude_servers, dict):
        errors.append("MCP: サーバ定義を読めない")
        return
    if set(servers) != set(claude_servers):
        errors.append(f"MCP: サーバ名が一致しない: {sorted(servers)} != {sorted(claude_servers)}")
        return
    for name in sorted(servers):
        left = servers[name] if isinstance(servers[name], dict) else {}
        right = claude_servers[name] if isinstance(claude_servers[name], dict) else {}
        left_cmd = _commands(left.get("command"))
        right_cmd = _commands(right.get("command")) + _commands(right.get("args"))
        if left_cmd and right_cmd and left_cmd != right_cmd:
            errors.append(f"MCP {name}: 起動コマンドが一致しない")
        left_url = str(left.get("url") or "")
        right_url = str(right.get("url") or "")
        if left_url or right_url:
            if left_url != right_url:
                errors.append(f"MCP {name}: URL が一致しない")
    enabled = settings.get("enabledMcpjsonServers")
    if not isinstance(enabled, list) or set(enabled) != set(claude_servers):
        errors.append("Claude settings: enabledMcpjsonServers が .mcp.json と一致しない")


def check_agents(root: Path, errors: list[str]) -> None:
    for name in AGENTS:
        claude_path = root / ".claude" / "agents" / f"{name}.md"
        open_path = root / ".opencode" / "agents" / f"{name}.md"
        if not claude_path.is_file():
            errors.append(f"agent {name}: Claude 側がない")
            continue
        if not open_path.is_file():
            errors.append(f"agent {name}: OpenCode 側がない")
            continue
        claude_meta, claude_body = _frontmatter(claude_path)
        open_meta, open_body = _frontmatter(open_path)
        open_text = open_path.read_text(encoding="utf-8")
        if claude_meta.get("name") != name:
            errors.append(f"agent {name}: Claude の name が違う")
        if not claude_meta.get("description"):
            errors.append(f"agent {name}: Claude の description がない")
        if open_meta.get("description") != claude_meta.get("description"):
            errors.append(f"agent {name}: description が一致しない")
        tools = str(claude_meta.get("tools") or "")
        if "Bash" in tools:
            errors.append(f"agent {name}: Claude の読み取り専用エージェントに Bash がある")
        if open_meta.get("mode") != "subagent":
            errors.append(f"agent {name}: OpenCode の mode が subagent ではない")
        if not re.fullmatch(r"\d+", str(open_meta.get("steps") or "")):
            errors.append(f"agent {name}: OpenCode の steps がない")
        if "maxTurns" in open_meta or "tools" in open_meta:
            errors.append(f"agent {name}: OpenCode に旧形式の maxTurns/tools がある")
        permissions = open_meta.get("permissions")
        if not isinstance(permissions, list):
            # frontmatter の簡易解析では配列本文を拾わないため、本文から確認する。
            permissions = []
        if 'action: edit, resource: "*", effect: deny' not in open_text:
            errors.append(f"agent {name}: OpenCode の edit 全体拒否がない")
        if 'action: shell, resource: "*", effect: deny' not in open_text:
            errors.append(f"agent {name}: OpenCode の shell 全体拒否がない")
        if f"## 最初に読む" not in open_body:
            errors.append(f"agent {name}: 本文の見出しが足りない")


def check_skills(root: Path, errors: list[str]) -> None:
    skills_dir = root / ".claude" / "skills"
    if not skills_dir.is_dir():
        errors.append("skills: .claude/skills がない")
        return
    for path in sorted(skills_dir.glob("*/SKILL.md")):
        meta, _ = _frontmatter(path)
        name = path.parent.name
        if meta.get("name") != name:
            errors.append(f"skill {name}: name がディレクトリ名と違う")
        if not meta.get("description"):
            errors.append(f"skill {name}: description がない")
        lines = path.read_text(encoding="utf-8").count("\n") + 1
        if lines > 200:
            errors.append(f"skill {name}: 200行を超えている ({lines})")
    external = root / ".agents" / "skills" / "frontend-design" / "SKILL.md"
    if not external.is_file():
        errors.append("external skill: frontend-design がない")
    lock_path = root / "skills-lock.json"
    if not lock_path.is_file():
        errors.append("skills-lock.json がない")
    else:
        lock = _load_json(lock_path)
        item = (lock.get("skills") or {}).get("frontend-design") if isinstance(lock.get("skills"), dict) else None
        if not isinstance(item, dict):
            errors.append("skills-lock.json: frontend-design の固定情報がない")
        else:
            for key in ("source", "commit", "skillPath"):
                if not item.get(key):
                    errors.append(f"skills-lock.json: frontend-design の {key} がない")
            expected = item.get("computedHash")
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
                errors.append("skills-lock.json: frontend-design の computedHash がない")
            elif external.is_file():
                actual = skill_folder_hash(external.parent)
                if actual != expected:
                    errors.append("skills-lock.json: frontend-design の computedHash が一致しない")


def check_task_parity(root: Path, errors: list[str]) -> None:
    """既知の差の記録で、必須の操作や戻り先の欠落を承認したことにしない。"""
    try:
        expected = json.loads((root / "tests" / "task-parity.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        errors.append("task-parity.json: 操作の比較記録を読めない")
        return
    if not isinstance(expected, dict):
        errors.append("task-parity.json: 比較記録の形式が不正")
        return
    for screen, delta in expected.items():
        if not isinstance(delta, dict):
            errors.append("task-parity.json: 画面ごとの比較記録が不正")
            continue
        for kind, labels in delta.items():
            if (not isinstance(labels, list) or not labels or not all(isinstance(s, str) for s in labels)
                    or kind not in {"本体のみ", "モックのみ", "無効"}):
                errors.append(f"task-parity.json: {screen} の {kind} は既知の差にできない")
                continue
            for label in labels:
                if re.search(r"戻る|結び付ける|解除する|チケットを探す|個人タスクにする|チームで共有|"
                             r"完了してフラグ|完了を取り消す|投稿|コメント案|未記録|送信者|文面を修正|確認予定", label):
                    errors.append(f"task-parity.json: {screen} の必須操作を再確認する")


def check_repository(root: Path = ROOT) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    try:
        config = _load_json(root / ".opencode" / "opencode.json")
    except (OSError, ValueError) as exc:
        return [f"opencode.json: 読めない ({type(exc).__name__})"], warnings
    check_permissions(config, errors)
    check_watcher(config, errors)
    try:
        check_mcp(root, errors)
    except (OSError, ValueError) as exc:
        errors.append(f"MCP 設定: 読めない ({type(exc).__name__})")
    check_agents(root, errors)
    check_skills(root, errors)
    check_task_parity(root, errors)
    plugins = config.get("plugins")
    if not isinstance(plugins, list) or not plugins:
        errors.append("opencode.json: plugins がない")
    else:
        for plugin in plugins:
            if not re.search(r"@\d+\.\d+\.\d+", str(plugin)):
                errors.append(f"plugin: 版が固定されていない: {plugin}")
    if (root / ".opencode" / "skills" / "retrospective" / "SKILL.md").is_file() and not (
        root / ".claude" / "skills" / "retrospective"
    ).exists():
        warnings.append("retrospective: .claude/skills 側の入口がない")
    return errors, warnings


def main() -> int:
    errors, warnings = check_repository()
    for text in warnings:
        print(f"WARN: {text}")
    for text in errors:
        print(f"NG: {text}")
    if errors:
        print(f"NG: AI ハーネス検査に {len(errors)} 件の失敗がある")
        return 1
    print(f"OK: AI ハーネス検査 (警告 {len(warnings)} 件)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
