"""The subject sub-agents and the research behind their pedagogy (shown in the platform)."""

from pathlib import Path

AGENTS = {
    "maths": {"name": "Maths", "status": "actif", "spec": Path(__file__).with_name("maths.md")},
    "python": {"name": "Programmation", "status": "bientôt"},
    "physique": {"name": "Physique", "status": "bientôt"},
    "reseaux": {"name": "Réseaux", "status": "bientôt"},
}

RESEARCH = [
    {"principle": "Échafaudage", "rule": "Indice sur l'étape fautive, jamais le résultat",
     "ref": "Wood, Bruner & Ross (1976). The role of tutoring in problem solving. J. Child Psychology and Psychiatry."},
    {"principle": "Aide progressive", "rule": "3 indices de plus en plus précis, puis la solution",
     "ref": "Renkl & Atkinson (2003). Structuring the transition from example study to problem solving. Educational Psychologist."},
    {"principle": "Rappel actif", "rule": "QCM ciblés sur les lacunes ; 1re tentative = preuve",
     "ref": "Roediger & Karpicke (2006). Test-enhanced learning. Psychological Science."},
    {"principle": "Répétition espacée", "rule": "Une lacune revient le lendemain, puis avant l'examen",
     "ref": "Cepeda et al. (2006). Distributed practice in verbal recall tasks. Psychological Bulletin."},
    {"principle": "Échec productif", "rule": "L'élève cherche d'abord ; le tuteur intervient après un silence",
     "ref": "Kapur (2008). Productive failure. Cognition and Instruction."},
    {"principle": "Rétroaction ciblée", "rule": "Grille : inattention, méthode, habitude",
     "ref": "Hattie & Timperley (2007). The power of feedback. Review of Educational Research."},
    {"principle": "Tutorat par étapes", "rule": "Chaque étape vérifiée (SymPy) avant le modèle",
     "ref": "VanLehn (2011). The relative effectiveness of human tutoring, ITS and other tutoring systems. Educational Psychologist."},
    {"principle": "IA avec garde-fous", "rule": "Le Harness bloque la réponse donnée trop tôt",
     "ref": "Bastani et al. (2025). Generative AI without guardrails can harm learning. PNAS."},
]

CONNECTORS = [
    {"name": "Ray-Ban Meta", "role": "caméra + micro + haut-parleur (relais Android dans la poche)"},
    {"name": "OpenAI Realtime", "role": "conversation vocale en direct dans les lunettes"},
    {"name": "OpenAI Vision", "role": "lecture de la feuille manuscrite"},
    {"name": "OpenAI STT / TTS", "role": "voix de l'élève en texte, voix du tuteur"},
    {"name": "OpenAI (Codex)", "role": "vérification, indices, exercices, QCM, DS Blanc"},
    {"name": "SymPy", "role": "vérification exacte des étapes de calcul"},
    {"name": "SQLite", "role": "une seule mémoire élève partagée"},
]


def spec(agent: str = "maths") -> str:
    a = AGENTS.get(agent) or AGENTS["maths"]
    p = a.get("spec")
    return p.read_text(encoding="utf-8") if p else ""
