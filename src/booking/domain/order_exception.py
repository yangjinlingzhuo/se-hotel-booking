"""Manual contact and resolution record for an unfulfillable order."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from booking.domain.enums import ExceptionResolution
from booking.domain.values import require_text, utc_now


@dataclass(frozen=True, slots=True)
class OrderException:
    exception_id: str
    order_id: str
    hotel_id: str
    handled_by: str
    reason: str
    contact_note: str
    resolution: ExceptionResolution
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        require_text(self.exception_id, "exception_id")
        require_text(self.order_id, "order_id")
        require_text(self.hotel_id, "hotel_id")
        require_text(self.handled_by, "handled_by")
        require_text(self.reason, "reason")
        require_text(self.contact_note, "contact_note")
        object.__setattr__(
            self,
            "resolution",
            ExceptionResolution(self.resolution),
        )
