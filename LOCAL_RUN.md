# VEYRA local run guide

VEYRA is a healthcare prototype, not a diagnostic or prescribing system. OCR fields remain pending until the patient reviews them. The run configuration below uses real PaddleOCR and the real Medical Intelligence service.

## 1. Start PostgreSQL

Use an existing PostgreSQL 16+ server, or (if Docker is installed) start a local development database:

```powershell
docker run --name veyra-postgres -e POSTGRES_USER=veyra -e POSTGRES_PASSWORD=replace-me -e POSTGRES_DB=veyra_db -p 5432:5432 -v veyra-pgdata:/var/lib/postgresql/data -d postgres:16
```

Set `DATABASE_URL` in the existing `backend/.env` to match the credentials for your local database. Do not replace the entire file if it already contains local settings. The example file is `backend/.env.example`.

### Existing PostgreSQL server credential check

On the current machine, PostgreSQL services are running and listeners exist on ports `5432` and `5433`. The backend configuration currently resolves to `localhost:5432`, database `veyra_db`, user `postgres`; `backend/.env` does not define `DATABASE_URL`, so the app falls back to its development default. A connection attempt reached PostgreSQL on `5432` and was rejected with password authentication failure. The database's existence could not be checked without a successful login.

Do not reset either PostgreSQL instance or remove any database. Open PostgreSQL SQL Shell (`psql`) or pgAdmin and connect to the intended instance using credentials you already control. In an authenticated SQL Shell session, inspect the database first:

```sql
SELECT datname FROM pg_database WHERE datname = 'veyra_db';
SELECT rolname FROM pg_roles WHERE rolname IN ('postgres', 'veyra_app');
```

Prefer a dedicated application login. If `veyra_app` is absent, create it in the authenticated SQL Shell, then set its password with psql's hidden prompt:

```sql
CREATE ROLE veyra_app LOGIN;
```

```text
\password veyra_app
```

If `veyra_db` is absent, create it only after confirming the query returned no row:

```sql
CREATE DATABASE veyra_db OWNER veyra_app;
```

If it already exists, leave its data intact and grant the application role the needed connection/schema permissions after reviewing that database's current ownership and grants. Do not create a second database to work around a failed login.

Then edit only the database setting line in the existing `backend/.env`, using the password you chose (URL-encode reserved characters). Do not paste the password into a terminal command, chat, or log:

```dotenv
DATABASE_URL=postgresql+psycopg://veyra_app:<URL-ENCODED-PASSWORD>@localhost:5432/veyra_db
```

Choose port `5432` or `5433` based on the instance you authenticated to. After the setting is in place, verify the connection and database name before running migrations.

## 2. Apply backend migrations and start the API

In a PowerShell terminal:

```powershell
cd C:\projects\VEYRA\backend
```

Ensure the existing `.venv` is active or use its interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend API: `http://localhost:8000/api/v1` and Swagger UI: `http://localhost:8000/docs`.

## 3. Start genuine PaddleOCR

Use the existing Python 3.12 OCR environment, which has PaddleOCR installed. In a second terminal:

```powershell
cd C:\projects\VEYRA\ocr-engine
$env:OCR_ENGINE = "paddle"
$env:OCR_PADDLE_RUNTIME = "onnxruntime"
$env:OCR_PRELOAD = "true"
.\.venv312\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Check `http://localhost:8001/ocr/engine`; require `engine: paddle`, `name: paddleocr`, and `available: true`. If model loading fails, uploads return an OCR failure and no fabricated fields are created. OCR API port: `8001`.

## 4. Start Medical Intelligence

In a third terminal:

```powershell
cd C:\projects\VEYRA\medical-intelligence
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8002 --reload
```

Check `http://localhost:8002/health`. Medical Intelligence API port: `8002`.

## 5. Start the frontend

Check the existing `frontend/.env` has `VITE_API_BASE_URL=http://localhost:8000/api/v1` and `VITE_USE_MOCK_API=false`. Then in a fourth terminal:

```powershell
cd C:\projects\VEYRA\frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://localhost:5173`. Frontend port: `5173`.

## Configuration summary

In `backend/.env`, set `OCR_SERVICE_URL=http://localhost:8001`, `OCR_USE_MOCK=false`, `MEDICAL_INTELLIGENCE_URL=http://localhost:8002`, and `MEDICAL_INTELLIGENCE_USE_MOCK=false`, alongside a valid PostgreSQL `DATABASE_URL`. Keep credentials in ignored `.env` files; only placeholder values belong in `.env.example`.

## Workflow and checks

Register a patient, log in, upload a prescription or lab image/PDF, review every extracted field, then confirm. Check the resulting record with `/api/v1/records`; pending/rejected items are excluded from Medical Intelligence. Patient timeline, summary, and safety endpoints return `503` when Medical Intelligence is unavailable rather than returning fake successful analysis. Doctor registration starts unverified; an administrator must use the protected doctor verification endpoint before record access. Patient consent must be active for every doctor record request.

Run module tests from each module using its existing environment:

```powershell
# frontend
npm run build
# backend
.\.venv\Scripts\python.exe -m pytest -q
# OCR unit/API/contract tests
.\.venv312\Scripts\python.exe -m pytest -q
# real PaddleOCR inference acceptance (uses generated, non-patient documents)
.\.venv312\Scripts\python.exe -m pytest -q --runslow tests/test_real_paddle_acceptance.py
# Medical Intelligence
.\.venv\Scripts\python.exe -m pytest -q
```

The genuine OCR acceptance test renders synthetic prescription and laboratory reports in memory, checks a scanned prescription PDF, verifies the OCR engine endpoint and calls the backend-compatible `/extract` response. It does not use sample documents or patient data.
