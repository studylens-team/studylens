from datetime import datetime

from sqlalchemy import JSON, Boolean, Column, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import relationship

from app.database import Base


class Module(Base):
    __tablename__ = "modules"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, nullable=False, index=True, default="local-student")
    title = Column(String, nullable=False)
    description = Column(Text, default="")
    professor_instructions = Column(String, default="")
    important_topics = Column(String, default="")
    excluded_topics = Column(String, default="")
    mastery_score = Column(Float, default=0.0)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    documents = relationship("Document", back_populates="module", cascade="all, delete-orphan")
    quizzes = relationship("Quiz", back_populates="module", cascade="all, delete-orphan")
    attempts = relationship("QuizAttempt", back_populates="module", cascade="all, delete-orphan")
    exams = relationship("Exam", back_populates="module", cascade="all, delete-orphan")
    generated_ds_blancs = relationship(
        "GeneratedDSBlanc", back_populates="module", cascade="all, delete-orphan"
    )


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    filename = Column(String, nullable=False)
    storage_path = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="processing")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    module = relationship("Module", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    metadata_json = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    document = relationship("Document", back_populates="chunks")


class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    questions_json = Column(JSON, nullable=False, default=list)
    # 'generated' | 'demo'; NULL = legacy quiz with unknown provenance.
    mode = Column(String, nullable=True)
    # Set atomically by the first eligible attempt (the official one).
    progress_claimed = Column(Boolean, nullable=False, default=False, server_default="0")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    module = relationship("Module", back_populates="quizzes")
    attempts = relationship("QuizAttempt", back_populates="quiz", cascade="all, delete-orphan")


class Exam(Base):
    __tablename__ = "exams"

    id = Column(Integer, primary_key=True, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    title: str = Column(String, nullable=False)
    exam_date: Date = Column(Date, nullable=False)
    notes: str = Column(String, default="")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    module = relationship("Module", back_populates="exams")


class GeneratedDSBlanc(Base):
    """Persisted mock exam; correction material is never included in public JSON."""

    __tablename__ = "generated_ds_blancs"

    id = Column(Integer, primary_key=True, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    mode = Column(String, nullable=False, default="generated")
    title = Column(String, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    difficulty = Column(String, nullable=False)
    instructions = Column(Text, nullable=False)
    questions_json = Column(JSON, nullable=False, default=list)
    answer_key_json = Column(JSON, nullable=False, default=list)
    sources_json = Column(JSON, nullable=False, default=list)
    xp_awarded = Column(Boolean, nullable=False, default=False)
    progress_claimed = Column(Boolean, nullable=False, default=False, server_default="0")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    module = relationship("Module", back_populates="generated_ds_blancs")
    # Sessions die with their exam so a reused SQLite rowid can never inherit
    # an abandoned sitting (and its expired deadline).
    sessions = relationship("DSBlancSession", cascade="all, delete-orphan")
    attempts = relationship(
        "DSBlancAttempt", back_populates="exam", cascade="all, delete-orphan"
    )


class DSBlancSession(Base):
    """Server-side clock for one DS Blanc sitting (naive UTC datetimes)."""

    __tablename__ = "ds_blanc_sessions"
    # At most one unsubmitted (active) sitting per exam and student, so two
    # concurrent "start" requests cannot create two competing clocks.
    __table_args__ = (
        Index(
            "uq_ds_blanc_sessions_active",
            "exam_id",
            "user_id",
            unique=True,
            sqlite_where=text("submitted_at IS NULL"),
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("generated_ds_blancs.id"), nullable=False, index=True)
    module_id = Column(Integer, nullable=False)
    user_id = Column(String, nullable=False, index=True)
    started_at = Column(DateTime, nullable=False)
    deadline_at = Column(DateTime, nullable=False)
    submitted_at = Column(DateTime, nullable=True)
    attempt_id = Column(Integer, nullable=True)


class DSBlancAttempt(Base):
    __tablename__ = "ds_blanc_attempts"

    id = Column(Integer, primary_key=True, index=True)
    exam_id = Column(Integer, ForeignKey("generated_ds_blancs.id"), nullable=False, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    answers_json = Column(JSON, nullable=False, default=list)
    results_json = Column(JSON, nullable=False, default=list)
    score = Column(Float, nullable=True)
    possible_points = Column(Float, nullable=False)
    percentage = Column(Float, nullable=True)
    manual_review_required = Column(Boolean, nullable=False, default=False)
    xp = Column(Integer, nullable=False, default=0)
    # 'official' | 'practice' | 'late' | 'demo'
    attempt_kind = Column(String, nullable=True)
    session_id = Column(Integer, nullable=True)
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    exam = relationship("GeneratedDSBlanc", back_populates="attempts")
    module = relationship("Module")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(Integer, ForeignKey("quizzes.id"), nullable=False, index=True)
    module_id = Column(Integer, ForeignKey("modules.id"), nullable=False, index=True)
    user_id = Column(String, nullable=False, index=True)
    score: int = Column(Integer, nullable=False)
    total: int = Column(Integer, nullable=False)
    percentage: float = Column(Float, nullable=False)
    xp: int = Column(Integer, nullable=False, default=0)
    answers_json = Column(JSON, nullable=False, default=list)
    # 'official' | 'practice' | 'demo'
    attempt_kind = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    quiz = relationship("Quiz", back_populates="attempts")
    module = relationship("Module", back_populates="attempts")
