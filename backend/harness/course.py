"""Course retrieval: the passages of the student's own course that fit this question.

The student uploads the teacher's course (POST /courses/upload, contracts/courses.json). On each
/ask and live turn the Harness cuts the latest course into passages, scores them against the
question, the page and the concept, and hands the best ones to check_work and write_hint inside
the question text, so the hint uses the teacher's method, words and notation. The six tool
signatures stay as agreed. The trace shows which passages were used.

Plain keyword scoring, no embeddings: no extra key, no extra call, nothing slow during the demo.
"""

import re
import unicodedata

PASSAGE_CHARS = 700     # one passage is about a paragraph
TOP = 2                 # passages handed to the tools
MAX_CONTEXT = 1500      # characters of course added to a question
MIN_SCORE = 1.0         # below this nothing in the course fits: add nothing

# The same idea in the words a student or a course may use (English, French, Darija/Arabic).
SAME_IDEA = [
    {"derivative", "derivatives", "derive", "differentiate", "derivee", "derivees", "deriver",
     "مشتقة", "اشتقاق"},
    {"product", "produit", "uv", "جداء"},
    {"quotient", "fraction", "خارج"},
    {"chain", "composee", "composition", "مركبة"},
    {"power", "puissance", "exponent", "قوة"},
    {"equation", "equations", "معادلة"},
    {"solve", "solving", "resoudre", "resolution", "resous", "حل"},
    {"move", "moving", "moves", "moved", "across", "passer", "passe", "passant", "transposer", "other",
     "autre", "membre", "side", "cote", "نقل"},
    {"change", "changed", "changes", "changing", "changer", "changement", "inverse", "inverser",
     "flip", "flipped", "switch", "تغيير"},
    {"not", "pas", "forgot", "forget", "forgotten", "oublie", "oublier", "without", "sans", "missing",
     "manque", "نسيت"},
    {"distribute", "distribution", "distributivity", "developper", "expand", "توزيع", "نشر"},
    {"sign", "signe", "minus", "moins", "إشارة"},
    {"limit", "limits", "limite", "limites", "نهاية"},
    {"function", "fonction", "دالة"},
    {"tangent", "tangente", "مماس"},
    {"loop", "boucle", "for", "while"},
    {"variable", "variables"},
]
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "is", "it", "this", "that", "i", "my",
    "me", "what", "how", "why", "do", "does", "can", "you", "for", "with", "be", "are", "step",
    "le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "est", "je", "mon", "ma", "que",
    "qui", "quoi", "comment", "pourquoi", "pour", "avec", "dans", "sur", "ce", "cette", "etape",
    "في", "من", "على", "واش", "كيفاش", "علاش", "هاد", "هادي",
}
_GROUP = {w: i for i, group in enumerate(SAME_IDEA) for w in group}


def _words(text: str) -> list:
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    out = []
    for w in re.findall(r"[a-z]{2,}|[؀-ۿ]{2,}|[a-z]'", text):
        if w.startswith("ال") and len(w) > 4:
            w = w[2:]  # Arabic article: المعادلة and معادلة are the same word
        if w in STOPWORDS:
            continue
        out.append(f"#{_GROUP[w]}" if w in _GROUP else w)
    return out


def _heading_only(block: str) -> bool:
    return all(line.lstrip().startswith("#") for line in block.splitlines() if line.strip())


def passages(text: str) -> list:
    """The course cut at headings (a line starting with #) and blank lines; paragraphs of one
    section are kept together up to PASSAGE_CHARS, and a long block is split near that size."""
    blocks = []
    for section in re.split(r"\n(?=\s*#)", str(text or "")):
        current = ""
        for para in re.split(r"\n\s*\n", section):
            para = para.strip()
            if not para:
                continue
            # a heading alone is no passage: it stays with the paragraph under it
            if current and not _heading_only(current) and len(current) + len(para) > PASSAGE_CHARS:
                blocks.append(current)
                current = ""
            current = f"{current}\n\n{para}" if current else para
            while len(current) > PASSAGE_CHARS * 1.5:
                cut = current.rfind(". ", 0, PASSAGE_CHARS) + 1 or PASSAGE_CHARS
                blocks.append(current[:cut].strip())
                current = current[cut:].strip()
        if current:
            blocks.append(current)
    return blocks


def find(course_text: str, *queries: str, top: int = TOP) -> list:
    """The best passages for the question, best first; [] when nothing fits."""
    wanted = {}
    for i, q in enumerate(queries):
        for w in _words(q):
            # the question and the concept weigh more than the page's own symbols
            wanted[w] = max(wanted.get(w, 0), 2.0 if i != 1 else 1.0)
    if not wanted:
        return []
    scored = []
    for n, block in enumerate(passages(course_text)):
        have = set(_words(block))
        score = sum(weight for w, weight in wanted.items() if w in have)
        if score >= MIN_SCORE:
            scored.append((score, -n, block))
    scored.sort(reverse=True)
    return [block for _, _, block in scored[:top]]


def with_course(question: str, found: list, title: str = "Course") -> str:
    """The question as the tools get it: the student's words, then the course passages,
    marked as context so the tutor still answers in the language of the question."""
    if not found:
        return question
    text = "\n...\n".join(found)[:MAX_CONTEXT]
    return (f"{question}\n\n(Context, not the student's words: passages from the teacher's course "
            f'"{title}". Follow its method, vocabulary and notation. Never give the answer.)\n'
            f"---\n{text}\n---")


def for_exercise(concept: str, found: list, title: str = "Course") -> str:
    """The concept as new_exercise gets it, with the course passages that fit, so the exercise
    uses the teacher's method and notation. The exercise still needs its expected answer, so
    this note doesn't say "never give the answer" (that answer stays on the server)."""
    if not found:
        return concept
    text = "\n...\n".join(found)[:MAX_CONTEXT]
    return (f"{concept}\n\n(Context: passages from the teacher's course \"{title}\". Write the "
            f"exercise in its method, vocabulary and notation, at the same level.)\n---\n{text}\n---")
