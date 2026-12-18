"""Calendar dates shared by consultation and eBook periods."""

from calendar import monthrange
from datetime import date


def add_months_exact(base_date: date, months: int) -> date:
    """Advance by calendar months, clamping the day at the destination month end."""
    year_offset, month_index = divmod(base_date.month - 1 + months, 12)
    year, month = base_date.year + year_offset, month_index + 1
    return date(year, month, min(base_date.day, monthrange(year, month)[1]))
