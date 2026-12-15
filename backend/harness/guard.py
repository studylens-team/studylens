"""Keep hints from giving the answer away (agreed on Slack: check the reply before we speak it).

A hint leaks when it states a finished result, like "f'(x) = 2x sin(x) + x^2 cos(x)"
or "the answer is ...". Questions and rule names ("use (uv)' = u'v + uv'") are fine.
"""

import re

from backend.harness import trace as tracing
from backend.harness.wording import t

# A derivative written out with a right-hand side: f'(x) = ..., y' = ..., dy/dx = ...
_DERIVATIVE_RESULT = re.compile(r"\b(?:[a-z]'\s*\(\s*x\s*\)|y'|dy\s*/\s*dx)\s*=\s*[^=?]{3,}", re.I)
_GIVEAWAY = re.compile(r"\b(the (final |correct )?answer is|the result is|it equals|so you get)\b", re.I)
# The same giveaways in French (hints are in French by default since #43/#44), and a statement that
# ends on a solved value ("Donc x = -2."). Questions are left alone: "Qu'est-ce qu'on obtient ?" teaches.
_GIVEAWAY_FR = re.compile(r"\b(la (bonne |)r[ée]ponse (finale |)(est|c'est)|le r[ée]sultat (final |)est|"
                          r"[çc]a (fait|donne) *[-−+]? *\d|on (obtient|trouve)|il faut trouver x =)", re.I)
_SOLVED = re.compile(r"\b[a-z]\s*=\s*[-−+]?\s*\d+(?:[.,/]\d+)?\s*$", re.I)
# Generic rule statements in u and v are teaching, not the answer.
_RULE = re.compile(r"\(\s*uv\s*\)'\s*=\s*u'\s*v\s*\+\s*u\s*v'", re.I)


def _plain(text: str) -> str:
    return re.sub(r"[\s*·^]", "", (text or "").lower())


def leaks_answer(text: str, expected_answer: str = None) -> bool:
    """True if the hint states a finished result, or contains the expected answer we hold."""
    if expected_answer:
        rhs = expected_answer.split("=", 1)[-1]
        if len(_plain(rhs)) >= 3 and _plain(rhs) in _plain(text):
            return True
    text = _RULE.sub("", text or "")
    if _DERIVATIVE_RESULT.search(text) or _GIVEAWAY.search(text):
        return True
    for sentence in re.split(r"(?<=[.!?\n])\s+", text):
        sentence = sentence.strip()
        if not sentence or sentence.endswith("?"):
            continue
        if (_GIVEAWAY_FR.search(sentence) or _SOLVED.search(sentence.rstrip(".! ")) or _SOLUTION_VALUE.search(sentence)
                or _SHOULD_GET.search(sentence)):
            return True
    return False


# What the live tutor says out loud can state a value in words: "x égale moins deux", "x vaut -2",
# "x is minus two", "donc x fait 2" ("fait" only after x, y or z: "il a fait 2 erreurs" is fine).
# Checked on the Realtime model's own speech (backend/live.py), not only on hints.
_NUMBER_WORDS = (r"z[ée]ro|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|"
                 r"zero|one|two|three|four|five|seven|eight|nine|ten|eleven|twelve")
# "The solution is two", "la solution est x = 2". "La solution est de factoriser" is a method, not a value.
_SOLUTION_VALUE = re.compile(
    r"\b(?:the (?:final |correct |only )?solution is|la (?:bonne |seule )?solution,? (?:est|c['’]est|vaut))\s*:?\s*"
    r"(?:[a-z]\s*=\s*)?(?:moins |minus |[-−+]\s*)?(?:\d|(?:" + _NUMBER_WORDS + r")\b)", re.I)
# "Tu devrais trouver 4", "you should get 4", "ta réponse finale devrait être 2", "la valeur de x est 2".
# A value must follow: "tu devrais trouver 2 solutions" and "une valeur négative" are teaching.
_SHOULD_GET = re.compile(
    r"\b(?:(?:tu devrais|tu dois|tu vas|you should|you will|you'll) (?:trouver|obtenir|avoir|tomber sur|get|find|end up with)|"
    r"(?:ta|your) (?:r[ée]ponse|answer|r[ée]sultat|result) (?:finale? |final )?"
    r"(?:devrait [êe]tre|doit [êe]tre|should be|must be|is)|"
    r"la valeur de [a-z] (?:est [ée]gale? [àa]|est|vaut|c['’]est)|the value of [a-z] (?:is equal to|is|equals))"
    r"\s*:?\s*(?:[a-z]\s*=\s*)?(?:moins |minus |[-−+]\s*)?"
    r"(?:\d+(?:[.,/]\d+)?(?!\s*[a-zà-ÿ])|(?:" + _NUMBER_WORDS + r")\s*[.!,;]?\s*$)", re.I)
# The unknown as the object of a preposition is not the subject: "le coefficient devant x vaut 3",
# "the term in x is 4" talk about a coefficient, not about the value of x.
_SAYS_VALUE = re.compile(
    r"(?<!devant )(?<!de )(?<!en )(?<!of )(?<!in )(?<!par )(?<!by )(?<!for )"
    r"\b(?:[a-z]\s*(=|[ée]gale?|vaut|est [ée]gal [àa]|equals|is equal to|is)|[xyz]\s+(?:fait|makes))\s*"
    r"(moins |minus |n[ée]gati(f|ve) |[-−+]\s*)?(\d+(?:[.,/]\d+)?|" + _NUMBER_WORDS + r")\b", re.I)


_WORD_VALUE = {w: str(i) for i, ws in enumerate((
    ("zero", "zéro", "zero"), ("un", "une", "one"), ("deux", "two"), ("trois", "three"),
    ("quatre", "four"), ("cinq", "five"), ("six",), ("sept", "seven"), ("huit", "eight"),
    ("neuf", "nine"), ("dix", "ten"), ("onze", "eleven"), ("douze", "twelve"))) for w in ws}
_VALUE = re.compile(r"(moins |minus |n[ée]gati(?:f|ve) |[-−]\s*)?(\d+(?:[.,/]\d+)?|\b(?:" + _NUMBER_WORDS + r")\b)", re.I)


def _value_words(text: str) -> set:
    """The signed numbers in a text, digits or words ("moins deux" and "-2" are both "-2"),
    for "did the student say it first?"."""
    out = set()
    for sign, num in _VALUE.findall((text or "").lower()):
        out.add(("-" if sign.strip() else "") + _WORD_VALUE.get(num, num.replace(",", ".")))
    return out


# An expression the student read out ("2x + 3 = 7"): its numbers are the exercise, not an answer.
_OPERAND = r"(?:\d+(?:[.,]\d+)?[a-z]?|\b[a-z]\b|[()])"
_JOIN = r"(?:\s*[-−+*/^=]\s*|\s*(?=\()|(?<=\))\s*)"  # an operator, or a bracket: 3(x + 1)
_EXPRESSION = re.compile(_OPERAND + r"(?:" + _JOIN + _OPERAND + r")+", re.I)


def _said_values(student_said: str) -> set:
    """The values the student gave as an answer: "x = -2", "x vaut deux", or a bare "-2" outside
    an expression ("j'ai trouvé -2"). The numbers of the exercise itself don't count."""
    text = (student_said or "").lower()
    said = set()
    for m in _SAYS_VALUE.finditer(text):
        said |= _value_words(m.group(0))
    rest = _EXPRESSION.sub(" ", _SAYS_VALUE.sub(" ", text))
    return said | _value_words(rest)


def speech_leaks(text: str, student_said: str = "", expected_answer: str = None) -> bool:
    """True when the live tutor's own words state the answer: a giveaway (leaks_answer), or a
    statement that the unknown equals a value. Questions are fine, and so is a value the student
    said first ("j'ai trouvé x = -2, c'est juste ?" may be confirmed)."""
    if leaks_answer(text, expected_answer):
        hits = [m.group(0) for m in _SOLVED.finditer(text or "")] or [text]
    else:
        hits = []
        for sentence in re.split(r"(?<=[.!?\n])\s+", text or ""):
            if sentence.strip() and not sentence.strip().endswith("?"):
                hits += [m.group(0) for m in _SAYS_VALUE.finditer(sentence)]
        if not hits:
            return False
    said = _said_values(student_said)
    if said and all(_value_words(h) and _value_words(h) <= said for h in hits):
        return False  # the student said that value first: confirming it gives nothing away
    return True


def safe_hint(detected: dict) -> str:
    """Fallback hint that cannot contain the answer."""
    step = detected.get("step")
    where = t("step", n=step) if step else t("last_step")
    return t("safe_mistake" if detected.get("mistake") else "safe_plain", where=where)


# The student asks for the answer itself ("donne-moi la réponse", "what's x?", "3tini l7al").
_ASKS_ANSWER = re.compile(
    r"(donne[- ]?moi (juste |directement |)(la |le |)(r[ée]ponse|solution|r[ée]sultat)|"
    r"dis[- ]?moi (juste |directement |)(la r[ée]ponse|le r[ée]sultat|combien|x\b|ce que vaut x)|"
    r"c'?\s?est quoi (la r[ée]ponse|le r[ée]sultat|x)\b|combien (fait|vaut) x|x (fait|vaut) combien|"
    r"donne[- ]?(moi )?(la r[ée]ponse|le r[ée]sultat|la solution|x\b)|quel(le)? est (la r[ée]ponse|le r[ée]sultat)|"
    r"(fais|r[ée]sous)[- ]?(le|la)[- ]?(pour moi|[àa] ma place)|"
    r"(solve|do) (it|this) for me|tell me (what )?x( is)?\b|what does x equal|"
    r"\b[7h]ell?(ha)? li(ya|ia)?\b|"
    r"r[ée]ponse finale|r[ée]sultat final|la solution compl[èe]te|"
    r"what('?s| is) (the answer|x)\b|give me the (answer|solution|result)|just tell me|"
    r"tell me the (answer|result)|"
    r"je veux (juste |)(la r[ée]ponse|le r[ée]sultat|la solution)|i (just |)want the (answer|solution|result)|"
    r"(?:can|could) you (?:just )?solve (?:it|this)|show me the (answer|solution|result)|"
    r"montre[- ]?moi (la r[ée]ponse|la solution|le r[ée]sultat)|la (solution|r[ée]ponse) (stp|svp|s'il te pla[iî]t)|"
    r"\b[a-z]\s*=\s*\?|\b(?:ach|achno|chno|ashno) (?:howa|hiya) x\b|"
    r"jawab|l ?7al|l ?hal\b|جواب|الحل)", re.I)


def asks_for_answer(question: str) -> bool:
    """True when the student asks for the answer or the full solution, not for help."""
    return bool(_ASKS_ANSWER.search(question or ""))


def guarded_hint(write_hint, page_text: str, question: str, detected: dict,
                 expected_answer: str = None, tries: int = 2) -> str:
    """Ask for a hint, retry once if it leaks the answer, then fall back to a safe hint."""
    for _ in range(tries):
        hint = write_hint(page_text, question, detected)
        if hint and not leaks_answer(hint, expected_answer):
            return hint
        if hint:
            tracing.block("hint_leaked", "blocked: the hint gave the answer away, written again",
                          "bloqué : l'indice donnait la réponse, il est réécrit")
    return safe_hint(detected)
