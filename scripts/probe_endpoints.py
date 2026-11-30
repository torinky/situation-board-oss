#!/usr/bin/env python3
"""OpenAI 互換の LLM と埋め込みのエンドポイントに届くかを確かめる。

標準ライブラリだけを使う。プロキシは使わない。
出力は「名前: 値」の行だけ。URL、鍵、応答の本文、モデル名の一覧は出さない。
"""

import argparse
import json
import os
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import namedtuple

DEFAULT_KEY_ENV = "SITUATIONBOARD_AI_API_KEY"
DEFAULT_EMBED_PATH = "/v1/embeddings"
DEFAULT_TIMEOUT = 4.0
EMBED_INPUT = ["到達性の確認"]
CHAT_PROMPT = "OK とだけ答えてください"
MAX_BODY_BYTES = 8 * 1024 * 1024

EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2

# error: None または失敗の種類。status: HTTP 状態か None。payload: 解析済みの JSON か None。
Call = namedtuple("Call", "error status elapsed_ms payload")
# rows: [(項目名, 値)] の並び。
Check = namedtuple("Check", "name ok error rows")

EPILOG = """\
例（すべて example.invalid の仮の値）:
  python3 scripts/probe_endpoints.py ^
      --llm-base-url https://llm.example.invalid/v1 ^
      --embed-base-url https://llm.example.invalid ^
      --embed-model EMBED_MODEL_NAME --llm-model CHAT_MODEL_NAME --chat

URL の組み立て（値を連結するだけで、/ は補わない）:
  LLM   : --llm-base-url + "/models" と --llm-base-url + "/chat/completions"
  埋め込み: --embed-base-url + --embed-path
            既定の --embed-path は /v1/embeddings なので、--embed-base-url は
            ホストだけにする（例: https://llm.example.invalid）。
            --embed-base-url が .../v1 で終わるなら --embed-path は /embeddings にする。

鍵:
  --api-key-env で指定した環境変数の値を Authorization: Bearer と api-key の両方に付ける。
  変数が未設定か空なら、鍵のヘッダは付けない。

終了コード: 0 すべて成功 / 1 1つ以上失敗 / 2 引数の誤り
"""


def build_parser():
    p = argparse.ArgumentParser(
        description="OpenAI 互換の LLM と埋め込みへの到達性を確かめる。読むだけの呼び出しを行う。",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--llm-base-url",
        help="LLM の基底 URL（例: https://llm.example.invalid/v1）。/models と /chat/completions をつなぐ。",
    )
    p.add_argument(
        "--embed-base-url",
        help="埋め込みの基底 URL（例: https://llm.example.invalid）。--embed-path をそのままつなぐ。",
    )
    p.add_argument(
        "--embed-path",
        default=DEFAULT_EMBED_PATH,
        help="埋め込みのパス（既定: %(default)s）。--embed-base-url とそのままつなぐ。",
    )
    p.add_argument(
        "--llm-model",
        help="一覧に含まれるか確かめるモデル名。--chat のときは必須。",
    )
    p.add_argument(
        "--embed-model",
        help="埋め込みのモデル名。--embed-base-url を指定したときは必須。",
    )
    p.add_argument(
        "--api-key-env",
        default=DEFAULT_KEY_ENV,
        help="鍵を入れた環境変数の名前（既定: %(default)s）。値は出力しない。",
    )
    p.add_argument(
        "--embed-api-key-env",
        default=None,
        help="埋め込み用の鍵の環境変数名（既定は --api-key-env と同じ）。",
    )
    p.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help="1回の要求の秒数（既定: %(default)s）。項目ごとに、この秒数までで打ち切る。",
    )
    p.add_argument(
        "--insecure",
        action="store_true",
        help="証明書の検証を切る。既定は検証する。",
    )
    p.add_argument(
        "--chat",
        action="store_true",
        help="指定したときだけ、短い chat completions を1回試す（応答の文は出さない）。",
    )
    return p


def make_opener(insecure):
    ctx = ssl.create_default_context()
    if insecure:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPSHandler(context=ctx),
    )


def read_key(env_name):
    if not env_name:
        return ""
    return os.environ.get(env_name, "").strip()


def auth_headers(key):
    if not key:
        return {}
    return {"Authorization": "Bearer " + key, "api-key": key}


def kind_for_status(status):
    if status in (401, 403):
        return "auth"
    return "http_%d" % status


def call(opener, url, method, headers, payload, timeout):
    """1回の要求。例外は外に出さず、失敗の種類で返す。"""
    body = None
    hdrs = dict(headers)
    hdrs["Accept"] = "application/json"
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        hdrs["Content-Type"] = "application/json; charset=utf-8"

    started = time.monotonic()

    def elapsed():
        return int((time.monotonic() - started) * 1000)

    try:
        req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
        with opener.open(req, timeout=timeout) as resp:
            status = resp.status
            raw = resp.read(MAX_BODY_BYTES + 1)
    except urllib.error.HTTPError as exc:
        status = exc.code
        exc.close()
        return Call(kind_for_status(status), status, elapsed(), None)
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, (socket.timeout, TimeoutError)):
            return Call("timeout", None, elapsed(), None)
        return Call("unreachable", None, elapsed(), None)
    except (socket.timeout, TimeoutError):
        return Call("timeout", None, elapsed(), None)
    except Exception:
        return Call("unreachable", None, elapsed(), None)

    if not (200 <= status < 300):
        return Call(kind_for_status(status), status, elapsed(), None)
    if len(raw) > MAX_BODY_BYTES:
        return Call("bad_response", status, elapsed(), None)
    try:
        payload_obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return Call("bad_response", status, elapsed(), None)
    return Call(None, status, elapsed(), payload_obj)


def _rows(c, extra):
    status = c.status if c.status is not None else "-"
    return [("http_status", status), ("elapsed_ms", c.elapsed_ms)] + extra


def check_models(opener, base, key, timeout, model):
    c = call(opener, base + "/models", "GET", auth_headers(key), None, timeout)
    error = c.error
    count = "-"
    listed = "未指定" if not model else "-"
    if error is None:
        data = c.payload.get("data") if isinstance(c.payload, dict) else None
        if not isinstance(data, list):
            error = "bad_response"
        else:
            count = len(data)
            if model:
                ids = [m.get("id") for m in data if isinstance(m, dict)]
                listed = "yes" if model in ids else "no"
    return Check("llm.models", error is None, error,
                 _rows(c, [("model_count", count), ("model_listed", listed)]))


def _embedding_dim(payload):
    try:
        vec = payload["data"][0]["embedding"]
    except (TypeError, KeyError, IndexError):
        return None
    if isinstance(vec, list) and vec:
        return len(vec)
    return None


def check_embed(opener, base, path, key, timeout, model):
    payload = {"model": model, "input": EMBED_INPUT}
    c = call(opener, base + path, "POST", auth_headers(key), payload, timeout)
    error = c.error
    dim = "-"
    if error is None:
        dim = _embedding_dim(c.payload)
        if dim is None:
            error = "bad_response"
            dim = "-"
    return Check("embed", error is None, error, _rows(c, [("dimension", dim)]))


def check_chat(opener, base, key, timeout, model):
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": CHAT_PROMPT}],
        "max_tokens": 8,
    }
    c = call(opener, base + "/chat/completions", "POST", auth_headers(key), payload, timeout)
    error = c.error
    if error is None:
        choices = c.payload.get("choices") if isinstance(c.payload, dict) else None
        if not (isinstance(choices, list) and choices):
            error = "bad_response"
    return Check("llm.chat", error is None, error, _rows(c, []))


def emit(check):
    print("%s: %s" % (check.name, "可" if check.ok else "不達"))
    if not check.ok:
        print("%s.error: %s" % (check.name, check.error))
    for key, value in check.rows:
        print("%s.%s: %s" % (check.name, key, value))
    sys.stdout.flush()


def _is_http_url(value):
    parsed = urllib.parse.urlsplit(value)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")

    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.llm_base_url and not args.embed_base_url:
        parser.print_help(sys.stderr)
        print("エラー: --llm-base-url か --embed-base-url のどちらかを指定する。", file=sys.stderr)
        return EXIT_USAGE
    for flag, value in (("--llm-base-url", args.llm_base_url),
                        ("--embed-base-url", args.embed_base_url)):
        if value is not None and not _is_http_url(value):
            print("エラー: %s は http:// か https:// で始まる URL にする。" % flag, file=sys.stderr)
            return EXIT_USAGE
    if args.embed_base_url and not args.embed_model:
        print("エラー: --embed-base-url を使うときは --embed-model が必要。", file=sys.stderr)
        return EXIT_USAGE
    if args.chat and not args.llm_model:
        print("エラー: --chat を使うときは --llm-model が必要。", file=sys.stderr)
        return EXIT_USAGE
    if args.timeout <= 0:
        print("エラー: --timeout は 0 より大きい秒数にする。", file=sys.stderr)
        return EXIT_USAGE

    opener = make_opener(args.insecure)
    print("tls.verify: %s" % ("無効" if args.insecure else "有効"))

    failures = 0

    if args.llm_base_url:
        llm_key = read_key(args.api_key_env)
        print("api_key.llm: %s" % ("設定あり" if llm_key else "未設定"))
        result = check_models(opener, args.llm_base_url, llm_key,
                              args.timeout, args.llm_model)
        emit(result)
        failures += 0 if result.ok else 1
        if args.chat:
            result = check_chat(opener, args.llm_base_url, llm_key,
                                args.timeout, args.llm_model)
            emit(result)
            failures += 0 if result.ok else 1
    else:
        print("llm.models: 未実施（--llm-base-url なし）")
        if args.chat:
            print("llm.chat: 未実施（--llm-base-url なし）")

    if args.embed_base_url:
        embed_key = read_key(args.embed_api_key_env or args.api_key_env)
        print("api_key.embed: %s" % ("設定あり" if embed_key else "未設定"))
        result = check_embed(opener, args.embed_base_url, args.embed_path,
                             embed_key, args.timeout, args.embed_model)
        emit(result)
        failures += 0 if result.ok else 1
    else:
        print("embed: 未実施（--embed-base-url なし）")

    if failures:
        print("総合: 不達 %d 件" % failures)
        return EXIT_FAIL
    print("総合: 可")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
