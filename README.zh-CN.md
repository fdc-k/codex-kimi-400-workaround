# CC Switch Kimi 兼容代理

[![CI](https://github.com/fdc-k/codex-kimi-400-workaround/actions/workflows/ci.yml/badge.svg)](https://github.com/fdc-k/codex-kimi-400-workaround/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

> [English](README.md) | [简体中文](README.zh-CN.md)

一个轻量本地 HTTP 代理，运行在 **Codex** 与 **CC Switch 本地代理** 之间。当 Kimi / Moonshot 因为 function tool 的 `parameters` 缺失或被序列化为 `{}`（而不是 `{"type": "object"}`）而返回严格 JSON Schema 错误时，本代理会自动修复该问题。

## ✨ 特性

- 当 function tool 的 `parameters` 缺失 `type` 时，自动注入 `{"type": "object"}`。
- 递归处理嵌套的工具列表，包括：
  - `tool_search_output` 项
  - `namespace` 分组
  - `oneOf` 组合模式
- 同时修改**请求**和**JSON 响应**体，让下游客户端始终看到合法的 schema。
- 透明转发其余所有内容，包括流式响应。
- 每次启动生成独立的日志文件，并美化打印请求/响应体。
- 健康检查端点：`/_proxy_health`。
- 零配置默认参数，可通过环境变量覆盖。

## 📋 目录

- [快速开始](#快速开始)
- [环境要求](#环境要求)
- [安装](#安装)
- [配置](#配置)
- [使用](#使用)
- [Codex 配置](#codex-配置)
- [测试](#测试)
- [日志](#日志)
- [工作原理](#工作原理)
- [常见问题](#常见问题)
- [贡献](#贡献)
- [许可证](#许可证)

## 🚀 快速开始

```bash
# 1. 克隆
git clone https://github.com/fdc-k/codex-kimi-400-workaround.git
cd codex-kimi-400-workaround

# 2. 安装
make install

# 3. 启动
export CC_SWITCH_UPSTREAM=http://127.0.0.1:3000
make run

# 4. 验证
curl http://127.0.0.1:8080/_proxy_health
```

## 🔧 环境要求

- Python 3.10 或更高版本
- 一个正在运行的 CC Switch 本地代理（或任何兼容 OpenAI 的上游端点）

## 📦 安装

### 方式 A：使用 make（推荐）

```bash
make install
```

这会在 `.venv` 创建虚拟环境，并从 `requirements.txt` 安装运行时依赖。

### 方式 B：手动安装

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows 用 .venv\Scripts\activate
pip install -r requirements.txt
```

### 方式 C：可编辑安装（含开发工具）

如果你想参与开发或运行完整 lint：

```bash
pip install -e ".[dev]"
```

## ⚙️ 配置

所有设置都通过环境变量控制：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `CC_SWITCH_UPSTREAM` | `http://127.0.0.1:3000` | CC Switch 本地代理地址 |
| `CC_SWITCH_PROXY_HOST` | `127.0.0.1` | 代理监听主机 |
| `CC_SWITCH_PROXY_PORT` | `8080` | 代理监听端口 |
| `CC_SWITCH_LOG_DIR` | `logs` | 每次启动日志文件存放目录 |

你也可以把这些变量写在 `.env` 文件里，或在运行 `make run` 前导出到 shell。

## 🖥️ 使用

启动代理：

```bash
export CC_SWITCH_UPSTREAM=http://127.0.0.1:3000
export CC_SWITCH_PROXY_PORT=8080
python proxy.py
```

或者使用 Makefile：

```bash
make run
```

验证是否运行正常：

```bash
curl http://127.0.0.1:8080/_proxy_health
```

示例响应：

```json
{"status": "ok", "upstream": "http://127.0.0.1:3000"}
```

## 🔌 Codex 配置

把 Codex 指向这个兼容代理，而不是直接指向 CC Switch 本地代理。如果你之前配置的是：

```bash
export OPENAI_BASE_URL=http://127.0.0.1:3000
```

请改成：

```bash
export OPENAI_BASE_URL=http://127.0.0.1:8080
```

具体配置键取决于你如何连接 Codex 与 CC Switch，关键是把这个代理 URL 放在中间。

## 🧪 测试

运行冒烟测试：

```bash
python test_proxy.py
```

或：

```bash
make test
```

测试会启动一个本地 echo 服务器，并验证：

1. 空的 `parameters` 被替换为 `{"type": "object"}`。
2. 缺失 `type` 的 `parameters` 会被补上，同时保留 `properties` 和 `oneOf`。
3. 已存在的 `type: "object"` 不会被修改。
4. 不需要修改的路径保持原样。
5. `tool_search_output` 中的嵌套 namespace 工具与 `oneOf` 会得到 `type: object`。
6. 包含 `tool_search_output` 的 JSON 响应体也会被修改。
7. 日志中显示的是修改后的请求体，并标记 `(mutated)`。

## 📝 日志

日志写入 `logs/ccswitch-<时间戳>-<pid>.log`。每个进程有独立的日志文件，stdout 和 stderr 都会被捕获。

修改后的日志示例：

```text
2026-07-03 03:54:17,247 INFO Mutated request body for /v1/responses
2026-07-03 03:54:17,247 INFO -----> POST http://127.0.0.1:3000/v1/responses (mutated)
...
```

## 🔍 工作原理

代理会拦截以下路径的 `POST`、`PUT`、`PATCH` 请求：

- `/responses`
- `/v1/responses`
- `/chat/completions`
- `/v1/chat/completions`

对于 JSON 请求体，它会递归遍历 JSON，并在每个 `tools` 列表上调用 `fix_function_parameters`。支持：

- OpenAI 风格工具：`{"type": "function", "function": {"name": "...", "parameters": {...}}}`
- Codex/MCP 风格工具：`{"type": "function", "name": "...", "parameters": {...}}`
- 嵌套的 `namespace` 工具
- `tool_search_output` 项

如果请求体被修改，会重新序列化后转发到上游。JSON 响应体也会被修改，让下游客户端看到一致的 schema。

## 🐛 常见问题

### 代理已启动，但 Codex 仍然报错 schema 错误

请确认 Codex 真的把请求发送到 `http://127.0.0.1:8080`（或你设置的 `CC_SWITCH_PROXY_PORT`），而不是直接发送到 CC Switch 上游。

### 日志显示的是原始请求体，而不是修改后的

代理日志记录的是修改后的请求体。如果看到的是原始请求体，可能是代理没有运行最新代码，或请求路径不在修改列表中。请重启代理，并检查日志中是否有 `(mutated)` 标记。

### 测试因端口占用失败

测试使用端口 `28080`（代理）和 `29001`（echo 服务器）。请确保这些端口空闲，或在测试环境中通过 `CC_SWITCH_PROXY_PORT` 设置其他端口。

### 添加 `pyproject.toml` 后 `make lint` 失败

如果你安装了开发依赖，`make lint` 还会运行 `ruff`。如果未安装 `ruff`，则只运行语法检查并打印提示。可通过 `make install-dev` 或 `pip install -e ".[dev]"` 安装开发工具。

## 🤝 贡献

欢迎贡献！详情请见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 📄 许可证

本项目采用 MIT 许可证。详见 [LICENSE](LICENSE)。
你也可以把这些变量写在 `.env` 文件里，或在运行 `make run` 前导出到 shell。参考 [.env.example](.env.example) 模板。
