# Setup & Operations Guide

## Prerequisites
- **Python 3.12+** (tested on Python 3.15.2)
- **Node.js 20+** and **npm** (tested on Node v26.13.1 / npm 12.2.3)
- **PostgreSQL 16** (local server or Docker `postgres:16-alpine`)
- **Docker & Docker Compose** (optional for containerized deployment)

## 1. Environment Configuration
Copy `.env.example` to `.env` at the repository root and update database credentials and secret keys for production:
```bash
cp .env.example .env
```

## 2. Database Setup & Migrations
Create a PostgreSQL database and user matching `DATABASE_URL` (default user `smartpark`, db `smart_parking`):
```sql
CREATE USER smartpark WITH PASSWORD 'smartpark_dev_password';
CREATE DATABASE smart_parking OWNER smartpark;
```
Apply Alembic migrations and seed baseline accounts, 10 parking bays, 6 parking rules, and the simulated test camera:
```bash
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
cd ..
.\.venv\Scripts\python.exe scripts/seed_db.py
```

## 3. Running Services Locally
Open three terminals (or run `scripts/start_local.ps1`):
- **Backend (`:8000`)**: `cd backend && ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000`
- **AI Service (`:8001`)**: `cd ai-service && ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8001`
- **Frontend (`:5173`)**: `cd frontend && npm run dev`

## 4. Generating & Testing Sample Video Footage
Generate a synthetic sample MP4 parking clip for upload testing:
```bash
.\.venv\Scripts\python.exe scripts/generate_sample_video.py
```
Then sign in as Admin (`admin@smartpark.ai` / `AdminPass123!`), navigate to **Admin Console -> Video & AI Feeds**, and either start the **Simulated Lot Camera (Test Mode)** or upload `scripts/sample_parking_lot.mp4` (or configure local webcam index `0`).

## 5. Seeded Accounts (Development Only)
| Role | Email | Password |
|---|---|---|
| Admin | `admin@smartpark.ai` | `AdminPass123!` |
| Security | `security@smartpark.ai` | `SecurityPass123!` |
| Driver (`user`) | `driver@smartpark.ai` | `DriverPass123!` |
