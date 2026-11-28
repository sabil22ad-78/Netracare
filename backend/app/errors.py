from fastapi import Request
from fastapi.responses import JSONResponse

from .rules import RuleResult

STATUS_FOR_CODE = {
    'MISSING_FIELDS': 400,
    'PATIENT_REQUIRED': 400,
    'NOT_LOGGED_IN': 401,
    'NAME_MISMATCH': 401,
    'ROLE_NOT_ALLOWED': 403,
    'NOT_YOUR_APPOINTMENT': 403,
    'NOT_FOUND': 404,
}  # every other code, such as DOCTOR_OFF, returns 409


class RuleRefused(Exception):
    # Raise this anywhere to send a clear refusal back to the client
    def __init__(self, result: RuleResult):
        self.result = result


async def rule_refused_handler(request: Request, exc: RuleRefused) -> JSONResponse:
    r = exc.result
    return JSONResponse(
        status_code=STATUS_FOR_CODE.get(r.code, 409),
        content={'ok': False, 'code': r.code, 'message': r.message},
    )