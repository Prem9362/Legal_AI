from fastapi import Request


def get_user_id(request: Request) -> str:
    """Read the signed-in user ID, or keep the local fallback before login."""
    user_id = request.session.get("user_id")
    return str(user_id) if user_id else "local"