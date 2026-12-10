"""ESBMC abstraction of booking_total in the injected Python source."""


class BookingAmount:
    def __init__(self, amount: int) -> None:
        self.amount = amount


def booking_total(has_booking: bool, amount: int) -> int:
    booking = None
    if has_booking:
        booking = BookingAmount(amount)
    return booking.amount
