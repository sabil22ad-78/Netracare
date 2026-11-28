from fastapi import APIRouter, Depends
from sqlmodel import Session, func, select

from ..auth import CurrentUser, create_session
from ..database import get_session
from ..errors import RuleRefused
from ..models import Doctor, Patient
from ..rules import refuse
from ..schemas import LoginRequest, LoginResponse

router = APIRouter(tags=['auth'])


@router.post('/login', response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_session)):
    if body.role == 'patient':
        if not body.mobile or not body.name:
            raise RuleRefused(refuse('MISSING_FIELDS', 'Please enter your mobile number and name.'))
        mobile, name = body.mobile.strip(), body.name.strip()
        patient = db.exec(select(Patient).where(Patient.mobile == mobile)).first()
        if patient is None:  # a new mobile number registers a new patient
            count = db.exec(select(func.count()).select_from(Patient)).one()
            patient = Patient(id=f'P{count + 1:02d}', name=name, mobile=mobile)
            db.add(patient)
            db.commit()
            db.refresh(patient)
        elif patient.name.lower() != name.lower():
            raise RuleRefused(refuse('NAME_MISMATCH', 'That name does not match this mobile number.'))
        user = CurrentUser(role='patient', name=patient.name, patient_id=patient.id)

    elif body.role == 'doctor':
        doctor = db.get(Doctor, body.doctor_id) if body.doctor_id else None
        if doctor is None:
            raise RuleRefused(refuse('NOT_FOUND', 'Please pick a doctor from the list.'))
        user = CurrentUser(role='doctor', name=doctor.name, doctor_id=doctor.id)

    else:
        if not body.name or not body.name.strip():
            raise RuleRefused(refuse('MISSING_FIELDS', 'Please enter your name.'))
        user = CurrentUser(role='staff', name=body.name.strip())

    token = create_session(user)
    return LoginResponse(token=token, role=user.role, name=user.name,
                         patient_id=user.patient_id, doctor_id=user.doctor_id)
