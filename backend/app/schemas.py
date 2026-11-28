import datetime as dt
from typing import Literal, Optional

from pydantic import BaseModel


class LoginRequest(BaseModel):
    role: Literal['patient', 'doctor', 'staff']
    mobile: Optional[str] = None      # patient
    name: Optional[str] = None        # patient and staff
    doctor_id: Optional[str] = None   # doctor


class LoginResponse(BaseModel):
    token: str
    role: str
    name: Optional[str] = None
    patient_id: Optional[str] = None
    doctor_id: Optional[str] = None


class ScheduleRow(BaseModel):
    day: str
    session: str
    status: str


class DoctorOut(BaseModel):
    id: str
    name: str
    specialities: list[str]
    schedule: list[ScheduleRow]


class BookingRequest(BaseModel):
    doctor_id: str
    speciality: str
    visit_type: Literal['new', 'follow_up']
    date: dt.date
    start_time: dt.time
    patient_id: Optional[str] = None  # used by Staff only; ignored for patients


class AppointmentOut(BaseModel):
    id: int
    patient_id: str
    patient_name: str
    doctor_id: str
    doctor_name: str
    speciality: str
    visit_type: str
    date: dt.date
    start_time: dt.time
    end_time: dt.time
    status: str