# MoveEase — Agentic AI Move-In & Move-Out Platform (Bengaluru)

**MoveEase** automates end-to-end apartment move-in and move-out operations for large gated communities (300–3,000 units) in Bengaluru—eliminating WhatsApp chases, paper gate passes, and deposit disputes.

- **100% Local-First AI:** Built on **Microsoft AutoGen (`v0.4.7`)** and **Ollama** (`qwen2.5:14b` / `llama3.1:8b`, `llama3.2-vision`, `nomic-embed-text`). Zero resident documents or PII leave local infrastructure.
- **Hybrid Orchestration:** Deterministic `GraphFlow` (`DiGraphBuilder`) for compliance/financial gates + `SelectorGroupChat` for multilingual resident concierge Q&A (English, Kannada, Hindi, Tamil, Telugu).
- **DPDP Act 2023 Ready:** Explicit consent capture, Aadhaar/PAN regex masking, Fernet encryption at rest, prompt-injection sanitization, one-click DPDP data export, and an immutable audit log.

---

## Quick Start (One Command via Docker)

```bash
# 1. Start Ollama, FastAPI Backend, and React Frontend
docker compose up -d --build

# 2. Pull local Ollama models (first run only)
make pull-models

# 3. Seed Prestige Emerald Bay (600 units, 3 towers, 3 realistic cases)
make seed
```

Open **http://localhost:5173** to explore the **Resident**, **Estate Admin**, **Security PWA**, and **Mover Link** portals alongside the live **Agent Activity** drawer.

---

## Non-Docker Local Setup

### 1. Ollama
```bash
ollama serve
ollama pull qwen2.5:14b        # or llama3.1:8b on 16GB RAM laptops
ollama pull llama3.2-vision
ollama pull nomic-embed-text
```

### 2. Backend (Python 3.11+)
```bash
cd backend
cp ../.env.example .env
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m seed.seed_data
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend (Node 20+)
```bash
cd frontend
npm install
npm run dev
```

---

## Running Unit Tests & 20-Scenario Agent Evaluation

```bash
# Pytest suite (state machine, idempotent slots, DPDP masking, fee math, RAG citations)
cd backend && pytest -v

# 20-scenario agentic evaluation & latency benchmark
cd backend && python -m tests.eval_harness
```
