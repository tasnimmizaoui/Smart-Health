import unittest
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from smarthealth.consultations.adapters.in_memory import (
    AlwaysAvailable, InMemoryConsultationHistoryReader,
    InMemoryConsultationEventConsumer, InMemoryConsultationRepository,
    InMemoryEventPublisher,
)
from smarthealth.consultations.application.commands import (
    CancelConsultation, CancelConsultationHandler, RequestConsultation,
    RequestConsultationHandler, SlotUnavailable, UnauthorizedConsultationAction,
    ValidateConsultation, ValidateConsultationHandler,
)
from smarthealth.consultations.application.queries import GetConsultationHistory
from smarthealth.consultations.domain import (
    Consultation, ConsultationStatus, InvalidConsultation, InvalidStatusTransition,
)
from smarthealth.consultations.events import (
    ConsultationCancelled, ConsultationDecisionRecorded, ConsultationRequested,
)


class NeverAvailable:
    def is_available(self, practitioner_id, starts_at):
        return False


class ConsultationTests(unittest.TestCase):
    def setUp(self):
        self.repository = InMemoryConsultationRepository()
        self.events = InMemoryEventPublisher()
        self.reader = InMemoryConsultationHistoryReader()
        self.consumer = InMemoryConsultationEventConsumer(self.reader)
        self.events.subscribe(self.consumer)
        self.patient_id = uuid4()
        self.practitioner_id = uuid4()
        self.starts_at = datetime.now(timezone.utc) + timedelta(days=1)

    def test_request_creates_pending_consultation_and_event(self):
        handler = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = handler.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))

        self.assertEqual(consultation.status, ConsultationStatus.PENDING)
        self.assertIsNotNone(self.repository.get(consultation.id))
        self.assertEqual(len(self.events.events), 1)
        self.assertIsInstance(self.events.events[0], ConsultationRequested)

    def test_request_rejects_timezone_naive_start_without_persisting_or_publishing(self):
        handler = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        command = RequestConsultation(
            self.patient_id,
            self.practitioner_id,
            self.starts_at.replace(tzinfo=None),
        )

        with self.assertRaises(InvalidConsultation):
            handler.execute(command)

        self.assertEqual(self.repository.items, {})
        self.assertEqual(self.events.events, [])

    def test_unavailable_slot_does_not_create_consultation(self):
        handler = RequestConsultationHandler(self.repository, NeverAvailable(), self.events)
        with self.assertRaises(SlotUnavailable):
            handler.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        self.assertEqual(len(self.repository.items), 0)
        self.assertEqual(len(self.events.events), 0)

    def test_practitioner_can_confirm_pending_consultation(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        validator = ValidateConsultationHandler(self.repository, self.events)
        result = validator.execute(ValidateConsultation(consultation.id, self.practitioner_id, True))
        self.assertEqual(result.status, ConsultationStatus.CONFIRMED)
        self.assertIsInstance(self.events.events[-1], ConsultationDecisionRecorded)

    def test_assigned_practitioner_can_reject_pending_consultation(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        validator = ValidateConsultationHandler(self.repository, self.events)

        result = validator.execute(ValidateConsultation(consultation.id, self.practitioner_id, False))

        self.assertEqual(result.status, ConsultationStatus.REJECTED)
        self.assertEqual(self.events.events[-1].status, ConsultationStatus.REJECTED)

    def test_unassigned_practitioner_cannot_decide_consultation(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        validator = ValidateConsultationHandler(self.repository, self.events)
        event_count = len(self.events.events)

        with self.assertRaises(UnauthorizedConsultationAction):
            validator.execute(ValidateConsultation(consultation.id, uuid4(), True))

        self.assertEqual(consultation.status, ConsultationStatus.PENDING)
        self.assertEqual(len(self.events.events), event_count)

    def test_confirming_twice_is_forbidden(self):
        consultation = Consultation(uuid4(), self.patient_id, self.practitioner_id, self.starts_at)
        consultation.confirm()
        with self.assertRaises(InvalidStatusTransition):
            consultation.confirm()

    def test_patient_can_cancel_confirmed_consultation_and_event_is_published(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        ValidateConsultationHandler(self.repository, self.events).execute(
            ValidateConsultation(consultation.id, self.practitioner_id, True)
        )
        cancellation = CancelConsultationHandler(self.repository, self.events)

        result = cancellation.execute(CancelConsultation(consultation.id, self.patient_id))

        self.assertEqual(result.status, ConsultationStatus.CANCELLED)
        self.assertIsInstance(self.events.events[-1], ConsultationCancelled)

    def test_rejected_consultation_cannot_be_cancelled(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        ValidateConsultationHandler(self.repository, self.events).execute(
            ValidateConsultation(consultation.id, self.practitioner_id, False)
        )
        event_count = len(self.events.events)

        with self.assertRaises(InvalidStatusTransition):
            CancelConsultationHandler(self.repository, self.events).execute(
                CancelConsultation(consultation.id, self.patient_id)
            )

        self.assertEqual(len(self.events.events), event_count)

    def test_events_are_consumed_to_update_cqrs_history(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        history_query = GetConsultationHistory(self.reader)
        self.assertEqual(history_query.execute(self.patient_id)[0].status, "pending")

        ValidateConsultationHandler(self.repository, self.events).execute(
            ValidateConsultation(consultation.id, self.practitioner_id, True)
        )

        self.assertEqual(history_query.execute(self.patient_id)[0].status, "confirmed")

    def test_history_query_reads_projection_for_patient(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        history = GetConsultationHistory(self.reader).execute(self.patient_id)
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].status, "pending")

    def test_duplicate_event_is_idempotent_and_does_not_restore_stale_status(self):
        request = RequestConsultationHandler(self.repository, AlwaysAvailable(), self.events)
        consultation = request.execute(RequestConsultation(self.patient_id, self.practitioner_id, self.starts_at))
        ValidateConsultationHandler(self.repository, self.events).execute(
            ValidateConsultation(consultation.id, self.practitioner_id, True)
        )

        self.consumer.handle(self.events.events[0])
        history = GetConsultationHistory(self.reader).execute(self.patient_id)

        self.assertEqual(len(history), 1)
        self.assertEqual(history[0].status, "confirmed")


if __name__ == "__main__":
    unittest.main()
