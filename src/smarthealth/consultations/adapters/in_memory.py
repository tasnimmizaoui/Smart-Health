from datetime import datetime
from uuid import UUID

from ..application.queries import ConsultationHistoryItem
from ..domain import Consultation, ConsultationStatus
from ..events import (
    ConsultationCancelled,
    ConsultationDecisionRecorded,
    ConsultationRequested,
)
from ..ports import EventConsumer


class InMemoryConsultationRepository:
    """Write-side adapter used by tests and the local demonstration."""

    def __init__(self) -> None:
        self.items: dict[UUID, Consultation] = {}

    def add(self, consultation: Consultation) -> None:
        self.items[consultation.id] = consultation

    def get(self, consultation_id: UUID) -> Consultation | None:
        return self.items.get(consultation_id)

    def save(self, consultation: Consultation) -> None:
        self.items[consultation.id] = consultation


class AlwaysAvailable:
    def is_available(self, practitioner_id: UUID, starts_at: datetime) -> bool:
        return True


class InMemoryEventPublisher:
    def __init__(self) -> None:
        self.events: list[object] = []
        self._consumers: list[EventConsumer] = []

    def subscribe(self, consumer: EventConsumer) -> None:
        self._consumers.append(consumer)

    def publish(self, event: object) -> None:
        self.events.append(event)
        for consumer in self._consumers:
            consumer.handle(event)


class InMemoryConsultationEventConsumer:
    def __init__(self, projection: "InMemoryConsultationHistoryReader") -> None:
        self._projection = projection

    def handle(self, event: object) -> None:
        self._projection.apply(event)


class InMemoryConsultationHistoryReader:
    """Independent denormalized read projection for the CQRS demonstration."""

    def __init__(self) -> None:
        self._rows: dict[UUID, tuple[UUID, ConsultationHistoryItem]] = {}
        self._processed_event_ids: set[UUID] = set()

    def apply(self, event: object) -> None:
        event_id = getattr(event, "event_id", None)
        if not isinstance(event_id, UUID):
            raise TypeError("Consultation events must have an event_id")
        if event_id in self._processed_event_ids:
            return

        if isinstance(event, ConsultationRequested):
            self._rows[event.consultation_id] = (
                event.patient_id,
                ConsultationHistoryItem(
                    id=event.consultation_id,
                    practitioner_id=event.practitioner_id,
                    starts_at=event.starts_at,
                    status=ConsultationStatus.PENDING.value,
                ),
            )
        elif isinstance(event, (ConsultationDecisionRecorded, ConsultationCancelled)):
            row = self._rows.get(event.consultation_id)
            if row is None:
                raise ValueError("A consultation request must be projected before its updates")
            status = (
                event.status.value
                if isinstance(event, ConsultationDecisionRecorded)
                else ConsultationStatus.CANCELLED.value
            )
            self._rows[event.consultation_id] = (
                row[0],
                ConsultationHistoryItem(
                    id=row[1].id,
                    practitioner_id=row[1].practitioner_id,
                    starts_at=row[1].starts_at,
                    status=status,
                ),
            )
        else:
            raise TypeError(f"Unsupported consultation event: {type(event).__name__}")

        self._processed_event_ids.add(event_id)

    def list_for_patient(self, patient_id: UUID) -> list[ConsultationHistoryItem]:
        return [item for owner_id, item in self._rows.values() if owner_id == patient_id]
