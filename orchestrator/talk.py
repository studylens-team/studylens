"""The platform's conversational orchestrator: the student talks, the Harness does the rest.

No dashboard to fill in, no form: one sentence ("j'ai un examen d'algèbre le 20 décembre",
"où j'en suis ?", "fais-moi un QCM sur ma lacune", "aide-moi sur 3(x-4)+2=5x-6") becomes an
action on the shared data, and the reply comes with a *card* the screen draws by itself
(concept map, plan, quiz, trace...). Progress is never typed: it is measured from the evidence
(orchestrator/evidence.py).

Every turn goes through the Harness: the route is decided by code, a maths question goes to the
Maths sub-agent through the same hint ladder and guard as the glasses, every reply is checked
by the output guard, and the turn is written to the trace. The system proposes; it never
launches a QCM or an exercise without a yes.
"""

import os
import re
from datetime import date, timedelta

from orchestrator import evidence, summary
from orchestrator.agents import registry
from orchestrator.evidence import norm

from backend.harness import memory
from backend.harness import trace as tracing
from backend.harness.guard import speech_leaks

MONTHS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
          "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12,
          "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
          "august": 8, "september": 9, "october": 10, "november": 11, "december": 12}
# Short forms a student types: "20 dec", "jan 5th", "le 3 fevr". Longest first in the pattern.
MONTHS.update({"janv": 1, "jan": 1, "fevr": 2, "fev": 2, "feb": 2, "mar": 3, "apr": 4, "avr": 4, "jun": 6,
               "juil": 7, "jul": 7, "aug": 8, "sept": 9, "sep": 9, "oct": 10, "nov": 11, "dec": 12})
_MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\.?"
WEEKDAYS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6,
            "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6}
LETTERS = "ABCD"

SUGGESTIONS = ["Où j'en suis ?", "Qu'est-ce que je dois réviser ?", "Fais-moi un QCM sur ma lacune",
               "Résume ma dernière séance", "Pourquoi tu ne me donnes pas la réponse ?"]


def use_mocks() -> bool:
    return os.getenv("USE_MOCKS", "1") == "1"


def _session(student_id: str) -> str:
    return "talk-" + date.today().strftime("%Y%m%d")


def _has(text: str, *words) -> bool:
    return any(re.search(r"\b" + w, text) for w in words)


def _count(n: int, word: str) -> str:
    """French counts: 0 and 1 take the singular ("1 lacune", "0 lacune"), 2 and more the plural."""
    return f"{n} {word}" + ("s" if n >= 2 else "")


def _days(n: int) -> str:
    return _count(n, "jour")


def _when(days: int) -> str:
    """"aujourd'hui", "demain" or "dans 5 jours", for an exam."""
    return "aujourd'hui" if days == 0 else "demain" if days == 1 else f"dans {_days(days)}"


# --- StudyForge access ------------------------------------------------------------------------

def _db():
    from app.database import SessionLocal
    return SessionLocal()


def _modules(student_id: str) -> list:
    from app.models import Module
    with _db() as db:
        return db.query(Module).filter(Module.user_id == student_id).order_by(Module.id).all()


def _module(student_id: str, text: str = ""):
    """The module the student names, else the current one, else the latest."""
    mods = _modules(student_id)
    if not mods:
        return None
    for m in mods:
        if norm(m.title) and norm(m.title) in text:
            evidence.set_state(student_id, "current_module", m.id)
            return m
    cur = evidence.current_module(student_id)
    for m in mods:
        if m.id == cur:
            return m
    return mods[-1]


def _exams(student_id: str) -> list:
    from app.models import Exam, Module
    today = date.today()
    with _db() as db:
        rows = (db.query(Exam, Module.title).join(Module, Module.id == Exam.module_id)
                .filter(Exam.user_id == student_id, Exam.exam_date >= today).order_by(Exam.exam_date).all())
    return [{"id": e.id, "title": e.title, "module_id": e.module_id, "module": t,
             "date": e.exam_date.isoformat(), "days": (e.exam_date - today).days} for e, t in rows]


def _chunks(student_id: str, module_id: int) -> list:
    from app.models import Chunk, Document
    with _db() as db:
        return (db.query(Chunk).join(Document, Chunk.document_id == Document.id)
                .filter(Document.module_id == module_id, Document.user_id == student_id,
                        Chunk.content.isnot(None), Chunk.content != "").order_by(Chunk.id).all())


# --- the overview every reply carries (the side panel updates itself) --------------------------

def overview(student_id: str) -> dict:
    cmap = evidence.concept_map(student_id)
    mod = _module(student_id)
    return {"student_id": student_id, "stats": evidence.stats(student_id), "concepts": cmap[:30],
            "exams": _exams(student_id)[:3],
            "module": {"id": mod.id, "title": mod.title} if mod else None,
            "modules": [{"id": m.id, "title": m.title} for m in _modules(student_id)],
            "last_session": (summary.latest(student_id, 1) or [None])[0],
            "trace": memory.get_traces(student_id, 6)}


# --- date parsing for "examen le 20 décembre" ------------------------------------------------

def parse_date(text: str, today: date = None):
    today = today or date.today()
    if "apres-demain" in text or "apres demain" in text:
        return today + timedelta(days=2)
    if re.search(r"\b(?:demain|tomorrow)\b", text):  # not "le lendemain"
        return today + timedelta(days=1)
    m = re.search(r"\b(?:dans|in) (\d{1,3}) (jours?|semaines?|days?|weeks?)\b", text)
    if m:
        n = int(m.group(1)) * (7 if m.group(2).startswith(("semaine", "week")) else 1)
        return today + timedelta(days=n)
    # 20/12, 20-12, 20/12/2026 or 20.12.2026; a lone "1.5" is a number, not the 1st of May.
    m = (re.search(r"\b(\d{1,2})([/-])(\d{1,2})(?:\2(\d{2,4}))?\b", text)
         or re.search(r"\b(\d{1,2})(\.)(\d{1,2})\.(\d{2,4})\b", text))
    if m:
        d, mo = int(m.group(1)), int(m.group(3))
        y = int(m.group(4)) if m.group(4) else today.year
        y = y + 2000 if y < 100 else y
        try:
            got = date(y, mo, d)
            return got if got >= today or m.group(4) else date(y + 1, mo, d)
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})(?:er|st|nd|rd|th)? (?:of )?" + _MONTH + r"(?!\w)", text)  # "20 dec", "20th of december"
    if m:
        d, mo = int(m.group(1)), MONTHS[m.group(2)]
        try:
            got = date(today.year, mo, d)
        except ValueError:
            return None
        return got if got >= today else date(today.year + 1, mo, d)
    m = re.search(r"\b" + _MONTH + r" (?:the )?(\d{1,2})(?:st|nd|rd|th)?\b", text)  # "december 20", "jan 5th"
    if m:
        mo, d = MONTHS[m.group(1)], int(m.group(2))
        try:
            got = date(today.year, mo, d)
        except ValueError:
            return None
        return got if got >= today else date(today.year + 1, mo, d)
    for name, wd in WEEKDAYS.items():
        if re.search(r"\b" + name, text):
            ahead = (wd - today.weekday()) % 7 or 7
            return today + timedelta(days=ahead)
    return None


# --- the Maths sub-agent on typed or spoken work (no camera on the computer) -------------------

class _TypedPage:
    """The glasses' tools, with the page read from what the student said instead of a photo."""

    def __init__(self, tools, page: str):
        self._tools, self._page = tools, page

    def read_photo(self, photo):
        return self._page

    def __getattr__(self, name):
        return getattr(self._tools, name)


EQUATION = re.compile(r"[0-9x)]\s*[=+\-*/^]\s*[0-9x(]")


def _maths(student_id: str, text_raw: str, mode: str) -> dict:
    """The exercise the student read out stays the page of the next turns ("dis-moi juste x" is about it)."""
    from backend.harness import flow
    from backend.tools import mocks_scenario
    if EQUATION.search(text_raw):
        evidence.set_state(student_id, "typed_page", text_raw)
    page = evidence.get_state(student_id, "typed_page") or text_raw
    base = mocks_scenario if use_mocks() else flow._tools(False)  # demo: the scripted equation scenario
    tools = _TypedPage(base, page)
    return flow.live_turn(mode, b"typed", text_raw, student_id, _session(student_id), use_mocks(), tools=tools)


# --- the router -------------------------------------------------------------------------------

def handle(student_id: str, text_raw: str) -> dict:
    text = norm(text_raw)
    from backend.harness import wording
    lang = wording.lang_of(memory.get_settings(student_id))
    trace = tracing.Trace(student_id, _session(student_id), "plateforme (voix)", "talk", lang)
    token = tracing.CURRENT.set(trace)
    lang_token = wording.LANG.set(lang)  # the Harness' own sentences in the tutor's language
    try:
        out = _route(student_id, text, text_raw.strip(), trace)
    finally:
        tracing.CURRENT.reset(token)
        wording.LANG.reset(lang_token)
    # Output guard on every reply, like the glasses' voice: a reply that states the answer never goes out.
    expected = memory.last_expected_answer(student_id)
    if out.get("agent") == "maths" and speech_leaks(out["reply"], text_raw, expected):
        tracing.CURRENT.set(trace)
        tracing.block("speech_leaked", "blocked: the reply gave the answer away",
                      "bloqué : la réponse était donnée trop tôt")
        out["reply"] = "Je ne peux pas te donner la réponse directement. Dis-moi ta dernière étape, on regarde ensemble."
        out["blocked"] = trace.blocked
    if out.get("save_trace", True):
        try:
            memory.save_trace(trace, out["reply"])
        except Exception:
            pass
    out.setdefault("suggestions", SUGGESTIONS[:3])
    out["decision"] = trace.decision
    out["overview"] = overview(student_id)
    return out


def _route(student_id: str, text: str, raw: str, trace) -> dict:
    decide = tracing.decide
    pending = evidence.get_state(student_id, "pending")
    active = evidence.get_state(student_id, "active_quiz")

    # 1. A quiz is running: the student answers by voice ("B", "réponse c", or the option's words).
    if active and not _has(text, "stop", "arrete", "annule"):
        choice = _quiz_choice(text, active)
        if choice is not None:
            return _quiz_answer(student_id, active, choice)
    if active and _has(text, "stop", "arrete", "annule"):
        evidence.set_state(student_id, "active_quiz", None)
        decide("stop the quiz (nothing counted)", "arrêter le QCM (rien n'est compté)")
        return {"reply": "QCM arrêté. Rien n'est compté.", "card": None}

    # 2. A proposal is waiting for a yes.
    if pending and re.match(r"^(oui|ok|okay|d'?accord|vas[- ]y|go|yes|carrement|allons[- ]y|bien sur|parfait|ouais)\b", text):
        evidence.set_state(student_id, "pending", None)
        decide(f"the student said yes: {pending['label']}", f"l'élève a dit oui : {pending['label']}")
        if pending["action"] == "quiz":
            return _quiz_start(student_id, pending.get("concept"), pending.get("module_id"))
        if pending["action"] == "exercise":
            return _exercise(student_id)
    if pending and re.match(r"^(non|pas maintenant|plus tard|no)\b", text):
        evidence.set_state(student_id, "pending", None)
        decide("the student said no: nothing launched", "l'élève a dit non : rien n'est lancé")
        return {"reply": "D'accord, je le garde pour plus tard.", "card": None}

    # 3. Intents, decided by code.
    create = _has(text, "cree", "creer", "ajoute", "nouveau", "nouvelle", "create", "add a", "new module", "new subject")
    if create and _has(text, "module", "matiere", "subject"):
        return _create_module(student_id, raw)
    if _has(text, "examen", "exam", "ds ", "controle", "partiel") and parse_date(text):
        return _create_exam(student_id, text, raw)
    if _has(text, "examen", "exam") and _has(text, "quand", "combien", "when", "how many", "how long", "reste"):
        return _next_exam(student_id)
    if _has(text, "cours", "pdf", "document", "chapitre") and _has(text, "ajout", "envoi", "voici", "upload", "charge", "mettre", "met ",
                                                                         "here is", "here's", "add", "send", "attach"):
        decide("ask for the course file (the only thing to drop)", "demander le fichier du cours")
        mod = _module(student_id, text)
        return {"reply": "Dépose ton cours ici (PDF, photo ou texte). Je le lis, j'extrais la méthode du prof, "
                         "et le tuteur des lunettes la suivra.", "card": {"type": "upload",
                "data": {"module": {"id": mod.id, "title": mod.title} if mod else None}}}
    if _has(text, "qcm", "quiz", "teste", "interroge", "test ") or text.startswith("test"):
        target = _target_concept(student_id, text)
        return _quiz_start(student_id, target, None)
    if _has(text, "derniere seance", "derniere erreur", "last session", "last mistake",
            "resume", "seance d'hier", "hier", "bilan de seance", "fin de seance"):
        return _last_session(student_id)
    stuck = _has(text, "je bloque", "bloque sur", "je suis bloque", "suis bloque")  # the student is stuck: maths help
    if _has(text, "harness", "trace", "decision", "orchestrat") or ("bloque" in text and not stuck):
        decide("show the Harness trace", "montrer la trace du Harness")
        return {"reply": "Voici ce que le Harness a décidé sur tes derniers échanges, outil par outil.",
                "card": {"type": "trace", "data": memory.get_traces(student_id, 8)}, "save_trace": False}
    if _has(text, "pourquoi tu", "science", "recherche", "article", "pedagog", "methode du tuteur", "comment tu m'aides",
            "why don't you", "why won't you", "why do you not", "how do you help", "your method"):
        decide("explain the research behind the tutor", "expliquer la recherche derrière le tuteur")
        return {"reply": "Je ne te donne pas la réponse parce que la recherche montre qu'on apprend en cherchant, "
                         "avec une aide qui diminue. Une IA sans garde-fou fait mieux réussir l'entraînement "
                         "mais moins bien l'examen (Bastani et al., PNAS 2025). Voici les principes que je suis.",
                "card": {"type": "research", "data": {"research": registry.RESEARCH,
                                                      "connectors": registry.CONNECTORS}}}
    settings_word = _has(text, "indice", "solution", "langue", "reglage", "parent", "hint", "language", "setting")
    settings_value = re.search(r"\d", text) or _has(text, "desactiv", "coupe", "active", "anglais", "francais", "reglage",
                                                    "turn off", "turn on", "disable", "enable", "allow", "english", "french")
    # "parle-moi en anglais", "le tuteur parle français", "speak english"
    speak = _has(text, r"(?:parle|parler|speak)(?:[- ]?moi| to me)?(?: en| in)? (?:anglais|francais|english|french)")
    if (settings_word and settings_value) or speak:
        return _settings(student_id, text)
    if _has(text, "lunette", "live", "camera", "ray-ban", "rayban"):
        decide("explain how to start a glasses session", "expliquer comment lancer une séance lunettes")
        gaps = evidence.gaps(student_id)
        return {"reply": "Mets tes lunettes et commence à écrire : le Live démarre seul. "
                         + (f"Je te rappellerai ta lacune « {gaps[0]['concept']} » une seule fois au début. " if gaps else "")
                         + "À la fin, le résumé de séance arrive ici tout seul.",
                "card": {"type": "glasses", "data": {"gaps": gaps[:3], "live_test": "/live/test"}}}
    if _has(text, "reviser", "revision", "lacune", "faible", "travailler", "planning", "plan ", "priorit", "quoi faire",
            "review", "revise", "study plan", "weak spot", "what should i"):
        return _plan(student_id, text)
    if _has(text, "progres", "ou j'en suis", "ou j en suis", "ou en suis", "niveau", "maitris", "carte", "stat", "xp",
            "comment je m'en sors", "avancement", "bilan", "suivi", "where am i", "how am i doing", "my progress"):
        return _progress(student_id)
    if _maths_like(text):
        mode = "check" if _has(text, "j'ai trouve", "j ai trouve", "verifie", "c'est juste", "est-ce juste", "correct", "corrige") else "hint"
        decide(f"send to the Maths sub-agent ({mode})", f"envoyer au sous-agent Maths ({tracing.MODE_FR.get(mode, mode)})")
        result = _maths(student_id, raw, mode)
        card = None
        if result.get("blocked"):
            card = {"type": "blocked", "data": result["blocked"]}
        return {"reply": result.get("reply_text") or "Montre-moi ta dernière étape.", "card": card,
                "agent": "maths", "blocked": result.get("blocked"), "save_trace": False,
                "hints_given": result.get("hints_given"),
                "suggestions": ["Vérifie mon étape", "Donne-moi un indice", "Où j'en suis ?"]}
    if re.match(r"^(merci|thanks|thank you|thx|choukran|shukran|chokran)\b", text) and len(text) < 40:
        decide("the student said thanks", "l'élève a dit merci")
        return {"reply": "Avec plaisir. Je suis là quand tu reprends.", "card": None}
    if _has(text, "bonjour", "salut", "hello", "coucou", "salam", "hey"):
        return _greeting(student_id)
    if _has(text, "exercice", "entraine", "pratique", "exercise", "practice"):
        return _exercise(student_id)
    if _has(text, "module", "matiere", "cours"):
        return _progress(student_id)
    if _has(text, r"help\b", r"aide\b", "what can you", "tu sais faire", "tu peux faire", "que peux-tu"):
        decide("list what the student can say", "lister ce que l'élève peut dire")
    else:
        decide("not understood: offer what can be said", "pas compris : proposer ce qu'on peut dire")
    return {"reply": "Je peux suivre tes cours, tes examens et tes lacunes. Dis-moi par exemple : "
                     "« j'ai un examen d'algèbre le 20 décembre », « où j'en suis ? », "
                     "« fais-moi un QCM sur ma lacune » ou lis-moi ton exercice.", "card": None}


def _maths_like(text: str) -> bool:
    return bool(re.search(r"[0-9x)]\s*[=+\-*/^]\s*-?\s*[0-9x(]", text)) or _has(
        text, "verifie", "equation", "derivee", "deriver", "resoudre", "aide-moi", "aide moi", "je bloque", "bloque sur", "suis bloque",
        "donne-moi la reponse", "dis-moi juste", "c'est quoi x", "indice", "hint")


def _target_concept(student_id: str, text: str):
    for c in evidence.concept_map(student_id):
        if norm(c["concept"]) in text:
            return c["concept"]
    for keys, name in evidence.CANONICAL:  # "un QCM sur les équations"
        if any(k in text for k in keys):
            return name
    gaps = evidence.gaps(student_id)
    if gaps and _has(text, "lacune", "faible", "point faible", "erreur"):
        return gaps[0]["concept"]
    return gaps[0]["concept"] if gaps else None


# --- actions ----------------------------------------------------------------------------------

def _greeting(student_id: str) -> dict:
    tracing.decide("greet with today's priority", "saluer avec la priorité du jour")
    st, gaps, exams = evidence.stats(student_id), evidence.gaps(student_id), _exams(student_id)
    parts = ["Salut ! "]
    if exams:
        parts.append(f"Ton examen « {exams[0]['title']} » est {_when(exams[0]['days'])}. ")
    if gaps:
        parts.append(f"Ta lacune prioritaire : « {gaps[0]['concept']} ». On fait un QCM ciblé dessus ?")
        evidence.set_state(student_id, "pending", {"action": "quiz", "concept": gaps[0]["concept"],
                                                    "label": f"QCM ciblé sur {gaps[0]['concept']}"})
    else:
        parts.append(f"Série de {_days(st['streak_days'])}. Dis-moi sur quoi tu travailles.")
    return {"reply": "".join(parts), "card": {"type": "progress", "data": overview(student_id)},
            "suggestions": ["Oui", "Pas maintenant", "Où j'en suis ?"]}


def _progress(student_id: str) -> dict:
    st, cmap = evidence.stats(student_id), evidence.concept_map(student_id)
    tracing.decide("show the concept map from the evidence", "montrer la carte des notions (preuves)")
    if not cmap:
        reply = "Rien de mesuré pour l'instant. Envoie ton cours ou fais une séance avec les lunettes : je suivrai tout seul."
    else:
        prog = [c for c in cmap if c["status"] == "progress"]
        on_way = (f" « {prog[0]['concept']} » est en progrès : {_count(prog[0].get('streak', 0), 'réussite')} seul sur 3."
                  if prog else "")
        seen = _count(st["seen"], "notion") + " seulement vue" + ("s" if st["seen"] >= 2 else "")
        reply = (f"Tu maîtrises {_count(st['mastered'], 'notion')}, {_count(st['gaps'], 'lacune')} à travailler, "
                 f"{seen}.{on_way} Je compte comme maîtrisé seulement ce que tu réussis seul "
                 f"(3 fois d'affilée) ou au premier essai officiel. Niveau {st['level']}, {st['xp']} XP, "
                 f"série de {_days(st['streak_days'])}.")
    return {"reply": reply, "card": {"type": "progress", "data": overview(student_id)}}


def _plan(student_id: str, text: str) -> dict:
    gaps = evidence.gaps(student_id)
    mod = _module(student_id, text)
    exams = [e for e in _exams(student_id) if not mod or e["module_id"] == mod.id] or _exams(student_id)
    plan = None
    if mod and exams:
        try:
            from app.services.exam_service import plan_for_module
            with _db() as db:
                from app.models import Module
                m = db.get(Module, mod.id)
                p = plan_for_module(db, m, student_id, date.fromisoformat(exams[0]["date"]), 8.0,
                                    ", ".join(g["concept"] for g in gaps[:5]), date.today())
                plan = p.model_dump(mode="json")
        except Exception:
            plan = None
    tracing.decide("plan the revision: gaps first" + (", before the exam" if exams else ""),
                   "planifier les révisions : lacunes d'abord" + (", avant l'examen" if exams else ""))
    if gaps:
        reply = (f"Priorité : « {gaps[0]['concept']} »"
                 + (f", avant ton examen {_when(exams[0]['days'])}" if exams else "")
                 + ". " + ("Ensuite : " + ", ".join(f"« {g['concept']} »" for g in gaps[1:3]) + ". " if len(gaps) > 1 else "")
                 + "On fait un QCM ciblé sur ta première lacune ?")
        evidence.set_state(student_id, "pending", {"action": "quiz", "concept": gaps[0]["concept"],
                                                    "module_id": mod.id if mod else None,
                                                    "label": f"QCM ciblé sur {gaps[0]['concept']}"})
        sugg = ["Oui", "Pas maintenant", "Fais-moi un exercice"]
    else:
        reply = "Aucune lacune mesurée. " + (f"Ton examen est {_when(exams[0]['days'])} : on révise le module avec un QCM ?" if exams else "Dis-moi la date de ton prochain examen.")
        if exams:
            evidence.set_state(student_id, "pending", {"action": "quiz", "concept": None,
                                                        "module_id": mod.id if mod else None, "label": "QCM de révision"})
        sugg = ["Oui", "J'ai un examen le 20 décembre", "Où j'en suis ?"]
    return {"reply": reply, "card": {"type": "plan", "data": {"gaps": gaps[:5], "exams": exams[:3], "plan": plan}},
            "suggestions": sugg}


def _create_module(student_id: str, raw: str) -> dict:
    m = re.search(r"(?:module|matiere|matière|subject)\s+"
                  r"(?:called |named |appel[ée]e? |nomm[ée]e? |for |de |d'|du |des |sur |en |:)?\s*(.+)$", raw, re.I)
    title = (m.group(1).strip(" .!?\"'«»") if m else "").strip()[:80] or "Nouveau module"
    title = title[:1].upper() + title[1:]
    from app.schemas import ModuleCreate
    from app.services.module_service import create_module
    with _db() as db:
        mod = create_module(db, ModuleCreate(title=title), student_id)
    evidence.set_state(student_id, "current_module", mod.id)
    tracing.decide(f"create the module {title}", f"créer le module {title}")
    return {"reply": f"Module « {title} » créé. Dépose ton cours, ou dis-moi la date de l'examen.",
            "card": {"type": "upload", "data": {"module": {"id": mod.id, "title": mod.title}}},
            "suggestions": ["J'ai un examen le 20 décembre", "Où j'en suis ?"]}


def _create_exam(student_id: str, text: str, raw: str) -> dict:
    when = parse_date(text)
    if when < date.today():  # "le 10/12/2026" said after that day
        tracing.decide("refuse an exam date in the past", "refuser une date d'examen déjà passée")
        return {"reply": f"Le {when.strftime('%d/%m/%Y')} est déjà passé. Redis-moi la date de ton prochain examen.",
                "card": None, "suggestions": ["J'ai un examen dans 2 semaines", "Où j'en suis ?"]}
    mod = _module(student_id, text)
    if mod is None:
        name = "Mathématiques"
        from app.schemas import ModuleCreate
        from app.services.module_service import create_module
        with _db() as db:
            mod = create_module(db, ModuleCreate(title=name), student_id)
        evidence.set_state(student_id, "current_module", mod.id)
    from app.schemas import ExamCreate
    from app.services.exam_service import create_exam
    with _db() as db:
        create_exam(db, mod.id, student_id, ExamCreate(title=f"Examen {mod.title}", exam_date=when, notes=raw[:200]))
    days = (when - date.today()).days
    tracing.decide(f"save the exam on {when.isoformat()} ({mod.title})",
                   f"enregistrer l'examen du {when.strftime('%d/%m')} ({mod.title})")
    gaps = evidence.gaps(student_id)
    reply = f"C'est noté : examen « {mod.title} » le {when.strftime('%d/%m/%Y')}, {_when(days)}. "
    if gaps:
        reply += f"Je mets ta lacune « {gaps[0]['concept']} » en priorité dans ton planning."
    return {"reply": reply, "card": {"type": "plan", "data": {"gaps": gaps[:5], "exams": _exams(student_id)[:3], "plan": None}},
            "suggestions": ["Qu'est-ce que je dois réviser ?", "Fais-moi un QCM"]}


def _settings(student_id: str, text: str) -> dict:
    if (os.getenv("SETTINGS_PIN") or "").strip():
        tracing.decide("settings need the parent PIN", "les réglages demandent le code parent")
        return {"reply": "Les réglages sont protégés par le code parent. Ouvre la page Réglages.",
                "card": {"type": "settings", "data": memory.get_settings(student_id)}}
    changes = {}
    m = (re.search(r"(\d+)\s*(?:indice|hint)", text) or re.search(r"indices?\D{0,12}(\d+)", text)
         or re.search(r"hints?\D{0,12}(\d+)", text))
    if m:
        changes["max_hints"] = int(m.group(1))
    if "solution" in text:
        if _has(text, "desactiv", "coupe", "enleve", "jamais", "pas de solution", "off", "disable", "never", "no solution"):
            changes["allow_solution"] = False
        elif _has(text, "activ", "autorise", "remet", "enable", "allow", "turn on", r"on\b"):
            changes["allow_solution"] = True
    if "anglais" in text or "english" in text:
        changes["language"] = "en"
    elif "francais" in text or "french" in text:
        changes["language"] = "fr"
    try:
        s = memory.save_settings(student_id, changes) if changes else memory.get_settings(student_id)
    except ValueError as exc:
        return {"reply": f"Je ne peux pas régler ça : {exc}", "card": None}
    tracing.decide("change the tutor's rules (parent settings)", "changer les règles du tuteur (réglages parents)")
    reply = (f"Réglé : {_count(s['max_hints'], 'indice')} avant la solution, solution "
             f"{'autorisée' if s['allow_solution'] else 'désactivée'}. "
             + (f"Le tuteur parle {'anglais' if s.get('language') == 'en' else 'français'}. " if "language" in changes else "")
             + "Le Harness l'applique dans les lunettes aussi.")
    return {"reply": reply, "card": {"type": "settings", "data": s}}


def _next_exam(student_id: str) -> dict:
    exams = _exams(student_id)
    if not exams:
        tracing.decide("no exam saved: ask for the date", "aucun examen noté : demander la date")
        return {"reply": "Je n'ai pas encore d'examen noté. Dis-moi sa date, par exemple « j'ai un examen le 20 décembre ».",
                "card": None, "suggestions": ["J'ai un examen dans 2 semaines", "Où j'en suis ?"]}
    e = exams[0]
    tracing.decide("give the next exam date", "donner la date du prochain examen")
    day = date.fromisoformat(e["date"]).strftime("%d/%m/%Y")
    return {"reply": f"Ton examen « {e['title']} » est {_when(e['days'])}, le {day}.",
            "card": {"type": "plan", "data": {"gaps": evidence.gaps(student_id)[:5], "exams": exams[:3], "plan": None}},
            "suggestions": ["Qu'est-ce que je dois réviser ?", "Fais-moi un QCM"]}


def _last_session(student_id: str) -> dict:
    tracing.decide("read the last session summary", "lire le résumé de la dernière séance")
    items = summary.latest(student_id, 3)
    if not items:
        recs = [r for r in memory.get_records(student_id) if not r["mastered"]]
        if recs:
            r = recs[0]
            return {"reply": f"Dernière erreur gardée en mémoire : « {r['mistake_type']} » ({r['concept']}). "
                             "On refait un exercice dessus ?", "card": {"type": "progress", "data": overview(student_id)}}
        return {"reply": "Pas encore de séance terminée. Mets tes lunettes pour la première !", "card": None}
    s = items[0]
    reply = ("Dernière séance : " + (", ".join(s["concepts_worked"]) or "—") + ". "
             + (f"Réussi seul : {', '.join(s['solved_alone'])}. " if s["solved_alone"] else "")
             + (f"Lacune : {', '.join(s['lacunae'])}. " if s["lacunae"] else "")
             + s["next_step"])
    return {"reply": reply, "card": {"type": "summary", "data": items}}


STARTER_EXERCISE = "Résous 3(x − 1) + 2 = 3 + 5x."


def _exercise(student_id: str) -> dict:
    from backend.harness import flow
    try:
        ex = flow.new_exercise(student_id, use_mocks())
    except Exception:
        ex = {}
    text = ex.get("exercise")
    lead = "Voici un exercice"
    if not text:  # no weak spot yet, or the exercise tool failed: a starter exercise, not the tool's message
        text = STARTER_EXERCISE
        lead = "Voici un exercice de départ"
        tracing.decide("a starter exercise (no targeted one yet)", "un exercice de départ (pas encore d'exercice ciblé)")
    else:
        tracing.decide("a new exercise on the weakest concept", "un nouvel exercice sur la notion la plus faible")
    return {"reply": f"{lead} : {text} Écris ta réponse sur ta feuille, avec les lunettes, ou dis-moi tes étapes.",
            "card": {"type": "exercise", "data": {"exercise": text, "concept": ex.get("concept")}},
            "suggestions": ["Donne-moi un indice", "Vérifie mon étape"]}


# --- QCM by voice ---------------------------------------------------------------------------

def _quiz_start(student_id: str, concept, module_id) -> dict:
    mods = _modules(student_id)
    mod = next((m for m in mods if m.id == module_id), None) or _module(student_id)
    if mod is None:
        tracing.decide("no module yet: ask for the course", "pas de module : demander le cours")
        return {"reply": "Il me faut d'abord ton cours. Dis « crée le module Algèbre » puis dépose ton PDF.", "card": None}
    chunks = _chunks(student_id, mod.id)
    if not chunks:
        tracing.decide("no course text yet: ask for the course", "pas encore de cours : demander le cours")
        return {"reply": f"Je n'ai pas encore le cours de « {mod.title} ». Dépose-le et je te prépare le QCM.",
                "card": {"type": "upload", "data": {"module": {"id": mod.id, "title": mod.title}}}}
    from types import SimpleNamespace
    from app.services.ai_service import AIService
    from app.services.quiz_service import save_quiz
    focus = SimpleNamespace(**{k: getattr(mod, k) for k in ("id", "user_id", "title", "description",
                                                            "professor_instructions", "important_topics",
                                                            "excluded_topics")})
    if concept:
        focus.important_topics = concept + (", " + mod.important_topics if mod.important_topics else "")
    payload = AIService().generate_quiz(focus, chunks, num_questions=5)
    if payload.get("mode") == "demo":  # no API key: a readable demo QCM (still never counted)
        payload = dict(payload, questions=_demo_questions(concept or mod.title, payload))
    for q in payload.get("questions") or []:
        q["concept"] = concept or mod.title
    with _db() as db:
        quiz = save_quiz(db, mod.id, student_id, payload)
    questions = [{"question": q.get("question"), "options": q.get("options") or [], "source": q.get("source")}
                 for q in payload.get("questions") or []]
    state = {"quiz_id": quiz.id, "module_id": mod.id, "module": mod.title, "concept": concept,
             "mode": payload.get("mode"), "questions": questions, "answers": [], "index": 0}
    evidence.set_state(student_id, "active_quiz", state)
    tracing.decide(f"start a QCM ({len(questions)} questions)" + (f" on {concept}" if concept else ""),
                   f"lancer un QCM ({len(questions)} questions)" + (f" sur {concept}" if concept else ""))
    note = " (mode démo : il ne comptera pas)" if payload.get("mode") == "demo" else ""
    return {"reply": f"QCM{(' sur « ' + concept + ' »') if concept else ''}{note}. Réponds à voix haute : A, B, C ou D. "
                     + _say_question(state), "card": {"type": "quiz", "data": state},
            "suggestions": ["A", "B", "C", "D"]}


DEMO_EQUATIONS = [
    {"question": "Que donne 3(x − 1) une fois développé ?",
     "options": ["3x − 1", "3x − 3", "3x + 3", "x − 3"], "correct_answer": "3x − 3",
     "explanation": "On multiplie chaque terme par 3 : 3 × x − 3 × 1."},
    {"question": "Dans 3x − 1 = 3 + 5x, le −1 passe à droite. Il devient :",
     "options": ["−1", "+1", "−3", "+5"], "correct_answer": "+1",
     "explanation": "Un terme qui change de côté change de signe."},
]


def _demo_questions(concept: str, payload: dict) -> list:
    src = (payload.get("sources") or [{"document": "cours", "page": 1}])[0]
    if "equation" in norm(concept) or "algebre" in norm(concept) or "premier degre" in norm(concept):
        return [dict(q, source=src) for q in DEMO_EQUATIONS]
    return payload.get("questions") or []


def _say_question(state: dict) -> str:
    q = state["questions"][state["index"]]
    return f"Question {state['index'] + 1} : {q['question']}"


def _quiz_choice(text: str, state: dict):
    m = re.match(r"^(?:reponse\s+|je dis\s+|c'est\s+|la\s+|le\s+)?([abcd])\b", text)
    if m:
        return LETTERS.index(m.group(1).upper())
    opts = state["questions"][state["index"]]["options"]
    for i, o in enumerate(opts):
        if norm(o) and (norm(o) == text or (len(norm(o)) > 3 and norm(o) in text)):
            return i
    return None


def _quiz_answer(student_id: str, state: dict, choice: int) -> dict:
    q = state["questions"][state["index"]]
    if choice >= len(q["options"]):
        return {"reply": f"Il n'y a que {len(q['options'])} réponses. " + _say_question(state),
                "card": {"type": "quiz", "data": state}, "save_trace": False, "suggestions": list(LETTERS[:len(q['options'])])}
    state["answers"].append(q["options"][choice])
    state["index"] += 1
    if state["index"] < len(state["questions"]):
        evidence.set_state(student_id, "active_quiz", state)
        return {"reply": "Noté. " + _say_question(state), "card": {"type": "quiz", "data": state},
                "save_trace": False, "suggestions": list(LETTERS[:len(state['questions'][state['index']]['options'])])}
    return _quiz_finish(student_id, state)


def _quiz_finish(student_id: str, state: dict) -> dict:
    from app.schemas import QuizSubmitAnswer
    from app.services.quiz_service import evaluate_quiz, get_quiz, save_attempt
    answers = [QuizSubmitAnswer(question_index=i, chosen_answer=a) for i, a in enumerate(state["answers"])]
    with _db() as db:
        quiz = get_quiz(db, state["quiz_id"], state["module_id"], student_id)
        result = evaluate_quiz(quiz, answers)
        attempt = save_attempt(db, quiz, student_id, result.score, result.total, result.percentage, answers)
        questions = list(quiz.questions_json or [])
        mode = quiz.mode
    evidence.from_quiz_attempt(student_id, state["module_id"], state["module"], questions,
                               [r.model_dump() if hasattr(r, "model_dump") else dict(r) for r in result.results],
                               attempt.attempt_kind, mode)
    evidence.set_state(student_id, "active_quiz", None)
    kind = {"official": "officielle : elle compte pour la maîtrise et l'XP",
            "practice": "d'entraînement : corrigée, mais elle ne compte pas",
            "demo": "de démo : jamais comptée"}.get(attempt.attempt_kind, attempt.attempt_kind)
    tracing.decide(f"grade the QCM: {result.score}/{result.total}, {attempt.attempt_kind} attempt",
                   f"corriger le QCM : {result.score}/{result.total}, tentative {attempt.attempt_kind}")
    wrong = [r for r in result.results if not (r.is_correct if hasattr(r, "is_correct") else r["is_correct"])]
    reply = f"{result.score} sur {result.total}. Tentative {kind}. "
    if wrong and attempt.attempt_kind == "official" and mode != "demo":
        reply += "Les erreurs vont dans ta mémoire : le tuteur des lunettes te les rappellera."
    elif wrong:
        reply += "Les corrections sont dans la carte ci-dessous."
    else:
        reply += "Tout juste, bravo !"
    return {"reply": reply, "card": {"type": "quiz_result", "data": {
        "score": result.score, "total": result.total, "percentage": result.percentage,
        "attempt_kind": attempt.attempt_kind, "xp": attempt.xp,
        "results": [r.model_dump() if hasattr(r, "model_dump") else r for r in result.results]}},
        "suggestions": ["Où j'en suis ?", "Qu'est-ce que je dois réviser ?"]}
