"""Property-based tests (Hypothesis) of the shared deadline calendar.

Owner: Srihari. Example tests pin the pod's worked cases (AC-09, AC-10,
Model 3); these check invariants over thousands of generated instants in
the supported years, including every holiday and DST boundary they reach.
"""

from datetime import UTC, datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from app.deadline_calendar import SHARED_CALENDAR, eastern_date
from app.schemas import DeadlineState

INSTANTS = st.datetimes(
    min_value=datetime(2025, 1, 1, 6), max_value=datetime(2027, 12, 20), timezones=st.just(UTC)
)


@settings(max_examples=2000)
@given(determined_at=INSTANTS)
def test_deadline_is_the_fourth_business_day_after_the_eastern_date(
    determined_at: datetime,
) -> None:
    deadline = SHARED_CALENDAR.calculate_deadline(determined_at)
    day0 = eastern_date(determined_at)
    assert SHARED_CALENDAR.is_business_day(deadline)
    assert deadline > day0
    between = [day0 + timedelta(days=i) for i in range(1, (deadline - day0).days + 1)]
    assert sum(SHARED_CALENDAR.is_business_day(d) for d in between) == 4


@settings(max_examples=1000)
@given(a=INSTANTS, b=INSTANTS)
def test_a_later_determination_never_gives_an_earlier_deadline(a: datetime, b: datetime) -> None:
    first, second = sorted((a, b))
    assert SHARED_CALENDAR.calculate_deadline(first) <= SHARED_CALENDAR.calculate_deadline(second)


@settings(max_examples=2000)
@given(
    determined_at=INSTANTS,
    days_later=st.integers(min_value=0, max_value=30),
    hour=st.integers(0, 23),
)
def test_status_and_business_days_are_consistent(
    determined_at: datetime, days_later: int, hour: int
) -> None:
    deadline = SHARED_CALENDAR.calculate_deadline(determined_at)
    as_of = datetime.combine(deadline, datetime.min.time(), UTC) + timedelta(
        days=days_later - 3, hours=hour
    )
    # the calendar fails closed outside 2025-2027 (DATE_OUT_OF_RANGE); an OVERDUE
    # date near the end of 2027 can roll forward into 2028, so stay inside the range
    if eastern_date(as_of) >= datetime(2027, 12, 24).date():
        return
    status = SHARED_CALENDAR.describe_deadline(deadline, as_of)
    if eastern_date(as_of) <= deadline:
        assert status.status == DeadlineState.PENDING and status.business_days >= 0
    else:
        # OVERDUE is never "0 days late" (weekend/holiday counts up to the next business day)
        assert status.status == DeadlineState.OVERDUE and status.business_days >= 1
