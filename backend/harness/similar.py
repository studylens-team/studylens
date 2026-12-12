"""Same mistake, other words: Codex rewords a mistake each time it sees it ("sign not changed when
moving a term to the other side", "forgot to change the sign of -10 when it moves across"), and
the student may switch language. The habit ("tu refais le même piège qu'hier") must still be
recognised, so memory is matched on meaning words, not on the exact text.

Two mistakes are the same when their concepts share a meaning word and their descriptions share
at least two meaning words covering half of the shorter one (or read nearly the same). The words
come from backend/harness/course.py: accents, stop words and plural forms out, and the same idea
in English, French or Darija counted as one word.
"""

from difflib import SequenceMatcher

from backend.harness import course

MIN_SHARED = 2
MIN_OVERLAP = 0.5
NEAR_TEXT = 0.8


# Words that say how something went wrong, not what: they never make two mistakes the same.
_GENERIC = set(course._words("not forgot term step number value"))


def _words(text: str) -> set:
    return set(course._words(text))


def same_concept(a: str, b: str) -> bool:
    a, b = (a or "").strip().lower(), (b or "").strip().lower()
    return bool(a and b) and (a == b or bool(_words(a) & _words(b)))


def same_mistake(a: str, b: str) -> bool:
    a, b = (a or "").strip(), (b or "").strip()
    if not a or not b:
        return False
    if a.lower() == b.lower() or SequenceMatcher(None, a.lower(), b.lower()).ratio() >= NEAR_TEXT:
        return True
    wa, wb = _words(a), _words(b)
    shared = (wa & wb) - _GENERIC
    return len(shared) >= MIN_SHARED and len(shared) / max(1, min(len(wa), len(wb))) >= MIN_OVERLAP


def match(records, concept: str, mistake: str):
    """The record (from memory.get_records, or (concept, mistake) pairs) that is the same mistake:
    the exact one first, else the closest reworded one, else None."""
    best, best_score = None, 0.0
    for r in records:
        c, m = (r["concept"], r["mistake_type"]) if isinstance(r, dict) else r
        if c == concept and m == mistake:
            return r
        if same_concept(c, concept) and same_mistake(m, mistake):
            score = SequenceMatcher(None, m.lower(), mistake.lower()).ratio() + len(_words(m) & _words(mistake))
            if score > best_score:
                best, best_score = r, score
    return best
