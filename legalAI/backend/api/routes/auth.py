import re
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.auth import hash_password
from backend.storage.postgres import create_auth_user

router = APIRouter()


class RegisterRequest(BaseModel):
    email: str
    password: str


@router.post("/api/auth/register", status_code=201)
def register(body: RegisterRequest):
    email = body.email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if len(body.password) < 8 or len(body.password) > 128:
        raise HTTPException(
            status_code=400,
            detail="Password must be between 8 and 128 characters.",
        )

    user_id = str(uuid.uuid4())
    password_hash = hash_password(body.password)
    try:
        created = create_auth_user(user_id, email, password_hash)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Account storage is unavailable.") from exc

    if not created:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    return {
        "message": "Account created. Login will be added in the next step.",
        "user": {"id": user_id, "email": email},
    }