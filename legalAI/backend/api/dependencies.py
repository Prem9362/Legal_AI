from fastapi import Request


def get_user_id(request: Request) -> str:
    """Return the request user ID, using the local single-user ID for now."""
    return str(getattr(request.state, "user_id", "local"))