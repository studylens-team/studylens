from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel, Field, field_validator


TITLE_MAX = 200
TEXT_MAX = 5000  # description, professor instructions and topics go into every prompt, so they stay short


def _clean_title(value: str | None) -> str | None:
    """Titles are trimmed; an empty or whitespace-only title, or one over TITLE_MAX characters, is refused."""
    if value is None:
        return None
    value = value.strip()
    if not value:
        raise ValueError("title must not be empty")
    if len(value) > TITLE_MAX:
        raise ValueError(f"title must be at most {TITLE_MAX} characters")
    return value


class ModuleCreate(BaseModel):
    title: str
    description: str = Field(default="", max_length=TEXT_MAX)
    professor_instructions: str = Field(default="", max_length=TEXT_MAX)
    important_topics: str = Field(default="", max_length=TEXT_MAX)
    excluded_topics: str = Field(default="", max_length=TEXT_MAX)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value):
        return _clean_title(value)


class ModuleUpdate(BaseModel):
    title: str | None = None
    description: str | None = Field(default=None, max_length=TEXT_MAX)
    professor_instructions: str | None = Field(default=None, max_length=TEXT_MAX)
    important_topics: str | None = Field(default=None, max_length=TEXT_MAX)
    excluded_topics: str | None = Field(default=None, max_length=TEXT_MAX)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value):
        return _clean_title(value)


class ModuleRead(BaseModel):
    id: int
    user_id: str
    title: str
    description: str
    professor_instructions: str
    important_topics: str
    excluded_topics: str
    mastery_score: float
    created_at: datetime


class DocumentRead(BaseModel):
    id: int
    module_id: int
    user_id: str
    filename: str
    file_size: int
    status: str
    created_at: datetime


class SummaryResponse(BaseModel):
    mode: str
    content: str
    sources: list[dict]


class QuizPublicQuestion(BaseModel):
    question: str
    options: list[str] = []
    source: dict | None = None


class QuizGenerateResponse(BaseModel):
    mode: str
    quiz_id: int
    questions: list[QuizPublicQuestion]
    sources: list[dict]


class QuizQuestion(BaseModel):
    question: str
    options: list[str] = []
    correct_answer: str = ""
    explanation: str = ""
    source: dict | None = None


class QuizSubmitAnswer(BaseModel):
    question_index: int = Field(ge=0)
    chosen_answer: str = Field(max_length=1000)


class QuizSubmitAnswers(BaseModel):
    answers: list[QuizSubmitAnswer] = Field(max_length=50)


class QuizAttemptResult(BaseModel):
    question: str
    chosen_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str
    source: dict | None = None


class QuizAttemptResponse(BaseModel):
    mode: str
    quiz_id: int
    score: int
    total: int
    percentage: float
    results: list[QuizAttemptResult]
    xp: int = 0
    attempt_kind: str | None = None
    counts_toward_progress: bool = False


class DSBlancQuestion(BaseModel):
    exercise_index: int
    question: str
    answer_type: str
    options: list[str] = []
    points: int = Field(ge=1)
    concepts: list[str] = []
    source: dict | None = None


class DSBlancExam(BaseModel):
    title: str
    duration_minutes: int
    difficulty: str
    instructions: str
    questions: list[DSBlancQuestion] = []


class DSBlancResponse(BaseModel):
    exam_id: int
    module_id: int
    mode: str
    exam: DSBlancExam
    sources: list[dict]
    created_at: datetime


class DSBlancListItem(BaseModel):
    exam_id: int
    module_id: int
    mode: str
    title: str
    duration_minutes: int
    difficulty: str
    instructions: str
    questions: list[DSBlancQuestion]
    sources: list[dict]
    created_at: datetime


class DSBlancAnswerItem(BaseModel):
    exercise_index: int = Field(ge=0, le=9)
    answer: str = Field(default="", max_length=10000)


class DSBlancAttemptSubmit(BaseModel):
    answers: list[DSBlancAnswerItem] = Field(min_length=1, max_length=10)


class DSBlancExerciseResult(BaseModel):
    exercise_index: int
    status: str
    earned_points: float | None
    possible_points: float
    correct_elements: list[str]
    missing_elements: list[str]
    explanation: str
    expected_answer: str
    rubric: list[dict]
    source: dict | None = None
    weak_concepts: list[str] = []
    recommended_activities: list[str] = []


class DSBlancAttemptResponse(BaseModel):
    attempt_id: int
    exam_id: int
    status: str
    score: float | None
    possible_points: float
    percentage: float | None
    manual_review_required: bool
    xp: int
    answers: list[DSBlancAnswerItem]
    results: list[DSBlancExerciseResult]
    submitted_at: datetime
    attempt_kind: str | None = None
    counts_toward_progress: bool = False
    is_late: bool = False
    session_id: int | None = None


class DSBlancSessionRead(BaseModel):
    session_id: int
    exam_id: int
    started_at: datetime
    deadline_at: datetime
    grace_seconds: int
    server_now: datetime
    seconds_remaining: int
    submitted: bool


class DSBlancActiveSession(BaseModel):
    session: DSBlancSessionRead | None = None


class DSBlancProgress(BaseModel):
    exams: int = 0
    attempts: int = 0
    official_attempts: int = 0
    practice_attempts: int = 0
    late_attempts: int = 0
    demo_attempts: int = 0
    average_percentage: float = 0.0
    best_percentage: float = 0.0


class DSBlancGenerateRequest(BaseModel):
    difficulty: str = Field(default="medium", max_length=50)
    duration_minutes: int = Field(default=60, ge=1, le=300)
    num_questions: int = Field(default=10, ge=1, le=10)
    topics: str = Field(default="", max_length=500)

    @field_validator("difficulty")
    @classmethod
    def _difficulty_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("difficulty must not be empty")
        return value


class QuizAttemptRead(BaseModel):
    id: int
    quiz_id: int
    module_id: int
    user_id: str
    score: int
    total: int
    percentage: float
    answers: list[dict]
    created_at: datetime
    xp: int = 0
    attempt_kind: str | None = None
    counts_toward_progress: bool = False
    quiz_mode: str | None = None


class ModuleProgress(BaseModel):
    module_id: int
    quizzes: int
    attempts: int
    official_attempts: int = 0
    practice_attempts: int = 0
    demo_attempts: int = 0
    average_percentage: float
    best_percentage: float
    ds_blanc_exams: int = 0
    ds_blanc_attempts: int = 0
    ds_blanc_official_attempts: int = 0
    ds_blanc_practice_attempts: int = 0
    ds_blanc_late_attempts: int = 0
    ds_blanc_demo_attempts: int = 0
    average_ds_blanc_percentage: float = 0.0
    best_ds_blanc_percentage: float = 0.0


class ModuleXP(BaseModel):
    module_id: int
    total_xp: int
    level: int
    badges: list[str]
    ds_blanc_xp: int = 0
    first_ds_blanc_completed: bool = False


class ExamCreate(BaseModel):
    title: str
    exam_date: date
    notes: str = ""

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value):
        return _clean_title(value)


class ExamRead(BaseModel):
    id: int
    module_id: int
    user_id: str
    title: str
    exam_date: date
    notes: str
    created_at: datetime


_Date = date  # alias: the `date` field below shadows the type inside the class body


class StudyPlanDay(BaseModel):
    topic: str
    hours: float
    date: _Date | None = None
    activity: str = "learn"
    reason: str = ""


class StudyPlanTopic(BaseModel):
    topic: str
    hours: float
    sessions: int
    source: str


class StudyPlanGenerateRequest(BaseModel):
    exam_date: date
    available_hours: float = Field(default=10.0, ge=1, le=200)
    weak_topics: str = Field(default="", max_length=1000)
    # Client local date (YYYY-MM-DD); must be within one day of the server's UTC date.
    today: date | None = None

    @field_validator("exam_date")
    @classmethod
    def _exam_date_within_horizon(cls, value: date) -> date:
        if value > datetime.now(timezone.utc).date() + timedelta(days=366):
            raise ValueError("exam_date must be within the next 365 days")
        return value


class StudyPlan(BaseModel):
    module_id: int
    exam_date: date
    sessions: list[StudyPlanDay] = []
    total_hours: float
    days_until_exam: int = 0
    topics: list[StudyPlanTopic] = []
    note: str | None = None


class DashboardPlanSession(StudyPlanDay):
    module_id: int
    module_title: str
    exam_title: str
    exam_date: date
    days_left: int


class DashboardModule(BaseModel):
    module: ModuleRead
    xp: ModuleXP
    progress: ModuleProgress
    exams: list[ExamRead]
    attempts: list[QuizAttemptRead]


class DashboardActivity(BaseModel):
    kind: str
    module_id: int
    module_title: str
    title: str
    score: float | None
    possible: float
    percentage: float | None
    attempt_kind: str | None
    submitted_at: datetime


class DashboardResponse(BaseModel):
    today: date
    modules: list[DashboardModule]
    recent_activity: list[DashboardActivity]
    today_plan: list[DashboardPlanSession]
