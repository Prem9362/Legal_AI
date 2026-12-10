"""Small optional Redis JSON cache shared by application features."""

import json
import os

_CLIENT = None
_IMPORT_UNAVAILABLE = False
DEFAULT_TTL_SECONDS = 24 * 60 * 60


def _get_client():
    global _CLIENT, _IMPORT_UNAVAILABLE
    if _IMPORT_UNAVAILABLE:
        return None
    if _CLIENT is not None:
        return _CLIENT

    try:
        import redis
    except ImportError:
        _IMPORT_UNAVAILABLE = True
        return None

    _CLIENT = redis.Redis.from_url(
        os.getenv("REDIS_URL", "redis://localhost:6379/0"),
        decode_responses=True,
        socket_connect_timeout=0.5,
        socket_timeout=1,
    )
    return _CLIENT


def get_json_cache(key: str):
    """Return a decoded cached value, or None if Redis is unavailable or misses."""
    client = _get_client()
    if client is None:
        return None
    try:
        value = client.get(key)
        return json.loads(value) if value else None
    except Exception:
        return None


def set_json_cache(key: str, value, ttl_seconds: int = DEFAULT_TTL_SECONDS) -> bool:
    """Store JSON with a TTL; return False if the optional cache is unavailable."""
    client = _get_client()
    if client is None:
        return False
    try:
        client.setex(key, ttl_seconds, json.dumps(value, ensure_ascii=False))
        return True
    except Exception:
        return False