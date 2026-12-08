"""表示データを削除せずに退避する。

設定画面と `configure.cmd` のどちらから実行しても、同じ移動規則を使う。
メール、設定、ログは対象にしない。
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

DISPLAY_FILES = ("view.json", "ai-cache.json", "ai-profile.json")


def reset_display_data(
    data_dir: Path, *, now: datetime | None = None
) -> tuple[Path | None, list[str]]:
    """表示データを `data/reset-<timestamp>` へ移す。

    戻り値は移動先と、移動したファイル名である。
    対象がないときは `(None, [])` を返す。
    同じ秒に二回実行しても、既存の退避先を上書きしない。
    """
    data_dir = Path(data_dir)
    existing = [name for name in DISPLAY_FILES if (data_dir / name).is_file()]
    if not existing:
        return None, []
    stamp = (now or datetime.now()).strftime("%Y-%m-%d-%H%M%S")
    target = data_dir / f"reset-{stamp}"
    suffix = 1
    while target.exists():
        target = data_dir / f"reset-{stamp}-{suffix}"
        suffix += 1
    target.mkdir(parents=True)
    for name in existing:
        shutil.move(str(data_dir / name), str(target / name))
    return target, existing
