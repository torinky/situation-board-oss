"""起動待ちの間だけ出す小さなスプラッシュ。

ランチャーが `data/splash.stop` を置くか、プロセスを終了すると閉じる。
Tk が使えない環境では、何も表示せずに終了する。
"""

from __future__ import annotations

import sys
import time
import tkinter as tk
from pathlib import Path

BG = "#05080d"
PANEL = "#0b121b"
LINE = "#1e3a4c"
TEXT = "#d7e3ea"
DIM = "#7d93a3"
CYAN = "#5fd4ff"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    home = Path(args[0]) if args else Path.home() / "AppData" / "Local" / "SituationBoard"
    marker = home / "data" / "splash.stop"
    try:
        marker.unlink()
    except OSError:
        pass

    try:
        root = tk.Tk()
    except Exception:
        return 0

    root.title("SituationBoard")
    root.configure(bg=BG)
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    width, height = 380, 150
    left = max(0, (root.winfo_screenwidth() - width) // 2)
    top = max(0, (root.winfo_screenheight() - height) // 2)
    root.geometry(f"{width}x{height}+{left}+{top}")

    frame = tk.Frame(root, bg=PANEL, highlightbackground=LINE, highlightthickness=2)
    frame.pack(fill="both", expand=True, padx=1, pady=1)
    tk.Label(
        frame,
        text="SituationBoard",
        bg=PANEL,
        fg=CYAN,
        font=("Segoe UI", 15, "bold"),
    ).pack(anchor="w", padx=24, pady=(22, 0))
    status = tk.Label(
        frame,
        text="起動しています",
        bg=PANEL,
        fg=TEXT,
        font=("Segoe UI", 10),
    )
    status.pack(anchor="w", padx=24, pady=(8, 0))
    hint = tk.Label(
        frame,
        text="初回は数分かかることがあります",
        bg=PANEL,
        fg=DIM,
        font=("Segoe UI", 9),
    )
    hint.pack(anchor="w", padx=24, pady=(4, 0))
    bar = tk.Frame(frame, bg=LINE, height=2)
    bar.pack(fill="x", padx=24, pady=(18, 0))
    fill = tk.Frame(bar, bg=CYAN, height=2)
    fill.place(x=0, y=0, relwidth=0.0, relheight=1.0)

    started = time.monotonic()
    dots = 0

    def tick() -> None:
        nonlocal dots
        if marker.exists():
            root.destroy()
            return
        elapsed = time.monotonic() - started
        # 起動時の再構築は 100 秒前後かかる。バーは目安として 2 分で満ちる。
        progress = min(0.95, elapsed / 120.0)
        fill.place_configure(relwidth=progress)
        dots = (dots + 1) % 4
        status.configure(text="起動しています" + "." * dots)
        if elapsed >= 15:
            hint.configure(text=f"メールを読み込んでいます（{int(elapsed)} 秒）")
        root.after(250, tick)

    root.after(250, tick)
    try:
        root.mainloop()
    finally:
        try:
            marker.unlink()
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
