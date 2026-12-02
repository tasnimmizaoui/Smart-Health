from datetime import datetime, timedelta, timezone
from uuid import uuid4

from .adapters.in_memory import (
    AlwaysAvailable, InMemoryConsultationHistoryReader,
    InMemoryConsultationEventConsumer, InMemoryConsultationRepository,
    InMemoryEventPublisher,
)
from .application.commands import RequestConsultation, RequestConsultationHandler, ValidateConsultation, ValidateConsultationHandler
from .application.queries import GetConsultationHistory


def main() -> None:
    repository = InMemoryConsultationRepository()
    events = InMemoryEventPublisher()
    reader = InMemoryConsultationHistoryReader()
    events.subscribe(InMemoryConsultationEventConsumer(reader))
    patient_id, practitioner_id = uuid4(), uuid4()

    request = RequestConsultationHandler(repository, AlwaysAvailable(), events)
    consultation = request.execute(
        RequestConsultation(patient_id, practitioner_id, datetime.now(timezone.utc) + timedelta(days=1))
    )
    ValidateConsultationHandler(repository, events).execute(
        ValidateConsultation(consultation.id, practitioner_id, accepted=True)
    )

    history = GetConsultationHistory(reader)
    items = history.execute(patient_id)
    print(f"Consultations in patient history: {len(items)}")
    print(f"Latest consultation status: {items[0].status}")
    print(f"Events emitted: {len(events.events)}")


if __name__ == "__main__":
    main()
