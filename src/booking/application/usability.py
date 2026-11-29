"""Evaluate first-time-user acceptance records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UsabilityTrial:
    participant_id: str
    elapsed_seconds: float
    completed: bool
    understood_status: bool
    received_guidance: bool


@dataclass(frozen=True, slots=True)
class UsabilityEvaluation:
    participants: int
    qualified: int
    required: int
    meets_requirement: bool
    reasons: tuple[str, ...]


def evaluate_usability(
    trials: tuple[UsabilityTrial, ...],
) -> UsabilityEvaluation:
    if len(trials) != 5:
        return UsabilityEvaluation(
            participants=len(trials),
            qualified=0,
            required=4,
            meets_requirement=False,
            reasons=("exactly five participants are required",),
        )

    qualified_trials = [
        trial
        for trial in trials
        if (
            0 < trial.elapsed_seconds <= 180
            and trial.completed
            and trial.understood_status
            and not trial.received_guidance
        )
    ]
    reasons = tuple(
        f"{trial.participant_id}: "
        + ", ".join(
            reason
            for reason, failed in (
                (
                    "exceeded three minutes",
                    trial.elapsed_seconds <= 0 or trial.elapsed_seconds > 180,
                ),
                ("task not completed", not trial.completed),
                ("order status not understood", not trial.understood_status),
                ("received guidance", trial.received_guidance),
            )
            if failed
        )
        for trial in trials
        if trial not in qualified_trials
    )
    return UsabilityEvaluation(
        participants=len(trials),
        qualified=len(qualified_trials),
        required=4,
        meets_requirement=len(qualified_trials) >= 4,
        reasons=reasons,
    )
