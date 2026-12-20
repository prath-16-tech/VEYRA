"""Shared enums, provenance models, and medical safety constants."""

from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field

MEDICAL_DISCLAIMER_EN = (
    "This output is generated strictly from verified medical records and curated prototype "
    "reference datasets for informational clarity only. It is NOT a medical diagnosis, "
    "prescription, or substitute for clinical judgement. Always consult a qualified doctor "
    "or pharmacist before starting, stopping, or changing any medication."
)

MEDICAL_DISCLAIMER_HI = (
    "यह जानकारी केवल सत्यापित मेडिकल रिकॉर्ड और संदर्भ डेटासेट के आधार पर सूचनात्मक स्पष्टता "
    "के लिए तैयार की गई है। यह चिकित्सा निदान या दवा का पर्चा नहीं है। किसी भी दवा को शुरू करने, "
    "बंद करने या बदलने से पहले हमेशा योग्य चिकित्सक या फार्मासिस्ट से परामर्श लें।"
)

PROTOTYPE_SCOPE_NOTE = (
    "Prototype reference scope: 36 medicines, 32 active ingredients, 15 documented drug interactions, "
    "7 allergy class mappings. Absence of a reference entry means UNKNOWN, not safe."
)


class LifecycleStatus(str, Enum):
    """Document lifecycle aligned with VEYRA safety rules."""

    UPLOADED = "uploaded"
    PROCESSING = "processing"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    REJECTED = "rejected"


class VerificationStatus(str, Enum):
    """Verification state for extracted medicines, OCR candidates, and records."""

    PENDING = "pending"
    PENDING_REVIEW = "pending_review"
    CONFIRMED = "confirmed"
    EDITED = "edited"
    VERIFIED = "verified"
    REJECTED = "rejected"
    UNCERTAIN = "uncertain"


class MatchStatus(str, Enum):
    """Classification of fuzzy medicine matching results."""

    EXACT = "exact_match"
    STRONG_CANDIDATE = "strong_candidate"
    AMBIGUOUS = "ambiguous"
    UNMATCHED = "unmatched"


class SeverityLevel(str, Enum):
    """Supported safety finding severities."""

    HIGH = "HIGH"
    MODERATE = "MODERATE"
    INFO = "INFO"
    UNKNOWN = "UNKNOWN"


class InteractionCheckStatus(str, Enum):
    """Distinguishes documented matches from absent reference coverage."""

    MATCHED_REFERENCE = "matched_reference"
    UNKNOWN = "unknown"


class SourceReference(BaseModel):
    """Provenance metadata attached to every catalogue item and safety flag."""

    source_id: str
    source_name: str
    version: Optional[str] = None
    retrieval_date: Optional[str] = None
    licence_status: Optional[str] = None
    reference_citation: Optional[str] = None
    url: Optional[str] = None
    scope: str = Field(default="prototype_curated")


class RecordReference(BaseModel):
    """Link back to the originating patient-verified record or document."""

    record_id: str
    document_id: Optional[str] = None
    document_title: Optional[str] = None
    record_type: Optional[str] = None
    record_date: Optional[str] = None
    verification_status: str = "verified"
