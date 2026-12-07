from fastapi import Request


def get_user_id(request: Request) -> str:
    """Return the authenticated user's ID, or the local development account."""
    return str(getattr(request.state, "user_id", "local"))
