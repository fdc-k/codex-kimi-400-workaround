# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-07-03

### Added

- Initial release of the CC Switch Kimi workaround proxy.
- Recursive mutation of function tool `parameters` to inject `{"type": "object"}` when missing.
- Support for both OpenAI-style (`function.parameters`) and Codex/MCP-style (`parameters`) tool schemas.
- Mutation of request and response JSON bodies on `/responses`, `/v1/responses`, `/chat/completions`, and `/v1/chat/completions`.
- Handling of nested namespace tools and `tool_search_output` items.
- Transparent forwarding of streaming and non-JSON responses.
- Per-startup log files with pretty-printed request/response bodies.
- Health check endpoint at `/_proxy_health`.
- Smoke tests in `test_proxy.py` covering the reported `tool_search_output` / `oneOf` scenario.

### Fixed

- Log output now shows the mutated request body instead of the original body.

[Unreleased]: https://github.com/fdc-k/codex-kimi-400-workaround/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/fdc-k/codex-kimi-400-workaround/releases/tag/v0.1.0
