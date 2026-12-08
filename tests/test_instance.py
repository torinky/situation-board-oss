"""単一起動のロックと、画面 URL の受け渡しの検査。"""

from __future__ import annotations

import os
import stat
import tempfile
import unittest
from pathlib import Path

from situation_board.instance import (
    InstanceLock,
    clear_endpoint,
    read_endpoint,
    read_endpoint_data,
    wait_endpoint,
    write_endpoint,
)


class InstanceLockTest(unittest.TestCase):
    def test_lock_is_exclusive_and_reusable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.lock"
            first = InstanceLock(path)
            second = InstanceLock(path)
            self.assertTrue(first.acquire())
            try:
                self.assertFalse(second.acquire())
            finally:
                first.release()
            self.assertTrue(second.acquire())
            second.release()

    def test_release_removes_lock_file_on_windows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.lock"
            lock = InstanceLock(path)
            self.assertTrue(lock.acquire())
            lock.release()
            if os.name == "nt":
                self.assertFalse(path.exists())

    def test_release_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = InstanceLock(Path(tmp) / "instance.lock")
            lock.release()
            self.assertTrue(lock.acquire())
            lock.release()
            lock.release()


class EndpointTest(unittest.TestCase):
    def test_roundtrip_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.json"
            url = "http://127.0.0.1:8765/?token=test"
            write_endpoint(path, url, "0.1.52")
            self.assertEqual(read_endpoint(path), url)
            data = read_endpoint_data(path)
            self.assertEqual(data["version"], "0.1.52")
            self.assertEqual(data["pid"], os.getpid())
            if os.name != "nt":
                mode = stat.S_IMODE(path.stat().st_mode)
                self.assertEqual(mode, 0o600)
            clear_endpoint(path)
            self.assertEqual(read_endpoint(path), "")
            self.assertEqual(read_endpoint_data(path), {})
            clear_endpoint(path)

    def test_old_file_without_version_reads_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.json"
            path.write_text(
                '{"pid": 1, "url": "http://127.0.0.1:1/?token=x"}',
                encoding="utf-8",
            )
            self.assertEqual(read_endpoint(path), "http://127.0.0.1:1/?token=x")
            self.assertEqual(read_endpoint_data(path).get("version"), None)

    def test_broken_file_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertEqual(read_endpoint(path), "")
            self.assertEqual(read_endpoint_data(path), {})

    def test_wait_returns_written_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.json"
            write_endpoint(path, "http://127.0.0.1:1/?token=x")
            self.assertEqual(wait_endpoint(path, timeout=0.1), "http://127.0.0.1:1/?token=x")

    def test_wait_times_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "instance.json"
            self.assertEqual(wait_endpoint(path, timeout=0.05), "")


if __name__ == "__main__":
    unittest.main()
