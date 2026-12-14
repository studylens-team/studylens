import math
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import DSBlancAttempt, Exam, Module, Quiz, QuizAttempt
from app.schemas import ExamCreate, StudyPlan, StudyPlanDay, StudyPlanTopic
from app.api.deps import server_today
from app.services.module_service import get_module


def create_exam(db: Session, module_id: int, user_id: str, payload: ExamCreate) -> Exam:
    get_module(db, module_id, user_id)  # 404 unless the module is this user's
    exam = Exam(
        module_id=module_id,
        user_id=user_id,
        title=payload.title,
        exam_date=payload.exam_date,
        notes=payload.notes or "",
    )
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return exam


def get_exam(db: Session, exam_id: int, module_id: int, user_id: str) -> Exam:
    exam = (
        db.query(Exam)
        .filter(Exam.id == exam_id, Exam.module_id == module_id, Exam.user_id == user_id)
        .first()
    )
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    return exam


def list_exams(db: Session, module_id: int, user_id: str) -> list[Exam]:
    return (
        db.query(Exam)
        .filter(Exam.module_id == module_id, Exam.user_id == user_id)
        .order_by(Exam.exam_date.asc())
        .all()
    )


def delete_exam(db: Session, exam_id: int, module_id: int, user_id: str) -> None:
    exam = get_exam(db, exam_id, module_id, user_id)
    db.delete(exam)
    db.commit()


MAX_TOPICS = 8
MIN_SESSION_HOURS = 0.5
MAX_HOURS_PER_DAY = 6.0
MAX_SESSION_HOURS = 1.5
SOURCE_WEIGHTS = {"listed": 3, "ds_blanc": 2, "quiz": 2, "module": 1}
SOURCE_REASONS = {
    "listed": "Weak topic you listed",
    "ds_blanc": "Missed in your DS Blanc",
    "quiz": "Missed in your QCM",
    "module": "Core module topic",
}
MOCK_TOPIC = "Full DS Blanc rehearsal"
FINAL_REVIEW_TOPIC = "Final review of all topics"


@dataclass
class _PoolTopic:
    topic: str
    weight: int
    source: str


def _split_csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _weak_concepts_from_history(db: Session, module_id: int, user_id: str) -> tuple[list[str], list[str]]:
    """Weak concepts from OFFICIAL attempts only, ranked by frequency.

    Returns (ds_blanc_concepts, quiz_concepts). Practice, late and demo
    attempts never feed the planner.
    """
    ds_counter: Counter[str] = Counter()
    ds_attempts = (
        db.query(DSBlancAttempt)
        .filter(
            DSBlancAttempt.module_id == module_id,
            DSBlancAttempt.user_id == user_id,
            DSBlancAttempt.attempt_kind == "official",
        )
        .order_by(DSBlancAttempt.id.asc())
        .all()
    )
    for attempt in ds_attempts:
        for result in attempt.results_json or []:
            if not isinstance(result, dict):
                continue
            for concept in result.get("weak_concepts") or []:
                if isinstance(concept, str) and concept.strip():
                    ds_counter[concept.strip()] += 1

    quiz_counter: Counter[str] = Counter()
    quiz_attempts = (
        db.query(QuizAttempt)
        .filter(
            QuizAttempt.module_id == module_id,
            QuizAttempt.user_id == user_id,
            QuizAttempt.attempt_kind == "official",
        )
        .order_by(QuizAttempt.id.asc())
        .all()
    )
    if quiz_attempts:
        quizzes = {
            quiz.id: quiz
            for quiz in db.query(Quiz).filter(Quiz.id.in_({a.quiz_id for a in quiz_attempts})).all()
        }
        for attempt in quiz_attempts:
            quiz = quizzes.get(attempt.quiz_id)
            questions = (quiz.questions_json if quiz else None) or []
            for answer in attempt.answers_json or []:
                if not isinstance(answer, dict):
                    continue
                index = answer.get("question_index")
                if not isinstance(index, int) or not 0 <= index < len(questions):
                    continue
                question = questions[index]
                correct = str(question.get("correct_answer") or "").strip()
                if str(answer.get("chosen_answer") or "").strip() == correct:
                    continue
                # Quiz questions only carry concepts when the generator supplied them.
                for concept in question.get("concepts") or []:
                    if isinstance(concept, str) and concept.strip():
                        quiz_counter[concept.strip()] += 1

    def ranked(counter: Counter[str]) -> list[str]:
        # most_common keeps first-seen order for ties, so this is deterministic.
        return [concept for concept, _ in counter.most_common()]

    return ranked(ds_counter), ranked(quiz_counter)


def _build_topic_pool(
    module: Module, weak_topics: str, ds_concepts: list[str], quiz_concepts: list[str]
) -> list[_PoolTopic]:
    candidates: list[_PoolTopic] = []
    candidates += [_PoolTopic(t, SOURCE_WEIGHTS["listed"], "listed") for t in _split_csv(weak_topics)]
    candidates += [_PoolTopic(t, SOURCE_WEIGHTS["ds_blanc"], "ds_blanc") for t in ds_concepts]
    candidates += [_PoolTopic(t, SOURCE_WEIGHTS["quiz"], "quiz") for t in quiz_concepts]
    candidates += [_PoolTopic(t, SOURCE_WEIGHTS["module"], "module") for t in _split_csv(module.important_topics)]

    pool: dict[str, _PoolTopic] = {}
    for candidate in candidates:
        key = candidate.topic.casefold()
        existing = pool.get(key)
        if existing is None:
            pool[key] = candidate
        elif candidate.weight > existing.weight:
            # Keep the first spelling but adopt the stronger signal.
            existing.weight = candidate.weight
            existing.source = candidate.source
    if not pool:
        return [_PoolTopic(module.title, SOURCE_WEIGHTS["module"], "module")]
    ordered = sorted(pool.values(), key=lambda t: -t.weight)  # stable: keeps insertion order
    return ordered[:MAX_TOPICS]


def _session_hours(total_hours: float, count: int) -> list[float]:
    """Split total_hours into `count` quarter-hour sessions that sum to the total."""
    hours: list[float] = []
    previous = 0.0
    for index in range(count):
        cumulative = round(total_hours * (index + 1) / count * 4) / 4
        hours.append(cumulative - previous)
        previous = cumulative
    hours[-1] += total_hours - previous
    return [round(value, 2) for value in hours]


def _allocate(pool: list[_PoolTopic], sessions: int) -> list[int]:
    """Weighted largest-remainder allocation; every topic gets >=1 when possible."""
    count = len(pool)
    if sessions <= count:
        return [1 if index < sessions else 0 for index in range(count)]
    # Proportional to weight over ALL sessions (a weak topic weighted 3 gets ~3x a core
    # topic), with a floor of one session per topic.
    total_weight = sum(topic.weight for topic in pool)
    quotas = [sessions * topic.weight / total_weight for topic in pool]
    allocation = [max(1, math.floor(quota)) for quota in quotas]

    def remainder(i: int) -> float:
        return quotas[i] - allocation[i]

    while sum(allocation) > sessions:
        # The floor of one pushed us over: take back from the most over-served topic.
        i = min((i for i in range(count) if allocation[i] > 1), key=lambda i: (remainder(i), pool[i].weight, -i))
        allocation[i] -= 1
    order = sorted(range(count), key=lambda i: (-remainder(i), -pool[i].weight, i))
    for i in order[: sessions - sum(allocation)]:
        allocation[i] += 1
    return allocation


def _interleave(allocation: list[int]) -> list[int]:
    """Order topic indexes so equal topics are not adjacent whenever possible.

    Greedy "most remaining first" (ties: least recently used, then heavier topic)
    spreads heavy topics evenly and never repeats unless it is unavoidable.
    """
    # Smooth weighted round-robin: each topic accrues credit proportional to its share and
    # the richest topic goes next, so heavy topics recur at even intervals across the whole
    # plan instead of being front-loaded or strictly alternated. A topic is never picked
    # twice in a row unless it is the only one left; if one topic would be stranded at the
    # end with repeats, it is picked first.
    remaining = list(allocation)
    total = sum(allocation)
    credit = [0] * len(allocation)
    order: list[int] = []
    previous = -1
    for _ in range(total):
        left = sum(remaining)
        for i, count in enumerate(allocation):
            if remaining[i] > 0:
                credit[i] += count
        live = [i for i, count in enumerate(remaining) if count > 0]
        # If one topic holds more than half of what is left, it must go now (when allowed)
        # or the tail ends up as back-to-back repeats.
        forced = [i for i in live if remaining[i] * 2 > left + 1 and i != previous]
        candidates = forced or [i for i in live if i != previous] or live
        pick = max(candidates, key=lambda i: (credit[i], allocation[i], -i))
        order.append(pick)
        credit[pick] -= total
        remaining[pick] -= 1
        previous = pick
    return order


def _session_days(count: int, study_days: int) -> list[int]:
    if count == 1:
        return [0]
    if count >= study_days:
        return [index * study_days // count for index in range(count)]
    # Fewer sessions than days: spread from today to the day before the exam.
    return [int(index * (study_days - 1) / (count - 1) + 0.5) for index in range(count)]


def build_study_plan(
    module: Module,
    *,
    exam_date: date,
    available_hours: float,
    pool: list[_PoolTopic],
    today: date,
) -> StudyPlan:
    study_days = (exam_date - today).days
    if study_days <= 0:
        hours = round(min(max(available_hours, MIN_SESSION_HOURS), 1.0), 2)
        return StudyPlan(
            module_id=module.id,
            exam_date=exam_date,
            sessions=[
                StudyPlanDay(
                    topic=FINAL_REVIEW_TOPIC,
                    hours=hours,
                    date=today,
                    activity="final_review",
                    reason="Exam is today or already passed",
                )
            ],
            total_hours=hours,
            days_until_exam=0,
            topics=[],
        )

    # A realistic day holds at most MAX_HOURS_PER_DAY of study; anything beyond is not planned.
    note = None
    if available_hours > study_days * MAX_HOURS_PER_DAY:
        requested = available_hours
        available_hours = study_days * MAX_HOURS_PER_DAY
        note = (
            f"Planned {available_hours:g} of {requested:g} h: at most {MAX_HOURS_PER_DAY:g} h per day "
            f"fit before the exam."
        )

    # Number of sessions: prefer 1h, stay within 0.5-1.5h (so at most 4 per day), and
    # <=2 per day unless the hours force more.
    min_count = math.ceil(available_hours / MAX_SESSION_HOURS - 1e-9)
    max_count = max(1, math.floor(available_hours / MIN_SESSION_HOURS + 1e-9))
    count = max(1, round(available_hours))
    count = min(count, max(2 * study_days, min_count))
    count = max(min_count, min(count, max_count))

    tail = (1 if count >= 3 else 0) + (1 if count >= 5 else 0)
    study_count = count - tail
    allocation = _allocate(pool, study_count)
    order = _interleave(allocation)

    hours = _session_hours(available_hours, count)
    days = _session_days(count, study_days)

    sessions: list[StudyPlanDay] = []
    touches: Counter[int] = Counter()
    topic_stats: dict[int, dict] = {}
    for position, topic_index in enumerate(order):
        topic = pool[topic_index]
        touch = touches[topic_index]
        touches[topic_index] += 1
        activity = "learn" if touch == 0 else "practice" if touch == 1 else "review"
        sessions.append(
            StudyPlanDay(
                topic=topic.topic,
                hours=hours[position],
                date=today + timedelta(days=days[position]),
                activity=activity,
                reason=SOURCE_REASONS[topic.source],
            )
        )
        stats = topic_stats.setdefault(
            topic_index, {"topic": topic.topic, "hours": 0.0, "sessions": 0, "source": topic.source}
        )
        stats["hours"] += hours[position]
        stats["sessions"] += 1

    if count >= 5:
        position = study_count
        sessions.append(
            StudyPlanDay(
                topic=FINAL_REVIEW_TOPIC,
                hours=hours[position],
                date=today + timedelta(days=days[position]),
                activity="final_review",
                reason="Last review of weak spots",
            )
        )
    if count >= 3:
        position = count - 1
        sessions.append(
            StudyPlanDay(
                topic=MOCK_TOPIC,
                hours=hours[position],
                date=today + timedelta(days=days[position]),
                activity="mock_exam",
                reason="Exam rehearsal",
            )
        )

    return StudyPlan(
        module_id=module.id,
        exam_date=exam_date,
        sessions=sessions,
        total_hours=round(sum(session.hours for session in sessions), 2),
        days_until_exam=study_days,
        note=note,
        topics=[
            StudyPlanTopic(
                topic=stats["topic"],
                hours=round(stats["hours"], 2),
                sessions=stats["sessions"],
                source=stats["source"],
            )
            for stats in sorted(topic_stats.values(), key=lambda s: (-s["hours"], s["topic"]))
        ],
    )


def generate_study_plan(
    db: Session,
    module_id: int,
    user_id: str,
    exam_date: date,
    available_hours: float,
    weak_topics: str,
    today: date | None = None,
) -> StudyPlan:
    module = get_module(db, module_id, user_id)
    return plan_for_module(
        db, module, user_id, exam_date, available_hours, weak_topics, today or server_today()
    )


def plan_for_module(
    db: Session,
    module: Module,
    user_id: str,
    exam_date: date,
    available_hours: float,
    weak_topics: str,
    today: date,
) -> StudyPlan:
    ds_concepts, quiz_concepts = _weak_concepts_from_history(db, module.id, user_id)
    pool = _build_topic_pool(module, weak_topics, ds_concepts, quiz_concepts)
    return build_study_plan(
        module, exam_date=exam_date, available_hours=available_hours, pool=pool, today=today
    )
