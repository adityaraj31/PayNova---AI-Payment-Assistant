"""Auth helpers — server-side user identity injection."""

from dataclasses import dataclass

from fastapi import Header, HTTPException, status


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """Identity injected from trusted request headers, never from LLM output."""

    user_id: str
    timezone: str = "Asia/Kolkata"


async def get_current_user(
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
    x_timezone: str | None = Header(default=None, alias="X-Timezone"),
) -> AuthenticatedUser:
    """
    Resolve the authenticated user from gateway-injected headers.

    Production deployments should replace this with JWT/session validation.
    LLM-generated user IDs are never accepted.
    """
    if not x_user_id or not x_user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authenticated user identity (X-User-Id)",
        )
    return AuthenticatedUser(
        user_id=x_user_id.strip(),
        timezone=(x_timezone or "Asia/Kolkata").strip(),
    )
