[🇬🇧 English](README.md) | [🇯🇵 日本語](README.ja.md)

# .NET WinForms Migration (Order Management System)

[![CI](https://github.com/yktsnet/order-system-migration/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yktsnet/order-system-migration/actions/workflows/ci.yml)

A sample project for practicing a whole modernization process on a legacy Windows business application (WinForms): migrating it step by step to `.NET 10 Web API + React`, then adding a **natural-language interface through a Python Agent**.

Sister repo of [attendance-system-migration](https://github.com/yktsnet/attendance-system-migration) (WebForms migration). Besides taking apart and restructuring the problems specific to WinForms (UI freezes, LPT1 dependency, logic piled into the screen class), this project goes on to **add AI features to the architecture once responsibilities are separated**.

## Screenshots

The migrated (After) React frontend. `docker compose up` reproduces the same screens locally.

| Order entry | Order history & cancellation |
|---|---|
| ![Order entry screen](docs/screenshots/winforms01.png) | ![Order history and cancellation screen](docs/screenshots/winforms02.png) |
| Subtotal, tax, and total are calculated instantly from unit price and quantity. The work that blocked the UI thread in the WinForms version moved to the Web API | Filter by customer, product, category, and date range, and export to CSV |

![Data analysis (AI Agent) screen](docs/screenshots/winforms03.png)

The data analysis tab. A LangGraph + Gemini agent interprets natural-language questions such as "What are the total sales by category?", shows the SQL it generated, and answers. This feature was added after the separation of responsibilities was complete.

---

## Quick start

### Prerequisites
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- .NET SDK 10.0 (for local development)
- Node.js 20+ (for local development)

### Full setup (Docker only)

```bash
cp .env.example .env  # Fill in GEMINI_API_KEY
docker compose up -d --build
```

- Frontend + API: http://localhost:5153
- Swagger UI: http://localhost:5153/api-docs
- Python Agent: http://localhost:8001

### Local development (with HMR)

```bash
# 1. Start DB and LocalStack only
docker compose up db localstack -d

# 2. Backend (separate terminal)
cd src/Api && dotnet run

# 3. Frontend (separate terminal)
cd src/Web && npm ci && npm run dev

# 4. Python Agent (separate terminal)
cd src/Agent
pip install -r requirements.txt
uvicorn main:app --reload --port 8001
```

- API: http://localhost:5153
- Frontend (Vite HMR): http://localhost:5173
- Python Agent: http://localhost:8001

---

## 1. Overview and goals

The goal of this project is more than rebuilding screens: it shows **"how to take apart tightly coupled legacy code and restructure it into a modern architecture."**

**API Documentation (Swagger UI):** `/api-docs`

### Key practices

- **Decode**: Identify the problems in code that mixes screens, SQL, and business logic
- **Separate**: Split responsibilities into UI, Service, and Repository layers
- **Rebuild**: Rebuild with .NET 10 Web API and React
- **Quality**: Make the code testable and introduce unit tests
- **Extend**: Add AI features to the architecture once responsibilities are separated

---

## 2. Before: tightly coupled legacy code

`legacy/LegacyWinFormsApp/` reproduces a state typical of old business apps, where "one class knows too much about everything."

### Business background

- Ordering was done entirely in a dedicated desktop app (WinForms) on a Windows terminal
- Reviewing and searching the history happened on a separate terminal and system
- Monthly totals, customer rankings, and other analyses were processed by hand in Excel after a CSV export
- To answer "What were last month's sales by category?", the person in charge had to open Excel and process the data

```
+-----------------------------------------------------------+
| [ Order Registration Screen ]                        [×] |
+-----------------------------------------------------------+
| Order No: [ 20260522-001 ]  [ Search (btnSearch) ] ← freezes 2s |
| Customer: [ Osaka Trading Co., Ltd.         ]             |
| Category: [ Office Supplies      ▼ ] ← fetched from DB on open |
| Product:  [ High-Performance Office Chair     ]           |
| -------------------------------------------------------  |
| Unit Price: [ 85,000 ]  Qty: [ 12 ]  Stock: [ Stock: 102 ]|
|                                       ↑ DB call on TextChanged |
| -------------------------------------------------------  |
| Subtotal:  1,020,000                                      |
| Tax:         102,000                                      |
| Total:     1,122,000 ← [ Text turns red over 1M ]        |
| -------------------------------------------------------  |
| [ Save ]  [ Delete ]             [ Print Slip (LPT1) ]   |
| (Save button contains SQL joins, inventory update, transaction) |
+-----------------------------------------------------------+
```

### Key issues

- **Heavy processing in UI events**: Synchronous DB calls in handlers such as `TextChanged` freeze the UI.
- **SQL injection risk**: SQL is built by string concatenation.
- **Scattered domain logic**: Tax calculation and stock updates are written directly in the screen class, so they can't be reused or tested.
- **Hardware dependency**: The app is tightly tied to a specific environment (a Windows terminal), for example by naming the LPT1 port.

```mermaid
graph TD
    Browser["Windows Terminal"]
    subgraph OrderForm["❌ OrderForm.cs (one class handles everything)"]
        EVT["UI Event Handling\nTextChanged / btnSave_Click"]
        BL["Business Logic\nTax calculation, inventory update"]
        SQL["SQL String Concatenation\nInjection Risk"]
    end
    Browser --> OrderForm
    SQL -->|"Synchronous call → UI freeze"| DB[("SQL Server")]
    EVT -->|"LPT1 port direct spec"| HW["Hardware Dependency\n(Windows-only printing)"]
```

> **About the Before code**  
> [legacy/LegacyWinFormsApp/OrderForm.cs](legacy/LegacyWinFormsApp/OrderForm.cs) contains actual WinForms code (with comments). You don't need to run it. Read it as a reference for the problems at the code level.

---

## 3. After Phase 1: moving to a modern architecture

The migration fully separates components by responsibility and eliminates the dependency on Windows, the UI freezes, and the SQL injection risk.

### Migration approach

- **Full separation of UI and logic**: Screens never access the DB directly. All processing goes through the API asynchronously.
- **A Service layer**: Tax calculation, stock checks, and transaction management move into `OrderService`, which makes them unit-testable.
- **Safe data access**: Dapper's parameterized queries eliminate SQL injection.
- **Real-time totals**: The synchronous DB calls in `TextChanged` are gone. The frontend calculates totals instantly.
- **Portability**: Dockerizing removes the Windows-only constraints (such as LPT1).

```mermaid
flowchart TD
    React["React / TypeScript<br/>UI Layer"]
    React -->|"HTTP / JSON (async)"| API["ASP.NET Core Minimal API<br/>API Layer"]
    API --> SVC["OrderService<br/>Service Layer"]
    SVC --> DAP{{"Dapper<br/>Repository Layer"}}
    DAP --> DB[("PostgreSQL")]
```

### Separating the calculation logic (testability)

`TaxService` is independent of `OrderService`, so the calculation logic can be tested without a DB connection.

```
OrderService (DB access, transaction management)
    └── TaxService (pure calculation) ← directly tested by xUnit
```

### Implemented endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/categories` | Get the category master |
| GET | `/orders` | List the order history (filterable by customer name, product name, category, and period) |
| GET | `/orders/export` | Export the order history as CSV (same filters, UTF-8 BOM, archived to S3) |
| POST | `/orders` | Register an order (stock is updated in the same transaction) |
| DELETE | `/orders/{orderNo}` | Cancel an order (stock is restored automatically in the same transaction) |

> **Why writes are limited to "register" and "cancel"**  
> Allowing modifications raises the risk that a user error leaves the stock inconsistent. Reliable operation comes first, so the only write operations are registration and cancellation.

---

## 4. After Phase 2: natural-language AI interface

While the code is tightly coupled, AI can't be added as an independent component. Building on the separation from Phase 1, Phase 2 replaces the "CSV → manual totals in Excel" routine with a natural-language interface. The goal is that non-engineers can check data themselves, without going through the person in charge.

### Before / after

| Before (WinForms + Excel) | After (.NET 10 + React + Agent) |
|---|---|
| Filter → CSV export → manual totals in Excel | Ask in natural language and get an immediate answer |
| Customer rankings known only after the person in charge processes the data | Just ask "What's the ranking?" |
| No way to group by anything a screen wasn't built for | Any aggregation the schema supports |

### Overall architecture

```
[Phase 1]
React → .NET 10 API → PostgreSQL

[Phase 2 addition]
React → .NET 10 API → PostgreSQL
      ↘
        Python FastAPI (Agent) → LangGraph → PostgreSQL
```

The .NET API receives `/chat` requests from React and forwards them internally to the Agent (`http://agent:8001`). AI inference stays a separate responsibility, and the Agent is not exposed directly to the browser.

### LangGraph flow

```mermaid
flowchart TD
    START([START]) --> classify_intent[classify_intent\nDetermine if DB query]
    classify_intent -->|Out of scope| END_NG([END])
    classify_intent -->|Supported| generate_sql[generate_sql\nLLM generates SELECT statement]
    generate_sql --> validate_sql[validate_sql\nValidate non-SELECT statements]
    validate_sql -->|NG| END_ERR([END])
    validate_sql -->|OK| execute_sql[execute_sql\nExecute against PostgreSQL]
    execute_sql -->|Success| format_response[format_response\nFormat result in natural language]
    execute_sql -->|Failure| handle_error[handle_error\nMax 2 retries]
    handle_error -->|Retry| generate_sql
    handle_error -->|Limit reached| END_ERR
    format_response --> END_OK([END])
```

### Agent internal structure

```
src/Agent/
├── main.py           # FastAPI entry point
├── agent.py          # LangGraph graph definition
├── schema_prompt.py  # DB schema defined as prompt string
├── db.py             # PostgreSQL connection (psycopg2)
├── requirements.txt
├── requirements-dev.txt
├── tests/            # pytest
└── Dockerfile
```

### Key design decisions

- **LangGraph**: Managing state explicitly per node makes errors traceable (you can tell which prompt caused one) and leaves room for a model improvement cycle later. Running that cycle is outside the scope of this project.
- **Gemini 3.1 Flash-lite as the LLM**: Its free tier has a high request limit, while other models tend to hit theirs, so it is the only practical choice for these requirements. It keeps the demo running at low cost.
- **Text-to-SQL (not RAG)**: The inputs are already structured fields such as product name, customer, and amount, so the problem doesn't need the complexity of RAG. It also fits well with an existing system built on SQL.
- **SELECT statements only**: The `validate_sql` node rejects DDL/DML, which rules out side effects on the DB.
- **At most 2 retries**: When SQL execution fails, the flow returns to `generate_sql` and feeds the error back to the LLM.
- **Agent logging**: Each flow is recorded in the `AgentLog` table when it ends. The log is used to find failure patterns in generated SQL and to audit abnormal SQL.
- **Separation of responsibilities preserved**: The natural-language interface was integrated without touching the business logic.

### Example queries

- "How many orders were there last month?"
- "Tell me total sales by category"
- "What are the top 3 customers by sales?"
- "What is the highest unit price product this month?"
- "What products have stock below 50?"

---

## 5. Tech stack

| Layer | Technology | Reason |
|---|---|---|
| **Frontend** | React, TypeScript, Vite, Tailwind CSS | One SPA for both order operations and AI chat, with type safety and fast builds |
| **Backend** | .NET 10 (Minimal API), xUnit | Carries the C#/WinForms language assets over into a lightweight API. Boundary value tests cover tax calculation |
| **AI Agent** | Python, FastAPI, LangGraph, Gemini API | A graph manages Text-to-SQL execution, so errors are traceable. Gemini's free tier has high limits, which suits a project of this scale |
| **Database** | PostgreSQL (Dapper / psycopg2) | Fits well with the existing SQL-based system. The .NET side uses Dapper and the Agent side uses psycopg2 |
| **Object Storage** | LocalStack (AWS S3 compatible) | Changing only `AWS__ServiceURL` moves to production S3. You can verify locally before deploying |
| **Infrastructure** | Docker Compose, Terraform, Cloudflare Tunnel, GitHub Actions, NixOS (on-premises) | Compose starts all 3 services at once. One person built everything, including IaC, CI/CD, and the always-on demo |

---

## 6. Modernization policy

1. **Lightweight logic extraction (Minimal API)**: Break the huge `OrderForm.cs` down into a loosely coupled Web API.
2. **Environment abstraction (IaC)**: Use Terraform to remove the dependency on a specific server environment.
3. **Portability (Docker)**: Break the "only runs on Windows" constraint and open a path to the cloud. You can also try out storage with LocalStack within the same stack.
4. **Safety net (unit tests)**: Tests make it possible to refactor without breaking existing features. xUnit (.NET) and pytest (Agent) cover both layers.
5. **CI/CD pipeline (GitHub Actions)**: Every push automatically builds and tests .NET, React, and the Python Agent, which keeps checking quality.
6. **Easy AI integration**: Once responsibilities are separated, you can add AI services as independent components. Integrating a natural-language interface without touching the business logic demonstrates this.

> **Focus and scope**  
> This project focuses on **"taking apart legacy assets and separating the structure."**  
> Full authentication and authorization, a redundant production DB, and conversation history management are **out of scope**.
>
> **About Agent authentication**  
> The Python Agent is exposed only inside the Docker network. The .NET API relays `/chat` requests from the browser and forwards them to the Agent at `http://agent:8001`. The Agent is never exposed directly to the outside.

---

## 7. Demo operations

See [Screenshots](#screenshots) above for the running application. To start it locally, all you need is the `docker compose up` in [Quick start](#quick-start).

### Public setup

The sister repo [attendance-system-migration](https://github.com/yktsnet/attendance-system-migration) (WebForms After) and this repo (WinForms After) each have their own Cloudflare Tunnel and can share a single on-premises NixOS server. They use separate ports (5153 / 5154) and the tunnels route by hostname. Browsers reach the server only through a tunnel, and no host port is exposed.

### Deployment method

Deployment is **push-style**: GitHub Actions rsyncs to the server over Tailscale, then runs `docker compose up --build`.

* A push to the main branch triggers GitHub Actions
* After the tests pass, it connects over SSH through the Tailscale VPN and transfers the source
* The server runs `docker compose up -d --build` to update the containers

We chose this because the host's SSH port stays off the public internet and Tailscale ACLs can restrict what CI can reach.

---

## 8. Comparison with attendance-system-migration

| | order-system-migration (this repo) | [attendance-system-migration](https://github.com/yktsnet/attendance-system-migration) |
|---|---|---|
| **Before** | WinForms (desktop) | WebForms (legacy web) |
| **Kind of problem** | Problems that surface at runtime | Structural debt that builds up while the system runs |
| **Legacy-specific problems** | UI freeze, LPT1 dependency | AutoPostBack, ViewState |
| **Business domain** | Order management | Attendance management |
| **Phase 2 extension** | Natural-language AI interface | SignalR real-time features |
| **Common problems** | Code-behind tight coupling, SQL injection, untestable code ||

---

## 9. Directory structure

```
.
├── .github/
│   └── workflows/
│       └── ci.yml                        # CI (.NET tests, React build, Python Agent tests)
├── docs/
│   ├── guarantees.md                     # Guarantees (generated from test comments)
│   └── screenshots/                      # Screen captures used in the README
├── infrastructure/
│   ├── db/
│   │   ├── init/
│   │   │   └── 01_schema.sql             # DB initialization (table definitions including AgentLog)
│   │   └── seed/
│   │       ├── generate_seed.py          # Sample data generation script
│   │       └── 02_seed.sql               # Pre-generated sample data (400 records, 6 months)
│   ├── localstack/
│   │   └── init/
│   │       └── 01_create_bucket.sh       # Auto-creates bucket after LocalStack starts
│   ├── db-init.sh                        # DB initialization (first time only)
│   ├── db-seed.sh                        # Sample data insertion
│   ├── main.tf                           # Terraform definition (for AWS ECS/RDS/S3 environment setup)
├── legacy/
│   └── LegacyWinFormsApp/
│       └── OrderForm.cs                  # Before (unchanged, code-level problem reference)
├── src/
│   ├── Agent/                            # Phase 2: Python FastAPI + LangGraph AI Agent
│   │   ├── main.py
│   │   ├── agent.py
│   │   ├── schema_prompt.py
│   │   ├── db.py
│   │   ├── requirements.txt
│   │   ├── requirements-dev.txt
│   │   ├── tests/                        # pytest (LLM/DB mocked)
│   │   └── Dockerfile
│   ├── Api/                              # After: .NET 10 Minimal API
│   │   ├── Services/
│   │   │   ├── OrderService.cs
│   │   │   └── TaxService.cs
│   │   ├── Program.cs
│   │   └── Dockerfile
│   ├── Api.Tests/                        # xUnit tests
│   │   ├── TaxServiceTests.cs            # TaxService unit tests (no DB)
│   │   ├── OrderServiceTests.cs          # OrderService amount calculation tests (no DB)
│   │   └── OrderServiceRegisterDeleteTests.cs  # Order register/cancel tests (in-memory fake DB)
│   └── Web/                              # After: React Frontend
│       └── src/
│           ├── App.tsx
│           ├── components/
│           │   └── ChatPanel.tsx
│           └── types.ts
├── docker-compose.yml
└── README.md
```

## How this was built

Development follows an issue-driven workflow that separates design (interactive AI), implementation (autonomous AI), and verification (a human merges). An AI agent implements each change starting from an issue file, and dangerous operations are blocked by configuration rather than by convention. The workflow lives in [sdlc-kit](https://github.com/yktsnet/sdlc-kit), and the hooks and settings that stop dangerous operations in [dotfiles-public](https://github.com/yktsnet/dotfiles-public); the process itself is visible in this repository's issues and PRs.
