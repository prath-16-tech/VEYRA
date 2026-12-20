"""Chronological medical timeline builder strictly over verified records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from app.logging_config import get_logger
from app.safety.verification import (
    extract_verified_labs,
    extract_verified_medications,
    is_record_verified,
)
from app.schemas.records import MedicalRecordInput
from app.schemas.timeline import (
    TimelineBuildRequest,
    TimelineEventResponse,
    TimelineResponse,
)

logger = get_logger("timeline.service")

RECORD_TYPE_MAP: dict[str, str] = {
    "prescription": "PRESCRIPTION",
    "rx": "PRESCRIPTION",
    "lab_report": "LAB_REPORT",
    "lab report": "LAB_REPORT",
    "laboratory": "LAB_REPORT",
    "consultation": "CONSULTATION",
    "visit": "CONSULTATION",
    "appointment": "CONSULTATION",
    "discharge_summary": "VERIFIED_RECORD",
    "medical_report": "VERIFIED_RECORD",
}


def _parse_iso_date(raw: Optional[str]) -> Optional[datetime]:
    if not raw or not raw.strip():
        return None
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
            try:
                dt = datetime.strptime(raw.strip(), fmt)
                break
            except ValueError:
                dt = None  # type: ignore[assignment]
        if dt is None:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _map_event_type(record_type: str) -> str:
    return RECORD_TYPE_MAP.get(record_type.strip().lower(), "VERIFIED_RECORD")


class TimelineService:
    """Organises verified prescriptions, labs, and consultations chronologically."""

    def build_from_request(self, request: TimelineBuildRequest) -> TimelineResponse:
        return self.build_timeline(
            patient_id=request.patient_id,
            records=request.records,
            event_type=request.event_type,
            date_from=request.date_from,
            date_to=request.date_to,
            search=request.search,
            include_missing_dates=request.include_missing_dates,
            descending=request.descending,
        )

    def build_timeline(
        self,
        *,
        patient_id: str,
        records: list[MedicalRecordInput],
        event_type: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        search: Optional[str] = None,
        include_missing_dates: bool = True,
        descending: bool = True,
    ) -> TimelineResponse:
        verified = [r for r in records if is_record_verified(r)]
        unverified_excluded = len(records) - len(verified)

        # Deduplicate by record.id AND by (document_id, record_type, normalised_date)
        seen_record_ids: set[str] = set()
        seen_doc_keys: set[tuple[str, str, str]] = set()
        deduped: list[tuple[MedicalRecordInput, Optional[datetime]]] = []
        duplicates_removed = 0

        for record in verified:
            parsed_dt = _parse_iso_date(record.record_date)
            date_key = parsed_dt.date().isoformat() if parsed_dt else "MISSING"
            ev_type = _map_event_type(record.record_type)

            if record.id in seen_record_ids:
                duplicates_removed += 1
                continue
            if record.document_id:
                doc_key = (record.document_id, ev_type, date_key)
                if doc_key in seen_doc_keys:
                    duplicates_removed += 1
                    continue
                seen_doc_keys.add(doc_key)

            seen_record_ids.add(record.id)
            deduped.append((record, parsed_dt))

        # Parse filter boundaries
        dt_from = _parse_iso_date(date_from) if date_from else None
        dt_to = _parse_iso_date(date_to) if date_to else None
        type_filter = event_type.strip().upper() if event_type and event_type.upper() != "ALL" else None
        search_norm = search.strip().lower() if search and search.strip() else None

        dated_events: list[tuple[datetime, TimelineEventResponse]] = []
        undated_events: list[TimelineEventResponse] = []

        for record, parsed_dt in deduped:
            ev_type = _map_event_type(record.record_type)
            if type_filter and ev_type != type_filter:
                continue
            if parsed_dt is None and not include_missing_dates:
                continue
            if parsed_dt is not None:
                if dt_from and parsed_dt < dt_from:
                    continue
                if dt_to and parsed_dt > dt_to:
                    continue

            meds = extract_verified_medications(record)
            labs = extract_verified_labs(record)

            med_details = [
                {
                    "medicine_name": m.medicine_name,
                    "strength": m.strength,
                    "dosage_form": m.dosage_form,
                    "dosage": m.dosage,
                    "frequency": m.frequency,
                    "duration": m.duration,
                    "status": m.status,
                }
                for m in meds
            ]
            lab_details = [
                {
                    "test_name": lb.test_name,
                    "result": lb.result,
                    "units": lb.units,
                    "reference_range": lb.reference_range,
                }
                for lb in labs
            ]

            subtitle = record.summary or self._default_subtitle(ev_type, med_details, lab_details)
            tags = [ev_type.replace("_", " ").title(), "Verified"]
            if parsed_dt is None:
                tags.append("Date Missing")

            event = TimelineEventResponse(
                id=f"tl_{record.id}",
                type=ev_type,
                title=record.title,
                subtitle=subtitle,
                date=parsed_dt.isoformat() if parsed_dt else None,
                dateMissing=parsed_dt is None,
                provider=record.provider or record.hospital_or_clinic,
                verified=True,
                sourceRecordId=record.id,
                sourceDocumentId=record.document_id,
                sourceDocumentTitle=record.document_title or record.title,
                medicineDetails=med_details,
                labDetails=lab_details,
                tags=tags,
            )

            if search_norm:
                blob = " ".join(
                    [
                        event.title,
                        event.subtitle,
                        event.provider or "",
                        event.sourceDocumentTitle or "",
                        " ".join(m["medicine_name"] or "" for m in med_details),
                        " ".join(lb["test_name"] or "" for lb in lab_details),
                    ]
                ).lower()
                if search_norm not in blob:
                    continue

            if parsed_dt is None:
                undated_events.append(event)
            else:
                dated_events.append((parsed_dt, event))

        dated_events.sort(key=lambda pair: pair[0], reverse=descending)
        ordered = [ev for _, ev in dated_events] + undated_events

        logger.info(
            "Timeline built: patient=%s total=%d excluded_unverified=%d dedup=%d missing_date=%d",
            patient_id,
            len(ordered),
            unverified_excluded,
            duplicates_removed,
            len(undated_events),
        )

        return TimelineResponse(
            patient_id=patient_id,
            total_events=len(ordered),
            unverified_records_excluded=unverified_excluded,
            duplicates_removed=duplicates_removed,
            missing_date_count=len(undated_events),
            events=ordered,
        )

    def _default_subtitle(
        self,
        ev_type: str,
        med_details: list[dict[str, Optional[str]]],
        lab_details: list[dict[str, Optional[str]]],
    ) -> str:
        if ev_type == "PRESCRIPTION" and med_details:
            names = [m["medicine_name"] for m in med_details if m.get("medicine_name")]
            return f"{len(names)} verified medicine(s): {', '.join(names[:4])}."
        if ev_type == "LAB_REPORT" and lab_details:
            items = [
                f"{lb['test_name']} {lb['result']} {lb.get('units') or ''}".strip()
                for lb in lab_details[:3]
            ]
            return " • ".join(items)
        return "Verified medical record."
