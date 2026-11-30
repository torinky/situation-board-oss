"""MCP サーバの最小クライアント。

外部ライブラリを足さず、stdio の JSON-RPC だけで initialize と
tools/list を確認する。ツールの実行は v0.1 では行わない。
仕様: https://modelcontextprotocol.io/specification/2025-06-18/basic
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from .config import expand, is_windows, repo_root


class McpError(RuntimeError):
    def __init__(self, code: str, detail: str | None = None):
        super().__init__(detail or code)
        self.code = code
        self.detail = detail


def mcp_config_candidates(config: dict[str, Any]) -> list[Path]:
    env = config.get("environment", {}) if isinstance(config.get("environment"), dict) else {}
    paths: list[Path] = []
    raw = env.get("mcp_config")
    if raw:
        paths.append(Path(str(raw)))
    edgeai = env.get("edgeai_home")
    if edgeai:
        home = Path(str(edgeai))
        paths.extend([home / "mcp.json", home / "cline_mcp_settings.json"])
    paths.extend(
        [
            repo_root() / "site" / "mcp.json",
            repo_root() / "config" / "mcp.json",
        ]
    )
    # VS Code のユーザー設定。client-setup は mcp.json をここへ置くことがある。
    appdata = os.environ.get("APPDATA")
    if appdata:
        user_dir = Path(appdata) / "Code" / "User"
        paths.extend([user_dir / "mcp.json", user_dir / "cline_mcp_settings.json"])
    userprofile = os.environ.get("USERPROFILE")
    if userprofile:
        paths.append(Path(userprofile) / ".cline" / "mcp.json")
    paths.extend(
        [
            Path.home() / ".config" / "Code" / "User" / "mcp.json",
            Path.home() / ".config" / "Code" / "User" / "cline_mcp_settings.json",
        ]
    )
    return paths


def load_mcp_servers(config: dict[str, Any]) -> tuple[Path | None, dict[str, Any]]:
    for path in mcp_config_candidates(config):
        if not path.is_file():
            continue
        try:
            with path.open("r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue
        servers = data.get("servers") or data.get("mcpServers") or {}
        if isinstance(servers, dict):
            expanded = expand(servers)
            return path, expanded
    return None, {}


def _reader(stream: Any, out: queue.Queue[str]) -> None:
    try:
        for line in stream:
            out.put(line)
    except Exception:
        return


def _send(proc: subprocess.Popen[str], payload: dict[str, Any]) -> None:
    assert proc.stdin is not None
    proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
    proc.stdin.flush()


def _wait_for(proc: subprocess.Popen[str], out: queue.Queue[str], request_id: int, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        remaining = max(0.05, deadline - time.monotonic())
        try:
            line = out.get(timeout=remaining)
        except queue.Empty:
            break
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(msg, dict):
            continue
        if msg.get("id") == request_id:
            if "error" in msg:
                err = msg.get("error") or {}
                raise McpError("bad_response", str(err.get("message") or err)[:200])
            return msg
    if proc.poll() is not None:
        raise McpError("bad_response", f"MCP サーバが終了した (exit={proc.returncode})")
    raise McpError("timeout", f"{timeout:.1f}秒で応答がない")


def _command_parts(cfg: dict[str, Any]) -> list[str]:
    command = cfg.get("command")
    if not command:
        raise McpError("bad_config", "command がない")
    args = cfg.get("args") or []
    if not isinstance(args, list):
        raise McpError("bad_config", "args が配列ではない")
    parts = [str(command), *[str(a) for a in args]]
    return parts


def probe_server(name: str, cfg: dict[str, Any], timeout: float = 6.0) -> dict[str, Any]:
    started = time.monotonic()
    if not isinstance(cfg, dict):
        return {"name": name, "status": "skip", "tools": 0, "error": "bad_config"}
    if str(cfg.get("type") or "stdio") != "stdio":
        return {"name": name, "status": "skip", "tools": 0, "error": "not_stdio"}
    try:
        parts = _command_parts(cfg)
    except McpError as exc:
        return {"name": name, "status": "nogo", "tools": 0, "error": exc.code}

    env = os.environ.copy()
    extra_env = cfg.get("env") or {}
    if isinstance(extra_env, dict):
        env.update({str(k): str(v) for k, v in extra_env.items()})
    env.setdefault("PYTHONUNBUFFERED", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")

    creationflags = 0
    if is_windows():
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    proc: subprocess.Popen[str] | None = None
    try:
        proc = subprocess.Popen(
            parts,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            env=env,
            creationflags=creationflags,
        )
        out: queue.Queue[str] = queue.Queue()
        assert proc.stdout is not None
        threading.Thread(target=_reader, args=(proc.stdout, out), daemon=True).start()

        _send(
            proc,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "situation-board", "version": "0.1.0"},
                },
            },
        )
        init = _wait_for(proc, out, 1, timeout)
        server_info = (init.get("result") or {}).get("serverInfo") or {}
        _send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        _send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        listed = _wait_for(proc, out, 2, timeout)
        tools = (listed.get("result") or {}).get("tools") or []
        names = [str(t.get("name")) for t in tools if isinstance(t, dict) and t.get("name")]
        return {
            "name": name,
            "status": "go",
            "tools": len(names),
            "tool_names": names[:50],
            "server": server_info.get("name"),
            "version": server_info.get("version"),
            "latency_ms": int((time.monotonic() - started) * 1000),
            "error": None,
        }
    except McpError as exc:
        return {
            "name": name,
            "status": "nogo",
            "tools": 0,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "error": exc.code,
            "detail": exc.detail,
        }
    except FileNotFoundError:
        return {"name": name, "status": "nogo", "tools": 0, "error": "command_not_found"}
    except OSError as exc:
        return {"name": name, "status": "nogo", "tools": 0, "error": "unreachable", "detail": str(exc)[:200]}
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
        if proc is not None:
            for stream in (proc.stdin, proc.stdout):
                try:
                    if stream is not None:
                        stream.close()
                except OSError:
                    pass


def probe_configured(config: dict[str, Any], names: list[str] | None = None, timeout: float = 6.0) -> tuple[Path | None, list[dict[str, Any]]]:
    path, servers = load_mcp_servers(config)
    if not servers:
        return path, []
    wanted = names or ["outlook", "redmine", "gitlab"]
    results: list[dict[str, Any]] = []
    for name in wanted:
        cfg = servers.get(name)
        if cfg is None:
            results.append({"name": name, "status": "skip", "tools": 0, "error": "not_configured"})
            continue
        results.append(probe_server(name, cfg, timeout=timeout))
    return path, results
