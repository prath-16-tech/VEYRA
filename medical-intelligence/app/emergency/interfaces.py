"""
Repository and access-logging protocols for Emergency HealthPass.

Person 02 owns the shared PostgreSQL tables (`emergency_tokens`, `access_logs`)
and authentication/RBAC layer. Implement these protocols in Person 02's backend
to wire EmergencyHealthPassService to persistent storage without duplicating tables.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional, Protocol

from app.schemas.emergency import EmergencyAccessLogEvent, EmergencyTokenRecord


class EmergencyTokenRepository(Protocol):
    """Storage interface for hashed emergency token records (Person 02 implements on PostgreSQL)."""

    def save(self, record: EmergencyTokenRecord) -> EmergencyTokenRecord:
        """Persist a new hashed token record."""
        ...

    def get_by_token_hash(self, token_hash: str) -> Optional[EmergencyTokenRecord]:
        """Look up a token record by its SHA-256 hex digest."""
        ...

    def get_by_id(self, token_id: str) -> Optional[EmergencyTokenRecord]:
        """Look up a token record by its opaque token_id."""
        ...

    def revoke(
        self,
        *,
        token_id: str,
        patient_id: str,
        revoked_at: datetime,
    ) -> Optional[EmergencyTokenRecord]:
        """Mark a patient-owned token as revoked; return updated record or None if not found."""
        ...

    def list_for_patient(self, patient_id: str) -> list[EmergencyTokenRecord]:
        """Return all token records belonging to `patient_id`."""
        ...


class EmergencyAccessLogger(Protocol):
    """Audit logging interface forwarding events to Person 02's shared access log."""

    def log_access(self, event: EmergencyAccessLogEvent) -> None:
        """Record an emergency token resolution attempt without logging raw patient data or raw tokens."""
        ...


class InMemoryEmergencyTokenRepository:
    """Thread-unsafe standalone reference implementation for local demos and unit tests."""

    def __init__(self) -> None:
        self._by_id: dict[str, EmergencyTokenRecord] = {}
        self._id_by_hash: dict[str, str] = {}

    def save(self, record: EmergencyTokenRecord) -> EmergencyTokenRecord:
        self._by_id[record.token_id] = record
        self._id_by_hash[record.token_hash] = record.token_id
        return record

    def get_by_token_hash(self, token_hash: str) -> Optional[EmergencyTokenRecord]:
        token_id = self._id_by_hash.get(token_hash)
        if not token_id:
            return None
        return self._by_id.get(token_id)

    def get_by_id(self, token_id: str) -> Optional[EmergencyTokenRecord]:
        return self._by_id.get(token_id)

    def revoke(
        self,
        *,
        token_id: str,
        patient_id: str,
        revoked_at: datetime,
    ) -> Optional[EmergencyTokenRecord]:
        record = self._by_id.get(token_id)
        if record is None or record.patient_id != patient_id:
            return None
        if record.revoked_at is not None:
            return record
        updated = record.model_copy(update={"revoked_at": revoked_at})
        self._by_id[token_id] = updated
        return updated

    def list_for_patient(self, patient_id: str) -> list[EmergencyTokenRecord]:
        return [r for r in self._by_id.values() if r.patient_id == patient_id]


class InMemoryEmergencyAccessLogger:
    """Standalone access-logger reference implementation for local tests."""

    def __init__(self) -> None:
        self.events: list[EmergencyAccessLogEvent] = []

    def log_access(self, event: EmergencyAccessLogEvent) -> None:
        self.events.append(event)
