import re
import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.services.auth import hash_password, verify_password
from backend.storage.postgres import (
    create_auth_user,
    get_auth_user_by_email,
    get_auth_user_by_id,
)

router = APIRouter()


class RegisterRequest(BaseModel):
    email: str
    password: str


class LoginRequest(BaseModel):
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
        "message": "Account created successfully.",
        "user": {"id": user_id, "email": email},
    }

@router.post("/api/auth/login")
def login(body: LoginRequest, request: Request):
    email = body.email.strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    if not body.password or len(body.password) > 128:
        raise HTTPException(status_code=400, detail="Enter a valid password.")

    try:
        user = get_auth_user_by_email(email)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Account storage is unavailable.") from exc

    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")

    request.session.clear()
    request.session["user_id"] = user["id"]
    return {
        "message": "Login successful.",
        "user": {"id": user["id"], "email": user["email"]},
    }

@router.post("/api/auth/logout")
def logout(request: Request):
    request.session.clear()
    return {"message": "Logged out."}


@router.get("/api/auth/me")
def current_user(request: Request):
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Please sign in.")
    try:
        user = get_auth_user_by_id(str(user_id))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Account storage is unavailable.") from exc
    if not user:
        raise HTTPException(status_code=401, detail="Please sign in again.")
    return {"user": user}
