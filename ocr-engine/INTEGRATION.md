# Integrating the OCR engine

For: Person 02 (backend), Person 01 (frontend) and Person 04 (medical
intelligence). The OCR engine is a separate FastAPI service on port 8001.
It reads a prescription or lab report and returns structured data for the
patient to check. It never marks anything as verified.

What this was checked against (read with `git show`; nothing in `backend/`,
`frontend/` or `medical-intelligence/` was changed):

| Branch | Commit | Files read |
|---|---|---|
| `origin/backend` | `150b548` | `backend/app/integrations/ocr_client.py`, `services/ocr_service.py`, `api/v1/endpoints/ocr.py`, `models/ocr.py`, `models/document.py`, `core/config.py` |
| `origin/feature/medical-intelligence` | `af0ba52` | the `match-ocr` endpoint, `OCRMatchRequest`, and the verified-medication and lab readers |
| `origin/feature/frontend` | `97d0f5b` | `frontend/src/types/patient.ts` (`OCRExtractedMedication`, `OCRExtractedLab`) |

`tests/test_contract.py` holds copies of the backend client, the backend
`OCRIngestRequest` schema from the brief, and the medical-intelligence readers.
It checks this service's output against all of them, so a contract break shows
up as a failing test.

---

## 1. Option A: works today, no backend change

The backend on `origin/backend` already has an OCR client
(`backend/app/integrations/ocr_client.py`). It posts the stored file as
multipart (`file`, `document_type`) to `{OCR_SERVICE_URL}/extract`, with a 30 s
timeout. It then reads `raw_text`, `structured_fields`, `confidence_score` and
`engine_version`. This service has a `POST /extract` route with exactly that
shape.

To switch the backend from its mock to the real engine, set these in
`backend/.env`:

```env
OCR_SERVICE_URL=http://localhost:8001
OCR_USE_MOCK=false
```

The rest of the backend flow stays as it is. The patient calls
`POST /api/v1/ocr/{document_id}/process` (patient JWT). The backend calls this
service and stores the result in `ocr_extractions`. The patient reviews the
result (`PUT .../review`) and verifies it (`POST .../verify`).

Things to know about Option A:

- **Failures.** When extraction fails (unreadable file, timeout, corrupt PDF),
  `/extract` returns **HTTP 422** with the reason in
  `structured_fields.error`. The backend's `raise_for_status()` turns that into
  `OCRStatus.FAILED` / `DocumentStatus.OCR_FAILED`, which is what we want. But
  `error_message` then holds the generic httpx text ("Client error '422
  Unprocessable Entity' ..."), not our reason. If you want the real reason,
  read `response.json()["structured_fields"]["error"]` before calling
  `raise_for_status()`.
- **Timeout.** This service stops after `OCR_TIMEOUT_SECONDS` (default 25 s),
  below the backend's 30 s, so the backend gets a clean "failed" answer instead
  of its own timeout. A normal page takes about 4–15 s on a laptop CPU with the
  default models. If you switch to the larger, more accurate models (see
  README), raise both timeouts. The brief suggests 60 s on the backend.
- **`document_type`.** The frontend sends values such as `Prescription` and
  `Lab report`, and the backend default is `general`. All of these are
  accepted. Prescription and lab spellings are recognised; anything else
  (`general`, `Other`, `Medical report`, `Discharge summary`) means "work it
  out from the text".
- **`engine_version`** is at most 64 characters, to fit
  `ocr_extractions.ocr_engine_version` (String(64)).

## 2. Option B: recommended for later, shared disk

When both services can see the same upload folder (same machine, or a shared
Docker volume), the backend can send the stored path instead of re-uploading
the bytes:

```http
POST http://localhost:8001/ocr/extract-path
Content-Type: application/json

{
  "document_id": "6f1c1d1e-...",
  "storage_path": "D:/Projects/Veyra/backend/uploads/<patient>/<file>.pdf",
  "document_type": "prescription"
}
```

- `storage_path` may be absolute (the backend stores `storage_path` as an
  absolute resolved path) or relative to `OCR_BASE_DIR`. Either way it must
  resolve to a file **inside** `OCR_BASE_DIR`. Anything else is refused with
  400, so the endpoint cannot be used to read other files.
- The response is the brief's five-field `OCRResult` (section 3). That is
  the same shape as `OCRIngestRequest`, so it can be stored as-is.
- The backend stores the result with its own OCR code, and the document waits
  for the patient to verify it. Note: the brief calls this state
  `pending_patient_verification`, but the backend's `DocumentStatus` has no
  such value. Today the closest is `ocr_completed` (document) and `completed`
  (extraction). Whether to add a dedicated status is Person 02's call.
- The backend's OCR routes all need a **patient JWT**
  (`Depends(require_patient)`). If OCR should start automatically after upload
  (no patient request), that needs a service-to-service path in the backend:
  a background task after upload, or an internal route with its own auth. That
  is a backend design decision for Person 02, so it is not done here.

Field mapping if the backend keeps its current columns:

| `OCRResult` (this service) | `ocr_extractions` column |
|---|---|
| `extracted_text` | `raw_text` |
| `structured_data` | `structured_fields` |
| `confidence_score` | `confidence_score` |
| `engine` | `ocr_engine_version` (truncate to 64) |
| `extraction_status` = `failed` | `status = failed`, `error_message = structured_data.error` |
| `bounding_boxes` | no column today; keep it inside `structured_fields` or add a JSON column if the review screen should highlight boxes |

## 3. Endpoints

| Method and path | Body | Returns |
|---|---|---|
| `GET /health` | – | `{"status": "ok"}` |
| `GET /ocr/engine` | – | which OCR engine is configured and whether it loads |
| `POST /ocr/extract` | multipart: `file`, `document_type` (default `other`), optional `document_id` | `OCRResult`, always HTTP 200 |
| `POST /ocr/extract-path` | JSON: `document_id`, `storage_path`, `document_type` | `OCRResult`; 400 if the path is outside `OCR_BASE_DIR`, 404 if not found |
| `POST /extract` | multipart: `file`, `document_type` | `OCRResult` plus `raw_text`, `structured_fields`, `engine_version`; HTTP 422 when extraction failed |

Accepted files: JPEG, PNG, WebP and PDF (text or scanned), at most
`OCR_MAX_UPLOAD_MB` (10 MB, the same as the backend's `MAX_UPLOAD_SIZE_MB`).
The type is detected from the file's content, not its name. PDFs are read up
to `OCR_PDF_MAX_PAGES` pages (10); a flag says if more were skipped.

Interactive docs: http://localhost:8001/docs

### Failure cases

Every failure is a normal JSON body with `extraction_status: "failed"`. The
service does not crash or hang:

| Situation | `/ocr/extract` | `/ocr/extract-path` | `/extract` |
|---|---|---|---|
| Empty, corrupt or unsupported file | 200, failed | 200, failed | 422, failed |
| File over 10 MB | 200, failed | 200, failed | 422, failed |
| Password-protected or empty PDF | 200, failed | 200, failed | 422, failed |
| OCR took longer than `OCR_TIMEOUT_SECONDS` | 200, failed ("OCR timed out after 25 s") | 200, failed | 422, failed |
| PaddleOCR not installed or models can't load | 200, failed | 200, failed | 422, failed |
| Path outside `OCR_BASE_DIR` | – | 400, failed | – |
| File not found | – | 404, failed | – |
| No text at all (e.g. a blank page) | 200, failed ("no text found in the document") | 200, failed | 422, failed |
| Text was read but no medication or test could be parsed | 200, **completed**, empty lists and flags explaining why | same | 200 |

Failed body:

```json
{
  "extracted_text": null,
  "structured_data": {"error": "unsupported file type; send a PDF, JPEG, PNG or WebP file", "flags": []},
  "confidence_score": null,
  "bounding_boxes": null,
  "extraction_status": "failed",
  "document_id": null,
  "engine": null,
  "processing_ms": 3
}
```

## 4. Example response

`POST /ocr/extract` with `sample_documents/rx_clear.png` and
`document_type=prescription`, read by the real PaddleOCR engine. Medications
2–4 and most bounding boxes are cut for length:

```json
{
  "extracted_text": "Sunrise Family Clinic\n12 Lake View Road, Pune (synthetic address)\nDr. Ananya Rao, MBBS, MD Date: 01/12/2026\nPatient: Sample Patient (synthetic) Age: 40\nRX\n1. Tab Paracetamol 500 mg 1-0-1 x 5 days (after food)\n2. Cap Amoxicillin 500 mg 1 cap TDs × 7 days\n3. Syp Ambroxol 15 mg/5 ml 5mlBD x5days\n4. Tab Pantoprazole 40 mg ODAC x14days\nAdvice: Drink plenty of fluids. Review after 5 days.\nSignature",
  "structured_data": {
    "document_type": "prescription",
    "document_type_source": "caller",
    "pages": 1,
    "prescriber": {
      "name": "Dr. Ananya Rao",
      "confidence": 0.9818,
      "uncertain": false,
      "source_box_ids": [3]
    },
    "clinic": {
      "name": "Sunrise Family Clinic",
      "confidence": 0.983,
      "uncertain": false,
      "source_box_ids": [1]
    },
    "lab_name": null,
    "document_date": {
      "value": "2026-12-01",
      "raw": "01/12/2026",
      "confidence": 0.9951,
      "uncertain": false,
      "source_box_ids": [4]
    },
    "medications": [
      {
        "id": "med-1",
        "medicineName": "Paracetamol",
        "strength": "500 mg",
        "dosage": "1 tablet",
        "frequency": "1-0-1",
        "route": "oral",
        "duration": "5 days",
        "quantity": null,
        "dosageForm": "tablet",
        "instructions": "after food",
        "frequency_per_day": 2.0,
        "confidence": 0.974,
        "uncertain": false,
        "field_confidence": {
          "medicineName": 0.985,
          "strength": 0.985,
          "dosage": 0.985,
          "frequency": 0.997,
          "route": 0.985,
          "duration": 0.935,
          "dosageForm": 0.985,
          "instructions": 0.935
        },
        "candidates": [
          {
            "name": "Paracetamol",
            "ingredients": ["paracetamol"],
            "score": 100.0,
            "matched_on": "Paracetamol",
            "medicine_id": null,
            "strength": null,
            "dosage_form": null,
            "source": "seed_catalogue"
          }
        ],
        "source_box_ids": [8, 9, 10],
        "page": 1,
        "bounding_box": [74.0, 433.0, 1120.0, 484.0],
        "source_text": "1. Tab Paracetamol 500 mg 1-0-1 x 5 days (after food)",
        "status": "pending"
      }
    ],
    "labs": [],
    "flags": ["dosage missing for med-4"],
    "page_details": [
      {
        "page": 1,
        "source": "ocr",
        "width": 1240,
        "height": 1754,
        "rotation_applied": 0,
        "preprocessing": ["denoise", "clahe"]
      }
    ],
    "verification_status": "pending"
  },
  "confidence_score": 0.966,
  "bounding_boxes": [
    {
      "id": 1,
      "page": 1,
      "text": "Sunrise Family Clinic",
      "confidence": 0.983,
      "box": [
        [79.0, 79.0],
        [524.0, 79.0],
        [524.0, 122.0],
        [79.0, 122.0]
      ]
    },
    {
      "id": 2,
      "page": 1,
      "text": "12 Lake View Road, Pune (synthetic address)",
      "confidence": 0.9852,
      "box": [
        [76.0, 133.0],
        [646.0, 133.0],
        [646.0, 170.0],
        [76.0, 170.0]
      ]
    }
  ],
  "extraction_status": "completed",
  "document_id": "doc-123",
  "engine": "paddleocr-3.8.0",
  "processing_ms": 7334
}
```

What the fields mean:

- `confidence_score`: the mean confidence of the **parsed fields**, not of all
  the text on the page.
- Every medication and lab has `confidence`, `uncertain`, `field_confidence`
  (one score per field, from the OCR lines it came from) and `source_box_ids`
  (the ids in `bounding_boxes` it was read from). It also has `page`, a
  `bounding_box` `[x1, y1, x2, y2]` and `source_text` (the printed line), so
  the review screen can show the patient where each value came from.
- A field the engine could not read, or read with confidence below
  `OCR_UNCERTAIN_BELOW` (0.75), sets `uncertain: true` and adds a plain reason
  to `flags`, e.g. `"dosage missing for med-4"`. **Missing values stay
  `null`.** The engine never guesses a dosage, strength, date or unit.
- Dosage is filled from a `1-0-1` pattern only for tablets and capsules
  ("1 tablet"). For a syrup, `1-0-1` says how often, not how many mL, so
  the dosage stays `null` unless it is printed.
- `candidates`: up to 3 catalogue matches for the medicine name, with scores
  (0–100). These are suggestions for the patient, not corrections. The printed
  name in `medicineName` is never replaced.
- `bounding_boxes[].box` uses pixel coordinates of the **file as uploaded**
  (after EXIF rotation). For PDFs it uses the page rendered at `OCR_PDF_DPI`
  (200 DPI).

## 5. Frontend (Person 01)

The medication and lab keys are camelCase to match `OCRExtractedMedication`
and `OCRExtractedLab` in `frontend/src/types/patient.ts`, so the verification
screen can read them directly. Two differences to handle:

- Any field can be `null` (see "never guesses" above). The TS types declare
  `strength: string` and so on, so either widen them to `string | null` or
  show an empty, highlighted input for nulls.
- `status` is always `"pending"` from this service. The patient's review sets
  `confirmed`, `edited` or `rejected`.

Extra keys you may want to show: `route`, `quantity`, `dosageForm`,
`instructions` (e.g. "after food"), `candidates`, `source_text`, and on labs
`flag` (`"H"` or `"L"`, only when printed). Show `structured_data.flags` above
the form; they are plain sentences.

## 6. Medical intelligence (Person 04)

- **Catalogue matching.** By default the engine matches names against its own
  seed list (`app/catalogue/medicines.json`, 52 entries). To use your service
  instead, set:

  ```env
  OCR_MEDICINE_MATCHER=medical_intelligence
  OCR_MEDICAL_INTELLIGENCE_URL=http://localhost:8002
  ```

  For each medication the engine then calls
  `POST /api/v1/medicines/match-ocr` with an `OCRMatchRequest`
  (`medicine_name`, `strength`, `dosage_form`, `ocr_confidence` 0–1,
  `document_id`, `page`, `bounding_box` as a flat `[x1, y1, x2, y2]`,
  `max_candidates: 3`). It returns your candidates in the same `candidates`
  list, with `medicine_id`. If your service is down or slow
  (`OCR_MEDICAL_INTELLIGENCE_TIMEOUT`, 3 s), it falls back to the local list,
  so OCR keeps working.
- **Statuses: needs a decision on the backend side.** Your readers skip any
  medication or lab whose `status` is `pending` (and the other unverified
  statuses). That is the right fail-safe, because raw OCR output must not reach
  the safety checks. But it means that when the patient verifies, the backend
  (or frontend) must set each item's `status` to `confirmed` or `edited`
  before saving `clinical_data`. Today `verify_ocr_and_create_record` copies
  `structured_fields` into `clinical_data` unchanged when there are no
  corrections. Those items still say `pending`, so your checks would see
  nothing. `tests/test_contract.py` shows both cases.
- The key names your readers accept (`medicineName`, `dosageForm`,
  `instructions`, `testName`, `units`, `referenceRange`) are what this service
  outputs.

## 7. Configuration

All settings are environment variables with the `OCR_` prefix (or a `.env`
file in `ocr-engine/`). None of them are secrets. See `.env.example` for the
full list.

| Variable | Default | Meaning |
|---|---|---|
| `OCR_PORT` | `8001` | port for `python -m app.main`; with `uvicorn` pass `--port 8001` |
| `OCR_ENGINE` | `paddle` | `paddle` = PaddleOCR; `fake` = no OCR (text PDFs still work), for tests and machines without PaddleOCR |
| `OCR_BASE_DIR` | `../backend/uploads` | the only folder `/ocr/extract-path` may read from; point it at the backend's `UPLOAD_DIR` |
| `OCR_TIMEOUT_SECONDS` | `25` | per-request limit; keep it below the caller's HTTP timeout |
| `OCR_MAX_UPLOAD_MB` | `10` | same as the backend's limit |
| `OCR_UNCERTAIN_BELOW` | `0.75` | fields below this confidence are flagged |
| `OCR_PRELOAD` | `false` | load the OCR models at startup instead of on the first request |
| `OCR_PADDLE_DET_MODEL`, `OCR_PADDLE_REC_MODEL` | `PP-OCRv5_mobile_det`, `PP-OCRv5_mobile_rec` | PaddleOCR models |
| `OCR_PADDLE_RUNTIME` | `onnxruntime` | `onnxruntime` or `paddle` |
| `OCR_MEDICINE_MATCHER` | `local` | `local` or `medical_intelligence` |

## 8. docker-compose snippet

There is no root compose file on any branch yet, and Docker was not
available where this was written, so **this snippet has not been run**. Add
it to the root compose file when there is one:

```yaml
services:
  ocr-engine:
    build:
      context: ./ocr-engine
      dockerfile_inline: |
        FROM python:3.12-slim
        # OpenCV needs these system libraries
        RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
            && rm -rf /var/lib/apt/lists/*
        WORKDIR /app
        COPY requirements.txt requirements-core.txt ./
        RUN pip install --no-cache-dir -r requirements.txt
        COPY app ./app
        CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
    ports:
      - "8001:8001"
    environment:
      OCR_ENGINE: paddle
      OCR_BASE_DIR: /data/uploads
      OCR_PRELOAD: "true"
    volumes:
      - ./backend/uploads:/data/uploads:ro   # same files the backend stores (Option B)
      - paddlex-models:/root/.paddlex        # keep downloaded OCR models between restarts
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')"]
      interval: 30s
      timeout: 5s
      retries: 3

volumes:
  paddlex-models:
```

With Option B the backend would then call `http://ocr-engine:8001/ocr/extract-path`
with paths under `/data/uploads`. Its own `storage_path` values must also use
that mount point, or be sent relative to it. With Option A, set
`OCR_SERVICE_URL=http://ocr-engine:8001` on the backend.

The first OCR request (or startup, with `OCR_PRELOAD=true`) downloads the
PaddleOCR models (about 45 MB on disk for the default mobile models) from PaddlePaddle's model hosting. After that the service runs
offline. No API keys, no paid or cloud OCR.
