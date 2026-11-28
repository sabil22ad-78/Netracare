import secrets
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .errors import RuleRefused
from .rules import refuse

bearer = HTTPBearer(auto_error=False)


@dataclass
class CurrentUser:
    role: str
    name: Optional[str] = None
    patient_id: Optional[str] = None
    doctor_id: Optional[str] = None


SESSIONS: dict[str, CurrentUser] = {}


def create_session(user: CurrentUser) -> str:
    token = secrets.token_hex(16)
    SESSIONS[token] = user
    return token


def get_current_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer)) -> CurrentUser:
    if creds is None or creds.credentials not in SESSIONS:
        raise RuleRefused(refuse('NOT_LOGGED_IN', 'Please log in first.'))
    return SESSIONS[creds.credentials]


def require_role(*roles: str):
    def checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise RuleRefused(refuse('ROLE_NOT_ALLOWED', 'Your role cannot do this.'))
        return user
    return checker