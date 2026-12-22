# VEYRA — Medical Intelligence, Safety & Records (Person 04)

This module implements **Person 04's medical intelligence, safety, records, and Emergency HealthPass domain logic** inside the existing VEYRA repository on branch `feature/medical-intelligence`.

> **Prototype Scope Note:** This module is a healthcare information prototype — **not** a complete production clinical system, and **not** a diagnostic or prescribing tool. Backend authentication, RBAC, patient ownership checks, consent enforcement, and shared PostgreSQL tables remain owned by **Person 02**.

## Implemented Features (Verified Against Code)
- **A. Medicine Catalogue** (`app/medicines/catalogue.py`): Structured, extensible, Pandas-backed prototype catalogue of **36 curated medicines** and **32 canonical active ingredients**, generic names, documented brand aliases, strengths, dosage forms, and source provenance.
- **B. Medicine Search & OCR Matching** (`app/medicines/matcher.py`): RapidFuzz hybrid fuzzy matching tolerating spelling mistakes and OCR glyph errors, considering strength and dosage form, explaining scores, flagging ambiguity/unmatched inputs, and **never auto-confirming** OCR candidates (`verification_status="pending"`, `auto_confirmed=False`).
- **C. Ingredient Normalisation** (`app/medicines/normaliser.py`): Resolves verified medicines (single, brand aliases, combinations/FDCs, synonyms) to consistent canonical `ingredient_id`s. Rejects unverified inputs and never fabricates ingredients.
- **D. Duplicate Ingredient Detection** (`app/safety/duplicates.py`): Detects duplicate active ingredients across multiple verified medicines (e.g., `Dolo 650` + `Combiflam` → `ING-PARACETAMOL`) with record provenance and source references.
- **E. Medicine Interaction Checker** (`app/safety/interactions.py`): Checks pairwise ingredients strictly against **15 documented, reference-backed interactions**. Uncovered pairs are explicitly labelled `unknown` (never assumed safe; zero LLM calls).
- **F. Patient Allergy Cross-Check** (`app/safety/allergies.py`): Compares confirmed patient allergies against direct ingredients, drug classes, and cross-reactive class cautions (**7 documented mappings**). Unconfirmed and unmapped allergies are explicitly preserved.
- **G. Chronological Medical Timeline** (`app/timeline/service.py`): Organises verified prescriptions, lab reports, and consultations chronologically with filtering, missing-date handling, deduplication, medicine/lab details, and source document links.
- **H. English/Hindi Medical Summary** (`app/summary/service.py`): Deterministic bilingual summaries built strictly from verified records, preserving verbatim lab values/units/reference ranges and linking every statement to its source record (no diagnosis, no treatment recommendations).
- **I. Prescription Comparison** (`app/prescriptions/service.py`): Compares two verified prescriptions to highlight added, removed, modified, and unchanged medicines.
- **J. Emergency HealthPass Service & Schemas** (`app/emergency/`, `app/schemas/emergency.py`): **Domain service logic only** — does **not** include authentication, PostgreSQL tables, public HTTP routes, or QR image rendering:
  - Cryptographically random bearer tokens (`secrets.token_urlsafe(32)`), stored **SHA-256 hashed only**.
  - Returns **QR payload text only** (`qr_payload`: opaque random token or `EMERGENCY_QR_BASE_URL/<token>`). **Never** embeds patient identifiers or medical details, and does **not** generate a PNG/SVG QR image (image rendering belongs to Person 01 or Person 02).
  - Strict `approved_fields` allow-list projection.
  - **Fail-closed verification filtering:** `EmergencyAllergyItem.verification_status` and `EmergencyMedicationItem.verification_status` default to `"pending"` (never `"verified"`). Omitted, `None`, blank, `pending`, `uncertain`, `unknown`, and `rejected` items are excluded; only explicitly `verified` or `confirmed` entries are returned.
  - Deterministic expiry and patient-scoped revocation via `EmergencyTokenRepository` (`Protocol`) + `InMemoryEmergencyTokenRepository` standalone adapter.
  - PHI-free access logging via `EmergencyAccessLogger` (`Protocol`) + `InMemoryEmergencyAccessLogger` standalone adapter.
- **SQLAlchemy 2.0 Persistence (Reference & Safety Alerts Only)** (`app/db/`): Optional persistence for `mi_data_sources`, `mi_ingredients`, `mi_medicines`, `mi_drug_interactions`, and `mi_safety_alerts` — does **not** duplicate Person 02's core tables (`users`, `patient_profiles`, `medical_documents`, `ocr_extractions`, `medical_records`, `consents`, `audit_logs`, `emergency_tokens`, `access_logs`).

## Implemented vs. Pending Backend Integration
| Capability | Status in `medical-intelligence/` | Requires Person 02 / Team Integration |
| :--- | :--- | :--- |
| Medicine catalogue, RapidFuzz OCR matching, normalisation | Implemented (service + HTTP endpoints) | Person 03 calls `POST /api/v1/medicines/match-ocr` or imports `match_ocr_medicine` |
| Duplicate, interaction, allergy safety engine | Implemented (service + HTTP endpoints) | Person 02 stores confirmed allergies & proxies `GET /api/v1/safety/alerts` |
| Chronological verified timeline | Implemented (`POST /api/v1/timeline`) | Person 02 proxies authenticated `GET` endpoint (see mismatch below) |
| Bilingual EN/HI source-linked summary | Implemented (`POST /api/v1/summary`) | Person 02 proxies authenticated `GET /api/v1/summary` |
| Prescription comparison | Implemented (`POST /api/v1/prescriptions/compare`) | Person 02 / Person 01 UI integration as needed |
| Emergency HealthPass | **Service, schemas, protocols & unit tests only** | **Person 02** must add PostgreSQL `emergency_tokens` / `access_logs` adapters and authenticated/rate-limited HTTP routes; **no** public endpoint is exposed here |
| QR image rendering (PNG/SVG) | Not implemented (returns `qr_payload` text only) | Person 01 (client-side) or Person 02 (server-side) |
| Appointments | **Explicitly out of scope** | Team must confirm ownership (assignment docs differ) |

## Explicitly Out of Scope (Team Confirmation Needed)
- **Appointments module / APIs / screens:** **Not implemented here.** The two planning documents in the team handoff differ on appointment ownership (the *Developer Assignment Pack* lists an Appointment Keeper under Person 04, while the *4-Person Equal Work Distribution* plan omits appointments from Person 04's scope). The team should confirm final ownership before anyone builds appointments.
- **Auth, RBAC, Consent, and Shared PostgreSQL Migrations:** Owned by Person 02 (`backend/` on `origin/backend`).
- **OCR Extraction Pipeline:** Owned by Person 03 (`ocr-engine/`).

## Prototype Data Coverage & Limitations
- **Catalogue coverage:** Only **36 curated medicines** and **32 canonical active ingredients** are bundled — **not** an exhaustive national drug catalogue. Unlisted brands return `unmatched` / `ambiguous` rather than guessing.
- **Interaction coverage:** Only **15 curated pairwise drug interactions** are included. Absence of a reference entry means **`unknown`**, **not** proof of safety. No LLM is used to invent or infer interactions.
- **Allergy mapping coverage:** Only **7 documented allergy/class mappings** plus exact ingredient matches are included. Unconfirmed or unmapped allergy entries are preserved for manual review.
- **Provenance & licences:** See [`data/source_metadata/DATA_SOURCES_AND_LIMITATIONS.md`](data/source_metadata/DATA_SOURCES_AND_LIMITATIONS.md).

## Strict Safety Rules Enforced
- Only human-verified records (`is_patient_verified=True` and not `pending`/`rejected`) enter safety checks, timelines, summaries, or prescription comparisons.
- OCR candidate matching always returns `auto_confirmed=False` and `verification_status="pending"`.
- Emergency HealthPass QR payloads never contain patient details; tokens are hashed at rest and expire/revoke cleanly.
- No LLM is used for drug interactions, diagnoses, or prescribing advice.

## Running Locally & Demo
```powershell
cd c:\Users\Prathamesh\VEYRA\medical-intelligence
copy .env.example .env
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8002
```
- Swagger UI: `http://localhost:8002/docs`
- Health & dataset stats: `GET http://localhost:8002/health`
- Synthetic demo patient end-to-end run: `GET http://localhost:8002/api/v1/demo/patient`

## Running Tests
```powershell
cd c:\Users\Prathamesh\VEYRA\medical-intelligence
python -m pytest -v
```

## Integration Review & Teammate Contracts

### Timeline Contract Mismatch (Action Needed)
There is currently a **path, method, and response-shape mismatch** across the three modules:
| Layer | Current Endpoint | Request | Response |
| :--- | :--- | :--- | :--- |
| **Person 01 (`frontend/src/services/patientService.ts`)** | `GET /api/v1/patient/timeline` | JWT bearer token (optional filters) | `TimelineEvent[]` (bare array) |
| **Person 02 (`origin/backend/app/api/v1/endpoints/records.py`)** | `GET /api/v1/records/timeline` | JWT bearer token | `list[MedicalRecordResponse]` (raw records) |
| **Person 04 (`medical-intelligence/app/api/endpoints/analysis.py`)** | `POST /api/v1/timeline` | `TimelineBuildRequest` (`patient_id`, `records`, filters) | `TimelineResponse` (wrapped `{ total_events, events: TimelineEventResponse[], ... }`) |

**Recommended compatible integration path (no breaking changes):**
1. Keep `medical-intelligence`'s `POST /api/v1/timeline` as an **internal stateless service** called by Person 02 (no auth/DB duplication in Person 04).
2. In Person 02's backend, upgrade `GET /api/v1/records/timeline` (or add an alias route `GET /api/v1/patient/timeline`) that authenticates the patient, loads verified `MedicalRecord` rows from PostgreSQL, calls Person 04's `POST /api/v1/timeline`, and returns the `events` array (`TimelineEvent[]`) expected by Person 01 (keeping query filters `event_type`, `date_from`, `date_to`, `search` optional).
3. Similarly, Person 02 should add authenticated proxy routes for `GET /api/v1/safety/alerts` (returning `SafetyCheckResponse.frontend_alerts`) and `GET /api/v1/summary` (returning `HealthSummaryResponse`).

### Emergency HealthPass API Contract for Person 02
Person 04 provides `EmergencyHealthPassService`, `EmergencyTokenRepository`, and `EmergencyAccessLogger` without exposing unauthenticated public routes. Person 02 should implement PostgreSQL adapters for `emergency_tokens` and `access_logs` and mount these endpoints:
- `POST /api/v1/emergency/qr` *(patient JWT required)* → calls `service.create_token(...)`, returns `EmergencyTokenCreateResponse` once (`access_token`, `qr_payload`, `approved_fields`, `expires_at`).
- `GET /api/v1/emergency/tokens` *(patient JWT required)* → calls `service.list_patient_tokens(patient_id)`, returns `list[EmergencyTokenSummary]` (never raw tokens).
- `POST /api/v1/emergency/tokens/{token_id}/revoke` *(patient JWT + ownership required)* → calls `service.revoke_token(token_id, patient_id)`, returns `EmergencyTokenSummary`.
- `GET /api/v1/emergency/{token}` *(rate-limited, HTTPS-only, no patient JWT)* → calls `service.resolve_emergency_profile(...)`, returns `EmergencyProfileViewResponse` (or HTTP `404` invalid, `410` expired/revoked). Every attempt is recorded via `EmergencyAccessLogger`.

### Other Teammate Contracts
- **Person 01 (Frontend):**
  - `GET /api/v1/medicines/search`, `GET /api/v1/medicines/fuzzy-search`, `GET /api/v1/medicines/{medicine_id}`, `GET /api/v1/sources`
  - `SafetyCheckResponse.frontend_alerts` matches `MedicineSafetyAlert` (`frontend/src/types/patient.ts`)
  - `POST /api/v1/summary` matches `AIHealthSummary`
- **Person 02 (Backend):**
  - `POST /analyze` matches `backend/app/integrations/medical_intelligence_client.py` (`MedicalIntelligenceClient.analyze_verified_records`). Set `MEDICAL_INTELLIGENCE_URL=http://localhost:8002` and `MEDICAL_INTELLIGENCE_USE_MOCK=false`.
- **Person 03 (OCR Engine):**
  - HTTP: `POST /api/v1/medicines/match-ocr`
  - Python import: `from app.medicines import match_ocr_medicine`
