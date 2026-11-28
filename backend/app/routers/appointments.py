import datetime as dt
from typing import Optional

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..auth import CurrentUser, get_current_user, require_role
from ..config import get_now
from ..database import get_session
from ..errors import RuleRefused
from ..models import Appointment, Doctor, Patient
from ..rules import (check_access, check_booking, check_cancel, check_complete,
                     end_time_for, refuse)
from ..schemas import AppointmentOut, BookingRequest

router = APIRouter(prefix='/appointments', tags=['appointments'])


def to_out(db: Session, a: Appointment) -> AppointmentOut:
    patient = db.get(Patient, a.patient_id)
    doctor = db.get(Doctor, a.doctor_id)
    return AppointmentOut(
        id=a.id, patient_id=a.patient_id, patient_name=patient.name,
        doctor_id=a.doctor_id, doctor_name=doctor.name, speciality=a.speciality,
        visit_type=a.visit_type, date=a.date, start_time=a.start_time,
        end_time=a.end_time, status=a.status,
    )


@router.post('', response_model=AppointmentOut)
def book(body: BookingRequest,
         user: CurrentUser = Depends(require_role('patient', 'staff')),
         db: Session = Depends(get_session)):
    if user.role == 'patient':
        patient_id = user.patient_id   # identity comes from the login, never from the request
    else:
        if not body.patient_id:
            raise RuleRefused(refuse('PATIENT_REQUIRED', 'Please say which patient this booking is for.'))
        if db.get(Patient, body.patient_id) is None:
            raise RuleRefused(refuse('NOT_FOUND', 'Patient not found.'))
        patient_id = body.patient_id

    result = check_booking(db, patient_id=patient_id, doctor_id=body.doctor_id,
                           speciality=body.speciality, visit_type=body.visit_type,
                           date=body.date, start_time=body.start_time, now=get_now())
    if not result.ok:
        raise RuleRefused(result)

    appt = Appointment(
        patient_id=patient_id, doctor_id=body.doctor_id, speciality=body.speciality,
        visit_type=body.visit_type, date=body.date, start_time=body.start_time,
        end_time=end_time_for(body.start_time, body.visit_type),
    )
    db.add(appt)
    db.commit()
    db.refresh(appt)
    return to_out(db, appt)


@router.get('', response_model=list[AppointmentOut])
def list_appointments(date: Optional[dt.date] = None,
                      doctor_id: Optional[str] = None,
                      status: Optional[str] = None,
                      user: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_session)):
    query = select(Appointment)
    if user.role == 'patient':          # patients only ever see their own
        query = query.where(Appointment.patient_id == user.patient_id)
    elif user.role == 'doctor':         # doctors only see their own schedule
        query = query.where(Appointment.doctor_id == user.doctor_id)
    elif doctor_id:                     # Staff can filter by doctor
        query = query.where(Appointment.doctor_id == doctor_id)
    if date:
        query = query.where(Appointment.date == date)
    if status:
        query = query.where(Appointment.status == status)
    query = query.order_by(Appointment.date, Appointment.start_time)
    return [to_out(db, a) for a in db.exec(query).all()]


@router.get('/{appointment_id}', response_model=AppointmentOut)
def get_appointment(appointment_id: int,
                    user: CurrentUser = Depends(get_current_user),
                    db: Session = Depends(get_session)):
    appt = db.get(Appointment, appointment_id)
    result = check_access(appt, actor_role=user.role,
                          actor_patient_id=user.patient_id, actor_doctor_id=user.doctor_id)
    if not result.ok:
        raise RuleRefused(result)
    return to_out(db, appt)


@router.post('/{appointment_id}/cancel', response_model=AppointmentOut)
def cancel(appointment_id: int,
           user: CurrentUser = Depends(require_role('patient', 'staff')),
           db: Session = Depends(get_session)):
    appt = db.get(Appointment, appointment_id)
    result = check_cancel(appt, actor_role=user.role,
                          actor_patient_id=user.patient_id, now=get_now())
    if not result.ok:
        raise RuleRefused(result)
    appt.status = 'cancelled'
    db.add(appt)
    db.commit()
    db.refresh(appt)
    return to_out(db, appt)


@router.post('/{appointment_id}/complete', response_model=AppointmentOut)
def complete(appointment_id: int,
             user: CurrentUser = Depends(require_role('doctor')),
             db: Session = Depends(get_session)):
    appt = db.get(Appointment, appointment_id)
    result = check_complete(appt, actor_doctor_id=user.doctor_id)
    if not result.ok:
        raise RuleRefused(result)
    appt.status = 'completed'
    db.add(appt)
    db.commit()
    db.refresh(appt)
    return to_out(db, appt)