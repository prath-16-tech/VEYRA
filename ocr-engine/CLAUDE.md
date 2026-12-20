# CLAUDE.md — VEYRA OCR engine (Person 03)

You are building `ocr-engine/` for VEYRA, a dual-portal healthcare prototype:
patients upload prescriptions and lab reports, OCR extracts the data, the
patient verifies it, and doctors see records only with patient consent.

This file is your full brief. Read it all before writing code.

## Ground rules

- Work **only** inside `ocr-engine/` and the root `.gitignore`. Do not edit
  `frontend/` or `backend/`. If integration needs a backend change, write it
  down in `ocr-engine/INTEGRATION.md` instead.
- All work goes on the branch **`feature/ocr-engine`** (see "Git and push" at
  the end). Never push to `main`, `feature/frontend` or `feature/backend`.
- **Never invent data.** A missing or unreadable dosage, strength, date, etc.
  stays `null` and is flagged `uncertain`. OCR output is always "pending
  verification"; this service never marks anything verified.
- Use **synthetic** sample documents only. No real patient data in the repo.
- No secrets, API keys or paid/cloud OCR services. Everything runs locally.
- OCR failures must return a usable `extraction_status: "failed"` response,
  never crash or hang the caller.
- Check current versions of each library on PyPI before pinning them.

## Tech stack

Python 3.12+, FastAPI, Pydantic v2, PaddleOCR (primary engine), OpenCV,
Pillow, PyMuPDF, RapidFuzz, Pytest. Put the OCR engine behind a small
interface (`OCREngine.run(image) -> list[TextLine]`) so tests can use a fake
engine and never download PaddleOCR models. PaddleOCR is imported lazily.

## Folder layout to build

```
ocr-engine/
├── app/
│   ├── main.py               # FastAPI app (port 8001)
│   ├── config.py             # settings via env vars, with defaults
│   ├── preprocessing/        # orientation, resize, denoise, contrast, deskew (OpenCV)
│   ├── extraction/           # engine interface, PaddleOCR engine, PDF text layer, pipeline
│   ├── parsers/              # prescription parser, lab report parser
│   ├── confidence/           # per-field confidence + uncertainty flags
│   ├── schemas/              # Pydantic models (contract below; a starter is in schemas/output.py)
│   └── catalogue/            # small seed medicine list + RapidFuzz candidate matching
├── sample_documents/         # synthetic prescriptions/labs (generate them with Pillow/PyMuPDF)
├── tests/
├── requirements.txt
├── README.md                 # setup, run, API, evaluation notes
├── INTEGRATION.md            # how backend/frontend should call this service
└── .env.example              # only non-secret settings
```

## Pipeline

1. **Input**: JPEG/PNG/WebP images, scanned PDFs, text PDFs. Max 10 MB
   (matches backend `MAX_UPLOAD_SIZE_MB`).
2. **PDF**: open with PyMuPDF. If a page has a text layer, use it (confidence
   1.0, boxes from the text spans). Otherwise render the page at ~200 DPI and
   OCR it.
3. **Preprocess** each image: fix EXIF orientation, detect 90/180° rotation,
   resize so the long side is ~1600–2000 px, denoise, CLAHE contrast, deskew.
4. **OCR**: lines with text, confidence (0–1), bounding box
   `[[x1,y1],[x2,y2],[x3,y3],[x4,y4]]`, and page number.
5. **Classify** as prescription or lab report (use the `document_type` the
   caller sends; fall back to keyword heuristics).
6. **Parse**:
   - *Prescription*: per medicine → name, strength, dosage, frequency, route,
     duration, quantity; plus prescriber name, clinic, date. Understand common
     Indian prescription shorthand: `Tab`, `Cap`, `Syp`, `Inj`, `1-0-1`,
     `OD`, `BD`, `TDS`, `QID`, `HS`, `SOS`, `x 5 days`, `AC/PC`.
   - *Lab report*: per test → test name, result, unit, printed reference
     range, flag if printed (H/L); plus report date and lab name.
7. **Confidence**: each field gets its own confidence (from the OCR lines it
   came from). Any field below `0.75`, or missing, gets `uncertain: true` and
   a reason in `flags`.
8. **Candidates**: fuzzy-match each medicine name against
   `app/catalogue/medicines.json` (a small seed list of ~50 common generics and
   Indian brand names with their active ingredients) using RapidFuzz. Return up
   to 3 candidates with scores. Person 04 will later replace this with the real
   catalogue, so keep the matcher behind a function `match_medicine(name)`.

## API

- `GET /health` → `{"status": "ok"}`
- `POST /ocr/extract` — multipart: `file`, `document_type`
  (`prescription` | `lab_report` | `other`), optional `document_id`.
  Returns `OCRResult`.
- `POST /ocr/extract-path` — JSON `{document_id, storage_path, document_type}`
  for when the backend and OCR share a disk (the backend stores files under
  `UPLOAD_DIR`, default `storage/uploads`). Reject paths outside the configured
  base directory.

## Output contract (must match the backend)

The backend already accepts OCR output at
`POST /api/v1/documents/{document_id}/ocr/request` with this body
(`backend/app/schemas/ocr.py`, `OCRIngestRequest`):

```json
{
  "extracted_text": "string or null",
  "structured_data": { ... },
  "confidence_score": 0.0,
  "bounding_boxes": [ ... ],
  "extraction_status": "completed" | "failed"
}
```

So `OCRResult` must contain exactly those five top-level fields (it may add
`document_id`, `processing_ms` and `engine` alongside; the backend ignores
extras). `structured_data` shape:

```json
{
  "document_type": "prescription",
  "pages": 1,
  "prescriber": {"name": "Dr. A. Rao", "confidence": 0.91, "uncertain": false},
  "document_date": {"value": "2026-12-01", "confidence": 0.88, "uncertain": false},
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
      "confidence": 0.93,
      "uncertain": false,
      "field_confidence": {"medicineName": 0.97, "strength": 0.9, "dosage": 0.92},
      "candidates": [{"name": "Paracetamol", "ingredients": ["paracetamol"], "score": 98}],
      "source_box_ids": [3, 4],
      "status": "pending"
    }
  ],
  "labs": [
    {
      "id": "lab-1",
      "testName": "HbA1c",
      "result": "5.6",
      "units": "%",
      "referenceRange": "4.0-5.6",
      "confidence": 0.97,
      "uncertain": false,
      "source_box_ids": [10],
      "status": "pending"
    }
  ],
  "flags": ["dosage missing for med-2"]
}
```

The medication and lab keys (`medicineName`, `strength`, `dosage`,
`frequency`, `duration`, `confidence`, `uncertain`, `status`, `testName`,
`result`, `units`, `referenceRange`) are camelCase on purpose: they match the
frontend types in `frontend/src/types/patient.ts`
(`OCRExtractedMedication`, `OCRExtractedLab`), so the verification screen can
show them without mapping. `status` is always `"pending"` from this service.

`bounding_boxes`: list of
`{"id": int, "page": int, "text": str, "confidence": float, "box": [[x,y]x4]}`.

`confidence_score`: mean confidence of the parsed fields (not of all lines).

On failure: `extraction_status: "failed"`, `structured_data:
{"error": "<short reason>", "flags": [...]}`, other fields `null`.

## Tests (pytest, no network, no model download)

- Fake engine fixture that returns fixed lines + boxes.
- Parsers: frequency shorthand, strength/unit parsing, lab range parsing.
- **Missing dosage stays `null` and `uncertain: true`** (never invented).
- Text PDF uses the text layer; scanned PDF goes through OCR (mock).
- Rotated and blurred images still preprocess without error.
- Corrupt file / unsupported type → `failed` status, HTTP 200 or 422, no crash.
- Output validates against the backend contract (copy `OCRIngestRequest` into a
  test and validate `OCRResult` against it).
- API tests with FastAPI `TestClient` for both endpoints and `/health`.
- One optional real-PaddleOCR test marked `@pytest.mark.slow`, skipped by default.

Also generate 4–6 synthetic sample documents in `sample_documents/` (clear
prescription, rotated prescription, blurred prescription, lab report PNG, text
PDF, scanned PDF) with a small `labels.json` of expected fields, and a script
`python -m app.evaluate` that reports field-level accuracy on them. Put the
results in README under "Evaluation notes".

## INTEGRATION.md must cover

- How the backend should call this service after an upload (recommended:
  backend calls `POST /ocr/extract-path`, then stores the result itself via its
  own OCR ingest code, setting the document to `pending_patient_verification`).
  Note that the backend's existing ingest route needs a patient JWT, so a
  service-to-service path is a backend change for Person 02 to decide.
- Example request/response, failure cases, timeouts (suggest 60 s), and env
  vars (`OCR_PORT=8001`, `OCR_BASE_DIR`, `OCR_ENGINE=paddle|fake`).
- A `docker-compose` snippet for the `ocr-engine` service (do not edit the
  root compose file yourself).

## Definition of done

- `pip install -r requirements.txt && pytest -q` passes from `ocr-engine/`.
- `uvicorn app.main:app --port 8001` runs and `/docs` shows both endpoints.
- README, INTEGRATION.md and evaluation notes written.

## Git and push

```bash
git fetch origin
# base on main if it exists, otherwise on feature/frontend
git checkout -b feature/ocr-engine origin/main 2>/dev/null || git checkout -b feature/ocr-engine origin/feature/frontend
```

Commit in small logical steps (scaffold, preprocessing, extraction, parsers,
API, tests, docs). Before each commit check `git status` for `.env`, `.venv`,
model files, `__pycache__` and real patient files; none may be staged. Then:

```bash
git push -u origin feature/ocr-engine
```

If the push is refused for authentication, stop and ask the user to run
`gh auth login` and `gh auth setup-git` as an account with write access. Never
write a token into a file or the remote URL. Do not push to any other branch.
When done, tell the user to open a PR `feature/ocr-engine` → `main`.
