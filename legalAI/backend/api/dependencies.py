from fastapi import HTTPException, Request


def get_user_id(request: Request) -> str:
    """Return the user ID assigned by the login middleware."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Please sign in to use this feature.")
    return str(user_id)