"""Smoke test for the CC Switch workaround proxy."""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

ECHO_CODE = """
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
class H(BaseHTTPRequestHandler):
    def do_request(self):
        n = int(self.headers.get('Content-Length', 0))
        b = self.rfile.read(n)
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        try:
            body = json.loads(b.decode('utf-8'))
            if isinstance(body, dict) and body.get('return_bad_tools'):
                bad = {
                    "type": "tool_search_output",
                    "call_id": "tool_resp_test",
                    "status": "completed",
                    "execution": "client",
                    "tools": [
                        {
                            "type": "namespace",
                            "name": "codex_app",
                            "description": "Tools provided by the Codex app.",
                            "tools": [
                                {
                                    "type": "function",
                                    "name": "automation_update",
                                    "description": "Create or update automations.",
                                    "parameters": {
                                        "oneOf": [
                                            {
                                                "type": "object",
                                                "properties": {"mode": {"type": "string"}}
                                            }
                                        ]
                                    }
                                }
                            ]
                        }
                    ]
                }
                self.wfile.write(json.dumps(bad).encode('utf-8'))
                return
        except Exception:
            pass
        self.wfile.write(b)
    def do_GET(self): self.do_request()
    def do_POST(self): self.do_request()
    def do_PUT(self): self.do_request()
    def do_PATCH(self): self.do_request()
    def do_DELETE(self): self.do_request()
    def do_OPTIONS(self): self.do_request()
    def log_message(self, *a): pass
HTTPServer(('127.0.0.1', 29001), H).serve_forever()
"""


def main():
    echo = subprocess.Popen(
        [sys.executable, "-c", ECHO_CODE], stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )

    log_dir = tempfile.mkdtemp(prefix="proxy_test_logs_")
    env = os.environ.copy()
    env["CC_SWITCH_UPSTREAM"] = "http://127.0.0.1:29001"
    env["CC_SWITCH_PROXY_PORT"] = "28080"
    env["CC_SWITCH_LOG_DIR"] = log_dir

    proxy = subprocess.Popen(
        [sys.executable, "proxy.py"], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE
    )

    time.sleep(1.5)

    try:
        # Case 1: empty parameters -> inject {"type": "object"}
        payload = json.dumps(
            {"tools": [{"type": "function", "function": {"name": "read_file", "parameters": {}}}]}
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            assert body["tools"][0]["function"]["parameters"] == {"type": "object"}, body
            print("PASS: empty params injected type=object")

        # Case 2: missing type but with properties -> add type while preserving properties
        payload = json.dumps(
            {
                "tools": [
                    {
                        "type": "function",
                        "function": {
                            "name": "read_file",
                            "parameters": {"properties": {"x": {"type": "string"}}},
                        },
                    }
                ]
            }
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            assert body["tools"][0]["function"]["parameters"]["type"] == "object", body
            assert "properties" in body["tools"][0]["function"]["parameters"]
            print("PASS: missing type added while preserving properties")

        # Case 3: already type=object -> unchanged
        payload = json.dumps(
            {
                "tools": [
                    {
                        "type": "function",
                        "function": {"name": "read_file", "parameters": {"type": "object"}},
                    }
                ]
            }
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            assert body["tools"][0]["function"]["parameters"] == {"type": "object"}, body
            print("PASS: existing type=object unchanged")

        # Case 4: non-mutation path -> left as-is
        payload = json.dumps(
            {"tools": [{"type": "function", "function": {"name": "read_file", "parameters": {}}}]}
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/models",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            assert body["tools"][0]["function"]["parameters"] == {}, body
            print("PASS: non-mutation path left unchanged")

        # Case 5: Codex/MCP-style tool with top-level oneOf parameters (no type) -> add type while preserving oneOf
        payload = json.dumps(
            {
                "tools": [
                    {
                        "type": "namespace",
                        "name": "codex_app",
                        "description": "Tools provided by the Codex app.",
                        "tools": [
                            {
                                "type": "function",
                                "name": "automation_update",
                                "description": "Create or update automations.",
                                "parameters": {
                                    "oneOf": [
                                        {
                                            "type": "object",
                                            "properties": {"mode": {"type": "string"}},
                                        }
                                    ]
                                },
                            }
                        ],
                    }
                ]
            }
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            params = body["tools"][0]["tools"][0]["parameters"]
            assert params["type"] == "object", body
            assert "oneOf" in params, body
            print("PASS: top-level oneOf parameters got type=object")

        # Case 6: Codex/MCP-style tool with no parameters -> inject {"type": "object"}
        payload = json.dumps({"tools": [{"type": "function", "name": "do_thing"}]}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            assert body["tools"][0]["parameters"] == {"type": "object"}, body
            print("PASS: missing direct parameters injected type=object")

        # Case 7: Codex/MCP-style tool with existing type=object -> unchanged
        payload = json.dumps(
            {"tools": [{"type": "function", "name": "read_file", "parameters": {"type": "object"}}]}
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            assert body["tools"][0]["parameters"] == {"type": "object"}, body
            print("PASS: existing direct type=object unchanged")

        # Case 8: tool_search_output with nested namespace tools containing oneOf (no type) -> add type while preserving oneOf
        payload = json.dumps(
            {
                "input": [
                    {
                        "type": "tool_search_output",
                        "call_id": "tool_wl5lCYqgKpXClivXHP4Cw1Io",
                        "status": "completed",
                        "execution": "client",
                        "tools": [
                            {
                                "type": "namespace",
                                "name": "codex_app",
                                "description": "Tools provided by the Codex app.",
                                "tools": [
                                    {
                                        "type": "function",
                                        "name": "automation_update",
                                        "description": "Create or update automations.",
                                        "parameters": {
                                            "oneOf": [
                                                {
                                                    "type": "object",
                                                    "properties": {"mode": {"type": "string"}},
                                                }
                                            ]
                                        },
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        ).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            params = body["input"][0]["tools"][0]["tools"][0]["parameters"]
            assert params["type"] == "object", body
            assert "oneOf" in params, body
            print("PASS: tool_search_output oneOf parameters got type=object")

        # Case 9: upstream returns tool_search_output response with oneOf (no type) -> proxy mutates response
        payload = json.dumps({"return_bad_tools": True}).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:28080/v1/responses",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = json.loads(resp.read())
            params = body["tools"][0]["tools"][0]["parameters"]
            assert params["type"] == "object", body
            assert "oneOf" in params, body
            print("PASS: response tool_search_output oneOf got type=object")

        # Verify log file shows mutated request body
        log_files = [
            os.path.join(log_dir, f) for f in os.listdir(log_dir) if f.startswith("ccswitch-")
        ]
        assert log_files, "no log file found"
        log_content = open(log_files[0], "r", encoding="utf-8").read()
        assert "Mutated request body for /v1/responses" in log_content, log_content
        assert '"type": "object"' in log_content, log_content
        assert " (mutated)" in log_content, log_content
        print("PASS: log shows mutated request body")

        print("ALL TESTS PASSED")
    finally:
        proxy.terminate()
        echo.terminate()
        proxy.wait(timeout=2)
        echo.wait(timeout=2)


if __name__ == "__main__":
    main()
