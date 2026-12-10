from fastapi import HTTPException, Request


def get_user_id(request: Request) -> str:
    """Return the user ID assigned by the login middleware."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=401, detail="Please sign in to use this feature.")
    return str(user_id)


def get_active_document_id(request: Request) -> str:
    """Return the document selected in this browser session."""
    document_id = request.session.get("active_document_id")
    if not document_id:
        raise HTTPException(status_code=400, detail="Upload or select an indexed PDF first.")
    return str(document_id)