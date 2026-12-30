"""Process-local sessions for the synthetic HTTPS admin prototype."""

from collections.abc import Callable
from dataclasses import dataclass
from secrets import token_urlsafe
from threading import Lock
from time import monotonic


@dataclass(frozen=True, slots=True)
class AdminSession:
    username: str
    hospital: str
    csrf_token: str
    expires_at: float


class AdminSessions:
    """Bounded session store with absolute expiry and explicit revocation."""

    def __init__(self, clock: Callable[[], float] = monotonic) -> None:
        self._clock = clock
        self._sessions: dict[str, AdminSession] = {}
        self._lock = Lock()

    def create(self, username: str, hospital: str) -> str | None:
        with self._lock:
            now = self._clock()
            self._sessions = {
                key: session
                for key, session in self._sessions.items()
                if session.expires_at > now
            }
            if len(self._sessions) >= 128:
                return None
            key = token_urlsafe(32)
            self._sessions[key] = AdminSession(
                username, hospital, token_urlsafe(32), now + 900
            )
            return key

    def get(self, key: str) -> AdminSession | None:
        with self._lock:
            session = self._sessions.get(key)
            if session is not None and session.expires_at <= self._clock():
                del self._sessions[key]
                return None
            return session

    def revoke(self, key: str) -> None:
        with self._lock:
            self._sessions.pop(key, None)
