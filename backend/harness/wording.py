"""What the Harness says on /ask and POST /exercises, in English or French.

French is the default (Adam, Dec 12 18:18: everything the tutor says is in French): the
language comes from the student's settings (contracts/settings.json, default "French").
Live mode keeps the English texts: the Realtime model says them again in its own words, in the
language set for the session (backend/live.py).

`LANG` holds the language of the turn under way, like the trace does; "en" outside a turn.
"""

import contextvars

LANG = contextvars.ContextVar("studylens_lang", default="en")
FRENCH_NAMES = ("french", "francais", "français", "fr")

TEXTS = {
    "en": {
        "fallback": "I couldn't see the page clearly, can you hold it closer?",
        "unclear": ("Something in your work doesn't look right, but I couldn't tell which step. "
                    "Can you point at the step you're unsure about and ask me again?"),
        "looks_right": "Looks right to me. Keep going.",
        "slip": "Small slip in {where}: {mistake}. Fix it and carry on.",
        "habit": ("Careful, you're falling into exactly the same trap as {when}: {mistake}. "
                  "That's {times} times now. Let's fix it for good: try {where} again."),
        "pause": "Let's pause on {where}: {mistake}. {principle} Then try that step again.",
        "mastered": "Correct! That's {streak} in a row, you've mastered {concept}.",
        "streak": "Correct, well done. {streak} in a row on {concept}, {left} more to master it.",
        "no_weak": "No weak spots yet. Ask me to check your work first.",
        "practise": "Here's one to practise {mistake}: {exercise}",
        "third_hint": " That was your third hint. If you're still stuck, ask me again and I'll show you the solution.",
        "last_hint": " That was your last hint ({n} of {n}). If you're still stuck, ask me again and I'll show you the solution.",
        "solution_3": "You've had three hints, so let's go through it together. ",
        "solution_n": "You've had {n} hints, so let's go through it together. ",
        "solution_1": "You've had your hint, so let's go through it together. ",
        "blocked_early": "I won't give you the answer yet: let's find it together first. ",
        "blocked_off": "Your parent or teacher asked me to help you find it yourself, so here's a hint. ",
        "solution_fallback": "Tell me which step you're on, and I'll show you how to do it, one step at a time.",
        "step": "step {n}",
        "last_step": "your last step",
        "today": "earlier today", "yesterday": "yesterday", "last_time": "last time",
        "recall_caption": "Reminder: {mistake} ({when})",
        "course_cite": " As in your course: {line}",
        "recall_say": "Before we start: {when} you made this mistake: {mistake}. Watch out for that trap today. ",
        "safe_mistake": "Look again at {where}. Which rule fits here, and did you apply all of it?",
        "safe_plain": "Look again at {where}. What rule do you need, and what does each part give you?",
        "nudge": " That's {count} times with this one. Say \"exercise\" and I'll give you one made for it.",
        "numbers": {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"},
    },
    "fr": {
        "fallback": "Je n'ai pas bien vu la page, tu peux la rapprocher ?",
        "unclear": ("Quelque chose ne va pas dans ton travail, mais je n'ai pas trouvé à quelle étape. "
                    "Montre-moi l'étape qui te fait douter et redemande-moi."),
        "looks_right": "Ça me paraît juste. Continue.",
        "slip": "Petite erreur d'inattention à {where} : {mistake}. Corrige et continue.",
        "habit": ("Attention, c'est exactement le même piège que {when} : {mistake}. "
                  "Ça fait {times} fois. Réglons-le pour de bon : refais {where}."),
        "pause": "Arrêtons-nous sur {where} : {mistake}. {principle} Puis refais cette étape.",
        "mastered": "Juste ! {streak} d'affilée, tu maîtrises {concept}.",
        "streak": "Juste, bravo. {streak} d'affilée sur {concept}, encore {left} pour le maîtriser.",
        "no_weak": "Pas encore de point faible. Demande-moi d'abord de vérifier ton travail.",
        "practise": "Voici un exercice pour travailler {mistake} : {exercise}",
        "third_hint": " C'était ton troisième indice. Si tu bloques encore, redemande-moi et je te montrerai la solution.",
        "last_hint": " C'était ton dernier indice ({n} sur {n}). Si tu bloques encore, redemande-moi et je te montrerai la solution.",
        "solution_3": "Tu as eu trois indices, alors faisons-le ensemble. ",
        "solution_n": "Tu as eu {n} indices, alors faisons-le ensemble. ",
        "solution_1": "Tu as eu ton indice, alors faisons-le ensemble. ",
        "blocked_early": "Je ne te donne pas encore la réponse : cherchons-la d'abord ensemble. ",
        "blocked_off": "Ton parent ou ton prof m'a demandé de t'aider à la trouver toi-même, alors voici un indice. ",
        "solution_fallback": "Dis-moi à quelle étape tu es, et je te montre comment faire, une étape à la fois.",
        "step": "l'étape {n}",
        "last_step": "ta dernière étape",
        "today": "tout à l'heure", "yesterday": "hier", "last_time": "la dernière fois",
        "recall_caption": "Rappel : {mistake} ({when})",
        "course_cite": " Comme dans ton cours : {line}",
        "recall_say": "Avant de commencer : {when}, tu as fait cette erreur : {mistake}. Fais attention à ce piège aujourd'hui. ",
        "safe_mistake": "Regarde encore {where}. Quelle règle s'applique ici, et l'as-tu appliquée en entier ?",
        "safe_plain": "Regarde encore {where}. De quelle règle as-tu besoin, et que donne chaque partie ?",
        "nudge": " Ça fait {count} fois avec celle-ci. Dis « exercice » et je t'en donne un fait pour ça.",
        "numbers": {1: "un", 2: "deux", 3: "trois", 4: "quatre", 5: "cinq"},
    },
}
# The language line added to the question the tools get, so Codex writes what the student hears
# (the hint, the mistake) in the same language as the rest of the reply.
TOOL_NOTE = {"fr": "(The tutor speaks French: write everything the student will hear in French.)"}


def lang_of(settings: dict = None) -> str:
    language = str((settings or {}).get("language") or "").strip().lower()
    return "fr" if language in FRENCH_NAMES else "en"


def t(key: str, **kw) -> str:
    text = TEXTS[LANG.get()][key]
    return text.format(**kw) if kw else text


def number(n: int) -> str:
    return TEXTS[LANG.get()]["numbers"].get(n, str(n))


def for_tools(question: str) -> str:
    note = TOOL_NOTE.get(LANG.get())
    return f"{question}\n\n{note}" if note else question
