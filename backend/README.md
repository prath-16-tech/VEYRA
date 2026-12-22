# VEYRA — Backend (Person 02)

**AI-Powered Medical Document Intelligence & Patient Safety Platform**

This repository contains the complete backend for **Person 02** (Authentication, Database, API Development, Document Management, OCR Integration, Medical Records, Consent Management, and Audit Logging).

## Tech Stack
- **Python 3.12+**
- **FastAPI** & **Uvicorn**
- **PostgreSQL** & **SQLAlchemy 2.0**
- **Alembic** (database migrations)
- **Pydantic v2**
- **JWT** (`python-jose`) & **Argon2** (`argon2-cffi`)
- **Pytest** & **HTTPX**

## Folder Structure
```text
backend/
  app/
    main.py
    core/         # config.py, security.py, dependencies.py
    db/           # base.py, database.py
    models/       # user, patient, doctor, document, ocr, medical_record, consent, audit_log
    schemas/      # Pydantic v2 request/response schemas
    api/v1/       # Versioned REST endpoints
    services/     # Business logic & consent enforcement
    integrations/ # Person 03 OCR & Person 04 Medical Intelligence clients
    utils/        # File validation & path traversal protection
  alembic/        # Migrations (0001_initial_schema.py)
  tests/          # Automated Pytest suite
  uploads/        # Private document storage (not publicly exposed)
  .env.example
  alembic.ini
  requirements.txt
```

## Setup & Installation

1. **Create virtual environment & install dependencies**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\pip install -r requirements.txt
   ```

2. **Configure environment**
   ```powershell
   copy .env.example .env
   # Edit .env with your PostgreSQL credentials and a strong JWT_SECRET_KEY
   ```

3. **Run PostgreSQL migrations**
   Ensure PostgreSQL is running and the `veyra_db` database exists, then run:
   ```powershell
   .\.venv\Scripts\alembic upgrade head
   ```

4. **Start the API server**
   ```powershell
   .\.venv\Scripts\uvicorn app.main:app --reload
   ```
   - **Swagger UI**: `http://localhost:8000/docs`
   - **ReDoc**: `http://localhost:8000/redoc`

## Core Workflows
- **Authentication**: `POST /api/v1/auth/register/patient`, `POST /api/v1/auth/register/doctor`, `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`.
- **Document -> OCR -> Verified Record**:
  1. `POST /api/v1/documents/upload`
  2. `POST /api/v1/ocr/{document_id}/process` (uses `OCR_USE_MOCK=true` until Person 03 OCR service URL is configured)
  3. `PUT /api/v1/ocr/{document_id}/review`
  4. `POST /api/v1/ocr/{document_id}/verify` (creates a patient-verified `MedicalRecord`)
- **Consent Management**:
  - Patients grant consent (`POST /api/v1/consents`), view consents (`GET /api/v1/consents`), and revoke consent (`POST /api/v1/consents/{consent_id}/revoke`).
  - Doctors can only access `GET /api/v1/doctors/patients/{patient_id}/records` when verified and holding an active, non-expired consent.

## Running Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
