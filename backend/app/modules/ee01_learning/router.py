"""FastAPI router for EE01 Personalized Learning (/api/v1/learning)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user, require_role
from app.modules.ee01_learning.adaptive_engine import (
    generate_learning_path,
    serialize_learning_path,
    start_step_quiz,
    submit_quiz_attempt,
)
from app.modules.ee01_learning.graph_service import (
    generate_graph_from_syllabus,
    get_concept_graph,
    save_concept_graph,
)
from app.modules.ee01_learning.mastery_engine import (
    get_student_mastery_list,
    list_persistent_difficulties,
)
from app.modules.ee01_learning.models import LrnLearningPath
from app.modules.ee01_learning.schemas import (
    ConceptGraphGenerateRequest,
    ConceptGraphResponse,
    ConceptGraphUpdateRequest,
    GeneratePathRequest,
    LearningPathResponse,
    MasteryItemDTO,
    PersistentDifficultyItemDTO,
    QuizStartResponse,
    QuizSubmitRequest,
    QuizSubmitResponse,
    StudentDashboardResponse,
)
from app.shared.contracts import UserRole

router = APIRouter(prefix="/learning", tags=["EE01 Personalized Learning"])


def _assert_student_access(user: CurrentUser, target_student_id: str) -> None:
    if user.role == UserRole.STUDENT and user.id != target_student_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "FORBIDDEN_STUDENT_ISOLATION",
                    "message": "Students can only access their own learning records.",
                    "details": {},
                }
            },
        )


@router.post("/courses/{course_id}/graph/generate", response_model=ConceptGraphResponse)
def generate_course_graph(
    course_id: str,
    payload: ConceptGraphGenerateRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN])),
) -> ConceptGraphResponse:
    return generate_graph_from_syllabus(db, course_id, payload.syllabus_text)


@router.get("/courses/{course_id}/graph", response_model=ConceptGraphResponse)
def read_course_graph(
    course_id: str,
    student_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
) -> ConceptGraphResponse:
    effective_student = user.id if user.role == UserRole.STUDENT else student_id
    return get_concept_graph(db, course_id, student_id=effective_student)


@router.put("/courses/{course_id}/graph", response_model=ConceptGraphResponse)
def update_course_graph(
    course_id: str,
    payload: ConceptGraphUpdateRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.ADMIN])),
) -> ConceptGraphResponse:
    return save_concept_graph(db, course_id, payload)


@router.get("/students/me/dashboard", response_model=StudentDashboardResponse)
def get_my_dashboard(
    course_id: str = Query(default="course-cs301"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.STUDENT])),
) -> StudentDashboardResponse:
    mastery_items = get_student_mastery_list(db, user.id, course_id=course_id)
    avg_mastery = (
        round(sum(m.mastery_score for m in mastery_items) / len(mastery_items), 3)
        if mastery_items
        else 0.0
    )
    paths = (
        db.query(LrnLearningPath)
        .filter(LrnLearningPath.student_id == user.id, LrnLearningPath.course_id == course_id)
        .order_by(LrnLearningPath.created_at.desc())
        .all()
    )
    return StudentDashboardResponse(
        student_id=user.id,
        course_id=course_id,
        average_mastery=avg_mastery,
        weak_concepts_count=sum(1 for m in mastery_items if m.mastery_score < 0.60),
        persistent_difficulty_count=sum(1 for m in mastery_items if m.persistent_difficulty),
        mastery_items=mastery_items,
        learning_paths=[serialize_learning_path(db, p) for p in paths],
    )


@router.get("/students/{student_id}/mastery", response_model=list[MasteryItemDTO])
def read_student_mastery(
    student_id: str,
    course_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(
        require_role([UserRole.STUDENT, UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN])
    ),
) -> list[MasteryItemDTO]:
    _assert_student_access(user, student_id)
    return get_student_mastery_list(db, student_id, course_id=course_id)


@router.post("/paths/generate", response_model=LearningPathResponse)
def create_learning_path(
    payload: GeneratePathRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.STUDENT, UserRole.FACULTY, UserRole.ADMIN])),
) -> LearningPathResponse:
    _assert_student_access(user, payload.student_id)
    return generate_learning_path(
        db=db,
        student_id=payload.student_id,
        course_id=payload.course_id,
        target_co_id=payload.target_co_id,
        target_co_code=payload.target_co_code,
        intervention_id=payload.intervention_id,
        suspected_weak_concepts=payload.suspected_weak_concepts,
        baseline_score_pct=payload.baseline_score_pct,
    )


@router.get("/paths/{path_id}", response_model=LearningPathResponse)
def get_learning_path(
    path_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.STUDENT, UserRole.FACULTY, UserRole.HOD])),
) -> LearningPathResponse:
    path = db.query(LrnLearningPath).filter(LrnLearningPath.id == path_id).first()
    if not path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PATH_NOT_FOUND", "message": "Learning path not found.", "details": {}}},
        )
    _assert_student_access(user, path.student_id)
    return serialize_learning_path(db, path)


@router.post("/paths/{path_id}/steps/{step_id}/quiz/start", response_model=QuizStartResponse)
def start_quiz(
    path_id: str,
    step_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.STUDENT])),
) -> QuizStartResponse:
    return start_step_quiz(db, path_id, step_id, student_id=user.id)


@router.post("/quizzes/{attempt_id}/submit", response_model=QuizSubmitResponse)
def submit_quiz(
    attempt_id: str,
    payload: QuizSubmitRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.STUDENT])),
) -> QuizSubmitResponse:
    return submit_quiz_attempt(db, attempt_id, student_id=user.id, payload=payload)


@router.get("/courses/{course_id}/persistent-difficulties", response_model=list[PersistentDifficultyItemDTO])
def read_persistent_difficulties(
    course_id: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_role([UserRole.FACULTY, UserRole.HOD, UserRole.ADMIN])),
) -> list[PersistentDifficultyItemDTO]:
    return list_persistent_difficulties(db, course_id)
