import datetime as dt
from typing import Optional

from sqlmodel import Session

from .rules import SESSIONS, RuleResult, check_slot

STEP = dt.timedelta(minutes=10)


def free_slots(db: Session, *, doctor_id: str, speciality: str, visit_type: str,
               date: dt.date, now: dt.datetime) -> tuple[list[str], Optional[RuleResult]]:
    slots: list[str] = []
    first_refusal: Optional[RuleResult] = None
    for opens, closes in SESSIONS.values():
        t = dt.datetime.combine(date, opens)
        stop = dt.datetime.combine(date, closes)
        while t < stop:
            result = check_slot(db, doctor_id=doctor_id, speciality=speciality,
                                visit_type=visit_type, date=date,
                                start_time=t.time(), now=now)
            if result.ok:
                slots.append(t.strftime('%H:%M'))
            elif first_refusal is None:
                first_refusal = result
            t += STEP
    # if there are no slots, first_refusal explains why
    return slots, (None if slots else first_refusal)