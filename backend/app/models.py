import datetime as dt
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, SQLModel

from .config import get_now


class Doctor(SQLModel, table=True):
    id: str = Field(primary_key=True)            # D1..D5
    name: str


class DoctorSpeciality(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    doctor_id: str = Field(foreign_key="doctor.id", index=True)
    speciality: str = Field(index=True)


class WeeklySchedule(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("doctor_id", "day", "session"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    doctor_id: str = Field(foreign_key="doctor.id", index=True)
    day: str          # Mon..Sat
    session: str      # AM or PM
    status: str       # OPD, SURGERY or OFF


class Holiday(SQLModel, table=True):
    date: dt.date = Field(primary_key=True)
    name: str


class Patient(SQLModel, table=True):
    id: str = Field(primary_key=True)            # P01..P25
    name: str
    mobile: str = Field(unique=True, index=True)
    year_of_birth: Optional[int] = None


class Appointment(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    patient_id: str = Field(foreign_key="patient.id", index=True)
    doctor_id: str = Field(foreign_key="doctor.id", index=True)
    speciality: str
    visit_type: str                               # new or follow_up
    date: dt.date = Field(index=True)
    start_time: dt.time
    end_time: dt.time
    status: str = Field(default="booked", index=True)   # booked, cancelled, completed
    created_at: dt.datetime = Field(
        default_factory=lambda: get_now().replace(tzinfo=None)
    )