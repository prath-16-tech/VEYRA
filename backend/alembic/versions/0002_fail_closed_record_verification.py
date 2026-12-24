"""Fail closed for medical record verification.

Revision ID: 0002_fail_closed_records
Revises: 0001_initial_schema
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_fail_closed_records"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Preserve existing explicit verification values; only change the default
    # applied to future inserts that omit this safety-critical field.
    op.alter_column(
        "medical_records",
        "is_patient_verified",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.text("false"),
    )
    op.add_column("patient_profiles", sa.Column("allergies", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.add_column("patient_profiles", sa.Column("chronic_conditions", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.add_column("medical_documents", sa.Column("content_sha256", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_document_patient_content", "medical_documents", ["patient_id", "content_sha256"])
    op.create_table(
        "emergency_access_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("patient_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("patient_profiles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("approved_fields", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_emergency_access_tokens_patient_id", "emergency_access_tokens", ["patient_id"])
    op.create_index("ix_emergency_access_tokens_token_hash", "emergency_access_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_table("emergency_access_tokens")
    op.drop_constraint("uq_document_patient_content", "medical_documents", type_="unique")
    op.drop_column("medical_documents", "content_sha256")
    op.drop_column("patient_profiles", "chronic_conditions")
    op.drop_column("patient_profiles", "allergies")
    op.alter_column(
        "medical_records",
        "is_patient_verified",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.text("true"),
    )
