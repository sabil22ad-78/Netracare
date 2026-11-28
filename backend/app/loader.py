import csv
import datetime as dt
import logging

from sqlmodel import Session, func, select

from .config import DATA_DIR
from .models import Doctor, DoctorSpeciality, Holiday, Patient, WeeklySchedule

log = logging.getLogger("netracare.loader")


def _read(filename: str) -> list[dict]:
    # utf-8-sig drops a BOM if present; strip() removes stray spaces and \r
    with open(DATA_DIR / filename, newline="", encoding="utf-8-sig") as f:
        return [
            {k.strip(): (v or "").strip() for k, v in row.items()}
            for row in csv.DictReader(f)
        ]


def _count(session: Session, model) -> int:
    return session.exec(select(func.count()).select_from(model)).one()


def load_csvs(session: Session) -> None:
    if _count(session, Doctor) > 0:
        log.info("Data already loaded, skipping CSV load")
        return

    for row in _read("doctors.csv"):
        session.add(Doctor(id=row["doctor_id"], name=row["name"]))
        for spec in row["specialities"].split(";"):
            if spec.strip():
                session.add(
                    DoctorSpeciality(doctor_id=row["doctor_id"], speciality=spec.strip())
                )

    for row in _read("weekly_schedule.csv"):
        session.add(
            WeeklySchedule(
                doctor_id=row["doctor_id"],
                day=row["day"],
                session=row["session"],
                status=row["status"],
            )
        )

    for row in _read("holidays.csv"):
        session.add(
            Holiday(date=dt.date.fromisoformat(row["date"]), name=row["name"])
        )

    for row in _read("patients.csv"):
        session.add(
            Patient(
                id=row["patient_id"],
                name=row["name"],
                mobile=row["mobile"],
                year_of_birth=int(row["year_of_birth"]),
            )
        )

    session.commit()
    log.info(
        "Loaded %d doctors, %d specialities, %d schedule rows, %d holidays, %d patients",
        _count(session, Doctor),
        _count(session, DoctorSpeciality),
        _count(session, WeeklySchedule),
        _count(session, Holiday),
        _count(session, Patient),
    )