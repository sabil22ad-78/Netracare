import datetime as dt
from typing import Literal, Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session

from ..auth import CurrentUser, require_role
from ..config import get_now
from ..database import get_session
from ..rules import check_patient_rules
from ..slots import free_slots

router = APIRouter(prefix='/slots', tags=['slots'])


@router.get('')
def get_slots(doctor_id: str, speciality: str, date: dt.date,
              visit_type: Literal['new', 'follow_up'] = 'new',
              patient_id: Optional[str] = None,   # Staff only; patients always use their own id
              user: CurrentUser = Depends(require_role('patient', 'staff')),
              db: Session = Depends(get_session)):
    pid = user.patient_id if user.role == 'patient' else patient_id
    if pid:
        blocked = check_patient_rules(db, patient_id=pid, doctor_id=doctor_id,
                                      speciality=speciality, visit_type=visit_type)
        if not blocked.ok:
            return {'slots': [], 'reason': {'code': blocked.code, 'message': blocked.message}}

    slots, reason = free_slots(db, doctor_id=doctor_id, speciality=speciality,
                               visit_type=visit_type, date=date, now=get_now())
    return {
        'slots': slots,
        'reason': {'code': reason.code, 'message': reason.message} if reason else None,
    }