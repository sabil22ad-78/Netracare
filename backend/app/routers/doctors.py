from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..auth import CurrentUser, get_current_user
from ..database import get_session
from ..models import Doctor, DoctorSpeciality, WeeklySchedule
from ..schemas import DoctorOut, ScheduleRow

router = APIRouter(tags=['doctors'])


@router.get('/doctors', response_model=list[DoctorOut])
def list_doctors(user: CurrentUser = Depends(get_current_user),
                 db: Session = Depends(get_session)):
    result = []
    for d in db.exec(select(Doctor).order_by(Doctor.id)).all():
        specialities = db.exec(
            select(DoctorSpeciality.speciality).where(DoctorSpeciality.doctor_id == d.id)
        ).all()
        schedule = db.exec(
            select(WeeklySchedule).where(WeeklySchedule.doctor_id == d.id)
            .order_by(WeeklySchedule.id)
        ).all()
        result.append(DoctorOut(
            id=d.id, name=d.name, specialities=list(specialities),
            schedule=[ScheduleRow(day=s.day, session=s.session, status=s.status) for s in schedule],
        ))
    return result