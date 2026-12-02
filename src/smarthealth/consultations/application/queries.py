from dataclasses import dataclass
from datetime import datetime
from typing import Sequence
from uuid import UUID

from ..ports import ConsultationHistoryReader


@dataclass(frozen=True)
class ConsultationHistoryItem:
    id: UUID
    practitioner_id: UUID
    starts_at: datetime
    status: str


class GetConsultationHistory:
    """Read use case, independent from the write repository."""

    def __init__(self, reader: ConsultationHistoryReader):
        self._reader = reader

    def execute(self, patient_id: UUID) -> Sequence[ConsultationHistoryItem]:
        return self._reader.list_for_patient(patient_id)
