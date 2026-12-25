"""コマンド行。

例:
  PYTHONPATH=src python3 -m situation_board demo
  PYTHONPATH=src python3 -m situation_board doctor
  PYTHONPATH=src python3 -m situation_board build --dummy
  PYTHONPATH=src python3 -m situation_board logs --bundle
"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__, doctor, tracker_identity
from .build import build_view, write_view
from .config import load_config
from .logging_util import (
    RunRecorder,
    bundle_logs,
    ensure_logs,
    first_run_info,
    list_logs,
    logs_dir,
    save_doctor,
)
from .server import serve


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", help="設定ファイル。既定は config/config.example.json")
    parser.add_argument("--dummy", action="store_true", help="fixture をデータ源にする")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="situation-board", description="SituationBoard local app")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)

    doctor_parser = sub.add_parser("doctor", help="環境確認を表示する")
    _add_common(doctor_parser)
    doctor_parser.add_argument("--json", action="store_true", help="JSON で出す")
    doctor_parser.add_argument("--quick", action="store_true", help="ネットワークと COM を調べない")

    build_parser = sub.add_parser("build", help="表示用データを作る")
    _add_common(build_parser)
    build_parser.add_argument(
        "--no-write",
        action="store_true",
        help="data/view.json を書き換えず、表示データだけを作る",
    )

    serve_parser = sub.add_parser("serve", help="ローカル画面を起動する")
    _add_common(serve_parser)
    serve_parser.add_argument("--port", type=int, help="待ち受けポート")
    serve_parser.add_argument("--no-browser", action="store_true", help="ブラウザを開かない")

    demo_parser = sub.add_parser("demo", help="fixture で画面を起動する")
    _add_common(demo_parser)
    demo_parser.add_argument("--port", type=int, help="待ち受けポート")
    demo_parser.add_argument("--no-browser", action="store_true", help="ブラウザを開かない")

    logs_parser = sub.add_parser("logs", help="ログの一覧と持ち帰りバンドル")
    _add_common(logs_parser)
    logs_parser.add_argument("--bundle", action="store_true", help="zip を作る")

    args = parser.parse_args(argv)
    config = load_config(args.config)
    ensure_logs(config)

    if args.command == "doctor":
        result = doctor.run_checks(config, quick=bool(args.quick))
        save_doctor(config, result)
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(doctor.render_text(result))
            print(f"\nlogs: {logs_dir(config)}")
        return 0

    if args.command == "build":
        if not args.dummy:
            tracker_identity.ensure_redmine_identity(config)
        recorder = RunRecorder(config, "build", source="dummy" if args.dummy else "outlook")
        try:
            with recorder.stage("build"):
                view = build_view(config, force_dummy=bool(args.dummy))
            path = None if args.no_write else write_view(config, view)
            recorder.finish("ok", view=view)
            print(
                json.dumps(
                    {
                        "ok": True,
                        "path": str(path) if path is not None else None,
                        "counts": view.get("counts"),
                        "source": view.get("meta", {}).get("source"),
                        "classify_mode": view.get("meta", {}).get("classify_mode"),
                        "logs": str(logs_dir(config)),
                    },
                    ensure_ascii=False,
                )
            )
        except Exception as exc:  # noqa: BLE001
            recorder.error("build", type(exc).__name__)
            recorder.finish("error", error=type(exc).__name__)
            raise
        return 0

    if args.command == "serve":
        serve(
            config,
            port=args.port,
            open_browser=not args.no_browser,
            force_dummy=bool(args.dummy),
        )
        return 0

    if args.command == "demo":
        serve(
            config,
            port=args.port,
            open_browser=not args.no_browser,
            force_dummy=True,
        )
        return 0

    if args.command == "logs":
        if args.bundle:
            info = bundle_logs(config)
            print(json.dumps(info, ensure_ascii=False, indent=2))
        else:
            info = first_run_info(config)
            print(json.dumps({"dir": str(logs_dir(config)), "files": list_logs(config), "first_run": info}, ensure_ascii=False, indent=2))
        return 0

    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
