"""Quiz grading regressions: index ordering and repeated-attempt XP policy."""

from __future__ import annotations

import pytest

from app.models import Quiz, QuizAttempt
from forge_tests.support import create_module


QUESTIONS = [
    {
        "question": "Q1",
        "options": ["A", "B"],
        "correct_answer": "A",
        "explanation": "",
        "source": None,
    },
    {
        "question": "Q2",
        "options": ["A", "B"],
        "correct_answer": "A",
        "explanation": "",
        "source": None,
    },
    {
        "question": "Q3",
        "options": ["A", "B"],
        "correct_answer": "B",
        "explanation": "",
        "source": None,
    },
]


def _create_quiz(db_session, module_id: int, user_id: str, questions=None) -> Quiz:
    quiz = Quiz(
        module_id=module_id,
        user_id=user_id,
        questions_json=questions or QUESTIONS,
    )
    db_session.add(quiz)
    db_session.commit()
    db_session.refresh(quiz)
    return quiz


def test_answers_are_graded_by_question_index_not_submission_order(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
) -> None:
    module = create_module(client, headers, title="Index ordering")
    quiz = _create_quiz(db_session, module["id"], unique_user_id)

    answers = [
        {"question_index": 2, "chosen_answer": "B"},  # Q3 correct
        {"question_index": 1, "chosen_answer": "B"},  # Q2 wrong
        {"question_index": 0, "chosen_answer": "A"},  # Q1 correct
    ]

    response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz.id}/attempts/",
        json={"answers": answers},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["score"] == 2
    assert body["total"] == 3
    assert body["percentage"] == 66.67

    # Results follow quiz question order, regardless of submission order.
    assert [result["question"] for result in body["results"]] == ["Q1", "Q2", "Q3"]
    assert [result["chosen_answer"] for result in body["results"]] == ["A", "B", "B"]
    assert [result["is_correct"] for result in body["results"]] == [True, False, True]


@pytest.mark.parametrize(
    "answers",
    [
        [
            {"question_index": 0, "chosen_answer": "A"},
            {"question_index": 0, "chosen_answer": "B"},
            {"question_index": 1, "chosen_answer": "A"},
        ],
        [
            {"question_index": -1, "chosen_answer": "A"},
            {"question_index": 1, "chosen_answer": "A"},
            {"question_index": 2, "chosen_answer": "B"},
        ],
        [
            {"question_index": 0, "chosen_answer": "A"},
            {"question_index": 1, "chosen_answer": "A"},
            {"question_index": 3, "chosen_answer": "B"},
        ],
    ],
)
def test_submission_rejects_duplicate_or_out_of_range_question_indexes(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
    answers: list[dict],
) -> None:
    module = create_module(client, headers, title="Invalid indexes")
    quiz = _create_quiz(db_session, module["id"], unique_user_id)

    response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz.id}/attempts/",
        json={"answers": answers},
        headers=headers,
    )

    assert response.status_code in (400, 422), response.text
    db_session.expire_all()
    assert db_session.query(QuizAttempt).filter(QuizAttempt.quiz_id == quiz.id).count() == 0


def test_submission_requires_one_answer_per_question(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
) -> None:
    module = create_module(client, headers, title="Answer count")
    quiz = _create_quiz(db_session, module["id"], unique_user_id)

    response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz.id}/attempts/",
        json={
            "answers": [
                {"question_index": 0, "chosen_answer": "A"},
                {"question_index": 1, "chosen_answer": "A"},
            ]
        },
        headers=headers,
    )

    assert response.status_code == 400
    db_session.expire_all()
    assert db_session.query(QuizAttempt).filter(QuizAttempt.quiz_id == quiz.id).count() == 0


def test_repeated_attempts_award_xp_only_once_per_quiz(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
) -> None:
    module = create_module(client, headers, title="Repeated XP")
    quiz = _create_quiz(
        db_session,
        module["id"],
        unique_user_id,
        questions=[
            {
                "question": "Only question",
                "options": ["A", "B"],
                "correct_answer": "A",
                "explanation": "",
                "source": None,
            }
        ],
    )
    url = f"/api/modules/{module['id']}/quizzes/{quiz.id}/attempts/"

    first = client.post(
        url,
        json={"answers": [{"question_index": 0, "chosen_answer": "A"}]},
        headers=headers,
    )
    second = client.post(
        url,
        json={"answers": [{"question_index": 0, "chosen_answer": "A"}]},
        headers=headers,
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    first_body = first.json()
    second_body = second.json()
    assert first_body["score"] == second_body["score"] == 1

    assert first_body["xp"] == 2
    assert second_body["xp"] == 0

    attempts_response = client.get(f"/api/modules/{module['id']}/attempts/", headers=headers)
    assert attempts_response.status_code == 200
    attempts = attempts_response.json()
    assert len(attempts) == 2
    assert sorted(attempt["xp"] for attempt in attempts) == [0, 2]

    xp_response = client.get(f"/api/modules/{module['id']}/xp/", headers=headers)
    assert xp_response.status_code == 200
    assert xp_response.json()["total_xp"] == sum(attempt["xp"] for attempt in attempts)


def test_submission_refuses_an_oversized_answer(
    client,
    headers: dict[str, str],
    unique_user_id: str,
    db_session,
) -> None:
    module = create_module(client, headers, title="Oversized answer")
    quiz = _create_quiz(db_session, module["id"], unique_user_id)
    answers = [{"question_index": i, "chosen_answer": "A"} for i in range(len(QUESTIONS))]
    answers[0]["chosen_answer"] = "A" * 1001

    response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz.id}/attempts/",
        json={"answers": answers},
        headers=headers,
    )

    assert response.status_code == 422, response.text
    db_session.expire_all()
    assert db_session.query(QuizAttempt).filter(QuizAttempt.quiz_id == quiz.id).count() == 0
