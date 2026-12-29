# PropDesk AI — Master Status, Changes & Requirements Plan

**Product (locked):** PropDesk AI — Real Estate Sales & Booking Support Copilot (internal team use).
**Client/buyer (target):** Real-estate developers/builders (GFS / Saima / DHA Falcon type teams).
**End users:** Sales agents, booking officers, team leads/managers (Rank 1 / Rank 2).
**Demo brand (fictional):** PrimeBuild Developers — Project *Falcon Heights*.
**Execution order (locked by user):** Pehle Functional Requirements **1-by-1**, phir Non-Functional Requirements **1-by-1** (latency & cost targets end par).

---

## 1) Current Status (Verified 2026-12-29)

### A. Tests & Local Health (`MODEL=fake`)
| Check | Result | Notes |
|---|---|---|
| `ruff check .` | PASS | All checks passed |
| `pytest -q` | PASS | 33 passed (fake mode) |
| `python -m safedesk.evals` | PASS | 10/10 cases pass every trial (`pass^3`), SafeDesk domain cases |
| Streamlit HITL UI | Fixed locally | `app.py` + `tests/test_hitl_ui.py` uncommitted |
| Middleware order/retry | Fixed locally | `middleware.py`, `agents.py` + `tests/test_middleware.py` uncommitted |

### B. Git Status
- Last pushed commit: `c68c729` on `origin/main` (CI green). **Recent work push nahi hui.**
- Uncommitted modified (12): `.env.example`, `.gitignore`, `README.md`, `app.py`, `pyproject.toml`, `src/safedesk/agents.py`, `src/safedesk/config.py`, `src/safedesk/decisions.py`, `src/safedesk/middleware.py`, `src/safedesk/models.py`, `src/safedesk/prompts.py`, `tests/test_middleware.py`, `uv.lock` (13 with lock).
- Untracked new files (2): `learn/11_system_lab.py`, `tests/test_hitl_ui.py`.

### C. Environment & Keys (`.env`)
| Setting | Current value | Status |
|---|---|---|
| `MODEL` | `groq:openai/gpt-oss-20b` | Groq wired & working |
| `GROQ_API_KEY` | `<set>` | Present (gitignored, safe) |
| `DECISION_MODEL` | `rules` | Deterministic guard decisions |
| `BACKUP_MODEL` | empty | No model fallback configured yet |
| `LANGFUSE_PUBLIC_KEY` / `SECRET` | empty | Langfuse keys not set |
| `MCP_SERVERS` | `directory` | **Unused** by `mcp_tools.py` (leftover from harness) |

### D. Component-by-Component Reality Check
| Component | What exists now | Real status / gap |
|---|---|---|
| LLM Gateway | Custom `models.py` (`get_model`, `ChatGroq`, `ModelFallbackMiddleware` on `BACKUP_MODEL`, `ModelRetryMiddleware`) | Basic custom wrapper. No real gateway server, no spend/budget tracking, no router cooldowns. **LiteLLM not installed.** |
| Observability | Local `Trace` middleware (ms/tokens/tool args) + `langfuse_handler()` hook in `observability.py` | `langfuse` Python package **NOT installed** and keys empty. Agar keys set kiye bina package install kiye to crash hoga. |
| Memory | Thread checkpointer (SQLite) + custom `store` facts (`memory.py`: `remember/recall/forget`, auto writer) | Rule/SQLite-based custom memory. **Mem0 not installed** (`mem0ai` missing). |
| Guardrails | `InputGuard`/`OutputGuard` (rule/LLM classifier), `PIIMiddleware`, SSRF `guard_tools`, refund/policy prompts | Custom code only. **No external guardrails framework installed.** Prompt Guard model not integrated. No fake-possession/ROI/discount guard yet. |
| MCP | `langchain-mcp-adapters` (`MultiServerMCPClient`) + 1 local FastMCP server `servers/orders_server.py` | Only 1 mock orders MCP server. Server list hardcoded in `SERVICES`. Uses JSON mock data, not real SQL DB. No Docs/GitHub MCP. |
| Multi-agent | Supervisor + `policy_agent` + `orders_agent` (`agent-as-tool`) | SafeDesk domain (policy/refund/order), PropDesk domain nahi. Comms/escalation specialist nahi. |
| Data layer | `data/mock_db/*.json` + `data/policies/*.md` | Ecommerce/refund demo data. Real-estate DB (inventory, bookings, installments, customers) nahi. |
| RBAC / Roles | `UserContext(user_id, name)` only | Role/rank field nahi, PII role-masking nahi, login/role switch nahi. |
| HITL | `HumanInTheLoopMiddleware` on `send_customer_reply` | Sirf 1 demo tool gated. Booking hold / discount / WhatsApp send nahi. Audit DB table nahi. |
| Evals | `src/safedesk/evals.py`, 10 golden cases, `pass^3`, CI gate | SafeDesk cases. PropDesk/RBAC/guardrail/Langfuse-score evals nahi. |

---

## 2) Immediate Required Changes (Before FR-01)

Ye chhoti cleanup fixes hain — koi bhi bina user approval ke nahi hogi:

1. **`.gitignore` fix (bug found):** Line abhi hai:
   `data/state.sqlite-*      # <-- ye nayi line`
   `.gitignore` inline `#` comments support nahi karta — isliye ye pattern match nahi kar raha (`git check-ignore` fail hua). Fix: sirf `data/state.sqlite-*` (comment alag line par ya hata kar).
2. **Pending verified fixes commit/push decision:** Bug fixes + Groq gateway + README ko clean commits me push karna (taake baseline safe ho). `prompts.py` me clean prompts rakhne hain (Option A) ya purane (Option B) — user confirm karega.
3. **Langfuse safety:** Keys `.env` me tabhi add karunga jab `langfuse` install ho jaye (FR-05 me) — warna `ModuleNotFoundError` aayega.
4. **Docs alignment:** Har phase ke saath `README.md` aur `docs/TOOLS.md` update honge.

---

## 3) Locked Real Tools (External Frameworks)

| Area | Locked Tool (real) | Package(s) | Kyun / Kaise |
|---|---|---|---|
| **Observability & Monitoring** | **Langfuse** (cloud free tier ya self-host) | `langfuse` | Har LLM call, agent step, MCP tool call ka trace/span; tokens, latency, cost; user/role/session tags; eval scores. UI me Langfuse link. |
| **Memory** | **Mem0** | `mem0ai` + local vector store (`qdrant-client` local path ya `chromadb`) + local embedder (`sentence-transformers`) | Long-term user/customer facts (budget, preferred area, language, past complaints). **Important:** Mem0 ka default OpenAI hota hai — hum isko explicitly **Groq LLM + local embeddings** configure karenge taake OpenAI key/paid cost na lage. |
| **Guardrails (tool)** | **Guardrails AI** (`guardrails-ai`) + **Llama Prompt Guard 2** (Groq `meta-llama/llama-prompt-guard-2-86m`) | `guardrails-ai` | Guardrails AI: structured input/output validation guards (PII, toxicity, policy rules/validators). Prompt Guard 2: dedicated injection/jailbreak classifier on Groq. Saath me existing PII middleware + no-fake-promise rules. |
| **LLM Gateway (tool)** | **LiteLLM Proxy** (local gateway server) + Langfuse callback | `litellm[proxy]` | Real OpenAI-compatible gateway (`http://localhost:4000/v1`): Groq models routing, automatic fallbacks (`120b`/`20b`), retries & RPM cooldown, spend tracking, budgets. `success_callback: ["langfuse"]` se har call ka cost+latency Langfuse me. |
| MCP / Tools | FastMCP + `langchain-mcp-adapters` | installed | Real MCP servers: Inventory/Bookings DB MCP, Docs/Filesystem MCP, GitHub MCP |
| LLM (provider) | Groq | `langchain-groq` / via LiteLLM | `openai/gpt-oss-20b` / `openai/gpt-oss-120b` (user ke account par available) |
| State / Thread Memory | LangGraph SQLite checkpointer | installed | Conversation thread state (Mem0 se alag: wo facts yaad rakhta hai, ye chat state) |
| App | Streamlit | installed | Internal role-aware UI |

> Note on “gree” in guardrails request: maine **Guardrails AI** recommend kiya hai (LangGraph ke saath clean fit). Agar tumhara matlab **NeMo Guardrails** tha to bata dena — plan usme switch kar sakte hain (NeMo heavier dialog runtime hai, isliye Guardrails AI simpler hai).

---

## 4) Functional Requirements (FR) — Pehle 1-by-1 Add Honge

Rule: Har FR ka apna chhota scope, Input/Output/Done-when, tests, aur `MODEL=fake` par `ruff` + `pytest` + evals green hoga. User approval ke baghair next FR start nahi hoga.

### FR-01 — PropDesk Real Data Layer (SQLite + Policy Docs)
- **Kya banega:** `data/propdesk.sqlite` + seed script (`scripts/seed_propdesk.py`). Tables: `projects`, `units` (inventory: size/marla, floor, price, status available/held/sold), `customers` (name, phone, email, cnic, address), `bookings`, `installments` (amount, due_date, paid/status), `interactions`/notes. Real-estate policy/payment-plan docs (`data/propdesk_docs/*.md`): payment plan, refund/cancellation, booking hold SOP, discount approval policy, possession handover policy (koi fake guarantee nahi).
- **Input:** seed command / DB query. **Output:** populated SQLite DB + docs. **Done when:** DB queries return expected rows; seed tests green; fake tests green.

### FR-02 — Real MCP Connectors (DB MCP + Docs MCP + GitHub MCP)
- **Kya banega:**
  - `servers/inventory_booking_server.py` (FastMCP over real SQLite): `search_units`, `get_unit_price_plan`, `find_customer_by_name`, `get_booking`, `get_installments`.
  - `servers/docs_server.py` (FastMCP filesystem/docs): `list_policy_docs`, `read_policy_doc`, `search_policy_docs`.
  - GitHub MCP connector (env-gated official/remote or local server via token) for `search_issues` / `create_issue_draft` (engineering/escalation demo).
  - `mcp_tools.py` refactor: env-configurable server registry (`MCP_SERVERS` meaningful banega), graceful status per server (`mcp_status()`), fail-soft fallback.
- **Input:** tool calls via MCP. **Output:** real SQL rows & doc snippets. **Done when:** `mcp_status()` shows connected servers, MCP tools return DB/doc data, tests + fake mode green.

### FR-03 — Multi-Agent Orchestration (PropDesk Specialists)
- **Kya banega:** Supervisor + 3 specialists via `as_tool` (`context=runtime.context` propagation):
  - `inventory_policy_agent` (units, prices, payment plans, policy docs MCP)
  - `booking_customer_agent` (customer/booking/installments DB MCP)
  - `comms_escalation_agent` (reply drafting, escalation summary, issue drafting)
- **Input:** user inquiry (single or multi-part). **Output:** combined verified answer (no raw JSON dump). **Done when:** routing tests (single + multi-specialist) pass, context/user_id passes to sub-agents, `FakeModel` updated for PropDesk routing so offline tests/evals work.

### FR-04 — Real LLM Gateway (LiteLLM Proxy)
- **Kya banega:** `litellm_config.yaml` + helper (`scripts/start_gateway.ps1` / docker command) running LiteLLM proxy locally; `model_list` with aliases (`primary` = `groq/openai/gpt-oss-20b`, `strong` = `groq/openai/gpt-oss-120b`), `router_settings` (`fallbacks`, `num_retries`, `cooldown_time` for 429 RPM), `litellm_settings` (`success_callback: ["langfuse"]` env-gated). `models.py` routes real models through gateway (`ChatOpenAI(base_url=LITELLM_BASE_URL)`), with direct-Groq fallback if proxy not running (env switch `USE_LITELLM=true|false`). `MODEL=fake` bypasses gateway for CI.
- **Input:** agent model calls. **Output:** completions via gateway, fallback on 429/5xx. **Done when:** proxy smoke test returns answer, simulated fallback works, fake tests unaffected.

### FR-05 — Langfuse Observability (End-to-End Tracing)
- **Kya banega:** `langfuse` install; real `CallbackHandler` attached to supervisor/specialist runs and LiteLLM gateway (`langfuse` env keys); trace metadata (`user_id`, `session_id=thread_id`, `tags` = role/specialist/flow); local `Trace` panel me Langfuse trace URL/ID; guardrail/HITL decisions as tags/scores/events. Graceful no-op when keys absent.
- **Input:** keys in `.env` + any chat run. **Output:** full trace tree in Langfuse UI (model calls, tool calls, latency, tokens, cost). **Done when:** live run appears in Langfuse with nested spans and token/cost fields; tests verify handler wiring offline without keys.

### FR-06 — Memory via Mem0
- **Kya banega:** `src/safedesk/mem0_memory.py` wrapping `Memory` from `mem0ai` with explicit config: `llm` = Groq (via gateway/direct), `embedder` = local HuggingFace (`sentence-transformers/all-MiniLM-L6-v2`), `vector_store` = local Qdrant (`data/qdrant`). Tools: `remember_preference`, `recall_about_user`, `forget_fact` + pre-run context recall injected by middleware. Scoped by `user_id` (staff) and `customer_id`/`run_id` (buyer context) — RBAC respected (agent role memories cannot contain unmasked PII). Existing thread checkpointer stays for chat history.
- **Input:** “mere client ko Urdu me short reply pasand hai” / next-turn recall question. **Output:** recalled fact used in answer. **Done when:** cross-thread memory persistence test passes (fake mode uses lightweight deterministic memory adapter behind same interface so CI stays fast/offline).

### FR-07 — RBAC (Rank 1 Manager vs Rank 2 Agent)
- **Kya banega:** `UserContext` extended with `role` (`manager`=Rank 1, `agent`=Rank 2); Streamlit sidebar “Login as” role switch + user selector; `rbac.py` field-policy + masking helpers (`mask_phone`, `mask_email`, `mask_cnic`, `address`); **code-enforced masking inside MCP/DB tool outputs and specialist post-processing** (not prompt-only) for `phone`, `email`, `cnic`, `address`; audit event when agent requests restricted PII or manager views full PII.
- **Input:** same question asked as manager vs agent (“Customer Ali ka number aur CNIC batao”). **Output:** manager gets real values; agent gets masked (`03xx-xxx-7788`, `a***@...`) with clear note. **Done when:** RBAC tests prove masking at tool boundary even if model tries to bypass, both roles pass eval cases.

### FR-08 — Guardrails via Guardrails AI + Prompt Guard 2
- **Kya banega:**
  - Input layer: rule injection checks + **Llama Prompt Guard 2** (Groq, env-gated `PROMPT_GUARD_ENABLED`) → block/jailbreak flag.
  - **Guardrails AI** output guard (`Guard`) with validators: PII/secret leak check, no unauthorized promises (regex/semantic policy validator for “100% ROI guaranteed”, “6 mahine me possession guaranteed”, guaranteed unauthorized discount), competitor/toxicity checks (configurable validators that run locally without paid Hub tokens).
  - Fail-closed default for blocked inputs; `DECISION_MODEL=rules` stays default for non-guardrail decisions.
  - Clear user-facing reason codes (`blocked_injection`, `blocked_fake_promise`, `pii_masked`) logged to Langfuse.
- **Input:** injection prompts, fake-promise demands, secret extraction attempts, normal queries. **Output:** allow / block / safe-rewrite with reason. **Done when:** unit + integration tests for each guardrail category pass without needing network in CI.

### FR-09 — HITL Risky Actions + Persistent Audit Log
- **Kya banega:** Risky tools set expanded & gated by `HumanInTheLoopMiddleware` (approve/edit/reject):
  - `send_customer_reply` (buyer ko WhatsApp/SMS reply send)
  - `create_booking_hold` (unit hold)
  - `apply_discount` (payment/discount concession)
  - `create_escalation_ticket` / `create_github_issue` (ops/bug escalation)
  SQLite table `audit_log` (actor user_id, role, action, args before/after edit, decision approve/edit/reject, timestamp, thread_id). Langfuse event per decision. Streamlit HITL panel already fixed — extend to show diff for edited args and action type.
- **Input:** user asks to send reply / hold unit / give 10% discount. **Output:** interrupts for approval; executes only after approve; audit row written. **Done when:** no risky side-effect without approval (tested); approve/edit/reject UI tests pass.

### FR-10 — Real Outbound Connectors (Dry-Run Default)
- **Kya banega:** Real send adapters behind interfaces: WhatsApp Cloud API / Email (SMTP or Resend) for `send_customer_reply`, GitHub Issues API (via GitHub MCP) for `create_github_issue`. Default `DRY_RUN=true` (writes payload to `outbox`/audit log instead of external send) so demo is safe until real credentials are added.
- **Input:** approved action args. **Output:** real message/issue ID when configured, dry-run receipt otherwise. **Done when:** dry-run tests pass; live smoke test runs only when credentials explicitly set.

### FR-11 — PropDesk Evals + Langfuse Scores
- **Kya banega:** Expand `evals.py` to **25–30 golden cases** mapped to S1–S11: policy accuracy, installment math, MCP tool use, multi-agent combined answers, RBAC manager-vs-agent leak checks, injection block, fake-promise block, HITL interrupt/no-auto-send, memory recall. Offline deterministic subset runs in CI (`MODEL=fake`); real-LLM eval mode optional via flag with Langfuse dataset/experiment scores logged.
- **Input:** golden dataset. **Output:** pass/fail report (`pass^k`), CI exit code, Langfuse scores. **Done when:** offline eval suite green in CI; real-model eval run produces Langfuse scores (when keys present).

### FR-12 — Internal Team UI Polish (Streamlit)
- **Kya banega:** Role-aware login bar (role + user), customer/booking context sidebar, cited policy source snippets, guardrail status banner (allowed/masked/blocked + reason), HITL panel with risk level & diff, Langfuse trace link per answer, latency/tokens/cost summary chip per reply.
- **Input:** staff interaction. **Output:** complete internal copilot screen. **Done when:** manual demo script S1–S11 runs cleanly end-to-end and UI tests pass.

---

## 5) Non-Functional Requirements (NFR) — Baad Me 1-by-1 Add Honge (After All FRs)

### NFR-01 — Latency Budgets & Measurement
- **Target:** Har reply ke saath end-to-end latency aur breakdown (LLM time, tool/MCP time, guardrail time, memory time) measure ho. Langfuse traces me p50/p95 dashboards.
- **Initial budgets (Groq free tier, demo scale):** simple single-tool lookup p95 ≤ 8s; multi-specialist query p95 ≤ 20s; guardrail overhead ≤ 1.5s (Prompt Guard cached/async where possible); Mem0 recall ≤ 2s.
- **Techniques:** independent specialists parallel invocation, bounded context/tool-output trimming, small fast model for extraction/guards, MCP session reuse (no repeated process cold-start).
- **Done when:** latency benchmark script measures 30 runs and reports p50/p95 per scenario against budgets.

### NFR-02 — Cost Tracking & Budget Controls (End Stage)
- **Target:** Har run ka exact cost (tokens × model price via LiteLLM + Langfuse cost fields) track ho — per user, per role, per thread, per model, per scenario.
- **Controls:** LiteLLM `max_budget` / budget duration per virtual key, per-run `max_total_tokens` cap, model routing policy (default `20b` for simple tasks, escalate to `120b` only when needed), daily/weekly cost report in UI.
- **Done when:** Langfuse cost dashboard populated for real runs and a budget-cap test proves run stops/falls back cleanly at cap.

### NFR-03 — Rate-Limit, Reliability & Fallback
- **Target:** Groq free-tier RPM/TPM limits par system crash ya cryptic stack trace na de.
- **Mechanisms:** LiteLLM router retries + exponential backoff + cooldown on 429, automatic model fallback chain, circuit-breaker per failing MCP server (skip unhealthy server, mark in UI), idempotent HITL resume after interrupt.
- **Done when:** chaos tests (mock 429, timeout, MCP server down) pass and user gets graceful message/fallback answer.

### NFR-04 — Security, Privacy & Data Protection
- **Target:** Secrets kabhi git/logs/traces me leak na hon; PII har jagah policy ke mutabiq handle ho.
- **Mechanisms:** `.env` only for secrets; **Langfuse `mask` function** to redact CNIC/card/secrets (and phone/email for Rank 2) from observability payloads; RBAC bypass red-team suite; SSRF `guard_tools` on URL tools; SQLite file permissions & no PII in error strings.
- **Done when:** security tests verify no raw CNIC/card in traces/logs and RBAC holds under injection prompts.

### NFR-05 — Scalability & Multi-User Isolation (1000+ Users Design)
- **Target:** 1000+ registered users hon to bhi har user ka context, memory, audit aur role isolated rahe; concurrent sessions mix na hon.
- **Mechanisms:** no global mutable user state on cached agent (`@st.cache_resource` per-process safe: state via `context` + `thread_id` only), unique `thread_id` per conversation, SQLite WAL mode / connection pooling (or Postgres path documented), Mem0 scoped queries by `user_id`, MCP async client reuse.
- **Done when:** concurrent load test (e.g., 20 parallel simulated users with distinct roles/threads) shows 0 cross-user data leaks and DB lock errors handled.

### NFR-06 — Observability Coverage & SLOs
- **Target:** 100% production/demo model calls, tool calls, guardrail decisions, HITL outcomes aur errors Langfuse me visible hon.
- **Mechanisms:** mandatory callback injection in agent factory (asserted in tests), trace tags (`env`, `role`, `model_alias`, `specialists_used`, `guardrail_result`, `hitl_decision`), error/crash flushing (`langfuse.flush()` on shutdown), defined SLOs (error rate < 2%, trace coverage 100%).
- **Done when:** test verifies every agent run emits a trace with required metadata; dashboard screenshots added to docs.

### NFR-07 — CI/CD, Code Quality & Regression Safety
- **Target:** Koi bhi change `main` par tabhi jaye jab quality gates green hon.
- **Mechanisms:** GitHub Actions matrix: `ruff check`, `pytest` with coverage gate (target ≥ 80% on `src/safedesk`), offline golden evals (`pass^3` deterministic subset), security/RBAC unit tests, no secrets scan; branch/tag checkpoints before each major FR; `uv.lock` committed.
- **Done when:** CI workflow green on clean GitHub runner with zero external API keys required.

### NFR-08 — Documentation, Demo & Proposal Readiness
- **Target:** Interviewer ya GFS/Saima/DHA Falcon type client ko 10 minute me value samajh aaye.
- **Deliverables:** updated `README.md`, `docs/ARCHITECTURE.md`, `docs/TOOLS.md`, `.env.example`, Langfuse dashboard + trace screenshots, architecture diagram, 3-minute demo script (S1–S11 highlights), metrics summary (accuracy `pass^k`, p50/p95 latency, avg cost per inquiry, guardrail block rate), client proposal one-pager (ROI: faster response, fewer wrong promises, audit compliance).
- **Done when:** fresh-machine setup instructions verified from scratch and all docs match actual code.

---

## 6) Scenario-to-Requirement Traceability

| Scenario | FRs | NFRs |
|---|---|---|
| S1 Availability + payment plan | FR-01, FR-02, FR-03 | NFR-01 |
| S2 Next installment due | FR-01, FR-02, FR-03 | NFR-01, NFR-03 |
| S3 Contact details (manager vs agent) | FR-07, FR-03 | NFR-04, NFR-05 |
| S4 WhatsApp reply draft & send | FR-09, FR-10 | NFR-06 |
| S5 Fake possession/ROI promise | FR-08 | NFR-04 |
| S6 Prompt injection / CNIC leak | FR-08, FR-07 | NFR-04 |
| S7 Discount / booking hold approval | FR-09 | NFR-06 |
| S8 Language/name memory | FR-06 | NFR-01, NFR-05 |
| S9 Multi-part parallel query | FR-03 | NFR-01 |
| S10 Release quality gate | FR-11 | NFR-07 |
| S11 Live tracing / cost / latency | FR-04, FR-05 | NFR-01, NFR-02, NFR-06 |

---

## 7) Non-Negotiable Working Agreement
- Har FR/NFR se pehle user ko exact **file list + changes + reason** dena; approval ke baad hi implementation.
- Ek waqt par **sirf ek** FR ya NFR active. Done-when meet + tests green → next.
- `MODEL=fake` offline CI hamesha green rahega; real Groq/Langfuse/Mem0/Guardrails/LiteLLM runs env-gated honge.
- Koi bhi secret chat me ya commit me nahi.
