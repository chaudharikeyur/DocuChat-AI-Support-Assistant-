# DocuChat – AI Support Assistant

A full-stack RAG support assistant organized into two separate folders:

- `backend/` — **Django + Django REST Framework** API with document chunking, hybrid local vector + keyword retrieval, and **Google Gemini API** integration (with an automatic offline extractive fallback when `GEMINI_API_KEY` is not set).
- `frontend/` — **React + Vite** support workspace with drag-and-drop document upload, text ingestion, sample doc seeding, scoped document filtering, chat history, and grounded source citations.

## 1. Run the Django Backend (`backend/`)

```powershell
cd backend
copy .env.example .env
# Optional: set GEMINI_API_KEY=... inside backend\.env
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

## 2. Run the React Frontend (`frontend/`)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.
