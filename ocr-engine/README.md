# VEYRA OCR engine (Person 03)

A small local service that reads prescriptions and lab reports (photos, scans
and PDFs) and returns structured data for the patient to check: medicines with
strength, dose, frequency and duration, and lab tests with result, unit and
reference range. Every value comes with a confidence score and a pointer to
where it was printed. Anything unreadable stays empty and is flagged. Nothing
is guessed, and nothing is marked verified: that is the patient's job.

Runs fully offline after the first model download. No API keys, no cloud OCR.

- How the backend, frontend and medical-intelligence service connect to it:
  **[INTEGRATION.md](INTEGRATION.md)**
- The original brief: [CLAUDE.md](CLAUDE.md)

## Quick start

Python 3.12 or 3.13 (PaddlePaddle has no wheels for 3.14 yet).

```bash
cd ocr-engine
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest -q                                  # 192 passed, 1 skipped; no network, no models
uvicorn app.main:app --port 8001           # then open http://127.0.0.1:8001/docs
```

The first OCR request downloads the PaddleOCR models (about 45 MB) into
`~/.paddlex/official_models`, outside the repo, and takes a few seconds longer.
After that a page takes about 3 s on a laptop CPU. To download the models at
startup instead, set `OCR_PRELOAD=true`.

To work on the API or parsers without PaddleOCR, install
`requirements-core.txt` and set `OCR_ENGINE=fake`. Text PDFs still work through
their text layer; images then return a "failed" result.

Try it:

```bash
curl -F file=@sample_documents/rx_clear.png -F document_type=prescription http://127.0.0.1:8001/ocr/extract
```

## API

| Endpoint | What it does |
|---|---|
| `GET /health` | `{"status": "ok"}` |
| `POST /ocr/extract` | multipart `file` (+ `document_type`, optional `document_id`) → `OCRResult` |
| `POST /ocr/extract-path` | JSON `{document_id, storage_path, document_type}` for a file the backend stored on a shared disk; only paths inside `OCR_BASE_DIR` |
| `POST /extract` | the same, shaped for the backend's existing OCR client (`raw_text`, `structured_fields`, `engine_version`); HTTP 422 on failure |
| `GET /ocr/engine` | which OCR engine is configured and whether it loads |

`OCRResult` has the five fields the backend's `OCRIngestRequest` expects:
`extracted_text`, `structured_data`, `confidence_score`, `bounding_boxes`,
`extraction_status` (`completed` | `failed`). It also carries `document_id`,
`engine` and `processing_ms`. A failure is always a normal JSON answer with
`extraction_status: "failed"` and a short reason in `structured_data.error`,
never a crash or a hang (requests stop after `OCR_TIMEOUT_SECONDS`, 25 s).
INTEGRATION.md has a full example response and the failure table.

## Configuration

Environment variables with the `OCR_` prefix, or a `.env` file here (git-ignored).
Every setting and its default is in [.env.example](.env.example). The ones you
are most likely to change:

| Variable | Default | |
|---|---|---|
| `OCR_ENGINE` | `paddle` | `fake` = no OCR, for tests and machines without PaddleOCR |
| `OCR_BASE_DIR` | `../backend/uploads` | the only folder `/ocr/extract-path` may read |
| `OCR_TIMEOUT_SECONDS` | `25` | keep below the caller's timeout (the backend's is 30 s) |
| `OCR_UNCERTAIN_BELOW` | `0.75` | fields below this confidence are flagged |
| `OCR_PADDLE_DET_MODEL` / `OCR_PADDLE_REC_MODEL` | `PP-OCRv5_mobile_det` / `PP-OCRv5_mobile_rec` | see "Speed and models" |
| `OCR_MEDICINE_MATCHER` | `local` | `medical_intelligence` = ask Person 04's service, with the local list as fallback |

## How it works

```
file ──► type check (magic bytes) ──► PDF? ── text layer ──────────────► lines (confidence 1.0)
                                        └── no text layer: render 200 DPI ─┐
         image ─────────────────────────────────────────────────────────────┤
                                                                           ▼
     preprocess: EXIF fix · resize to 1600–2000 px · denoise · CLAHE · sharpen if blurred
                 · try 0/90/180/270° (projection-profile guess first) · deskew ±10°
                                                                           ▼
     OCR (PaddleOCR behind OCREngine.run(image) -> list[TextLine]) ──► lines with boxes
                                                                           ▼
     group lines into printed rows ──► classify (caller's type, else keywords)
                                                                           ▼
     prescription parser / lab parser ──► per-field confidence + flags ──► candidates
```

| Folder | Contents |
|---|---|
| `app/preprocessing/` | OpenCV clean-up. A 3×3 matrix records every resize and rotation, so boxes are reported in the uploaded file's own pixel coordinates. |
| `app/extraction/` | the `OCREngine` interface, the PaddleOCR engine (imported lazily), a fake engine for tests, the PDF reader and the pipeline with its timeout |
| `app/parsers/` | row grouping, the prescription and lab parsers, document-type detection, header fields (doctor, clinic, lab, date) |
| `app/confidence/` | turns OCR line confidences into field confidences and plain-language flags |
| `app/catalogue/` | 52-entry seed list of common generics and Indian brands; `match_medicine()` returns up to 3 RapidFuzz candidates |
| `app/schemas/` | the Pydantic output contract |
| `app/samples.py`, `app/evaluate.py` | sample generator and evaluation script |

**Prescriptions.** Medicines are found by their list number or dosage form
(`Tab`, `Cap`, `Syp`, `Inj`, `Oint`, drops, inhalers…). Each medicine can run
over several lines. It reads:

- strengths: `500 mg`, `15 mg/5 mL`, `500 mg + 125 mg`, `0.1%`
- dose patterns: `1-0-1` and `½-0-½`, including OCR misreads like `1-O-l`
- `OD`/`BD`/`TDS`/`QID`/`HS`/`SOS`/`STAT`/`Q6H`
- durations: `x 5 days`, `5/7`, `for 2 weeks`
- `AC`/`PC` and "after food"
- doses: `1 tab`, `5 ml`
- routes and quantities

It also handles OCR's habit of gluing codes together (`5mlBD`, `ODAC`) and of
reading `1.` as `1,`.

**Lab reports.** One test per row: name, result (number or qualitative, such
as "Negative"), unit, printed reference range, and the H/L flag only if
printed. Rows with patient details (age, sex, UHID, phone) are skipped.

**Never inventing data.** Concrete rules, each covered by a test:

- A missing field stays `null`, is marked `uncertain`, and is listed in
  `flags` (e.g. `"dosage missing for med-2"`).
- Dosage is taken from a `1-0-1` pattern only for tablets and capsules, and
  only when all the non-zero numbers are equal. For `1-0-2` or a syrup it
  stays `null`.
- A bare number is never a strength. "Dolo 650" keeps 650 in the name.
- An injection with no printed route has route `null`, not a guess.
- Dates are read as DD/MM/YYYY (the Indian convention) and invalid dates are
  rejected. Dates of birth are ignored.
- Catalogue matches are only suggestions in `candidates`. The printed name is
  never replaced.
- Every item has `status: "pending"` and the document has
  `verification_status: "pending"`.

## Tests

```bash
pytest -q              # 192 tests, fake OCR engine: no network, no model download
pytest -q --runslow    # adds one test that runs the real PaddleOCR on a sample
```

The tests cover:

- prescription shorthand
- strengths, durations and lab ranges
- the never-invent rules
- the text-PDF vs scanned-PDF path
- rotated, blurred and blank images
- corrupt and unsupported files
- timeouts
- path-escape attempts on `/ocr/extract-path`

`tests/test_contract.py` validates the output against copies of the backend's
`OCRIngestRequest`, the backend's actual OCR client on `origin/backend`, the
medical-intelligence readers, and the frontend's key names. If a contract
changes on their side, update the copies there.

## Evaluation notes

`python -m app.samples` regenerates six **synthetic** documents in
`sample_documents/` (no real patient data). `labels.json` holds the fields
each document should yield. `python -m app.evaluate` runs the full pipeline on
each one and counts fields that come out exactly right. Text is compared
ignoring case and spacing. It also counts **invented** fields: a value where
the label says there should be none.

| Document | What it tests | Fields correct (real PaddleOCR) | Invented | Time |
|---|---|---|---|---|
| `rx_clear.png` | clean typed prescription, 4 medicines | 24/24 | 0 | 11.4 s (includes model load) |
| `rx_rotated.jpg` | photo turned 90° | 19/19 | 0 | 2.5 s |
| `rx_blurred.jpg` | blurred, 2° skew, JPEG quality 70 | 19/19 | 0 | 2.5 s |
| `lab_report.png` | lab report image, 5 tests, H/L flags | 28/28 | 0 | 2.8 s |
| `lab_report_text.pdf` | PDF with a text layer (no OCR needed) | 23/23 | 0 | 0.0 s |
| `rx_scanned.pdf` | scanned PDF, grey and noisy | 19/19 | 0 | 2.7 s |
| **All** | | **132/132 (100%)** | **0** | |

Measured on 2026-12-20 on an 8-core Windows laptop CPU, with the default
models (PP-OCRv5 mobile, ONNX Runtime). `python -m app.evaluate --engine oracle`
feeds the exact printed text instead of OCR, which checks the parsers alone.
It also scores 132/132.

How to read this honestly:

- **The first real-OCR run scored 124/132.** The misses were OCR quirks: it
  read "5 ml BD" as `5mlBD`, "OD AC" as `ODAC`, and "1." as `1,`. Those
  fields came out empty and flagged, not wrong. The parser now handles these
  patterns (with tests), and the score rose to 132/132. Because the fixes came
  from these same six documents, **132/132 is an optimistic figure**, not a
  measure of accuracy on new documents.
- The samples are typed in a standard font on clean backgrounds. **Real
  prescriptions are often handwritten.** PaddleOCR's printed-text models read
  handwriting poorly, so expect many more empty, flagged fields there. That is
  safe (nothing invented) but less useful. A real evaluation needs a set of
  consented or properly anonymised documents, which this repo must not
  contain.
- The blurred sample is mild (Gaussian radius 1.8 px). Much heavier blur loses
  fields, and the page is then flagged "looks blurred".

### Speed and models

Measured on one page (`rx_clear.png`) on the same laptop:

| Configuration | Time per page | Mean line confidence |
|---|---|---|
| **v5 mobile, ONNX Runtime, detection at 960 px (default)** | **~3 s warm, 8–11 s with model load** | 0.96 |
| v5 mobile, Paddle runtime | 34 s | 0.96 |
| v6 medium det + rec, ONNX Runtime, 960 px | 40 s | 0.996 |
| v6 medium det + rec, ONNX Runtime, PaddleOCR's default detection size | 88 s | 0.99 |
| v6 medium, Paddle runtime | 419 s | 0.99 |

The default is the only setting that fits inside the backend's 30 s timeout on
a laptop CPU. The larger v6 models read more confidently. They would be worth
it on a GPU or with a longer timeout: set `OCR_PADDLE_DET_MODEL=PP-OCRv6_medium_det`,
`OCR_PADDLE_REC_MODEL=PP-OCRv6_medium_rec`, and raise `OCR_TIMEOUT_SECONDS` and
the backend's timeout together.

**Windows note.** With PaddleOCR 3.8 / PaddlePaddle 3.3 on Windows, the Paddle
runtime with oneDNN crashed (`ConvertPirAttribute2RuntimeAttribute not
support`). The default `OCR_PADDLE_RUNTIME=onnxruntime` avoids this and is also
much faster. `OCR_PADDLE_RUNTIME=paddle` (with `OCR_PADDLE_MKLDNN=false`) still
works, slowly.

## Limitations

- Typed documents only in practice; handwriting will mostly come back
  flagged (see above).
- English only (`OCR_LANG=en`). Hindi or other scripts need a different
  PaddleOCR language model and parser vocabulary.
- One medicine or test per printed row. Tables with merged cells or two
  columns of tests side by side are not split correctly.
- The seed catalogue has 52 medicines. A name outside it still comes through
  exactly as printed, with an info flag and no candidates. Person 04's
  service can replace the catalogue (`OCR_MEDICINE_MATCHER=medical_intelligence`).
- Requests are handled one at a time by default (`OCR_WORKERS=1`), because
  OCR is CPU-bound.
