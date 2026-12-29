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
| LLM Gateway | `src/safedesk/models.py` (fake + Groq/OpenAI/Anthropic/OpenRouter) | Same gateway, real demo via Groq, fake for CI/tests |
| MCP | FastMCP + `langchain-mcp-adapters` | Real MCP connectors: SQLite DB MCP, Filesystem Docs MCP, GitHub MCP (env-gated) |
| Multi-agent | Supervisor + specialists (agent-as-tool) | Inventory/Policy + Booking/Customer + Comms specialists |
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
- [ ] **FR-03 Multi-agent redesign** - Supervisor + Inventory/Policy + Booking/Customer + Comms specialists
- [ ] **FR-04 Real LLM Gateway (LiteLLM Proxy)** - model aliases, fallback on 429, retries/cooldown, spend hooks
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

Then run:

```powershell
uv run streamlit run app.py
```

---

## 8) Repo Notes

- This repo currently contains the SafeDesk foundation code and is being evolved into PropDesk.
- Local DB/state files (`data/state.sqlite*`) and `.env` are local/runtime artifacts and should not be committed.
- Next action: **R1 start** (blueprint + safe cleanup plan) after README review.
