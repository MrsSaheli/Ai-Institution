# Adamas University — AI Admission Counsellor & Receptionist

A working demo of an AI admission counsellor for Adamas University (Kolkata). It handles the large majority of conversations on its own: course discovery, eligibility, marks, gap years, lateral entry, fees, scholarships, financial objections, careers, comparisons, parents, complaints, hostel, campus and the admission process. A second AI agent, the Core Admissions Specialist, receives the rare conversations that genuinely need it, along with the full context.

```
Browser (Next.js on Vercel)
  ├─ typed chat ───────────────▶ FastAPI /api/sessions/*  ──┐
  └─ voice (Vapi Web SDK) ─▶ Vapi squad ─▶ /api/vapi/tools ─┤   same 29 tools
                                  Aria ──handoff──▶ Specialist   /api/vapi/events (transcripts, end-of-call)
                                                              ▼
                     FastAPI on Render: decision engine · eligibility engine · fee & scholarship maths
                                        escalation engine · knowledge base · persistence
                                                              ▼
                                          Supabase PostgreSQL (10 tables)
```

## What's in the box

| Path | What it is |
|---|---|
| `backend/app/knowledge/catalog.py` | 85 programmes with official eligibility rules (structured) and the official 2026 fee schedule. Every item carries its source URL and verification date. |
| `backend/app/knowledge/kb.py` | 37 facts (campus, hostel, contacts, admissions, lateral entry, placements…) with a verification status, plus the full **Scholarship Policy 2026-27** structured for calculation. |
| `backend/app/engine/` | `parsing` (facts from free text), `intents` (multi-label, 37 categories plus sub-intents and underlying concern), `eligibility`, `recommend`, `finance`, `escalation`, `counsellor` (primary agent, trees A–Z), `specialist`, `llm_agent` (optional). |
| `backend/app/tools/registry.py` | The 29 backend tools (every tool from Part 15 plus `calculate_percentage`, `check_lateral_entry`, `get_handoff_context`, `create_specialist_case`, `analyze_message`, `get_knowledge`). Every call is logged to `tool_logs`. |
| `backend/app/prompts.py` | System prompts for both agents (the decision trees in prompt form). |
| `backend/scripts/setup_vapi.py` | Creates the tools, both assistants and the squad with native **handoff** in your Vapi org (or writes them to `vapi/*.json` with `--dry-run`). |
| `backend/sql/` | `001_schema.sql` and `002_seed.sql` (generated from the catalogue). Tested on Postgres 16. |
| `backend/tests/` | 131 conversation scenarios plus 14 tool/API/voice-webhook tests (145 total, all passing). |
| `docs/EVALUATION_REPORT.md` | Per-scenario evaluation against the Part 18 questions. |
| `frontend/` | Next.js 15 + Tailwind 4: counsellor desk (voice and text, live profile, reasoning trail, agent indicator, transfer banner), dashboard with transfer analytics, conversation history, knowledge browser. |

## How a message is handled

1. **Understand:** facts are extracted (qualification, stream, subjects, marks such as "420/500", gap, entrance ranks, budget, user type, emotion, urgency) and merged into the session profile. Known facts are never asked for again.
2. **Classify:** multiple intents are detected at once, plus the underlying concern ("not worth the money" → affordability / ROI / placement doubt / parental approval).
3. **Decide:** up to three decision trees run per turn (A course discovery … Z unknown). A reply that only supplies facts continues the previous tree.
4. **Retrieve and calculate:** eligibility, percentages, fees, scholarship amounts and alternatives come from deterministic tools, never from the model.
5. **Answer:** verified facts, general guidance, unverified third-party data and unknowns are labelled as such. Each reply ends with one useful next question.
6. **Escalate only if justified:** the escalation engine approves a transfer only for a repeated specialist request, an insisted exception to published criteria, an official decision (migration credits, refund/fee dispute, formal grievance) after the process was explained, the same issue unresolved after three attempts, or a safety report. Fees, eligibility, confusion, objections, competitors and unknown facts are explicitly listed as *not* reasons. `transfer_to_core_admissions_agent` refuses unapproved transfers, even if a model tries.

**Transfer:** the primary says the required line and the backend records a `transfer_events` row with the context packet (profile, transcript, eligibility checks, objections, unresolved issue, reason). The specialist starts by calling `get_handoff_context`, opens by showing it already has the details, and works the case. For exceptions, migration, disputes and welfare it builds a formal case record with a reference; it never claims authority it doesn't have. In voice, Vapi's native `handoff` tool switches assistants inside the same call (`contextEngineeringPlan: all`). In text, the backend switches agents itself. Both are real agent switches, and the dashboard reads the current agent from the backend.

## Knowledge and verification (checked 1 Dec 2026)

| Source (official) | Used for |
|---|---|
| adamasuniversity.ac.in/courses-and-eligibility/ | Eligibility for every programme (table headed 2026-27) |
| adamasuniversity.ac.in/national-fees/ | "1st Sem Fees 2026" and "Total Fees 2026" for 84 programmes |
| AU Scholarship Policy AY 2026-27 (PDF on the official site) | All scholarship bands, rules, exclusions |
| adamasuniversity.ac.in/lateral-entry-migration/ | Lateral entry and migration rules |
| adamasuniversity.ac.in/hostel-and-food/, home page, admissions portal | Hostel, food, campus, contacts, admissions status |

Deliberately **not** stated as fact:
- **NAAC grade:** third-party sites disagree (A vs A+).
- **Placement percentages and packages:** only third-party figures exist, and they vary widely.
- **Hostel fees:** not on the official site; third-party estimates are labelled unverified.
- **Bus routes, application deadlines and AUAT dates for the next intake:** not published.

Where the official wording is ambiguous ("with respective subjects"), the rule is marked `interpreted` and the engine answers "official verification required" instead of a hard no. Programmes listed on the fee page without a published eligibility row (e.g., B.Tech VLSI, Food Technology, M.Sc Clinical Embryology) also return "verification required".

**Re-verify before going live for the 2027 intake:** fees are the 2026 schedule and the scholarship policy is 2026-27. The agent says this in every fee/scholarship answer.

## Run locally

```bash
# backend
cd backend
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000        # works with no keys (in-memory store, typed chat)
pytest -q                                         # 145 tests
python scripts/run_evaluation.py                  # regenerates docs/EVALUATION_REPORT.md

# frontend
cd frontend
cp .env.example .env.local                        # NEXT_PUBLIC_API_URL=http://localhost:8000
npm install && npm run dev                        # http://localhost:3000
```

Without any keys you get the full typed counsellor, specialist transfer, dashboard and knowledge browser. Voice needs Vapi; persistence across restarts needs Supabase.

## Deploy

### 1. Supabase
1. Create a project, open **SQL editor**, run `backend/sql/001_schema.sql`, then `backend/sql/002_seed.sql`.
2. Copy **Project URL** and the **service_role** key (Settings → API). The backend uses the service role server-side only. RLS is enabled and only `courses` and `knowledge_base` are publicly readable.
3. After editing the catalogue, run `python scripts/generate_seed_sql.py` and re-run `002_seed.sql` (it's idempotent).

### 2. Backend on Render
1. Push this repo to GitHub. In Render choose **New → Blueprint** and select the repo; `render.yaml` creates `adamas-counsellor-api` (root `backend`, health check `/health`).
2. Set the env vars: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ORIGINS` (add your Vercel URL), and later the Vapi values. `VAPI_WEBHOOK_SECRET` is generated for you.
3. Note the public URL, e.g. `https://adamas-counsellor-api.onrender.com`. On the free plan the first request after idling takes ~30–60 s, so open `/health` before a demo.

### 3. Vapi (voice + automatic transfer)
1. In the Vapi dashboard copy your **private** and **public** keys.
2. From `backend/`:
   ```bash
   VAPI_PRIVATE_KEY=... VAPI_WEBHOOK_SECRET=<same as Render> \
     python scripts/setup_vapi.py --server-url https://adamas-counsellor-api.onrender.com
   ```
   This creates 29 function tools (pointing at `/api/vapi/tools` with the `x-vapi-secret` header), the **Core Admissions Specialist** assistant, the **Aria** assistant (with a `handoff` tool to the specialist), and the **Adamas Admissions** squad. It prints `VAPI_SQUAD_ID` and `VAPI_PRIMARY_ASSISTANT_ID`.
3. Add `VAPI_PUBLIC_KEY` and `VAPI_SQUAD_ID` to Render and redeploy. The browser starts the squad with `vapi.start(undefined, { variableValues: { session_id } }, squadId)`, so the live dashboard follows the call.
4. Defaults: GPT-4o, Vapi voices Neha (Aria) and Rohan (specialist), Deepgram nova-3 `multi` (English with Hindi code-switching). Change them in `setup_vapi.py`. Use `--dry-run` to inspect the JSON in `vapi/` first.

### 4. Frontend on Vercel
1. **New Project →** import the repo, set **Root Directory** to `frontend`.
2. Env var `NEXT_PUBLIC_API_URL=https://adamas-counsellor-api.onrender.com`. Deploy.
3. Add the Vercel URL to `CORS_ORIGINS` on Render (`*.vercel.app` previews are already allowed).

### Optional: LLM for typed replies
Set `OPENAI_API_KEY` on Render. The counsellor page then shows a "Use LLM for typed replies" switch that runs the same prompts and tools as voice. If the model call fails, the decision engine answers instead.

## Testing

- `pytest -q` runs 145 tests: 131 conversation scenarios covering every category in Part 18 (course discovery, eligibility, qualifications, subjects, marks, gap years, diploma/lateral, comparisons, fees, scholarships, placement, careers, parents, confusion, financial objections, complaints, university comparisons, process, hostel, campus, documents, unknowns, repeated questions, Hinglish/Banglish, context memory, complex and exceptional cases, transfer requests, closing). The other 14 test tools, the Vapi webhook flow (tool calls → evaluation → transfer → specialist `get_handoff_context`), transfer *failures* (unjustified transfers refused), API and dashboard.
- **Current result:** 131/131 scenarios pass. There were 0 unnecessary transfers across the 126 scenarios that should stay with Aria, and all 5 deliberately constructed must-escalate cases transferred with context. See `docs/EVALUATION_REPORT.md`.
- **Manual voice checks after deploy:** ask "I got 57% in PCM, can I do B.Tech CSE?", then ask for an exception twice. The handoff should happen inside the call, the specialist should greet you with your details, and the dashboard's Transfer analytics should increment.

## Honest limitations

- **BILEKSA reference repo:** `github.com/MrKrishnenduMalick/bileksa-hvac-demo` could not be read (private or renamed), so the design follows ESTARA's patterns: one tool gateway shared by voice and a simulated text channel, tool-call logging, and Vapi sync scripts.
- **Voice is untested against a live Vapi org.** The Vapi integration was written against Vapi's documented shapes but hasn't been run against a live Vapi org from here, because no keys were available. Check `setup_vapi.py` output on first run. The webhook handlers are covered by tests that use Vapi's payload format.
- **Who builds the voice replies:** in voice mode the LLM composes the replies, guided by the prompt. Facts and rules are enforced by the tools (eligibility, maths, fees, scholarships, escalation approval), but phrasing quality depends on the model.
- **No application-status lookup:** the agent is not connected to the university's application system and says so instead of pretending.
- **In-memory sessions:** live sessions are held in memory on the backend (persisted to Supabase on every turn), so run a single Render instance.
- **Multilingual:** the text engine understands Hinglish/Banglish keywords in Latin script. Native-script Hindi/Bengali works only through the voice LLM.
- **The ~1% transfer rate is a design target, not a guarantee.** The dashboard measures the real rate.
