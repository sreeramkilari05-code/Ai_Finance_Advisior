# Ledgerly — AI Personal Finance Tracker

## Run locally

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env # optional: add OPENAI_API_KEY
uvicorn app.main:app --reload --port 8000
```

API: http://localhost:8000 · Docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

App: http://localhost:3000

Upload a CSV, `.xlsx`/`.xlsm` Excel file, or text-based PDF statement. For spreadsheets, use `date`/`txn date`, `description`/`narration`, and either `amount`, separate debit/credit amounts, or an `amount` plus CR/DR indicator. Common HDFC/ICICI/SBI-style headers are normalized. Scanned PDFs without selectable text need a CSV/Excel export from the bank. A sample is available at `backend/sample_statement.csv`.

The app retains the SQLite database and manual category/note edits between restarts, avoids duplicate rows on repeated imports, supports server-side search/filter/sort/pagination, and can export transactions as CSV, Excel, or PDF.

### Tests

```bash
cd backend
source .venv/bin/activate
pytest
```

## Structure

- `frontend/` — Next.js UI and API client
- `backend/app/api` — HTTP routes
- `backend/app/services` — CSV parsing and AI categorization, isolated from routes
- `backend/app/models` — database models

The database URL is configured via `DATABASE_URL`; swap SQLite for PostgreSQL without changing application code.
