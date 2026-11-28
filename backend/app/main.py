import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlmodel import Session

from .database import create_db_and_tables, engine
from .errors import RuleRefused, rule_refused_handler
from .loader import load_csvs
from .routers import appointments, auth, doctors, slots

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        load_csvs(session)
    yield


app = FastAPI(title='NetraCare Clinic API', lifespan=lifespan)
app.add_exception_handler(RuleRefused, rule_refused_handler)

app.include_router(auth.router)
app.include_router(doctors.router)
app.include_router(slots.router)
app.include_router(appointments.router)


@app.get('/')
def home():
    return {'message': 'NetraCare is running'}