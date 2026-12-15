"""The pedagogical controller for mode "auto": the student just talks, and the Harness decides
whether this turn is a hint, a check of the work, or a new exercise.

It reads the question (any of English, French, Darija in Arabic or Latin letters), then the student's memory:
- asks for practice ("give me an exercise", "exercice", "عطيني تمرين") -> exercise;
- asks whether the work is right ("is this right?", "c'est juste ?", "واش صحيح؟") -> check;
- asks for help ("I'm stuck", "je suis bloqué", "عاوني") -> hint;
- says nothing clear: check when the page shows a finished line (an "=" with a result), else hint.
Words, not a model call: instant, no key, and the same answer every time on stage.

After a check, `practice_nudge` offers an exercise when the same mistake keeps coming back.
"""

import re
import unicodedata

from backend.harness.wording import t

# Asking for practice, not talking about the exercise on the page ("is this exercise right?").
EXERCISE_WORDS = ("another exercise", "new exercise", "an exercise", "give me another", "another one",
                  "practice", "practise", "quiz me", "train me", "another problem", "new problem",
                  "un autre exercice", "un exercice", "nouvel exercice", "autre exercice", "entrainer",
                  "one more exercise", "more exercises", "more problems",
                  "autre probleme", "nouveau probleme", "m'entrainer", "entraine moi",
                  "tamrin", "tmrin",
                  "عطيني تمرين", "عطيني شي تمرين", "تمرين آخر", "تمرين اخر", "تمرين جديد",
                  "شي تمرين", "تمرين خور", "عطيني واحد")
CHECK_WORDS = ("check", "right", "correct", "wrong", "mistake", "good", "is it ok", "did i",
               "look ok", "looks ok", "i'm done", "im done", "i am done", "i finished",
               "verifie", "corrige", "juste", "faux", "erreur", "bon", "c'est ca", "trompe",
               "j'ai fini", "j'ai termine", "salit", "kmlt",
               "s7i7", "s7i7a", "sa7", "mzyan", "ghalet", "ghalta",
               "صحيح", "صح", "مزيان", "غالط", "خطأ", "غلط", "صحح", "راجع", "شوف")
HINT_WORDS = ("hint", "help", "stuck", "how", "where do i start", "don't know", "dont know",
              "explain", "aide", "aidez", "bloque", "indice", "comment", "explique", "je sais pas",
              "lost", "don't get", "dont get", "do not get", "next step",
              "perdu", "comprends pas", "comprend pas", "prochaine etape",
              "3awni", "3awnini", "kifach", "ma fhemtch", "mafhemtch",
              "عاوني", "مساعدة", "كيفاش", "ماعرفتش", "معرفتش", "فسر", "شرح")
NUDGE_AFTER = 3  # the same mistake this many times: offer a targeted exercise


def _plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return " " + re.sub(r"[^\w'؀-ۿ]+", " ", text).strip() + " "


def _has(text: str, words) -> str:
    """The first word or phrase heard, matched on whole words (latin) or as a part (Arabic,
    which glues the article and pronouns on: صحيحة, ماصحيحش)."""
    for w in words:
        if re.search(r"[؀-ۿ]", w):
            if w in text:
                return w
        elif f" {w} " in text:
            return w
    return ""


def _finished_line(page: str) -> bool:
    lines = [line.strip() for line in str(page or "").splitlines() if line.strip()]
    return bool(lines) and bool(re.search(r"=\s*-?[\w(]", lines[-1]))


def choose(question: str, page: str = "") -> tuple:
    """(mode, why): the mode for this turn and the reason, for the trace."""
    heard = _plain(question)
    for mode, words in (("exercise", EXERCISE_WORDS), ("check", CHECK_WORDS), ("hint", HINT_WORDS)):
        w = _has(heard, words)
        if w:
            return mode, f'heard "{w}"'
    if _finished_line(page):
        return "check", "no clear ask, and the page ends on a result"
    return "hint", "no clear ask: a hint is the safe default"


def practice_nudge(count: int) -> str:
    """A line added after a check when this mistake keeps coming back ('' otherwise)."""
    if count >= NUDGE_AFTER:
        return t("nudge", count=count)
    return ""
