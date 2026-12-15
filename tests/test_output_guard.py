"""The output guard: in live mode the Realtime model speaks by itself, so the Harness also checks
the model's own words as they stream (response.output_audio_transcript.delta). When they state the
answer before the Harness allowed it, the reply is cancelled, cut in the app, deleted from the
conversation, and one hint (counted, traced, "Bloqué par le Harness") replaces it.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import asyncio
import os
import tempfile
import unittest

os.environ["USE_MOCKS"] = "1"

from backend import live  # noqa: E402
from backend.harness import guard, memory  # noqa: E402
from backend.tools import mocks_scenario  # noqa: E402


class Conn:
    def __init__(self):
        self.sent = []

    async def send(self, event):
        self.sent.append(event)


class SpeechLeaksTest(unittest.TestCase):
    def test_leaks(self):
        for text in ("Donc x = -2.", "x égale moins deux", "x vaut −2", "La réponse est 4.", "x is two"):
            self.assertTrue(guard.speech_leaks(text), text)

    def test_x_fait_a_value(self):
        for text in ("Donc x fait 2.", "x fait moins trois", "So x makes 4."):
            self.assertTrue(guard.speech_leaks(text), text)
        for text in ("Il a fait 2 erreurs, regarde la ligne 3.", "Tu as fait 2 étapes justes.", "Combien x fait ?"):
            self.assertFalse(guard.speech_leaks(text), text)
        self.assertFalse(guard.speech_leaks("Oui, x fait 2, bravo !", "j'ai trouvé que x fait 2"))

    def test_the_solution_is_a_value(self):
        for text in ("The solution is two.", "The final solution is x = -3.", "La solution est 4.",
                     "La bonne solution, c'est moins deux.", "la seule solution vaut 5"):
            self.assertTrue(guard.speech_leaks(text), text)
            self.assertTrue(guard.leaks_answer(text), text)
        for text in ("La solution est de factoriser d'abord.", "The solution is to isolate x.",
                     "La solution est 4 ?"):
            self.assertFalse(guard.leaks_answer(text), text)
        self.assertFalse(guard.speech_leaks("Oui, la solution est 2, bravo !", "j'ai trouvé x = 2"))

    def test_what_you_should_get_is_a_value(self):
        for text in ("Tu devrais trouver 4.", "You should get 4.", "Ta réponse finale devrait être 2.",
                     "Your answer should be minus three.", "La valeur de x est 2."):
            self.assertTrue(guard.leaks_answer(text), text)
            self.assertTrue(guard.speech_leaks(text), text)
        for text in ("Tu devrais trouver 2 solutions.", "Tu devrais trouver une valeur négative.",
                     "Tu devrais avoir 2x d'un côté.", "You should get a positive number.", "Tu devrais trouver 4 ?"):
            self.assertFalse(guard.leaks_answer(text), text)
        self.assertFalse(guard.speech_leaks("Oui, tu devrais trouver 4, c'est ça.", "j'ai trouvé 4"))

    def test_a_coefficient_of_x_is_not_the_value_of_x(self):
        for text in ("Le coefficient devant x vaut 3.", "The term in x is 4.", "Le terme en x vaut 5."):
            self.assertFalse(guard.speech_leaks(text), text)
        for text in ("x vaut 2.", "So x equals 2.", "The value of x is 2.", "la valeur de x est égale à 2.",
                     "The value of x equals two."):
            self.assertTrue(guard.speech_leaks(text), text)

    def test_teaching_and_questions_pass(self):
        for text in ("Que vaut x si tu divises par -2 ?", "Regarde le signe du 10.",
                     "Divise les deux membres par moins deux.", "Commence par développer.", ""):
            self.assertFalse(guard.speech_leaks(text), text)

    def test_confirming_what_the_student_said(self):
        self.assertFalse(guard.speech_leaks("Oui, x vaut -2, bravo !", "j'ai trouvé x = -2, c'est juste ?"))
        self.assertTrue(guard.speech_leaks("Non, x vaut -2.", "j'ai trouvé x = 2"))
        self.assertFalse(guard.speech_leaks("Oui, x = 2, bravo.", "j'ai trouvé x = 2 pour 2x + 3 = 7"))
        self.assertFalse(guard.speech_leaks("Oui, c'est -2.", "j'ai trouvé -2, c'est juste ?"))

    def test_the_numbers_of_the_exercise_are_not_an_answer(self):
        # "2" is in "2x + 3 = 7", but the student never said x = 2.
        self.assertTrue(guard.speech_leaks("La réponse est x = 2.", "aide-moi avec 2x + 3 = 7"))
        self.assertTrue(guard.speech_leaks("Donc x vaut 2.", "comment je résous 4x - 2 = 6 ?"))
        self.assertTrue(guard.speech_leaks("x = 3", "je bloque sur 3(x + 1) = 12"))


class OutputGuardTest(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "out.db")
        self.to_app, self.conn = [], Conn()

        async def send(msg):
            self.to_app.append(msg)

        self.s = live.RealtimeLive(send, "s1", "rt-g", self.conn)
        self.s.tools = mocks_scenario
        self.s.frame = b"jpeg"
        self.s.transcript = "dis-moi juste x"

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def feed(self, *events):
        async def go():
            for e in events:
                await self.s.on_event(e)
        asyncio.run(go())

    def test_the_model_saying_x_is_cut_and_replaced_by_a_hint(self):
        self.feed({"type": "response.output_audio.delta", "delta": "AAA"},
                  {"type": "response.output_audio_transcript.delta", "item_id": "it1", "delta": "Facile, "},
                  {"type": "response.output_audio_transcript.delta", "item_id": "it1", "delta": "x = -2 "},
                  {"type": "response.output_audio.delta", "delta": "BBB"},
                  {"type": "response.output_audio_transcript.done", "item_id": "it1", "transcript": "Facile, x = -2 donc."})
        kinds = [e["type"] for e in self.conn.sent]
        self.assertIn("response.cancel", kinds)
        self.assertIn({"type": "conversation.item.delete", "item_id": "it1"}, self.conn.sent)
        self.assertEqual([m["data"] for m in self.to_app if m["type"] == "audio"], ["AAA"])  # nothing after the cut
        self.assertIn("speech_started", [m["type"] for m in self.to_app])  # the app stops playing
        self.assertNotIn("reply_text", [m["type"] for m in self.to_app])  # the leaked words never shown
        self.feed({"type": "response.done"})
        detected = [m for m in self.to_app if m["type"] == "detected"][-1]
        self.assertEqual(detected["blocked"]["reason"], "spoken_answer")
        self.assertIn("Blocked by the Harness: the tutor was about to say the answer", detected["caption"])
        self.assertEqual(detected["hints_given"], 1)
        note = [e for e in self.conn.sent if e["type"] == "conversation.item.create"][-1]
        self.assertIn("The Harness stopped your last reply", note["item"]["content"][0]["text"])
        self.assertEqual(self.conn.sent[-1], {"type": "response.create"})
        steps = [st["tool"] for st in memory.get_traces("s1", 1)[0]["steps"]]
        self.assertIn("guard", steps)

    def test_a_hint_is_not_cut(self):
        self.feed({"type": "response.output_audio_transcript.delta", "item_id": "it2",
                   "delta": "Regarde le signe du 10 quand il change de côté. "},
                  {"type": "response.output_audio_transcript.done", "item_id": "it2",
                   "transcript": "Regarde le signe du 10 quand il change de côté."})
        self.assertNotIn("response.cancel", [e["type"] for e in self.conn.sent])
        self.assertIn("reply_text", [m["type"] for m in self.to_app])

    def test_the_solution_the_harness_allowed_is_not_cut(self):
        self.s.solution_ok = True
        self.feed({"type": "response.output_audio_transcript.delta", "item_id": "it3", "delta": "Donc x = -2 . "})
        self.assertNotIn("response.cancel", [e["type"] for e in self.conn.sent])

    def test_a_new_question_takes_the_permission_back(self):
        self.s.solution_ok = True
        self.feed({"type": "input_audio_buffer.committed"})
        self.assertFalse(self.s.solution_ok)

    def test_a_correct_check_allows_saying_the_value(self):
        async def fake(*a, **k):
            return {"reply_text": "Correct!", "detected": {"concept": "x", "mistake": None, "step": None},
                    "memory_updated": True}
        self.s.run_tool = fake
        asyncio.run(self.s._on_function_call("check_work", "c1", "{}"))
        self.assertTrue(self.s.solution_ok)


if __name__ == "__main__":
    unittest.main()
