# CoinDCX Trading Dashboard

A trading dashboard for CoinDCX built with FastAPI (backend) and Vue 3 + Vite (frontend).

## Prerequisites

- Python 3.10+
- [uv](https://github.com/astral-sh/uv) — Python package manager
- Node.js 18+
- PostgreSQL

## Setup

### 1. Clone the repository

```bash
git clone <repo-url>
cd condcxtrading
```

### 2. Configure environment variables

Copy the example and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```env
COINDCX_APIKEY=your_api_key
COINDCX_SECRET_KEY=your_secret_key
postgresdburl=postgresql://user:password@localhost:5432/coindcx
```

### 3. Backend setup

```bash
# Install Python dependencies
uv sync

# Run database migrations
uv run alembic upgrade head
```

### 4. Frontend setup

```bash
cd frontend
npm install
```

## Running the App

### Backend (FastAPI)

```bash
uv run uvicorn app:app --reload
```

The API will be available at `http://localhost:8000`.

### Frontend (Vue + Vite)

```bash
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:5173`.

## Database Migrations

```bash
# Create a new migration
uv run alembic revision --autogenerate -m "description"

# Apply migrations
uv run alembic upgrade head

# Rollback one migration
uv run alembic downgrade -1
```

## Frontend Build (Production)

```bash
cd frontend
npm run build
```

Built files will be output to `frontend/dist/`.
