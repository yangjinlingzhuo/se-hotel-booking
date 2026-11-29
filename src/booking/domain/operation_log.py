"""Append-only audit record."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from booking.domain.enums import (
    OperationAction,
    OperationResult,
    TargetType,
)
from booking.domain.privacy import redact_phone_numbers
from booking.domain.values import require_text, utc_now


@dataclass(frozen=True, slots=True)
class OperationLog:
    """A fact about a significant business operation."""

    operation_id: str
    actor_user_id: str
    hotel_id: str | None
    action: OperationAction
    target_type: TargetType
    target_id: str
    result: OperationResult
    before_status: str | None = None
    after_status: str | None = None
    reason: str = ""
    request_id: str | None = None
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        require_text(self.operation_id, "operation_id")
        require_text(self.actor_user_id, "actor_user_id")
        require_text(self.target_id, "target_id")
        object.__setattr__(self, "action", OperationAction(self.action))
        object.__setattr__(
            self,
            "target_type",
            TargetType(self.target_type),
        )
        object.__setattr__(
            self,
            "result",
            OperationResult(self.result),
        )
        object.__setattr__(
            self,
            "reason",
            redact_phone_numbers(self.reason),
        )
