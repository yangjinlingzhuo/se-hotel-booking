"""ESBMC model of the date-range and daily-inventory invariants."""


def date_contains(check_in: int, check_out: int, day: int) -> bool:
    return check_in <= day < check_out


def ranges_overlap(
    first_start: int,
    first_end: int,
    second_start: int,
    second_end: int,
) -> bool:
    return first_start < second_end and second_start < first_end


def verify_booking_contracts(
    first_start: int,
    first_end: int,
    second_start: int,
    second_end: int,
    day: int,
    capacity: int,
    blocked: int,
    reserved: int,
    occupied: int,
    count: int,
) -> None:
    values = (
        first_start,
        first_end,
        second_start,
        second_end,
        day,
        capacity,
        blocked,
        reserved,
        occupied,
        count,
    )
    if any(value < 0 or value > 64 for value in values):
        return
    if first_end <= first_start or second_end <= second_start:
        return
    if capacity <= 0:
        return
    if blocked + reserved + occupied > capacity:
        return

    assert date_contains(first_start, first_end, first_start)
    assert not date_contains(first_start, first_end, first_end)
    assert date_contains(first_start, first_end, day) == (
        first_start <= day and day < first_end
    )

    overlap = ranges_overlap(
        first_start,
        first_end,
        second_start,
        second_end,
    )
    reverse_overlap = ranges_overlap(
        second_start,
        second_end,
        first_start,
        first_end,
    )
    assert overlap == reverse_overlap

    available = capacity - blocked - reserved - occupied
    assert available >= 0
    assert available == capacity - (blocked + reserved + occupied)

    if count > 0 and count <= available:
        new_reserved = reserved + count
        new_used = blocked + new_reserved + occupied
        assert new_used <= capacity
        assert capacity - new_used == available - count

    if count > 0 and count <= reserved:
        new_reserved = reserved - count
        new_used = blocked + new_reserved + occupied
        assert new_used <= capacity
