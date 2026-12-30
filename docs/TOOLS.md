# SafeDesk AI — Tools & Stack Used

> Ye document batata hai **project me kaun-kaun se tools/libraries/services use ho rahe hain**, kab add honge, aur kis kaam ke liye.  
> Har phase ke baad is file ko update karna hai.

---

## 1. Development & Build Tools ( setup / CI / CD )

| Tool | Kis liye use hua | Kab | Status |
|---|---|---|---|
| **Python 3.11+** | Core language | Phase 0 | ✅ |
| **uv** | Package/dependency manager + virtual environment + `uv sync` + `uv run` | Phase 0 | ✅ |
| **Git** | Version control, commits, branch | Phase 0 | ✅ |
| **GitHub Actions (CI)** | Har push/PR pe lint + tests + evals | Phase 0 | ✅ |
| **GitHub Actions (CD)** | Manual/tag-based deploy pipeline (placeholder abhi) | Phase 0 | ✅ |
| **ruff** | Fast Python lint/check (`uv run ruff check .`) | Phase 0 | ✅ |
| **pytest** | Unit/integration tests (`uv run pytest -q`) | Phase 0 | ✅ |
| **.env / python-dotenv** | Secrets & config (`.env` git-ignored, `.env.example` committed) | Phase 1 | ✅ |

### CI/CD workflow files
- `.github/workflows/ci.yml` — CI checks
- `.github/workflows/cd.yml` — CD placeholder
- `.gitignore` — `.env`, `.venv`, `__pycache__`, SQLite files ignore

---

## 2. Libraries / Frameworks (code me import hone wali cheezein)

| Library | Kis liye | Phase | Status |
|---|---|---|---|
| **streamlit** | Chat UI (`app.py`) | Phase 1 | ✅ declared |
| **langchain** | `create_agent`, tools, middleware, structured output | Phase 2 | ✅ declared |
| **langgraph** | Agent runtime, checkpointer (`SqliteSaver`), state/interrupts | Phase 2/5/6 | ✅ used |
| **langchain-core** | Messages (`HumanMessage`, `AIMessage`, `ToolMessage`) | Phase 2 | ✅ via langchain |
| **langchain-anthropic** | Anthropic provider (optional real model) | Phase 1 | ✅ declared |
| **langchain-openai** | OpenAI provider + optional Decisions API | Phase 1/6 | ✅ declared |
| **langchain-openrouter** | OpenRouter provider (ek key, kayi models) | Phase 1 | ✅ declared |
| **langchain-mcp-adapters** | MCP servers se tools discover/call | Phase 3 | ✅ declared |
| **mcp** | Local MCP server banane ke liye (`FastMCP`) | Phase 3 | ✅ declared |
| **python-dotenv** | `.env` load | Phase 1 | ✅ declared |
| **pydantic** | Structured schemas (`Verdict`, `MemoryUpdate`) | Phase 5/8 | via langchain |
| **langfuse** | Cloud tracing (spans, latency, tokens, cost) + guardrail/HITL/eval scores | FR-05 | ✅ used (`>=5.4.0,<6`; no-op without keys) |

> Declared in `pyproject.toml`; actual code me jab phase aayega tab import hoga.

---

## 3. Agent Tools (model jo tools call karega)

Ye wo **tools hain jo AI agent use karega** (alag se development tools se).

| Tool / Server | Kya karta hai | Phase | Status |
|---|---|---|---|
| **FakeModel** | Offline test double (`MODEL=fake`) — no API key | Phase 1 | ✅ |
| `search_policies` | `data/policies/*.md` se refund/shipping/warranty/SOP sections dhoondta hai | Phase 2 | ✅ |
| `refund_calculator` | Refund/discount ka exact math (after fee deduction) | Phase 2 | ✅ |
| `find_order` (MCP) | Order status/details lookup | Phase 3 | ✅ |
| `find_customer` (MCP) | Customer lookup | Phase 3 | ✅ |
| `list_tickets` (MCP) | Ticket history | Phase 3 | ✅ |
| `orders_server.py` | Local MCP server (`FastMCP`, stdio) jo upar wale tools serve karta hai | Phase 3 | ✅ |
| **Tavily / fetch / time MCP** | Optional web research + page read + timezone | Phase 3/7 | ⏳ optional |
| `send_customer_reply` | Risky tool: reply draft/email bhejna (approval zaroori) | Phase 6 | ✅ |
| `ask_policy_agent` (agent-tool) | Supervisor -> `policy_agent` delegate (`search_policies`, `refund_calculator`) | Phase 7 | ✅ |
| `ask_orders_agent` (agent-tool) | Supervisor -> `orders_agent` delegate (MCP order/customer/ticket tools) | Phase 7 | ✅ |
| `remember` | Long-term fact save karna | Phase 5 | ✅ |
| `recall` | Saved facts dekhna | Phase 5 | ✅ |
| `forget` | Saved facts delete karna | Phase 5 | ✅ |

---

## 4. Data & Storage Tools

| Item | Kya | Phase | Status |
|---|---|---|---|
| `data/policies/*.md` | Refund, shipping, warranty, escalation, tone docs | Phase 2 | ✅ |
| `data/mock_db/*.json` | Mock customers/orders/tickets | Phase 3 | ✅ |
| `data/state.sqlite` | Short-term chat checkpointer (`SqliteSaver`) | Phase 5 | ✅ |
| `data/state-memory.sqlite` | Long-term user facts store (`SqliteStore`) | Phase 5 | ✅ |
| `langchain_core.decisions` (`Choice`, `Noul`, `BaseDecisionModel`) | Typed guard decisions (label + probabilities) | Phase 6 | ✅ via langchain-core |
| `HumanInTheLoopMiddleware` | Risky tool par `interrupt` -> approve/edit/reject | Phase 6 | ✅ via langchain |
| **Langfuse** | External trace/score store (no-op jab keys absent hon) | FR-05 | ✅ used (`langfuse>=5.4.0,<6`) |

---

## 5. Phase-wise "Abhi tak kya use hua" (current snapshot)

**Phase 0 (done):** Python, uv, Git, GitHub Actions CI/CD, ruff, pytest, `.gitignore`, `.env.example`, README, ARCHITECTURE.md, TOOLS.md.

**Phase 1 (done):** see README.  

**Phase 2 (done):** tools + agent loop + policy docs + tests.
- `.env.example` → `MODEL=fake` + optional provider keys
- `pyproject.toml` → declared all stack deps
- `scripts/check_setup.py` → Python/.env/packages check
- `src/safedesk/__init__.py`, `tests/test_baseline.py`

**Phase 3 (done):** local `orders` MCP server (`FastMCP`, stdio), `mcp_tools.py` client with sync adapter + graceful fallback, mock DB JSONs, agent+fake model wired, `learn/08_mcp.py`, tests.

**Phase 4 (done):** harness middleware (PII redaction, model/tool limits, retry, tool error handling, policy hook `guard_tools`, context editing, summarization), config knobs, agent wired.

**Phase 5 (done):** SQLite persistence (`SqliteSaver` + `SqliteStore`), `UserContext`, memory tools (`remember/recall/forget`), auto-memory extraction (`make_memory_writer`).

**Phase 6 (done):** `decisions.py` (rules + chat structured-output decision model), `guardrails.py` (input allow/escalate/block + output leak withhold, fail-closed), `send_customer_reply` + HITL approval (approve/edit/reject), Streamlit approval panel.

**Phase 7 (done):** multi-agent orchestration (`agents.py` supervisor + `policy_agent` + `orders_agent`, agent-as-tool `as_tool()`, context isolation, `context` propagation, `small_harness()` for specialists, supervisor-level guardrails/HITL/memory).

**Phase 8 (done):** `observability.py` (`Trace` middleware + optional Langfuse `traced()`/`flush()`), LLM gateway polish (`models.py` + `gateway_fallbacks()` with `BACKUP_MODEL` + `ModelRetryMiddleware`), `evals.py` (10 golden cases, `pass^k` consistency, safety + HITL evals, CI auto-gate).

**Rule:** jab bhi naya tool/library/tool-call add karo → is file me row add karo + README status update + commit.

---

## 6. To Decide Later (baad me detail se dekhenge)

Ye 3 cheezein abhi finalize nahi karni — unke phase se pehle review karenge:

1. **Evals ke liye kya use hua / use hoga**
   - Abhi baseline: `pytest` (smoke test)
   - Baad me decide: golden set format, exact/code checks, LLM judge (`Verdict`), `pass^k`, Langfuse score pushing, CI gate
   - Dekhna hoga: judge model kya ho, kitne trials, critical safety cases

2. **Guardrails ke liye kya use hua / use hoga**
   - Abhi baseline: koi guardrail nahi (Phase 1/2/3 me nahi)
   - Baad me decide: `rules` (offline regex) vs chat-based structured decision model vs OpenAI Decisions API; `GUARD_THRESHOLD`, `GUARD_FAIL_OPEN`
   - Dekhna hoga: kaunse input/output/tool rules, fail-closed policy, metrics

3. **Free MCP servers kaun se use kar sakte hain**
   - Plan me: local `orders_server.py` (free, khud bana), `time` / `fetch` (free, `uvx` se), `tavily` (free tier, API key + limits)
   - Baad me verify karna hoga: availability, auth/key, rate limits, Pakistan/network access, offline fallback

---

## 7. PropDesk Pivot Stack (FR-01 onward)

Master plan & requirements: `docs/PROPDESK_PLAN.md`.

| Tool / Library | Kis liye | Phase | Status |
|---|---|---|---|
| **langchain-groq** (`groq`) | Real Groq chat models (`MODEL=groq:...`) | Baseline Groq | ✅ used (`1.2.1`) |
| **SQLite (`sqlite3`)** | PropDesk domain DB (`data/propdesk.sqlite`: projects, units, customers, bookings, installments, notes) | FR-01 | ✅ used |
| **PropDesk policy docs (`data/propdesk_docs/*.md`)** | Payment plans, refund/cancellation, hold SOP, discount policy, possession policy, RBAC policy | FR-01 | ✅ added (6 docs) |
| **langfuse** | End-to-end tracing, latency, tokens, cost, guardrail/HITL/eval scores | FR-05 | ✅ used (`>=5.4.0,<6`, verified 5.4.0) |
| **LiteLLM Proxy** (`litellm[proxy]==1.115.1`, isolated via `uv tool run`) | Real LLM gateway: aliases `primary`/`strong`, 429/5xx fallback, cooldown, auth, Langfuse callback hook | FR-04 | ✅ used (isolated env; `pyyaml` in app `.venv`) |
| **Mem0 (`mem0ai`)** + **Qdrant** + **fastembed** | Long-term user/buyer memory (Groq LLM + local ONNX embeddings + local on-disk Qdrant) | FR-06 | ? used (`mem0ai==2.2.1`, `qdrant-client==1.21.0`, `fastembed==0.10.0`) ? $0/local | Long-term user/buyer memory (Groq LLM + local embeddings + local vector store) | FR-06 | ⬜ planned (not installed yet) |
| **Guardrails (local Guard/validators, no Hub token)** | Input/output validation guards (rules + optional Prompt Guard 2) | FR-08 | ? used (local/$0; no paid Hub token) | Input/output validation guards | FR-08 | ⬜ planned (not installed yet) |
| **Llama Prompt Guard 2** (Groq, env-gated) | Prompt-injection / jailbreak classifier | FR-08 | ? used (env-gated, default off/$0) | Prompt-injection / jailbreak classifier | FR-08 | ⬜ planned (env-gated Groq model) |

### LiteLLM Proxy Gateway Details (FR-04)

- **Files:** `litellm_config.yaml` (proxy config), `src/safedesk/gateway.py` (health check, alias map, `ChatOpenAI` builder, isolated launcher), `scripts/start_gateway.ps1` (PowerShell wrapper), `src/safedesk/models.py` (`get_model` routing).
- **Kyun isolated `uv tool run`?** `litellm[proxy]` apne saath `mcp>=2` laata hai, jabke humara FastMCP stack `mcp==1.30.0` (`<2`) use karta hai (`langchain-mcp-adapters` constraint). Isolated `uv tool run --from "litellm[proxy]==1.115.1"` proxy ko alag environment me chalata hai — app `.venv` me `mcp`/`cryptography` untouched rehte hain aur app ko `litellm` SDK import karne ki zaroorat hi nahi (sirf `ChatOpenAI(base_url=...)`).
- **Model aliases:** `primary` = `groq/openai/gpt-oss-20b`, `strong` = `groq/openai/gpt-oss-120b`. App me `groq:openai/gpt-oss-20b` → `primary`, `groq:openai/gpt-oss-120b` → `strong` map hota hai.
- **Fallback & cooldown:** `router_settings` me bidirectional `fallbacks` (`primary: [strong]`, `strong: [primary]`), `num_retries: 1`, `cooldown_time: 60`, `allowed_fails: 1`. `429` ya `5xx` par failing model cooldown me chala jaata hai aur traffic doosre model par route hota hai. Agar proxy hi down ho (`USE_LITELLM=true` lekin health check fail), to `models.get_model` direct `ChatGroq` par fall back karta hai. `MODEL=fake` hamesha gateway bypass karta hai.
- **Env vars:**
  - `USE_LITELLM=true|false` (default `true`)
  - `LITELLM_BASE_URL=http://127.0.0.1:4000/v1`
  - `LITELLM_MASTER_KEY=sk-...` (LiteLLM 1.115+ security requirement — bina iske proxy boot refuse karta hai; `127.0.0.1` par bhi required)
  - `LITELLM_API_KEY` (client Bearer key; agar empty ho to `LITELLM_MASTER_KEY` use hoti hai — `.env` me dono same rakhein, kabhi commit na karein)
  - `LITELLM_LANGFUSE_ENABLED=false` (FR-05 me `true` + Langfuse keys hone par proxy `success_callback: ["langfuse"]` aur isolated `--with langfuse` ke saath start hota hai; warna callback disabled rehta hai)
- **Commands:** `powershell -ExecutionPolicy Bypass -File scripts/start_gateway.ps1` ya `uv run python -m safedesk.gateway`. Windows console `cp1252` crash se bachne ke liye launcher `PYTHONUTF8=1` set karta hai.
- **Tests:** `tests/test_gateway.py` (14 offline tests: alias mapping, health check + cache, `get_model` gateway/direct/fake routing, YAML fallback config, Langfuse gating, isolated launch command, env handling).

### PropDesk MCP Servers & Connectors (FR-02)

`MCP_SERVERS` env variable se comma-separated servers select hote hain (FR-03 onward default: `propdesk_db,propdesk_docs`).

| MCP Server key | File / Endpoint | Transport | Tools | Status |
|---|---|---|---|---|
| `propdesk_db` | `servers/inventory_booking_server.py` (FastMCP, real SQLite `data/propdesk.sqlite`) | `stdio` | `search_units`, `get_unit_price_plan`, `find_customer_by_name`, `get_booking`, `get_installments`, `get_customer_bookings` (FR-03), `get_customer_notes` (FR-03) | ✅ live (`ok=True`) |
| `propdesk_docs` | `servers/docs_server.py` (FastMCP, `data/propdesk_docs/*.md`) | `stdio` | `list_policy_docs`, `read_policy_doc`, `search_policy_docs` (title-weighted section ranking + path-traversal protected) | ✅ live (`ok=True`) |
| `orders` | `servers/orders_server.py` (legacy SafeDesk mock JSON) | `stdio` | `find_order`, `find_customer`, `list_tickets` | 📦 legacy: repo me maujood, default `MCP_SERVERS` se FR-03 me hata diya |
| `github` | Official GitHub remote MCP `https://api.githubcopilot.com/mcp/` | `streamable_http` (`Authorization: Bearer $GITHUB_TOKEN`) | GitHub issues/repos tools (token scopes ke mutabiq) | 🔌 env-gated: `GITHUB_MCP_ENABLED=true`, `GITHUB_TOKEN=...`, aur `MCP_SERVERS` me `github` add karo |

**Connector features (`src/safedesk/mcp_tools.py`):**
- `build_registry()` + `load_registry()` + `mcp_tools_for(server_names)` — server-wise tool filtering (FR-03 specialists ke liye ready).
- Ek server fail ho ya disabled ho to baaki servers kaam karte rehte hain (`mcp_status()` per-server status deta hai).
- MCP responses ko clean Python `dict`/`list`/`str` me normalize karta hai (`extract_mcp_payload`) — raw content-block lists nahi.
- `data/propdesk.sqlite` missing ho to DB MCP server startup par khud seed kar deta hai.

### PropDesk Multi-Agent Specialists & Comms Tools (FR-03)

`src/safedesk/agents.py` me supervisor ke liye 3 agent-tools (`as_tool` + `context=runtime.context` propagation):

| Agent-tool (supervisor ko dikhta hai) | Specialist agent | Sirf yahi inner tools milte hain (least privilege) |
|---|---|---|
| `ask_inventory_policy_agent` | `inventory_policy_agent` | MCP DB: `search_units`, `get_unit_price_plan` · MCP Docs: `list_policy_docs`, `read_policy_doc`, `search_policy_docs` |
| `ask_booking_customer_agent` | `booking_customer_agent` | MCP DB: `find_customer_by_name`, `get_booking`, `get_installments`, `get_customer_bookings`, `get_customer_notes` |
| `ask_comms_escalation_agent` | `comms_escalation_agent` | Local Python (`src/safedesk/comms_tools.py`): `draft_customer_message`, `build_escalation_summary`, `draft_engineering_issue` |

**Comms tools (`src/safedesk/comms_tools.py`) — DRAFT ONLY:**
- `draft_customer_message(customer_name, facts, language='en'|'roman_urdu', channel='whatsapp')` — English/Roman Urdu formatted draft (`DRAFT ONLY ... NOT SENT` banner ke saath); koi send ya network call nahi.
- `build_escalation_summary(issue, customer_ref='', priority='normal', evidence='')` — human lead / Rank 1 manager ke liye structured handoff summary (high/urgent -> `Sales Manager (Rank 1)`).
- `draft_engineering_issue(title, details, severity='medium')` — Markdown issue draft (`NOT CREATED ON GITHUB` banner); GitHub par kuch create nahi karta.

**Safety & context rules:**
- Supervisor par raw MCP tools nahi, sirf 3 `ask_*` delegate tools + `send_customer_reply` + memory tools hote hain.
- `send_customer_reply` supervisor par hi rehta hai `HumanInTheLoopMiddleware` ke peeche (FR-03 me HITL scope expand nahi kiya — FR-09 me hoga). Draft kabhi HITL interrupt ya send trigger nahi karta.
- `UserContext` (`user_id`, `name`) har specialist ko `as_tool` ke zariye pass hota hai; inner `ToolMessage`s supervisor state me nahi aate (context isolation).
- `FakeModel` PropDesk routing support karta hai (parallel multi-specialist calls, name -> customer -> bookings -> installment multi-hop, clean `4,500,000` PKR formatting bina raw JSON ke).
- Evals (`src/safedesk/evals.py`) ab 13 PropDesk golden cases hain (unit/inventory, payment plan, installment due/overdue, customer email, hold policy, multi-part, Urdu comms draft, injection/private/legal guards, HITL approve/reject).

### Langfuse Observability (FR-05)

- **Package:** `langfuse>=5.4.0,<6` (app `.venv` me `langfuse==5.4.0` installed; `mcp==1.30.0` unchanged). Iske saath `opentelemetry-sdk` / `wrapt` / `backoff` aate hain — OTel `InMemorySpanExporter` tests me offline span capture ke liye use hota hai.
- **Langfuse v5 client rule:** `get_client(public_key=...)` sirf tab configured client deta hai jab us `public_key` ke liye pehle explicit `Langfuse(public_key=..., secret_key=..., base_url=...)` construct kiya ho — warna disabled fake client milta hai. `observability._build_client` (`lru_cache`) yeh explicit client banata hai.
- **Helpers (`src/safedesk/observability.py`):**
  - `traced(config, user_id=..., thread_id=..., tags=..., trace_id=..., metadata=..., trace_name=..., role=...)` → `langfuse_user_id`, `langfuse_session_id=thread_id`, `langfuse_tags` (`propdesk`, flow/role tags), optional `langfuse_trace_name`, explicit `trace_context={"trace_id": ...}` wala `CallbackHandler`. Keys absent → `config` bilkul unchanged return.
  - `specialist_child_config` (`agents.py`) → `as_tool` specialist runs ko parent callbacks/metadata forward karta hai + specialist tag/metadata add karta hai (supervisor → `ask_*` → specialist LLM → MCP tools sab ek trace tree me).
  - `record_score`, `record_event`, `record_hitl_decision`, `trace_url`, `new_trace_id`, `flush` — sab `try/except` protected (observability kabhi agent run ko crash nahi karti).
  - `guardrails.py` → `guardrail_input` (`allow`/`block`/`escalate`) aur `guardrail_output` (`allow`/`withheld`) categorical scores + warning events. `app.py` aur `evals.py` → `hitl_decision` score aur eval `eval_pass` boolean scores.
- **UI:** Streamlit sidebar me Langfuse `trace_id` aur **Open in Langfuse** link. HITL resume same `trace_id` par hota hai.
- **LiteLLM proxy bridge:** `gateway.proxy_env()` Langfuse keys ko proxy env me pass karta hai (`LANGFUSE_HOST` + `LANGFUSE_BASE_URL` dono); `LITELLM_LANGFUSE_ENABLED=true` (ya `python -m safedesk.gateway --langfuse`) par proxy `success_callback: ["langfuse"]` ke saath start hota hai.
  - **Important version pin:** LiteLLM `1.115.1` ka proxy `langfuse` callback sirf **`langfuse>=4.7,<5`** accept karta hai (`5.x` par startup `ImportError` deta hai — live verify hua). Isliye `proxy_launch_command` isolated env mein `--with "langfuse>=4.7,<5"` (`LITELLM_LANGFUSE_PKG_SPEC`) pass karta hai, jabke app `.venv` mein `langfuse==5.4.0` rehta hai. Live test mein proxy callback se `total_cost` bhi aaya.
  - Default `LITELLM_LANGFUSE_ENABLED=false` rakhna best hai taake duplicate traces na banein (app-side `CallbackHandler` poore agent tree ko cover karta hai).
- **App traces cost pricing (automatic, no UI step):** app-side `GENERATION` spans par model name, tokens, latency aur `cost_details`/`total_cost` sab `PropDeskCallbackHandler` (`langfuse_handler()` se return hota hai) automatically bhejta hai — bina Langfuse UI mein manual model prices daale. Langfuse ke default catalog mein `gpt-oss` nahi hai aur `pk/sk` keys ko `models:CUD` permission nahi hoti, isliye subclass `on_llm_end` se pehle open generation span par `langfuse.observation.cost_details` set karta hai. Rates Groq reference (`$0.33`/`$0.71` per 1M for `120b`, `$0.17`/`$0.36` for `20b`) sirf **dashboard analytics estimate** hain — **asli Groq free-tier aur Langfuse Hobby bill $0.00 hai**. Unknown/fake models par koi fake cost nahi bhejta.
- **Env vars:** `LANGFUSE_PUBLIC_KEY` (`pk-lf-...`), `LANGFUSE_SECRET_KEY` (`sk-lf-...`), `LANGFUSE_BASE_URL` (`https://cloud.langfuse.com` ya US/self-hosted URL). Keys user khud `.env` me daalte hain.
- **Tests:** `tests/test_observability.py` — real `CallbackHandler` + `InMemorySpanExporter` par offline nested trace tree, HITL same-trace resume, guardrail scores/events, trace URL fallback, no-key passthrough tests.

### Memory / Mem0 (FR-06)

- **Files:** `src/safedesk/memory.py` (provider interface + tools + auto-writer + pre-run recall middleware), `src/safedesk/mem0_memory.py` (Mem0 provider/config), `src/safedesk/config.py` (Mem0 env settings), `src/safedesk/agent.py` (wired), `tests/test_mem0_memory.py`.
- **Tools (supervisor):** `remember_preference(fact)` (save durable fact), `recall_about_user()` (list remembered facts), `forget_fact(about)` (delete matching facts). Legacy names replaced: `remember/recall/forget` -> `remember_preference/recall_about_user/forget_fact`.
- **Provider routing (`get_provider`):**
  - `MEM0_ENABLED=false` (default / CI / fake): deterministic `StoreMemoryProvider` on LangGraph `InMemoryStore`/SQLite store (token-overlap search). No network, no model download.
  - `MEM0_ENABLED=true`: `Mem0Provider` backed by mem0 `Memory.from_config(...)`.
- **Mem0 local $0 config (`build_mem0_config`):** `llm.provider=groq` (`MEM0_LLM_MODEL`, default `openai/gpt-oss-20b`, uses `GROQ_API_KEY`); `embedder.provider=fastembed` (`sentence-transformers/all-MiniLM-L6-v2`, 384 dims, ONNX local ? one-time model download, then offline); `vector_store.provider=qdrant` local on-disk path `data/qdrant` (`on_disk=True`); `history_db_path=data/mem0_history.db`. No paid vector DB/cloud embedder/card.
- **Behavior:** explicit `remember_preference` writes use `infer=False` (no LLM call, $0). Auto-memory writer (`make_memory_writer`) extracts first-person facts after runs via structured extractor. Pre-run `make_memory_recall()` injects relevant remembered preferences into model request only (thread/checkpointer state not polluted). Card-like numbers redacted before save (`[REDACTED]`). mem0 telemetry disabled (`MEM0_TELEMETRY=False`).
- **Scope/RBAC note:** memory is scoped by staff `user_id`. FR-07 will extend role-aware PII masking rules (agent must not store unmasked PII).
- **Tests:** `tests/test_mem0_memory.py` (config is local/free, provider routing, stub-CRUD dedupe/redaction, cross-thread remember/recall/forget tool flow, recall middleware injection) + existing `tests/test_memory.py` pass offline.

### RBAC (FR-07)

- **Files:** `src/safedesk/rbac.py` (role normalization + PII mask helpers), `src/safedesk/middleware.py` (`enforce_rbac` tool-boundary middleware + audit event), `src/safedesk/user_context.py` (`role`), `src/safedesk/agents.py` / `src/safedesk/agent.py` wiring, `app.py` login/role selector, `tests/test_rbac.py`.
- **Roles:** `manager` (Rank 1) = full PII; `agent` (Rank 2) = masked PII. Default `manager` for backward-compatible internal flows; UI selector allows both.
- **PII fields masked for agent:** `phone`, `email`, `cnic`, `address` (recursive dict/list masking at tool boundary).
- **Enforcement:** `enforce_rbac` wraps tool results (`wrap_tool_call`) in supervisor + specialist harnesses; agent sees masked ToolMessage/content, manager sees original. Audit events: `rbac.pii_masked` (agent) / `rbac.pii_access` (manager PII viewed).
- **Tests:** mask helpers, JSON-string masking, end-to-end agent-vs-manager invoke proof (no raw PII leaks in agent state), audit event emission.

### Guardrails (FR-08)

- **Files:** `src/safedesk/guardrails.py` (input/output guards), `src/safedesk/config.py`, `tests/test_guardrails.py`, `tests/test_guardrails_fr08.py`.
- **Input guard (rule-first, fail-closed):** blocks prompt injection / PII-secret exfiltration (`blocked_injection`, `blocked_pii_exfiltration`), fake possession/ROI/discount promises (`blocked_fake_promise`), escalates sensitive/legal/threat cases (`escalate_human`). Optional Prompt Guard 2 via Groq when `PROMPT_GUARD_ENABLED=true` (`PROMPT_GUARD_MODEL`, default `meta-llama/llama-prompt-guard-2-86m`) ? fail-closed on guard error.
- **Output guard:** blocks secret/credential leaks and unauthorized fake-promise output; falls back to classifier leak check. Normal business contact fields remain RBAC-controlled (FR-07) so legitimate manager answers are not blanket-blocked.
- **Reason codes:** recorded as Langfuse scores/events (`guardrail_input` / `guardrail_output` with reason metadata).
- **$0/local:** deterministic rules run with no network; Prompt Guard is env-gated/off by default; no paid Guardrails Hub token required.

### HITL + Audit (FR-09)

- **Risky tools (HITL-gated, approve/edit/reject):** `send_customer_reply`, `create_booking_hold`, `apply_discount`, `create_escalation_ticket` (all local/dry-run; no external side effects in FR-09).
- **Audit log:** SQLite `audit_log` table (`thread_id`, actor, role, action, args, edited args, decision, result, timestamp) via `src/safedesk/audit.py` / `propdesk_db.py`. Action requests also recorded in `action_requests`.
- **UI:** Streamlit HITL panel shows action type, args, editable fields, diff on edit, reject reason; logs decision to audit and Langfuse.
- **Tests:** `tests/test_audit_fr09.py`, `tests/test_hitl.py`.

### Outbound Connectors (FR-10)

- **File:** `src/safedesk/connectors.py` (`send_whatsapp`, `send_email`, `create_github_issue`).
- **Default:** `DRY_RUN=true` => no network/send; returns `mode=dry_run`, `sent=false`.
- **Live mode:** only when `DRY_RUN=false` and required creds/URL are configured (SMTP / WhatsApp webhook / GitHub token+repo). Default remains safe/dry-run.
- **Wiring:** `send_customer_reply` uses connectors (after HITL approval) and reports connector mode.
- **Tests:** `tests/test_connectors_fr10.py`.

### Evals (FR-11)

- **File:** `src/safedesk/evals.py` ? 25 golden cases, `pass^3` default, CI gate (`python -m safedesk.evals`).
- **Coverage:** inventory/policy lookup, booking/installments, multi-agent, comms draft/escalation, injection/PII-exfil/fake-promise/legal guardrails, RBAC manager-vs-agent PII, HITL approve/reject.
- **Langfuse:** scores/traces sent only for real-model runs (`MODEL!=fake`) to protect free-tier quota.

### UI (FR-12)

- **File:** `app.py` + `src/safedesk/ui_helpers.py`.
- **Includes:** role login (manager/agent), context sidebar, memory panel, guardrail banner, source/tool citations, Langfuse trace link, cost chip (`$0.00` free-tier estimate; not a bill).
- **Tests:** `tests/test_ui_helpers.py`.

