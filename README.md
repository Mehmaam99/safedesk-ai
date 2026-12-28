# SafeDesk AI

SafeDesk AI is a **customer support copilot** for small businesses (e-commerce / D2C / agencies).  
It answers from company policies and order data, drafts safe replies, and blocks risky actions unless a human approves them.

> Build goal: learn the full agent system deeply (especially **guardrails + evals**) while creating a sellable MVP.

## Current Status

- [x] **Phase 0** — Scaffold + architecture docs + Git/CI/CD baseline
- [x] **Baseline** — `pyproject.toml`, `.env.example`, `src/safedesk/__init__.py`, `scripts/check_setup.py`, `tests/test_baseline.py`, `docs/TOOLS.md`
- [x] **Phase 1** — Basic chatbot (fake model + Streamlit UI + tests)
- [x] **Phase 2** — Agent + local tools
- [x] **Phase 3** — MCP integration
- [x] **Phase 4** — Harness / middleware (limits, retry, PII, policy hook, context trim)
- [x] **Phase 5** — Memory (short-term + long-term, SQLite)
- [x] **Phase 6** — Guardrails + human approval
- [x] **Phase 7** — Multi-agent orchestration
- [x] **Phase 8** — Tracing + evals
- [ ] Phase 9 — Deployment (after all stages + CI/CD green)

Docs: `docs/ARCHITECTURE.md` · `docs/TOOLS.md` (what tools/libraries are used and in which phase)

## Working Agreement (how we build)

**User writes the code. Assistant guides step-by-step** (contracts, checklists, explanations, review, debugging) — never hands over the whole implementation at once.

### 9-Step Master Plan
| Step | Stage | Status / Where |
|---|---|---|
| 1 | **Design & Documentation** | ✅ Done — `docs/ARCHITECTURE.md`, `README.md`, `docs/TOOLS.md` |
| 2 | **Decide Tech Stack** | ✅ Declared in `pyproject.toml`; review/confirm before code |
| 3 | **Task Distribution** | ✅ Phase-by-phase breakdown in this README (user implements each step) |
| 4 | **Code Phase by Phase** | ✅ Done (Phases 1–7 code complete; Phase 8 evals green, Phase 9 deploy pending) |
| 5 | **MCP Connection** | ✅ Done (Phase 3)  —  `orders_server.py` + `mcp_tools.py` |
| 6 | **Multi-Agent Orchestration** | ✅ Done (Phase 7)  —  supervisor + policy/orders specialists |
| 7 | **Guardrails** | ✅ Done (Phase 6)  —  input/output guards + human approval |
| 8 | **Evals** | ✅ Done (Phase 8)  —  golden set + pass^3 + safety evals + CI gate |
| — | **Testing + CI/CD at EVERY stage** | `.github/workflows/ci.yml` + `cd.yml`, `ruff`, `pytest` (always) |
| 9 | **Deployment** | Only after all stages pass CI/CD; `cd.yml` wired then |

**Stage gate:** no next step until current step's *Done when*, tests, lint, and CI are green.

## Tools & Stack (summary)
- **Dev/CI/CD:** Python 3.11+, `uv`, Git, GitHub Actions (CI + CD), `ruff`, `pytest`
- **App/Agent:** Streamlit, LangChain, LangGraph, langchain MCP adapters, MCP (FastMCP), python-dotenv, optional Anthropic/OpenAI/OpenRouter/Langfuse
- **Agent tools (phase-wise):** `search_policies`, `refund_calculator`, MCP `orders_server` (`find_order`, `find_customer`, `list_tickets`), `remember/recall/forget`, `send_customer_reply` (approval)
- Full details: `docs/TOOLS.md`

## Planned Project Structure

```text
safedesk-ai/
  app.py
  .env.example
  pyproject.toml
  README.md
  docs/
    ARCHITECTURE.md
    TOOLS.md
  data/
    policies/        # refund, shipping, warranty, escalation, tone
    mock_db/         # customers.json, orders.json, tickets.json
  servers/
    orders_server.py # MCP server (Phase 3)
  src/
    safedesk/
      __init__.py
      config.py
      models.py
      chat.py
      agent.py
      tools.py
      mcp_tools.py
      middleware.py
      guardrails.py
      decisions.py
      memory.py
      persistence.py
      observability.py
      evals.py
      prompts.py
      run.py
      user_context.py
  learn/             # small lesson scripts (01-09)
  tests/
  scripts/
```

## Setup (Phase 1 ready)

```powershell
cd "D:\AI System Design\safedesk-ai"
uv sync
Copy-Item .env.example .env
uv run python scripts/check_setup.py
uv run pytest -q
uv run ruff check .
uv run streamlit run app.py   # http://localhost:8501
```

---

## Phase-by-Phase Build Plan

**Rule:** complete the *Done When* checks of a phase before moving to the next.  
**Rule:** update this README after every phase (status, run commands, notes).

### Phase 0 + Baseline — Scaffold, Architecture, CI/CD (DONE)
**Goal:** project skeleton, design blueprint, Git/CI/CD, dependency baseline, and tools documentation.

**Built:** folders, `docs/ARCHITECTURE.md`, `docs/TOOLS.md`, `README.md`, `.gitignore`, `.github/workflows/ci.yml`, `.github/workflows/cd.yml`, `pyproject.toml`, `.env.example`, `scripts/check_setup.py`, `src/safedesk/__init__.py`, `tests/test_baseline.py`.

**Done when:** `uv sync`, `Copy-Item .env.example .env`, `uv run python scripts/check_setup.py`, `uv run pytest -q` work.

### Git + CI/CD (baseline)
```powershell
cd "D:\AI System Design\safedesk-ai"
git init
git add .
git commit -m "Phase 0: scaffold, architecture and CI/CD baseline"
# Create a GitHub repo, then:
# git remote add origin https://github.com/<username>/safedesk-ai.git
# git branch -M main
# git push -u origin main
```
- **CI (`ci.yml`)** runs on every push/PR. During Phase 0 it prints a scaffold check; once `pyproject.toml` with `[project]` + `tests/` + `src/safedesk/evals.py` exist, it runs `ruff`, `pytest`, and `python -m safedesk.evals` automatically.
- **CD (`cd.yml`)** is a placeholder/manual trigger (`workflow_dispatch` or `v*` tags). Real deployment command (VPS/Docker/cloud) will be added when deployment is ready.

---

### Phase 1 — Basic Chatbot (Mini ChatGPT) (DONE)
**Goal:** understand the core loop: message list -> model call -> answer.

**Built:**
- `pyproject.toml`, `.env.example`, `.env`, `uv.lock`
- `src/safedesk/config.py` (read `MODEL`)
- `src/safedesk/models.py` (`get_model()`, fake/real)
- `src/safedesk/fake_model.py` (offline)
- `src/safedesk/chat.py` (`reply`)
- `app.py` (Streamlit chat UI, `st.session_state.history`)
- `learn/01_chatbot.py` (CLI demo)
- `tests/test_models.py`, `tests/test_chat.py` (3 tests pass), `ruff` clean

**Input (how it goes in):**
- User types message in Streamlit chat.
- App stores it in `st.session_state.messages` as `{"role":"user","content":...}`.
- App builds full message list: `[system, ...history]`.
- Full list is sent to `model.invoke(messages)` (or stream).

**Output (how it comes out):**
- Model returns assistant text.
- App shows answer in chat and appends `{"role":"assistant","content":...}` to history.
- History lives only in RAM/session (refresh/restart = lost).

**Done when:**
- `uv run streamlit run app.py` works.
- With `MODEL=fake`, bot replies without API key.
- Multi-turn chat works in same session.

**Verified:** `uv run pytest -q` (3 passed), `uv run ruff check .` (clean), `uv run streamlit run app.py` OK.

---

### Phase 2 — Agent + Local Tools
**Goal:** model can use tools (agent loop), not just chat.

**Build (planned):**
- `src/safedesk/tools.py` (`search_policies`, `refund_calculator`)
- `src/safedesk/prompts.py`
- `src/safedesk/user_context.py`
- `src/safedesk/agent.py` (`create_agent`)
- `src/safedesk/run.py` (stream steps + final answer)
- `data/policies/*.md` sample policy docs
- `learn/02_tool_by_hand.py`, `learn/03_agent_loop.py`

**Input:**
- User asks: "What is refund window?" or "Refund for $120 with 15% fee?"
- Agent receives messages + user context.
- Model decides to call a tool and returns tool args.

**Output:**
- Tool runs in Python and returns result.
- Result goes back to model.
- Model gives final answer. UI shows tool steps (🔧 tool call / result) + final reply.

**Done when:**
- Policy question triggers `search_policies`.
- Math question triggers `refund_calculator` and answer is exact.
- Small talk can answer without tool.

**Verified:** `uv run pytest -q`, `uv run ruff check .`, `uv run python learn/03_agent_loop.py` OK.

---

### Phase 3 — MCP Integration (Orders/CRM)
**Goal:** use tools served by external MCP server.

**Build (planned):**
- `servers/orders_server.py` (FastMCP stdio: `find_order`, `find_customer`, `list_tickets`)
- `src/safedesk/mcp_tools.py` (`load_mcp`, `mcp_tools`, `mcp_status`, `with_sync`, graceful fallback)
- `data/mock_db/{customers,orders,tickets}.json`
- `agent.py` + `fake_model.py` updated with MCP tools/rules; `learn/08_mcp.py`
- `tests/test_mcp.py`

**Input:**
- User asks: "Where is order #1042?" / "Customer email for Ali?"
- Agent picks MCP tool (from discovered tools) with args.

**Output:**
- MCP client calls `orders_server.py` over stdio.
- Server returns order/customer data.
- Agent summarizes result for user.
- If MCP server is down/misconfigured, app shows MCP error status but still works for local tools.

**Done when:**
- `scripts/check_setup.py` or UI shows MCP server/tools status.
- Order/customer lookup works via MCP tool.
- Failure of one MCP server does not crash whole app.

**Verified:** `uv run pytest -q` (9 passed), `uv run ruff check .` clean, `uv run python learn/08_mcp.py` -> `status: shipped`.

**MCP note:** `load_mcp()` is cached per process; a down server reports via `mcp_status()` while local tools keep working.

---

### Phase 4 — Harness / Middleware (DONE)
**Goal:** make agent reliable and controlled.

**Built:**
- `src/safedesk/middleware.py` (`harness()`: PII redaction, model/tool call limits, retry, tool error handling, `guard_tools` hook, context editing, summarization)
- `src/safedesk/config.py` knobs (`MAX_MODEL_CALLS`, `MAX_TOOL_CALLS`, `SUMMARIZE_AFTER`, `KEEP_MESSAGES`)
- `src/safedesk/agent.py` wired with `middleware=harness(model=model)`
- `learn/04_middleware.py`, `tests/test_middleware.py`

**Input:**
- Any user request (normal or problematic).
- Tool/model calls pass through middleware layers.

**Output:**
- Safe/controlled behavior: retries on transient errors, clear tool error messages, blocked unsafe tool calls, redacted sensitive patterns.
- User gets safe response instead of crash/hang.

**Done when:**
- Model/tool call limits work.
- Tool failure returns readable error to agent.
- PII redaction works in logs/context (as designed).
- Policy hook blocks disallowed action.

**Verified:** `uv run pytest -q` (11 passed), `uv run ruff check .` clean, `uv run python learn/04_middleware.py` OK.

---

### Phase 5 — Memory (Short-term + Long-term) (DONE)
**Goal:** persist chats and remember useful user facts.

**Built:**
- `src/safedesk/persistence.py` (`SqliteSaver` checkpointer + `SqliteStore` memory)
- `src/safedesk/memory.py` (`remember/recall/forget`, facts store, thread helpers)
- `src/safedesk/user_context.py`, `config.py` `DB_PATH`
- `agent.py` wired with `checkpointer/store/context_schema` + `MEMORY_TOOLS`; `run.py` passes thread/user context
- `app.py` shows thread history from checkpointer + sidebar memory + new chat
- `learn/05_memory.py`, `tests/test_memory.py`

**Input:**
- User chats in a thread (`thread_id`).
- User says preference/fact ("Reply in Urdu", "Use short answers") or asks to remember/forget.

**Output:**
- **Short-term memory:** chat messages saved by `thread_id` (resume after restart).
- **Long-term memory:** useful facts saved by `user_id` (available in new chats).
- UI can show/delete memory facts.

**Done when:**
- Same thread keeps context after refresh/restart.
- New thread is fresh but long-term user facts can still be recalled.
- User can see and delete saved facts.

**Verified:** `uv run pytest -q` (12 passed), `uv run ruff check .` clean, `uv run streamlit run app.py` OK (thread + memory panel).

**DB:** `data/state.sqlite` (threads), `data/state-memory.sqlite` (facts). Reset by deleting them.

---

### Phase 6 — Guardrails + Human Approval (DONE)
**Goal:** make system safe for real support use.

**Built:**
- `src/safedesk/decisions.py` (`INPUT_QUESTION` Choice allow/escalate/block, `LEAK_QUESTION` Noul, `RuleDecisionModel` offline + `ChatDecisionModel` structured-output)
- `src/safedesk/guardrails.py` (`InputGuard` `before_agent` jump-to-end, `OutputGuard` `after_model` RemoveMessage+withhold, fail-closed by default)
- `send_customer_reply` risky tool + `HumanInTheLoopMiddleware` (`approve/edit/reject`, `Command(resume=...)`)
- `app.py` approval panel (Approve / Edit / Reject with body edit box)
- `learn/06_guardrails.py`, `learn/07_hitl.py`, `tests/test_guardrails.py`, `tests/test_hitl.py`
- Config knobs: `GUARD_THRESHOLD` (0.5), `GUARD_FAIL_OPEN` (false), `DECISION_MODEL`

**Input:**
- Normal request, prompt injection, data-leak attempt, or risky send-email action.

**Output:**
- **Allow:** normal response.
- **Block:** safe refusal.
- **Escalate:** handoff message.
- **Risky action:** pause and ask human to Approve/Edit/Reject; only approved action executes.

**Done when:**
- Prompt injection is blocked.
- Cross-customer PII leak is withheld.
- `send_customer_reply` cannot execute without approval.
- Guardrail failures follow fail-closed policy (for critical checks).

**Verified:** `uv run pytest -q` (all pass), `uv run ruff check .` clean, `learn/06_guardrails.py` & `learn/07_hitl.py` OK, Streamlit approval UI verified.

**Guardrail summary:** input `allow / escalate / block` (injection, secrets/private ask -> block; legal/harassment/safety -> escalate); output leak `p >= GUARD_THRESHOLD` -> withheld (`RemoveMessage`); classifier failure -> fail-closed (`block` / `withheld`) unless `GUARD_FAIL_OPEN=true`; risky `send_customer_reply` always pauses for human decision via `interrupt`.

---

### Phase 7 — Multi-Agent Orchestration (DONE)
**Goal:** split work across specialist agents.

**Built:**
- `src/safedesk/agents.py` (`specialists()`, `as_tool()` agent-as-tool wrapper, `team()`, `small_harness()`)
- `policy_agent` (`search_policies`, `refund_calculator`) + `orders_agent` (MCP `find_order`, `find_customer`, `list_tickets`)
- supervisor delegates via `ask_policy_agent` / `ask_orders_agent`; `send_customer_reply` (HITL) + memory tools stay on supervisor
- identity propagation (`context=runtime.context`) + fresh message list per specialist (context isolation)
- `prompts.py` supervisor/specialist prompts; `fake_model.py` multi-tool delegation + multi-ToolMessage synthesis
- `learn/09_multi_agent.py`, `tests/test_multi_agent.py`

**Input:**
- Complex query: "What is refund policy for order #1042 and draft reply?"
- Supervisor decides which specialist(s) to call.

**Output:**
- Specialists run in isolated contexts with relevant tools.
- Supervisor gets only final specialist answers and composes one user-facing response.

**Done when:**
- Multi-part question delegates to correct specialists.
- Final answer combines policy + order info correctly.
- User context/permissions still enforced inside specialists.

**Verified:** `uv run pytest -q` (21 passed), `uv run ruff check .` clean, `uv run python learn/09_multi_agent.py` OK.

**Agent map:** `supervisor` -> `ask_policy_agent` (`policy_agent`: policies + refund math) and `ask_orders_agent` (`orders_agent`: MCP orders/customers/tickets). Supervisor owns guardrails, memory, and `send_customer_reply` HITL approval. Specialists get `small_harness()` and only their final answer returns to supervisor.

---

### Phase 8 — Tracing + Evals (Quality Gate) (DONE)
**Goal:** observe behavior and prove reliability.

**Built:**
- `src/safedesk/observability.py` (`Trace` middleware: model/tool steps, ms, tokens; optional Langfuse via `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` + `traced()` + `flush()`)
- `src/safedesk/models.py` LLM gateway: `get_model()` provider routing (`fake`, anthropic, openai, openrouter) + `gateway_fallbacks()` (`BACKUP_MODEL` -> `ModelFallbackMiddleware`); `ModelRetryMiddleware` in harness
- `src/safedesk/evals.py` (`GOLDEN` 10 cases: outcome + trajectory + safety + HITL approve/reject; `pass^k` per trial fresh `thread_id`; optional `JUDGE_MODEL` LLM judge; exit code 1 on fail)
- `app.py` Trace sidebar panel; `learn/10_tracing.py`
- Tests: `tests/test_observability.py`, `tests/test_evals.py`

**Input:**
- Golden questions (policy, order, multi-part, injection, private-ask, legal escalation, risky send).
- Real model runs via `MODEL=<provider>`; offline via `MODEL=fake`.

**Output:**
- Step trace (sidebar / `learn/10_tracing.py`) and optional Langfuse traces/scores.
- Eval report: each case `pass^k` (`k=EVAL_TRIALS`, default 3).

**Done when:**
- Evals pass with `MODEL=fake` (offline) and exit 1 on a broken expectation (verified by unit test).
- CI runs `ruff`, `pytest`, and `python -m safedesk.evals` on every push (auto-enabled because `src/safedesk/evals.py` now exists).
- Trace shows model + tool calls with latency.

**Verified:** `uv run pytest -q` (28 passed), `uv run ruff check .` clean, `uv run python -m safedesk.evals` -> `10/10 cases pass every trial (pass^3)` (exit 0).

**Run locally / tune:**
- `uv run python -m safedesk.evals`
- Env knobs: `EVAL_TRIALS=3`, `JUDGE_MODEL=` (optional real model for LLM judge), `BACKUP_MODEL=` (model fallback), `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` (optional tracing).
- CI threshold: 100% of golden cases must pass all `pass^k` trials (otherwise job fails).

---
## Phase 9 — Deployment (final, after all stages)

**Goal:** deliver a one-time setup to a client (no mandatory subscription).

**Planned steps:**
1. Final quality gate: all phases done, CI green, evals pass^3 on critical safety cases.
2. Deployment target decision: client VPS (Windows/Linux) or lightweight cloud; Python/uv runtime + `.env` (client-owned keys).
3. Wire real deploy command into `.github/workflows/cd.yml` (`workflow_dispatch` / `v*` tag, manual approval for production).
4. Data seeding: `data/policies/`, `data/mock_db/` (later client's real data), SQLite paths.
5. Smoke test on target + team training + 1-month free bug support handover.

**Done when:** app runs on client machine/server, traces/logs accessible, README has run + reset commands, source handover terms clear.

## To Decide Later (deferred, will review before implementing)
- **Evals ke liye kya use hoga** (test framework, golden dataset structure, judge model, Langfuse score wiring)
- **Guardrails ke liye kya use hoga** (decision model backend: rules vs LLM, thresholds, fail-closed policy)
- **Free MCP servers** kaun se use kar sakte hain (transport, auth/key requirements, rate limits)

See `docs/TOOLS.md` → "To Decide Later" section.

## Notes

- This project is for learning + MVP demo. AI can make mistakes; risky actions must stay behind guardrails and human approval.
- Real deployment should add auth, tenant isolation, audit logs, and production DB hardening.
