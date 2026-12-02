from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from .domain import ConsultationStatus


@dataclass(frozen=True)
class ConsultationRequested:
    consultation_id: UUID
    patient_id: UUID
    practitioner_id: UUID
    starts_at: datetime
    occurred_at: datetime
    event_id: UUID = field(default_factory=uuid4)


@dataclass(frozen=True)
class ConsultationDecisionRecorded:
    consultation_id: UUID
    patient_id: UUID
    practitioner_id: UUID
    status: ConsultationStatus
    occurred_at: datetime
    event_id: UUID = field(default_factory=uuid4)


@dataclass(frozen=True)
class ConsultationCancelled:
    consultation_id: UUID
    patient_id: UUID
    practitioner_id: UUID
    occurred_at: datetime
    event_id: UUID = field(default_factory=uuid4)
