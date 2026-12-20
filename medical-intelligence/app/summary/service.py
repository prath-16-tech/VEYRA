"""Deterministic, source-linked English/Hindi summary generator (NO LLM, NO diagnosis)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings
from app.logging_config import get_logger
from app.medicines.normaliser import normalise_text
from app.safety.verification import (
    extract_verified_labs,
    extract_verified_medications,
    is_record_verified,
)
from app.schemas.records import MedicalRecordInput
from app.schemas.summary import (
    HealthSummaryCitation,
    HealthSummaryRequest,
    HealthSummaryResponse,
    LabExplanationItem,
    LanguageSummaryContent,
)
from app.timeline.service import TimelineService

logger = get_logger("summary.service")


class BilingualSummaryService:
    """
    Generates concise English and Hindi factual summaries strictly from verified records.

    Safety invariants:
    - Unverified / pending / rejected records are EXCLUDED and counted.
    - Every factual statement links to its verified source record ID and document ID.
    - Lab values, units, and printed reference ranges are preserved verbatim.
    - Never generates diagnoses, treatment recommendations, or advice to stop medicines.
    """

    def __init__(
        self,
        timeline_service: TimelineService,
        lab_reference_path: Optional[Path] = None,
    ) -> None:
        settings = get_settings()
        self.timeline_service = timeline_service
        self.lab_reference_path = (
            Path(lab_reference_path)
            if lab_reference_path
            else settings.data_path / "lab_reference_info.json"
        )
        self.lab_info: dict[str, dict[str, Any]] = {}
        self._load_lab_info()

    def _load_lab_info(self) -> None:
        if not self.lab_reference_path.exists():
            logger.warning("Lab reference info file not found at %s", self.lab_reference_path)
            return
        with self.lab_reference_path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        for entry in payload.get("labs", {}).values():
            for alias in entry.get("aliases", []):
                self.lab_info[normalise_text(alias)] = entry

    def generate_from_request(self, request: HealthSummaryRequest) -> HealthSummaryResponse:
        return self.generate_summary(
            patient_id=request.patient_id,
            patient_name=request.patient_name or "Patient",
            records=request.records,
        )

    def generate_summary(
        self,
        *,
        patient_id: str,
        patient_name: str,
        records: list[MedicalRecordInput],
    ) -> HealthSummaryResponse:
        now_iso = datetime.now(timezone.utc).isoformat()
        verified_records = [r for r in records if is_record_verified(r)]
        unverified_excluded = len(records) - len(verified_records)

        timeline = self.timeline_service.build_timeline(
            patient_id=patient_id,
            records=verified_records,
            descending=False,
        )

        if not verified_records:
            return HealthSummaryResponse(
                generatedAt=now_iso,
                patientName=patient_name,
                verifiedRecordsCount=0,
                unverifiedRecordsExcluded=unverified_excluded,
                english=LanguageSummaryContent(
                    overview=(
                        "No verified medical records are currently available to summarise."
                        + (
                            f" {unverified_excluded} unverified record(s) were excluded pending human review."
                            if unverified_excluded
                            else ""
                        )
                    ),
                ),
                hindi=LanguageSummaryContent(
                    overview=(
                        "सारांश तैयार करने के लिए वर्तमान में कोई सत्यापित मेडिकल रिकॉर्ड उपलब्ध नहीं है।"
                        + (
                            f" मानव समीक्षा लंबित होने के कारण {unverified_excluded} असत्यापित रिकॉर्ड को शामिल नहीं किया गया है।"
                            if unverified_excluded
                            else ""
                        )
                    ),
                ),
                citations=[],
            )

        en_findings: list[str] = []
        hi_findings: list[str] = []
        en_med_history: list[str] = []
        hi_med_history: list[str] = []
        en_labs: list[LabExplanationItem] = []
        hi_labs: list[LabExplanationItem] = []
        en_events: list[str] = []
        hi_events: list[str] = []
        citations: list[HealthSummaryCitation] = []
        seen_citation_keys: set[tuple[str, str]] = set()

        def _add_citation(statement: str, rec: MedicalRecordInput) -> None:
            doc_id = rec.document_id or rec.id
            key = (rec.id, statement)
            if key in seen_citation_keys:
                return
            seen_citation_keys.add(key)
            citations.append(
                HealthSummaryCitation(
                    statement=statement,
                    sourceRecordId=rec.id,
                    sourceDocumentId=doc_id,
                    sourceDocumentTitle=rec.document_title or rec.title,
                    date=rec.record_date[:10] if rec.record_date else None,
                )
            )

        records_by_id = {r.id: r for r in verified_records}

        for ev in timeline.events:
            rec = records_by_id.get(ev.sourceRecordId)
            if not rec:
                continue
            date_label_en = ev.date[:10] if ev.date else "date not recorded"
            date_label_hi = ev.date[:10] if ev.date else "तिथि दर्ज नहीं"

            en_events.append(f"[{date_label_en}] {ev.title} ({ev.sourceDocumentTitle})")
            hi_events.append(f"[{date_label_hi}] {ev.title} ({ev.sourceDocumentTitle})")

            meds = extract_verified_medications(rec)
            for med in meds:
                strength = f" {med.strength}" if med.strength else ""
                freq = f" — {med.frequency}" if med.frequency else ""
                dur = f" ({med.duration})" if med.duration else ""
                status_en = (med.status or "recorded").capitalize()
                status_hi = self._translate_med_status(med.status)

                en_med_line = f"{med.medicine_name}{strength}{freq}{dur} [{status_en}] (Source: {ev.sourceDocumentTitle})"
                hi_med_line = f"{med.medicine_name}{strength}{freq}{dur} [{status_hi}] (स्रोत: {ev.sourceDocumentTitle})"
                en_med_history.append(en_med_line)
                hi_med_history.append(hi_med_line)
                _add_citation(f"Medication recorded: {med.medicine_name}{strength}".strip(), rec)

            if meds:
                med_names = ", ".join(m.medicine_name for m in meds)
                en_findings.append(
                    f"Verified record '{ev.title}' ({date_label_en}) lists {len(meds)} medicine(s): {med_names}."
                )
                hi_findings.append(
                    f"सत्यापित रिकॉर्ड '{ev.title}' ({date_label_hi}) में {len(meds)} दवाएँ दर्ज हैं: {med_names}।"
                )

            labs = extract_verified_labs(rec)
            for lb in labs:
                # Preserve exact reported value and unit verbatim!
                value_str = f"{lb.result} {lb.units}".strip() if lb.units else lb.result
                info = self.lab_info.get(normalise_text(lb.test_name))
                range_note_en = (
                    f" Reported reference range: {lb.reference_range}."
                    if lb.reference_range
                    else " Reference range not provided in source record."
                )
                range_note_hi = (
                    f" रिपोर्ट में दी गई संदर्भ सीमा: {lb.reference_range}।"
                    if lb.reference_range
                    else " स्रोत रिकॉर्ड में संदर्भ सीमा उपलब्ध नहीं है।"
                )
                en_expl = (
                    (info["en"] + range_note_en)
                    if info
                    else f"Reported laboratory measurement preserved verbatim from the verified report.{range_note_en}"
                )
                hi_expl = (
                    (info["hi"] + range_note_hi)
                    if info
                    else f"सत्यापित रिपोर्ट से यथावत दर्ज लैब माप।{range_note_hi}"
                )

                en_labs.append(
                    LabExplanationItem(
                        test=lb.test_name,
                        value=value_str,
                        referenceRange=lb.reference_range,
                        explanation=en_expl,
                        sourceDocumentId=rec.document_id or rec.id,
                        sourceRecordId=rec.id,
                    )
                )
                hi_labs.append(
                    LabExplanationItem(
                        test=lb.test_name,
                        value=value_str,
                        referenceRange=lb.reference_range,
                        explanation=hi_expl,
                        sourceDocumentId=rec.document_id or rec.id,
                        sourceRecordId=rec.id,
                    )
                )
                _add_citation(f"{lb.test_name}: {value_str}", rec)
                en_findings.append(
                    f"Lab result from '{ev.title}' ({date_label_en}): {lb.test_name} = {value_str}."
                )
                hi_findings.append(
                    f"'{ev.title}' ({date_label_hi}) की लैब रिपोर्ट: {lb.test_name} = {value_str}।"
                )

            if not meds and not labs:
                en_findings.append(f"Verified event '{ev.title}' ({date_label_en}) recorded from source document.")
                hi_findings.append(f"स्रोत दस्तावेज़ से सत्यापित रिकॉर्ड '{ev.title}' ({date_label_hi}) दर्ज है।")
                _add_citation(ev.title, rec)

        if unverified_excluded > 0:
            en_findings.append(
                f"{unverified_excluded} pending/unverified record(s) were excluded until human verification is completed."
            )
            hi_findings.append(
                f"मानव सत्यापन पूरा होने तक {unverified_excluded} लंबित/असत्यापित रिकॉर्ड को इस सारांश से बाहर रखा गया है।"
            )

        en_overview = (
            f"Summary compiled deterministically from {len(verified_records)} verified medical record(s) "
            f"for {patient_name}, covering {len(en_med_history)} verified medicine entry/entries and "
            f"{len(en_labs)} reported laboratory value(s)."
        )
        hi_overview = (
            f"{patient_name} के {len(verified_records)} सत्यापित मेडिकल रिकॉर्ड से तैयार किया गया सारांश, "
            f"जिसमें {len(hi_med_history)} सत्यापित दवा प्रविष्टि/प्रविष्टियाँ और {len(hi_labs)} लैब रिपोर्ट मान शामिल हैं।"
        )

        logger.info(
            "Generated bilingual summary: patient=%s verified=%d excluded=%d citations=%d",
            patient_id,
            len(verified_records),
            unverified_excluded,
            len(citations),
        )

        return HealthSummaryResponse(
            generatedAt=now_iso,
            patientName=patient_name,
            verifiedRecordsCount=len(verified_records),
            unverifiedRecordsExcluded=unverified_excluded,
            english=LanguageSummaryContent(
                overview=en_overview,
                keyFindings=en_findings,
                labExplanations=en_labs,
                medicationHistory=en_med_history,
                chronologicalEvents=en_events,
            ),
            hindi=LanguageSummaryContent(
                overview=hi_overview,
                keyFindings=hi_findings,
                labExplanations=hi_labs,
                medicationHistory=hi_med_history,
                chronologicalEvents=hi_events,
            ),
            citations=citations,
        )

    def _translate_med_status(self, status: Optional[str]) -> str:
        s = (status or "recorded").strip().lower()
        return {
            "active": "सक्रिय",
            "completed": "पूर्ण",
            "discontinued": "बंद",
            "recorded": "दर्ज",
        }.get(s, "दर्ज")
