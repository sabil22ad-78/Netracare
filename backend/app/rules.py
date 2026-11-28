import datetime as dt
from dataclasses import dataclass
from typing import Optional

from sqlmodel import Session, select

from .config import CLINIC_TZ
from .models import Appointment, Doctor, DoctorSpeciality, Holiday, WeeklySchedule

DURATION = {'new': 20, 'follow_up': 10}  # minutes
SESSIONS = {
    'AM': (dt.time(9, 0), dt.time(13, 0)),
    'PM': (dt.time(14, 0), dt.time(18, 0)),
}
SHORT_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
FULL_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
BOOKING_WINDOW_DAYS = 30
CANCEL_CUTOFF = dt.timedelta(hours=2)


@dataclass
class RuleResult:
    ok: bool
    code: Optional[str] = None
    message: str = ''


OK = RuleResult(ok=True)


def refuse(code: str, message: str) -> RuleResult:
    return RuleResult(ok=False, code=code, message=message)


# ---------- small helpers ----------

def end_time_for(start: dt.time, visit_type: str) -> dt.time:
    start_dt = dt.datetime.combine(dt.date.min, start)
    return (start_dt + dt.timedelta(minutes=DURATION[visit_type])).time()


def session_for(start: dt.time) -> Optional[str]:
    for name, (opens, closes) in SESSIONS.items():
        if opens <= start < closes:
            return name
    return None


# ---------- slot rules (do not depend on who the patient is) ----------

def check_slot(db: Session, *, doctor_id: str, speciality: str, visit_type: str,
               date: dt.date, start_time: dt.time, now: dt.datetime) -> RuleResult:
    doctor = db.get(Doctor, doctor_id)
    if doctor is None:
        return refuse('NOT_FOUND', 'That doctor does not exist.')

    if start_time.minute % 10 != 0 or start_time.second != 0:
        return refuse('INVALID_START_TIME',
                      'Appointments start on 10-minute marks, such as 10:00 or 10:10.')

    slot_start = dt.datetime.combine(date, start_time, tzinfo=CLINIC_TZ)
    if slot_start < now:
        return refuse('IN_PAST', 'That time has already passed.')
    if date > now.date() + dt.timedelta(days=BOOKING_WINDOW_DAYS):
        return refuse('BEYOND_30_DAYS', 'Bookings open only 30 days ahead.')

    if date.weekday() == 6:
        return refuse('CLINIC_CLOSED', 'The clinic is closed on Sundays.')
    holiday = db.get(Holiday, date)
    if holiday is not None:
        return refuse('HOLIDAY', f'The clinic is closed on {date:%d %b %Y} ({holiday.name}).')

    session_name = session_for(start_time)
    if session_name is None:
        return refuse('OUTSIDE_SESSION',
                      'The clinic is open 9 AM to 1 PM and 2 PM to 6 PM. Lunch is 1 to 2 PM.')

    weekday = FULL_DAYS[date.weekday()]
    part_of_day = 'mornings' if session_name == 'AM' else 'afternoons'
    row = db.exec(
        select(WeeklySchedule).where(
            WeeklySchedule.doctor_id == doctor_id,
            WeeklySchedule.day == SHORT_DAYS[date.weekday()],
            WeeklySchedule.session == session_name,
        )
    ).first()
    status = row.status if row else 'OFF'
    if status == 'OFF':
        return refuse('DOCTOR_OFF', f'{doctor.name} is not at the clinic on {weekday} {part_of_day}.')
    if status == 'SURGERY':
        return refuse('SURGERY_SESSION',
                      f'{doctor.name} is in surgery on {weekday} {part_of_day}, so no appointments can be booked then.')

    end_time = end_time_for(start_time, visit_type)
    session_end = SESSIONS[session_name][1]
    if end_time > session_end:
        return refuse('ENDS_AFTER_SESSION',
                      f'A {DURATION[visit_type]}-minute visit at {start_time:%H:%M} would end at '
                      f'{end_time:%H:%M}, after the session closes at {session_end:%H:%M}.')

    covers = db.exec(
        select(DoctorSpeciality).where(
            DoctorSpeciality.doctor_id == doctor_id,
            DoctorSpeciality.speciality == speciality,
        )
    ).first()
    if covers is None:
        return refuse('SPECIALITY_MISMATCH', f'{doctor.name} does not cover {speciality}.')

    # Cancelled appointments free their slot; booked and completed ones keep it.
    taken = db.exec(
        select(Appointment).where(
            Appointment.doctor_id == doctor_id,
            Appointment.date == date,
            Appointment.status != 'cancelled',
        )
    ).all()
    for other in taken:
        if start_time < other.end_time and other.start_time < end_time:
            return refuse('DOUBLE_BOOKED', 'That slot is already taken. Please pick another time.')

    return OK


# ---------- patient rules (depend on the patient's history) ----------

def check_patient_rules(db: Session, *, patient_id: str, doctor_id: str,
                        speciality: str, visit_type: str) -> RuleResult:
    active = db.exec(
        select(Appointment).where(
            Appointment.patient_id == patient_id,
            Appointment.speciality == speciality,
            Appointment.status == 'booked',
        )
    ).first()
    if active is not None:
        return refuse('ACTIVE_BOOKING_EXISTS',
                      f'There is already an active {speciality} appointment for this patient.')

    if visit_type == 'follow_up':
        last = db.exec(
            select(Appointment)
            .where(
                Appointment.patient_id == patient_id,
                Appointment.speciality == speciality,
                Appointment.status == 'completed',
            )
            .order_by(Appointment.date.desc(), Appointment.start_time.desc())
        ).first()
        if last is None:
            return refuse('NO_PREVIOUS_VISIT',
                          f'A {speciality} follow-up needs a completed {speciality} visit first.')
        if last.doctor_id != doctor_id:
            seen_by = db.get(Doctor, last.doctor_id)
            return refuse('FOLLOW_UP_DIFFERENT_DOCTOR',
                          f'A follow-up must be with {seen_by.name}, who saw this patient last.')
    return OK


def check_booking(db: Session, *, patient_id: str, doctor_id: str, speciality: str,
                  visit_type: str, date: dt.date, start_time: dt.time,
                  now: dt.datetime) -> RuleResult:
    result = check_slot(db, doctor_id=doctor_id, speciality=speciality,
                        visit_type=visit_type, date=date, start_time=start_time, now=now)
    if not result.ok:
        return result
    return check_patient_rules(db, patient_id=patient_id, doctor_id=doctor_id,
                               speciality=speciality, visit_type=visit_type)


# ---------- access, cancel and complete ----------

def check_access(appointment: Optional[Appointment], *, actor_role: str,
                 actor_patient_id: Optional[str] = None,
                 actor_doctor_id: Optional[str] = None) -> RuleResult:
    if appointment is None:
        return refuse('NOT_FOUND', 'Appointment not found.')
    if actor_role == 'patient' and appointment.patient_id != actor_patient_id:
        return refuse('NOT_YOUR_APPOINTMENT', 'You can only access your own appointments.')
    if actor_role == 'doctor' and appointment.doctor_id != actor_doctor_id:
        return refuse('NOT_YOUR_APPOINTMENT', 'That appointment belongs to another doctor.')
    return OK


def check_cancel(appointment: Optional[Appointment], *, actor_role: str,
                 actor_patient_id: Optional[str], now: dt.datetime) -> RuleResult:
    access = check_access(appointment, actor_role=actor_role, actor_patient_id=actor_patient_id)
    if not access.ok:
        return access
    if appointment.status != 'booked':
        return refuse('NOT_ACTIVE', f'This appointment is already {appointment.status}.')
    if actor_role == 'patient':
        start = dt.datetime.combine(appointment.date, appointment.start_time, tzinfo=CLINIC_TZ)
        if start - now < CANCEL_CUTOFF:
            return refuse('INSIDE_2_HOURS',
                          'This appointment starts in less than 2 hours. Please contact Staff.')
    return OK


def check_complete(appointment: Optional[Appointment], *, actor_doctor_id: str) -> RuleResult:
    access = check_access(appointment, actor_role='doctor', actor_doctor_id=actor_doctor_id)
    if not access.ok:
        return access
    if appointment.status != 'booked':
        return refuse('NOT_ACTIVE', f'This appointment is already {appointment.status}.')
    return OK