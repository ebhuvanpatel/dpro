# Hotel Management System (Full-Stack DBMS)

**Architecture:** React (Vite) → FastAPI → SQLAlchemy → Persistent SQLite (`backend/data/hotel_management.db`)

## Quick Start

1. **Backend (FastAPI + SQLite)**
   ```powershell
   cd backend
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Frontend (React + Vite)**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
   Open `http://localhost:5173` in your browser (Vite proxies `/api/*` directly to `http://127.0.0.1:8000`).

Or run both together on Windows using:
```powershell
.\start.ps1
```

## Automated Tests

- **Backend (pytest):**
  ```powershell
  cd backend
  python -m pytest -v
  ```
- **Frontend (Vitest + React Testing Library):**
  ```powershell
  cd frontend
  npm test
  ```
