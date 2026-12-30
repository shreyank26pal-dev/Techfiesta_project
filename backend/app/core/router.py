"""Shared Core API endpoints (/api/v1/core) for auth identity, courses, and event log."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.event_bus import event_bus
from app.core.models import CoreCourse, CoreEnrollment, CoreProgramOutcome, CoreUser
from app.core.security import CurrentUser, get_current_user, require_role
from app.shared.contracts import UserRole

router = APIRouter(prefix="/core", tags=["Shared Core"])


@router.get("/me")
def get_me(user: CurrentUser = Depends(get_current_user)) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value,
        "department_id": user.department_id,
    }


@router.get("/courses")
def list_courses(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    if user.role == UserRole.STUDENT:
        enrolled_ids = [
            e.course_id
            for e in db.query(CoreEnrollment).filter(CoreEnrollment.student_id == user.id).all()
        ]
        courses = db.query(CoreCourse).filter(CoreCourse.id.in_(enrolled_ids)).all() if enrolled_ids else []
    else:
        courses = db.query(CoreCourse).all()

    return [
        {
            "id": c.id,
            "code": c.code,
            "title": c.title,
            "semester": c.semester,
            "academic_year": c.academic_year,
            "coordinator_id": c.coordinator_id,
        }
        for c in courses
    ]


@router.get("/programs/{program_id}/outcomes")
def list_program_outcomes(
    program_id: str,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
) -> list[dict]:
    """List NBA/AICTE Program Outcomes (POs) and department PSOs."""
    outcomes = (
        db.query(CoreProgramOutcome)
        .filter(CoreProgramOutcome.program_id == program_id)
        .all()
    )
    return [
        {
            "id": o.id,
            "program_id": o.program_id,
            "code": o.code,
            "po_type": o.po_type,
            "title": o.title,
            "description": o.description,
        }
        for o in outcomes
    ]


@router.get("/demo-users")
def list_demo_users(db: Session = Depends(get_db)) -> list[dict]:
    """List seeded users for local hackathon role-switching."""
    users = db.query(CoreUser).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "roll_number": u.roll_number,
        }
        for u in users
    ]


@router.get("/events")
def list_published_events(
    user: CurrentUser = Depends(require_role([UserRole.ADMIN, UserRole.FACULTY, UserRole.HOD, UserRole.IQAC])),
) -> list[dict]:
    """Inspect recent cross-module domain events emitted on the in-process bus."""
    return event_bus.published_log[-25:]
