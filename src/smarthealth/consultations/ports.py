from datetime import datetime
from typing import Protocol, Sequence
from uuid import UUID

from .domain import Consultation


class ConsultationRepository(Protocol):
    """Write-side port for the aggregate."""

    def add(self, consultation: Consultation) -> None: ...
    def get(self, consultation_id: UUID) -> Consultation | None: ...
    def save(self, consultation: Consultation) -> None: ...


class AvailabilityChecker(Protocol):
    def is_available(self, practitioner_id: UUID, starts_at: datetime) -> bool: ...


class EventPublisher(Protocol):
    def publish(self, event: object) -> None: ...


class EventConsumer(Protocol):
    def handle(self, event: object) -> None: ...


class ConsultationSummary(Protocol):
    id: UUID
    practitioner_id: UUID
    starts_at: datetime
    status: str


class ConsultationHistoryReader(Protocol):
    """Read-side port; it may query a denormalized projection."""

    def list_for_patient(self, patient_id: UUID) -> Sequence[ConsultationSummary]: ...
