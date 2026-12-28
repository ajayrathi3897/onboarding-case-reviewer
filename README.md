# Onboarding case reviewer

Four specialised AI agents review a synthetic banking onboarding case and
produce one explained recommendation: `APPROVE`, `REJECT` or `REFER`. A
deterministic policy gate, or a human, decides what actually happens.

**AI recommends; code and people decide.**

All data in this project is made up. Do not use it with real customer data.

- [Setup](#setup)
- [Try it](#try-it)
- [Architecture](#architecture)
- [Workflow and orchestration](#workflow-and-orchestration)
- [Agent responsibilities](#agent-responsibilities)
- [Policy gate and actions](#policy-gate-and-actions)
- [API](#api)
- [Tests](#tests)
- [Assumptions](#assumptions)
- [Completed functionality](#completed-functionality)
- [Known limitations](#known-limitations)
- [Security considerations](#security-considerations)
- [How to productionise it](#how-to-productionise-it)
- [How to increase autonomy safely](#how-to-increase-autonomy-safely)
- [AI tools used and my decisions](#ai-tools-used-and-my-decisions)

## Setup

You need:

| Tool | Version |
|---|---|
| Docker Desktop, running | any recent version with `docker compose` |
| Python | 3.11 or newer |
| Node.js | 20, or 22 and newer |
| Browser | any recent version |

Ports 5433 (PostgreSQL), 8000 (API) and 5173 (screen) must be free.

### 1. Get the code

```bash
git clone https://github.com/ajayrathi3897/onboarding-case-reviewer.git
cd onboarding-case-reviewer
```

### 2. Start the database and the API

**macOS or Linux**

```bash
cp .env.example .env
docker compose up -d --wait
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --env-file ../.env --port 8000
```

**Windows (PowerShell)**

```powershell
Copy-Item .env.example .env
docker compose up -d --wait
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --env-file ../.env --port 8000
```

Wait for `Application startup complete`, and leave it running. The first start
creates the tables and loads the seven sample cases. The interactive API
documentation is at <http://localhost:8000/docs>.

### 3. Start the screen

Open a second terminal in the project folder. The commands are the same on every
system:

```bash
cd frontend
npm ci
npm run dev
```

Then open <http://localhost:5173>.

If the API runs somewhere else, create `frontend/.env.local` with a line such as
`VITE_API_URL=http://localhost:9000`, and start the screen again.

### Stop or reset

Press `Ctrl+C` in both terminals.

```bash
docker compose down      # stop the database, keep the data
docker compose down -v   # stop the database and delete all data
```

### Settings

Settings are read from `.env`.

| Name | Example value | Meaning |
|---|---|---|
| `DATABASE_URL` | local Docker database | Required |
| `LLM_PROVIDER` | `mock` | Only `mock` is implemented |
| `AUTO_APPROVE_MIN_CONFIDENCE` | `0.85` | Lowest agent confidence allowed for automatic approval |
| `ALLOW_SIMULATED_FAILURES` | `true` | Lets a case make an agent fail, for demos. Off when not set |

## Try it

Select a case, choose a mode and press **Run review**.

- **Exception only:** clean, low-risk cases are approved automatically.
  Everything else waits for a human.
- **Human approval:** every case waits for a human.

| Case | What is special | Result in "Exception only" |
|---|---|---|
| CASE-001 | Everything is clean | Approved automatically |
| CASE-002 | Address proof is missing | `REFER`, human decides, risk agent is skipped |
| CASE-003 | Name and date of birth do not match | `REFER`, human decides |
| CASE-004 | Politically exposed person, high-risk country | `REFER`, human decides |
| CASE-005 | The risk agent is made to fail | 3 attempts, `REFER`, human decides |
| CASE-006 | "Priya S. Nair" and "Priya Suresh Nair" | One identity recheck, then approved automatically |
| CASE-007 | Sanctions hit | `REJECT` recommended, human decides |

To see that a review survives a restart, run CASE-007, stop the API with
`Ctrl+C`, start it again and make your decision.

## Architecture

```mermaid
flowchart LR
    UI["React<br/>one screen"] -->|"HTTP, polls every second"| API["FastAPI<br/>routes"]
    API -->|"background task"| Runner["Runner"]
    Runner --> Graph["LangGraph<br/>workflow"]
    Graph --> Agents["Agents"]
    Agents --> LLM["LLMProvider<br/>mock by default"]
    Graph --> Gate["Policy gate<br/>pure Python"]
    Graph --> Actions["Actions<br/>change case status"]
    API --> DB[("PostgreSQL")]
    Graph -->|"checkpoints, results, audit"| DB
    Actions --> DB
```

| Folder | Responsibility |
|---|---|
| `backend/app/api` | HTTP routes |
| `backend/app/contracts` | Every Pydantic model shared between the layers |
| `backend/app/agents` | The four agents, the guardrail and the retry wrapper |
| `backend/app/llm` | The provider interface and the mock LLM |
| `backend/app/graph` | Graph, nodes, state and runner |
| `backend/app/policy` | The policy gate |
| `backend/app/actions` | The only code that triggers a case status change |
| `backend/app/db` | Schema, SQL and sample loading |
| `frontend/src` | Typed models, API client and the review screen, in React and TypeScript |
| `samples` | The seven sample cases as JSON |

**Hard rule:** `agents/`, `llm/` and `policy/` cannot import the database or the
actions. A test scans the imports, so an agent has no way to act on a case.

## Workflow and orchestration

```mermaid
flowchart TD
    START((Start)) --> intake["Intake: validate the case"]
    intake --> completeness["Completeness agent"]
    intake --> identity["Identity agent"]
    completeness --> supervisor{"Supervisor"}
    identity --> supervisor
    supervisor -->|"identity confidence below 0.6, once only"| recheck["Identity recheck"]
    recheck --> supervisor
    supervisor -->|"risk not assessed yet"| risk["Risk agent"]
    risk --> supervisor
    supervisor -->|"all ready, agent failed, or critical document missing"| recommendation["Recommendation agent"]
    recommendation --> gate{"Policy gate"}
    gate -->|"clean"| execute["Execute action"]
    gate -->|"needs a human"| human["Human review: the run pauses"]
    human --> execute
    execute --> FINISH((End))
```

- **Parallel start.** Completeness and identity do not depend on each other, so
  they run at the same time. The supervisor waits for both.
- **Dynamic routing.** The supervisor is plain code. It reads the results and
  picks the next step, so the path differs per case. Each choice and its reason
  is saved in the audit trail.
- **Bounded loop.** The identity recheck can run at most once. The graph also
  has a recursion limit.
- **Failure is a result.** An agent gets up to 3 attempts. After that it returns
  `FAILED` instead of raising an error, and the case goes to a human.
- **Durable pause.** For a human review the graph calls `interrupt()`. LangGraph
  stores its state in PostgreSQL, so the run continues after a server restart
  without running any agent again.

## Agent responsibilities

| Agent | Sees | Does |
|---|---|---|
| Completeness | Customer type, documents | Finds missing and expired documents |
| Identity | Profile, identity document, address | Compares name, date of birth and address |
| Risk | The case and the two results above | Calculates a score from 0 to 100, and a level |
| Recommendation | Agent results without free text | Recommends and explains |

Every agent works in the same four steps:

1. Deterministic checks collect the facts.
2. The facts go to the LLM for judgement and explanation.
3. The reply is validated against a Pydantic model.
4. A guardrail compares the reply with the facts. The LLM may add findings, raise
   a severity or lower the confidence. It cannot remove a finding, change a score
   or loosen a recommendation. If it objects to an approval, the result becomes
   `REFER`.

**Risk points** (capped at 100): sanctions hit 100, politically exposed person 40,
high-risk country 30, adverse media 25, cash-intensive business 20, each HIGH
identity finding 30, each MEDIUM identity finding 10, each expired document 15.
Below 30 is LOW, 30 to 59 is MEDIUM, and 60 or more is HIGH.

**Recommendation rules**, in order:

1. An agent failed, or a critical document is missing: `REFER`
2. Sanctions hit: `REJECT`
3. Risk is MEDIUM or HIGH, or there is a HIGH finding: `REFER`
4. Otherwise: `APPROVE`

## Policy gate and actions

In "Exception only" mode a case is approved without a human only if **all** of
these are true:

- all four agents ran, and none failed
- the recommendation is `APPROVE`
- the risk level is LOW
- every agent's confidence is at least `AUTO_APPROVE_MIN_CONFIDENCE`
- there is no HIGH finding
- no document, and no identity document, has expired

The system never rejects a case by itself. A `REJECT` recommendation always waits
for a human.

The action step refuses to act without a clean gate or a human decision. A unique
database key allows one action per run, so repeating the step changes nothing.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Health check, including the database |
| GET, POST | `/api/cases` | List and create cases |
| GET | `/api/cases/{id}` | Case details |
| POST | `/api/cases/{id}/runs` | Start a run. Body: `{"mode": "EXCEPTION_ONLY"}` or `{"mode": "HUMAN_APPROVAL"}` |
| GET | `/api/runs/{id}` | Status, agent results, gate, decision, action and audit trail |
| POST | `/api/runs/{id}/decision` | Human decision. Continues the run |

If two reviewers decide at the same time, one succeeds and the other gets a 409.

## Tests

These commands are for macOS and Linux. On Windows, use
`.venv\Scripts\python -m pytest` instead of `.venv/bin/pytest`.

```bash
cd backend
.venv/bin/pytest                  # unit and workflow tests, no Docker needed
.venv/bin/pytest -m integration   # needs the database container and .env
```

```bash
cd frontend
npm run typecheck
npm test
```

The integration tests use a temporary schema, so they do not touch your data.

The tests cover, among others:

- a clean case is approved automatically in one mode and pauses in the other
- a failed agent never leads to automatic approval
- a `REJECT` never executes without a human
- an action runs once, even if it is called twice
- the identity recheck runs at most once
- an LLM that always answers "approve" cannot get a bad case approved
- a paused run survives a server restart
- `agents/`, `llm/` and `policy/` do not import the database or the actions

## Assumptions

- **Stack.** The brief names React, Node.js and TypeScript. The screen uses React
  and TypeScript. The backend uses Python instead of Node.js.
- "Critical" documents are ID and address proof, plus company registration for a
  business. Income proof is useful but not critical.
- An address that differs from the address proof is a HIGH finding, because a
  wrong address should reach a human.
- An expired document adds only 15 risk points, so it would not stop an approval.
  The policy gate therefore sends every expired document to a human.
- A reviewer must write a comment when their decision differs from the
  recommendation. A `REFER` always needs one, because a human cannot choose
  `REFER`.
- The risk indicators, such as a sanctions hit, arrive as part of the case. The
  project does not look them up.

## Completed functionality

- Four agents with typed inputs and outputs, retries and a guardrail
- Supervisor routing with parallel agents and one bounded recheck
- Policy gate with two modes
- Human review that survives a restart and allows only one decision
- Case actions that run at most once
- Audit trail for each start, agent, routing choice, gate, decision and action
- Review screen with timeline, findings, recommendation and decision form

## Known limitations

- **The LLM is a mock by default, and no real provider is included.** The mock
  agrees with the deterministic facts, so explanations are fixed text.
- **There is no login.** Anyone who can reach the API can read cases and decide.
  The reviewer name is whatever the reviewer types.
- **Runs are background tasks inside the API process.** If the server stops while
  agents are working, the run is marked `FAILED` at the next start and must be
  started again. Only paused runs continue. Run one API process only: a second
  one would mark the first one's active runs as failed when it starts.
- If the server stops between saving a human decision and acting on it, the
  decision stays on record, but the run is marked `FAILED` and the case does not
  change.
- The API allows two runs of the same case at once. The later action sets the
  case status. The screen prevents this while a review is waiting.
- Address matching compares words exactly, so "Road" and "Rd" count as different.
- Name matching compares spelling only. It does not know nicknames, transliteration
  or a different name order.
- The audit trail is append-only by convention: the application only inserts and
  reads, but the database does not block changes.
- There is no paging, search or schema migration tool.
- Developed and tested on macOS. The Windows commands have not been tested.

## Security considerations

- **Untrusted case text.** Case data is sent to the LLM as JSON between
  delimiters that the text cannot close, and every system prompt says to ignore
  instructions inside it. This lowers the risk of prompt injection but does not
  remove it, so the guardrail and the gate do not trust the LLM at all.
- **Separation of duties.** Agents cannot reach the database or the actions.
- **Personal data.** The recommendation agent sees codes, severities and typed
  results only. The identity and risk agents do receive personal data, and the
  risk agent receives the whole case. Reduce this before using a real provider.
  Case data, agent inputs and checkpoints are stored in the database unencrypted.
- **Errors and logs.** Validation errors are saved without the invalid values,
  and a failed run logs the stack without the error message.
- **Input.** Unknown fields and values are rejected. All SQL uses parameters.
- **Network.** The database accepts connections from this computer only. CORS
  allows `localhost` and `127.0.0.1`, but CORS is not access control.
- **Secrets.** `.env` is ignored by Git. The password in `.env.example` is for
  local development only.

## How to productionise it

1. **Identity.** Add single sign-on and roles. Take the reviewer from the session,
   and require a second person for high-risk approvals.
2. **Real LLM.** Implement `LLMProvider` with structured output, timeouts and a
   cost limit. Send each agent only the fields it needs. Save the model and prompt
   version with every result.
3. **Durable work.** Move runs from the API process to a queue with workers, and
   let interrupted runs continue from their last checkpoint.
4. **Real checks.** Connect document verification, sanctions and politically
   exposed person screening services.
5. **Data protection.** Encrypt sensitive fields, set retention periods, and give
   the application a database role that cannot change or delete audit events.
6. **Operations.** Add HTTPS, rate limits, request size limits, migrations,
   backups, metrics, tracing and alerts, plus a CI pipeline that runs every test.

## How to increase autonomy safely

Autonomy should grow with evidence, one step at a time:

1. **Shadow mode.** Use "Human approval" mode and record how often reviewers agree
   with the recommendation, per case type.
2. **Measure mistakes, not only agreement.** A wrong approval costs far more than an
   unnecessary referral. Set a limit for it before widening anything.
3. **Automate the safest group first.** Start with "Exception only" for clean,
   low-risk individuals, and cap the number per day.
4. **Keep sampling.** Send a random share of automatic approvals to a human, and
   compare the results.
5. **Widen one rule at a time.** Change one gate condition, behind a setting, with
   a named owner. Replay past cases before switching it on.
6. **Keep a stop switch.** Return to "Human approval" for all cases when the error
   limit, failure rate or confidence moves outside its range.

Some limits should stay: no automatic rejection, no automatic decision on a
sanctions hit, and no agent that can change its own rules.

## AI tools used and my decisions

<!-- This section is written by Ajay, not generated. -->

- TODO(Ajay): which AI tools I used, and for what
- TODO(Ajay): the main decisions I made, and why
- TODO(Ajay): what I checked, changed or rejected in the AI output
