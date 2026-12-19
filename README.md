# UniAssist

AI-powered virtual assistant for KNUST admissions and student support services
(Group 12 final year project, Department of Computer Science, KNUST).

UniAssist answers questions from official KNUST sources and shows where each answer came from.
When the evidence is weak it does not guess: it refers the user to the right office and offers an
enquiry form that reaches KNUST staff.

| Part | Folder | Technology |
|---|---|---|
| Chat app and admin dashboard | `frontend/` | React, TypeScript, Vite, Tailwind CSS |
| REST API and AI pipeline | `backend/` | FastAPI, SQLAlchemy, scikit-learn, fastembed, rank-bm25, Anthropic SDK |
| Database | – | PostgreSQL + pgvector (Neon) in production; SQLite for local development |

## Running it locally

Requirements: Python 3.12 (or 3.11) and Node.js 20+. Docker is not needed.

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env            # then edit .env (all keys are optional for local use)

python -m app.cli import-sources ../../knowledge_base/sources_initial.csv
python -m app.cli index           # downloads and indexes the sources (~5 minutes)
python -m app.cli create-admin --email you@example.com --name "Your Name"
uvicorn app.main:app --reload     # http://localhost:8000/docs
```

Without `DATABASE_URL`, data is stored in `backend/uniassist.db` (SQLite).
Without `ANTHROPIC_API_KEY`, the assistant runs in **extractive mode**: it quotes the most relevant
sentences of the best passage instead of writing an answer. Add a key to use Claude.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev                       # http://localhost:5173 (chat) and /admin (dashboard)
```

### 3. Tests

```bash
cd backend
pytest                            # offline: uses SQLite, a hash embedder and fake LLMs
```

## How a question is answered

The pipeline follows Figures 5 and 6 and Table 6 of the System Design Document
(`backend/app/nlp/pipeline.py`):

1. Load the last 6 messages of the session; rewrite follow-up questions into standalone ones.
2. Classify the intent (14 intents). Greetings are answered directly; confident out-of-scope
   questions are referred.
3. Hybrid retrieval: BM25 + vector search (all-MiniLM-L6-v2), merged with Reciprocal Rank Fusion,
   with a boost for passages in the predicted category.
4. Evidence gate: refer if the best cosine similarity is below 0.45, or no passage is in the top 5 of
   both lists.
5. Claude answers only from the passages and returns `answerable`, `answer` and `passage_ids`
   through a forced tool call.
6. Refer if the model says the passages don't contain the answer, or cites no retrieved passage.
7. Save the exchange (no user identity) with its citations and latency.

## Campus places and directions

Questions such as "Where is Conti?" are answered from `backend/data/places.json`, which lists campus
places with the nicknames students use (Conti = Unity Hall, Katanga = University Hall, Indece,
Queens, Repub, …). The answer gives a short description and a **Google Maps directions** link that
starts from the user's location. Nicknames in other questions are also expanded to the official name
before searching. To add a place, add an entry to the JSON file and restart the backend; check that
its `maps_query` opens the right spot in Google Maps.

## Machine learning

```bash
cd backend
python data/intents_seed.py                                   # regenerate the seed CSV
python -m ml.train_intent data/intents_seed.csv --write-splits  # TF-IDF LogReg vs Linear SVM
python -m ml.evaluate_retrieval data/retrieval_eval.csv       # Hit@k and MRR (create this CSV)
pip install -r requirements-ml.txt                            # only for DistilBERT
python -m ml.train_distilbert data/intents_seed.csv
```

`data/intents_seed.csv` holds 288 team-written questions (about 20 per intent) so the system
works during development. The target dataset is at least 1,500 questions from the survey, FAQ pages
and paraphrases. Reports are written to `backend/reports/`.

## Useful commands

| Command | Purpose |
|---|---|
| `python -m app.cli ask "question"` | Ask a question from the terminal |
| `python -m app.cli index --failed-only` | Retry sources that failed to index |
| `python -m app.cli import-intents data/intents_seed.csv` | Load labelled questions into INTENT_EXAMPLE |
| `python -m app.cli create-admin --email … --name … --role editor` | Add a staff account |

## Deployment

- **Database:** create a Neon project and copy its connection string into `DATABASE_URL`. Tables, the
  `vector` extension and the HNSW index are created at start-up.
- **Backend:** `render.yaml` defines the Render web service. Set the secret environment variables in
  the Render dashboard, then run `import-sources`, `index` and `create-admin` once against the Neon
  database.
- **Frontend:** deploy `frontend/` to Vercel and set `VITE_API_URL` to the Render URL. Add the Vercel
  URL to the backend's `CORS_ORIGINS`.

## Differences from the design document

| Design | Implementation | Reason |
|---|---|---|
| Two React apps | One app: `/` chat, `/admin` dashboard | Simpler hosting; same screens |
| Sentence-Transformers | fastembed (ONNX), same all-MiniLM-L6-v2 model | Runs in ~200 MB instead of several GB of PyTorch |
| SOURCE.status: active, disabled, failed | Adds `indexing` while a job runs | Lets the dashboard show progress |
| 15 endpoints | Adds `GET /api/admin/me`, `POST /api/admin/reindex`, `PATCH /api/admin/feedback/{id}` | Re-index all sources (UC-09), mark feedback as reviewed (UC-11) |
