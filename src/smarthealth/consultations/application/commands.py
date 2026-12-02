from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID, uuid4

from ..domain import Consultation, DomainError
from ..events import (
    ConsultationCancelled,
    ConsultationDecisionRecorded,
    ConsultationRequested,
)
from ..ports import AvailabilityChecker, ConsultationRepository, EventPublisher


class SlotUnavailable(DomainError):
    pass


class ConsultationNotFound(DomainError):
    pass


class UnauthorizedConsultationAction(DomainError):
    pass


@dataclass(frozen=True)
class RequestConsultation:
    patient_id: UUID
    practitioner_id: UUID
    starts_at: datetime


class RequestConsultationHandler:
    def __init__(self, repository: ConsultationRepository, availability: AvailabilityChecker, events: EventPublisher):
        self._repository = repository
        self._availability = availability
        self._events = events

    def execute(self, command: RequestConsultation) -> Consultation:
        if not self._availability.is_available(command.practitioner_id, command.starts_at):
            raise SlotUnavailable("The selected time slot is not available")

        consultation = Consultation(
            id=uuid4(),
            patient_id=command.patient_id,
            practitioner_id=command.practitioner_id,
            starts_at=command.starts_at,
        )
        self._repository.add(consultation)
        self._events.publish(
            ConsultationRequested(
                consultation_id=consultation.id,
                patient_id=consultation.patient_id,
                practitioner_id=consultation.practitioner_id,
                starts_at=consultation.starts_at,
                occurred_at=datetime.now(timezone.utc),
            )
        )
        return consultation


@dataclass(frozen=True)
class ValidateConsultation:
    consultation_id: UUID
    practitioner_id: UUID
    accepted: bool


class ValidateConsultationHandler:
    def __init__(self, repository: ConsultationRepository, events: EventPublisher):
        self._repository = repository
        self._events = events

    def execute(self, command: ValidateConsultation) -> Consultation:
        consultation = self._repository.get(command.consultation_id)
        if consultation is None:
            raise ConsultationNotFound("Consultation not found")
        if consultation.practitioner_id != command.practitioner_id:
            raise UnauthorizedConsultationAction(
                "Practitioner is not assigned to this consultation"
            )

        if command.accepted:
            consultation.confirm()
        else:
            consultation.reject()

        self._repository.save(consultation)
        self._events.publish(
            ConsultationDecisionRecorded(
                consultation_id=consultation.id,
                patient_id=consultation.patient_id,
                practitioner_id=command.practitioner_id,
                status=consultation.status,
                occurred_at=datetime.now(timezone.utc),
            )
        )
        return consultation


@dataclass(frozen=True)
class CancelConsultation:
    consultation_id: UUID
    actor_id: UUID


class CancelConsultationHandler:
    def __init__(self, repository: ConsultationRepository, events: EventPublisher):
        self._repository = repository
        self._events = events

    def execute(self, command: CancelConsultation) -> Consultation:
        consultation = self._repository.get(command.consultation_id)
        if consultation is None:
            raise ConsultationNotFound("Consultation not found")
        if command.actor_id not in {
            consultation.patient_id,
            consultation.practitioner_id,
        }:
            raise UnauthorizedConsultationAction(
                "Only the patient or assigned practitioner can cancel this consultation"
            )

        consultation.cancel()
        self._repository.save(consultation)
        self._events.publish(
            ConsultationCancelled(
                consultation_id=consultation.id,
                patient_id=consultation.patient_id,
                practitioner_id=consultation.practitioner_id,
                occurred_at=datetime.now(timezone.utc),
            )
        )
        return consultation
