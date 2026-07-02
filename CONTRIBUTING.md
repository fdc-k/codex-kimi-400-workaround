# Contributing to CC Switch Kimi Workaround Proxy

Thank you for your interest in making this workaround better! This document will help you get started.

## Getting Started

1. Fork the repository on GitHub.
2. Clone your fork locally.
3. Create a Python virtual environment.
4. Install the project in editable mode with dev dependencies.

```bash
git clone https://github.com/fdc-k/codex-kimi-400-workaround.git
cd codex-kimi-400-workaround
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

> On Windows, activate the virtual environment with `.venv\Scripts\activate`.

## Development Workflow

We use a simple Makefile for common tasks:

| Command | Description |
| --- | --- |
| `make install` | Create `.venv` and install dependencies from `requirements.txt` |
| `make test` | Run `test_proxy.py` |
| `make lint` | Run syntax check with `py_compile` |
| `make run` | Start the proxy locally |
| `make clean` | Remove cached files and logs |

Before submitting a pull request, please run:

```bash
make test
make lint
```

## Coding Guidelines

- Keep the diff small and focused on one change at a time.
- Match the existing style and naming conventions.
- Add or update tests when behavior changes.
- Preserve Python 3.10+ compatibility.
- Do not introduce new dependencies unless the change clearly requires it.

## How to Add a Test

Open `test_proxy.py`, add a new function that:

1. Starts the proxy against an echo server.
2. Sends a request body with the edge case you want to cover.
3. Asserts the mutated output contains `{"type": "object"}` in the expected place.
4. Prints `PASS: ...` on success or `FAIL: ...` and exits with a non-zero status on failure.

Here is a minimal template:

```python
def test_my_new_case():
    # Build request JSON and expected JSON.
    request_body = {"tools": [{"type": "function", "function": {"name": "foo", "parameters": {}}}]}
    expected = {"tools": [{"type": "function", "function": {"name": "foo", "parameters": {"type": "object"}}}]}

    # Run proxy + echo server, send the request, capture the echoed body.
    # ...

    # Assert.
    if echoed == expected:
        print("PASS: my new case")
    else:
        print("FAIL: my new case")
        print("got:", echoed)
        sys.exit(1)
```

## Reporting Issues

When you find a bug, please open an issue and include:

- A clear description of the problem.
- The request or response body that triggered the issue (redact secrets).
- The expected output and the actual output.
- The proxy version or commit hash you are running.

## Commit Messages

We recommend concise, descriptive commit messages. If you want to follow the project's Lore commit style, include an intent line and relevant trailers explaining *why* the change was made.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
