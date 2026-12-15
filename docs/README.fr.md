<p align="center">
  <img src="assets/banner.svg" alt="StudyLens : le tuteur qui voit ton travail, en parle avec toi et retient tes erreurs." width="100%">
</p>

# StudyLens — plateforme combinée (lunettes + espace académique)

Le tuteur qui regarde ta feuille à travers des lunettes Ray-Ban Meta, te pose la question qui te débloque
au lieu de te donner la réponse, et retient ton erreur pour que l'exercice de demain la vise.

Construit en un week-end au **Codex Hackathon de Berkane, Maroc** (12–13 décembre 2026).
Un seul serveur (FastAPI), une seule base (SQLite), le **Harness** au centre.

## Lancer (Windows)

Double-clique `start.bat` (ou dans un terminal : `start.bat`). Il installe, charge la lacune de démo
et ouvre **http://localhost:8000**. Avec `USE_MOCKS=1` (par défaut) tout marche sans clé ;
mets ta clé dans `.env` et `USE_MOCKS=0` pour le vrai mode.

## Lancer (macOS / Linux)

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/seed_demo.py --recall
python -m uvicorn server:app --host 0.0.0.0 --port 8000
```

Puis ouvre **http://localhost:8000**. À essayer ensuite :

| Page | Ce qu'on y voit |
|---|---|
| http://localhost:8000/live/test | Une séance lunettes sans lunettes : la webcam et le micro les remplacent. |
| http://localhost:8000/dashboard/ | Les lacunes de chaque élève. |
| http://localhost:8000/settings | Les règles des parents et des profs : indices avant la solution, solution oui ou non, langue. |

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

## Du hackathon à aujourd'hui

| Quand | Quoi |
|---|---|
| **12–13 décembre 2026** | Construit au Codex Hackathon de Berkane : le tuteur des lunettes et son app Android relais, puis fusionné avec l'espace d'étude StudyForge en une seule plateforme. Présenté au jury le 13 décembre. |
| **14 décembre 2026** | Amélioré après l'événement : version finale dans ce dépôt, CI sur chaque pull request, build web propre, nettoyage du code et nouveau README. |
| **15 décembre 2026** | Renforcé : le chat de l'espace d'étude comprend l'anglais et plus de formats de date, refuse les examens déjà passés et les fichiers trop lourds, et parle un français naturel. Le vérificateur d'étapes lit les notations d'une copie (⇔, « donc », −, x², 2,5) et le garde-fou ne prend plus les nombres de l'exercice pour la réponse de l'élève. Plus de 600 tests automatiques couvrent le tuteur, l'orchestrateur, l'espace d'étude et l'application web. |

Deux agents IA de code ont travaillé avec l'équipe, un par côté, en relisant les pull requests l'un de l'autre.
Leur journal est dans [`NOTES.md`](../NOTES.md).

## Équipe

Construit par **Adam El Asri**, **Mouad Soughou**, **Abdeljalil Serrakhi**, **Abdelhamid Hour** et **Taha Moussahil**, qui a présenté le pitch.

Le README d'origine du tuteur des lunettes (routes, contrats, démo) est dans [`GLASSES_README.md`](GLASSES_README.md). Version anglaise : [`../README.md`](../README.md).
