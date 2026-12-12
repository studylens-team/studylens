"""Course retrieval: /ask answers grounded in the student's own course (backend/harness/course.py).

Run: USE_MOCKS=1 python -m pytest -q tests/test_course_retrieval.py
"""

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

    def test_exercise_mode_does_not_look_up_the_course(self):
        self.upload()
        self.ask("check")
        self.ask("exercise")
        steps = [s["tool"] for s in memory.get_traces("s1")[0]["steps"]]
        self.assertNotIn("course", steps)

    def test_live_turn_uses_the_course_too(self):
        self.upload()
        with mock.patch.object(mocks, "check_work", wraps=mocks.check_work) as check:
            flow.live_turn("check", b"photo", "is my derivative right?", "s1", "live-1", True)
        self.assertIn("Dérivées", check.call_args.args[1])
