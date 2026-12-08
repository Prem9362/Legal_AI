"""Redirect signed-out page requests and reject signed-out API requests."""

from starlette.requests import Request
from starlette.responses import JSONResponse, RedirectResponse


PUBLIC_PATHS = {
    "/login",
    "/register",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/logout",
}


class LoginRequiredMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive=receive)
        path = request.url.path
        is_public_asset = path.startswith("/css/") or path.startswith("/js/")

        if path in PUBLIC_PATHS or is_public_asset:
            await self.app(scope, receive, send)
            return

        user_id = request.session.get("user_id")
        if not user_id:
            if path.startswith("/api/"):
                response = JSONResponse(
                    {"detail": "Please sign in to use this feature."},
                    status_code=401,
                )
            else:
                response = RedirectResponse(url="/login", status_code=303)
            await response(scope, receive, send)
            return

        scope.setdefault("state", {})["user_id"] = str(user_id)
        await self.app(scope, receive, send)