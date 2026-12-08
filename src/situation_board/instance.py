"""単一起動と、2回目の起動で既存の画面を開くための道具。

ロックは OS のファイルロックを使う。プロセスが終了すれば OS が外す。
画面の URL は同じデータ置き場の JSON に置き、終了時に消す。
URL には起動トークンが入るため、ファイルは利用者だけが読めるようにする。
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path


class InstanceLock:
    """同じデータ置き場で1つだけ動かすためのロック。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._handle = None

    def acquire(self) -> bool:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(self.path, "a+b")
        try:
            if handle.tell() == 0:
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self._handle = handle
        return True

    def release(self) -> None:
        if self._handle is None:
            return
        handle = self._handle
        self._handle = None
        try:
            handle.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            handle.close()
            if sys.platform == "win32":
                try:
                    self.path.unlink()
                except OSError:
                    pass


def write_endpoint(path: Path, url: str, version: str = "") -> None:
    """起動中の画面の URL と版を書く。URL には起動トークンが入る。

    ``version`` を省略したときは空文字を書く。0.1.52 より前の
    ``instance.json`` と同じ形で、読む側は空文字を「版不明」として扱う。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"pid": os.getpid(), "version": version, "url": url}
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def read_endpoint_data(path: Path) -> dict[str, object]:
    """``instance.json`` を読む。壊れているときは空の辞書を返す。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def read_endpoint(path: Path) -> str:
    data = read_endpoint_data(path)
    return str(data.get("url") or "")


def wait_endpoint(path: Path, timeout: float = 10.0) -> str:
    """1回目の起動が URL を書くまで、短く待つ。"""
    deadline = time.monotonic() + timeout
    while True:
        url = read_endpoint(path)
        if url:
            return url
        if time.monotonic() >= deadline:
            return ""
        time.sleep(0.1)


def clear_endpoint(path: Path) -> None:
    try:
        path.unlink()
    except FileNotFoundError:
        pass
