# MedData360 – Unified Medical Data Intelligence Platform

**MedData360** is a full-stack healthcare data intelligence platform combining three integrated modules:

1. **Medical Data Anonymisation & Privacy** (`/privacy`)
   - Upload CSV, JSON, or FHIR-style JSON records (or load 20 built-in synthetic patient records).
   - Automatic & manual column classification (`direct_identifier`, `quasi_identifier`, `sensitive`, `other`).
   - Re-identification risk assessment (unique QID combinations, equivalence class size distribution).
   - Configurable *k*-anonymity, *l*-diversity, and *t*-closeness verification, birth-date/age & ZIP generalisation, outlier suppression, utility comparison charts, and CSV/JSON exports.
2. **Medical Data Interpretation & Attribute Assignment** (`/interpretation`)
   - Clinical text entity extraction (diseases, symptoms, medicines, procedures, body parts, age, gender).
   - Clause-scoped assertion detection (`Present`, `Absent`, `Possible`) and severity detection (`Mild`, `Moderate`, `Severe`, `Acute`, `Chronic`).
   - Structured medical form extraction with supporting text evidence (`Not stated` when absent).
   - Similar medical case search (TF-IDF cosine similarity across 10 synthetic cases + user-uploaded cases).
   - Medical image description & image-text matching (OpenCV/Pillow visual feature heuristics, clearly labelled non-diagnostic).
3. **Medical Data Integration & AI/ML Readiness** (`/integration`)
   - Multi-image and ZIP archive ingestion (`JPG`, `JPEG`, `PNG`, `BMP`) or 7 built-in synthetic test images.
   - Image inventory manifest, corruption checks, exact (SHA-256) and near-duplicate (64-bit dHash) detection.
   - Configurable image standardisation (default `224x224` RGB PNG/JPEG).
   - Label management with optional SNOMED CT / ICD-O code fields and JSON export.
   - Leakage-free dataset splitting (default `70/15/15` Train/Val/Test) grouping duplicate clusters together.
   - AI readiness checklist and score.
4. **Unified Reports** (`/reports`)
   - Consolidated report across all modules with CSV and PDF (`fpdf2`) downloads.

> **Disclaimer:** MedData360 is a technical demonstration platform. It is **not** certified for clinical, diagnostic, or regulatory compliance use (HIPAA/GDPR/FDA). All built-in datasets are synthetic.

---

## Architecture

- **Frontend:** Next.js (App Router), React, TypeScript, Tailwind CSS, Lucide Icons, Recharts (`frontend/`)
- **Backend:** Python, FastAPI, pandas, NumPy, scikit-learn, OpenCV, Pillow, fpdf2 (`backend/`)
- **Authentication:** Supabase Auth when configured, with a clearly labelled **Local Demo Mode** fallback when Supabase credentials are omitted.

---

## Local Setup

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://127.0.0.1:8000/docs`.

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
copy .env.local.example .env.local
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default |
|---|---|---|
| `APP_ENV` | Environment name | `development` |
| `CORS_ORIGINS` | Comma-separated allowed origins | `http://localhost:3000,http://127.0.0.1:3000` |
| `MAX_UPLOAD_MB` | Max upload size in MB | `250` |
| `SUPABASE_URL` | Supabase project URL (enables PostgreSQL + Storage) | `""` |
| `SUPABASE_SERVICE_ROLE_KEY` | Supabase service role key (server-side only) | `""` |
| `SUPABASE_STORAGE_BUCKET` | Supabase Storage bucket name | `meddata360-files` |
| `HUGGINGFACE_API_KEY` | Optional HuggingFace API key | `""` |
| `OPENAI_API_KEY` | Optional OpenAI API key | `""` |

### Supabase Database & Storage Setup

1. Create a Supabase project at [supabase.com](https://supabase.com).
2. Open **SQL Editor** and run `backend/supabase_schema.sql` to create the PostgreSQL tables (`meddata_datasets`, `meddata_clinical_analyses`, `meddata_integration_images`, `meddata_activities`) and the `meddata360-files` Storage bucket.
3. Add `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` to `backend/.env` (and `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_ANON_KEY` to `frontend/.env.local` for Supabase Auth).
4. Verify `/api/health` returns `"database_mode": "supabase"`. When omitted, the backend automatically uses local in-memory/file persistence.

### Frontend (`frontend/.env.local`)

| Variable | Description | Default |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | Backend FastAPI base URL | `http://127.0.0.1:8000` |
| `NEXT_PUBLIC_SUPABASE_URL` | Optional Supabase URL (enables Supabase Auth) | `""` |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Optional Supabase Anon Key | `""` |

---

## Running Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Docker Deployment

```bash
docker compose up --build
```

## Cloud Deployment (Vercel + Render / Railway)

Because this repository has `frontend/` (Next.js) and `backend/` (FastAPI) in separate folders:

1. **Deploy Backend (`backend/`)** on Render or Railway:
   - **Root Directory:** `backend`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Environment Variables:** Set `CORS_ORIGINS` to your Vercel frontend URL (e.g., `https://your-app.vercel.app`).

2. **Deploy Frontend (`frontend/`)** on Vercel:
   - **Root Directory:** `frontend` *(Required — leaving it at `.` causes a Vercel `404 NOT_FOUND` error)*
   - **Framework Preset:** `Next.js`
   - **Environment Variables:** Set `NEXT_PUBLIC_API_URL` to your deployed backend URL (e.g., `https://your-backend.onrender.com`, without a trailing slash).

