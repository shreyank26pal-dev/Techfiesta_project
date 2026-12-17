"""Authentication and RBAC dependencies supporting Supabase JWTs and local demo headers."""

from dataclasses import dataclass
from typing import Annotated
from fastapi import Depends, Header, HTTPException, status
import jwt

from app.core.config import get_settings
from app.shared.contracts import UserRole


@dataclass
class CurrentUser:
    """Authenticated user context extracted from JWT or local demo header."""

    id: str
    email: str
    full_name: str
    role: UserRole
    department_id: str | None = None


def _raise_error(http_status: int, code: str, message: str, details: dict | None = None) -> None:
    raise HTTPException(
        status_code=http_status,
        detail={"error": {"code": code, "message": message, "details": details or {}}},
    )


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    x_demo_user_id: Annotated[str | None, Header()] = None,
    x_demo_role: Annotated[str | None, Header()] = None,
    x_demo_name: Annotated[str | None, Header()] = None,
) -> CurrentUser:
    """Resolve authenticated user from Supabase Bearer JWT or local demo headers."""
    settings = get_settings()

    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        if settings.supabase_jwt_secret:
            try:
                payload = jwt.decode(
                    token,
                    settings.supabase_jwt_secret,
                    algorithms=["HS256"],
                    options={"verify_aud": False},
                )
                user_meta = payload.get("user_metadata") or {}
                role_raw = user_meta.get("role") or payload.get("role") or "STUDENT"
                return CurrentUser(
                    id=str(payload["sub"]),
                    email=str(payload.get("email", "")),
                    full_name=str(user_meta.get("full_name", "AcadIQ User")),
                    role=UserRole(role_raw.upper()),
                    department_id=user_meta.get("department_id"),
                )
            except Exception as exc:
                _raise_error(status.HTTP_401_UNAUTHORIZED, "INVALID_TOKEN", f"Invalid JWT: {exc}")

    # Local / hackathon demo mode header fallback when JWT secret is unset
    if x_demo_user_id and x_demo_role:
        try:
            role = UserRole(x_demo_role.upper())
        except ValueError:
            _raise_error(status.HTTP_400_BAD_REQUEST, "INVALID_ROLE", f"Unsupported role: {x_demo_role}")
        return CurrentUser(
            id=x_demo_user_id,
            email=f"{x_demo_user_id}@acadiq.demo",
            full_name=x_demo_name or "Demo User",
            role=role,
            department_id="dept-cse",
        )

    # Default unauthenticated request in local demo mode is blocked unless demo headers provided
    _raise_error(
        status.HTTP_401_UNAUTHORIZED,
        "AUTH_REQUIRED",
        "Provide Bearer JWT or X-Demo-User-Id and X-Demo-Role headers.",
    )


def require_role(allowed_roles: list[UserRole]):
    """FastAPI dependency enforcing role-based access control."""

    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            _raise_error(
                status.HTTP_403_FORBIDDEN,
                "FORBIDDEN_ROLE",
                f"Role {user.role.value} is not permitted to access this resource.",
                {"required_roles": [r.value for r in allowed_roles]},
            )
        return user

    return _checker
