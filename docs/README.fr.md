# StudyLens — plateforme combinée (lunettes + espace académique)

Un seul serveur (FastAPI), une seule base (SQLite), le **Harness** au centre.

## Lancer (Windows)

Double-clique `start.bat` (ou dans un terminal : `start.bat`). Il installe, charge la lacune de démo
et ouvre **http://localhost:8000**. Avec `USE_MOCKS=1` (par défaut) tout marche sans clé ;
mets ta clé dans `.env` et `USE_MOCKS=0` pour le vrai mode.

Utilise Chrome ou Edge : le micro du navigateur sert à parler au tuteur.

## Ce qu'il y a dedans

| Dossier | Quoi |
|---|---|
| `server.py` | le serveur unique : lunettes + espace académique + orchestrateur |
| `backend/` | le tuteur des lunettes (Harness, garde-fou, grille des erreurs, Live) |
| `app/` | l'espace académique (modules, cours, QCM, DS Blanc, planning, XP) |
| `orchestrator/` | ce qui relie les deux : conversation (`talk.py`), mémoire commune et règle « vu n'est pas maîtrisé » (`evidence.py`), résumé de fin de séance (`summary.py`), sous-agent Maths et recherche (`agents/`) |
| `frontend/` | l'interface web (React + Tailwind, Nautical Blues, Montserrat). `npm install && npm run build` pour la reconstruire ; `dist/` est déjà construit |
| `glasses-android/` | le relais Android des Ray-Ban Meta |

## Tout se fait en parlant

Page d'accueil = le tuteur. On dit « j'ai un examen d'algèbre le 20 décembre », « où j'en suis ? »,
« fais-moi un QCM sur ma lacune », « aide-moi sur 3(x−4)+2=5x−6 »… Le Harness choisit l'action,
le sous-agent Maths répond avec les mêmes règles que dans les lunettes, et le panneau
« Suivi automatique » se met à jour seul. Seul geste : déposer le cours (PDF, photo, texte).

## Règle de preuve

Maîtrisé = réussi **seul** (lunettes) ou bonne réponse à la **première tentative officielle** d'un QCM.
Après la solution ou retentative = pratique. Démo = jamais comptée. Cours envoyé = vu.

Le README d'origine du tuteur des lunettes (routes, contrats, démo) est dans [`GLASSES_README.md`](GLASSES_README.md). Version anglaise : [`../README.md`](../README.md).
