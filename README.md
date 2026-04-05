# ChoiceLunch — AI-Powered School Lunch Recommendation Engine

ChoiceLunch is a full-stack AI application that helps parents choose safe, personalized school lunches for their children using a **knowledge graph**, a **LangGraph ReAct agent**, and **collaborative filtering** — without traditional ML models or embedding vectors.

---

## What It Does

- **Smart recommendations** — ranks menu items by allergen safety and flavor match, traversing a live knowledge graph
- **Collaborative filtering** — surfaces dishes popular with families who have similar tastes (Jaccard similarity)
- **Conversational AI** — a parent-facing chatbot that can answer questions, check safety, update preferences, and recall past conversations
- **Long-term memory** — the agent remembers soft observations across sessions ("Arjun has been loving Japanese food lately")
- **Live knowledge graph** — interactive visualization of the full item/user/preference graph at `/graph`

---

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | React (Vite), plain CSS |
| Backend API | FastAPI (Python), async |
| Agent | LangGraph `create_react_agent` (ReAct loop) |
| LLM | OpenAI GPT-4o (swappable to Claude) |
| Knowledge Graph | NetworkX `DiGraph` |
| Memory | LangMem `InMemoryStore` + SQLite persistence |
| Database | SQLite (dev) → PostgreSQL (prod) |
| ORM | SQLAlchemy async |
| Observability | LangSmith tracing |

---

## Repository Structure

```
choicelunch/                  ← FastAPI backend
├── main.py                   ← App entry point, router registration
├── app/
│   ├── config.py             ← Pydantic-settings (reads .env)
│   ├── api/
│   │   ├── users.py          ← /users CRUD
│   │   ├── menu.py           ← /menu listing
│   │   ├── recommendations.py← /recommendations (graph-based)
│   │   ├── chat.py           ← /chat (agent entry point)
│   │   ├── orders.py         ← /orders place + rate
│   │   └── graph_viz.py      ← /graph visualization
│   ├── agent/
│   │   ├── agent.py          ← LangGraph agent builder + runner
│   │   ├── tools_registry.py ← Wraps tools as LangChain ToolNodes
│   │   ├── memory.py         ← Conversation history (DB-backed)
│   │   └── langmem_store.py  ← Long-term soft memories (LangMem)
│   ├── graph/
│   │   └── builder.py        ← Knowledge graph builder + traversal
│   ├── db/
│   │   ├── database.py       ← Async engine, session factory
│   │   └── models.py         ← SQLAlchemy ORM table definitions
│   ├── models/
│   │   ├── user.py           ← Pydantic request/response schemas
│   │   └── menu.py           ← Menu item schemas
│   ├── tools/
│   │   └── lunch_tools.py    ← 7 agent tools (pure async functions)
│   └── static/
│       └── graph.html        ← vis.js interactive graph page
└── data/
    └── seed_dummy.py         ← Seeds menu items, users, orders

choicelunch-ui/               ← React frontend
├── src/
│   ├── App.jsx               ← Routing + global user state
│   ├── api/api.js            ← All fetch calls in one place
│   └── pages/
│       ├── LoginPage.jsx
│       ├── SignupPage.jsx
│       ├── DashboardPage.jsx ← Recommendations + community picks
│       ├── MenuPage.jsx      ← Full menu with allergen safety check
│       ├── ChatPage.jsx      ← Conversational AI interface
│       └── OrdersPage.jsx    ← Order history + star ratings

documentation/                ← This folder
├── README.md                 ← You are here
├── 01-architecture.md        ← Full data flow, component connections
├── 02-hld.md                 ← High-level system design
├── 03-lld.md                 ← Low-level design, schemas, algorithms
├── 04-cicd-deployment.md     ← Docker, GitHub Actions, AWS deployment
└── 05-interview-qa.md        ← System design interview prep
```

---

## Getting Started (Local Development)

### Prerequisites

- Python 3.11+, `uv` package manager
- Node.js 18+, npm
- OpenAI API key (and optionally Anthropic + LangSmith keys)

### Backend

```bash
cd choicelunch
cp .env.example .env        # fill in OPENAI_API_KEY
uv sync                     # install dependencies
uv run uvicorn main:app --reload
# API: http://localhost:8000
# Docs: http://localhost:8000/docs
# Graph: http://localhost:8000/graph
```

### Seed Data

```bash
cd choicelunch
uv run python data/seed_dummy.py
```

### Frontend

```bash
cd choicelunch-ui
npm install
npm run dev
# UI: http://localhost:5173
```

---

## Key Endpoints

| Method | Path | Description |
|---|---|---|
| POST | `/users/signup` | Register a new child profile |
| GET | `/users/{id}` | Get user profile (fresh from DB) |
| PATCH | `/users/{id}/preferences` | Update allergens / flavor prefs |
| GET | `/menu/` | List all available menu items |
| GET | `/recommendations/{id}` | Graph-ranked safe items |
| GET | `/recommendations/{id}/community` | Collaborative filtering picks |
| POST | `/chat/{id}` | Send a message to the AI agent |
| DELETE | `/chat/{id}/history` | Clear conversation history |
| POST | `/orders/{id}` | Place an order |
| POST | `/orders/{id}/{order_id}/rate` | Rate an order (1-5 stars) |
| GET | `/graph` | Interactive knowledge graph UI |
| GET | `/graph/data` | Raw graph JSON (nodes + edges) |

---

## Documentation Index

| File | Contents |
|---|---|
| [01-architecture.md](./01-architecture.md) | End-to-end data flow, how every component connects |
| [02-hld.md](./02-hld.md) | High-level system design with component diagram |
| [03-lld.md](./03-lld.md) | Database schema, graph algorithms, agent tool pipeline |
| [04-cicd-deployment.md](./04-cicd-deployment.md) | Docker, CI/CD, AWS ECS + Amplify deployment guide |
| [05-interview-qa.md](./05-interview-qa.md) | Deep-dive Q&A: design choices, trade-offs, scale |

---

## Environment Variables

```env
# Required
OPENAI_API_KEY=sk-...

# Optional — LangSmith tracing
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls__...
LANGCHAIN_PROJECT=choicelunch

# Optional — use Claude instead of GPT-4o
ANTHROPIC_API_KEY=sk-ant-...
LLM_PROVIDER=claude

# App
APP_ENV=development
DATABASE_URL=sqlite+aiosqlite:///./choicelunch.db
```

---

## License

MIT
