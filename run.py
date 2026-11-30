"""リポジトリのルートから動かすための薄い入口。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from situation_board.__main__ import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
