import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, resolve_client_today
from app.schemas import (
    DocumentRead,
    ExamCreate,
    ExamRead,
    ModuleCreate,
    ModuleRead,
    ModuleUpdate,
    DSBlancGenerateRequest,
    DSBlancAttemptResponse,
    DSBlancActiveSession,
    DSBlancAttemptSubmit,
    DSBlancSessionRead,
    DSBlancListItem,
    DSBlancResponse,
    ModuleProgress,
    ModuleXP,
    QuizAttemptRead,
    QuizAttemptResponse,
    QuizGenerateResponse,
    QuizSubmitAnswers,
    StudyPlan,
    StudyPlanGenerateRequest,
    SummaryResponse,
)
from app.services.ai_service import AIService
from app.services.document_service import (
    delete_document,
    list_documents,
    save_and_process_document,
)
from app.services.ds_blanc_service import (
    _generation_response,
    _public_exam,
    get_active_ds_blanc_session,
    get_ds_blanc,
    session_payload,
    start_ds_blanc_session,
    latest_ds_blanc_attempt,
    list_ds_blancs,
    persist_generated_ds_blanc,
    submit_ds_blanc,
)
from app.services.exam_service import (
    create_exam,
    delete_exam,
    generate_study_plan,
    list_exams,
)
from app.services.harness import StudyForgeHarness
from app.services.module_service import (
    create_module,
    delete_module,
    get_module,
    list_modules,
    update_module,
)
from app.services.quiz_service import (
    evaluate_quiz,
    get_module_progress,
    get_module_xp,
    get_quiz,
    list_module_attempts,
    public_questions,
    save_attempt,
    save_quiz,
)
from app.models import Chunk, Document

router = APIRouter(prefix="/api/modules", tags=["modules"])
log = logging.getLogger(__name__)


def _get_usable_module_chunks(
    db: Session, module_id: int, user_id: str
) -> list[Chunk]:
    """Fetch a module's chunks in one query and require usable source text."""
    chunks = (
        db.query(Chunk)
        .join(Document, Chunk.document_id == Document.id)
        .filter(
            Document.module_id == module_id,
            Document.user_id == user_id,
            Chunk.content.isnot(None),
            Chunk.content != "",
        )
        .order_by(Chunk.id.asc())
        .all()
    )
    usable_chunks = [chunk for chunk in chunks if chunk.content and chunk.content.strip()]
    if not usable_chunks:
        raise HTTPException(
            status_code=400,
            detail=(
                "This module has no usable source material. Upload a PDF with "
                "extractable text first."
            ),
        )
    return usable_chunks


@router.post("/", response_model=ModuleRead)
def create_module_endpoint(
    module: ModuleCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ModuleRead:
    return create_module(db, module, user_id)


@router.get("/", response_model=list[ModuleRead])
def list_modules_endpoint(
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[ModuleRead]:
    return list_modules(db, user_id)


@router.get("/{module_id}", response_model=ModuleRead)
def get_module_endpoint(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ModuleRead:
    return get_module(db, module_id, user_id)


@router.patch("/{module_id}", response_model=ModuleRead)
def update_module_endpoint(
    module_id: int,
    module_update: ModuleUpdate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ModuleRead:
    return update_module(db, module_id, user_id, module_update)


@router.delete("/{module_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_module_endpoint(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> None:
    delete_module(db, module_id, user_id)


@router.post("/{module_id}/documents/", response_model=DocumentRead)
async def upload_document(
    module_id: int,
    file: Annotated[UploadFile, File()],
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DocumentRead:
    document = save_and_process_document(db, module_id, user_id, file)
    _platform_coverage(db, module_id, user_id, document)
    return document


def _platform_coverage(db, module_id, user_id, document) -> None:
    """Shared memory (orchestrator/evidence.py): a course uploaded is coverage, not mastery."""
    try:
        from orchestrator import evidence
        module = get_module(db, module_id, user_id)
        evidence.from_document(user_id, module_id, module.title, document.filename)
    except Exception:
        log.warning("course upload not recorded in the shared memory", exc_info=True)


def _platform_quiz(quiz, user_id, result, attempt) -> None:
    """Shared memory: official first attempt = proof or lacuna per question, later = practice."""
    try:
        from orchestrator import evidence
        from app.models import Module
        from sqlalchemy.orm import object_session
        module = object_session(quiz).get(Module, quiz.module_id) if object_session(quiz) else None
        evidence.from_quiz_attempt(user_id, quiz.module_id, module.title if module else "", quiz.questions_json or [],
                                   [r.model_dump() for r in result.results], attempt.attempt_kind, quiz.mode)
    except Exception:
        log.warning("QCM attempt not recorded in the shared memory", exc_info=True)


@router.get("/{module_id}/documents/", response_model=list[DocumentRead])
def list_module_documents(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[DocumentRead]:
    return list_documents(db, module_id, user_id)


@router.delete(
    "/{module_id}/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_module_document(
    module_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> None:
    delete_document(db, document_id, user_id, module_id)


@router.post("/{module_id}/summaries/", response_model=SummaryResponse)
def generate_module_summary(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> SummaryResponse:
    module = get_module(db, module_id, user_id)
    chunks = _get_usable_module_chunks(db, module_id, user_id)

    harness = StudyForgeHarness(AIService())
    summary = harness.summarize(module, chunks)

    return SummaryResponse(**summary)


@router.post("/{module_id}/quizzes/", response_model=QuizGenerateResponse)
def generate_module_quiz(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuizGenerateResponse:
    module = get_module(db, module_id, user_id)
    chunks = _get_usable_module_chunks(db, module_id, user_id)

    harness = StudyForgeHarness(AIService())
    quiz_payload = harness.generate_quiz(module, chunks, num_questions=5)

    saved_quiz = save_quiz(db, module.id, module.user_id, quiz_payload)

    return QuizGenerateResponse(
        mode=quiz_payload.get("mode") or "demo",
        quiz_id=saved_quiz.id,
        questions=public_questions(quiz_payload.get("questions") or []),
        sources=quiz_payload.get("sources") or [],
    )


@router.post("/{module_id}/quizzes/{quiz_id}/attempts/", response_model=QuizAttemptResponse)
def submit_quiz_answers(
    module_id: int,
    quiz_id: int,
    answers: QuizSubmitAnswers,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> QuizAttemptResponse:
    quiz = get_quiz(db, quiz_id, module_id, user_id)
    result = evaluate_quiz(quiz, answers.answers)
    attempt = save_attempt(
        db, quiz, user_id, result.score, result.total, result.percentage, answers.answers
    )
    result.xp = attempt.xp
    result.attempt_kind = attempt.attempt_kind
    _platform_quiz(quiz, user_id, result, attempt)
    result.counts_toward_progress = attempt.attempt_kind == "official"
    return result


@router.get("/{module_id}/attempts/", response_model=list[QuizAttemptRead])
def list_module_attempts_endpoint(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[QuizAttemptRead]:
    get_module(db, module_id, user_id)  # 404 unless the module is this user's
    return list_module_attempts(db, module_id, user_id)


@router.get("/{module_id}/progress/", response_model=ModuleProgress)
def get_module_progress_endpoint(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ModuleProgress:
    get_module(db, module_id, user_id)  # 404 unless the module is this user's
    progress = get_module_progress(db, module_id, user_id)
    return ModuleProgress(**progress)


@router.get("/{module_id}/xp/", response_model=ModuleXP)
def get_module_xp_endpoint(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ModuleXP:
    get_module(db, module_id, user_id)  # 404 unless the module is this user's
    xp = get_module_xp(db, module_id, user_id)
    return ModuleXP(**xp)


@router.post("/{module_id}/exams/", response_model=ExamRead)
def create_module_exam(
    module_id: int,
    exam: ExamCreate,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> ExamRead:
    return create_exam(db, module_id, user_id, exam)


@router.get("/{module_id}/exams/", response_model=list[ExamRead])
def list_module_exams(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[ExamRead]:
    return list_exams(db, module_id, user_id)


@router.delete(
    "/{module_id}/exams/{exam_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_module_exam(
    module_id: int,
    exam_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> None:
    delete_exam(db, exam_id, module_id, user_id)


@router.post("/{module_id}/exams/generate/", response_model=DSBlancResponse)
def generate_module_ds_blanc(
    module_id: int,
    request: DSBlancGenerateRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DSBlancResponse:
    module = get_module(db, module_id, user_id)
    chunks = _get_usable_module_chunks(db, module_id, user_id)

    harness = StudyForgeHarness(AIService())
    result = harness.generate_ds_blanc(
        module,
        chunks,
        difficulty=request.difficulty,
        num_questions=request.num_questions,
        duration_minutes=request.duration_minutes,
        topics=request.topics,
    )

    saved_exam = persist_generated_ds_blanc(
        db, module.id, user_id, result, request.duration_minutes
    )
    return DSBlancResponse(**_generation_response(saved_exam))


@router.get("/{module_id}/ds-blancs/", response_model=list[DSBlancListItem])
def list_module_ds_blancs(
    module_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> list[DSBlancListItem]:
    get_module(db, module_id, user_id)
    return [DSBlancListItem(**item) for item in list_ds_blancs(db, module_id, user_id)]


@router.get("/{module_id}/ds-blancs/{exam_id}", response_model=DSBlancListItem)
def get_module_ds_blanc(
    module_id: int,
    exam_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DSBlancListItem:
    get_module(db, module_id, user_id)
    exam = get_ds_blanc(db, module_id, exam_id, user_id)
    return DSBlancListItem(**_public_exam(exam))


@router.get(
    "/{module_id}/ds-blancs/{exam_id}/attempts/latest/",
    response_model=DSBlancAttemptResponse,
    responses={204: {"description": "The DS Blanc exists but has no submitted attempt yet"}},
)
def get_latest_module_ds_blanc_attempt(
    module_id: int,
    exam_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DSBlancAttemptResponse | Response:
    get_module(db, module_id, user_id)
    latest = latest_ds_blanc_attempt(db, module_id, exam_id, user_id)
    if latest is None:
        # Not an error: the page asks this for every DS Blanc to show "Not started".
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    return DSBlancAttemptResponse(**latest)


@router.post(
    "/{module_id}/ds-blancs/{exam_id}/sessions/",
    response_model=DSBlancSessionRead,
)
def start_module_ds_blanc_session(
    module_id: int,
    exam_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DSBlancSessionRead:
    get_module(db, module_id, user_id)
    exam = get_ds_blanc(db, module_id, exam_id, user_id)
    return DSBlancSessionRead(**session_payload(start_ds_blanc_session(db, exam, user_id)))


@router.get(
    "/{module_id}/ds-blancs/{exam_id}/sessions/active/",
    response_model=DSBlancActiveSession,
)
def get_active_module_ds_blanc_session(
    module_id: int,
    exam_id: int,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DSBlancActiveSession:
    get_module(db, module_id, user_id)
    exam = get_ds_blanc(db, module_id, exam_id, user_id)
    session = get_active_ds_blanc_session(db, exam, user_id)
    return DSBlancActiveSession(session=session_payload(session) if session else None)


@router.post(
    "/{module_id}/ds-blancs/{exam_id}/attempts/",
    response_model=DSBlancAttemptResponse,
)
def submit_module_ds_blanc(
    module_id: int,
    exam_id: int,
    submission: DSBlancAttemptSubmit,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> DSBlancAttemptResponse:
    get_module(db, module_id, user_id)
    exam = get_ds_blanc(db, module_id, exam_id, user_id)
    return DSBlancAttemptResponse(
        **submit_ds_blanc(db, exam, user_id, submission.answers, AIService())
    )


@router.post("/{module_id}/study-plan/", response_model=StudyPlan)
def generate_module_study_plan(
    module_id: int,
    study_plan_request: StudyPlanGenerateRequest,
    db: Session = Depends(get_db),
    user_id: str = Depends(get_current_user),
) -> StudyPlan:
    return generate_study_plan(
        db,
        module_id,
        user_id,
        exam_date=study_plan_request.exam_date,
        available_hours=study_plan_request.available_hours,
        weak_topics=study_plan_request.weak_topics,
        today=resolve_client_today(study_plan_request.today),
    )
