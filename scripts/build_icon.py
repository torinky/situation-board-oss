"""SituationBoard のアイコンを SVG から PNG と ICO に書き出す。

Windows の Edge をヘッドレスで使い、512px の元画像を描く。
そこから .NET の高品質縮小で各サイズを作り、追加の Python パッケージなしで ICO にまとめる。

使い方:
    python3 scripts/build_icon.py
"""

from __future__ import annotations

import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SVG = ROOT / "assets" / "icon" / "situation-board.svg"
PNG_DIR = ROOT / "assets" / "icon" / "png"
MASTER = 512
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def find_edge() -> Path:
    for command in ("msedge", "msedge.exe"):
        found = shutil.which(command)
        if found:
            return Path(found)
    for name in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(name)
        if not root:
            continue
        candidate = Path(root) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        if candidate.is_file():
            return candidate
    raise SystemExit("Edge が見つかりません。アイコンを作るには Edge が必要です。")


def png_size(data: bytes) -> tuple[int, int]:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("PNG ではありません。")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def render_master(edge: Path, output: Path) -> None:
    svg = SVG.read_text(encoding="utf-8")
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<style>html,body{margin:0;background:transparent;overflow:hidden}"
        "svg{display:block;width:100vw;height:100vh}</style></head><body>"
        + svg
        + "</body></html>"
    )
    with tempfile.TemporaryDirectory(prefix="sb-icon-") as tmp:
        page = Path(tmp) / "icon.html"
        page.write_text(html, encoding="utf-8")
        profile = Path(tmp) / "profile"
        command = [
            str(edge),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--no-first-run",
            f"--user-data-dir={profile}",
            "--default-background-color=00000000",
            "--force-device-scale-factor=1",
            f"--window-size={MASTER},{MASTER}",
            f"--screenshot={output}",
            page.as_uri(),
        ]
        completed = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if completed.returncode != 0 or not output.is_file():
            raise SystemExit(f"Edge で元画像を描けませんでした: {completed.stderr.strip()}")
    actual = png_size(output.read_bytes())
    if actual != (MASTER, MASTER):
        raise SystemExit(f"元画像が {actual[0]}x{actual[1]} になりました。")


def resize(master: Path, sizes: tuple[int, ...]) -> None:
    script = [
        "Add-Type -AssemblyName System.Drawing;",
        f"$src=[System.Drawing.Image]::FromFile('{master}');",
    ]
    for size in sizes:
        target = PNG_DIR / f"situation-board-{size}.png"
        script.append(
            f"$bmp=New-Object System.Drawing.Bitmap({size},{size});"
            "$g=[System.Drawing.Graphics]::FromImage($bmp);"
            "$g.CompositingMode=[System.Drawing.Drawing2D.CompositingMode]::SourceCopy;"
            "$g.CompositingQuality=[System.Drawing.Drawing2D.CompositingQuality]::HighQuality;"
            "$g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic;"
            "$g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::HighQuality;"
            "$g.PixelOffsetMode=[System.Drawing.Drawing2D.PixelOffsetMode]::HighQuality;"
            f"$g.DrawImage($src,0,0,{size},{size});"
            f"$bmp.Save('{target}',[System.Drawing.Imaging.ImageFormat]::Png);"
            "$g.Dispose();$bmp.Dispose();"
        )
    script.append("$src.Dispose();")
    completed = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", " ".join(script)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if completed.returncode != 0:
        raise SystemExit(f"PNG を縮小できませんでした: {completed.stderr.strip()}")


def write_ico(path: Path, images: list[tuple[int, bytes]]) -> None:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = []
    payload = []
    for size, data in images:
        width = 0 if size >= 256 else size
        height = 0 if size >= 256 else size
        entries.append(
            struct.pack(
                "<BBBBHHII",
                width,
                height,
                0,
                0,
                1,
                32,
                len(data),
                offset,
            )
        )
        payload.append(data)
        offset += len(data)
    path.write_bytes(header + b"".join(entries) + b"".join(payload))


def main() -> int:
    if not SVG.is_file():
        raise SystemExit(f"SVG がありません: {SVG}")
    edge = find_edge()
    PNG_DIR.mkdir(parents=True, exist_ok=True)
    master = PNG_DIR / f"situation-board-{MASTER}.png"
    render_master(edge, master)
    resize(master, ICO_SIZES)
    images = [(size, (PNG_DIR / f"situation-board-{size}.png").read_bytes()) for size in ICO_SIZES]
    ico = ROOT / "packaging" / "icon.ico"
    write_ico(ico, images)
    shutil.copy2(ico, ROOT / "src" / "situation_board" / "web" / "favicon.ico")
    shutil.copy2(ico, ROOT / "mock" / "favicon.ico")
    print(f"wrote {ico} and {len(ICO_SIZES)} PNGs in {PNG_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
