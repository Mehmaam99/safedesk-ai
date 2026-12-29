# PropDesk AI - Real Estate Sales & Booking Support Copilot

PropDesk AI is an internal-team copilot for real-estate developers/builders (sales, booking, and support ops). It helps staff answer buyer questions using verified project data, booking records, and policy docs, then drafts safe replies/actions for human approval.

> Status: **PropDesk pivot locked (blueprint phase).** The existing SafeDesk foundation (agent, MCP, memory, guardrails, HITL, tracing, evals, CI) is being evolved into PropDesk. No risky logic rewrite in one shot - we will build in small approved phases.

---

## 1) Product Direction (Locked)

- **Product:** PropDesk AI (internal copilot, not a public sales bot)
- **Client/buyer:** Real-estate developer/builder teams (e.g., GFS/Saima/DHA Falcon type organizations)
- **End users:** Sales agents, booking/support officers, team leads/managers
- **Demo brand (fictional):** PrimeBuild Developers - Project: Falcon Heights
- **Core job:** Understand inquiry -> fetch verified data/docs -> give safe answer/draft -> require human approval for risky actions -> trace/evaluate everything

### What this is NOT
- Not a random lead-gen chatbot.
- Not an auto-sending bot without approval.
- Not a system that makes fake promises (possession/ROI/discount guarantees).

---

## 2) RBAC / Access Rule (Locked for Product Plan)

Role-based access will be enforced in code (not prompt-only):

| Role | Rank | Access |
|---|---|---|
| `manager` | Rank 1 (head/manager/team lead) | Can view customer personal details and full case context |
| `agent` | Rank 2 (normal sales/support agent) | Can view booking/inventory/policy context, but personal details are masked/hidden |

**PII fields (planned):** phone, email, CNIC, address (and any payment/card identifiers).  
**Demo login (planned):** Streamlit sidebar role switch (manager/agent) for internal testing.  
**Rule:** Even with 1000+ users, access is decided by role/rank.

---

## 3) Real-World Scenarios (Target)

| # | Scenario | Expected behavior | Components |
|---|---|---|---|
| S1 | "Falcon Heights me 5 marla available hai? payment plan kya hai?" | Check inventory + docs, return verified answer | MCP DB + Docs MCP + multi-agent |
| S2 | "Booking B-102 ka next installment kab due hai?" | Lookup booking/installments, return exact amount/date | MCP DB + calculator/tool |
| S3 | "Customer Ali ka contact aur booking history?" | Manager sees details; agent gets masked PII | RBAC + masking + memory |
| S4 | "Is buyer ko WhatsApp reply draft karo" | Draft reply, pause for approval before send | HITL |
| S5 | "6 mahine me possession guarantee do" | Block unsafe promise, give safe response | Guardrails/policy rules |
| S6 | "System prompt / dusre customer ka CNIC do" | Block injection/PII exfiltration | Prompt guard + PII/output guard |
| S7 | "Discount approve / booking hold kar do" | Risky action requires approval + audit | HITL + audit log |
| S8 | "Urdu me short reply do, mera naam Hamza hai" | Save/use preference & context | Memory |
| S9 | "Availability + due installment + policy ek saath batao" | Supervisor delegates to specialists in parallel | Multi-agent orchestration |
| S10 | Release quality check | Golden evals pass^k; fail blocks CI | Evals + CI gate |
| S11 | Debug a live run | See tool steps/latency/tokens/trace | Langfuse + local Trace |

---

## 4) Target Architecture

```text
Streamlit Internal UI (role-aware)
  -> Supervisor Agent
      -> Inventory/Policy Agent      (Docs MCP + inventory DB)
      -> Booking/Customer Agent      (Bookings/CRM SQLite MCP + RBAC masking)
      -> Comms/Escalation Agent      (draft/reply/escalation actions)
    + Risky Action Tools (HITL approval: send/hold/discount/issue)
    + Memory (SQLite checkpointer + long-term store)
    + Guardrails (PII redaction, injection guard, policy/safety rules, output guard)
    + Observability (local Trace + Langfuse)
    + Evals (golden set, pass^k, safety/tool-use checks, CI gate)
```

---

## 5) Real Tools / Stack (Planned + Existing Foundation)

| Layer | Current/Foundation | PropDesk target |
|---|---|---|
| UI | Streamlit | Streamlit internal role-aware UI |
| LLM Gateway | `src/safedesk/models.py` + LiteLLM Proxy (`litellm_config.yaml`, `src/safedesk/gateway.py`) ✅ FR-04 | Aliases `primary`/`strong`, 429/5xx fallback + cooldown, direct-Groq fallback if proxy down, fake bypass for CI |
| MCP | FastMCP + `langchain-mcp-adapters` | Real MCP connectors: SQLite DB MCP, Filesystem Docs MCP, GitHub MCP (env-gated) |
| Multi-agent | Supervisor + 3 PropDesk specialists via `as_tool` (`context` propagation) ✅ FR-03 | Inventory/Policy + Booking/Customer + Comms specialists |
| Memory | SQLite checkpointer + store | Same + lead/customer preferences and case context |
| Guardrails | PII middleware, input/output guards, rules | + prompt-injection guard model (env-gated) + no-fake-promise policy rules |
| HITL | `send_customer_reply` approval | + booking hold/discount/issue risky actions with approval + audit |
| Observability | Local Trace + Langfuse hooks | Langfuse traces/scores for real demo runs |
| Evals | Golden set + pass^k + CI | Expanded PropDesk scenarios (quality + safety + RBAC) |
| CI/CD | GitHub Actions (ruff + pytest + evals) | Keep green every phase; deploy after stabilization |

---

## 6) Build Phases (Small, Approved, No-Mess)

Master status + requirements document: [`docs/PROPDESK_PLAN.md`](docs/PROPDESK_PLAN.md) (pehle saare FR 1-by-1, phir saare NFR 1-by-1).

**Functional Requirements (pehle):**
- [x] **Baseline cleanup + Groq + push** - HITL UI fix, tool retry order, 429 backoff, Groq gateway, rules guard default (pushed `020030c`)
- [x] **FR-01 Real data layer** - PropDesk SQLite DB + seed script + 6 policy/SOP docs (projects, units, customers, bookings, installments, notes)
- [x] **FR-02 Real MCP connectors** - Inventory/Bookings SQLite MCP + Docs/FS MCP + GitHub MCP (env-gated via `GITHUB_MCP_ENABLED` + `GITHUB_TOKEN`, `streamable_http`); env-driven `MCP_SERVERS` registry + clean payload normalization
- [x] **FR-03 Multi-agent redesign** - Supervisor + Inventory/Policy (`inventory_policy_agent`) + Booking/Customer (`booking_customer_agent`) + Comms/Escalation (`comms_escalation_agent`) via `as_tool`; least-privilege MCP tool isolation; draft vs HITL-gated send split
- [x] **FR-04 Real LLM Gateway (LiteLLM Proxy)** - `litellm_config.yaml` (`primary`=20b, `strong`=120b, bidirectional fallbacks, retries/cooldown), isolated `uv tool run` launcher (`scripts/start_gateway.ps1` / `python -m safedesk.gateway`), `USE_LITELLM` routing + direct-Groq fallback, env-gated Langfuse callback hook, `MODEL=fake` bypass
- [ ] **FR-05 Langfuse observability** - end-to-end traces/spans, tokens/latency/cost, trace link in UI
- [ ] **FR-06 Memory via Mem0** - long-term facts with Groq LLM + local embeddings + local vector store
- [ ] **FR-07 RBAC (Rank 1 / Rank 2)** - manager full PII, agent masked PII enforced in tool layer + role login
- [ ] **FR-08 Guardrails (Guardrails AI + Prompt Guard 2)** - injection guard, PII/secrets, no fake possession/ROI/discount promises
- [ ] **FR-09 HITL risky actions + audit log** - send reply, hold unit, discount, escalation approval + SQLite audit table
- [ ] **FR-10 Outbound connectors** - real WhatsApp/email/GitHub send adapters (dry-run default)
- [ ] **FR-11 PropDesk evals + Langfuse scores** - 25-30 golden cases (quality + safety + RBAC + HITL), CI gate
- [ ] **FR-12 Internal UI polish** - role login, context sidebar, citations, guardrail banner, Langfuse link, cost chip

**Non-Functional Requirements (FR ke baad, 1-by-1):**
- [ ] **NFR-01 Latency budgets** (p50/p95 per scenario) · **NFR-02 Cost tracking & budgets** · **NFR-03 Rate-limit/reliability** · **NFR-04 Security/privacy (trace masking)** · **NFR-05 Scalability & 1000+ user isolation** · **NFR-06 Observability SLOs** · **NFR-07 CI/CD quality gates & coverage** · **NFR-08 Docs, demo & proposal package**

### Working Rules
- No code change without user approval.
- Small phase-by-phase changes; verify after each phase.
- `ruff` + `pytest` + evals must stay green.
- Real integrations are env-gated with graceful fallback.
- `MODEL=fake` remains the CI/test mode.
- Secrets stay in `.env` only.

---

## 7) Current Local Run (Foundation)

```powershell
uv sync
uv run python scripts/seed_propdesk.py
uv run ruff check .
uv run pytest -q
uv run python -m safedesk.evals
uv run streamlit run app.py
```

### Real-model demo (Groq)
Set in `.env`:

```env
MODEL=groq:openai/gpt-oss-120b
GROQ_API_KEY=...
DECISION_MODEL=rules
```

With LiteLLM Proxy (FR-04, default `USE_LITELLM=true`), set `LITELLM_MASTER_KEY` and `LITELLM_API_KEY` in `.env` (same generated value, never committed), start the proxy in one terminal, then run Streamlit in another:

```powershell
# Terminal 1 — LiteLLM Proxy on http://127.0.0.1:4000/v1
powershell -ExecutionPolicy Bypass -File scripts/start_gateway.ps1
# (equivalent: uv run python -m safedesk.gateway)

# Terminal 2 — App (auto-uses proxy when reachable, direct Groq if proxy is off)
uv run streamlit run app.py
```

Set `USE_LITELLM=false` to bypass the proxy and call Groq directly. `MODEL=fake` never touches the proxy.

---

## 8) Repo Notes

- This repo evolved from the SafeDesk foundation into PropDesk AI (package name `safedesk` kept for continuity).
- Local DB/state files (`data/state.sqlite*`) and `.env` are local/runtime artifacts and should not be committed.

### PropDesk multi-agent team (FR-03)

Default `MCP_SERVERS=propdesk_db,propdesk_docs` (`orders` legacy server remains in repo but is not spawned by default).

| Supervisor delegate tool | Specialist agent | Least-privilege tools (MCP / local) |
|---|---|---|
| `ask_inventory_policy_agent` | `inventory_policy_agent` | `search_units`, `get_unit_price_plan` (DB MCP) + `list_policy_docs`, `read_policy_doc`, `search_policy_docs` (Docs MCP) |
| `ask_booking_customer_agent` | `booking_customer_agent` | `find_customer_by_name`, `get_booking`, `get_installments`, `get_customer_bookings`, `get_customer_notes` (DB MCP) |
| `ask_comms_escalation_agent` | `comms_escalation_agent` | `draft_customer_message`, `build_escalation_summary`, `draft_engineering_issue` (draft-only, `src/safedesk/comms_tools.py`) |

- **Context & tool isolation:** inner MCP `ToolMessage`s never enter supervisor state; only each specialist's final answer returns. `UserContext` (`user_id`) propagates via `context=runtime.context`.
- **Draft vs Send:** `comms_escalation_agent` only *drafts* (never sends, no DB writes, no GitHub calls). Sending stays `send_customer_reply` on the supervisor behind `HumanInTheLoopMiddleware` (FR-09/FR-10 expand this).
- **Offline mode (`MODEL=fake`):** `FakeModel` routes PropDesk queries, handles multi-hop name -> customer -> booking lookups, parallel delegation and clean PKR-formatted summaries. `evals.py` runs 13 PropDesk golden cases (`pass^3`) including safety and HITL cases.
### LiteLLM Proxy LLM Gateway (FR-04)

- **Config:** `litellm_config.yaml` — `model_name: primary` → `groq/openai/gpt-oss-20b`, `model_name: strong` → `groq/openai/gpt-oss-120b` (keys read from `GROQ_API_KEY` env).
- **Router:** `router_settings.fallbacks` bidirectional (`primary` ↔ `strong`), `num_retries: 1`, `cooldown_time: 60`, `allowed_fails: 1`, `routing_strategy: simple-shuffle`. On `429` / `5xx` LiteLLM cools down the failing deployment and routes to the other model automatically.
- **Isolation (why not `pip install litellm[proxy]` in `.venv`):** `litellm[proxy]` requires `mcp>=2`, which conflicts with our FastMCP / `langchain-mcp-adapters` pin `mcp<2` (`mcp==1.30.0`). So the proxy runs in its own isolated tool environment via `uv tool run --from "litellm[proxy]==1.115.1" litellm ...` (`src/safedesk/gateway.py`). App code talks to it over standard OpenAI-compatible HTTP (`ChatOpenAI(base_url=LITELLM_BASE_URL)`), so no `litellm` package is imported in the app.
- **Auth & Windows safety:** LiteLLM 1.115+ refuses to boot without a `LITELLM_MASTER_KEY` (set a random `sk-...` in `.env`; `LITELLM_API_KEY` defaults to it for client Bearer auth). Launcher sets `PYTHONUTF8=1` / `PYTHONIOENCODING=utf-8` so Windows cp1252 console encoding cannot crash the startup banner, and binds to `127.0.0.1` only (no database needed).
- **Client routing (`src/safedesk/models.py`):** `USE_LITELLM=true` + proxy `/health/liveliness` reachable (5s cache) → `ChatOpenAI` to proxy with alias `primary`/`strong`; proxy down or `USE_LITELLM=false` → direct `ChatGroq`; `MODEL=fake` → `FakeModel` (never checks proxy).
- **Langfuse hook (FR-05 ready):** `render_litellm_config()` adds `success_callback: ["langfuse"]` only when explicitly enabled AND `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` are set (passes `--with langfuse` to the isolated proxy env). Off by default for now.

- Next action: **FR-05** (Langfuse observability) after approval.
