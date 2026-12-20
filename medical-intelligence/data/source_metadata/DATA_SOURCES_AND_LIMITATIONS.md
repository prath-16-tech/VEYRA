# Data Sources, Licences & Prototype Limitations

**Module:** VEYRA — Person 04 (`medical-intelligence/`)
**Last Reviewed:** 2026-12-20
**Status:** Hackathon / Academic Prototype (NOT a certified clinical decision-support system)

## 1. Documented Reference Sources

All reference metadata is also stored in machine-readable form at [`sources_and_licences.json`](./sources_and_licences.json).

| Source ID | Source | Role in Prototype | Licence / Reuse Note |
| :--- | :--- | :--- | :--- |
| `SRC-NLEM-2022` | National List of Essential Medicines (NLEM) 2022, MoHFW India | Generic names, strengths, dosage forms, active ingredients | Public government reference; confirm commercial redistribution terms. |
| `SRC-WHO-EML-2023` | WHO Model List of Essential Medicines (23rd List, 2023) | INN generic names, ATC context, respiratory/vitamin entries | CC BY-NC-SA 3.0 IGO; verify commercial terms before production use. |
| `SRC-CDSCO-REF` | CDSCO Public Drug / FDC Reference Information | Small curated subset of common Indian fixed-dose combinations | Public regulatory reference; no bulk scrape bundled. |
| `SRC-DAILYMED-REF` | NIH / NLM DailyMed (FDA Prescribing Labels) | Well-established pairwise interactions & allergy class rules | U.S. government public domain label data; cite source & version. |
| `SRC-NHS-A2Z-REF` | NHS Medicines A to Z | Informational monitoring notes (warfarin/paracetamol, ICS/Vit D) | Review OGL v3.0 / attribution & regional applicability. |
| `SRC-DDINTER-2` | DDInter 2.0 | Evaluated for future expansion only (NOT bundled) | Research resource; confirm licence before redistribution. |

## 2. ABDM / Official Registry Boundary
- VEYRA's `HealthPass ID` is an internal product identifier, **not** an official ABHA ID.
- Official ABDM / Drug Registry integration requires formal onboarding, API credentials, and compliance review and is outside the scope of this prototype.

## 3. Prototype Coverage & Limitations
1. **Catalogue size:** Contains **36 curated entries** and **32 canonical active ingredients** (single-ingredient and FDC products covering common analgesics, antibiotics, respiratory, endocrine, vitamin, and cardiovascular agents). This is **not** an exhaustive national drug catalogue.
2. **Brand alias coverage:** Brand names reflect widely known examples mapped only where active ingredients are reliably established. Unlisted brands return `unmatched` or `ambiguous` rather than guessing.
3. **Interaction dataset:** Contains **15 curated, label-backed pairwise drug interactions**.
   - **Critical safety rule:** If a medicine pair is **not** in this dataset, the engine reports `unknown` (`no_reference_entry_found`), **never** "safe" or "no interaction."
   - **No LLM is used** to invent, infer, or guess drug interactions.
4. **Allergy cross-checks:** Covers **7 documented allergy/class mappings** (penicillin, beta-lactam, NSAID/salicylate, sulfonamide antibiotic, macrolide, paracetamol/acetaminophen, cephalosporin) plus exact ingredient matching. Uncertain or unmapped allergy strings are explicitly preserved with status `uncertain` / `unmapped_allergy_term`.
5. **Multilingual summaries:** English and Hindi summaries are generated **deterministically** from verified medical records only, preserving verbatim lab values, units, and printed reference ranges, with every statement linked to its source record. They **never** generate diagnoses, prognoses, or treatment recommendations.
6. **Synthetic demo data:** [`demo_patient_records.json`](../processed/demo_patient_records.json) contains strictly synthetic patient data. Do **not** commit real patient records into this repository.

## 4. Extensibility
To add new medicines, ingredients, interactions, or allergy rules without changing Python code:
1. Add the source entry to `data/source_metadata/sources_and_licences.json`.
2. Append verified records to `data/processed/ingredients.json`, `medicine_catalogue.json`, `drug_interactions.json`, or `allergy_mappings.json` (or ingest via `MedicalIntelligenceRepository` into PostgreSQL).
3. Run `pytest` to validate schema integrity and cross-references (`ingredient_id` and `source_id` foreign-key consistency).
