"""Course retrieval: /ask answers grounded in the student's own course (backend/harness/course.py).

Run: USE_MOCKS=1 python -m pytest -q tests/test_course_retrieval.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

from unittest import mock

from backend.harness import course, flow, memory
from backend.tools import mocks
from tests.test_tutor_rules import TempDb

COURSE = """# Dérivées

La dérivée de x^n est n x^(n-1).

## Produit
Pour un produit u*v on utilise (uv)' = u'v + uv'. Ne pas oublier le second terme v'.

## Équations du premier degré
Pour résoudre 3(x-1)=5, on développe d'abord: 3x - 3 = 5, puis on isole x."""


class FindTest(TempDb):
    def test_headings_cut_the_course(self):
        self.assertEqual(len(course.passages(COURSE)), 3)

    def test_a_heading_stays_with_a_long_paragraph(self):
        long_text = "# Dérivée d'un produit\n\n" + "On dérive u puis v et on additionne. " * 25
        blocks = course.passages(long_text)
        self.assertTrue(all(not course._heading_only(block) for block in blocks))
        self.assertTrue(blocks[0].startswith("# Dérivée d'un produit\n\nOn dérive"))

    def test_short_paragraphs_still_group_and_split(self):
        text = "# A\n\n" + "\n\n".join(f"Paragraphe {i} sur la dérivée." + " mot" * 40 for i in range(8))
        blocks = course.passages(text)
        self.assertGreater(len(blocks), 1)
        self.assertTrue(all(len(block) <= course.PASSAGE_CHARS * 1.5 for block in blocks))
        self.assertEqual("".join(blocks).count("Paragraphe"), 8)  # nothing lost

    def test_the_question_picks_the_passage_in_any_language(self):
        found = course.find(COURSE, "how do I differentiate this product?", "")
        self.assertIn("(uv)'", "\n".join(found))
        self.assertTrue(all("Équations" not in f for f in found))
        self.assertIn("développe", course.find(COURSE, "واش هاد المعادلة صحيحة؟", "3(x-1)+2=5x")[0])
        self.assertIn("développe", course.find(COURSE, "est-ce que mon équation est juste ?", "")[0])

    def test_nothing_fits_nothing_added(self):
        self.assertEqual(course.find(COURSE, "what time is it", ""), [])
        self.assertEqual(course.with_course("q?", []), "q?")
        self.assertEqual(course.find("", "derivative", ""), [])

    def test_the_context_is_marked_and_bounded(self):
        q = course.with_course("Is this right?", ["x" * 5000], "Cours")
        self.assertTrue(q.startswith("Is this right?\n\n(Context, not the student's words"))
        self.assertIn('"Cours"', q)
        self.assertLess(len(q), course.MAX_CONTEXT + 400)


class AskUsesTheCourseTest(TempDb):
    def upload(self):
        r = self.client.post("/courses/upload", data={"student_id": "s1", "title": "Cours de Mme Alami",
                                                       "text": COURSE})
        self.assertEqual(r.status_code, 200)

    def test_without_a_course_the_tools_get_the_question_as_it_was(self):
        with mock.patch.object(mocks, "write_hint", wraps=mocks.write_hint) as hint:
            self.ask("hint")
        self.assertNotIn("Context", hint.call_args.args[1])
        steps = [s["tool"] for s in memory.get_traces("s1")[0]["steps"]]
        self.assertNotIn("course", steps)

    def test_the_hint_gets_the_fitting_passage_and_the_trace_shows_it(self):
        self.upload()
        # the mock transcript and page are about a derivative (fixtures/demo)
        with mock.patch.object(mocks, "write_hint", wraps=mocks.write_hint) as hint, \
                mock.patch.object(mocks, "check_work", wraps=mocks.check_work) as check:
            body = self.ask("hint")
        question = hint.call_args.args[1]
        self.assertIn("Cours de Mme Alami", question)
        self.assertIn("Dérivées", question)
        self.assertIn("Cours de Mme Alami", check.call_args.args[1])
        self.assertNotIn("Context", body.get("transcript", ""))  # the app still gets what was said
        step = next(s for s in memory.get_traces("s1")[0]["steps"] if s["tool"] == "course")
        self.assertIn("Cours de Mme Alami", step["summary"])

    def test_exercise_mode_writes_the_exercise_from_the_course(self):
        self.upload()
        self.ask("check")
        with mock.patch.object(mocks, "new_exercise", wraps=mocks.new_exercise) as ex:
            body = self.ask("exercise")
        concept = ex.call_args.args[0]
        self.assertIn("Cours de Mme Alami", concept)
        self.assertIn("Dérivées", concept)
        self.assertNotIn("Never give the answer", concept)  # the exercise needs its expected answer
        self.assertNotIn("Context", body["reply_text"])
        step = next(s for s in memory.get_traces("s1")[0]["steps"] if s["tool"] == "course")
        self.assertIn("for the exercise", step["summary"])

    def test_exercises_route_uses_the_course_and_keeps_plain_fields(self):
        self.upload()
        self.ask("check")
        with mock.patch.object(mocks, "new_exercise", wraps=mocks.new_exercise) as ex:
            r = self.client.post("/exercises", json={"student_id": "s1"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIn("Cours de Mme Alami", ex.call_args.args[0])
        weak = memory.weakest("s1")
        self.assertEqual(body["concept"], weak["concept"])  # not the long text the tool got
        self.assertEqual(body["target_mistake"], weak["mistake_type"])
        self.assertNotIn("expected_answer", body)

    def test_exercise_without_a_course_gets_the_plain_concept(self):
        self.ask("check")
        with mock.patch.object(mocks, "new_exercise", wraps=mocks.new_exercise) as ex:
            self.ask("exercise")
        self.assertEqual(ex.call_args.args[0], memory.weakest("s1")["concept"])

    def test_french_exercise_tells_the_tool_to_write_in_french(self):
        self.ask("check")
        with mock.patch.dict(memory.DEFAULT_SETTINGS, {"language": "French"}), \
                mock.patch.object(mocks, "new_exercise", wraps=mocks.new_exercise) as ex:
            self.ask("exercise")
        self.assertIn("French", ex.call_args.args[0])

    def test_live_turn_uses_the_course_too(self):
        self.upload()
        with mock.patch.object(mocks, "check_work", wraps=mocks.check_work) as check:
            flow.live_turn("check", b"photo", "is my derivative right?", "s1", "live-1", True)
        self.assertIn("Dérivées", check.call_args.args[1])


def test_a_very_long_paragraph_is_cut_at_sentence_ends_and_loses_nothing():
    sentence = "La derivee de x puissance n vaut n fois x puissance n moins un. "
    long_para = sentence * 40  # one paragraph, about 2600 characters
    blocks = course.passages(long_para)
    assert len(blocks) > 1
    assert all(len(b) <= course.PASSAGE_CHARS * 1.5 for b in blocks)
    assert all(b.endswith(".") for b in blocks[:-1])
    assert " ".join(blocks).split() == long_para.split()


def test_a_paragraph_with_no_sentence_end_is_cut_at_the_passage_size():
    blocks = course.passages("x" * 2500)
    assert [len(b) for b in blocks] == [700, 700, 700, 400]


def test_without_passages_the_question_and_concept_go_through_unchanged():
    assert course.find("cours", "!!!") == []
    assert course.with_course("aide-moi", []) == "aide-moi"
    assert course.for_exercise("derivee", []) == "derivee"


def test_the_course_added_to_a_question_is_capped():
    text = course.with_course("q", ["a" * 5000], title="Maths")
    assert text.count("a") <= course.MAX_CONTEXT + 20
    assert "Never give the answer" in text
