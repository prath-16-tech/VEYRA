"""SQLAlchemy 2.0 ORM models strictly scoped to Person 04 (no duplication of Person 02 tables)."""

import uuid
from typing import Any, Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utc_now


class DataSourceRecord(Base, TimestampMixin):
    """Documented reference dataset source and licence metadata."""

    __tablename__ = "mi_data_sources"

    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    publisher: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    retrieval_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    licence_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    limitations: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class IngredientRecord(Base, TimestampMixin):
    """Canonical active ingredient registry table."""

    __tablename__ = "mi_ingredients"

    ingredient_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    international_synonyms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    atc_code: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    pharmacological_class: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    drug_classes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("mi_data_sources.source_id", ondelete="RESTRICT"), nullable=False
    )


class MedicineRecord(Base, TimestampMixin):
    """Structured reference medicine catalogue table."""

    __tablename__ = "mi_medicines"

    medicine_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    generic_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    brand_names: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    active_ingredients: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    strength: Mapped[str] = mapped_column(String(128), nullable=False)
    dosage_form: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    route: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    manufacturer: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_combination: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("mi_data_sources.source_id", ondelete="RESTRICT"), nullable=False
    )
    source_version: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False, default="verified_reference")


class DrugInteractionRecord(Base, TimestampMixin):
    """Reference-backed pairwise drug interaction table."""

    __tablename__ = "mi_drug_interactions"

    interaction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    ingredient_a_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("mi_ingredients.ingredient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    ingredient_b_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("mi_ingredients.ingredient_id", ondelete="CASCADE"), nullable=False, index=True
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    mechanism: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("mi_data_sources.source_id", ondelete="RESTRICT"), nullable=False
    )
    reference_citation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class SafetyAlertRecord(Base, TimestampMixin):
    """
    Persisted evidence-backed safety alert linked logically to Person 02's
    `patient_profiles.id` (stored as string UUID to remain decoupled during standalone runs).
    """

    __tablename__ = "mi_safety_alerts"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: str(uuid.uuid4()))
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    alert_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    involved_medicines: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_source: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    record_references: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    review_status: Mapped[str] = mapped_column(String(64), nullable=False, default="Pending Review")
    detected_at: Mapped[Any] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
