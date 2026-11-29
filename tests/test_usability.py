"""REQ-024 evaluation harness tests with synthetic records."""

from booking.application.usability import (
    UsabilityTrial,
    evaluate_usability,
)


def trial(number: int, **overrides) -> UsabilityTrial:
    values = {
        "participant_id": f"P{number}",
        "elapsed_seconds": 120,
        "completed": True,
        "understood_status": True,
        "received_guidance": False,
    }
    values.update(overrides)
    return UsabilityTrial(**values)


def test_four_of_five_without_guidance_meets_requirement() -> None:
    result = evaluate_usability(
        (
            trial(1),
            trial(2),
            trial(3),
            trial(4),
            trial(5, elapsed_seconds=181),
        )
    )
    assert result.meets_requirement
    assert result.qualified == 4


def test_three_of_five_does_not_meet_requirement() -> None:
    result = evaluate_usability(
        (
            trial(1),
            trial(2),
            trial(3),
            trial(4, understood_status=False),
            trial(5, received_guidance=True),
        )
    )
    assert not result.meets_requirement
    assert result.qualified == 3


def test_guidance_invalidates_a_run() -> None:
    result = evaluate_usability(
        (
            trial(1),
            trial(2),
            trial(3),
            trial(4, received_guidance=True),
            trial(5, received_guidance=True),
        )
    )
    assert not result.meets_requirement
    assert result.qualified == 3
