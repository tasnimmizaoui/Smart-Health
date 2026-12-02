from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from uuid import UUID


class DomainError(Exception):
    """Base class for business-rule violations."""


class InvalidStatusTransition(DomainError):
    """Raised when a consultation changes to a forbidden state."""


class InvalidConsultation(DomainError):
    """Raised when a consultation is created with invalid data."""


class ConsultationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


@dataclass
class Consultation:
    id: UUID
    patient_id: UUID
    practitioner_id: UUID
    starts_at: datetime
    status: ConsultationStatus = ConsultationStatus.PENDING

    def __post_init__(self) -> None:
        if self.starts_at.tzinfo is None or self.starts_at.utcoffset() is None:
            raise InvalidConsultation("starts_at must be timezone-aware")

    def confirm(self) -> None:
        self._require_pending()
        self.status = ConsultationStatus.CONFIRMED

    def reject(self) -> None:
        self._require_pending()
        self.status = ConsultationStatus.REJECTED

    def cancel(self) -> None:
        if self.status not in {ConsultationStatus.PENDING, ConsultationStatus.CONFIRMED}:
            raise InvalidStatusTransition(f"Cannot cancel a {self.status.value} consultation")
        self.status = ConsultationStatus.CANCELLED

    def _require_pending(self) -> None:
        if self.status is not ConsultationStatus.PENDING:
            raise InvalidStatusTransition(
                f"Expected pending consultation, got {self.status.value}"
            )
