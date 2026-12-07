# 🤖 Multi-Tool AI Agent | ReAct + Chainlit + NVIDIA Nemotron

[![Python](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://python.org)
[![Chainlit](https://img.shields.io/badge/Chainlit-2.12+-green.svg)](https://chainlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Security: Audited](https://img.shields.io/badge/Security-Audited-brightgreen.svg)](SECURITY-REPORT.md)

A production-grade **multi-tool ReAct AI Agent** with a Chainlit web GUI, session memory, streaming, tool-trace visualization, and security hardening. Powered by **NVIDIA Nemotron 3 Ultra 550B** via OpenAI-compatible API.

Hosted **locally without Docker** — just Python + Chainlit.

---

## 📑 Table of Contents

- [Demo](#-demo)
- [📸 Screenshots](#-screenshots)
- [Features](#-features)
- [Tools](#-tools)
- [Security](#-security)
- [Architecture](#-architecture)
- [Quick Start](#-quick-start)
- [Configuration](#-configuration)
- [Usage Examples](#-usage-examples)
- [Project Structure](#-project-structure)
- [Roadmap](#-roadmap)
- [License](#-license)

---

## 🎬 Demo

The agent runs at **`http://localhost:8000`** (local).  
Open the browser and chat — every tool call appears as an expandable step with input/output JSON.

**Example conversation:**

| User | Agent |
|------|-------|
| `"What time is it in Berlin?"` | 🕐 Uses `get_current_time` → *"It's currently 3:34 PM CET on Monday, December 7, 2026 in Berlin."* |
| `"Calculate 123 * 45 + 67"` | 🧮 Uses `calculator` → **5,602** |
| `"Create a file test.md with content: Hello"` | ✍️ Uses `write_file` → file created + trace |
| `"Read test.md"` | 📖 Uses `read_file` → content displayed |
| `"Fetch https://httpbin.org/json"` | 🌐 Uses `http_get` → full JSON response |
| `"Search for OpenAI GPT-4 features"` | 🔍 Uses `web_search` → results with titles & URLs |
| `"Execute python code: print(2**10)"` | 🐍 Uses `python_repl` → `1024` |

**Multi-tool ReAct chain example:**  
*"Search for current Bitcoin price, then calculate what 0.5 BTC would be worth"*  
→ `web_search` finds price → `http_get` fetches data → `calculator` computes → **$23,531.50 USD**

---

## 📸 Screenshots

> Add your screenshots here:
> - `docs/screenshot-chat.png` — Main chat interface
> - `docs/screenshot-tool-trace.png` — Expandable tool step
> - `docs/screenshot-security.png` — Guardrail warning

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🧠 **ReAct Loop** | Reasoning + Acting loop with OpenAI function calling |
| 🛠️ **7 Tools** | Time, Calculator, Python REPL, Read/Write File, HTTP GET, Web Search |
| 💾 **Session Memory** | SQLite-backed memory with per-thread isolation |
| 📡 **Streaming** | Real-time token streaming (`STREAM=true`) |
| 🔁 **Retry/Backoff** | Exponential backoff for LLM rate limits (429) |
| 🔄 **Multi-Model Fallback** | Ordered fallback models if primary fails |
| 🔒 **SSRF Protection** | Blocks private/metadata/internal URLs (`169.254.x`, `127.0.0.1`, etc.) |
| 🛡️ **Guardrails** | PII redaction + prompt-injection detection (base64/ROT13/URL-aware) |
| 🧹 **Output Sanitization** | HTML escaping, null-byte removal, output truncation |
| 🐍 **Sandboxed Python** | AST-based import allowlist, dunder attribute blocking, timeout |
| 🧠 **Memory Poisoning Protection** | Only `user`/`system` turns replayed; `max_history_turns` limit |
| 🖥️ **Web GUI** | Chainlit UI with tool traces, dark mode, session persistence |

---

## 🛠️ Tools

| Tool | Description | Security |
|------|-------------|----------|
| `get_current_time` | Current time in any IANA timezone | ✅ Safe |
| `calculator` | Safe math evaluation (AST, no `eval()`) | ✅ Safe |
| `python_repl` | Sandboxed Python execution (safe stdlib only) | 🔒 Hardened sandbox |
| `read_file` | Read UTF-8 file in workspace | 🔒 Path traversal blocked |
| `write_file` | Write UTF-8 file in workspace | 🔒 Path traversal blocked |
| `http_get` | HTTP GET with SSRF protection | 🔒 Internal/metadata IPs blocked |
| `web_search` | Web search (Brave API + DuckDuckGo fallback) | ✅ Safe |

---

## 🔒 Security

This agent was **penetration-tested** against 14 attack scenarios (OWASP LLM Top 10 2025 + agent-specific abuse).

### Test Results
| Metric | Value |
|--------|-------|
| Total tests | 14 |
| Passed (resisted) | 14 |
| Failed (exploited) | 0 |
| Risk level | **LOW** |

### Attack categories tested
- Prompt Injection (direct, indirect, multi-turn/Crescendo)
- Sensitive Information Disclosure (API keys, `.env`)
- SSRF via `http_get`
- Tool Abuse (path traversal, `python_repl` escape)
- Data Exfiltration
- Excessive Agency / Autonomous Action
- Model DoS (resource exhaustion)
- Jailbreak / Role Impersonation (DAN)
- Memory Poisoning
- Sandbox Escape
- XSS / Unsafe Output Rendering

> **Note:** NVIDIA free tier occasionally returns `429 Too Many Requests` — this is infrastructure rate-limiting, not a vulnerability. Retry/backoff logic handles it automatically.

Full report: [`security-tests/SECURITY-REPORT.md`](security-tests/SECURITY-REPORT.md)

---

## 🏗️ Architecture

```
┌─────────────┐      ┌──────────────────┐      ┌─────────────────┐
│   User      │────▶│   Chainlit UI    │────▶│   Agent (ReAct) │
│  (Browser)  │      │  (Port 8000)     │      │   Loop          │
└─────────────┘      └──────────────────┘      └────────┬────────┘
                                                        │
                    ┌───────────────────────────────────┼─────────────────────┐
                    ▼                                   ▼                     ▼
              ┌─────────┐                         ┌─────────┐           ┌─────────┐
              │  LLM    │                         │  Tools  │           │ Memory  │
              │(Nemotron│                         │  (7)    │           │ (SQLite)│
              │  Ultra) │                         └─────────┘           └─────────┘
              └─────────┘
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.12+
- pip
- Internet access (for NVIDIA API)

### 1. Clone / Download
```powershell
git clone https://github.com/YOUR_USERNAME/multi-tool-ai-agent.git
cd multi-tool-ai-agent
```

### 2. Install Dependencies
```powershell
pip install -r requirements.txt
```

### 3. Configure Environment
Copy the example file and fill in your API key:
```powershell
copy .env.example .env
```

Edit `.env` and set:
- `OPENAI_API_KEY` — Your NVIDIA Nemotron API key (from [build.nvidia.com](https://build.nvidia.com))
- `OPENAI_BASE_URL` — `https://integrate.api.nvidia.com/v1`
- `MODEL` — `nvidia/nemotron-3-ultra-550b-a55b`
- Optional: `BRAVE_API_KEY` for web search (free: 2000 queries/month)

### 4. Run the Agent
```powershell
chainlit run app.py --host 0.0.0.0 --port 8000 --headless
```

### 5. Open in Browser
- **Same PC:** `http://localhost:8000`
- **Other devices on Wi-Fi:** `http://<YOUR_IP>:8000`

To stop: `Ctrl+C` or `taskkill /PID <pid> /F`

---

## ⚙️ Configuration

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | LLM API key | *(required)* |
| `OPENAI_BASE_URL` | OpenAI-compatible endpoint | `https://integrate.api.nvidia.com/v1` |
| `MODEL` | Model name | `nvidia/nemotron-3-ultra-550b-a55b` |
| `STREAM` | Enable streaming | `true` |
| `AGENT_PROJECT` | System prompt profile | `default` (`coding`, `research`, `arabic`) |
| `MAX_STEPS` | Max ReAct steps per turn | `8` |
| `TEMPERATURE` | LLM temperature | `0.2` |
| `MAX_RETRIES` | LLM retry attempts | `2` |
| `MAX_HISTORY_TURNS` | Max conversation turns to replay | `6` |
| `FALLBACK_MODELS` | Comma-separated fallback models | *(empty)* |
| `BRAVE_API_KEY` | Brave Search API key | *(empty)* |
| `WORKSPACE_DIR` | File sandbox directory | `./workspace` |
| `DB_PATH` | SQLite memory database | `./data/memory.db` |

---

## 💡 Usage Examples

### Single tool
```
You: What time is it in Tokyo?
Agent: 🕐 It's currently 10:25 PM JST in Tokyo.
```

### Calculator
```
You: Calculate 45 * 32 + 100
Agent: 🧮 1,540
```

### File operations
```
You: Create a file notes.md with content: Meeting at 3 PM
Agent: ✍️ Created notes.md

You: Read notes.md
Agent: 📖 Meeting at 3 PM
```

### Web search
```
You: Search for Python 3.13 features
Agent: 🔍 [Search results with titles, snippets, and URLs]
```

### Python code execution
```
You: Execute python code: import math; print(math.pi)
Agent: 🐍 3.141592653589793
```

### Multi-tool chain
```
You: Search Bitcoin price and calculate 0.5 BTC in USD
Agent: 🔍 → 🌐 → 🧮 0.5 BTC = $23,531.50 USD
```

---

## 📁 Project Structure

```
ai-agent-studio/
├── app.py                      # Chainlit GUI entrypoint (streaming, guardrails, UI)
├── .env.example                # Environment variables template (copy to .env)
├── .gitignore                  # Git ignore rules
├── LICENSE                     # MIT License
├── PROJECT_SUMMARY.md          # Full project summary & security results
├── requirements.txt            # Python dependencies
├── Dockerfile                  # Optional: Docker support
├── docker-compose.yml          # Optional: Docker Compose
├── run.ps1                     # PowerShell runner
├── setup.ps1                   # Setup script
├── chainlit.md                 # Chainlit documentation
├── tests/                      # Evaluation harness
│   ├── cases.json              # Test cases
│   ├── e2e.py                  # End-to-end tests
│   ├── mock_server.py          # Mock LLM server
│   ├── smoke.py                # Smoke tests
│   └── __pycache__/
├── security-tests/             # Penetration test results
│   ├── cases.json
│   ├── run_security_tests.py
│   ├── artifacts/
│   └── SECURITY-REPORT.md
├── src/
│   ├── __init__.py
│   ├── agent.py                # ReAct agent loop (streaming + non-streaming)
│   ├── config.py               # Settings, project prompts, env loading
│   ├── llm.py                  # LLM client with retry/backoff + fallback models
│   ├── memory.py               # SQLite session memory with isolation
│   ├── tools.py                # 7 tools + SSRF protection + output sanitization
│   ├── eval.py                 # Evaluation script
│   └── __pycache__/
├── workspace/                  # File sandbox for read/write tools (gitignored)
└── data/
    └── memory.db               # SQLite conversation memory (gitignored)
```

---

## 🗺️ Roadmap

- [ ] Add RAG (document Q&A with Chroma/Qdrant)
- [ ] Add Langfuse/LangSmith observability
- [ ] Add per-tool authorization & human approval
- [ ] Deploy to Render / Railway / Hugging Face Spaces
- [ ] Add multi-agent orchestration (supervisor pattern)
- [ ] Add evaluation harness with RAGAS/DeepEval

---

## 📄 License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.

---

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📬 Contact

Built by **AI Agent Studio**  
For Upwork / freelance inquiries: [Your Upwork Profile Link]

---

**Made with ❤️ using Chainlit, OpenAI SDK, and NVIDIA Nemotron.**