#!/usr/bin/env python3
"""CC Switch local proxy workaround for Kimi/Moonshot strict JSON Schema.

Intercepts Codex requests on their way to the CC Switch local proxy and injects
``{"type": "object"}`` into function tool parameters when it is missing.
"""

import json
import logging
import os
import sys
from datetime import datetime
from urllib.parse import urljoin

import requests
from flask import Flask, Response, request, stream_with_context

app = Flask(__name__)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("codex-kimi-400-workaround")

UPSTREAM = os.environ.get("CC_SWITCH_UPSTREAM", "http://127.0.0.1:3000")
LISTEN_HOST = os.environ.get("CC_SWITCH_PROXY_HOST", "127.0.0.1")
LISTEN_PORT = int(os.environ.get("CC_SWITCH_PROXY_PORT", "8080"))

HOP_BY_HOP_HEADERS = {
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "host",
    "content-length",
    "accept-encoding",
}

MUTATION_PATHS = {
    "/responses",
    "/v1/responses",
    "/chat/completions",
    "/v1/chat/completions",
}


def log_request(method, url, headers, data, mutated=False):
    """Pretty-print the request that is about to be forwarded."""
    suffix = " (mutated)" if mutated else ""
    logger.info("-----> %s %s%s", method, url, suffix)
    for key, value in headers.items():
        lower_key = key.lower()
        if lower_key in {"authorization", "cookie"}:
            value = value[:12] + "..." if len(value) > 12 else "***"
        logger.info("  %s: %s", key, value)
    try:
        body = json.loads(data.decode("utf-8"))
        logger.info("  body:\n%s", json.dumps(body, indent=2, ensure_ascii=False))
    except (json.JSONDecodeError, UnicodeDecodeError):
        logger.info("  body (raw, %d bytes): %s", len(data), data[:200])


def fix_function_parameters(tools):
    """Recursively ensure every function tool defines ``parameters.type`` as ``object``."""
    if not isinstance(tools, list):
        return
    for tool in tools:
        if not isinstance(tool, dict):
            continue
        if tool.get("type") == "function" and isinstance(tool.get("function"), dict):
            fn = tool["function"]
            params = fn.get("parameters")
            if not isinstance(params, dict) or params == {}:
                fn["parameters"] = {"type": "object"}
                logger.info(
                    "Injected parameters.type=object for function '%s' (was %s)",
                    fn.get("name"),
                    params,
                )
            elif "type" not in params:
                params["type"] = "object"
                logger.info(
                    "Injected parameters.type=object for function '%s'",
                    fn.get("name"),
                )
        # Codex/MCP-style function tool: { type: "function", name, parameters: {...} }
        elif tool.get("type") == "function":
            params = tool.get("parameters")
            if not isinstance(params, dict) or params == {}:
                tool["parameters"] = {"type": "object"}
                logger.info(
                    "Injected parameters.type=object for function '%s' (was %s)",
                    tool.get("name"),
                    params,
                )
            elif "type" not in params:
                params["type"] = "object"
                logger.info(
                    "Injected parameters.type=object for function '%s'",
                    tool.get("name"),
                )
        # Namespace / group tools may contain nested function tools.
        if isinstance(tool.get("tools"), list):
            fix_function_parameters(tool["tools"])


def find_and_fix_tools(obj):
    """Recursively find any ``tools`` list in the request body and fix its parameters."""
    if isinstance(obj, dict):
        if isinstance(obj.get("tools"), list):
            fix_function_parameters(obj["tools"])
        for value in obj.values():
            find_and_fix_tools(value)
    elif isinstance(obj, list):
        for item in obj:
            find_and_fix_tools(item)


def mutate_json(data, path_description):
    """Try to parse JSON bytes, mutate tool parameters, and return the new bytes.

    Returns ``(new_data, did_mutate)``.
    """
    try:
        body = json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return data, False

    if not isinstance(body, (dict, list)):
        return data, False

    original_dump = json.dumps(body, ensure_ascii=False)
    find_and_fix_tools(body)
    new_dump = json.dumps(body, ensure_ascii=False)
    if new_dump != original_dump:
        return new_dump.encode("utf-8"), True
    return data, False


def filter_headers(headers):
    """Strip hop-by-hop headers that should not be blindly forwarded."""
    return {k: v for k, v in headers.items() if k.lower() not in HOP_BY_HOP_HEADERS}


def build_upstream_url(path):
    return urljoin(UPSTREAM, path)


@app.route("/_proxy_health", methods=["GET"])
def health():
    return {"status": "ok", "upstream": UPSTREAM}


@app.route("/", defaults={"path": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
@app.route("/<path:path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def proxy(path):
    upstream_path = "/" + path
    upstream_url = build_upstream_url(upstream_path)
    method = request.method
    headers = filter_headers(request.headers)
    data = request.get_data()

    mutated = False
    if method in {"POST", "PUT", "PATCH"} and upstream_path in MUTATION_PATHS:
        content_type = request.headers.get("Content-Type", "")
        if "json" in content_type.lower():
            data, mutated = mutate_json(data, "request")
            if mutated:
                logger.info("Mutated request body for %s", upstream_path)

    log_request(method, upstream_url, headers, data, mutated=mutated)

    try:
        resp = requests.request(
            method=method,
            url=upstream_url,
            headers=headers,
            data=data,
            params=request.args,
            stream=True,
            timeout=30,
        )
    except requests.RequestException as exc:
        logger.error("Upstream request failed: %s", exc)
        return Response(str(exc), status=502)

    response_headers = filter_headers(resp.headers)
    response_headers.pop("content-length", None)
    response_headers.pop("content-encoding", None)

    # Mutate JSON responses on the same mutation paths so that downstream tools see
    # consistent parameters (e.g., tool_search_output items returned by the upstream).
    response_content_type = resp.headers.get("Content-Type", "")
    if upstream_path in MUTATION_PATHS and "json" in response_content_type.lower():
        response_bytes = b"".join(resp.iter_content(chunk_size=4096))
        new_response_bytes, response_mutated = mutate_json(response_bytes, "response")
        if response_mutated:
            logger.info("Mutated response body for %s", upstream_path)
        logger.info("<----- %s %s (%s)", method, upstream_url, resp.status_code)
        return Response(new_response_bytes, status=resp.status_code, headers=response_headers)

    @stream_with_context
    def generate():
        for chunk in resp.iter_content(chunk_size=4096):
            if chunk:
                yield chunk

    logger.info("<----- %s %s (%s)", method, upstream_url, resp.status_code)
    return Response(generate(), status=resp.status_code, headers=response_headers)


if __name__ == "__main__":
    log_dir = os.environ.get("CC_SWITCH_LOG_DIR", "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_path = os.path.join(
        log_dir,
        f"ccswitch-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.log",
    )
    log_file = open(log_path, "a", encoding="utf-8", buffering=1)

    # Redirect all stdout/stderr to the per-startup log file
    sys.stdout = log_file
    sys.stderr = log_file

    # Reconfigure root logging so Python logging also writes to the same file
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(log_file)],
        force=True,
    )

    logger.info("Logging to %s", log_path)
    logger.info(
        "CC Switch workaround proxy listening on %s:%d -> %s",
        LISTEN_HOST,
        LISTEN_PORT,
        UPSTREAM,
    )
    app.run(host=LISTEN_HOST, port=LISTEN_PORT, threaded=True)
