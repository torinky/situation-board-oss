"""画面の状態管理の約束を検査する。

- 状態は `UI_STATE` にだけ置く。
- 再描画の前に `captureUiState`、後に `applyUiState` を呼ぶ。
- `details` には安定した `data-state-key` を付ける。
- 全体再読み込みと `innerHTML` を使わない。
- 保存する状態に件名、本文、アドレスを入れない。

実行: python3 scripts/check_ui_state.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "situation_board" / "web" / "sb.js"


def main() -> int:
    text = TARGET.read_text(encoding="utf-8")
    errors: list[str] = []

    required = [
        "var UI_STATE =",
        "function captureUiState(root)",
        "function applyUiState(root)",
        "function loadUiState()",
        "function saveUiState()",
        "captureUiState(root);",
        "applyUiState(root);",
        "document.addEventListener('toggle'",
        "window.addEventListener('pagehide'",
    ]
    for item in required:
        if item not in text:
            errors.append(f"missing: {item}")

    if "location.reload(" in text:
        errors.append("sb.js must not reload the whole page")
    if ".innerHTML" in text or ".outerHTML" in text:
        errors.append("sb.js must not assign HTML strings")

    lines = text.splitlines()
    details = 0
    for index, line in enumerate(lines):
        if "el('details'" not in line and "createElement('details'" not in line:
            continue
        details += 1
        nearby = "\n".join(lines[index : index + 18])
        if "data-state-key" not in nearby:
            errors.append(
                f"details without data-state-key near line {index + 1}: {line.strip()}"
            )

    save_match = re.search(
        r"function saveUiState\(\) \{.*?\n  \}", text, re.DOTALL
    )
    if save_match:
        payload = save_match.group(0)
        for word in ("subject", "body", "sender", "email", "address"):
            if word in payload:
                errors.append(f"saveUiState must not store {word}")

    if errors:
        for error in errors:
            print(f"NG: {error}")
        return 1
    print(f"OK: UI state checks ({details} details, no full reload)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
